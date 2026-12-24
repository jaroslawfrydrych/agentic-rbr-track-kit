"""Collision boxes behind the walls, fences, trees and poles of model/objects_*.npz.
Usage: rbr_collision_objects.py [--reach M] [--trunk M]     (after rbr_mesh.py, rbr_line.py and the object scripts, before rbr_scene.py)
       rbr_collision_objects.py --self-check                synthetic objects, no project needed
Input: model/objects_*.npz, model/mesh.npz, model/line.npz. Output: model/collision_objects.npz (boxes, soft, kinds, names), model/collision_objects.png (plan).
--reach: only objects this close to the driving line, default 40 m; what is further needs a barrier in front of it.
--trunk: box width for trees whose crown reaches the ground in the model, default 0.3 m (eyeballed).
A box stands behind the visible wall (outward normals); a thin fence lines up with it on the road side and the extra thickness goes away from the road.
No collision by design, decided by a word in the object name: see SKIP. Group names starting with "building" get boxes 1 m deep instead of thin ones."""
import argparse, glob, os, re, sys, numpy as np, cv2
from scipy.spatial import cKDTree
from rbr_check_mesh import height

BAND = .25, 1.2         # a wall counts when it reaches into this band above the ground (m)
PIECE, BELOW = 5., .5   # longest box: a 50 m box let the car through in a game test of the reference project; depth under the ground
THIN, SHORT = .3, .3    # least thickness, shortest wall
CLEAR = .95             # least distance from the driving line: half a car plus 5 cm
SKIP = {'hedge', 'bush', 'shrub', 'grass', 'tuft', 'tufts', 'line', 'lines', 'marking', 'markings', 'tape', 'decal', 'leaves', 'people', 'person', 'spectator', 'spectators', 'crowd'}
TREE, POLE = {'tree', 'trees', 'trunk', 'poplar', 'conifer'}, {'pole', 'lamp', 'post', 'mast', 'sign', 'bollard'}
KINDS = ['METAL_BARRIER', 'TREE', 'METAL_POLE']
words = lambda name: set(re.findall('[a-z]+', name.lower()))

def foot(T, z):
    """Plan extent of the cut through triangles T at height z: centre and size, or None."""
    a, b = T.reshape(-1, 3), np.roll(T, -1, 1).reshape(-1, 3); k = (a[:, 2] > z) != (b[:, 2] > z)
    if not k.any(): return None
    a, b = a[k], b[k]; p = (a+(b-a)*((z-a[:, 2])/(b[:, 2]-a[:, 2]))[:, None])[:, :2]; return (p.min(0)+p.max(0))/2, p.max(0)-p.min(0)

def walls(T, ground):
    """Vertical triangles that reach into BAND: (start, end, outward normal, bottom, top)."""
    n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); L = np.linalg.norm(n, axis=1); k = (L > 1e-6) & (abs(n[:, 2]) < .2*L); T, m = T[k], n[k, :2]
    if not len(T): return []
    m = m/np.hypot(*m.T)[:, None]; u = np.c_[-m[:, 1], m[:, 0]]; q = np.einsum('ijk,ik->ij', T[:, :, :2]-T[:, :1, :2], u); a, b = (T[:, 0, :2]+u*x[:, None] for x in (q.min(1), q.max(1))); g = ground((a+b)/2); z0, z1 = T[:, :, 2].min(1), T[:, :, 2].max(1)
    return [x for x, f in zip(zip(a, b, m, z0, z1), (z1 > g+BAND[0]) & (z0 < g+BAND[1])) if f]

def merge(S, longest=15.):
    """Joins collinear pieces with the same normal: (start, end, normal, top at start, top at end)."""
    S = sorted(S, key=lambda s: -np.hypot(*(s[1]-s[0]))); A, B, M = (np.array([s[i] for s in S]) for i in range(3)); Z = np.array([s[4] for s in S]); left = np.ones(len(S), bool); out = []
    for i in range(len(S)):
        if not left[i]: continue
        m, u, a = M[i], np.array([-M[i][1], M[i][0]]), A[i]; j = left & (M@m > .9994) & (abs((A-a)@m) < .06) & (abs((B-a)@m) < .06); left[j] = False
        p = np.c_[(A[j]-a)@u, (B[j]-a)@u]; o = np.argsort(p[:, 0]); p, z = p[o], Z[j][o]; parts = [[*p[0], [0]]]
        for k in range(1, len(p)):
            c = parts[-1]
            if p[k, 0] < c[1]+.3 and max(p[k, 1], c[1])-c[0] < longest: c[1] = max(c[1], p[k, 1]); c[2].append(k)
            else: parts.append([*p[k], [k]])
        for x0, x1, k in parts:
            if x1-x0 >= SHORT: top = lambda x: max(z[q] for q in k if p[q, 0]-.5 <= x <= p[q, 1]+.5); out.append((a+u*x0, a+u*x1, m, top(x0), top(x1)))
    return out

