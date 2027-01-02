"""Ready objects: parked vehicles, rally boards, advertising stands, hanging banners, course objects (posts, arrow boards, cones, photocells, extinguishers, benches, crowd barriers, toilet, railing, tent ...), stacks of worn tyres, temporary site fence, and standing people dressed for the season of the stage.
Usage in tools/scene_extra.py:   import rbr_assets as A;   A.vehicle('pickup', x, y, z, rot);   A.board('finish', [(x, y, z, rot)]);   A.ad_frame('motodesk', [(x, y, z, rot)]);   A.banner('frydrych_racing', x, y, z, rot);   A.course('delineator_left', [(x, y, z, rot)]);   A.tyres('mixed', [(x, y, z)]);   A.site_fence([(x, y, z), ...], sheets=(0, None));   A.person('film', x, y, z, rot)   (clothes from `clothes` or `season` in stage.json, full or light mesh from the distance to the driving line)
Usage to try them: put `import rbr_assets as A; A.demo(lib, ground)` in tools/scene_extra.py of a rbr_demo.py stage; it places every object once.
Every object stands on z, rot in radians. Vehicles: front = +X, origin on the ground under the rear axle. Boards, stands, banners, course objects and people: front = -Y, so for a driver with heading h use rot = h - pi/2.
Textures are copied to model/textures of the project (an existing file there is kept, so you can edit it). Vehicles do not tilt: put them on flat ground."""
import os, shutil
import bpy, numpy as np
import rbr_scene_lib as lib
from rbr_config import load

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'objects')
VEHICLES = 'e46_compact', 'estate_white', 'estate_grey', 'estate_navy', 'estate_silver', 'pickup', 'ambulance', 'fire_engine', 'trailer'
PEOPLE = 'film', 'hood', 'woman', 'red', 'parka', 'child', 'marshal', 'media', 'senior', 'cup', 'teen', 'wave', 'big', 'radio', 'girl', 'starter', 'timer', 'clerk', 'control', 'starter2', 'timer2', 'clerk2', 'control2'   # drawn by rbr_people.py
CLOTHES = dict(summer='_summer', autumn='_autumn', winter='', snow='')   # file name ending of each season
FULL = 5.   # metres from the driving line: closer people get the full mesh, the others the light one
BOARDS = dict(radio_warning=(0, 1), radio_point=(2, 1), stop=(3, 1), finish_warning=(0, 0), finish=(1, 0), start=(2, 0), end=(3, 0))   # cell of boards.png, row 0 at the bottom
TIME = dict(time_control_warning=(0, 0), time_control=(1, 0))   # cell of boards_time.png: yellow and red clock
LOGOS = 'frydrych_racing', 'motodesk'
UNIT = (0, 0), (1, 0), (1, 1), (0, 1)
STEEL, RUBBER, DARK = (.42, .43, .44), (.02, .02, .021), (.17, .17, .18)
RED, WHITE, YELLOW, BLACK, WOOD = (.7, .08, .07), (.72, .72, .7), (.8, .6, .05), (.05, .05, .05), (.45, .33, .22)
CELL = dict(delineator=(0, 0, 256, 1024), hazard=(256, 0, 640, 960), arrows=(640, 0, 2048, 352), warning=(640, 352, 1344, 704))   # pixels of course.png from the upper left; the first two fall to the right, the arrows point left
PROFILE = (.25, 0, .02), (.292, .02, .13), (.31, .046, .24), (.31, .154, .76), (.292, .18, .87), (.25, .2, .98)   # tyre: radius, height, place across the texture strip


def material(name, movable, alpha=False):
    """Material of one PNG; name None: plain white, coloured by vertex colours."""
    k = f'asset_{name or "plain"}_{"movable" if movable else "fixed"}'; m = bpy.data.materials.get(k)
    if m: return m
    if name:
        to = load().path(f'model/textures/{name}.png'); os.makedirs(os.path.dirname(to), exist_ok=True)
        if not os.path.isfile(to): shutil.copyfile(os.path.join(SRC, name+'.png'), to)
    return lib.material(k, lib.image(to) if name else lib.plain_image('asset_plain', (1, 1, 1)), type='INTERACTIVE_OBJECT_VISUAL' if movable else 'GEOM_BLOCK', alpha=alpha)


def quads(name, faces, mats):
    """faces: (four points counter-clockwise from the visible side, RGB, uv or None). With uv the face gets mats[0] (picture), without it mats[1] (plain)."""
    V = np.array([f[0] for f in faces], float).reshape(-1, 3); q = np.arange(len(V)).reshape(-1, 4); F = q[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)
    uv = np.array([f[2] or UNIT for f in faces], float)[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3, 2); c = np.repeat([f[1] for f in faces], 2, 0)*lib.RAMP(lib.normals(V, F))[:, None]
    c[np.repeat([f[2] is not None for f in faces], 2)] = lib.MAX_WHITE   # pictures keep their full brightness
    return lib.mesh(name, V, F, mats, np.repeat([f[2] is None for f in faces], 2), uv, color=np.repeat(np.minimum(c, lib.MAX_WHITE)[:, None], 3, 1))


def tube(points, r, color, k=6):
    """Tube with k sides through points in one plane, cut on the bisector at every bend, ends closed."""
    P = np.array(points, float); d = np.diff(P, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]
    o = np.cross(d[0], (1, 0, 0) if abs(d[0][0]) < .5 else (0, 1, 0)) if len(P) == 2 else np.cross(d[0], d[np.argmin(abs(d@d[0]))]); o /= np.linalg.norm(o); R = []
    for i, c in enumerate(P):
        a, b = d[max(i-1, 0)], d[min(i, len(d)-1)]; w = (a+b)/np.linalg.norm(a+b); u = np.cross(o, w)/(w@b); R.append([tuple(c+r*(np.cos(f)*u+np.sin(f)*o)) for f in 2*np.pi*(np.arange(k)+.5)/k])
    out = [((p[i], p[j], q[j], q[i]), color, None) for p, q in zip(R, R[1:]) for i in range(k) for j in [(i+1) % k]]
    return out+[((q[0], q[i], q[i+1], q[i+2]), color, None) for q in (R[0][::-1], R[-1]) for i in range(1, k-2, 2)]


