"""Draws the kit's own procedural textures (no photos, nothing loaded) -> model/textures/*.png.
Usage: rbr_textures.py [--season summer|autumn|winter|snow] [--only NAME,NAME] [--sheet SHEET.png]
Season: argument, else "season" in stage.json, else summer. Each texture has its own seed (its name), so changing one never changes another.
Sizes are powers of two. TILE = metres covered by one repeat (U, V); rbr_surface.py, rbr_scatter.py and rbr_backdrop.py import it and the atlas layouts from here.
Colours and pattern sizes are eyeballed: compare with photos of your place and edit, or put your own file under the same name (then use --only for the rest).
Textures that show more than one surface also get model/grip_masks/NAME.png for rbr_grip.py (red = second surface, green = the dirty middle, black = first).
--sheet writes a contact sheet; tiled textures are repeated there so that seams and obvious repetition show."""
import argparse, os, sys, zlib
import cv2, numpy as np

TILE = {'asphalt': (8, 8), 'asphalt_worn': (12, 12), 'asphalt_sand': (4, 4), 'concrete': (4, 4), 'paving': (4, 4), 'pavement': (4, 4), 'gravel': (4, 4), 'dirt': (5, 5), 'grass': (5, 5),
        'grass_worn': (5, 5), 'snow': (5, 5), 'kerb': (4, 1), 'marking_white': (4, 1), 'marking_yellow': (4, 1), 'wall_plaster': (4, 4), 'wall_concrete': (2, 2), 'bark': (1, 1), 'fence_mesh': (.5, .5), 'fence_panel': (1, 1),
        'fence_boards': (1.6, 1), 'treeline': (64, 16), 'tyre': (2, 1)}   # V = 1 for strips and fences: one repeat over the whole width or height
VERGES = {('asphalt', 'grass'): 'verge_asphalt_grass', ('asphalt', 'gravel'): 'verge_asphalt_gravel', ('asphalt', 'dirt'): 'verge_asphalt_dirt',
          ('gravel', 'grass'): 'verge_gravel_grass', ('gravel', 'dirt'): 'verge_gravel_dirt', ('dirt', 'grass'): 'verge_dirt_grass'}
KERB_SIDE = .7   # brightness of the vertical kerb face against the top (eyeballed; the vertex colours of rbr_surface.py darken it once more)
VERGE_U, VERGE_W, VERGE_N = 8., 4., 4   # metres along one repeat, metres across one strip, number of strips. All strips are identical near U = 0: change strip only there
def verge_v(strip, d): return (strip+.5+np.asarray(d)/VERGE_W)/VERGE_N   # V of a point d metres from the edge (d > 0: on the second, softer surface); strip 0 is at the bottom
PLANTS = {'tree_bare_a': (0, 0), 'tree_bare_b': (1, 0), 'tree_leafy_a': (2, 0), 'tree_leafy_b': (3, 0), 'poplar': (0, 1), 'conifer': (1, 1), 'bush': (2, 1), 'bush_evergreen': (3, 1)}   # plants.png: 4 x 2 cells (column, row from the top)
def plant_uv(name): c, r = PLANTS[name]; return c/4+.002, c/4+.248, 1-(r+1)/2+.003, 1-r/2-.001   # u0, u1, v0 (foot), v1
TUFT_ROWS = 4   # tufts.png: 2 columns x 4 rows, from the top: short, mixed, dry, tall stalks
def tuft_uv(row, col): return col/2+.004, col/2+.496, 1-(row+1)/4+.002, 1-row/4-.004

SEASONS = {   # blades = 3 grass colours; litter = fallen leaves (1 = a normal amount); leaf = 3 tree leaf colours
    'summer': dict(ground=(70, 82, 42), blades=((132, 146, 78), (102, 126, 56), (78, 104, 44)), litter=.12, leaf=((70, 98, 38), (86, 114, 46), (56, 82, 34)), dry=.12),
    'autumn': dict(ground=(86, 86, 50), blades=((150, 144, 88), (122, 128, 68), (94, 106, 52)), litter=2.5, leaf=((158, 116, 42), (172, 90, 36), (122, 112, 48)), dry=.4),
    'winter': dict(ground=(88, 96, 66), blades=((156, 156, 112), (128, 138, 88), (104, 118, 72)), litter=1., leaf=((96, 80, 54), (110, 90, 60), (80, 70, 48)), dry=.6),
    'snow':   dict(ground=(88, 90, 70), blades=((156, 148, 112), (132, 126, 92), (112, 108, 80)), litter=0., leaf=((96, 80, 54), (110, 90, 60), (80, 70, 48)), dry=1.)}
SOIL, SAND, LEAF_DARK, LEAF_LIGHT, SNOW = (106, 92, 72), (168, 158, 142), (56, 38, 24), (138, 100, 62), (226, 231, 238)