def wall_boxes(L, building, ground, line):
    """x, y, length, width, rotation, top at start, top at end; one per wall, uncut."""
    out, done = [], set()
    for i, (a, b, m, za, zb) in enumerate(L):
        if i in done: continue
        u = np.array([-m[1], m[0]]); l = (b-a)@u; deep, sheet, back, cover = 1. if building else 0., not building, [], 0
        for j, (a2, b2, m2, *z2) in enumerate(L):   # the other side of the same wall gives the thickness
            if j == i or m2@m > -.999: continue
            d = -(a2-a)@m; t0, t1 = sorted(((a2-a)@u, (b2-a)@u)); both = min(l, t1)-max(0, t0)
            if both > 0 and -.03 <= d < (1. if building else .7): back.append((d, both, j, t0 > -.3 and t1 < l+.3 and max(z2) < max(za, zb)+.05))
        for d, both, *_ in sorted(back):
            if d > .03: cover += both
            if cover > .5*l: deep, sheet = d, False; break
        done |= {j for d, _, j, inside in back if inside and d <= (.03 if sheet else deep+.01)}
        c = (a+b)/2-m*deep/2; near = line.query([c+u*k for k in np.linspace(-l/2, l/2, 9)]); road = line.data[near[1][near[0].argmin()]]
        c = c-m*(np.sign((road-c)@m) or 1.)*max(0, (THIN-deep)/2); out.append([*c, l, max(deep, THIN), np.arctan2(u[1], u[0]), za, zb])
    return out

def outline(b, step=None):
    """Corners of a box (x, y, length, width, rot), or points along it every step metres."""
    c, s = np.cos(b[4]), np.sin(b[4]); x = np.array([-1, 1, 1, -1])*b[2]/2, np.array([-1, -1, 1, 1])*b[3]/2
    if step: n = max(2, int(np.ceil(b[2]/step))+1); x = np.repeat(np.linspace(-b[2]/2, b[2]/2, n), 3), np.tile([-b[3]/2, 0, b[3]/2], n)
    return np.c_[b[0]+c*x[0]-s*x[1], b[1]+s*x[0]+c*x[1]]

def build(objects, ground, line, reach=40., trunk=.3):
    """objects: (name, triangles (n, 3, 3), is a building). ground(xy) -> z. Returns boxes (k, 8), object name per box, names without collision."""
    line = cKDTree(line); out, names, none = [], [], {}
    def put(b, kind, name):   # cut to PIECE; every piece stands on its own ground
        n = max(1, int(np.ceil(b[2]/PIECE-1e-6))); u = np.array([np.cos(b[4]), np.sin(b[4])])
        for k in (np.arange(n)+.5)/n-.5:
            p = [*(b[:2]+u*k*b[2]), b[2]/n, b[3], b[4]]; g = ground(np.r_[outline(p), [p[:2]]]); z = g.min()-BELOW; top = min(b[5]+(b[6]-b[5])*(k+.5), g.max()+4)
            if top > z+BELOW+.1: out.append([*p[:2], z, *p[2:4], top-z, p[4], kind]); names.append(name)
    for name, T, building in objects:
        T = np.asarray(T, float); w = words(name)
        if w & SKIP: none[name] = 'by name'; continue
        q = T.reshape(-1, 3)[:, :2]; q = np.r_[q, T[:, :, :2].mean(1)]
        if line.query(q)[0].min() > reach: continue
        c = q.mean(0); f = foot(T, ground(c[None])[0]+.4); tree = bool(w & TREE)
        if f and (f[1].max() < 1 or tree or w & POLE and f[1].max() < 1.5):
            s = f[1] if f[1].max() < 1 else np.full(2, trunk); s = np.maximum(s, .15); put(np.array([*f[0], *s, 0, *[T[:, :, 2].max()]*2]), 1 if tree else 2 if w & POLE else 0, name); continue
        S = walls(T, ground); S = merge(S) if S else []; W = [b for b in wall_boxes(S, building, ground, line) if line.query(outline(b, 1.))[0].min() <= reach]; W.sort(key=lambda b: -b[2]); keep = []
        for b in W:    # a box inside a longer one is not needed
            for k in keep:
                c, s = np.cos(k[4]), np.sin(k[4]); r = (outline(b)-k[:2])@np.array([[c, -s], [s, c]])
                if (abs(r) < np.array(k[2:4])/2+.06).all() and max(b[5:]) < min(k[5:])+.15: break
            else: keep.append(b)
        for b in keep: put(np.array(b), 0, name)
        if not keep: none[name] = 'no wall 0.25-1.2 m above the ground'
    return np.array(out).reshape(-1, 8), np.array(names, dtype=str), none

