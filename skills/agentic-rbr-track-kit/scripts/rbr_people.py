"""Draws the bundled spectators and officials: low poly people in real poses, mesh and texture both made by this script (no photos, no foreign meshes).
Usage: python scripts/rbr_people.py [--season summer|autumn|winter] [--only NAME ...] [--out FOLDER]      (Python with numpy, scipy, Pillow; no Blender)
--season: clothes for warm weather (summer) or cool and wet weather (autumn, also spring): files person_NAME_SEASON.*. Each keeps the face of the shipped winter person_NAME.png, lit again for a head without a winter hat. Clothes: functions summer() and autumn().
The shipped winter .png files were refined by hand on the same layout, so a winter run never overwrites an existing one: use --out, or --far-only for the light meshes.
Output: FOLDER (default assets/objects)/person_NAME.npz + .png (512 x 1024) and person_NAME_far.npz, the light version for people far from the road: same texture, about a quarter of the triangles. Read by rbr_assets.person().
One person = lofts (skins between rings): torso, arms, legs, boots, hands, head, hat, plus things they carry. New person: add a line to PEOPLE.
Frame: feet on z = 0, front = -Y, metres, the person's left hand at +X. Soft light from an overcast sky, folds and the shade under arms and hats are painted into the texture;
all colours are in the texture too, so the vertex colour stays white."""
import argparse, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates

W, H = 512, 1024
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'objects')
FAR = 300   # triangles of the light version
PANEL = dict(torso=(0, 0, 512, 340), head=(0, 344, 256, 256), arm_l=(260, 344, 124, 256), arm_r=(388, 344, 124, 256), leg_l=(0, 604, 124, 256), leg_r=(128, 604, 124, 256), hat=(260, 604, 252, 124), extra=(260, 732, 252, 128),
             boot_l=(0, 864, 100, 156), boot_r=(104, 864, 100, 156), hand_l=(208, 864, 60, 76), hand_r=(208, 944, 60, 76), pack=(272, 864, 150, 156), prop=(426, 864, 86, 86), pom=(426, 954, 86, 66))   # x, y, width, height in the texture
A = lambda *x: np.array(x, float)
unit = lambda v: v/np.linalg.norm(v)


def rot(pitch=0., yaw=0., roll=0.):
    """Degrees. pitch: nod forward (towards -Y); yaw: turn to the person's left (+X); roll: lean to the left."""
    a, b, c = np.radians((pitch, yaw, roll)); X = A((1, 0, 0), (0, np.cos(a), -np.sin(a)), (0, np.sin(a), np.cos(a))); Z = A((np.cos(b), -np.sin(b), 0), (np.sin(b), np.cos(b), 0), (0, 0, 1)); Y = A((np.cos(c), 0, np.sin(c)), (0, 1, 0), (-np.sin(c), 0, np.cos(c)))
    return Z @ Y @ X


class Noise:
    def __init__(s, seed): s.g = gaussian_filter(np.random.default_rng(seed).normal(size=(256, 256)), 1, mode='wrap'); s.g /= s.g.std()
    def __call__(s, x, y, o=3): return sum(map_coordinates(s.g, (np.asarray(x)*2**i+17*i, np.asarray(y)*2**i+31*i), order=1, mode='grid-wrap')/2**i for i in range(o))/1.5


def skin_of(R, k, tip0, tip1):
    """Triangles of a grid of R rows and k columns; a row that is a single point gets one triangle per column, not two."""
    i = np.arange(R*k).reshape(R, k); a, b, c, d = i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]; lo, up = np.stack([a, b, c], 2), np.stack([a, c, d], 2)
    return np.concatenate([lo[1:] if tip0 else lo, up[:-1] if tip1 else up]).reshape(-1, 3) if R > 2 else np.concatenate([lo, up]).reshape(-1, 3)