class Brush:
    """Drawing helpers for one texture h x w px; everything wraps at the edges."""
    def __init__(s, name, h, w=None): s.r = np.random.default_rng(zlib.crc32(name.encode())); s.h, s.w = h, w or h; s.Y, s.X = np.mgrid[:s.h, :s.w].astype('float32')
    def noise(s, cy, cx=None):   # smooth, 0..1; cell size in px must divide the texture size
        cx = cx or cy; q = np.pad(s.r.random((s.h//cy, s.w//cx)), 3, mode='wrap').astype('float32'); q = cv2.resize(q, None, fx=cx, fy=cy, interpolation=cv2.INTER_CUBIC); return q[3*cy:3*cy+s.h, 3*cx:3*cx+s.w]
    def mix(s, *cw): return sum(w*(s.noise(c)-.5) for c, w in cw)   # (cell, weight) pairs, centred on 0
    def flat(s, rgb, m=1.): return np.ones((s.h, s.w, 1), 'float32')*np.array(rgb, 'float32')*(np.broadcast_to(m, (s.h, s.w))[..., None])
    def copies(s, x0, y0, x1, y1):   # shifts at which a box touches the image
        return [(i*s.w, j*s.h) for i in (-1, 0, 1) for j in (-1, 0, 1) if x1+i*s.w > 0 and x0+i*s.w < s.w and y1+j*s.h > 0 and y0+j*s.h < s.h]
    def specks(s, n, r0, r1):   # grains, stones, leaves: value = shade of each one (.25..1), 0 = none
        m = np.zeros((s.h, s.w), 'uint8'); P = s.r.uniform((0, 0), (s.w, s.h), (n, 2)); R = s.r.uniform(r0, r1, n); A = s.r.uniform(.45, 1, n); K = s.r.uniform(0, 180, n); C = s.r.integers(64, 256, n)
        for (x, y), a, b, k, c in zip(P, R, A, K, C):
            for dx, dy in s.copies(x-a-1, y-a-1, x+a+1, y+a+1): cv2.ellipse(m, (int(x+dx), int(y+dy)), (max(1, round(a)), max(1, round(a*b))), k, 0, 360, int(c), -1, cv2.LINE_AA)
        return m/255.
    def cracks(s, n, steps, step=9):   # wandering thin lines, 0..1
        m = np.zeros((s.h, s.w), 'uint8')
        for _ in range(n):
            k0 = k = s.r.uniform(0, 2*np.pi); p = s.r.uniform((0, 0), (s.w, s.h)); q = [p]
            for _ in range(int(steps*s.r.uniform(.5, 1.5))): k = k0+.8*(k-k0)+s.r.normal(0, .4); p = p+step*np.array([np.cos(k), np.sin(k)]); q.append(p)
            q = np.array(q)
            for d in s.copies(*q.min(0), *q.max(0)): cv2.polylines(m, [np.int32(q+d)], False, 255, 1, cv2.LINE_AA)
        return m/255.
def over(a, b, m): return a+(np.asarray(b, 'float32')-a)*np.clip(m, 0, 1)[..., None]
def ramp(rgb0, rgb1, m): return np.array(rgb0, 'float32')+(np.array(rgb1, 'float32')-np.array(rgb0, 'float32'))*m[..., None]
def litter(b, img, amount, n=260, r=(2, 5)):
    if amount*n < 1: return img
    m = b.specks(int(n*amount), *r); return np.where(m[..., None] > .1, ramp(LEAF_DARK, LEAF_LIGHT, m), img)
def snowed(b, img, S, share):   # snow lying in irregular patches
    if S != 'snow': return img
    m = np.clip((b.mix((256, 1.), (64, .7), (16, .3), (4, .1))+share-.5)*6, 0, 1); return over(img, b.flat(SNOW, .95+b.mix((64, .06), (4, .05))), m)

# --- ground
def asphalt(b, S, tile=8, patches=3, wear=.5):
    px = b.w/tile; img = b.flat((142, 141, 142), .88+b.mix((256, .07), (64, .06), (16, .04), (2, .26))+.2*b.specks(90000, 1, 2.6))
    k = b.specks(14000, 1.5, 3); img = over(img, ramp((126, 120, 114), (206, 196, 188), k), np.clip((k-.45)*3, 0, .7)*np.clip(1.1+b.mix((256, 2.4), (64, 1.2)), 0, 1))   # pale aggregate, in areas
    wx, wy = b.mix((256, .3), (64, .1), (8, .03)), b.mix((256, .3), (64, .1), (8, .03))   # crooked patch edges, metres
    patched = np.zeros((b.h, b.w), 'float32'); cols = int(np.ceil(np.sqrt(patches))); spots = b.r.permutation(cols*cols)[:patches]
    for i, q in enumerate(spots):   # repaired patches: longer than wide, close in shade, partly weathered away
        cx, cy = ((q % cols+b.r.uniform(.3, .7))/cols*tile, (q//cols+b.r.uniform(.3, .7))/cols*tile); hw, hl = b.r.uniform(.35, .8), b.r.uniform(.9, 1.9); a = np.radians(b.r.uniform(-6, 6)+90*(i % 3 == 2)); tone = (.9, 1.05, .93)[i % 3]
        dx, dy = (b.X/px-cx+tile/2) % tile-tile/2, (b.Y/px-cy+tile/2) % tile-tile/2; u, v = dx*np.cos(a)+dy*np.sin(a)+wx, -dx*np.sin(a)+dy*np.cos(a)+wy; q = .25*hw; qx, qy = abs(u)-hw+q, abs(v)-hl+q
        d = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0))+np.minimum(np.maximum(qx, qy), 0)-q
        patched = np.maximum(patched, d < 0); img = over(img, b.flat((131, 130, 130), tone*(.96+b.mix((64, .1), (4, .12), (2, .36)))), np.clip(.5-d*px/5, 0, 1)*np.clip(1.45-1.2*b.noise(64), .35, 1)*.85)
        img = over(img, (56, 54, 52), .4*np.clip(1-abs(d)*px/3, 0, 1)*np.clip(2.6*b.noise(32)-.7, 0, 1))   # broken joint line
    img = over(img, (60, 58, 56), .62*np.maximum(b.cracks(int(9*wear)+2, 60), .6*b.cracks(int(40*wear), 16))); img = over(img, (168, 158, 144), .45*b.cracks(int(20*wear), 18))   # open and sand-filled cracks
    m = np.clip((b.mix((256, 1.), (64, .7), (16, .5), (4, .15))-.62+.25*wear)*4, 0, .75); b.grip = patched, m > .35; return over(img, b.flat((150, 145, 134), .88+b.mix((8, .3), (4, .4), (2, .5))), m)   # ravelled surface with grit
def asphalt_worn(b, S): return asphalt(b, S, 12, 5, 1.)
def asphalt_sand(b, S):
    a = b.flat((138, 137, 138), .9+b.mix((32, .07), (2, .26))+.2*b.specks(20000, 1, 2.6)); img = b.flat(SAND, .9+b.mix((64, .2), (8, .16), (2, .22))); m = .72+b.mix((128, .7), (32, .5), (8, .2)); b.grip = m > .75, m > .4; img = over(a, img, m); return snowed(b, litter(b, img, SEASONS[S]['litter'], 140), S, .55)
def concrete(b, S):
    img = b.flat((168, 167, 163), .92+b.mix((256, .07), (64, .08), (16, .06), (4, .08), (2, .14))); img = over(img, (92, 88, 82), .55*np.maximum(b.cracks(7, 40), .5*b.cracks(16, 14))); j = np.minimum((b.X+256) % 512, (b.Y+256) % 512)
    return over(over(img, b.flat((112, 104, 92)), np.clip(b.mix((128, .8), (32, .9), (8, .4))-.3, 0, .4)), (74, 70, 64), .5*(j < 4))   # stains, joints every 2 m
def slabs(b, rows, cols, rgb, gap, dirt, spread, offset=.5):   # rectangular units in running bond
    ph, pw = b.h/rows, b.w/cols; j = (b.Y//ph).astype(int); u = (b.X+(j % 2)*pw*offset) % b.w; i = (u//pw).astype(int); d = np.minimum.reduce([u % pw, pw-1-u % pw, b.Y % ph, ph-1-b.Y % ph])+2.2*(b.noise(8)-.5)
    img = b.flat(rgb, b.r.normal(1, spread, (rows, cols))[j, i]*(.93+b.mix((128, .16), (16, .1), (2, .16)))); img = over(img, b.flat((92, 88, 72), .9+b.mix((4, .5))), np.clip(gap-d, 0, 1)*.8)
    return over(img, b.flat((146, 136, 118), .9+b.mix((8, .3), (2, .3))), np.clip(b.mix((256, .5), (64, .9), (16, .6), (4, .4))-.12, 0, .6)*dirt)
def paving(b, S): return snowed(b, litter(b, slabs(b, 40, 20, (154, 150, 146), 2.2, .7, .08), SEASONS[S]['litter'], 90), S, .35)      # 20 x 10 cm blocks
def pavement(b, S): return snowed(b, litter(b, slabs(b, 8, 8, (166, 164, 159), 3.2, .8, .035, 0), SEASONS[S]['litter'], 90), S, .55)   # 50 cm slabs
def gravel(b, S):
    img = b.flat((150, 145, 134), .9+b.mix((256, .05), (64, .1), (16, .12), (4, .2), (2, .25)))
    for n, r0, r1 in ((16000, 1, 2.5), (5000, 2, 5), (700, 4, 8)): k = b.specks(n, r0, r1); img = np.where(k[..., None] > .1, ramp((96, 92, 84), (196, 190, 178), k), img); img = over(img, img*.72, .8*np.clip(np.roll(k, 1, 0)-k, 0, 1))
    return snowed(b, over(img, b.flat(SOIL, 1.1+b.mix((4, .3))), np.clip(b.mix((256, .4), (32, .9), (8, .4))-.25, 0, .5)), S, .5)
def dirt(b, S):
    img = b.flat((134, 118, 94), .92+b.mix((256, .08), (64, .14), (16, .16), (4, .16), (2, .2))); img = over(img, b.flat((92, 78, 60), .95+b.mix((4, .2))), np.clip(b.mix((256, .5), (64, .8), (16, .8), (4, .4))-.2, 0, .5))
    k = b.specks(2600, 1, 4); img = over(img, ramp((96, 90, 80), (172, 164, 150), k), np.clip(k*2, 0, .7)); return snowed(b, litter(b, img, SEASONS[S]['litter'], 260), S, .5)
def snow(b, S): return b.flat(SNOW, .95+b.mix((256, .06), (64, .06), (16, .05), (4, .04), (2, .04)))
def grass(b, S, worn=False):
    s = SEASONS[S]; img = b.flat(s['ground'], .9+b.mix((128, .25), (8, .4))); n = 42000; P = b.r.uniform(0, b.w, (n, 2)); K = b.r.normal(-1.57, 1.1, n); L = b.r.uniform(6, 17, n); T = b.r.uniform(.6, 1.3, n); C = b.r.choice(3, n, p=(.25, .45, .3)); Q = P+L[:, None]*np.c_[np.cos(K), np.sin(K)]; col = np.array(s['blades'], float)[C]*T[:, None]
    img = np.ascontiguousarray(img, 'float32')
    for p, q, c in zip(P, Q, col):
        for dx, dy in b.copies(*np.minimum(p, q)-1, *np.maximum(p, q)+1): cv2.line(img, (int(p[0]+dx), int(p[1]+dy)), (int(q[0]+dx), int(q[1]+dy)), c.tolist(), 1, cv2.LINE_AA)
    img = img*(1+b.mix((256, .06), (64, .12)))[..., None]; img = over(img, img*np.array((1.22, 1.08, .92)), np.clip(b.mix((128, 1.4), (32, .8))+s['dry']-.3, 0, .7))   # yellowed areas
    if worn: img = over(img, b.flat(SOIL, 1+b.mix((64, .3), (8, .3), (2, .35))), .5+b.mix((128, 1.2), (32, 1.), (8, .6)))
    img = litter(b, img, s['litter']*(12 if worn else 1), 260, (2, 6)); return snowed(b, img, S, .62 if worn else 1.0)
def grass_worn(b, S): return grass(b, S, True)
def kerb(b, S):   # 1 m stones along U, 1 m of V; the side (V below KERB_LINE = .33 of rbr_surface.py) is darker, because a face of 5-15 cm is less than one texel of the shadow map
    d = np.minimum(b.X % 256, 255-b.X % 256)+3*(b.noise(16)-.5); img = b.flat((170, 169, 165), (.92+b.mix((64, .08), (16, .12), (4, .14), (2, .18)))*b.r.normal(1, .03, 4)[(b.X//256).astype(int)]); img = over(img, (84, 80, 72), np.clip(3-d, 0, 1)*.85); return img*(KERB_SIDE+(1-KERB_SIDE)*np.clip((1-(b.Y+.5)/b.h-.3)/.03, 0, 1))[..., None]

def verge(b, S, a, c, G):
    """Edge of two surfaces: strips with the edge in the middle, a below (d < 0), c above. The edge wanders and has soil, litter or crumbs beside it."""
    W, H = b.w, b.h//VERGE_N; q = Brush.__new__(Brush); q.r, q.h, q.w = b.r, H, W; q.Y, q.X = np.mgrid[:H, :W].astype('float32')
    def lay(name, k):   # the surface's own texture at strip scale, another part of it for each strip
        t = G(name); rep = 1 if TILE[name][0] >= VERGE_U else 2; t = cv2.resize(t, (W//rep, max(H, H*2//rep)), interpolation=cv2.INTER_AREA); return np.tile(np.roll(t, -k*H//2, 0)[:H], (1, rep, 1))
    d = (.5-(np.arange(H)+.5)/H)[:, None]*VERGE_W; u = np.minimum(np.arange(W), W-np.arange(W))/W*VERGE_U; same = np.clip((u-.1)/.8, 0, 1)[None, :, None]; soil = q.flat(SOIL, 1+q.mix((64, .3), (8, .3), (2, .35))); sand = q.flat(SAND, .92+q.mix((8, .3), (2, .3))); out = []; grip = []; soft = .5 if c == 'gravel' else 1.; s = SEASONS[S]
    for k, (wave, dirty, leaves, sandy) in enumerate(((.05, .14, .4, .2), (.09, .38, .5, .5), (.07, .22, 1.4, .3), (.2, .6, .7, .8))):   # clean, earthy, leafy, broken
        e = d+q.mix((256, 2.4*wave), (128, 2.4*wave), (32, 1.2*wave), (8, .03)); img = over(lay(a, k), soil if soft == 1 else .5*soil+.5*sand, np.clip(e*22+.5, 0, 1)); t = np.clip((e-dirty*soft*(.3+1.4*q.noise(128))+q.mix((32, .2), (16, .2), (4, .22)))*7, 0, 1); img = over(img, lay(c, k), t)
        p = np.clip(1-abs(e+.12)/(.25+.6*sandy), 0, 1)*np.clip(1.5*q.noise(64)+q.mix((8, .6))-.45+.3*sandy, 0, .7)*(.4+sandy); grip.append(np.dstack([t > .5, (e > 0) | (p > .3)]).astype('float32')); img = over(img, sand*.92, p); img = over(img, img*.6, np.clip(1-abs(e)*26, 0, 1)*np.clip(1.4*q.noise(64)-.55, 0, .35))
        if k == 3: g = q.specks(2600, 1.5, 4)*((abs(e) < .5) & (q.noise(32) > .3+abs(e))); img = np.where(g[..., None] > .1, ramp((78, 76, 74), (166, 162, 158), g), img)   # crumbs
        n = int(1500*leaves*s['litter'])
        if n: g = q.specks(n, 3, 6)*(np.clip(1.1-abs(e-.45)/.9, 0, 1)*q.noise(64) > .32); img = np.where(g[..., None] > .1, ramp(LEAF_DARK, LEAF_LIGHT, g), img)
        if S == 'snow': img = over(img, q.flat(SNOW, .93+q.mix((64, .08), (4, .06))), np.clip((e-.25+q.mix((128, .7), (32, .35), (8, .15)))*5, 0, 1))
        out.append(img)
    b.grip = np.moveaxis(np.vstack([np.where(same > .5, o, grip[0]) for o in grip][::-1]), 2, 0); return np.vstack([out[0]*(1-same)+o*same for o in out][::-1])

# --- walls, fences, paint, tyres
def grey(b, base, m): return b.flat((base,)*3, m)
def wall_plaster(b, S): return grey(b, 226, 1+b.mix((256, .06), (64, .06), (8, .05), (2, .07))-.08*b.noise(256, 8))   # nearly white: the vertex colour tints it
def wall_concrete(b, S): return grey(b, 208, 1+b.mix((128, .1), (32, .08), (8, .07), (2, .12)))   # no direction, so low steps do not look stretched
def bark(b, S): q = .65*b.noise(32, 4)+.35*b.noise(16, 8); return over(b.flat((88, 78, 68), .4+.9*np.clip((q-.2)/.6, 0, 1)*(.8+.4*b.noise(64))), (72, 80, 52), np.clip(b.mix((64, 1.))-.15, 0, .35))
def marking(b, S, rgb): d = b.mix((16, .5), (8, .3), (4, .3), (2, .2))+.25*b.mix((64, 1.)); e = np.minimum(b.Y, b.h-1-b.Y)/b.h; return np.dstack([b.flat(rgb, .78+.35*b.noise(16)), np.clip((d-np.quantile(d, .3)+.6*np.clip(e*8-.5, -.4, 0))*1400+110, 0, 240)])   # worn through in places
def marking_white(b, S): return marking(b, S, (206, 206, 200))
def marking_yellow(b, S): return marking(b, S, (204, 164, 62))
def fence_mesh(b, S): d = np.minimum((b.X+b.Y) % 32, (b.X-b.Y) % 32); return np.dstack([b.flat((112, 118, 112)), np.where((d < 3) | (d > 29), 235, 0)])
def fence_panel(b, S): return np.dstack([b.flat((58, 82, 62)), np.where((b.X % 16 < 3) | (b.Y % 64 < 4) | (b.Y > 250), 245, 0)])
def fence_boards(b, S): t = b.r.normal(1, .07, 8)[(b.X//32).astype(int)]*np.where(b.X % 32 < 2.5, .5, 1)*(.93+.22*(b.noise(64, 4)-.5)+b.mix((32, .12))); return b.flat((150, 138, 120), t*(1-.3*np.clip((b.Y-205)/50+b.mix((32, .8)), 0, 1)))
def tyre(b, S):   # atlas of 8 strips: u once around the tyre, v from the lower side wall over the tread to the upper one
    """From the top: 0-2 bare rubber with three treads; 3, 4 white paint, lightly and heavily worn, to be tinted by vertex colours; 5 yellow band on red; 6 worn yellow to orange; 7 remains of white paint."""
    H = b.h//8; q = Brush.__new__(Brush); q.r, q.h, q.w = b.r, H, b.w; q.Y, q.X = np.mgrid[:H, :b.w].astype('float32'); v = (q.Y+.5)/H; side = abs(v-.5)*2; clip = np.clip; T = 16
    def tread(k):   # 1 = block, 0 = groove
        slope, shift, w, lines, lw = ((.9, T/2, 1.8, (.36, .5, .64), 2.2), (-.5, 0, 1.6, (.29, .43, .57, .71), 1.8), (.8, T/2, 1.8, (.3, .43, .57, .7), 1.8))[k]; g = (q.X+abs(q.Y-H/2)*slope+(q.Y > H/2)*shift) % T
        m = np.where(side < .74, np.minimum(g, T-g) > w, True) & (np.min([abs(v-c) for c in lines], 0)*H > lw) & (abs(side-.8) > .025); return cv2.GaussianBlur(m.astype('float32'), (0, 0), .7)
    def rubber(m): return over(q.flat((61, 60, 59), (.3+.7*m)*(1+q.mix((32, .25), (4, .22)))), (108, 98, 84), clip((q.noise(32, 64)-.45)*.8, 0, .5)*(.35+.65*v)*(1.55-.55*m))   # dust gathers low and in the grooves
    def painted(k, share, rgb):   # paint left on `share` of the strip; shoulders and block edges wear first
        m = tread(k); left = .5*q.noise(16, 32)+.3*q.noise(4, 8)+.2*q.noise(2)+.25*q.noise(64, 128)-.5*m*(1-cv2.GaussianBlur(m, (0, 0), 2.5))-.12*np.exp(-((side-.68)/.1)**2)
        return over(rubber(m), np.array(rgb, 'float32')*(.86+q.mix((32, .28), (4, .2)))[..., None], clip((left-np.quantile(left, 1-share))*14, 0, 1)*clip((m-.35)*3, 0, 1))
    white, yellow = (222, 222, 222), (214, 178, 38); band = clip((.13-abs(v-.42+.05*q.mix((16, 1.)))-.03*q.mix((4, 1.)))*40, 0, 1)
    return np.vstack([rubber(tread(k)) for k in range(3)]+[painted(0, .8, white), painted(2, .56, white), painted(1, .84, ramp((140, 50, 52), yellow, band)), painted(0, .66, ramp(yellow, (196, 104, 40), clip((q.noise(16, 64)-.45)*5, 0, 1))), painted(1, .4, (184, 182, 178))])

# --- plants
def fit(a, c, h=1024, w=512, gap=6):   # crop to the drawing, trunk in the middle, foot at the bottom, stretched to the cell
    ys, xs = np.nonzero(a > 40); m = a.shape[1]//2; r = max(m-xs.min(), xs.max()-m)+1; q = np.s_[ys.min():, max(m-r, 0):m+r]; f = lambda x: cv2.resize(x[q].astype('float32'), (w-2*gap, h-gap), interpolation=cv2.INTER_AREA)
    A, C = np.zeros((h, w), 'float32'), np.zeros((h, w, 3), 'float32'); pre = f(c*(a[..., None]/255.)); A[gap:, gap:w-gap] = f(a); C[gap:, gap:w-gap] = pre/np.maximum(A[gap:, gap:w-gap, None]/255, 1e-3); return A, np.clip(C, 0, 255)
def tree(r, spread, lift, trunk, shrink, leaf=None, bark_rgb=(74, 67, 60), n=1100, ss=2, column=False):
    """Branches drawn recursively; with leaf colours also clumps of leaves, lit from above. Of several tries the most even crown is kept. column = narrow tree with a straight trunk."""
    def grow(x, y, k, l, t, p):
        if p == 0 or l < 5: tips.append((x, y)); return
        for i in range(5):
            k += r.normal(0, .09); x2, y2 = x+np.sin(k)*l/5, y-np.cos(k)*l/5
            if not (8 < x2 < n-8 and 8 < y2 < n): return
            P = (int(x*ss), int(y*ss)), (int(x2*ss), int(y2*ss)); w = max(1, round(t*ss*(1-.35*i/5)*.8)); f = r.uniform(.75, 1.25); cv2.line(A, *P, 255, w, cv2.LINE_AA); cv2.line(C, *P, tuple(int(v*f) for v in bark_rgb), w+1); x, y = x2, y2
            if p < 4: tips.append((x, y))
            if p < 8 and i > 0 and r.random() < .4: grow(x, y, (k+r.choice([-1, 1])*r.uniform(.5, 1.2)*spread)*lift, l*r.uniform(.5, .75), t*.5, p-1)
        for s in (-1, 1): grow(x, y, (k+s*r.uniform(.25, .6)*spread)*lift, l*shrink*r.uniform(.85, 1.1), t*.68, p-1)
    best = None
    for _ in range(1 if column else 8):
        A = np.zeros((n*ss, n*ss), 'uint8'); C = np.zeros((n*ss, n*ss, 3), 'uint8'); tips = []
        if column:
            cv2.line(A, (n, n*ss), (n, n*ss//7), 255, 20); cv2.line(C, (n, n*ss), (n, n*ss//7), bark_rgb, 21)
            for q in r.uniform(0, 1, 80): grow(n/2, n*(.95-.8*q), r.choice([-1, 1])*r.uniform(.3, .6), n*(.05+.07*min(1, 4*q)*(1-.8*q)), 5, 3)
        else: grow(n/2, n-1, 0, n*trunk, 19, 6)
        T = np.array(tips); bad = abs(T[:, 0].mean()-n/2)/T[:, 0].std()+.6*abs(((T[:, 0]-n/2)**3).mean())**(1/3)/T[:, 0].std()+(T[:, 1].max() > n*.86)*.5
        if best is None or bad < best[0]: best = bad, A, C, T
    _, A, C, T = best
    if leaf:
        k = 160 if column else 90; mid, half = T.mean(0), T.std(0)*1.75; a, q = r.uniform(0, 2*np.pi, k), np.sqrt(r.random(k)); hub = np.where(r.random(k)[:, None] < (.9 if column else .45), T[r.integers(0, len(T), k)], mid+half*np.c_[np.cos(a)*q, np.sin(a)*q])   # clumps give light and dark masses instead of an even green
        size = r.uniform(.02, .035, k)*n if column else r.uniform(.035, .075, k)*n; near = r.integers(0, k, 26000); a = r.uniform(0, 2*np.pi, 26000); rel = (size[near]*np.sqrt(r.random(26000))*r.uniform(.8, 1.15, 26000))[:, None]*np.c_[np.cos(a), .8*np.sin(a)]; P = np.clip(hub[near]+rel, 10, n-10); top, low = P[:, 1].min(), P[:, 1].max()
        light = np.clip(.78-.0075*rel[:, 1]+.003*rel[:, 0]-.25*(P[:, 1]-top)/(low-top)+r.normal(0, .12, len(P)), .32, 1.25); o = np.argsort(light+r.normal(0, .15, len(P))); shade = r.normal(1, .06, k)
        for (x, y), l, i in zip(P[o], light[o], near[o]):
            c = np.array(leaf[r.integers(3)])*l*1.25*shade[i]; g = (int(x*ss), int(y*ss)); ax = (int(r.integers(4, 9)), int(r.integers(3, 6))); k = r.uniform(0, 180); cv2.ellipse(A, g, ax, k, 0, 360, 255, -1); cv2.ellipse(C, g, ax, k, 0, 360, tuple(int(v) for v in np.clip(c, 0, 255)), -1)
    return fit(A, C)
def needles(r, half=.42, low=.97, n=7000, rgb=(44, 62, 42), power=.8, h=1024, w=512, snow=False):
    A = np.zeros((h, w), 'uint8'); C = np.zeros((h, w, 3), 'uint8'); cv2.line(A, (w//2, int(h*.5)), (w//2, h), 255, 14); cv2.line(C, (w//2, int(h*.5)), (w//2, h), (66, 56, 46), 14)
    for y in np.sort(r.uniform(.02, low, n)):
        tier = .72+.28*((y*13) % 1); R = half*w*y**power*tier*r.uniform(.72, 1); u = r.uniform(-1, 1); x = w/2+u*R; l = r.uniform(8, 26); k = r.uniform(-.5, .5)+u*.9; q = (int(x+np.sin(k)*l), int(y*h+l*.55)); f = r.uniform(.55, 1.35)*(1-.25*abs(u))*(.75+.45*((y*13) % 1)); c = SNOW if snow and r.random() < .4*((y*13) % 1) else [v*f for v in rgb]; g = int(r.integers(2, 6))
        cv2.line(A, (int(x), int(y*h)), q, 255, g); cv2.line(C, (int(x), int(y*h)), q, [int(min(v, 255)) for v in c], g)
    return A.astype('float32'), C.astype('float32')
def shrub(r, leaf, twigs=((78, 66, 52), (88, 80, 52), (82, 84, 56)), n=60, h=1024, w=900):
    A = np.zeros((h, w), 'uint8'); C = np.zeros((h, w, 3), 'uint8'); tips = []; inside = lambda x, y, f: ((x-w/2)/(w*.48))**2+((h-y)/(h*.97))**2 < f and y < h
    def grow(x, y, k, l, t, p):
        for _ in range(4):
            k += r.normal(0, .14); x2, y2 = x+np.sin(k)*l/4, y-np.cos(k)*l/4
            if not inside(x2, y2, 1-.45*r.random()**2): return
            c = [int(v*f) for f in [r.uniform(.6, 1.3)] for v in twigs[r.integers(3)]]; P = (int(x), int(y)), (int(x2), int(y2)); cv2.line(A, *P, 255, max(1, round(t)), cv2.LINE_AA); cv2.line(C, *P, c, max(1, round(t))+1); x, y = x2, y2; tips.append((x, y))
            if p and r.random() < .8: grow(x, y, k+r.choice([-1, 1])*r.uniform(.3, .8), l*.6, t*.6, p-1)
    for _ in range(n): u = r.uniform(-1, 1); grow(w/2+u*w*.2, h-1, u*.45+r.normal(0, .15), h*r.uniform(.45, .85)*(1-.3*abs(u)), 5, 3)
    if leaf:
        T = np.array(tips); P = T[r.integers(0, len(T), 9000)]+r.normal(0, 16, (9000, 2)); L = np.clip(1.15-.55*(P[:, 1]/h)+r.normal(0, .16, len(P)), .4, 1.35); o = np.argsort(L+r.normal(0, .2, len(P)))
        for (x, y), l in zip(P[o], L[o]):
            if inside(x, y, .97): k = r.uniform(0, 180); ax = (int(r.integers(6, 13)), int(r.integers(4, 8))); cv2.ellipse(A, (int(x), int(y)), ax, k, 0, 360, 255, -1); cv2.ellipse(C, (int(x), int(y)), ax, k, 0, 360, [int(min(v*l, 255)) for v in leaf[r.integers(3)]], -1)
    return fit(A, C)
def bleed(rgb, a):   # carry the colour out under the transparent part, so that mipmaps show no pale rims
    m = (a > 8).astype('float32'); f = rgb.astype('float32')*m[..., None]; seen = m.copy(); have = m.copy()
    for k in (5, 9, 17, 33, 65, 129): x = cv2.blur(f*have[..., None], (k, k)); w = cv2.blur(have, (k, k)); new = (w > 1e-3) & (have == 0); f[new] = x[new]/w[new][:, None]; have[new] = 1
    f[have == 0] = rgb[m > 0].mean(0); return np.dstack([f, a])
def plants(b, S):
    s = SEASONS[S]; r = b.r; A = np.zeros((2048, 2048), 'float32'); C = np.zeros((2048, 2048, 3), 'float32'); green = SEASONS['summer']['leaf'] if S != 'autumn' else s['leaf']; on = s['leaf'] if S in ('summer', 'autumn') else None
    make = {'tree_bare_a': lambda: tree(r, 1., .96, .24, .74), 'tree_bare_b': lambda: tree(r, .8, .93, .3, .72), 'tree_leafy_a': lambda: tree(r, 1., .96, .23, .74, green), 'tree_leafy_b': lambda: tree(r, .85, .94, .27, .73, [np.array(c)*(.92, .95, 1.) for c in green]),
            'poplar': lambda: tree(r, .5, .7, 0, .8, on, column=True), 'conifer': lambda: needles(r, snow=S == 'snow'), 'bush': lambda: shrub(r, on), 'bush_evergreen': lambda: needles(r, .44, .98, 9000, (58, 76, 50), .3, snow=S == 'snow')}
    for k, (c, w) in PLANTS.items(): a, q = make[k](); y, x = w*1024, c*512; A[y:y+1024, x:x+512] = a; C[y:y+1024, x:x+512] = q
    return bleed(C, A)
def tufts(b, S):
    s = SEASONS[S]; g = np.array(s['blades'], float); dry = np.array(((178, 162, 122), (156, 142, 104), (126, 114, 82)), float); r = b.r; A = np.zeros((1024, 1024), 'uint8'); C = np.zeros((1024, 1024, 3), 'float32')
    for row, (cols, n, hh, t) in enumerate(((g*.95, 420, (70, 200), 5), (np.r_[g, dry[:1]], 380, (80, 235), 5), (dry, 320, (90, 245), 4), (dry*.9, 110, (130, 250), 3))):
        for col in (0, 1):
            a, c = np.zeros((256, 512), 'uint8'), np.zeros((256, 512, 3), 'float32')
            for j in range(n):
                x = r.uniform(22, 490); h = r.uniform(*hh)*(1-.75*abs(x/256-1)**3); k = r.normal(0, .22); f = np.linspace(0, 1, 7); q = np.c_[np.clip(x+k*h*f**2, 3, 508), 255-h*f].astype('int32'); rgb = cols[r.integers(len(cols))]*r.uniform(.72, 1.1)
                for u in range(6): w = max(int(t*(1-u/6)), 2); cv2.line(a, q[u].tolist(), q[u+1].tolist(), 255, w); cv2.line(c, q[u].tolist(), q[u+1].tolist(), (rgb*(.8+.3*u/6)).tolist(), w)
                if row == 3 and j % 3 == 0: cv2.ellipse(a, q[6].tolist(), (3, 11), k*40, 0, 360, 255, -1); cv2.ellipse(c, q[6].tolist(), (3, 11), k*40, 0, 360, (rgb*.8).tolist(), -1)
            A[row*256:row*256+256, col*512:col*512+512] = a; C[row*256:row*256+256, col*512:col*512+512] = c
    return bleed(C, A.astype('float32'))
def treeline(b, S, G):   # 64 x 16 m belt of trees, wraps in U; back rows paler
    at = G('plants'); names = ['tree_leafy_a', 'tree_leafy_b', 'poplar'] if S in ('summer', 'autumn') else ['tree_bare_a', 'tree_bare_b', 'poplar']; H, W = b.h, b.w; c, a = np.zeros((H, W, 3), 'float32'), np.zeros((H, W), 'float32')
    def paste(name, x, h, w, f):
        col, row = PLANTS[name]; q = cv2.resize(at[row*1024:row*1024+1024, col*512:col*512+512], (w, h), interpolation=cv2.INTER_AREA); q = q[:, ::-1] if b.r.random() < .5 else q; ix = (np.arange(w)+x) % W; sl = np.s_[H-h:H]; qa = q[..., 3]/255; m = a[sl][:, ix]; o = qa+m*(1-qa)
        c[H-h:H, ix] = ((q[..., :3]*f+np.array((146, 150, 150))*(1-f)*.8)*qa[..., None]+c[sl][:, ix]*(m*(1-qa))[..., None])/np.maximum(o, 1e-3)[..., None]; a[H-h:H, ix] = o
    for k, n in enumerate((34, 30, 22)):
        for i in range(n): h = int(b.r.uniform(300, 505-k*30)); t = names[b.r.choice(3, p=(.45, .45, .1))]; paste(t, int((i+b.r.uniform(-.4, .4))*W/n) % W, h, int(h*b.r.uniform(.5, .72)*(.6 if t == 'poplar' else 1)), (.62, .8, 1)[k])
    for i in range(80): h = int(b.r.uniform(50, 130)); paste('bush', int(b.r.integers(W)), h, int(h*b.r.uniform(1, 1.6)), .8)
    return bleed(c, a*255)

SIZES = {'asphalt': (2048, 2048), 'asphalt_worn': (2048, 2048), 'kerb': (256, 1024), 'marking_white': (64, 1024), 'marking_yellow': (64, 1024), 'wall_plaster': (512, 512), 'wall_concrete': (512, 512), 'bark': (512, 512),
         'fence_mesh': (256, 256), 'fence_panel': (256, 256), 'fence_boards': (256, 256), 'tyre': (1024, 1024), 'plants': (2048, 2048), 'tufts': (1024, 1024), 'treeline': (512, 2048), **{v: (2048, 2048) for v in VERGES.values()}}
NAMES = [*TILE, 'plants', 'tufts', *VERGES.values()]
ONCE_V = {'kerb', 'marking_white', 'marking_yellow', 'fence_panel', 'fence_boards', 'treeline', 'tyre', *VERGES.values()}; ATLAS = {'plants', 'tufts'}   # ONCE_V: repeats along U only

def seam(img, axis):   # step across the wrap / usual step between neighbours; about 1 = no seam
    q = np.moveaxis(img.astype('float32'), axis, 0); q = q[..., :3]*q[..., 3:]/255 if q.shape[-1] == 4 else q; return float(abs(q[0]-q[-1]).mean()/max(np.percentile(abs(np.diff(q, axis=0)).mean(tuple(range(1, q.ndim))), 95), 1e-6))
GRIP = {}   # texture -> (second surface, middle surface), 0..1 per pixel, filled while drawing; rbr_grip.py reads it as model/grip_masks/*.png
def build(season, only=None, save=None):
    done = {}
    def get(name):
        if name not in done:
            b = Brush(name, *SIZES.get(name, (1024, 1024))); pair = next((k for k, v in VERGES.items() if v == name), None)
            img = verge(b, season, *pair, get) if pair else treeline(b, season, get) if name == 'treeline' else globals()[name](b, season); done[name] = np.clip(img, 0, 255).astype('uint8').astype('float32')
            if hasattr(b, 'grip'): GRIP[name] = b.grip
        return done[name]
    for n in only or NAMES:
        if save: save(n, get(n).astype('uint8'))
        else: get(n)
    return {n: done[n].astype('uint8') for n in only or NAMES}
def sheet(T, path, s=300):
    cells = []
    for n, t in T.items():
        rgb = t[..., :3].astype('float32'); a = t[..., 3:]/255. if t.shape[2] == 4 else 1.; rgb = rgb*a+np.array((150, 175, 205))*(1-a); rep = (1, 1) if n in ATLAS else (1, 3) if n in ONCE_V else (3, 3); h, w = rgb.shape[0]*rep[0], rgb.shape[1]*rep[1]; k = min(s/h, s/w)
        q = np.tile(cv2.resize(rgb, (max(1, round(w*k/rep[1])), max(1, round(h*k/rep[0]))), interpolation=cv2.INTER_AREA), (*rep, 1)); c = np.full((s+24, s+8, 3), 30, 'uint8'); c[20:20+min(q.shape[0], s), 4:4+min(q.shape[1], s)] = q[:s, :s]; cv2.putText(c, n, (6, 14), cv2.FONT_HERSHEY_SIMPLEX, .45, (240,)*3, 1, cv2.LINE_AA); cells.append(c)
    while len(cells) % 6: cells.append(cells[0]*0+30)
    cv2.imwrite(path, np.vstack([np.hstack(cells[i:i+6]) for i in range(0, len(cells), 6)])[..., ::-1])

def main():
    from rbr_config import load
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('--season', choices=SEASONS); p.add_argument('--only', default=''); p.add_argument('--sheet'); o = p.parse_args(); cfg = load(); season = o.season or cfg.raw.get('season') or 'summer'; only = [x for x in o.only.split(',') if x]
    if season not in SEASONS: sys.exit(f'season "{season}" in stage.json: use one of {", ".join(SEASONS)}')
    if bad := [x for x in only if x not in NAMES]: sys.exit(f'unknown texture {", ".join(bad)}; known: {", ".join(NAMES)}')
    out = cfg.path('model/textures'); os.makedirs(out, exist_ok=True); worst = []
    def save(n, t):
        if not cv2.imwrite(f'{out}/{n}.png', cv2.cvtColor(t, cv2.COLOR_RGBA2BGRA if t.shape[2] == 4 else cv2.COLOR_RGB2BGR)): sys.exit(f'cannot write {out}/{n}.png')
        if n in GRIP: os.makedirs(cfg.path('model/grip_masks'), exist_ok=True); s, m = GRIP[n]; cv2.imwrite(cfg.path(f'model/grip_masks/{n}.png'), np.uint8(np.dstack([m*0, m, s])*255.))   # BGR: red second, green middle
        if n not in ATLAS: worst.append((max(seam(t, 1), 0 if n in ONCE_V else seam(t, 0)), n))
        print(f'{n:22}{t.shape[1]}x{t.shape[0]}  {"alpha" if t.shape[2] == 4 else "opaque"}')
    T = build(season, only, save); print(f'season {season}, {len(T)} textures; worst edge step (1 = like any neighbouring pixels):', ', '.join(f'{n} {v:.2f}' for v, n in sorted(worst)[::-1][:3]))
    if o.sheet: sheet(T, o.sheet)
    if worst and max(worst)[0] > 2: sys.exit(f'visible seam in {max(worst)[1]}')

if __name__ == '__main__': main()
