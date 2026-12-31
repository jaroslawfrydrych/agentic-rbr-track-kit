"""Collision boxes behind the walls, fences, trees and poles of model/objects_*.npz.
Usage: rbr_collision_objects.py [--reach M] [--trunk M]     (after rbr_mesh.py, rbr_line.py and the object scripts, before rbr_scene.py)
       rbr_collision_objects.py --self-check                synthetic objects, no project needed
Input: model/objects_*.npz, model/mesh.npz, model/line.npz; sources/route/collision_manual.csv if present. Output: model/collision_objects.npz (boxes, soft, bushes, kinds, names), model/collision_objects.png (plan).
--reach: only objects this close to the driving line, default 40 m; what is further needs a barrier in front of it.
--trunk: box width for trees whose crown reaches the ground in the model, default 0.3 m (eyeballed).
A box stands behind the visible wall (outward normals); a thin fence lines up with it on the road side and the extra thickness goes away from the road.
Every separate trunk or post of one object gets its own box. Steep faces that are not vertical (rocks, heaps) get boxes around their outline at car height.
Bushes slow the car and let it through: every instance (inst, as rbr_scatter.py writes them) with bush or shrub in its name gets a thin trunk and a soft box. A bush or hedge that is one mesh gets nothing: see "Hedges and bushes" in references/exporter.md.
No collision by design, decided by a word in the object name: see SKIP; a word from SOLID in the same name overrules it (grass_bank_wall gets boxes). Group names starting with "building" get boxes 1 m deep instead of thin ones.
Your own shapes go into collision_manual.csv, not into the npz, which every run writes anew. Columns: E,N,length,width,height,rotation,kind
(metres, degrees counter-clockwise from east, height above the ground up to 4 m; kind METAL_BARRIER, TREE, METAL_POLE or SOFT; SOFT is an unrotated box, width is its side)."""
import argparse, csv, glob, json, os, re, sys, tempfile, numpy as np, cv2
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from rbr_check_mesh import height

BAND = .25, 1.2         # a wall counts when it reaches into this band above the ground (m)
PIECE, BELOW = 5., .5   # longest box: a 50 m box let the car through in a game test of the reference project; depth under the ground
THIN, SHORT = .3, .3    # least thickness, shortest wall
CLEAR = .95             # least distance from the driving line: half a car plus 5 cm
SKIP = {'hedge', 'hedges', 'bush', 'bushes', 'shrub', 'shrubs', 'grass', 'tuft', 'tufts', 'line', 'lines', 'marking', 'markings', 'tape', 'decal', 'leaves', 'people', 'person', 'spectator', 'spectators', 'crowd'}
SOLID = {'wall', 'walls', 'bank', 'fence', 'barrier', 'rail', 'guardrail', 'rock', 'rocks', 'stone', 'boulder', 'building', 'house'}
BUSH = {'bush', 'bushes', 'shrub', 'shrubs'}
BUSH_TOP, BUSH_GAP = 1.2, .5   # highest bush shape; trunks closer together may act like a wall (guess)
STEEP = .7              # |normal z| under this is an obstacle, above it a slope to drive on: 45 degrees (guess)
LEVELS = .26, .6, 1.15  # heights above the ground where the outline of steep faces is taken
TREE_GAP, TREE_MAX = 1., 6.   # parts of one tree are closer than this; a wider group is several trees that cannot be told apart
TREE, POLE = {'tree', 'trees', 'trunk', 'poplar', 'conifer'}, {'pole', 'lamp', 'post', 'mast', 'sign', 'bollard'}
KINDS = ['METAL_BARRIER', 'TREE', 'METAL_POLE']
words = lambda name: set(re.findall('[a-z]+', name.lower()))
skipped = lambda name: bool(words(name) & SKIP) and not words(name) & SOLID

def above(T, ground, longest=PIECE/2):
    """T split until no edge is longer than longest in plan, with heights above the ground, and the source triangle of each part."""
    T, i, done = T, np.arange(len(T)), []
    while len(T):
        e = np.hypot(*np.moveaxis(np.roll(T, -1, 1)-T, -1, 0)[:2]); j = e.argmax(1); r = np.arange(len(T)); big = e[r, j] > longest; done.append((T[~big], i[~big])); T, i, j, r = T[big], i[big], j[big], np.arange(big.sum())
        a, b, c = T[r, j], T[r, (j+1) % 3], T[r, (j+2) % 3]; m = (a+b)/2; T, i = np.concatenate([np.stack([a, m, c], 1), np.stack([m, b, c], 1)]), np.r_[i, i]
    H, i = (np.concatenate(x) for x in zip(*done)); H = H.copy(); H[:, :, 2] -= ground(H.reshape(-1, 3)[:, :2]).reshape(-1, 3); return H, i