def load_objects(files, line, reach):
    """(name, triangles, is a building) for every object and for every instance near the line."""
    objects, near = [], cKDTree(line)
    for f in files:
        d = np.load(f); T = d['V'][d['F']].astype(float); names = [str(x) for x in d['names']]; b = os.path.basename(f)[8:].startswith('building'); protos = [str(x) for x in d['protos']] if 'protos' in d.files else []
        if not np.isfinite(T).all(): sys.exit(f'{f}: NaN in V')
        geo = {n: T[d['obj'] == i] for i, n in enumerate(names)}; objects += [(n, t, b) for n, t in geo.items() if n not in protos and len(t)]
        for k, x, y, z, rot, s in (d['inst'] if protos else []):
            t = geo[protos[int(k)]]
            if near.query((x, y))[0] < reach+20 and len(t): c, n = np.cos(rot), np.sin(rot); objects.append((protos[int(k)], t@np.array([[c, n, 0], [-n, c, 0], [0, 0, 1]])*s+(x, y, z), b))
    return objects

def main(reach, trunk):
    from rbr_config import load
    cfg = load(); files = sorted(glob.glob(cfg.path('model/objects_*.npz')))
    if not files: sys.exit('no model/objects_*.npz: nothing to build collisions for')
    try: m, line = np.load(cfg.path('model/mesh.npz')), np.load(cfg.path('model/line.npz'))['P'][:, :2]
    except FileNotFoundError as e: sys.exit(f'{e.filename} not found: run rbr_mesh.py and rbr_line.py first')
    V, F = m['V'], m['F']; tree = cKDTree(V[F][:, :, :2].astype(float).mean(1)); off = set()
    def ground(q): return height(V, F, q, tree)[0]
    objects = load_objects(files, line, reach)
    ok = []
    for o in objects:
        if np.isfinite(ground(o[1].reshape(-1, 3))).all(): ok.append(o)
        else: off.add(o[0])
    B, names, none = build(ok, ground, line, reach, trunk)
    np.savez_compressed(cfg.path('model/collision_objects.npz'), boxes=B, soft=np.zeros((0, 5)), kinds=np.array(KINDS), names=names)
    print(f'{len(ok)} objects and instances -> {len(B)} boxes ('+', '.join(f'{(B[:, 7] == i).sum()} {k}' for i, k in enumerate(KINDS))+f'), {len(np.unique(B[:, 3:6].round(2), axis=0))} different sizes (exporter limit 8192)')
    for n, why in sorted(none.items()): print(f'  no collision: {n} ({why})')
    if off: print(f'WARNING outside the ground mesh, skipped: {", ".join(sorted(off))}')

    # --- check against the line and the road, plan picture
    used = np.isin(m['cls'], [s['code'] for s in cfg.surfaces.values() if s.get('driven')]) & (m['dist'] == 0) & (m['kerb'] == 0); kd = cKDTree(line); x = np.arange(0, 1, .2); fine = np.concatenate([line[:-1]+(line[1:]-line[:-1])*t for t in x]); kd = cKDTree(fine); bad = 0
    for b, n in zip(B, names):
        q = outline(b[[0, 1, 3, 4, 6]], .5); r = kd.query(q)[0].min(); face = height(V, F, q, tree)[1]; road = used[face[face >= 0]].mean() if (face >= 0).any() else 0
        if r < CLEAR: bad += 1
        if r < CLEAR or road > 0: print(f'WARNING {n} at E{b[0]+cfg.origin[0]:.1f} N{b[1]+cfg.origin[1]:.1f}: '+(f'{r:.2f} m from the driving line' if r < CLEAR else f'{100*road:.0f}% of the box is on a used road, {r:.1f} m from the line'))
    lo, hi = line.min(0)-reach, line.max(0)+reach; s = min(8, 6000/max(hi-lo)); px = lambda p: np.round((np.asarray(p)-(lo[0], hi[1]))*(s, -s)*16).astype('int32'); im = np.full((*np.ceil((hi-lo)*s).astype(int)[::-1], 3), 255, 'uint8')
    for t in V[F[used]][:, :, :2]: cv2.fillConvexPoly(im, px(t), (215, 215, 215), shift=4)
    for b in B: cv2.fillPoly(im, [px(outline(b[[0, 1, 3, 4, 6]]))], [(170, 90, 20), (40, 130, 40), (0, 140, 255)][int(b[7])], shift=4)
    cv2.polylines(im, [px(line)], False, (200, 0, 200), 1, cv2.LINE_AA, 4); cv2.imwrite(cfg.path('model/collision_objects.png'), im)
    if bad: sys.exit(f'{bad} boxes are under {CLEAR} m from the driving line: move the objects or the line')