class Person:
    def __init__(s): s.P, s.Q, s.S, s.UV, s.F, s.part, s.grid, s.n, s.brim = [], [], [], [], [], [], {}, 0, None

    def loft(s, panel, rings, at=lambda p: p, paint=None, u=None, tip0=None, tip1=None, dense=None):
        """rings: (R, k, 3) points, counter-clockwise around the direction of the loft. at: local -> posed. tip0, tip1: closing points. The local point is kept for painting. dense: weight of every step in the texture."""
        rings = np.asarray(rings, float); R, k = rings.shape[:2]; g = np.concatenate([rings, rings[:, :1]], 1)
        rows = ([np.repeat(np.asarray(tip0, float)[None], k+1, 0)] if tip0 is not None else [])+list(g)+([np.repeat(np.asarray(tip1, float)[None], k+1, 0)] if tip1 is not None else []); g = np.array(rows); R = len(g)
        step = np.linalg.norm(np.diff(g, axis=0), axis=2).mean(1); v = np.r_[0, step.cumsum()]; t = v if dense is None else np.r_[0, (step*dense[:len(step)]).cumsum()]; u = np.linspace(0, 1, k+1) if u is None else np.asarray(u); x, y, w, h = PANEL[panel]
        around = np.linalg.norm(np.diff(g, axis=1), axis=2).sum(1).max()
        UV = np.stack([np.broadcast_to(x+2+u*(w-4), (R, k+1)), np.broadcast_to((y+h-2-t/t[-1]*(h-4))[:, None], (R, k+1))], 2); S = np.stack([np.broadcast_to(u*around, (R, k+1)), np.broadcast_to(v[:, None], (R, k+1))], 2)
        
        F = skin_of(R, k+1, tip0 is not None, tip1 is not None); s.grid[len(s.part)] = panel, k+1, tip0 is not None, tip1 is not None
        s.add(at(g.reshape(-1, 3)), g.reshape(-1, 3), S.reshape(-1, 2), UV.reshape(-1, 2), F, paint)

    def box(s, panel, c, size, M=np.eye(3), paint=None, at=lambda p: p):
        """Box with its own picture on every side: local y = -1 is the face to the front."""
        x, y, w, h = PANEL[panel]; E = np.eye(3); n = 0
        for ax in range(3):
            for sg in (-1, 1):
                e1 = E[(ax+1) % 3]; e2 = np.cross(E[ax]*sg, e1); q = np.array([E[ax]*sg-e1-e2, E[ax]*sg+e1-e2, E[ax]*sg+e1+e2, E[ax]*sg-e1+e2])
                X, Y = x+1+(n % 3)*w/3, y+1+(n//3)*h/2; uv = A((X, Y+h/2-2), (X+w/3-2, Y+h/2-2), (X+w/3-2, Y), (X, Y)); n += 1
                s.add(at(A(*c)+(q*A(*size)/2) @ M.T), q, uv, uv, np.array([(0, 1, 2), (0, 2, 3)]), paint)

    def add(s, P, Q, S, UV, F, paint):
        s.P.append(P); s.Q.append(Q); s.S.append(S); s.UV.append(UV); s.F.append(F+s.n); s.part.append((len(F), len(P), paint)); s.n += len(P)


def ellipse(k, rx, ry, c=(0, 0, 0), e1=(1, 0, 0), e2=(0, 1, 0), p=2., start=0.):
    t = start+np.arange(k)/k*2*np.pi; f = lambda q: np.sign(q)*abs(q)**(2/p); return A(*c)+np.outer(f(np.cos(t))*rx, e1)+np.outer(f(np.sin(t))*ry, e2)


def limb(points, radii, side, k=7, flat=None):
    """Rings around a bent line; side: reference direction for the first axis."""
    p = np.array(points, float); t = np.gradient(p, axis=0); d = np.diff(p, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]; t[0], t[-1] = d[0], d[-1]; t[1:-1] = d[:-1]+d[1:]; out = []
    for i, (q, r) in enumerate(zip(p, radii)):
        w = unit(t[i]); e1 = unit(np.cross(side, w)) if flat is None else unit(np.cross(w, np.cross(side, w))); e2 = np.cross(w, e1); rx, ry = (r, r) if np.isscalar(r) else r; out.append(ellipse(k, rx, ry, q, e1, e2))
    return np.array(out)


def elbow(a, c, l1, l2, pole):
    """Middle joint of a limb of two bones from a to c, bent towards pole. A target out of reach is pulled in."""
    d = c-a; n = np.linalg.norm(d); m = min(n, (l1+l2)*.995); d /= n; x = (m*m+l1*l1-l2*l2)/(2*m); h = np.sqrt(max(l1*l1-x*x, 0)); q = pole-a; q = unit(q-d*(q @ d)); return a+d*x+q*h, a+d*m


# --- head, chin at z = 0: height, half width of the face, half width of the back, front depth, back depth, rise of the ring towards the back (the jaw line climbs to the ear)
HEAD = np.array([(-.080, .050, .053, .042, .062, 0.), (-.020, .045, .053, .046, .060, .004), (.001, .036, .057, .080, .061, .016), (.014, .046, .058, .087, .062, .014), (.033, .057, .061, .089, .065, .009), (.050, .0630, .064, .091, .071, .004), (.066, .0670, .068, .0915, .079, 0.),
                 (.078, .0690, .071, .0915, .085, 0.), (.096, .0705, .074, .0910, .092, 0.), (.113, .0710, .076, .0915, .097, 0.), (.130, .0725, .077, .0950, .099, 0.), (.152, .0740, .077, .0935, .099, 0.), (.190, .0670, .071, .0790, .088, 0.), (.216, .0450, .049, .0510, .058, 0.)])
PHI = np.radians([-180, -150, -120, -95, -70, -48, -28, -12, 0, 12, 28, 48, 70, 95, 120, 150])   # columns of the head, 0 = front; denser at the nose
HEAD_U = np.r_[0, .055, .11, .165, .235, .32, .40, .465, .5, .535, .60, .68, .765, .835, .89, .945, 1]
FACE_U = np.r_[0, .025, .05, .08, .12, .215, .335, .44, .5, .56, .665, .785, .88, .92, .95, .975, 1]   # the same columns in the texture of the head: two thirds of the width for the face, little for what the hat covers
FACE_V = np.array([.5, .8, 1.6, 1.6, 1.6, 1.6, 1.6, 1.6, 1.6, 1.6, 1.4, .6, .4, .3])   # and its rows: share of texture per metre
BACK = (1-np.cos(PHI))/2   # 0 at the face, 1 at the back


def head_ring(z, off=0., p=2.15, grow=1., rise=0.):
    z = np.broadcast_to(z, PHI.shape); wf, wb, fr, ba = (np.interp(z, HEAD[:, 0], HEAD[:, i])*grow+off for i in (1, 2, 3, 4)); f = lambda q: np.sign(q)*abs(q)**(2/p); c = np.cos(PHI); m = np.clip((abs(PHI)-.9)/.9, 0, 1)
    return np.stack([(wf+(wb-wf)*m)*f(np.sin(PHI)), np.where(c > 0, -fr, -ba)*f(c), z+rise*BACK], 1)


def relief(q, nose=1., bone=1.):
    """Forward relief of the face in metres, for the vertices: nose, eye sockets, brow, cheekbones, lips, chin."""
    x, y, z = q.T; ax = abs(x); g = lambda cx, cz, rx, rz: np.exp(-((ax-cx)/rx)**2-((z-cz)/rz)**2); w = np.interp(z, (.066, .080, .113), (.0135, .0125, .0080))
    ridge = np.interp(z, (.060, .066, .077, .096, .113, .126), (0., .011, .0235, .0145, .0055, .001))*np.exp(-(x/w)**2)
    return (nose*ridge+bone*(-.0085*g(.031, .113, .014, .011)+.003*g(.026, .131, .020, .008)+.004*g(.047, .090, .016, .014))+.0045*g(0, .050, .020, .010)-.0025*g(0, .034, .018, .007)+.0055*g(0, .014, .017, .011))*(y < -.01)


# --- painting. Every painter gets local points q (n,3), metres s (n,2) around and along the loft, normals and a noise; it returns sRGB colours 0..1 and a height in metres
def plain(c): return lambda q, s, N: (np.broadcast_to(A(*c), (len(q), 3)).copy(), np.zeros(len(q)))
def soft(d, w): return np.clip(.5-d/w, 0, 1)   # 1 inside (d < 0), soft edge of width w
def mix(c, k, m): return c+(A(*k)-c)*np.clip(m, 0, 1)[:, None]


def puffer(c, pitch=.075, zip_=True, second=None, split=None):
    def f(q, s, N):
        y = s[:, 1]+.006*N(s[:, 0]*14, s[:, 1]*3, 2); t = y/pitch % 1; seam = np.minimum(t, 1-t)*pitch
        h = .013*np.sin(np.pi*t)**.55+.0035*N(s[:, 0]*55, s[:, 1]*16, 2)*np.exp(-seam/.016)+.002*N(s[:, 0]*22, s[:, 1]*22)
        k = np.broadcast_to(A(*c), (len(q), 3)).copy()
        if second is not None: k = mix(k, second, soft(split-q[:, 2], .006))
        k = k*(1-.35*soft(seam-.002, .004))[:, None]*(1+.05*N(s[:, 0]*30, s[:, 1]*30))[:, None]
        return zipped(k, h, q) if zip_ else (k, h)
    return f


def zipped(k, h, q):
    m = soft(abs(q[:, 0])-.005, .004)*(q[:, 1] < 0); return k*(1-.55*m)[:, None], h-.006*soft(abs(q[:, 0])-.012, .01)*(q[:, 1] < 0)


def cloth(c, fold=.010, zip_=False, hem=None, pockets=False):
    def f(q, s, N):
        h = fold*(N(s[:, 0]*5+s[:, 1]*3, s[:, 1]*15, 3)*.6+.5*abs(N(s[:, 0]*4-s[:, 1]*5+9, s[:, 1]*8, 2))); k = A(*c)*(1+.07*N(s[:, 0]*40, s[:, 1]*40)[:, None]+.05*N(s[:, 0]*6, s[:, 1]*6)[:, None])
        if pockets:   # flap pockets at the front of a parka
            m = (abs(abs(q[:, 0])-.115) < .062) & (q[:, 1] < 0); e = abs(q[:, 2]-.93); k = k*(1-.5*(m & (e < .004)))[:, None]; h = h+.006*(m & (q[:, 2] < .93) & (q[:, 2] > .80))
        return zipped(k, h, q) if zip_ else (k, h)
    return f


def trousers(c, fade=0., patch=None, camo=()):
    def f(q, s, N):
        y = s[:, 1]/s[:, 1].max(); knee = np.exp(-((y-.5)/.09)**2); foot = np.exp(-((y-1)/.16)**2)   # the loft runs from the hip down
        h = (.004+.010*knee+.014*foot)*N(s[:, 0]*6+s[:, 1]*2, s[:, 1]*20, 3); k = A(*c)*(1+.06*N(s[:, 0]*60, s[:, 1]*60)[:, None]); front = np.clip(-q[:, 1]/.07, 0, 1)
        k = k+fade*(front*np.exp(-((y-.35)/.25)**2))[:, None]
        if patch is not None: k = mix(k, patch, soft(abs(y-.5)-.10, .01)*(front > .35))
        for i, c_ in enumerate(camo): k = mix(k, c_, np.clip((N(s[:, 0]*22+31*i, s[:, 1]*26+17*i, 2)-.35)/.12, 0, 1))
        return k, h
    return f


def panels(c, *parts):
    """Sleeve sewn of colours. parts: (colour, from, to) in metres along the arm, from the shoulder down."""
    def f(q, s, N):
        k, h = cloth(c, .010)(q, s, N)
        for c_, a, b in parts: k = mix(k, c_, soft(abs(s[:, 1]-(a+b)/2)-(b-a)/2, .004))
        return k, h
    return f


def fingerless(skin, c=(.10, .10, .11)): return lambda q, s, N: (mix(skin_only(skin)(q, s, N)[0], c, soft(s[:, 1]-.105, .004)), .003*soft(s[:, 1]-.105, .004))


def flesh(c): return lambda q, s, N: (A(*c)*(1+.05*N(s[:, 0]*25, s[:, 1]*25, 2))[:, None], np.zeros(len(q)))   # arms and calves


def hairline(a, long=False): return np.interp(a, (0, .5, .70, .85, 1.02, 1.15, 1.35, 1.6, 1.8, 2.2, np.pi), (.173, .172, .158, .128, .095, .080, .070, .065, .055, .046, .040) if long else (.173, .175, .172, .168, .145, .105, .088, .088, .060, .046, .040))   # height at an angle from the front: forehead, temple, in front of the ear, above it, nape


def short_hair(c):
    """Hair of a bare head, for its mesh and for the edge drawn on the skin. Strands run out from a whorl at the back of the crown."""
    def g(q, s, N):
        x, y = q[:, 0], q[:, 1]-.035; a = np.arctan2(x, -y)/(2*np.pi)*256; l = np.hypot(x, y)*9-q[:, 2]*9   # 256: the noise closes around the head
        k = .10*N(a*1.6+1.5*N(l*.5, a/8, 1), l, 3)+.05*N(a/4, l*.6, 2); return A(*c)*(1+k)[:, None], .0005*k/.09
    g.colour = c; return g


def bare(skin, f, at): return lambda q, s, N: [c+(k-c)*(m if k.ndim == 1 else m[:, None]) for m in [soft(s[:, 1]-at, .005)] for c, k in zip(flesh(skin.tone)(q, s, N), f(q, s, N))]   # cloth f down to `at` metres from the start of the limb, skin below


def neck(f):   # the face without the deep shade that a winter collar throws on the neck
    def g(q, s, N): k, h = f(q, s, N); return k/(1-.38*soft(q[:, 2]-.004-.25*np.clip(q[:, 1]+.05, 0, .1), .018))[:, None], h
    g.skin = f.skin; return g


def knit(c, cuff=.055, pattern=None, rib=.0075):
    def f(q, s, N):
        y = s[:, 1]; r = abs(np.sin(np.pi*s[:, 0]/rib)); v = np.sin(2*np.pi*(y/.0075+r)); k = np.broadcast_to(A(*c), (len(q), 3)).copy()
        if pattern is not None: k = pattern(k, s, y, N)
        k = k*(.86+.14*r)[:, None]*(1+.03*v)[:, None]*(1+.06*N(s[:, 0]*90, y*90, 1))[:, None]; return k, .0035*r+.006*soft(y-cuff, .008)+.002*N(s[:, 0]*16, y*16)
    return f


def melange(d): return lambda k, s, y, N: k+d*N(s[:, 0]*190, y*190, 1)[:, None]
def bands(cs, w=.022): return lambda k, s, y, N: np.array(cs, float)[((y+.006*np.sign(np.sin(s[:, 0]*260)))/w).astype(int).clip(0) % len(cs)]


def hair(c): return lambda q, s, N: (A(*c)*(1+.22*N(s[:, 0]*70, s[:, 1]*7, 3))[:, None], .004*N(s[:, 0]*55, s[:, 1]*6, 2))


def face(skin=(.84, .66, .56), brow=(.33, .24, .17), beard=0., moustache=0., lips=(.66, .42, .38), eyes=(.27, .30, .32), glasses=False, age=0., hair=None, fringe=1., soft_=0.):
    """Front view in metres: x to the side, z above the chin. Shape comes from the relief h (lit by the sky), colour from blood, pigment, hair and the shade in hollows; nothing is outlined. soft_: 1 = smooth face of a child."""
    def f(q, s, N):
        x0, y, z0 = q.T; u, w = np.arctan2(x0, .02-y)*.085, z0; fr = np.clip((-.012-y)/.016, 0, 1); sk = A(*skin); old = .35+age-.25*soft_; rough = 1-.6*soft_
        a, c = np.clip(N([3.5, 90.5], [7.5, 7.5], 1), -1.5, 1.5); x = x0*(1+.045*a)+.0016*N(u*24+3, w*24, 1); z = z0+.0020*c*np.clip((.085-z0)/.025, 0, 1)+.0013*N(u*24+40, w*24+9, 1); ax = abs(x)   # the noise of this person sets the width of the features and the height of the mouth, and makes the two sides differ by a millimetre or two
        G = lambda cx, cz, rx, rz: np.exp(-((ax-cx)/rx)**2-((z-cz)/rz)**2)*fr; line = lambda d, t: np.exp(-(d/t)**2); smooth = lambda e: (lambda c: c*c*(3-2*c))(np.clip(e, 0, 1))
        strand = lambda a, b, t: np.clip(.62+.55*N(u*a+t*w*a, w*b-t*u*b, 2), 0, 1)   # single hairs, leaning by t
        blot, mid, pore = N(u*28, w*28, 3), N(u*110+5, w*110, 2), N(u*1500, w*1500, 1)
        k = sk*(1+A(.020, .042, .046)*blot[:, None]+rough*A(.012, .030, .032)*mid[:, None]+rough*A(.018, .026, .028)*pore[:, None])
        k = mix(k, sk*(.98, .97, .88), .7*G(0, .150, .060, .026)); k = mix(k, sk*(.90, .93, .96), .55*rough*smooth((.060-z)/.035)*fr)   # forehead yellower, jaw cooler
        k = mix(k, sk*(1.03, .74, .70), (.36+.14*blot+.08*mid).clip(0, 1)*G(.043, .080, .024, .020)+(.58+.1*mid)*G(0, .076, .012, .011)+.35*G(.070, .095, .015, .030)+.22*G(0, .016, .016, .010))   # blood in cheeks, nose, ears and chin in the cold
        k = mix(k, sk*(.62, .48, .42), .55*np.clip((N(u*420+70, w*420, 1)-2.1)/.5, 0, 1)*rough)   # a few spots
        k = mix(k, sk*(.62, .52, .52), .60*G(.0300, .1185, .019, .0075)+.50*G(.0165, .1150, .0065, .0100)+.34*G(.031, .1015, .016, .0055)*(.6+old)+.26*G(.0155, .0880, .0080, .0200)+.42*G(0, .0630, .0130, .0040)+.34*G(0, .0355, .0170, .0045)+.26*G(.058, .058, .011, .026)*rough)   # hollows: sockets, sides of the nose, under nose and lip, below the cheekbone
        k = k*(1-.26*smooth((ax-.046)/.030)*fr)[:, None]; k = mix(k, np.minimum(sk*1.17+.03, 1), .26*G(0, .0880, .0060, .0200)+.34*G(0, .0735, .0060, .0050)+.38*G(.044, .0930, .012, .0060)+.30*G(0, .1420, .030, .0100)+.25*G(0, .0160, .010, .0060)+.35*G(.030, .1250, .014, .0022))   # where the sky is seen in the skin
        # nose: wings and nostrils
        k = mix(k, sk*(.60, .42, .39), .62*line(np.hypot((ax-.0105)/.0062, (z-.0722)/.0066)-1, .20)*(ax > .0105)*(z > .0665)*fr); k = mix(k, sk*(.25, .14, .13), .92*soft(np.hypot((ax-.0062)/.0040, (z-.0668-.10*(ax-.0062))/.0019)-1, .7)*fr)
        fold = ax-(.0165+.30*np.clip(.072-z, 0, .03)); m = smooth((z-.044)/.008)*smooth((.076-z)/.006)*fr; k = mix(k, sk*(.66, .52, .49), .62*old*line(fold, .0022)*m)
        h = .0022*G(.0105, .0715, .0050, .0050)-.0015*old*line(fold, .003)*m+.0016*G(0, .0545, .018, .0035)+.0024*G(0, .0445, .016, .0040)-.0012*G(0, .0600, .0032, .006)+.0018*G(.031, .1225, .018, .0040)-.0008*old*G(.031, .1020, .015, .0022)+.00022*rough*pore+.00025*mid
        wr = np.clip(age, 0, 1)*((line(z-.1385-.0012*np.sin(ax*90), .0010)+line(z-.1450-.0010*np.sin(ax*70+1), .0010))*(ax < .045)+sum(line(z-.1120-t*(ax-.047), .0008) for t in (-.55, -.05, .45))*smooth((ax-.047)/.003)*smooth((.061-ax)/.006)+line(z-.1010+.14*(ax-.031)-3.5*(ax-.031)**2, .0009)*(abs(ax-.031) < .014))*fr; k = mix(k, sk*(.64, .50, .47), .45*wr); h = h-.0006*wr   # wrinkles
        # beard: shade of the skin below, then single hairs
        if beard:
            e = smooth((.056+.55*np.clip(ax-.030, 0, 1)+.003*mid-z)/.022)*(z > -.012)*np.clip((.035-y)/.045, 0, 1)*(1-np.clip(1.5*G(0, .0490, .0235, .0075), 0, 1))*(1-.55*G(.019, .034, .007, .010)); e = np.maximum(e, .9*G(0, .0605, .024, .0038)*(beard > .3)); long = smooth((beard-.35)/.4)
            hairs = (1-long)*np.clip(.50+.40*N(u*1700, w*1300, 1)+.12*mid, 0, 1)+long*strand(900, 130, .25); k = mix(k, sk*(.55, .55, .58)*(1-long)+A(*brow)*.62*long, e*min(1, .55*beard+.45*long)); k = mix(k, A(*brow)*(.75+.60*long), e*hairs*min(1, .35+beard*.6)); h = h+.0016*long*e*hairs
        # lips, closed: the upper one in its own shade, the lower one catching light
        lw = .0245-.002*soft_; c = np.clip(1-(ax/lw)**2, 0, 1); part = .0495+.0008*np.cos(ax*300); up, lo = .0497+.0064*c**.75-.0014*line(x, .0035), .0493-.0078*c**.8; lip = soft(np.maximum(z-up, lo-z), .0024)*(c > 0)*fr; tone = A(*lips)*(1+.10*N(u*420, w*60, 1)*rough)[:, None]
        k = k+(np.where((z > part)[:, None], tone*(.80, .74, .74), tone)-k)*(.72*lip)[:, None]; k = mix(k, np.minimum(A(*lips)*1.28+.05, 1), .55*lip*G(0, .0452, .0110, .0017)); k = mix(k, sk*(.26, .13, .12), .88*line(z-part, .0008)*c**.25*fr); k = mix(k, sk*(.42, .28, .26), .6*G(lw, .0493, .0026, .0018))
        if moustache: e = np.clip((1-np.hypot((ax-.010)/.030, (z-.0590+.30*np.clip(ax-.010, 0, 1))/.0078))/.40, 0, 1)*fr; d = strand(900, 150, -.5); k = mix(k, A(*brow)*.68, moustache*.8*e); k = mix(k, np.minimum(A(*brow)*1.25, 1), moustache*e*d*.9); h = h+.002*moustache*e*(.6+.4*d)
        # eyes: lids, a wet grey ball in the shade of the upper lid, iris with a dark rim, one reflection of the sky
        ex = (ax-.0315)/.0148; o = np.clip(1-ex**2, 0, 1); top, bot = .1128+.0054*o**.75+.0006*ex, .1128-.0040*o**.9; eye = soft(np.maximum(z-top, bot-z), .0011)*(o > 0)*fr; dx, dz = ax-.0313, z-.1134; r = np.hypot(dx, dz)
        ball = mix(np.broadcast_to(A(.74, .70, .68), (len(q), 3)).copy(), (.66, .40, .37), smooth((abs(ex)-.55)/.5)*.7); iris = A(*eyes)*(1.05+.35*np.clip((.1134-z)/.004, -1, 1)+.20*np.sin(np.arctan2(dz, dx)*17)*(r > .003))[:, None]; iris = mix(iris, A(*eyes)*.30, smooth((r-.0044)/.0014)); d = soft(r-.0059, .0010)[:, None]; ball = ball+(iris-ball)*d
        ball = mix(ball, (.03, .03, .035), soft(r-.0023, .0009))*(1-.58*smooth((z-top+.0036)/.0034))[:, None]; ball = mix(ball, (.95, .96, .98), .9*soft(np.hypot(x-np.sign(x)*.0313+.0019, z-.1152)-.0011, .0009)); k = k+(ball-k)*eye[:, None]
        k = mix(k, np.minimum(sk*(1.05, .88, .84), 1), .55*line(z-bot+.0011, .0009)*(o > .05)*fr); k = mix(k, A(*brow)*.28, (.90-.25*soft_)*line(z-top-.0002, .0009+.0003*(ex > 0))*(o > .02)*fr); k = mix(k, A(*brow)*.5, .30*line(z-bot, .0006)*(ex > -.3)*(o > .05)*fr); k = mix(k, sk*(.50, .36, .34), .72*line(z-top-.0036-.0008*ex, .0010)*o**.6*fr); h = h+.0010*line(z-top-.0016, .0016)*(o > .05)*fr
        bx = (ax-.033)/.0225; e = np.clip((1-np.hypot(bx, (z-.1292-.0032*(1-(bx-.35)**2))/(.0044-.0014*bx)))/.50, 0, 1)*fr; k = mix(k, sk*.45+A(*brow)*.45, .55*e); k = mix(k, A(*brow)*.80, (1-.25*soft_)*np.sqrt(e)*np.clip(.55+.75*N(ax*900-z*700, z*420+ax*200, 1), 0, 1))
        if glasses: r = np.hypot((ax-.032)/1.15, z-.110); k = mix(k, (.09, .09, .10), (soft(abs(r-.0195)-.0008, .0010)+soft(abs(z-.114)-.0010, .0010)*((ax < .012) | (ax > .052)))*(y < .04)); k = mix(k, (.88, .91, .95), .16*soft(r-.0185, .001)*soft(abs(x+z-.110-np.sign(x)*.026)-.004, .004)*fr)
        side = np.clip(soft(np.maximum(.058+.9*np.clip(.05-y, 0, 1)-z, -.018-y)+.0035*mid, .012)+np.clip((z-.150)/.008, 0, 1)*(fringe > .9), 0, 1); tint = A(*(brow if hair is None else hair))*(.60+.62*strand(300, 42, .1))[:, None]; k = k+(tint-k)*(.92*side)[:, None]
        m = soft(fringe-z-.06*ax+.005*N(u*120, w*20, 2), .006)[:, None]; k = k+(tint-k)*m
        e = np.hypot((y-.010)/.016, (z-.100)/.032); k = mix(k, sk*(.97, .84, .80), soft(e-1, .2)); k = mix(k, sk*(.52, .36, .33), .7*soft(np.hypot((y-.007)/.006, (z-.098)/.016)-1, .6)); k = mix(k, sk*(.66, .48, .45), .5*line(e-.78, .07)*(y > .004)); h = h+.004*soft(e-1, .25)*(1-.8*soft(e-.72, .25))
        return k*(1-.50*soft(z-.004-.25*np.clip(y+.05, 0, .1), .018))[:, None], h
    return f


def text(lines, size=(.26, .24), px=256):
    """Mask (n,) of lines of text in a field centred on x = 0, z = 0. lines: (text, height share, centre share from the top)."""
    im = Image.new('L', (px, int(px*size[1]/size[0]))); d = ImageDraw.Draw(im)
    for t, h, c in lines:
        fo = ImageFont.load_default(h*im.height*1.3)
        while d.textlength(t, font=fo) > px*.98: fo = ImageFont.load_default(fo.size*.95)
        d.text((px/2, c*im.height), t, 255, fo, 'mm', stroke_width=max(1, int(fo.size/22)))
    m = np.asarray(im)/255.
    return lambda x, z: map_coordinates(m, ((.5-z/size[1])*im.height, (.5+x/size[0])*px), order=1, cval=0)


def vest(c, under, bands_=(), back=(), front=(), ink=(.08, .08, .09), z0=.86, grey=(.74, .76, .76), edge=None, wide=()):
    """Hi-vis vest painted over the jacket `under`: open V at the neck, zip, reflective bands, text on the back and the chest. front: small, on the left chest; wide: across the whole chest, split by the zip."""
    tb, tf, tw = text(back), text(front, (.11, .07)), text(wide, (.33, .06)); edge = A(*c)*.8 if edge is None else edge
    def f(q, s, N):
        x, y, z = q.T; k0, h0 = under(q, s, N); k = A(*c)*(1+.03*N(s[:, 0]*20, s[:, 1]*20))[:, None]; h = .007*N(s[:, 0]*5, s[:, 1]*9, 3)+.006*abs(N(s[:, 0]*9+s[:, 1]*6, s[:, 1]*5, 2)); fr = y < 0
        for b in bands_: m = soft(abs(z-b)-.024, .003); k = mix(k, grey, m*(.94+.06*N(s[:, 0]*50, z*50)))
        k = mix(k, ink, tb(-x, z-1.27)*~fr); k = mix(k, ink, tf(x-.09, z-1.31)*fr); k = mix(k, ink, tw(x, z-1.285)*fr); k = k*(1-.5*soft(abs(x)-.004, .003)*fr)[:, None]
        d = np.maximum(np.maximum(z-1.50, z0-z), np.where(fr, (z-1.36)-abs(x)*1.9, -1.))
        k = mix(k, edge, soft(abs(d+.006)-.005, .003)); m = soft(d, .004); return k0+(k-k0)*m[:, None], h0+(h+.012-h0)*m
    return f


def strapped(base, kind, c=(.06, .06, .07)):
    """Straps drawn over clothes: 'pack' two shoulder straps, 'cross' one band from the left shoulder to the right hip."""
    def f(q, s, N):
        k, h = base(q, s, N); x, y, z = q.T
        d = np.maximum(abs(abs(x)-.108+.10*(z-1.35)-2.2*np.clip(1.20-z, 0, 1)**1.5)-.019, 1.0-z) if kind == 'pack' else abs(x*.86-(z-1.24)*.50)-.010
        if kind == 'pack': d = np.where(y < 0, d, 1)
        m = soft(d, .004); return mix(k, c, m), h*(1-m)+.014*m
    return f


def boots(c, sole=(.10, .09, .08), lace=(.35, .33, .30)):
    def f(q, s, N):
        k = mix(A(*c)*(1+.10*N(s[:, 0]*40, s[:, 1]*40))[:, None], sole, soft(q[:, 2]-.022, .005)); fr = (abs(q[:, 0]) < .018) & (q[:, 1] < -.03) & (q[:, 2] > .05); return mix(k, lace, .8*fr*(np.sin(q[:, 2]*700+q[:, 1]*500) > .2)), .002*N(s[:, 0]*20, s[:, 1]*20)
    return f


def trainers(c, sole=(.88, .88, .86), sock=(.84, .84, .83)): return lambda q, s, N: (mix(boots(c, sole, (.9, .9, .88))(q, s, N)[0], sock, soft(.100-q[:, 2], .006)), .002*N(s[:, 0]*20, s[:, 1]*20))


def backpack(c, trim=(.55, .08, .06)):
    def f(q, s, N):
        x, y, z = q.T; k = A(*c)*(1+.08*N(s[:, 0]*50, s[:, 1]*50))[:, None]; back = y > .2; h = .006*N(s[:, 0]*6, s[:, 1]*8); e = np.maximum(abs(x)-.095, abs(z-1.15)-.085); h = h+.014*soft(e, .012)*back
        k = k*(1-.5*soft(abs(e)-.002, .003)*back-.5*soft(abs(z-1.33-.3*(.02-x*x))-.003, .003))[:, None]; return mix(k, trim, soft(np.hypot(x/.032, (z-1.405)/.010)-1, .3)*back), h
    return f


def phone(q, s, N): k = np.broadcast_to(A(.05, .05, .06), (len(q), 3)).copy(); k = mix(k, (.42, .50, .56), soft(np.maximum(abs(q[:, 0])-.9, abs(q[:, 2])-.86), .05)*(q[:, 1] > .99)); return mix(k, (.25, .25, .28), soft(np.maximum(abs(q[:, 0]-.7)-.16, abs(q[:, 2]-.5)-.32), .05)*(q[:, 1] < -.99)), np.zeros(len(q))


def paper(q, s, N):
    """Form on a board: white sheet with lines of writing on the side to the eyes, brown board behind."""
    x, y, z = q.T; k = np.broadcast_to(A(.88, .88, .86), (len(q), 3)).copy(); k = mix(k, (.45, .47, .55), .7*(abs(x) < .78)*(abs(z) < .8)*(np.sin(z*30) > .55)*(N(x*9+3, np.round(z*4.77)*7, 1) > -.6)*(y > .99)); return mix(k, (.36, .25, .16), y < .99), np.zeros(len(q))


# --- poses: wrists (x, y, z), direction of the hand, pole of the elbow, for the right (-X) and the left (+X) arm; None = hand in the pocket
POSE = dict(
    film=(((-.085, -.335, 1.50), (.25, -.15, 1), (-.42, -.16, 1.05)), ((.085, -.335, 1.50), (-.25, -.15, 1), (.42, -.16, 1.05))),
    pockets=(((-.185, -.115, .985), None, (-.50, .22, 1.15)), ((.185, -.115, .985), None, (.50, .22, 1.15))),
    coat_pockets=(((-.190, -.135, .93), None, (-.46, .25, 1.15)), ((.190, -.135, .93), None, (.46, .25, 1.15))),
    folded=(((.160, -.185, 1.190), None, (-.52, -.10, 1.0)), ((-.150, -.190, 1.165), None, (.52, -.10, 1.0))),
    phone_low=(((-.045, -.300, 1.20), (.35, -.55, .6), (-.40, .10, 1.0)), ((.185, -.115, .985), None, (.50, .22, 1.15))),
    joined=(((-.055, -.245, .965), (.65, -.15, -.75), (-.50, .12, 1.1)), ((.060, -.235, .985), (-.65, -.25, -.70), (.50, .12, 1.1))),
    cup=(((-.088, -.290, 1.20), (.16, -.20, 1), (-.42, .10, 1.0)), ((.088, -.290, 1.20), (-.16, -.20, 1), (.42, .10, 1.0))),
    wave=(((-.400, -.120, 1.77), (-.10, -.12, 1), (-.70, .05, 1.35)), ((.185, -.115, .985), None, (.50, .22, 1.15))),
    radio=(((-.120, -.215, 1.455), (.28, .02, 1), (-.45, -.10, 1.05)), ((.185, -.115, .985), None, (.50, .22, 1.15))),
    pole=(((-.300, -.110, .90), (.05, -.25, -1), (-.55, .25, 1.15)), ((.205, -.270, 1.150), (-1, -.30, .05), (.52, .02, 1.0))),
    notes=(((-.125, -.300, 1.218), (.55, -.70, .25), (-.46, .10, 1.0)), ((.130, -.260, 1.100), (-.60, -.62, .30), (.46, .10, 1.0))),
    hand_over=(((-.200, -.455, 1.190), (.10, -1, -.05), (-.45, .05, .95)), ((.185, -.215, 1.060), (-.65, -.55, .10), (.50, .15, 1.0))),
    camera=None,   # follows the head, see build()
    down=(((-.270, -.050, .87), (.05, -.15, -1), (-.45, .30, 1.1)), ((.270, -.050, .87), (-.05, -.15, -1), (.45, .30, 1.1))))

CUT = dict(   # torso rings: height, half width, half depth, shift to the back
    jacket=((.845, .188, .138, .005), (.875, .208, .158, .005), (1.06, .208, .160, .000), (1.24, .218, .164, .004), (1.36, .208, .154, .010), (1.430, .176, .130, .014), (1.480, .130, .106, .014), (1.512, .094, .092, .006), (1.580, .084, .088, -.002)),
    coat=((.600, .222, .178, .004), (.630, .230, .184, .002), (.90, .212, .164, .000), (1.07, .198, .152, .000), (1.24, .208, .156, .004), (1.36, .198, .148, .010), (1.430, .168, .124, .014), (1.480, .124, .100, .014), (1.512, .090, .088, .006), (1.570, .082, .086, .000)),
    tee=((.835, .176, .134, .005), (.865, .190, .148, .003), (1.06, .182, .142, .000), (1.24, .198, .150, .004), (1.36, .196, .142, .010), (1.425, .166, .116, .014), (1.468, .110, .092, .014), (1.492, .077, .076, .010), (1.500, .073, .072, .008)))


def build(pose='pockets', cut='jacket', slim=1., scale=1., head=1., look=(0, 0, 0), lean=(0, 0, 0), shift=0., feet=((-.115, 0., -12), (.115, 0., 12)), jacket=None, sleeve=None, legs=None, shoes=None, skin=None, glove=None,
          hat=None, pom=None, peak=None, hood=None, hood_up=False, form=None, long_hair=None, scarf=None, pack=None, bag=None, item=None, crop=None, closed=None, shorts=False):
    """crop: hair in place of a hat. closed: the head keeps the rings of a raised hood, so its texture stays in place. shorts: bare calves."""
    closed, tee = hood_up if closed is None else closed, cut == 'tee'; b = Person(); z0 = .93; R = rot(*lean); sh = A(shift, 0, 0)
    body = lambda p: ((np.asarray(p, float)-(0, 0, z0)) @ R.T)+(0, 0, z0)+sh*np.clip(np.asarray(p, float)[..., 2:]/z0, 0, 1)
    # torso: 12 sides, closed below and inside the collar
    t = [ellipse(12, w*slim, d*slim, (0, y, z), p=2.45 if z < 1.48 else 2.) for z, w, d, y in CUT[cut]]
    for r in t[-2:]: r[:, 2] -= np.clip(-r[:, 1]/.09, 0, 1)*.030   # the collar is lower at the chin
    low = t[0].mean(0); b.loft('torso', [*t, t[-1]*(.80, .80, 1)-(0, 0, .050)], body, jacket, tip0=low+(0, 0, .03), tip1=(0, 0, 1.50))   # the inside of the collar is closed: back faces are not drawn
    # legs and boots
    for i, (x, y, turn) in enumerate(feet):
        sg, n = (-1, 1)[i], 'rl'[i]; hip = A(sg*.088, .006, .93)+sh; an = A(x, y+.012, .085); M = rot(0, turn); kn, _ = elbow(hip, an, .427, .424, hip*.5+an*.5+M @ A(0, -1, 0)); top = hip if cut != 'coat' else hip+(kn-hip)*.55
        pts = [top, top+(kn-top)*.5, kn+(hip-kn)*.10, kn+(an-kn)*.14, kn+(an-kn)*.60, an]; side = M @ A(0, -1, 0); g = limb(pts, [.086, .090, .074, .054, .056, .040] if shorts else [.086 if tee else .100, .088, .068, .066, .064, .068] if cut != 'coat' else [.074, .072, .066, .064, .063, .067], side); hips = (g-an) @ M
        b.loft(f'leg_{n}', g, paint=lambda q, s, N, c=an, M=M: legs((q-c) @ M, s, N))
        o = lambda w, f, ba, z: np.array([(w*np.sin(a), -np.cos(a)*(f if np.cos(a) > 0 else ba), z) for a in np.arange(8)/8*2*np.pi])   # outline of the sole, starts at the toe
        sole, mid, top_, leg_ = o(.050, .190, .085, 0.), o(.053, .192, .088, .030), o(.046, .125, .080, .088), o(.050, .055, .062, .135)*((.84, .84, .9) if tee else 1); mid[[1, 7]] *= (1.25, 1.04, 1); sole[[1, 7]] *= (1.25, 1.04, 1); top_[:, 2] -= np.clip(-top_[:, 1]-.05, 0, 1)*.25
        b.loft(f'boot_{n}', [sole, mid, top_, leg_], lambda q, M=M, x=x, y=y: q @ M.T+(x, y, 0), shoes)
    # the head has its own frame; hands that hold a camera follow it
    N_ = body(A(0, -.006, 1.500)[None])[0]; HR = R @ rot(*look); on = lambda p: N_+(np.asarray(p, float)*head) @ HR.T+HR @ A(0, -.012, .060)
    world = pose == 'camera'; arms = POSE[pose]
    if world: cam = on(A(.012, -.155, .106)[None])[0]; arms = ((cam+HR @ A(-.112, .020, -.110), HR @ A(.30, -.22, .9), (-.50, -.05, 1.0)), (cam+HR @ A(.062, -.075, -.130), HR @ A(-.20, -.10, 1), (.36, -.25, 1.0)))
    # arms and hands
    for i, (wr, hd, pole) in enumerate(arms):
        sg, n = (-1, 1)[i], 'rl'[i]; wr = A(*wr)
        if tee and hd is None and pose != 'folded': wr, hd = A(sg*.196, -.085, .885), (-sg*.22, -.10, -1)   # no pockets in a T-shirt: the hand goes into those of the trousers
        up = .03 if wr[2] > 1.4 else 0; S = body(A(sg*.168*slim, .012, 1.385+up)[None])[0]; E, Wr = elbow(S, wr if world else body(wr[None])[0], .275, .255, body(A(*pole)[None])[0]); a, f = unit(E-S), unit(Wr-E)
        pts = [S+R @ A(-sg*.080, 0, .046), S+R @ A(-sg*.022, 0, .014), S+a*.055, S+a*.13, E-a*.035, E+f*.035, E+f*.15, Wr]; g = limb(pts, [.046, .062, .070, .065, .050, .046, .043, .030] if tee else [.048, .066, .077, .073, .066, .064, .058, .047], np.cross(a, f) if np.linalg.norm(np.cross(a, f)) > .05 else A(1, 0, 0))
        b.loft(f'arm_{n}', g, paint=sleeve or jacket, tip1=Wr-f*.012)
        if hd is None: continue
        d = unit(A(*hd)) if world else unit(R @ A(*hd)); side = unit(np.cross(d, f)) if np.linalg.norm(np.cross(d, f)) > .2 else A(1, 0, 0); c = np.cross(side, d); w = glove or skin_only(skin)
        b.loft(f'hand_{n}', limb([Wr-f*.02, Wr+d*.045, Wr+d*.095, Wr+d*.135+c*.012], [(.024, .027), (.022, .043), (.019, .041), (.016, .036)], side, 6, 1), paint=w, tip1=Wr+d*.150+c*.020)
    # head: everything on it shares its frame
    r = np.array([head_ring(h[0], rise=h[5]) for h in HEAD[:None if closed else 13 if crop else 12]]); b.loft('head', r, lambda q: on(q-np.c_[0*q[:, 0], relief(q, **(form or {})), 0*q[:, 0]]), skin, u=FACE_U, tip1=(0, .004, .228) if closed else None, dense=FACE_V)   # under a hat the top is never seen
    if hat and not hood_up:
        low, slack = head_ring(.146-(.062 if not long_hair else .052)*BACK**.8, .0055), A(0, .006, 0)   # knitted hat: follows the skull, cuff turned up, a little slack at the crown
        cap = [low, low*(1.035, 1.035, 1)+(0, 0, .010), head_ring(.146-.062*BACK**.8+.046, .0125)*(1, 1, 0)+(0, 0, 1)*(.146-.050*BACK**.8+.046)[:, None], head_ring(.198-.012*BACK, .0130, grow=1.02)+slack*.6, head_ring(.216, .0150, grow=1.06)+slack+(0, 0, .006), head_ring(.216, .004, grow=.62)+slack+(0, 0, .022)]
        b.loft('hat', cap, on, hat, u=HEAD_U, tip1=(0, .010, .246))
        if pom: b.loft('pom', [ellipse(6, r_, r_, (0, .014, .258+z_)) for z_, r_ in ((-.022, .030), (.006, .040), (.030, .026))], on, pom, tip0=(0, .014, .222), tip1=(0, .014, .300))
        if peak:   # of a cap, over the forehead: a thin tongue, curved down at the sides
            o = lambda y, w, t, z: np.array([(w*np.cos(a), y, z-5*(w*np.cos(a))**2+t*np.sin(a)) for a in np.arange(8)/8*2*np.pi])[::-1]
            b.loft('pom', [o(-.070, .068, .006, .160), o(-.120, .062, .006, .156), o(-.150, .040, .005, .149)][::-1], on, peak, tip0=(0, -.158, .146))
    if crop:   # hair: starts a little inside the edge that is drawn on the head, so no border of the mesh lies on skin; above the temples a dome
        line = hairline(abs(PHI), bool(long_hair))+.010; b.brim = 1.; low = np.arcsin((np.maximum(line+.022, .150)-.150)/.093)   # the dome: a quarter of an ellipse, rows at equal shares of what is left of it
        dome = lambda t, o: head_ring(.150, o)*A(1, 1, 0)*np.cos(t)[:, None]+A(0, 0, 1)*(.150+.093*np.sin(t))[:, None]; over = lambda z, o: np.where((z > .150)[:, None], dome(np.arcsin((np.maximum(z, .150)-.150)/.093), o), head_ring(z, o))
        b.loft('hat', [head_ring(line, .0005), over(line+.012, .0040), *(dome(low+(np.pi/2-low)*t, o) for t, o in ((0, .0075), (.33, .0095), (.62, .0105), (.84, .0110)))], on, crop, u=HEAD_U, tip1=(0, .006, .2440))
    if hood_up:
        e = lambda y, w, h, c: ellipse(10, h, w, (0, y, c), (0, 0, 1), (1, 0, 0), 2.2); b.loft('extra', [e(-.040, .068, .092, .112), e(-.088, .083, .118, .112), e(-.060, .102, .138, .112), e(.030, .112, .150, .108), e(.105, .080, .118, .090)], on, hood, tip1=(0, .135, .075))
    elif hood: b.loft('extra', [ellipse(7, .045, .050, (-.105, .070, 1.500), (0, 1, 0), (0, 0, 1)), ellipse(7, .062, .070, (-.050, .100, 1.505), (0, 1, 0), (0, 0, 1)), ellipse(7, .062, .070, (.050, .100, 1.505), (0, 1, 0), (0, 0, 1)), ellipse(7, .045, .050, (.105, .070, 1.500), (0, 1, 0), (0, 0, 1))], body, hood, tip0=(-.125, .040, 1.500), tip1=(.125, .040, 1.500))
    if long_hair:
        o = lambda z, w, y0, y1: ellipse(8, w, (y1-y0)/2, (0, (y0+y1)/2, z), p=2.4); b.loft('extra', [o(-.20, .075, .045, .100), o(-.10, .098, -.010, .125), o(.01, .092, -.030, .106), o(.105, .068, -.045, .084)], on, long_hair, tip0=(0, .08, -.235))
    if scarf: b.loft('pack', [ellipse(10, w, d, (0, y, z)) for z, w, d, y in ((1.475, .110, .105, -.004), (1.495, .135, .128, -.006), (1.535, .128, .122, -.008), (1.565, .096, .098, -.008))], body, scarf)
    if pack: b.loft('pack', [ellipse(8, w, d, (0, y, z), p=3.5) for z, w, d, y in ((1.00, .125, .050, .215), (1.04, .150, .078, .235), (1.30, .145, .075, .235), (1.43, .100, .045, .210))], body, pack, tip0=(0, .21, .995), tip1=(0, .20, 1.455))
    if bag: b.box('prop', (-.105, -.195*slim, 1.02), (.20, .065, .135), rot(0, -14, 4), bag, body)
    if item == 'phone': b.box('prop', body(A(0, -.385, 1.60)[None])[0], (.155, .010, .075), R, phone)
    if item == 'phone_low': b.box('prop', body(A(-.015, -.375, 1.275)[None])[0], (.075, .010, .150), R @ rot(48, 0, 0), phone)
    if item == 'cup': b.loft('prop', [ellipse(8, r_, r_, (0, -.325, z_)) for z_, r_ in ((1.235, .029), (1.335, .038), (1.337, .041), (1.355, .039))], body, lambda q, s, N: (mix(np.broadcast_to(A(.80, .77, .71), (len(q), 3)).copy(), (.12, .11, .11), soft(1.338-q[:, 2], .003)), np.zeros(len(q))), tip0=(0, -.325, 1.235), tip1=(0, -.325, 1.357))
    if item == 'pole': b.box('prop', A(.125, -.262, .70), (.028, .028, 1.40), np.eye(3), lambda q, s, N: (A(.74, .58, .38)*(1+.10*N(q[:, 0]*3, q[:, 2]*4))[:, None], np.zeros(len(q))))   # stands on the ground, so it does not lean with the body
    if item in ('notepad', 'clipboard'): w, l = (.135, .190) if item == 'notepad' else (.225, .310); b.box('prop', body(A(.015, -.385, 1.185)[None])[0], (w, .012, l), R @ rot(52, 0, 0), paper)
    if item == 'card': b.box('prop', body(A(-.180, -.635, 1.195)[None])[0], (.100, .006, .210), R @ rot(70, 8, 0), lambda q, s, N: (np.maximum(paper(q*A(1, 0, 1)+A(0, 1, 0), s, N)[0], .25), np.zeros(len(q))))
    if item == 'radio':
        b.box('prop', body(A(-.080, -.178, 1.570)[None])[0], (.055, .034, .125), R, plain((.07, .07, .08))); b.loft('pom', [ellipse(5, r_, r_, (-.100, -.178, z_)) for z_, r_ in ((1.625, .008), (1.70, .006))], body, plain((.06, .06, .06)), tip1=(-.100, -.178, 1.705))
    if item == 'camera':
        M = HR; b.box('prop', cam, (.135, .060, .095), M, plain((.07, .07, .075))); g = [ellipse(8, r_, r_, cam+M @ A(0, -.030-l, -.004), M @ A(0, 0, 1), M @ A(1, 0, 0))[::-1] for l, r_ in ((0, .036), (.10, .040), (.15, .046))]
        b.loft('pom', g, paint=lambda q, s, N: (mix(np.broadcast_to(A(.08, .08, .085), (len(q), 3)).copy(), (.30, .30, .31), (abs(s[:, 1]-.07) < .006)), .002*np.sign(np.sin(s[:, 1]*400))), tip1=cam+M @ A(0, -.165, -.004))
    return b, scale


def skin_only(f): return lambda q, s, N: (A(*f.skin)*(1+.03*N(s[:, 0]*50, s[:, 1]*50))[:, None]*(1-.12*(np.sin(s[:, 0]*420) > .75)*(s[:, 1] > .09))[:, None], np.zeros(len(q)))


def shade(b, seed, dirs=96, cell=.011):
    """Texture of a person: painters, then light of an overcast sky with everything that hides it, sampled on `dirs` directions with one depth picture each."""
    P, Q, S, UV = (np.concatenate(x) for x in (b.P, b.Q, b.S, b.UV)); F = np.concatenate(b.F); N = Noise(seed)
    key = np.unique(np.c_[np.repeat(np.arange(len(b.part)), [p[1] for p in b.part]), np.round(P*2e4)], axis=0, return_inverse=True)[1].ravel(); fn = np.cross(P[F[:, 1]]-P[F[:, 0]], P[F[:, 2]]-P[F[:, 0]]); vn = np.zeros((key.max()+1, 3))
    for i in range(3): np.add.at(vn, key[F[:, i]], fn)
    vn = vn[key]; vn /= np.linalg.norm(vn, axis=1)[:, None]+1e-12
    owner = np.full((H, W), -1); M = np.zeros((H, W, 11)); tri_part = np.repeat(np.arange(len(b.part)), [p[0] for p in b.part])
    for t, f in enumerate(F):
        q = UV[f]; x0, y0 = np.floor(q.min(0)-1).astype(int).clip(0); x1, y1 = np.ceil(q.max(0)+1).astype(int); gx, gy = np.meshgrid(np.arange(x0, min(x1, W))+.5, np.arange(y0, min(y1, H))+.5); d = np.linalg.det(np.c_[q, np.ones(3)])
        if abs(d) < 1e-6: continue
        w = np.stack([((q[(i+1) % 3, 0]-gx)*(q[(i+2) % 3, 1]-gy)-(q[(i+2) % 3, 0]-gx)*(q[(i+1) % 3, 1]-gy))/d for i in range(3)], 2); m = (w > -.02).all(2); iy, ix = np.nonzero(m); w = w[m]
        owner[iy+y0, ix+x0] = tri_part[t]; M[iy+y0, ix+x0] = w @ np.c_[P, Q, S, vn][f]
    on = owner >= 0; col, h = np.zeros((H, W, 3)), np.zeros((H, W))
    same = [on & (np.roll(owner, 1, ax) == owner) & (np.roll(owner, -1, ax) == owner) for ax in (0, 1)]; G = [np.where((same[ax] & (np.abs(d := np.gradient(M, axis=ax))[..., 3:6].max(2) < .02))[..., None], d, 0) for ax in (0, 1)]
    for i, (_, _, paint) in enumerate(b.part):   # four samples per pixel: eyelids and hairs are thinner than one
        m = owner == i
        if m.any(): col[m], h[m] = (sum(x)/4 for x in zip(*[paint(p[:, 3:6], p[:, 6:8], N) for a in (-.25, .25) for c in (-.25, .25) for p in [M[m]+a*G[0][m]+c*G[1][m]]]))
    n = M[..., 8:11]/(np.linalg.norm(M[..., 8:11], axis=2)[..., None]+1e-9); h = gaussian_filter(h, .6); g = np.zeros_like(n)
    for ax in (0, 1):   # slope of the painted height along the surface bends the normal
        T = np.gradient(M[..., :3], axis=ax); l = (T**2).sum(2); ok = same[ax] & (l > 1e-10) & (l < 4e-4); g += np.where(ok, np.gradient(h, axis=ax)/np.maximum(l, 1e-10), 0)[..., None]*T
    l = np.linalg.norm(g, axis=2)[..., None]; n = n-g*np.minimum(1, 1.1/np.maximum(l, 1e-9)); n /= np.linalg.norm(n, axis=2)[..., None]+1e-9
    i = np.arange(dirs)+.5; z = 1-2*i/dirs; a = np.pi*(1+5**.5)*i; D = np.c_[np.cos(a)*np.sqrt(1-z*z), np.sin(a)*np.sqrt(1-z*z), z]; X, nn = M[on][:, :3], n[on]; L = np.zeros(len(X)); full = 0.
    for d in D:
        sky = .55+.45*d[2] if d[2] > 0 else .20; full += max(d[2], 0)*sky; e1 = unit(np.cross(d, (.3, .5, .81))); e2 = np.cross(d, e1); B = np.c_[e1, e2, d]; p = P @ B; o = p[:, :2].min(0)-cell; size = np.ceil((p[:, :2].max(0)-o)/cell).astype(int)+2; Z = np.full(size, -9.)
        for q in p[F]:
            c = (q[:, :2]-o)/cell; lo, hi = np.floor(c.min(0)).astype(int), np.ceil(c.max(0)).astype(int)+1; gx, gy = np.mgrid[lo[0]:hi[0], lo[1]:hi[1]]+.5; (ax, ay), (bx, by), (cx, cy) = c; k = (bx-ax)*(cy-ay)-(cx-ax)*(by-ay)
            if abs(k) < 1e-4: continue
            u = ((gx-ax)*(cy-ay)-(cx-ax)*(gy-ay))/k; v = ((bx-ax)*(gy-ay)-(gx-ax)*(by-ay))/k; m = (u >= 0) & (v >= 0) & (u+v <= 1); zz = np.where(m, q[0, 2]+u*(q[1, 2]-q[0, 2])+v*(q[2, 2]-q[0, 2]), -9); s = Z[lo[0]:hi[0], lo[1]:hi[1]]; np.maximum(s, zz[:s.shape[0], :s.shape[1]], out=s)
        x = X @ B; j = np.clip(((x[:, :2]-o)/cell).astype(int), 0, size-1); free = Z[j[:, 0], j[:, 1]] < x[:, 2]+.022; L += np.maximum(nn @ d, 0)*sky*np.where(free, 1, .12)
    light = np.zeros((H, W)); light[on] = L/full; c = h-gaussian_filter(h, 5); light *= np.clip(1+22*np.where(on, c, 0), .6, 1.25)
    out = (np.clip(col, 0, 1)**2.2*(light*1.25)[..., None]).clip(0, 1)**(1/2.2); i = distance_transform_edt(~on, return_indices=True)[1]; out = out[i[0], i[1]]   # colour runs on past the edge of every panel, so small mips stay clean
    return P, UV, F, out


def between(x, keep, ring=False):
    """Matrix that rebuilds the values at all x from those at x[keep]; ring: the last one is the first one again."""
    M = np.stack([np.interp(x, x[keep], e) for e in np.eye(len(keep))], 1)
    if ring: M[:, 0] += M[:, -1]; M = M[:-1, :-1]
    return M


def light(b, goal):
    """The same person with about `goal` triangles. Takes rows and columns out of the lofts, always the one that changes the shape least per triangle saved, and moves the rest so that the volume stays. Distances are measured at equal places of the texture, so the picture does not slide."""
    part, at = [], 0; brim = min((b.Q[i][:, 2].min() for i, g in b.grid.items() if g[0] == 'hat'), default=.16) if b.brim is None else b.brim   # under a raised hood: the hair above the forehead
    for i, (_, n, _) in enumerate(b.part):
        if i in b.grid:
            panel, k, t0, t1 = b.grid[i]; p, uv = b.P[i].reshape(-1, k, 3), b.UV[i].reshape(-1, k, 2); u, t = uv[0, :, 0], -uv[:, 0, 1]
            a = np.linalg.norm(np.gradient(p, axis=0), axis=2)*np.linalg.norm(np.gradient(p, axis=1), axis=2)*(3 if panel in ('head', 'hat') else 1)
            part.append([p, uv, u, t, a[:, :-1], t0, t1, list(range(len(t))), list(range(k)), 3 if panel[:4] == 'hand' else 2+(t0 and t1), b.Q[i].reshape(-1, k, 3)[:, 0, 2] > brim+.005 if panel == 'head' else None, {'head': -1, 'hat': 0}.get(panel) if b.brim == 1 else None])   # last: the edge of a bare head and of its hair that must stay in place, or the forehead opens between them; fewest rows: a hand of two is a spike
        else: part.append(None)
    def fit(q, rows, cols):
        p, _, u, t, a, t0, t1, *_ = q; R, C = between(t, rows), between(u, cols, True); Y = np.einsum('jkc,lk->jlc', p[:, :-1], np.linalg.pinv(C)); e = q[11]
        if e is None: X = np.einsum('ij,jkc,lk->ilc', np.linalg.pinv(R), p[:, :-1], np.linalg.pinv(C))
        else: m = np.arange(len(rows)) != e % len(rows); X = np.empty((len(rows), *Y.shape[1:])); X[e] = Y[e]; X[m] = np.einsum('ij,jlc->ilc', np.linalg.pinv(R[:, m]), Y-R[:, e][:, None, None]*Y[e])
        for on, j in ((t0, 0), (t1, -1)):
            if on: X[j] = X[j].mean(0)
        X[..., 2] = X[..., 2].clip(p[..., 2].min(), p[..., 2].max()); return X, (np.linalg.norm(np.einsum('ij,jkc,lk->ilc', R, X, C)-p[:, :-1], axis=2)*a).sum()
    count = lambda q, rows, cols: (len(cols)-1)*(2*(len(rows)-1)-q[5]-q[6])
    def best(q):
        rows, cols = q[7:9]; n, e = count(q, rows, cols), fit(q, rows, cols)[1]; out = []
        if len(rows) > q[9]: out += [(rows[:j]+rows[j+1:], cols) for j in range(1, len(rows)-1)]
        if len(cols) > (5 if len(q[2]) > 7 else 4): out += [(rows, cols[:j]+cols[j+1:]) for j in range(1, len(cols)-1)]
        return min(((fit(q, *o)[1]-e)/(n-count(q, *o)), *o) for o in out) if out else None
    total = lambda: sum(len(b.F[i]) if q is None else count(q, *q[7:9]) for i, q in enumerate(part)); step = [q and best(q) for q in part]
    while total() > goal and any(step): i = min((i for i, x in enumerate(step) if x), key=lambda i: step[i][0]); part[i][7:9] = step[i][1:]; step[i] = best(part[i])
    P, UV, F = [], [], []
    for i, q in enumerate(part):
        if q is None: p, uv, f = b.P[i], b.UV[i], b.F[i]-sum(x[1] for x in b.part[:i])
        else:
            X = fit(q, *q[7:9])[0]
            if q[10] is not None: m = q[10][q[7]]; X[m] += (.45 if brim == .16 else .15)*(X[m].mean(1, keepdims=True)-X[m])   # the skull under the hat or hood: flat sides of both must not cross
            p, uv, f = np.concatenate([X, X[:, :1]], 1).reshape(-1, 3), q[1][np.ix_(*q[7:9])].reshape(-1, 2), skin_of(len(q[7]), len(q[8]), q[5], q[6])
        P.append(p); UV.append(uv); F.append(f+at); at += len(p)
    return np.concatenate(P), np.concatenate(UV), np.concatenate(F)


def someone(fn, skin, **k): f = fn(skin=skin, **k); f.skin = skin; return f


BLACK, CHAR, NAVY, OLIVE, JEANS, DARK = (.135, .14, .155), (.25, .255, .275), (.13, .18, .34), (.33, .33, .22), (.22, .28, .38), (.16, .16, .18)
ORANGE, LIME = (1., .40, .06), (.52, .93, .18)
S1, S2, S3, S4 = (.86, .68, .58), (.82, .63, .53), (.90, .73, .64), (.84, .62, .52)
BROWN, BLOND, GREY = (.27, .19, .13), (.62, .47, .30), (.43, .41, .39)
HAZEL, GREEN = (.36, .25, .16), (.31, .34, .25)
MARSHAL = dict(bands_=(1.19, 1.02), back=(('MARSHAL', .24, .32),), wide=(('MAR   SHAL', .80, .5),), grey=(.60, .62, .62))   # officials of a stage start and stop: two bands below the text
RACING = panels((.13, .13, .15), ((.80, .80, .78), .03, .15), ((.66, .08, .11), .15, .27), ((.80, .80, .78), .31, .33), ((.66, .08, .11), .44, .50))
PEOPLE = dict(
    film=dict(scale=.99, pose='film', item='phone', jacket=puffer(BLACK), legs=trousers(JEANS, .10), shoes=boots((.16, .13, .11)), skin=someone(face, S1, beard=.55, brow=BROWN), hat=knit((.14, .18, .30)), look=(4, 0, 0), lean=(3, 0, 0), feet=((-.13, .03, -14), (.12, -.05, 9))),
    hood=dict(scale=.96, pose='pockets', jacket=puffer(NAVY, .085), hood=puffer(NAVY, .06, False), hood_up=True, legs=trousers(DARK), shoes=boots((.62, .62, .61), (.80, .80, .78)), skin=someone(face, S2, eyes=HAZEL, brow=BROWN, beard=.25, fringe=.158), look=(6, 14, 0), lean=(2, 4, 0), shift=.02, feet=((-.11, .02, -18), (.15, -.03, 20))),
    woman=dict(pose='coat_pockets', cut='coat', slim=.91, scale=.935, jacket=strapped(cloth(BLACK, .006, True), 'cross', (.26, .16, .10)), sleeve=cloth(BLACK, .008), legs=trousers(DARK), shoes=boots((.19, .13, .10)), skin=someone(face, S3, brow=(.42, .31, .22), lips=(.70, .37, .36), soft_=.6, hair=BLOND), form=dict(nose=.82, bone=.7),
               hat=knit((.84, .81, .75), .06), long_hair=hair(BLOND), scarf=knit((.52, .42, .34), 9, melange(.10), .016), bag=plain((.20, .13, .09)), look=(0, -16, 3), lean=(0, -3, 0), shift=-.02, feet=((-.085, -.02, -8), (.10, .03, 16))),
    red=dict(pose='folded', jacket=strapped(cloth((.68, .09, .09), .009, True), 'pack'), sleeve=cloth((.68, .09, .09), .010), legs=trousers((.24, .25, .28)), shoes=boots((.24, .18, .13)), skin=someone(face, S4, eyes=HAZEL, brow=GREY, moustache=.85, beard=.35, age=.6), hat=knit((.50, .51, .53), pattern=melange(.13)), pom=knit((.62, .62, .63), 9, melange(.16), .01), pack=backpack((.12, .125, .14)), look=(2, 10, 0), lean=(-2, 0, 0), feet=((-.15, 0, -16), (.15, 0, 16))),
    parka=dict(scale=1.02, pose='phone_low', item='phone_low', cut='coat', jacket=cloth(OLIVE, .011, True, pockets=True), sleeve=cloth(OLIVE, .012), hood=knit((.40, .33, .24), 9, melange(.10), .02), legs=trousers(JEANS, .08), shoes=boots((.30, .21, .13)), skin=someone(face, S1, eyes=HAZEL, brow=BROWN, glasses=True, beard=.15), hat=knit((.45, .10, .13)), look=(20, -4, 0), lean=(3, 0, 0), shift=.015, feet=((-.11, .03, -10), (.13, -.04, 18))),
    child=dict(pose='down', scale=.70, head=1.28, slim=1.04, jacket=puffer((.08, .42, .62), .07, second=(.66, .84, .10), split=1.27), sleeve=puffer((.08, .42, .62), .07, False), legs=trousers(DARK), shoes=boots((.20, .20, .24), (.75, .75, .72)), skin=someone(face, S3, brow=(.50, .38, .26), soft_=1.), form=dict(nose=.55, bone=.5), glove=knit((.12, .13, .16), 9), hat=knit((.20, .62, .25), pattern=bands(((.20, .62, .25), (.20, .62, .25), (.88, .88, .84)))), pom=knit((.28, .74, .32), 9, melange(.10), .01), look=(-4, 12, 0), feet=((-.10, 0, -8), (.11, -.03, 14))),
    marshal=dict(scale=.97, pose='joined', slim=1.05, jacket=vest(ORANGE, cloth(BLACK, .008), (), (('SAFETY', .17, .14), ('512', .62, .60)), (('512', .8, .5),)), sleeve=cloth(BLACK, .012), legs=trousers(DARK), shoes=boots((.14, .13, .12)), skin=someone(face, S2, eyes=HAZEL, brow=BROWN, beard=.35, age=.3), glove=knit((.11, .11, .13), 9), hat=knit(BLACK), look=(0, -12, 0), feet=((-.16, 0, -12), (.16, 0, 12))),
    media=dict(pose='camera', item='camera', slim=1.05, jacket=vest(LIME, cloth((.13, .20, .34), .008), (1.00, 1.11), (('MEDIA', .25, .17), ('132', .42, .58)), (('MEDIA', .6, .5),), (.16, .30, .14)), sleeve=cloth((.13, .20, .34), .012), legs=trousers((.38, .42, .22), 0, (.12, .12, .12)), shoes=boots((.27, .21, .15)), skin=someone(face, S1, eyes=GREEN, brow=BROWN), hat=knit((.32, .33, .35), pattern=melange(.10)), look=(3, 0, 5), lean=(5, 0, 0), feet=((-.19, .07, -24), (.17, -.09, 10))),
    senior=dict(scale=.96, pose='coat_pockets', cut='coat', slim=1.06, jacket=cloth((.27, .24, .21), .008, True, pockets=True), sleeve=cloth((.27, .24, .21), .010), legs=trousers((.20, .20, .22)), shoes=boots((.15, .11, .09)), skin=someone(face, S4, brow=(.74, .73, .71), moustache=1., beard=1., age=.75, glasses=True), hat=cloth((.20, .21, .24), .003), peak=cloth((.18, .19, .22), .001), scarf=knit((.36, .12, .13), 9, bands(((.36, .12, .13), (.36, .12, .13), (.55, .53, .49)), .02), .014), look=(4, -18, 0), lean=(5, 0, 0), feet=((-.12, .02, -16), (.12, -.02, 18))),
    cup=dict(scale=.92, pose='cup', item='cup', slim=.97, jacket=puffer((.40, .09, .16), .065), legs=trousers(JEANS, .06), shoes=boots((.44, .31, .19), (.80, .77, .70)), skin=someone(face, S3, eyes=GREEN, brow=(.30, .20, .14), lips=(.72, .38, .38), soft_=.7, hair=BROWN), form=dict(nose=.78, bone=.65), long_hair=hair(BROWN), glove=knit((.70, .68, .64), 9), hat=knit((.66, .64, .62), .06, melange(.08)), pom=knit((.80, .77, .72), 9, melange(.12), .01), look=(5, 10, -3), lean=(0, 3, 0), shift=.02, feet=((-.09, .02, -8), (.10, -.03, 14))),
    teen=dict(scale=.93, pose='pockets', slim=.94, jacket=puffer(CHAR, .09, second=(.62, .63, .64), split=1.22), sleeve=puffer(CHAR, .09, False), hood=cloth((.50, .51, .53), .006), hood_up=True, legs=trousers((.13, .13, .15)), shoes=boots((.86, .86, .85), (.92, .92, .90)), skin=someone(face, S1, brow=BLOND, soft_=.7, fringe=.150), form=dict(nose=.85, bone=.7), look=(2, -20, 4), lean=(-2, -3, 0), shift=-.025, feet=((-.14, -.04, -20), (.10, .02, 10))),
    wave=dict(scale=1.0, pose='wave', jacket=puffer((.12, .24, .50), .08, second=BLACK, split=1.16), sleeve=puffer((.12, .24, .50), .08, False), legs=trousers((.36, .33, .27)), shoes=boots((.20, .16, .13)), skin=someone(face, S2, brow=BROWN, beard=.20), glove=knit((.10, .10, .12), 9), hat=knit((.80, .80, .79), pattern=bands(((.80, .80, .79), (.74, .10, .13)), .032)), pom=knit((.74, .10, .13), 9, melange(.08), .01), look=(-3, -14, 0), lean=(0, 0, 3), feet=((-.14, .03, -14), (.14, -.05, 12))),
    big=dict(scale=1.03, pose='folded', slim=1.07, jacket=cloth((.20, .25, .20), .011, True), sleeve=cloth((.20, .25, .20), .012), legs=trousers(JEANS, .12), shoes=boots((.28, .20, .13)), skin=someone(face, S4, eyes=GREEN, brow=(.34, .22, .14), beard=.85, moustache=.85, age=.25), hat=knit((.16, .16, .17)), look=(0, 16, 0), lean=(-3, 4, 0), feet=((-.17, 0, -18), (.17, -.02, 18))),
    radio=dict(scale=.98, pose='radio', item='radio', jacket=vest(LIME, cloth(CHAR, .008), (1.00, 1.11), (('SAFETY', .17, .17),)), sleeve=cloth(CHAR, .012), legs=trousers((.15, .16, .22)), shoes=boots((.13, .12, .12)), skin=someone(face, S1, brow=GREY, age=.5, beard=.15), glove=knit((.10, .10, .11), 9), hat=knit((.85, .36, .08)), look=(6, -16, 0), lean=(0, 6, 0), feet=((-.15, .03, -14), (.14, -.03, 16))),
    starter=dict(scale=1.0, pose='pole', item='pole', slim=1.05, jacket=vest(ORANGE, cloth((.15, .155, .17), .010), **MARSHAL), sleeve=puffer((.15, .155, .17), .11, False), hood=knit((.52, .42, .30), 9, melange(.14), .02), legs=trousers((.14, .14, .155)), shoes=boots((.15, .13, .12)), skin=someone(face, S2, eyes=HAZEL, brow=BROWN, beard=.60, moustache=.4, age=.2), glove=cloth((.72, .73, .72), .003), hat=cloth((.11, .11, .13), .003), peak=cloth((.11, .11, .13), .001), look=(4, -14, 0), feet=((-.17, .02, -14), (.16, -.03, 16))),
    timer=dict(scale=.97, pose='notes', item='notepad', jacket=vest(ORANGE, cloth((.34, .09, .13), .009), **MARSHAL), sleeve=cloth((.34, .09, .13), .012), legs=trousers((.13, .13, .145)), shoes=boots((.20, .15, .12)), skin=someone(face, S1, brow=BROWN, beard=.20, glasses=True), hat=knit((.15, .14, .15)), look=(26, 2, 0), lean=(4, 0, 0), feet=((-.13, .02, -12), (.13, -.03, 14))),
    clerk=dict(scale=1.03, pose='notes', item='clipboard', slim=1.03, jacket=vest(ORANGE, cloth((.20, .20, .22), .008), **MARSHAL), sleeve=RACING, legs=trousers((.43, .40, .29), camo=((.27, .29, .18), (.24, .18, .13), (.56, .52, .40))), shoes=boots((.26, .20, .14)), skin=someone(face, S4, eyes=GREEN, brow=GREY, beard=.30, age=.55), hat=knit((.13, .14, .17)), look=(14, -10, 0), feet=((-.16, -.03, -16), (.14, .03, 12))),
    control=dict(scale=.98, pose='hand_over', item='card', slim=1.06, jacket=vest(ORANGE, cloth(BLACK, .008), **MARSHAL), sleeve=RACING, legs=trousers((.13, .13, .145)), shoes=boots((.16, .15, .15)), skin=someone(face, S2, brow=(.30, .22, .15), beard=.45, age=.35), glove=fingerless(someone(face, S2)), hat=knit((.48, .09, .11), pattern=bands(((.14, .14, .16), (.14, .14, .16), (.48, .09, .11)), .03)), look=(10, -8, 0), lean=(9, 0, 0), feet=((-.14, -.10, -8), (.15, .06, 16))),
    girl=dict(scale=.64, head=1.32, slim=1.06, pose='down', jacket=puffer((.80, .36, .50), .07), legs=trousers((.30, .27, .36)), shoes=boots((.50, .36, .50), (.85, .84, .82)), skin=someone(face, S3, eyes=HAZEL, brow=(.55, .42, .28), soft_=1., hair=BLOND), form=dict(nose=.5, bone=.45), long_hair=hair(BLOND), glove=knit((.86, .84, .82), 9), hat=knit((.90, .87, .84), pattern=bands(((.90, .87, .84), (.90, .87, .84), (.80, .36, .50)))), pom=knit((.92, .90, .87), 9, melange(.08), .01), look=(-8, -10, 0), feet=((-.09, .01, -4), (.10, -.02, 18))))


for n_, o_ in dict(   # the same mesh with another face and other clothes, for a second post on the same stage
    starter=dict(sleeve=puffer((.10, .14, .26), .11, False), jacket=vest(ORANGE, cloth((.10, .14, .26), .010), **MARSHAL), hood=knit((.20, .19, .19), 9, melange(.10), .02), legs=trousers(JEANS, .08), skin=someone(face, S1, brow=GREY, beard=.25, age=.5), glove=cloth((.13, .13, .14), .003), hat=cloth((.45, .10, .11), .003), peak=cloth((.40, .09, .10), .001)),
    timer=dict(sleeve=cloth((.12, .12, .14), .012), jacket=vest(ORANGE, cloth((.12, .12, .14), .009), **MARSHAL), legs=trousers((.24, .25, .28)), skin=someone(face, S3, eyes=HAZEL, brow=BROWN, beard=.50, moustache=.3, age=.3), hat=knit((.40, .41, .43), cuff=.055, pattern=melange(.10))),
    clerk=dict(sleeve=cloth((.15, .15, .17), .012), legs=trousers((.27, .30, .19), camo=((.15, .17, .12), (.23, .17, .12), (.38, .38, .25))), skin=someone(face, S2, brow=BROWN, beard=.15, age=.1), hat=knit((.24, .27, .17))),
    control=dict(sleeve=cloth((.11, .17, .33), .012), jacket=vest(ORANGE, cloth((.11, .17, .33), .008), **MARSHAL), legs=trousers(JEANS, .10), skin=someone(face, S4, brow=BROWN, beard=.30, glasses=True, age=.4), hat=knit((.11, .15, .28)))).items(): PEOPLE[n_+'2'] = PEOPLE[n_] | o_
BROWN2, FAIR, WHITE, SAND, RED, SKY, DENIM = (.34, .25, .17), (.62, .48, .31), (.86, .86, .84), (.60, .53, .41), (.66, .11, .12), (.40, .58, .76), (.30, .38, .50)
HAIR = dict(film=BROWN, hood=(.17, .125, .09), woman=BLOND, red=GREY, parka=BROWN2, child=FAIR, marshal=(.20, .15, .11), media=BROWN, senior=(.74, .73, .71), cup=BROWN, teen=FAIR, wave=BROWN2, big=(.34, .22, .14), radio=GREY, starter=BROWN, timer=BROWN, clerk=GREY, control=(.24, .18, .13), girl=BLOND, starter2=GREY, timer2=BROWN, clerk2=BROWN2, control2=BROWN)
NO = dict(hat=None, pom=None, peak=None, hood=None, hood_up=False, scarf=None, sleeve=None)   # what stays in the wardrobe
cap = lambda c, p=None: dict(hat=cloth(c, .003), peak=cloth(p or c, .001), crop=None)


def summer(skin):
    """Warm and dry: T-shirts, shorts or light trousers, trainers, a few baseball caps, bare hands."""
    tee = lambda c, at=.20, **k: dict(cut='tee', jacket=cloth(c, .007), sleeve=bare(skin, cloth(c, .007), at), glove=skin, **k); short = lambda c, **k: dict(shorts=True, legs=lambda q, s, N: bare(skin, trousers(c), .47*s[:, 1].max())(q, s, N), **k)
    duty = lambda under, front=(('SAFETY', .17, .17),), **k: tee(under) | dict(jacket=vest(ORANGE, cloth(under, .007), **(k or dict(front=front))))
    grey, white = trainers((.42, .43, .45)), trainers(WHITE); d = dict(
        film=tee((.16, .22, .36)) | short(SAND) | dict(shoes=white), hood=tee((.20, .20, .22)) | dict(legs=trousers(DENIM, .10), shoes=white), woman=tee(WHITE, .15, pose='joined') | dict(jacket=strapped(cloth(WHITE, .008), 'cross', (.26, .16, .10)), legs=trousers(DENIM, .08), shoes=white),
        red=tee(RED) | dict(jacket=strapped(cloth(RED, .008), 'pack')) | short((.28, .29, .30)) | dict(shoes=grey) | cap((.14, .20, .36)), parka=tee(OLIVE) | dict(legs=trousers(SAND), shoes=grey), child=tee((.95, .74, .16)) | short((.18, .27, .44)) | dict(shoes=white) | cap((.16, .36, .66)),
        senior=dict(cut='tee', pose='joined', jacket=cloth((.56, .66, .74), .008, True), sleeve=bare(skin, cloth((.56, .66, .74), .008), .24), glove=skin, legs=trousers(SAND), shoes=boots((.36, .27, .19))) | cap((.80, .77, .68)), cup=tee((.26, .50, .46), .14) | short(DENIM) | dict(shoes=white), teen=tee((.80, .80, .79)) | short((.15, .15, .17)) | dict(shoes=white),
        wave=tee(WHITE) | dict(jacket=lambda q, s, N: (mix(cloth(WHITE, .007)(q, s, N)[0], (.80, .10, .15), soft(q[:, 2]-1.22, .006)), cloth(WHITE, .007)(q, s, N)[1])) | short(DENIM) | dict(shoes=grey), big=tee((.17, .17, .18)) | short((.34, .34, .25)) | dict(shoes=grey) | cap((.16, .16, .17)), girl=tee((.90, .52, .62), .14) | short(DENIM) | dict(shoes=trainers((.84, .50, .60))),
        marshal=duty((.16, .17, .20), (('SAFETY', .17, .14), ('512', .62, .60))) | dict(legs=trousers(DARK), shoes=grey), media=tee((.24, .30, .42)) | dict(jacket=vest(LIME, cloth((.24, .30, .42), .007), (1.00, 1.11), (('MEDIA', .25, .17), ('132', .42, .58)), (('MEDIA', .6, .5),), (.16, .30, .14))) | short(SAND) | dict(shoes=grey) | cap((.20, .21, .23)),
        radio=tee((.22, .23, .25)) | dict(jacket=vest(LIME, cloth((.22, .23, .25), .007), (1.00, 1.11), (('SAFETY', .17, .17),)), legs=trousers((.15, .16, .22)), shoes=grey) | cap((.85, .36, .08)),
        starter=duty((.15, .155, .17), **MARSHAL) | dict(shoes=grey) | cap((.11, .11, .13)), timer=duty((.34, .09, .13), **MARSHAL) | dict(shoes=grey), clerk=duty((.20, .20, .22), **MARSHAL), control=duty((.13, .13, .15), **MARSHAL) | short((.20, .20, .22)) | dict(shoes=grey),
        starter2=duty((.18, .24, .40), **MARSHAL) | short(SAND) | dict(shoes=grey) | cap((.45, .10, .11)), timer2=duty(WHITE, **MARSHAL) | dict(shoes=grey), clerk2=duty((.24, .27, .17), **MARSHAL) | cap((.27, .30, .19)), control2=duty((.20, .30, .48), **MARSHAL) | dict(legs=trousers(JEANS, .10), shoes=grey)); return d


def autumn(skin):
    """Cool or wet, also spring: light jackets and hoodies, long trousers, no winter hats, scarves or gloves."""
    coat = lambda c, **k: dict(jacket=cloth(c, .008, True, pockets=True), sleeve=cloth(c, .010), glove=skin, **k); duty = lambda c, **k: dict(jacket=vest(ORANGE, cloth(c, .009), **(k or MARSHAL)), sleeve=cloth(c, .011), glove=skin); fleece = lambda c: dict(hood=cloth(c, .006), glove=skin); d = dict(
        film=coat((.17, .25, .36)) | fleece((.17, .25, .36)), hood=coat((.24, .32, .27)) | fleece((.24, .32, .27)) | dict(hood_up=True), woman=coat((.62, .50, .36)) | dict(jacket=strapped(cloth((.62, .50, .36), .006, True), 'cross', (.26, .16, .10)), legs=trousers(JEANS, .08)), red=coat((.56, .12, .12)) | dict(jacket=strapped(cloth((.56, .12, .12), .008, True), 'pack')) | cap((.20, .21, .23)),
        parka=coat(OLIVE) | dict(cut='jacket'), child=coat((.90, .68, .14)) | fleece((.90, .68, .14)), senior=coat((.42, .38, .31)) | cap((.30, .28, .25)), cup=coat((.20, .40, .40)), teen=coat((.44, .45, .47)) | fleece((.44, .45, .47)) | dict(hood_up=True), wave=coat((.20, .22, .26)) | dict(jacket=lambda q, s, N: (mix(cloth((.20, .22, .26), .008, True)(q, s, N)[0], (.74, .10, .13), soft(1.26-q[:, 2], .006)), cloth((.20, .22, .26), .008, True)(q, s, N)[1])),
        big=coat((.26, .30, .24)) | fleece((.26, .30, .24)) | cap((.16, .16, .17)), girl=coat((.78, .36, .50)) | fleece((.78, .36, .50)), marshal=duty((.15, .16, .18), front=(('SAFETY', .17, .14), ('512', .62, .60))), media=coat((.20, .26, .36)) | dict(jacket=vest(LIME, cloth((.20, .26, .36), .008), (1.00, 1.11), (('MEDIA', .25, .17), ('132', .42, .58)), (('MEDIA', .6, .5),), (.16, .30, .14))) | cap((.20, .21, .23)),
        radio=coat(CHAR) | dict(jacket=vest(LIME, cloth(CHAR, .008), (1.00, 1.11), (('SAFETY', .17, .17),))) | cap((.85, .36, .08)), starter=duty((.15, .155, .17)) | cap((.11, .11, .13)), timer=duty((.34, .09, .13)), clerk=duty((.20, .20, .22)) | dict(sleeve=RACING), control=duty((.14, .145, .16)) | dict(sleeve=RACING),
        starter2=duty((.10, .14, .26)) | cap((.45, .10, .11)), timer2=duty((.20, .21, .24)), clerk2=duty((.15, .15, .17)) | cap((.27, .30, .19)), control2=duty((.11, .17, .33))); return d


CLOTHES = dict(summer=summer, autumn=autumn)


def save(name, out, P, UV, F, k):
    uv = UV/(W, H)*(1, -1)+(0, 1); v = P[F]*k; flat = np.linalg.norm(np.cross(v[:, 1]-v[:, 0], v[:, 2]-v[:, 0]), axis=1) < 1e-8; F, v = F[~flat], v[~flat]
    assert np.isfinite(v).all() and uv.min() >= 0 and uv.max() <= 1 and -.01 < v[..., 2].min() < .01 and .9 < v[..., 2].max() < 2.1, name
    np.savez_compressed(os.path.join(out, f'person_{name}.npz'), v=v.astype('float32'), uv=uv[F].astype('float32'), color=np.ones_like(v, 'float32'), boxes=np.zeros((0, 6))); print(f'{name}: {len(v)} triangles, {v[..., 2].max():.2f} m')


def head_rows(b):
    """Of every pixel row of the head panel: height on the face; of every column: angle from the front."""
    i = next(i for i, g in b.grid.items() if g[0] == 'head'); k = b.grid[i][1]; x, y, w, h = PANEL['head']; uv = b.UV[i].reshape(-1, k, 2); z = b.Q[i].reshape(-1, k, 3)[:, 8, 2]
    return np.interp(np.arange(h)+.5, uv[::-1, 8, 1]-y, z[::-1]), np.interp(np.arange(w)+.5, uv[0, :, 0]-x, abs(np.r_[PHI, np.pi]))


def dress(name, season):
    """The person in other clothes: (Person, scale, function that puts the shipped face on the drawn texture)."""
    k = PEOPLE[name]; old, _ = build(**k); x, y, w, h = PANEL['head']; part = lambda im: im[y:y+h, x:x+w]; was = part(shade(old, sum(map(ord, name)))[3])
    face_ = part(np.asarray(Image.open(os.path.join(SRC, f'person_{name}.png')).convert('RGB'))/255.); cheek = np.s_[62:194]; ratio = [np.median(a[24:118][:, cheek], (0, 1)) for a in (face_, was)]; tint = ratio[0]/ratio[1]   # the shipped faces were refined by hand: bare arms take their tone
    tone = lambda q, s, N: None; tone.skin = tuple((A(*k['skin'].skin)*tint).clip(0, 1)); skin = skin_only(tone); skin.tone = tone.skin; look = A(*skin.tone)
    b, scale = build(**k | NO | dict(closed=k.get('hood_up', False), skin=neck(k['skin']), crop=short_hair(HAIR[name])) | CLOTHES[season](skin)[name])
    (z, a), (zo, _) = head_rows(b), head_rows(old); row = np.interp(-z, -zo, np.arange(h)); i = row.astype(int).clip(0, h-2); f = (row-i)[:, None, None]; face_, was = (p[i]*(1-f)+p[i+1]*f for p in (face_, was))   # a bare head reaches higher than one under a hat: rows by height
    blur = lambda c, r=5: gaussian_filter(c, (r, r, 0), mode='nearest'); low = np.clip((row-192)/22, 0, 1)[:, None, None]; worn = k.get('hood_up') and b.brim is None
    def finish(im):
        new = part(im); lit = blur(new); mine = face_*(lit/blur(was)).clip(.75, 1.9); over = blur(mine).mean(2)/lit.mean(2); over /= np.median(over[62:150, cheek]); jaw = (over < .96) & bool(k.get('long_hair')) & (z[:, None] < .070) & (a > .45); mine /= np.where(jaw, (over/.96).clip(.5, 1), (over/1.06).clip(1, 1.9))[..., None]
        plain_ = np.where(jaw, ((1-over)/.12).clip(0, 1), 0) if worn else np.maximum(np.where(jaw, ((1-over)/.12).clip(0, 1), 0), ((z[:, None]-.136)/.012).clip(0, 1)); plain_ = blur(plain_[..., None], 2); drawn = np.clip((.075-z[:, None])/.012, 0, 1)[..., None]; mine = mine*(1-plain_)+(mine*(1-drawn)+lit*drawn).mean(2, keepdims=True)*look/look.mean()*plain_   # no tint of the old hat or scarf on the skin   # same face, new light; no glow where a hood had its deepest shade
        if not worn:   # above the old hat: the forehead goes on from the last row of the face, then hair
            N = Noise(7); Y, X = np.mgrid[:h, :w]; top = (.146 if k.get('hood_up') else .149)-.062*((1-np.cos(a))/2)**.8; j = np.abs(z[:, None]-top).argmin(0); edge = gaussian_filter(blur(mine, 2)[j, np.arange(w)], (9, 0), mode='nearest')/lit[j, np.arange(w)].mean(1, keepdims=True)
            m = np.clip((z[:, None]-top)/.006+.5, 0, 1)[..., None]; shine = lit.mean(2); shine = np.maximum(shine, .93*shine[j, np.arange(w)])[..., None]; mine = mine*(1-m)+shine*edge*(1+.02*N(X/2, Y/2, 2))[..., None]*m
            hx, hy, hw, hh = PANEL['hat']; turn = np.interp((np.arange(w)+.5-2)/(w-4), FACE_U, np.r_[PHI, np.pi]); edge_ = gaussian_filter(im[hy+hh-34:hy+hh-4, hx:hx+hw].mean(0), (6, 0), mode='nearest')[(np.interp(turn, np.r_[PHI, np.pi], HEAD_U)*(hw-4)+2).astype(int)][None]   # drawn hair takes the tone of the mesh above it
            d = z[:, None]-hairline(a, bool(k.get('long_hair')))+.0022*N(X*1.1, Y/14, 2)+.0025*N(X/9, Y/40, 1); m = np.clip(d/.005+.5, 0, 1); hair_ = A(*HAIR[name])*(1+.10*N(X*1.1, Y/12, 2))[..., None]*(lit.mean(2)/look.mean())[..., None] if b.brim is None else edge_*(1+.10*N(X*1.1, Y/12, 2))[..., None]; mine = mine*(1-m[..., None])+hair_*m[..., None]
            low_ = low*(1-m[..., None])
        else: low_ = low
        new[:] = (mine*(1-low_)+new.mean(2, keepdims=True)*look/look.mean()*low_).clip(0, 1); return im   # the neck is drawn
    return b, scale, finish


def make(name, out, far_only=False, season='winter'):
    if name not in PEOPLE: raise SystemExit(f'person {name}: use one of {tuple(PEOPLE)}')
    b, k, finish = dress(name, season) if season in CLOTHES else (*build(**PEOPLE[name]), lambda im: im); file = name+f'_{season}'*(season in CLOTHES); png = os.path.join(out, f'person_{file}.png')
    if not far_only and file == name and os.path.isfile(png): raise SystemExit(f'{png} exists and may be refined by hand: use --out FOLDER')
    save(file+'_far', out, *light(b, FAR), k)
    if far_only: return
    P, UV, F, im = shade(b, sum(map(ord, name))); save(file, out, P, UV, F, k); Image.fromarray((finish(im)*255+.5).astype('uint8')).save(png, optimize=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(prog='rbr_people.py'); ap.add_argument('--only', nargs='*'); ap.add_argument('--far-only', action='store_true', help='only the light versions, a few seconds'); ap.add_argument('--out', default=SRC); ap.add_argument('--season', choices=('winter', *CLOTHES), default='winter'); a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    for name in a.only or PEOPLE: make(name, a.out, a.far_only, a.season)