def cut(H, z, step=.1):
    """Points every step metres along the cut through triangles H at height z. H has heights above the ground; NaN is outside it."""
    a, b = H, np.roll(H, -1, 1); k = (a[:, :, 2] > z) != (b[:, :, 2] > z); two = k.sum(1) == 2; a, b, k = a[two], b[two], k[two]
    if not len(a): return np.zeros((0, 2))
    a, b = a[k], b[k]; p = (a+(b-a)*((z-a[:, 2])/(b[:, 2]-a[:, 2]))[:, None])[:, :2].reshape(-1, 2, 2); p = p[np.isfinite(p).all((1, 2))]
    n = np.ceil(np.hypot(*(p[:, 1]-p[:, 0]).T)/step).astype(int)+1; i = np.repeat(np.arange(len(p)), n); t = (np.arange(len(i))-np.repeat(np.cumsum(n)-n, n))/np.maximum(n[i]-1, 1); return p[i, 0]+(p[i, 1]-p[i, 0])*t[:, None]

def groups(p, gap):
    """Splits points into groups that are about gap or more apart."""
    if not len(p): return []
    c, i = np.unique(np.round(p/(gap/4)), axis=0, return_inverse=True); e = cKDTree(c).query_pairs(4.01, output_type='ndarray'); g = connected_components(coo_matrix((np.ones(len(e)), e.T), shape=(len(c),)*2), directed=False)[1][i.ravel()]
    o = np.argsort(g, kind='stable'); return np.split(p[o], np.flatnonzero(np.diff(g[o]))+1)

def foot(H, gap):
    """Centre and size of every separate part of the cut 0.4 m above the ground."""
    return [((p.min(0)+p.max(0))/2, np.ptp(p, 0)) for p in groups(cut(H, .4), gap)]

def walls(T, ground):
    """Vertical triangles that reach into BAND: (start, end, outward normal, bottom, top)."""
    n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); L = np.linalg.norm(n, axis=1); k = (L > 1e-6) & (abs(n[:, 2]) < .2*L); T, m = T[k], n[k, :2]
    if not len(T): return []
    m = m/np.hypot(*m.T)[:, None]; u = np.c_[-m[:, 1], m[:, 0]]; q = np.einsum('ijk,ik->ij', T[:, :, :2]-T[:, :1, :2], u); a, b = (T[:, 0, :2]+u*x[:, None] for x in (q.min(1), q.max(1))); z0, z1 = T[:, :, 2].min(1), T[:, :, 2].max(1)
    def low(a, b, z0, z1): g = ground((a+b)/2); return (z1 > g+BAND[0]) & (z0 < g+BAND[1])
    ok = low(a, b, z0, z1); out = [x for x, f in zip(zip(a, b, m, z0, z1), ok) if f]
    for i in np.flatnonzero(~ok):   # the ground along a wall is not level: test it again in pieces, at both ends and the middle
        n = int(np.ceil(np.hypot(*(b[i]-a[i]))/PIECE)); p = a[i]+(b[i]-a[i])*np.linspace(0, 1, 2*n+1)[:, None]; f = low(p, p, z0[i], z1[i])
        out += [(p[k], p[k+2], m[i], z0[i], z1[i]) for k in range(0, 2*n, 2) if f[k:k+3].any()]
    return out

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