def vehicle(name, x, y, z, rot=0.):
    """Parked vehicle that does not move: visible mesh and one or two METAL_BARRIER boxes."""
    if name not in VEHICLES: raise SystemExit(f'vehicle {name}: use one of {VEHICLES}')
    d = np.load(os.path.join(SRC, name+'.npz')); me = bpy.data.meshes.get('asset_'+name)
    if not me: me = lib.mesh('asset_'+name, d['v'].reshape(-1, 3), np.arange(d['v'].size//3).reshape(-1, 3), [material(name, False)], uv=d['uv'].reshape(-1, 3, 2), color=d['color'].reshape(-1, 3, 3)*lib.MAX_WHITE)
    c, s = np.cos(rot), np.sin(rot)
    for x0, y0, z0, x1, y1, z1 in d['boxes'].astype(float): a, b = (x0+x1)/2, (y0+y1)/2; lib.static_box(name, x+a*c-b*s, y+a*s+b*c, z+z0, x1-x0, y1-y0, z1-z0, rot)
    return lib.add_object(name, me, (x, y, z), rot, coll='assets')


def clothes(season=None):
    """File name ending of the clothes: the argument, else `clothes`, else `season` in stage.json, else summer."""
    raw = load().raw; s = season or raw.get('clothes') or raw.get('season')
    if not s:
        s = 'summer'
        if not clothes.told: clothes.told = True; print('WARNING: no "clothes" or "season" in stage.json, people get summer clothes. Set it from the reference material.')
    if s not in CLOTHES: raise SystemExit(f'clothes {s}: use one of {tuple(CLOTHES)}; for spring or a cold, wet summer day take autumn')
    return CLOTHES[s]


clothes.told = False


def light(x, y):
    """True when the place is more than FULL metres from the driving line (model/line.npz). Without that file: False."""
    f = load().path('model/line.npz')
    if not os.path.isfile(f): return False
    P = np.load(f)['P'][:, :2]; a, d = P[:-1], np.diff(P, axis=0); q = np.array((x, y))-a
    t = np.clip((q*d).sum(1)/np.maximum((d*d).sum(1), 1e-9), 0, 1)
    return bool(np.hypot(*(q-t[:, None]*d).T).min() > FULL)


def person(name, x, y, z, rot=0., scale=1., far=None, season=None):
    """Standing person that does not move: Object Block with sway 0 and a soft SPECTATOR shape, which ends the stage. Keep it behind the fence, see rbr_check_spectators.py. far: the same person with about 300 triangles, same material and texture; None chooses it by the distance to the driving line, see FULL. season: summer, autumn, winter or snow; None takes it from stage.json. Faces are the same in every season."""
    if name not in PEOPLE: raise SystemExit(f'person {name}: use one of {PEOPLE}')
    k = 'person_'+name+clothes(season); far = light(x, y) if far is None else far; kk = k+'_far'*bool(far); me = bpy.data.meshes.get('asset_'+kk)
    if not me:
        d = np.load(os.path.join(SRC, kk+'.npz')); to = load().path(f'model/textures/{k}.png'); os.makedirs(os.path.dirname(to), exist_ok=True)
        if not os.path.isfile(to): shutil.copyfile(os.path.join(SRC, k+'.png'), to)
        m = bpy.data.materials.get('asset_'+k) or lib.material('asset_'+k, lib.image(to), type='OBJECT_BLOCK', block='BOTH', sway=True)
        me = lib.mesh('asset_'+kk, d['v'].reshape(-1, 3), np.arange(d['v'].size//3).reshape(-1, 3), [m], uv=d['uv'].reshape(-1, 3, 2), color=d['color'].reshape(-1, 3, 3)*lib.MAX_WHITE)
    lib.soft_collision(kk, x, y, z, .3*scale, max(v.co.z for v in me.vertices)*scale, 'SPECTATOR')
    return lib.add_object(kk, me, (x, y, z), rot, scale, coll='assets')


def board(kind, places):
    """Rally board .7 x .7 m in a tube frame, light and movable. places: (x, y, z, rot). Call once per kind with all places. Frame and feet from photos, sizes partly eyeballed."""
    if kind not in {**BOARDS, **TIME}: raise SystemExit(f'board {kind}: use one of {(*BOARDS, *TIME)}')
    (c, w), (image, nx, ny) = (TIME[kind], ('boards_time', 2, 1)) if kind in TIME else (BOARDS[kind], ('boards', 4, 2)); bent = kind.startswith('radio'); low = .095 if bent else .02
    sheet = lambda y: [(-.35, y, .19), (.35, y, .19), (.35, y, .89), (-.35, y, .89)]
    f = [(sheet(-.003), (1, 1, 1), [((c+a*.99+.005)/nx, (w+b*.99+.005)/ny) for a, b in UNIT]), ([sheet(.003)[i] for i in (1, 0, 3, 2)], (.75, .76, .76), None)]
    side = [(.3875, 0, low)]+[(.3175+.07*np.cos(t), 0, .8575+.07*np.sin(t)) for t in np.linspace(0, np.pi/2, 4)]
    f += tube(side+[(-x, y, z) for x, y, z in side[::-1]], .0125, STEEL)+tube([(-.38, 0, .1525), (.38, 0, .1525)], .0105, STEEL)
    for x in (-.3875, .3875):
        if bent: f += tube([(x, -.2, .0135), (x, -.13, .068), (x, -.045, .098), (x, .045, .098), (x, .13, .068), (x, .2, .0135)], .0125, STEEL)
        else: f += tube([(x, -.2, .02), (x, .2, .02)], .0145, STEEL)+[q for s in (-1, 1) for q in tube([(x, s*.17, .02), (x, s*.225, .02)], .02, RUBBER)]
    for i in (-1, 1):   # ties from the sheet corners to the frame, front and back
        for j in (-1, 1):
            a, b = np.array((i*.322, .54+j*.322)), np.array((i*(.374 if j > 0 else .402), .54+j*(.374 if j > 0 else .402))); n = np.array((a[1]-b[1], b[0]-a[0])); n *= (.004 if j > 0 else .0025)/np.hypot(*n)
            for y in (-1, 1): f.append(([(q[0], y*h, q[1]) for q, h in ((a-n, .005), (b-n, .0145), (b+n, .0145), (a+n, .005))[::-y]], (.02, .02, .02) if j > 0 else (.6, .6, .57), None))
    return lib.interactive('board_'+kind, quads('board_'+kind, f, [material(image, True), material(None, True)]), lib.prism('col_board', lib.rect(.8, .1, 0), lib.rect(.8, .1, .94)), places, 'TRAFFIC_CONE')


def ad_frame(logo, places):
    """Free-standing advertising stand 3.2 x 1 m, printed on both sides, movable. places: (x, y, z, rot). Call once per logo with all places."""
    h = 1.6; pair = lambda y0, z0, y1, z1: [(-h, y0, z0), (h, y0, z0), (h, y1, z1), (-h, y1, z1)]; turn = lambda q: [(-x, -y, z) for x, y, z in q]
    out, inside = pair(-.35, .05, -.02, 1), pair(-.34, .05, -.01, 1)[::-1]
    f = [(q, (1, 1, 1), UNIT) for q in (out, turn(out))]+[(q, (.5, .5, .5), None) for q in (inside, turn(inside))]
    return lib.interactive('ad_frame_'+logo, quads('ad_frame_'+logo, f, [_logo(logo, True), material(None, True)]), lib.prism('col_ad_frame', lib.rect(3.2, .7, 0), lib.rect(3.2, .1, 1)), places, 'BANNER_FENCE')


def banner(logo, x, y, z, rot=0., above=.3):
    """Banner 3.2 x 1 m to hang on a fence or wall, lower edge `above` metres over z. Printed on the front only, grey back. No collision of its own: the fence has it. Keep at least 2 cm to the fence."""
    q = [(-1.6, 0, above), (1.6, 0, above), (1.6, 0, above+1), (-1.6, 0, above+1)]; k = f'banner_{logo}_{above:.2f}'
    me = bpy.data.meshes.get(k) or quads(k, [(q, (1, 1, 1), UNIT), ([(a, .005, c) for a, _, c in q[::-1]], (.6, .6, .6), None)], [_logo(logo, False), material(None, False)])
    return lib.add_object('banner_'+logo, me, (x, y, z), rot, coll='assets')


def _logo(logo, movable):
    if logo not in LOGOS and not os.path.isfile(load().path(f'model/textures/banner_{logo}.png')): raise SystemExit(f'logo {logo}: use one of {LOGOS} or put a 1024 x 512 picture at model/textures/banner_{logo}.png')
    return material('banner_'+logo, movable)


def slab(x0, x1, y0, y1, z0, z1, color, bottom=False):
    """Box as faces for quads(); without the bottom if it stands on the ground."""
    a, b, d, e, f, g, h, i = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    return [(q, color, None) for q in ((a, b, g, f), (b, d, h, g), (d, e, i, h), (e, a, f, i), (f, g, h, i))+(((e, d, b, a),) if bottom else ())]


def _plate(cell, w, h, z, mirrored=False):   # picture in front, grey back
    a, b, c, d = CELL[cell]; a, b, c, d = (a+3)/2048, 1-(d-3)/1024, (c-3)/2048, 1-(b+3)/1024; uv = ((c, b), (a, b), (a, d), (c, d)) if mirrored else ((a, b), (c, b), (c, d), (a, d))
    q = [(-w/2, -.02, z), (w/2, -.02, z), (w/2, -.02, z+h), (-w/2, -.02, z+h)]; return [(q, WHITE, uv), ([(x, 0, z) for x, _, z in (q[1], q[0], q[3], q[2])], STEEL, None)]


def _post(h, x=0., r=.03): return tube([(x, .05, 0), (x, .05, h)], r, STEEL)


def _striped(x0, x1, z0, z1, n):   # red and white board, both sides
    X = np.linspace(x0, x1, n+1); return [(q, (RED, WHITE)[k % 2], None) for k, (a, b) in enumerate(zip(X, X[1:])) for q in ([(a, -.015, z0), (b, -.015, z0), (b, -.015, z1), (a, -.015, z1)], [(b, .015, z0), (a, .015, z0), (a, .015, z1), (b, .015, z1)])]


def _countdown(n, w=.54, h=.9, z=.22):   # upright white plate on a wooden post, n thin black stripes that fall to the right
    p = lambda x, y: ((x-.5)*w, -.024, z+(1-y)*h); f = _plate('warning', w, h, z); f = [(f[0][0], WHITE, None), f[1]]+slab(-.035, .035, .005, .06, 0, 1.2, WOOD)
    return f+[((p(0, y+.055), p(1, y+.315), p(1, y+.26), p(0, y)), BLACK, None) for y in (.41+(i-(n-1)/2)*.155 for i in range(n))]


def _delineator(right):   # anti-cut post: white frame with striped plates on both sides, on a 50 cm rubber foot
    P = ((.05, .04), (.18, .04), (.24, .15), (1.28, .15), (1.32, .11), (1.325, .02), (1.4, .02)); d, f, G = .03, [], (.09, .09, .095)   # height, half width
    for (a, u), (b, v) in zip(P, P[1:]):
        f += [([(-t*u, t*-d, a), (t*u, t*-d, a), (t*v, t*-d, b), (-t*v, t*-d, b)], WHITE, None) for t in (1, -1)]
        f += [([(k*u, -k*d, a), (k*u, k*d, a), (k*v, k*d, b), (k*v, -k*d, b)], WHITE, None) for k in (1, -1)]
    q, w, uv = _plate('delineator', .25, 1., .27, right)[0]; f += [([(k*x, -.032*k, z) for x, _, z in q], w, uv) for k in (1, -1)]
    f.append(([(-.02, -d, 1.4), (.02, -d, 1.4), (.02, d, 1.4), (-.02, d, 1.4)], WHITE, None))
    for k in (-1, 1):   # rubber blocks with a sloping outer side, a handle at each end
        p, t = ([(k*x, y, z) for x, y in r][::k] for r, z in (([(.1, -.25), (.29, -.25), (.29, .25), (.1, .25)], 0), ([(.1, -.21), (.2, -.21), (.2, .21), (.1, .21)], .1)))
        f += [([p[i], p[(i+1) % 4], t[(i+1) % 4], t[i]], G, None) for i in range(4)]+[(t, G, None)]+slab(-.1, .1, k*.21-.015, k*.21+.015, .03, .07, G, True)
    return f+slab(-.1, .1, -.17, .17, 0, .05, G)


def _arrows(right, w=2.4, h=.6, z=.4):   # aluminium frame, two posts
    f = _plate('arrows', w, h, z, right); A, e = w/2, .02
    for x0, x1, z0, z1 in ((-A-e, A+e, z-e, z), (-A-e, A+e, z+h, z+h+e), (-A-e, -A, z, z+h), (A, A+e, z, z+h)): f += slab(x0, x1, -.035, .01, z0, z1, (.62, .63, .64), True)
    return f+_post(z+h+.08, -.36*w)+_post(z+h+.08, .36*w)


def _cone():
    f = slab(-.15, .15, -.15, .15, 0, .03, RED); c, s = np.cos(np.arange(9)*np.pi/4), np.sin(np.arange(9)*np.pi/4)
    for r0, z0, r1, z1, k in ((.11, .03, .08, .18, RED), (.08, .18, .055, .32, WHITE), (.055, .32, .025, .48, RED)): f += [([(r0*c[i], r0*s[i], z0), (r0*c[i+1], r0*s[i+1], z0), (r1*c[i+1], r1*s[i+1], z1), (r1*c[i], r1*s[i], z1)], k, None) for i in range(8)]
    return f


def _bale():   # straw bale on end in silver foil, straw sticks out on top
    R = [[(-w, -d, z), (w, -d, z), (w, d, z), (-w, d, z)] for w, d, z in ((.23, .2, 0), (.26, .225, .12), (.235, .21, .42), (.26, .225, .7), (.22, .19, .86))]; g = np.random.default_rng(4); straw = np.array((.72, .6, .3))
    f = [([a[j], a[(j+1) % 4], b[(j+1) % 4], b[j]], np.array((.72, .74, .76))*k, None) for a, b, k in zip(R, R[1:], (1, .88, 1.04, .92)) for j in range(4)]+[(R[-1], straw, None)]
    for _ in range(26):
        x, y, t, l = g.uniform((-.19, -.16, 0, .08), (.19, .16, 6.28, .2)); u = np.array((.03*np.cos(t), .03*np.sin(t), 0)); p, e = np.array((x, y, .85)), np.array((x, y, .85+l))+(*g.uniform(-.09, .09, 2), 0)
        q = [p-u, p+u, e+u/3, e-u/3]; f += [(q, straw*g.uniform(.75, 1.15), None), (q[::-1], straw, None)]
    return f


def _tent(a=1.5, leg=1.44, c=(.12, .14, .28)):   # navy pop-up tent: pyramid roof with a valance, four legs
    p, q = ([(x*a, y*a, z) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z in (1.9, 2.15)); f = []; top = (0, 0, 3.1)
    for i in range(4):
        j = (i+1) % 4
        for g in ((p[i], p[j], q[j], q[i]), (q[i], q[j], top, top)): f += [(g, c, None), ([(x*.993, y*.993, z-.01) for x, y, z in g[::-1]], np.array(c)*.6, None)]   # inside 1 cm lower: coplanar faces flicker
    return f+[g for x in (-leg, leg) for y in (-leg, leg) for g in tube([(x, y, 0), (x, y, 2.12)], .025, STEEL, 4)]


def _loft(rings, color):   # skin between rings (radius, height) with 10 sides, closed at the bottom
    o = [[(r*np.cos(t), r*np.sin(t), z) for t in 2*np.pi*np.arange(10)/10] for r, z in rings]
    return [((p[i], p[(i+1) % 10], q[(i+1) % 10], q[i]), color, None) for p, q in zip(o, o[1:]) for i in range(10)]+[((o[0][0], o[0][i+2], o[0][i+1], o[0][i]), color, None) for i in (1, 3, 5, 7)]


def _extinguisher():   # red bottle, label at the front, valve, lever and hose
    label = [(tuple((.0815*np.sin(t), -.0815*np.cos(t), z) for t, z in ((u, .17), (u+.5, .17), (u+.5, .34), (u, .34))), (.88, .87, .85), None) for u in (-.5, 0)]
    return _loft(((.075, 0), (.08, .02), (.08, .42), (.055, .48), (.022, .51)), (.73, .13, .13))+label+tube([(0, 0, .5), (0, 0, .56)], .018, (.26, .26, .26))+tube([(0, .02, .56), (0, -.11, .6)], .009, DARK)+tube([(.02, 0, .53), (.09, 0, .5), (.105, 0, .38), (.095, 0, .14)], .011, DARK)


def _photocell(z=.5):   # timing photocell: black hooded box, two lenses one above the other in a silver plate, on a small photo tripod; the lenses look at -Y
    ring = lambda w, h, c, up=0.: [(x, up+v) for x, v in ((-w+c, 0), (w-c, 0), (w, c), (w, h-c), (w-c, h), (-w+c, h), (-w, h-c), (-w, c))]
    P = lambda q, y=None: (q[0], -.105-.02*q[1]/.12 if y is None else y, z+q[1])   # None: the front edge, the hood reaches further at the top
    o, n = ring(.0375, .12, .007), ring(.034, .114, .005, .003); f = []
    for i in range(8):
        j = (i+1) % 8
        f += [((P(o[j], .115), P(o[i], .115), P(o[i]), P(o[j])), DARK, None), ((P(n[i], -.075), P(n[j], -.075), P(n[j]), P(n[i])), (.12, .12, .13), None), ((P(o[i]), P(n[i]), P(n[j]), P(o[j])), (.2, .2, .21), None)]
    for i in (1, 3, 5): f += [((P(n[0], -.075), P(n[i], -.075), P(n[i+1], -.075), P(n[i+2], -.075)), (.67, .67, .67), None), ((P(o[0], .115), P(o[i+2], .115), P(o[i+1], .115), P(o[i], .115)), (.13, .13, .14), None)]
    for h in (.031, .089):
        for r, y, c in ((.0245, -.0765, (.13, .13, .14)), (.019, -.078, (.22, .2, .24))):
            k = [(r*np.cos(t), y, z+h+r*np.sin(t)) for t in 2*np.pi*np.arange(12)/12]; f += [((k[0], k[i], k[i+1], k[i+2]), c, None) for i in range(1, 10, 2)]
    f.append((((-.0385, .03, z+.03), (-.0385, -.036, z+.03), (-.0385, -.036, z+.09), (-.0385, .03, z+.09)), (.62, .64, .66), None))   # blank label
    f += tube([(0, .11, z+.025), (0, .16, z+.022)], .008, (.2, .53, .43))+tube([(0, .16, z+.022), (0, .19, z-.03), (0, .2, .2), (0, .24, .012), (0, .4, .006)], .003, (.58, .58, .48), 4)   # plug and cable
    f += tube([(0, 0, z-.012), (0, 0, z)], .014, (.7, .7, .69), 8)+slab(-.028, .028, -.045, .045, z-.022, z-.012, DARK, True)+slab(-.024, .024, -.038, .038, z-.055, z-.022, DARK, True)   # head
    f += tube([(0, .03, z-.04), (0, .15, z-.06)], .007, DARK)+tube([(0, .15, z-.06), (0, .2, z-.068)], .011, DARK)+tube([(0, 0, .17), (0, 0, z-.05)], .01, DARK, 8)+tube([(0, 0, .3), (0, 0, .345)], .022, DARK, 8)   # handle, column
    for t in np.radians((90, 210, 330)):   # legs in two sections, struts
        g = lambda u: (.21*u*np.cos(t), .21*u*np.sin(t), .33-.323*u)
        f += tube([(0, 0, .33), g(1)], .007, DARK)+tube([g(.02), g(.5)], .0115, DARK)+tube([g(.46), g(.53)], .015, (.2, .2, .21))+tube([(0, 0, .18), g(.46)], .004, DARK, 4)
    return f


EDGE = .44, 8., .14   # concrete edge of a culvert: width, length, height above the ground


def _rail(l=7.):   # yellow pipes, along Y; the concrete edge is longer and leaves a margin of .5 m at both ends
    a, b, h = EDGE; f = slab(-a/2, a/2, -b/2, b/2, -.5, h, (.62, .6, .55))
    return f+[q for a, b in [((0, -l/2, z), (0, l/2, z)) for z in (.55, 1.05)]+[((0, y, .1), (0, y, 1.05)) for y in np.linspace(-l/2, l/2, 5)] for q in tube([a, b], .035, YELLOW)]


def _logs(l=4., r=.16):
    g = np.random.default_rng(7); return [q for j in range(5) for i in range(8-j) for q in tube([(-l/2, (i+j/2-3.5)*2*r, r+j*1.75*r), (l/2, (i+j/2-3.5)*2*r, r+j*1.75*r)], r*g.uniform(.85, 1.05), np.array(WOOD)*g.uniform(.75, 1.2), 7)]


def _bar(prof, x0, x1, color, top=None, ends=(1, 1)):
    """Strip of (left, right) points in the YZ plane, left and right as seen along the strip, extruded from x0 to x1. top: colour of the left side."""
    f, P = [], lambda x, q: (x, *q)
    for (l0, r0), (l1, r1) in zip(prof, prof[1:]):
        f += [((P(x1, r0), P(x1, r1), P(x1, l1), P(x1, l0)), color, None), ((P(x0, l0), P(x0, l1), P(x0, r1), P(x0, r0)), color, None),
              ((P(x0, l0), P(x1, l0), P(x1, l1), P(x0, l1)), top or color, None), ((P(x1, r0), P(x0, r0), P(x0, r1), P(x1, r1)), color, None)]
    (l0, r0), (l1, r1) = prof[0], prof[-1]
    return f+[((P(x0, r0), P(x1, r0), P(x1, l0), P(x0, l0)), color, None)]*ends[0]+[((P(x0, l1), P(x1, l1), P(x1, r1), P(x0, r1)), color, None)]*ends[1]


def _bend(points, widths):   # centre line (y, z) and widths -> (left, right) points on the bisectors; an end on the ground is cut level
    P = np.array(points, float); d = np.diff(P, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]; out = []
    for i, (c, w) in enumerate(zip(P, widths)):
        t = d[max(i-1, 0)]+d[min(i, len(d)-1)]; t /= np.linalg.norm(t); n = np.array((-t[1], t[0])) if c[1] else np.array((-np.sign(t[1]), 0.)); out.append((c+n*w/2, c-n*w/2))
    return out


def _bench(l=1.65, side=.66):   # park bench: two cast-iron sides, three seat and two back planks; the back is at +Y
    wood, worn, iron = (.17, .045, .03), (.3, .15, .12), (.02, .02, .022); seat, back = np.arctan2(-.03, .4), np.arctan2(.35, .055); f = []
    for y, z, w, t, a, top in [(y, .387+(y-.053)*np.tan(seat), .118, .032, seat, worn) for y in (-.225, -.086, .053)]+[(.196+(z-.545)/np.tan(back), z, .105, .034, back, None) for z in (.545, .697)]:
        u, n, c = np.array((np.cos(a), np.sin(a)))*w/2, np.array((-np.sin(a), np.cos(a)))*t/2, np.array((y, z)); f += _bar([(c-u+n, c-u-n), (c+u+n, c+u-n)], -l/2, l/2, wood, top)
    for x in (-side, side):   # rear leg with the back post, front leg, arch above the ground, seat support
        for h, ends, points, widths in ((.019, (1, 1), [(.272, 0), (.222, .09), (.19, .25), (.186, .39), (.246, .735)], (.085, .048, .038, .046, .036)), (.019, (1, 0), [(-.268, 0), (-.205, .1), (-.18, .23), (-.215, .39)], (.085, .048, .034, .05)),
                                        (.015, (0, 0), [(-.225, .045), (-.125, .115), (0, .138), (.125, .115), (.235, .045)], (.028,)*5), (.015, (0, 0), [(-.215, .378), (.19, .35)], (.034,)*2)): f += _bar(_bend(points, widths), x-h, x+h, iron, ends=ends)
    return f


def _whiteboard():   # board .72 x 1.02 m with a pen shelf on a three-legged stand
    leg, white = (.56, .57, .58), (.79, .79, .79); q = [(-.36, -.03, .78), (.36, -.03, .78), (.36, -.03, 1.8), (-.36, -.03, 1.8)]
    return [(q, white, None), ([(x, -.018, z) for x, _, z in q[::-1]], leg, None)]+tube([(-.36, -.024, .78), (.36, -.024, .78), (.36, -.024, 1.8), (-.36, -.024, 1.8), (-.36, -.024, .78)], .014, STEEL)+slab(-.36, .36, -.11, -.02, .74, .77, STEEL, True)+[f for a, b in (((-.4, 0, .01), (0, .03, 1.84)), ((.4, 0, .01), (0, .03, 1.84)), ((0, .6, .01), (0, .04, 1.84))) for f in tube([a, b], .014, leg)]


def _crowd_barrier(l=2.1, h=1.1, r=.017, bend=.14):   # one bent tube with upright bars, a flat foot under both ends
    x, z, k = l/2-r, h-r, bend*(1-.5**.5); P = [(-x, 0, .01), (-x, 0, z-bend), (-x+k, 0, z-k), (-x+bend, 0, z)]; P += [(-a, 0, c) for a, _, c in P[::-1]]
    f = tube(P, r*1.4, STEEL, 4)+tube([(-x, 0, .21), (x, 0, .21)], r*1.4, STEEL, 4)+[q for a in np.linspace(-x, x, 17)[1:-1] for q in tube([(a, 0, .21), (a, 0, z)], .009, STEEL, 4)]
    return f+[q for a in (-x, x) for q in slab(a-.025, a+.025, -.3, .3, 0, .012, STEEL)]


def _toilet():   # plastic cabin without a brand: blue walls, white arched roof, door a little in front of the wall
    wall, door, white = (.2, .36, .56), (.25, .43, .64), (.8, .81, .8); f = slab(-.55, .55, -.55, .55, 0, 1.85, wall)[:4]+slab(-.345, .345, -.6, -.5, .06, 2., door, True)+slab(.2, .3, -.615, -.6, .95, 1.07, DARK, True)
    f += [q for x in (-.45, .45) for q in slab(x-.05, x+.05, -.565, -.55, .1, 1.75, door, True)]; X = np.linspace(-.58, .58, 7); L = [(x, 1.97+.33*np.sqrt(max(0, 1-(x/.58)**2))) for x in X]
    for (a, u), (b, v) in zip(L, L[1:]): f += [([(a, -.57, 1.8), (b, -.57, 1.8), (b, -.57, v), (a, -.57, u)], white, None), ([(b, .57, 1.8), (a, .57, 1.8), (a, .57, u), (b, .57, v)], white, None), ([(a, -.57, u), (b, -.57, v), (b, .57, v), (a, .57, u)], white, None)]
    return f+[([(s*.58, -s*.57, 1.8), (s*.58, s*.57, 1.8), (s*.58, s*.57, 1.97), (s*.58, -s*.57, 1.97)], white, None) for s in (1, -1)]


def _bin():   # square concrete litter bin with cut corners, narrower at the bottom, hollow
    ring = lambda b, z: [(x*b, y*b, z) for x, y in ((-.7, -1), (.7, -1), (1, -.7), (1, .7), (.7, 1), (-.7, 1), (-1, .7), (-1, -.7))]; f = []
    for (a, u), (b, v), c in (((.18, 0), (.235, .4), .55), ((.235, .4), (.25, .75), .6), ((.25, .75), (.2, .75), .68), ((.2, .75), (.185, .45), .3)):
        A, B = ring(a, u), ring(b, v); f += [((A[i], A[(i+1) % 8], B[(i+1) % 8], B[i]), (c, c*.98, c*.93), None) for i in range(8)]
    return f+[((B[i[0]], B[i[1]], B[i[2]], B[i[3]]), (.12, .12, .11), None) for i in ((0, 1, 2, 3), (0, 3, 4, 7), (7, 4, 5, 6))]


def _barrier_arm(l=6.15):   # closed arm of a gate: cabinet at +X, long white and short red fields, a rest at -X
    e, orange = l/2, (.86, .4, .1); f = slab(e-.175, e+.175, -.175, .175, -.3, 1.04, orange)+slab(e-.2, e+.2, -.2, .2, 1.04, 1.1, DARK, True)+slab(-e-.05, -e+.05, -.05, .05, -.3, .9, orange); x, i = e-.175, 0
    while x > -e-.1: w = min((.8, .3)[i % 2], x+e+.1); f += slab(x-w, x, -.03, .03, .9, 1., (WHITE, RED)[i % 2], True); x -= w; i += 1
    return f


BENCH = [[(x, y, z) for y, z in ((-.28, 0), (.28, 0), (.28, .75), (.16, .75), (-.28, .42))] for x in (-.8, .8)]   # collision: full height at the back; a low 0.4 m body overturned a car in game
SIGN, FIXED = 'TRAFFIC_PIG', None   # signs and posts are heavy and can be knocked over (user decision on one site); FIXED: static boxes
COURSE = dict(   # faces, (length, width, height) of the collision or its two end rings, physics
    delineator_left=(lambda: _delineator(False), (.3, .1, 1.35), SIGN), delineator_right=(lambda: _delineator(True), (.3, .1, 1.35), SIGN),
    arrows_left=(lambda: _arrows(False), (2.4, .12, 1.05), SIGN), arrows_right=(lambda: _arrows(True), (2.4, .12, 1.05), SIGN),
    hazard_left=(lambda: _plate('hazard', .44, 1.1, .4)+_post(1.5), (.5, .1, 1.5), SIGN), hazard_right=(lambda: _plate('hazard', .44, 1.1, .4, True)+_post(1.5), (.5, .1, 1.5), SIGN),
    warning=(lambda: _plate('warning', .7, .35, 1.5)+_post(1.85), (.1, .1, 1.85), SIGN), bale=(_bale, (.5, .45, .9), SIGN), bench=(_bench, BENCH, SIGN), cone=(_cone, (.3, .3, .48), 'TRAFFIC_CONE'),
    barrier=(lambda: _striped(-1, 1, .55, .9, 8)+[q for x in (-.8, .8) for q in slab(x-.04, x+.04, -.25, .25, 0, .05, STEEL)+slab(x-.03, x+.03, -.012, .012, .05, .56, STEEL)], (2, .3, .9), 'BANNER_FENCE'),
    **{f'countdown_{n}': (lambda n=n: _countdown(n), (.54, .1, 1.2), 'TRAFFIC_CONE') for n in (3, 2, 1)},
    photocell=(_photocell, (.3, .3, .62), 'TRAFFIC_CONE'), extinguisher=(_extinguisher, (.18, .18, .58), 'TRAFFIC_CONE'),
    table=(lambda: slab(-.8, .8, -.35, .35, .7, .74, WHITE, True)+[q for x in (-.72, .72) for y in (-.3, .3) for q in tube([(x, y, 0), (x, y, .7)], .015, STEEL, 4)], (1.6, .7, .74), 'BANNER_FENCE'),
    whiteboard=(_whiteboard, (.8, .5, 1.8), 'BANNER_FENCE'), crowd_barrier=(_crowd_barrier, (2.04, .1, 1.1), SIGN),
    toilet=(_toilet, (1.1, 1.1, 2.3), FIXED), bin=(_bin, (.5, .5, .75), FIXED), barrier_arm=(_barrier_arm, (6.5, .3, 1.1), FIXED),
    tent=(_tent, (2.88, 2.88, 2.12), FIXED), rail=(_rail, (.12, 7.07, 1.05), FIXED), logs=(_logs, (4., 2.5, 1.4), FIXED),
    pallets=(lambda: [q for k in range(8) for q in slab(-.6, .6, -.4, .4, k*.145+.09, k*.145+.13, WOOD, True)+slab(-.6, .6, -.38, -.28, k*.145, k*.145+.09, WOOD)+slab(-.6, .6, .28, .38, k*.145, k*.145+.09, WOOD)], (1.2, .8, 1.16), FIXED))


def course(kind, places):
    """Object of COURSE at every (x, y, z, rot). Call once per kind with all places. _left and _right of delineator and hazard: the side of the road it stands on; of arrows: where they point. Sizes eyeballed from photos.
    A movable object must not start inside the ground: give the highest ground under its foot as z. `rail` runs along the road with the same rot as a board."""
    if kind not in COURSE: raise SystemExit(f'course object {kind}: use one of {tuple(COURSE)}')
    faces, size, physics = COURSE[kind]; k = 'course_'+kind
    if physics: return lib.interactive(k, quads(k, faces(), [material('course', True), material(None, True)]), lib.prism('col_'+k, *(size if len(size) == 2 else (lib.rect(*size[:2], z) for z in (0, size[2])))), places, physics)
    l, w, h = size
    me = quads(k, faces(), [material(None, False)]*2); out = []
    for x, y, z, rot in places:
        out.append(lib.add_object(k, me, (x, y, z), rot, coll='assets')); c, s = np.cos(rot), np.sin(rot)
        m, n = int(np.ceil(l/5)), int(np.ceil(w/5)); parts = [((i+.5)*l/m-l/2, (j+.5)*w/n-w/2) for i in range(m) for j in range(n)]; size = (l/m, w/n)   # boxes at most 5 m long
        if kind == 'tent': parts = [(i*l/2, j*w/2) for i in (-1, 1) for j in (-1, 1)]; size = (.08, .08)   # its four legs only
        if kind == 'rail':
            for b in (-EDGE[1]/4, EDGE[1]/4): lib.static_box(k, x-b*s, y+b*c, z, EDGE[0], EDGE[1]/2, EDGE[2], rot)   # the concrete, also where it sticks out past the pipes
        for a, b in parts:
            lib.static_box(k, x+a*c-b*s, y+a*s+b*c, z, *size, h, rot, dict(tent='METAL_POLE', logs='TREE_STUMP', bin='TREE_STUMP').get(kind, 'METAL_BARRIER'))
    return out


PAINT = dict(black=((0, 1, 2), (.8, .8, .81)), charcoal=((0, 1, 2), (1, 1, 1)), grey=((7, 4), (.79, .79, .79)), white=((7, 7, 3), (.95, .95, .94)), red_yellow_band=((5,), (.9, .89, .88)), yellow_orange=((6,), (.93, .91, .89)), yellow=((3, 4), (.72, .6, .28)),
             red=((3, 4), (.59, .3, .26)), dark_red=((3, 4), (.48, .24, .23)), orange=((4,), (.63, .33, .24)), pink=((3,), (.7, .48, .48)), rust=((4,), (.48, .3, .2)), brown=((4,), (.45, .33, .24)), teal=((3, 4), (.2, .47, .47)))   # strips of the texture `tyre` of rbr_textures.py from the top, tint
PATTERN = dict(black=('black',), white=('white',), red=('red',), mixed=('red', 'white'), dark=('black', 'white'))   # colours from the bottom, repeated


def tyres(pattern, places, count=3, seed=1, n=14, physics='LOG', low=False):
    """Stacks of worn, unevenly piled tyres, one movable body each. pattern: a key of PATTERN or a tuple of colours from the bottom. places: (x, y, z) or (x, y, z, rot). Up to four different stacks take turns.
    Collision: 12 sides, 6 cm wider than the tyre, at least 3 tyres; see tyre_stack() in rbr_scene_lib.py for the reason. physics: LOG, or TRAFFIC_PIG for stacks as heavy as concrete.
    low=True allows 1 or 2 tyres, for loose tyres off the driving line."""
    if count < (1 if low else 3): raise SystemExit('tyres: a stack needs at least 3 tyres; a wheel may climb a lower one')
    colors = PATTERN.get(pattern, pattern)
    if isinstance(colors, str) or not set(colors) <= set(PAINT): raise SystemExit(f'tyres {pattern}: use one of {tuple(PATTERN)} or a tuple of {tuple(PAINT)}')
    f = load().path('model/textures/tyre.png')
    if not os.path.isfile(f): raise SystemExit(f'tyres: {f} is missing; run rbr_textures.py first')
    img = lib.image(f)
    if img.size[0] != img.size[1]: raise SystemExit(f'tyres: {f} is an older texture with 4 strips; run rbr_textures.py --only tyre')
    mat = bpy.data.materials.get('asset_tyre_movable') or lib.material('asset_tyre_movable', img, type='INTERACTIVE_OBJECT_VISUAL'); g = np.random.default_rng(seed); name = 'tyres_'+'_'.join(colors)+f'_{count}'; out = []
    for w in range(min(4, len(places))): out += lib.interactive(f'{name}_{w}', _stack(f'{name}_{w}', colors, count, g, mat, n), lib.prism(f'col_{name}_{w}', lib.ring(.37, 0, 12), lib.ring(.37, .2*count, 12)), places[w::4], physics)
    return out


def _stack(name, colors, count, g, mat, n):
    V, C, U, z0 = [], [], [], 0.; H = 1+g.uniform(-.09, .09, count); H *= count/H.sum(); a = 2*np.pi*np.arange(n+1)/n
    for i in range(count):
        strips, tint = PAINT[colors[i % len(colors)]]; q = g.choice(strips); tint = np.array(tint)*g.uniform(.93, 1.045)*(1+g.uniform(-.02, .02, 3)); k = g.uniform(.945, 1); d = g.uniform(-.028, .028, 2) if i else (0, 0); t0, u0 = g.uniform(0, .45), g.uniform(0, 1); top = i == count-1; lean = g.uniform(0, .012) if 0 < i < count-1 else 0; to = g.uniform(0, 2*np.pi)
        P = [(*p, s) for p, s in zip(PROFILE, (.5, .85, 1, .95, .95 if top else .7, 0))]; B = list(zip(P, P[1:]))
        if top: B += [((.25, .2, .98, .88), (.185, .188, .86, 0)), ((.185, .188, .86, .4), (.2, .03, .98, 0))]   # upper side wall and the dark hole
        for (r0, h0, v0, shade), (r1, h1, v1, _) in B:
            A, D = (np.c_[d[0]+r*k*np.cos(t0+a), d[1]+r*k*np.sin(t0+a), z0+h*H[i]+lean*np.cos(a-to)*r/.31] for r, h in ((r0, h0*1.), (r1, h1*1.))); y0, y1 = (1-(q+1-v)/8 for v in (v0, v1)); u = u0+np.arange(n+1)/n
            V += [(A[j], A[j+1], D[j+1], D[j]) for j in range(n)]; U += [((u[j], y0), (u[j+1], y0), (u[j+1], y1), (u[j], y1)) for j in range(n)]; C += [tint*shade]*n
        z0 += .2*H[i]
    V = np.array(V).reshape(-1, 3); F = np.arange(len(V)).reshape(-1, 4)[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3); c = np.repeat(C, 2, 0)*lib.RAMP(lib.normals(V, F))[:, None]
    return lib.mesh(name, V, F, [mat], uv=np.array(U)[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3, 2), color=np.repeat(np.minimum(c, lib.MAX_WHITE)[:, None], 3, 1))


def site_fence(joints, sheets=(None,)):
    """Open row of temporary fence panels, 3.5 x 2 m, between joints [(x, y, z), ...] exactly 3.5 m apart, z = ground. One concrete foot under every joint and end, a clamp between panels. Everything is movable and heavy (TRAFFIC_PIG).
    sheets: per panel 0-5 = black plastic sheet tied to the wires, each with other folds (4 has a loose corner), None = bare wires; a shorter list repeats. Sizes given by a user, sheets eyeballed from photos.
    The front of a sheet looks to the right of the row direction. Panels stay upright: each stands on its higher joint, so neighbouring joints may differ by at most .1 m."""
    J = np.array(joints, float); d = np.diff(J, axis=0); n = len(d)
    if n < 1 or not len(sheets) or not set(sheets) <= {None, *range(6)}: raise SystemExit('site_fence: give at least 2 joints, and sheets as a list of 0-5 or None')
    for i, (x, y, z) in enumerate(d):
        if abs(np.hypot(x, y)-3.5) > .02: raise SystemExit(f'site_fence: joints {i} and {i+1} are {np.hypot(x, y):.2f} m apart; a panel is 3.5 m')
        if abs(z) > .1: raise SystemExit(f'site_fence: joints {i} and {i+1} differ by {abs(z):.2f} m in height; at most .1 m, or the panel leaves its foot')
        if i and d[i-1, :2]@(x, y) < -.1: raise SystemExit(f'site_fence: the row turns by more than 90 degrees at joint {i}; the panels would touch')
    rot = np.arctan2(d[:, 1], d[:, 0]); u = np.c_[np.cos(rot), np.sin(rot)]; b = np.r_[u[:1], u[:-1]+u[1:], u[-1:]]; panels = {}   # b: direction of each foot, on the bisector
    for i in range(n): panels.setdefault((sheets[i % len(sheets)], i < n-1), []).append((*(J[i, :2]+J[i+1, :2])/2, J[i:i+2, 2].max(), rot[i]))
    pipe, concrete, out = (.3, .32, .33), (.36, .35, .33), []; mats = [material('site_fence', True, True), material(None, True)]
    for (w, clamp), places in panels.items():
        k = f'site_fence_{"bare" if w is None else w}{"" if clamp else "_end"}'; c, q = (6 if w is None else w) % 2/2, 1-(6 if w is None else w)//2/4
        f = [([(-1.75, 0, .08), (1.75, 0, .08), (1.75, 0, 2.08), (-1.75, 0, 2.08)], WHITE, ((c, q-.25), (c+.5, q-.25), (c+.5, q), (c, q)))]   # one plane, seen from both sides
        for x0, x1, z0, z1 in ((-1.75, -1.725, 0, 2.08), (1.725, 1.75, 0, 2.08), (-1.725, 1.725, .155, .18), (-1.725, 1.725, 2.025, 2.05)): f += slab(x0, x1, -.0125, .0125, z0, z1, pipe, True)
        if clamp: f += slab(1.71, 1.79, -.03, .03, 1.5, 1.56, STEEL, True)
        out += lib.interactive(k, quads(k, f, mats), lib.prism('col_'+k, lib.rect(3.38, .08, .17), lib.rect(3.38, .08, 2.05)), places)   # starts above the foot (.15): shapes that touch push each other
    R = [lib.rect(.24, .7, 0), lib.rect(.24, .7, .08), lib.rect(.18, .6, .15)]; f = [((p[i], p[j], q[j], q[i]), concrete, None) for p, q in zip(R, R[1:]) for i in range(4) for j in [(i+1) % 4]]+[(R[2], concrete, None)]
    f += [([(x, y+t, .154) for x, y, _ in lib.rect(.07, .06, 0)], BLACK, None) for t in (-.23, -.13, .13, .23)]   # spare holes
    return out+lib.interactive('site_fence_foot', quads('site_fence_foot', f, mats[1:]*2), lib.prism('col_site_fence_foot', lib.rect(.24, .7, 0), lib.rect(.2, .64, .15)), [(*p, np.arctan2(y, x)) for p, (x, y) in zip(J, b)])


def demo(lib_, ground):
    """Every object once, on the grass beside the first 100 m of the demo stage."""
    at = lambda x, y: (x, y, ground.z(x, y))
    for i, n in enumerate(VEHICLES): vehicle(n, *at(5+i*9, -14), np.pi/2)
    for i, n in enumerate((*BOARDS, *TIME)): board(n, [(*at(5+i*2, -9), 0.)])
    for i, n in enumerate(LOGOS): ad_frame(n, [(*at(24+i*5, -9), 0.)]); banner(n, *at(34+i*5, -9), 0.)
    for i, n in enumerate(COURSE): course(n, [(*at(5+i*5, -20), 0.)])
    for i, n in enumerate(PATTERN): tyres(n, [at(5+i*8+j*1.5, -23.5) for j in range(4)], 3+i % 2)
    for i, n in enumerate(PEOPLE): person(n, *at(50+i*1.5, -9), 0., far=False); person(n, *at(50+i*1.5, -11), 0., far=True)
    site_fence([at(5+i*3.5, -27) for i in range(8)], (0, 1, 2, 3, 4, 5, None))
