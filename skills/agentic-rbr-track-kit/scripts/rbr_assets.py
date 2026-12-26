"""Ready objects from assets/objects: parked vehicles, rally boards, advertising stands and hanging banners.
Usage in tools/scene_extra.py:   import rbr_assets as A;   A.vehicle('pickup', x, y, z, rot);   A.board('finish', [(x, y, z, rot)]);   A.ad_frame('motodesk', [(x, y, z, rot)]);   A.banner('frydrych_racing', x, y, z, rot)
Usage to try them: put `import rbr_assets as A; A.demo(lib, ground)` in tools/scene_extra.py of a rbr_demo.py stage; it places every object once.
Every object stands on z, rot in radians. Vehicles: front = +X, origin on the ground under the rear axle. Boards, stands and banners: front = -Y, so for a driver with heading h use rot = h - pi/2.
Textures are copied to model/textures of the project (an existing file there is kept, so you can edit it). Vehicles do not tilt: put them on flat ground."""
import os, shutil
import bpy, numpy as np
import rbr_scene_lib as lib
from rbr_config import load

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'objects')
VEHICLES = 'e46_compact', 'estate_white', 'estate_grey', 'estate_navy', 'pickup', 'ambulance', 'fire_engine'
BOARDS = dict(radio_warning=(0, 1), radio_point=(2, 1), stop=(3, 1), finish_warning=(0, 0), finish=(1, 0), start=(2, 0), end=(3, 0))   # cell of boards.png, row 0 at the bottom
LOGOS = 'frydrych_racing', 'motodesk'
UNIT = (0, 0), (1, 0), (1, 1), (0, 1)
STEEL, RUBBER = (.42, .43, .44), (.02, .02, .021)


def material(name, movable):
    """Material of one PNG; name None: plain white, coloured by vertex colours."""
    k = f'asset_{name or "plain"}_{"movable" if movable else "fixed"}'; m = bpy.data.materials.get(k)
    if m: return m
    if name:
        to = load().path(f'model/textures/{name}.png'); os.makedirs(os.path.dirname(to), exist_ok=True)
        if not os.path.isfile(to): shutil.copyfile(os.path.join(SRC, name+'.png'), to)
    return lib.material(k, lib.image(to) if name else lib.plain_image('asset_plain', (1, 1, 1)), type='INTERACTIVE_OBJECT_VISUAL' if movable else 'GEOM_BLOCK')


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


def board(kind, places):
    """Rally board .7 x .7 m in a tube frame, light and movable. places: (x, y, z, rot). Call once per kind with all places. Frame and feet from photos, sizes partly eyeballed."""
    if kind not in BOARDS: raise SystemExit(f'board {kind}: use one of {tuple(BOARDS)}')
    c, w = BOARDS[kind]; bent = kind.startswith('radio'); low = .095 if bent else .02
    sheet = lambda y: [(-.35, y, .19), (.35, y, .19), (.35, y, .89), (-.35, y, .89)]
    f = [(sheet(-.003), (1, 1, 1), [((c+a*.99+.005)/4, (w+b*.99+.005)/2) for a, b in UNIT]), ([sheet(.003)[i] for i in (1, 0, 3, 2)], (.75, .76, .76), None)]
    side = [(.3875, 0, low)]+[(.3175+.07*np.cos(t), 0, .8575+.07*np.sin(t)) for t in np.linspace(0, np.pi/2, 4)]
    f += tube(side+[(-x, y, z) for x, y, z in side[::-1]], .0125, STEEL)+tube([(-.38, 0, .1525), (.38, 0, .1525)], .0105, STEEL)
    for x in (-.3875, .3875):
        if bent: f += tube([(x, -.2, .0135), (x, -.13, .068), (x, -.045, .098), (x, .045, .098), (x, .13, .068), (x, .2, .0135)], .0125, STEEL)
        else: f += tube([(x, -.2, .02), (x, .2, .02)], .0145, STEEL)+[q for s in (-1, 1) for q in tube([(x, s*.17, .02), (x, s*.225, .02)], .02, RUBBER)]
    for i in (-1, 1):   # ties from the sheet corners to the frame, front and back
        for j in (-1, 1):
            a, b = np.array((i*.322, .54+j*.322)), np.array((i*(.374 if j > 0 else .402), .54+j*(.374 if j > 0 else .402))); n = np.array((a[1]-b[1], b[0]-a[0])); n *= (.004 if j > 0 else .0025)/np.hypot(*n)
            for y in (-1, 1): f.append(([(q[0], y*h, q[1]) for q, h in ((a-n, .005), (b-n, .0145), (b+n, .0145), (a+n, .005))[::-y]], (.02, .02, .02) if j > 0 else (.6, .6, .57), None))
    return lib.interactive('board_'+kind, quads('board_'+kind, f, [material('boards', True), material(None, True)]), lib.prism('col_board', lib.rect(.8, .1, 0), lib.rect(.8, .1, .94)), places, 'TRAFFIC_CONE')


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


def demo(lib_, ground):
    """Every object once, on the grass beside the first 100 m of the demo stage."""
    at = lambda x, y: (x, y, ground.z(x, y))
    for i, n in enumerate(VEHICLES): vehicle(n, *at(5+i*9, -14), np.pi/2)
    for i, n in enumerate(BOARDS): board(n, [(*at(5+i*2, -9), 0.)])
    for i, n in enumerate(LOGOS): ad_frame(n, [(*at(24+i*5, -9), 0.)]); banner(n, *at(34+i*5, -9), 0.)