def rest(p, boxes):
    """Boxes (x, y, length, width, rotation) around the points p that no box covers yet.
    ponytail: a slope becomes an upright box round its outline at car height; model a separate low collision mesh when the car must ride up on it."""
    for b in boxes: c, s = np.cos(b[4]), np.sin(b[4]); p = p[(abs((p-b[:2])@np.array([[c, -s], [s, c]])) > np.array(b[2:4])/2+.25).any(1)]
    out = []
    for q in groups(p, .3):
        r = np.radians(cv2.minAreaRect(q.astype('float32'))[2]); R = np.array([[np.cos(r), -np.sin(r)], [np.sin(r), np.cos(r)]]); l = q@R; size = np.ptp(l, 0)
        if size.max() < SHORT: continue
        n = np.maximum(1, np.ceil(size/PIECE-1e-6)); cell = np.minimum((l-l.min(0))//(np.maximum(size, .01)/n), n-1)
        for c in np.unique(cell, axis=0): k = l[(cell == c).all(1)]; lo, hi = k.min(0), k.max(0); out.append([*R@((lo+hi)/2), *np.maximum(hi-lo, THIN), r])
    return out

def build(objects, ground, line, reach=40., trunk=.3, manual=()):
    """objects: (name, triangles (n, 3, 3), is a building). ground(xy) -> z. manual: (x, y, length, width, rotation, height, kind). Returns boxes (k, 8), object name per box, names without collision."""
    line = cKDTree(line); out, names, none = [], [], {}
    def put(b, kind, name):   # cut to PIECE; every piece stands on its own ground
        n = max(1, int(np.ceil(b[2]/PIECE-1e-6))); u = np.array([np.cos(b[4]), np.sin(b[4])])
        for k in (np.arange(n)+.5)/n-.5:
            p = [*(b[:2]+u*k*b[2]), b[2]/n, b[3], b[4]]; g = ground(np.r_[outline(p), [p[:2]]]); g = g[np.isfinite(g)]
            if not len(g): continue   # outside the ground mesh
            z = g.min()-BELOW; top = min(b[5]+(b[6]-b[5])*(k+.5), g.max()+4)
            if top > z+BELOW+.1: out.append([*p[:2], z, *p[2:4], top-z, p[4], kind]); names.append(name)
    for name, T, building in objects:
        T = np.asarray(T, float); w = words(name); first = len(out)
        if skipped(name): none[name] = 'by name'; continue
        q = T.reshape(-1, 3)[:, :2]; q = np.r_[q, T[:, :, :2].mean(1)]
        if line.query(q)[0].min() > reach: continue
        H, part = above(T, ground); tree, pole = bool(w & TREE), bool(w & POLE); inside = np.zeros(len(T), bool); wide = 0
        for c, size in foot(H, TREE_GAP if tree else .3):   # one box per trunk or post
            if not (size.max() < 1 or tree or pole and size.max() < 1.5) or line.query(c)[0] > reach: continue
            k = (abs(T[:, :, :2]-c) < size/2+.06).all((1, 2)); inside |= k; wide = max(wide, size.max()); s = np.maximum(size if size.max() < 1 else np.full(2, trunk), .15)
            put(np.array([*c, *s, 0, *[T[k if k.any() and not (tree or pole) else slice(None), :, 2].max()]*2]), 1 if tree else 2 if pole else 0, name)
        if tree:
            if wide > TREE_MAX: none[name] = f'one box for a group {wide:.0f} m wide: make every tree its own object'
            if len(out) == first: none[name] = 'no trunk at 0.4 m above the ground'
            continue
        n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); H = H[((abs(n[:, 2]) < STEEP*np.linalg.norm(n, axis=1)) & ~inside)[part]]; high = T[:, :, 2].max(); T = T[~inside]
        S = walls(T, ground); S = merge(S) if S else []; W = [b for b in wall_boxes(S, building, ground, line) if line.query(outline(b, 1.))[0].min() <= reach]; W.sort(key=lambda b: -b[2]); keep = []
        for b in W:    # a box inside a longer one is not needed
            for k in keep:
                c, s = np.cos(k[4]), np.sin(k[4]); r = (outline(b)-k[:2])@np.array([[c, -s], [s, c]])
                if (abs(r) < np.array(k[2:4])/2+.06).all() and max(b[5:]) < min(k[5:])+.15: break
            else: keep.append(b)
        for b in keep: put(np.array(b), 0, name)
        p = np.concatenate([cut(H, z) for z in LEVELS]); p = p[line.query(p)[0] <= reach] if len(p) else p
        for b in rest(p, [[*b[:2], *b[3:5], b[6]] for b in out[first:]]): put(np.array([*b, *[high]*2]), 0, name)
        if len(out) == first: none[name] = 'nothing steep 0.25-1.2 m above the ground'
    for x, y, l, w, rot, h, kind in manual: u = np.array([np.cos(rot), np.sin(rot)])*l/2; put(np.array([x, y, l, w, rot, *ground(np.array([(x, y)-u, (x, y)+u]))+h]), kind, 'manual')
    return np.array(out).reshape(-1, 8), np.array(names, dtype=str), none