def self_check():
    """Line along y = 0 on ground that climbs 2 cm per metre."""
    def prism(x0, x1, y0, y1, z0, z1, sides=(0, 1, 2, 3)):
        c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]; q = [(c[i], c[(i+1) % 4]) for i in sides]; return np.array([t for a, b in q for t in (((*a, z0), (*b, z0), (*b, z1)), ((*a, z0), (*b, z1), (*a, z1)))], float)
    ground = lambda q: .02*np.asarray(q)[:, 0]; line = np.c_[np.arange(-50, 80, .5), np.zeros(260)]; line = line[:260]
    obj = [('house', prism(0, 12, 8, 20, -1, 7), True), ('fence_left', prism(0, 23, 4, 4.05, -.5, 1.5), False), ('board_far_side', prism(30, 36, -5, -4, 0, 2, (2,))[:, ::-1], False), ('board_road_side', prism(40, 46, -5, -4, 0, 2, (2,)), False),
           ('hedge_1', prism(0, 9, -7, -6, 0, 2), False), ('tufts_0_m1', prism(12, 13, -3, -2, 0, 1), False), ('poplar', prism(60, 63, 6, 9, 0, 9), False), ('lamp_1', prism(20, 20.2, -3.2, -3, 0, 6), False), ('tree_1', prism(25, 25.4, 6, 6.4, 0, 9), False), ('roof', prism(0, 5, 3, 6, 4, 5), False), ('house_away', prism(0, 9, 70, 80, 0, 5), True)]
    B, n, none = build(obj, ground, line); y = lambda b: outline(b[[0, 1, 3, 4, 6]])[:, 1]; of = lambda k: B[n == k]
    assert B[:, 3].max() <= PIECE+1e-6 and B[:, 4].min() >= .15 and set(none) == {'hedge_1', 'tufts_0_m1', 'roof'} and not len(of('house_away')), (B, none)
    for b in B: g = ground(outline(b[[0, 1, 3, 4, 6]])).min(); assert abs(b[2]-(g-BELOW)) < 1e-6, b
    f = of('fence_left'); assert len(f) == 5 and all(abs(y(b).min()-4) < 1e-6 and abs(y(b).max()-4.3) < 1e-6 for b in f) and abs(f[:, 3].sum()-23) < 1e-6 and np.allclose(f[:, 2]+f[:, 5], 1.5), f
    for k in ('board_far_side', 'board_road_side'): assert len(of(k)) == 2 and all(abs(y(b).max()+4) < 1e-6 and abs(y(b).min()+4.3) < 1e-6 for b in of(k)), (k, of(k))
    h = of('house'); assert abs(min(y(b).min() for b in h)-8) < 1e-6 and np.allclose(h[:, 4], 1) and len(h) == 12 and max(outline(b[[0, 1, 3, 4, 6]])[:, 0].max() for b in h) < 12+1e-6, h
    assert of('lamp_1')[0, 7] == 2 and of('tree_1')[0, 7] == 1 and np.allclose(of('tree_1')[0, 3:5], .4) and of('poplar')[:, 7].tolist() == [1] and np.allclose(of('poplar')[0, 3:5], .3) and len(of('lamp_1')) == 1; print(f'self-check OK: {len(B)} boxes')

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--reach', type=float, default=40); ap.add_argument('--trunk', type=float, default=.3); ap.add_argument('--self-check', action='store_true'); a = ap.parse_args()
    self_check() if a.self_check else main(a.reach, a.trunk)