def load_objects(files, line, reach):
    """(name, triangles, is a building) for every object and for every instance near the line."""
    objects, near = [], cKDTree(line)
    for f in files:
        d = np.load(f); T = d['V'][d['F']].astype(float); m = os.path.join(os.path.dirname(f), 'materials.json'); m = json.load(open(m, encoding='utf-8')) if os.path.isfile(m) and 'materials' in d.files else {}; keep = ~np.isin(d['mat'], [i for i, x in enumerate(d['materials']) if m.get(str(x), {}).get('block') == 'FAR']) if m else np.ones(len(T), bool)   # the Far version is never seen from the car next to it
        names = [str(x) for x in d['names']]; b = os.path.basename(f)[8:].startswith('building'); protos = [str(x) for x in d['protos']] if 'protos' in d.files else []
        if not np.isfinite(T).all(): sys.exit(f'{f}: NaN in V')
        geo = {n: T[(d['obj'] == i) & keep] for i, n in enumerate(names)}; objects += [(n, t, b) for n, t in geo.items() if n not in protos and len(t)]
        for k, x, y, z, rot, s in (d['inst'] if protos else []):
            t = geo[protos[int(k)]]
            if near.query((x, y))[0] < reach+20 and len(t): c, n = np.cos(rot), np.sin(rot); objects.append((protos[int(k)], t@np.array([[c, n, 0], [-n, c, 0], [0, 0, 1]])*s+(x, y, z), b))
    return objects

def bushes(files, line, reach, ground):
    """Bushes placed as instances: rows (x, y, z of the ground, half side of the soft box, height), names that got a shape, number left out beside a larger one. Half side = half the radius of the picture: the leaves are thin at the edge."""
    near, found, out, plain = cKDTree(line), [], [], set()   # plain: names of single meshes, they stay in the list without collision
    for f in files:
        d = np.load(f); names = [str(x) for x in d['names']]; protos = [str(x) for x in d['protos']] if 'protos' in d.files else []; size = {}; plain |= set(names)-set(protos)
        if not protos: continue
        for i, p in enumerate(protos):
            v = d['V'][d['F'][d['obj'] == names.index(p)]].reshape(-1, 3)
            if words(p) & BUSH and skipped(p) and len(v): size[i] = np.hypot(v[:, 0], v[:, 1]).max(), v[:, 2].max()
        I = np.array([r for r in d['inst'] if int(r[0]) in size], float).reshape(-1, 6); I = I[near.query(I[:, 1:3])[0] <= reach] if len(I) else I
        if not len(I): continue
        for (k, x, y, z, _, s), g in zip(I, ground(I[:, 1:3])):
            r, top = size[int(k)]; h = z+top*s-g
            if h > .1: found.append((h, x, y, g, r*s/2, protos[int(k)]))   # not outside the ground mesh (NaN), not under the ground
    for h, x, y, g, half, name in sorted(found, key=lambda b: -b[0]):   # largest first
        if all(np.hypot(x-b[0], y-b[1]) >= BUSH_GAP for b in out): out.append((x, y, g, half, min(h, BUSH_TOP)))
    return np.array(out, float).reshape(-1, 5), {b[5] for b in found}-plain, len(found)-len(out)

def load_manual(path, origin, ground):
    """Rows of collision_manual.csv: boxes for build() and soft boxes (x, y, z, half side, height)."""
    boxes, soft = [], []
    if not os.path.isfile(path): return boxes, np.zeros((0, 5))
    for i, r in enumerate(csv.DictReader(open(path, encoding='utf-8-sig')), 2):
        try: e, n, l, w, h, rot = (float(r[k]) for k in ('E', 'N', 'length', 'width', 'height', 'rotation')); kind = r['kind'].strip().upper()
        except (KeyError, TypeError, ValueError, AttributeError): sys.exit(f'{path} line {i}: needs numbers in E,N,length,width,height,rotation and a kind')
        if kind not in KINDS+['SOFT'] or min(l, w, h) <= 0: sys.exit(f'{path} line {i}: kind must be one of {KINDS+["SOFT"]}, sizes above 0')
        x, y, rot = e-origin[0], n-origin[1], np.radians(rot); u = np.array([np.cos(rot), np.sin(rot)])*l/2; g = ground(np.array([(x, y), (x, y)-u, (x, y)+u]))
        if not np.isfinite(g).all(): sys.exit(f'{path} line {i}: E{e:g} N{n:g} is outside the ground mesh')
        if kind == 'SOFT': soft.append((x, y, g[0], w/2, h))
        else: boxes.append((x, y, l, w, rot, h, KINDS.index(kind)))
    return boxes, np.array(soft, float).reshape(-1, 5)

def main(reach, trunk):
    from rbr_config import load
    cfg = load(); files = sorted(glob.glob(cfg.path('model/objects_*.npz')))
    if not files: sys.exit('no model/objects_*.npz: nothing to build collisions for')
    try: m, line = np.load(cfg.path('model/mesh.npz')), np.load(cfg.path('model/line.npz'))['P'][:, :2]
    except FileNotFoundError as e: sys.exit(f'{e.filename} not found: run rbr_mesh.py and rbr_line.py first')
    V, F = m['V'], m['F']; tree = cKDTree(V[F][:, :, :2].astype(float).mean(1))
    def ground(q): return height(V, F, q, tree)[0]
    objects = load_objects(files, line, reach)
    manual, soft = load_manual(cfg.path('sources/route/collision_manual.csv'), cfg.origin, ground)
    B, names, none = build(objects, ground, line, reach, trunk, manual)
    P, done, beside = bushes(files, line, reach, ground); none = {n: why for n, why in none.items() if n not in done}
    np.savez_compressed(cfg.path('model/collision_objects.npz'), boxes=B, soft=soft, bushes=P, kinds=np.array(KINDS), names=names)
    print(f'{len(objects)} objects and instances -> {len(B)} boxes ('+', '.join(f'{(B[:, 7] == i).sum()} {k}' for i, k in enumerate(KINDS))+f'), {len(np.unique(B[:, 3:6].round(2), axis=0))} different sizes (exporter limit 8192); from collision_manual.csv: {(names == "manual").sum()} boxes, {len(soft)} soft')
    print(f'{len(P)} bushes with a trunk and a soft box, {beside} without: closer than {BUSH_GAP} m to a larger one')
    for n, why in sorted(none.items()): print(f'  no collision: {n} ({why})'+(': a hedge or bush the car can reach needs shapes, see references/exporter.md' if words(n) & (BUSH | {'hedge', 'hedges'}) else ''))

    # --- check against the line and the road, plan picture
    used = np.isin(m['cls'], [s['code'] for s in cfg.surfaces.values() if s.get('driven')]) & (m['dist'] == 0) & (m['kerb'] == 0); kd = cKDTree(line); x = np.arange(0, 1, .2); fine = np.concatenate([line[:-1]+(line[1:]-line[:-1])*t for t in x]); kd = cKDTree(fine); bad = 0
    for b, n in zip([*B, *(np.array([x, y, z, 2*r, 2*r, h, 0, 0]) for x, y, z, r, h in P)], [*names, *['bush']*len(P)]):
        q = outline(b[[0, 1, 3, 4, 6]], .5); r = kd.query(q)[0].min(); face = height(V, F, q, tree)[1]; road = used[face[face >= 0]].mean() if (face >= 0).any() else 0
        if r < CLEAR: bad += 1
        if r < CLEAR or road > 0: print(f'WARNING {n} at E{b[0]+cfg.origin[0]:.1f} N{b[1]+cfg.origin[1]:.1f}: '+(f'{r:.2f} m from the driving line' if r < CLEAR else f'{100*road:.0f}% of the box is on a used road, {r:.1f} m from the line'))
    lo, hi = line.min(0)-reach, line.max(0)+reach; s = min(8, 6000/max(hi-lo)); px = lambda p: np.round((np.asarray(p)-(lo[0], hi[1]))*(s, -s)*16).astype('int32'); im = np.full((*np.ceil((hi-lo)*s).astype(int)[::-1], 3), 255, 'uint8')
    for t in V[F[used]][:, :, :2]: cv2.fillConvexPoly(im, px(t), (215, 215, 215), shift=4)
    for b in B: cv2.fillPoly(im, [px(outline(b[[0, 1, 3, 4, 6]]))], [(170, 90, 20), (40, 130, 40), (0, 140, 255)][int(b[7])], shift=4)
    for x, y, _, r, _ in P: cv2.fillPoly(im, [px(outline((x, y, 2*r, 2*r, 0)))], (90, 200, 90), shift=4)
    cv2.polylines(im, [px(line)], False, (200, 0, 200), 1, cv2.LINE_AA, 4); cv2.imwrite(cfg.path('model/collision_objects.png'), im)
    if bad: sys.exit(f'{bad} boxes or bushes are under {CLEAR} m from the driving line: move the objects or the line')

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
    assert of('lamp_1')[0, 7] == 2 and of('tree_1')[0, 7] == 1 and np.allclose(of('tree_1')[0, 3:5], .4) and of('poplar')[:, 7].tolist() == [1] and np.allclose(of('poplar')[0, 3:5], .3) and len(of('lamp_1')) == 1

    # one object with many parts, slopes, names, ground that ends, manual rows
    flat = lambda q: np.where(np.asarray(q)[:, 0] < 60, 0., np.nan)
    def heap(x0, x1, y0, y1, h, k): T = prism(x0, x1, y0, y1, 0, h); top = T[:, :, 2] > 0; T[:, :, :2] = np.where(top[:, :, None], np.clip(T[:, :, :2], (x0+k, y0+k), (x1-k, y1-k)), T[:, :, :2]); return T
    def one(name, T, g=flat): b, _, none = build([(name, T, False)], g, line); return b, none
    b, _ = one('trees_row', np.concatenate([prism(x, x+.3, 5*(-1)**x, 5*(-1)**x+.3, 0, 6) for x in range(0, 30, 3)])); assert len(b) == 10 and abs(b[:, 1]).min() > 4.5 and (b[:, 7] == 1).all(), b
    rails = np.concatenate([prism(0, 20, 4.04, 4.06, .7, .8)]+[prism(x, x+.1, 4, 4.1, 0, 1.2) for x in range(21)]); b, _ = one('fence_posts', rails); assert (b[:, 3] < .2).sum() == 21 and abs(b[b[:, 3] > 1, 3].sum()-20) < .1, b
    b, _ = one('rock', heap(10, 12, 3, 5, 1.2, .3)); assert len(b) == 1 and 1.6 < b[0, 3:5].min() and b[0, 3:5].max() < 2 and np.allclose(b[0, :2], (11, 4), atol=.05), b
    b, _ = one('rock_big', heap(10, 22, 3, 11, 2, .5)); assert len(b) > 3 and b[:, 3:5].max() <= PIECE+1e-6, b
    assert one('ramp', heap(10, 20, 3, 13, 2, 4))[1], 'a gentle slope is not an obstacle'
    assert len(one('grass_bank_wall', prism(20, 30, 4, 4.3, 0, 2))[0]) == 2 and not len(one('grass', prism(20, 30, 4, 4.3, 0, 2))[0])
    b, _ = one('fence_out', prism(40, 75, 4, 4.05, 0, 1.5)); assert len(b) and b[:, 0].min() < 43 and b[:, 0].max() < 63, b
    b, _ = one('eave', prism(0, 40, 4, 4.3, 2, 3), lambda q: np.maximum(0, np.asarray(q)[:, 0]-30)*.12); assert len(b) and b[:, 0].min() > 30, b
    assert one('step', prism(20, 24, 4, 4.3, -1, .26), lambda q: abs(np.asarray(q)[:, 0]-20)*.02)[0].shape[0], 'high enough at one end only'
    b = build([], flat, line, manual=[(10, 5, 12, .5, 0, 1, 0)])[0]; assert len(b) == 3 and np.allclose(b[:, 2]+b[:, 5], 1), b
    # bushes: a file with one picture 1 m high and two 2 m high; the second is too close to the first, the third out of reach, the last is not a bush
    with tempfile.TemporaryDirectory() as t:
        f = os.path.join(t, 'objects_plants.npz'); T = np.concatenate([prism(-r, r, 0, 0, 0, h, (0,)) for r, h in ((.5, 1), (.8, 2), (.8, 2))])
        np.savez(f, V=T.reshape(-1, 3), F=np.arange(18).reshape(-1, 3), obj=np.repeat(range(3), 2), names=['bush', 'bush_evergreen', 'conifer'], protos=['bush', 'bush_evergreen', 'conifer'],
                 inst=[(0, 0, 5, -.05, 1, 1), (1, 0, 5.3, -.05, 0, 1), (0, 0, 60, 0, 0, 2), (1, 9, 5, -.05, 0, .5), (2, 20, 5, 0, 0, 9)])
        g = os.path.join(t, 'objects_mesh.npz'); np.savez(g, names=['bush']); assert bushes([f, g], line, 40, flat)[1] == {'bush_evergreen'}, 'a single mesh with the same name must stay listed'
        P, done, beside = bushes([f], line, 40, flat); assert np.allclose(P, [(0, 5.3, 0, .4, 1.2), (9, 5, 0, .2, .95)]) and done == {'bush', 'bush_evergreen'} and beside == 1, P
    print(f'self-check OK: {len(B)} boxes')

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--reach', type=float, default=40); ap.add_argument('--trunk', type=float, default=.3); ap.add_argument('--self-check', action='store_true'); a = ap.parse_args()
    self_check() if a.self_check else main(a.reach, a.trunk)
