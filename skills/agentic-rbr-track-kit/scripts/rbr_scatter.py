"""Trees and bushes from evidence, and grass tufts only when asked -> model/objects_plants.npz and entries in model/materials.json.
Usage: rbr_scatter.py [--far [100]] [--tufts [DENSITY]] [--sway .2] [--season summer|autumn|winter|snow] [--seed 1]      (after rbr_mesh.py; pictures come from rbr_textures.py)
       rbr_scatter.py --self-test
Reads sources/route/plants.csv with the columns E,N,kind,height_m,source: one row per real plant, project EPSG. source says how you know it (lidar, photo, survey).
  kind: tree (bare or leafy by season), bush, or one exact picture: tree_bare_a, tree_bare_b, tree_leafy_a, tree_leafy_b, poplar, conifer, bush_evergreen.
Reads sources/route/plants.geojson too, for what nobody can list plant by plant. Project EPSG, properties kind, height_m (mean), spacing (m between plants), source:
  LineString = a hedge, a row or an avenue side, one plant every spacing; Polygon = a wood or undergrowth, one plant per spacing x spacing. Heights vary by 15 %.
  The outline is evidence, the single plants in it are not. Those that fall on a driven surface or off the ground are dropped and counted.
This script never invents a place for a tree: no row and no outline = no tree. A row of plants.csv on a driven surface is an error in the data and stops the script.
--far: plants further than this from the driving line (m, at least 50) become two planes of the type Super Bowl in model/objects_plants_far.npz: cheaper, always drawn, no shadow, no sway, no collision.
  They may also stand on the land around the mesh; run rbr_backdrop.py first for that. Not for a wood that must hide something behind it.
--tufts: random grass on class grass only, dense beside the road and thin further away; DENSITY 1 = 3.2 per m2 at the edge (eyeballed on one site). About 2 triangles each.
--sway: amplitude at the top of a plant, 0 at its foot, 0 = still. .2 is the most in the official examples; one site found that hard to see in the game. Copies of one picture move together.
Season: --season, else "season" in stage.json, else summer. A near plant is three crossed planes, instanced; tufts are single planes baked into 80 m pieces. Bushes near the line get collision from rbr_collision_objects.py, tufts get none."""
import argparse, collections, csv, json, math, os, re, sys, cv2, numpy as np
from scipy.spatial import cKDTree
from rbr_check_mesh import height
from rbr_classes import grid, read_line
from rbr_config import load
from rbr_textures import PLANTS, SEASONS, TUFT_ROWS, plant_uv, tuft_uv

WIDTH = {'poplar': .11, 'conifer': .23, 'bush': .5, 'bush_evergreen': .5}      # half the picture width per metre of height; trees .33 (eyeballed)
BANDS = (.35, 2, 3.2), (2, 6, 1.5), (6, 12, .5), (12, 28, .14)                 # from, to (m from the driven surface), tufts per m2
CHUNK = 80


def quads(p, u0, u1, v0, v1):
    """(n,4,3) corners foot-left, foot-right, top-right, top-left -> vertices, triangles, UVs."""
    n = len(p); F = (np.arange(n)[:, None, None]*4+np.array([[0, 1, 2], [0, 2, 3]])).reshape(-1, 3); uv = np.stack([np.stack(np.broadcast_arrays(u, v, np.zeros(n))[:2], -1) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))], 1)
    return p.reshape(-1, 3), F, uv.reshape(-1, 2)[F]


def picture(k, e, n, h, source, bare, where):
    """Name of the picture; stops with a clear message on a bad kind, height or source."""
    k = (k or '').strip()
    if k == 'tree': k = f'tree_{"bare" if bare else "leafy"}_{"ab"[int(abs(e*7+n*13)) % 2]}'
    if k not in PLANTS: sys.exit(f'{where}: unknown kind "{k}"; use tree or one of {", ".join(PLANTS)}')
    if not (math.isfinite(e+n) and .2 <= h <= 60): sys.exit(f'{where}: height_m {h:g} is outside 0.2-60 m')
    if not str(source or '').strip(): sys.exit(f'{where}: source is empty; write how you know this plant is there (lidar, photo, survey)')
    return k


def along(p, step, rng):
    """Points every step metres along a line, moved by up to 15 % of the step so that a hedge does not look like a comb."""
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; n = int(s[-1]//step)+1; t = np.clip((s[-1]-(n-1)*step)/2+(np.arange(n)+rng.uniform(-.15, .15, n))*step, 0, s[-1]); return np.stack([np.interp(t, s, p[:, i]) for i in (0, 1)], 1)


def inside(rings, step, rng):
    """One point per step x step cell of a polygon, at a random place in the cell; later rings are holes."""
    lo, hi = rings[0].min(0), rings[0].max(0); g = [np.arange(a, b, step) for a, b in zip(lo, hi)]
    if len(g[0])*len(g[1]) > 1e6: sys.exit('spacing is too small for so large an area')
    q = np.stack(np.meshgrid(*g), -1).reshape(-1, 2); q = q+rng.uniform(.1, .9, q.shape)*step; k = np.zeros(len(q), bool)
    for r in rings:
        for (xa, ya), (xb, yb) in zip(r, np.roll(r, -1, 0)):
            if ya != yb: k ^= ((ya > q[:, 1]) != (yb > q[:, 1])) & (q[:, 0] < xa+(q[:, 1]-ya)*(xb-xa)/(yb-ya))
    return q[k]


def read_areas(cfg, bare, seed):
    path = cfg.path('sources/route/plants.geojson'); out = []
    if not os.path.isfile(path): return out
    d = json.load(open(path, encoding='utf-8')); crs = re.search(r'EPSG:+(?:[\d.]*:)?(\d+)', json.dumps(d.get('crs') or ''))
    if crs and int(crs[1]) != cfg.epsg: sys.exit(f'{path} is in EPSG:{crs[1]}, the project uses EPSG:{cfg.epsg}: reproject it first')
    for i, f in enumerate(d['features']):
        r, g, where = f.get('properties') or {}, f.get('geometry') or {}, f'{path} feature {i}'; rng = np.random.default_rng((seed, i)); t, c = g.get('type', ''), g.get('coordinates')
        try: h, step = float(r['height_m']), float(r['spacing'])
        except (KeyError, TypeError, ValueError): sys.exit(f'{where}: height_m and spacing must be numbers')
        if not .2 <= step <= 100: sys.exit(f'{where}: spacing {step:g} is outside 0.2-100 m')
        if t.removeprefix('Multi') not in ('LineString', 'Polygon'): sys.exit(f'{where}: geometry {t}, expected LineString or Polygon')
        xy = lambda q: np.array([p[:2] for p in q], float)-cfg.origin; c = c if t.startswith('Multi') else [c]
        q = np.concatenate([along(xy(p), step, rng) if t.endswith('LineString') else inside([xy(x) for x in p], step, rng) for p in c])
        if not len(q): print(f'WARNING {where}: smaller than its spacing, no plants'); continue
        out += [(picture(r.get('kind'), *(p+cfg.origin), h, r.get('source'), bare, where), *p, min(max(h*s, .2), 60)) for p, s in zip(q, rng.uniform(.85, 1.15, len(q)))]
    return out


def read_plants(cfg, bare):
    path = cfg.path('sources/route/plants.csv'); out = []; same = collections.Counter()
    if not os.path.isfile(path): return out
    with open(path, encoding='utf-8-sig', newline='') as f: rows = list(csv.DictReader(f))
    if rows and {'E', 'N', 'kind', 'height_m', 'source'}-set(rows[0]): sys.exit(f'{path}: needs the columns E,N,kind,height_m,source')
    for i, r in enumerate(rows, 2):
        try: e, n, h = float(r['E']), float(r['N']), float(r['height_m'])
        except (TypeError, ValueError): sys.exit(f'{path} line {i}: E, N and height_m must be numbers')
        k = picture(r['kind'], e, n, h, r['source'], bare, f'{path} line {i}')
        same[(round(e, 1), round(n, 1))] += 1; out.append((k, e-cfg.origin[0], n-cfg.origin[1], h))
    if sum(c > 1 for c in same.values()): print(f'WARNING: {sum(c > 1 for c in same.values())} places hold more than one plant')
    return out


def far_plants(cfg, plants, rng, out):
    """Two crossed planes per plant, baked into CHUNK pieces: Super Bowl objects cannot be instances with sway, and need no prototype."""
    k, x, y, h, z = zip(*plants); P, h, z = np.c_[x, y], np.array(h), np.array(z)-.05; w = np.array([WIDTH.get(i, .33) for i in k])*h; uv = np.array([plant_uv(i) for i in k], float); t = rng.uniform(0, np.pi, len(P)); V, F, UV, O, names = [], [], [], [], []; key = np.floor(P/CHUNK).astype(int)
    for c in np.unique(key, axis=0):
        i = np.tile(np.flatnonzero((key == c).all(1)), 2); r = t[i]+np.repeat([0, np.pi/2], len(i)//2); e = np.stack([np.cos(r), np.sin(r)], 1)*w[i, None]; a, b, lo, hi = P[i]-e, P[i]+e, z[i]-.01*h[i], z[i]+h[i]
        v, f, u = quads(np.stack([np.c_[a, lo], np.c_[b, lo], np.c_[b, hi], np.c_[a, hi]], 1), *uv[i].T); F.append(f+sum(map(len, V))); V.append(v); UV.append(u); O.append(np.full(len(f), len(names))); names.append(f'plants_far_{c[0]}_{c[1]}'.replace('-', 'm'))
    V, F, UV, O = map(np.concatenate, (V, F, UV, O)); np.savez_compressed(out, V=V.astype('float32'), F=F.astype('int32'), uv=UV.astype('float32'), color=np.full((len(F), 3, 3), .9, 'float32'), mat=np.zeros(len(F), 'int32'), materials=['plants_far'], obj=O.astype('int32'), names=names)
    print(f'model/objects_plants_far.npz: {len(P)} plants, {len(F)} triangles in {len(names)} pieces, always drawn')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--tufts', type=float, nargs='?', const=1.); p.add_argument('--far', type=float, nargs='?', const=100.); p.add_argument('--season', choices=list(SEASONS)); p.add_argument('--seed', type=int, default=1); p.add_argument('--sway', type=float, default=.2); a = p.parse_args()
    cfg = load(); rng = np.random.default_rng(a.seed); season = a.season or cfg.raw.get('season', 'summer')
    if season not in SEASONS: sys.exit(f'stage.json: season must be one of {", ".join(SEASONS)}')
    if a.tufts is not None and a.tufts <= 0: sys.exit('--tufts must be above 0')
    if a.far is not None and not a.far >= 50: sys.exit('--far must be at least 50 m')
    for f in ('mesh', 'classes'):
        if not os.path.isfile(cfg.path(f'model/{f}.npz')): sys.exit(f'model/{f}.npz not found: run rbr_{f}.py first')
    bare = season in ('winter', 'snow'); plants = read_plants(cfg, bare); rows = len(plants); plants += read_areas(cfg, bare, a.seed)
    if not plants and not a.tufts: sys.exit('nothing to do: sources/route/plants.csv and plants.geojson are missing or empty, and --tufts was not given')
    d = np.load(cfg.path('model/mesh.npz')); MV, MF = d['V'], d['F']; K = np.load(cfg.path('model/classes.npz'))['cls']; x0, y1, W, H, R = grid(cfg)
    if K.shape != (H, W): sys.exit('model/classes.npz does not fit the bounds in stage.json: run rbr_classes.py and rbr_mesh.py again')
    cell = lambda q: (np.clip((y1-q[:, 1])*R, 0, H-1).astype(int), np.clip((q[:, 0]-x0)*R, 0, W-1).astype(int)); V, F, UV, C, M, O, names, inst, protos = [], [], [], [], [], [], [], [], []; nv = 0
    def add(name, mat, v, f, uv, c):
        nonlocal nv
        V.append(v); F.append(f+nv); UV.append(uv); C.append(np.broadcast_to(np.asarray(c, float).reshape(-1, 1, 1), (len(f), 3, 3))); M.append(np.full(len(f), mat)); O.append(np.full(len(f), len(names))); names.append(name); nv += len(v)

    # --- plants: one prototype 1 m high per picture, scale = height; far ones are single meshes, see below
    far_file = cfg.path('model/objects_plants_far.npz')
    if os.path.isfile(far_file): os.remove(far_file)      # never keep the far plants of an earlier run
    if plants:
        q = np.array([x[1:3] for x in plants]); row = np.arange(len(q)) < rows; z = height(MV, MF, q)[0]; off = ~np.isfinite(z); far = np.zeros(len(q), bool)
        driven = np.array([s['code'] for s in cfg.surfaces.values() if s['driven']]); bad = np.isin(K[cell(q)], driven) & ~off
        if a.far:
            s = read_line(cfg); s = np.concatenate([np.linspace(x, y, int(np.hypot(*(y-x)))+2) for x, y in zip(s, s[1:])]); far = cKDTree(s).query(q)[0]-[WIDTH.get(k, .33)*h for k, _, _, h in plants] > a.far
            if (w := far & off).any():
                b = cfg.path('model/objects_backdrop.npz')
                if not os.path.isfile(b) or os.path.getmtime(b) < os.path.getmtime(cfg.path('model/mesh.npz')): sys.exit(f'{w.sum()} far plants stand outside the mesh: run rbr_backdrop.py after rbr_mesh.py and before this script')
                b = np.load(b); z[w] = height(b['V'], b['F'][b['obj'] == 0], q[w])[0]; off = ~np.isfinite(z)
        if (off & row).any(): sys.exit(f'sources/route/plants.csv: {(off & row).sum()} plants are outside the mesh, first at E {q[off & row][0][0]+cfg.origin[0]:.1f}, N {q[off & row][0][1]+cfg.origin[1]:.1f}{"" if a.far else "; with --far, far ones may stand on the backdrop"}')
        if (bad & row).any(): sys.exit(f'sources/route/plants.csv: {(bad & row).sum()} plants stand on a driven surface, first at E {q[bad & row][0][0]+cfg.origin[0]:.1f}, N {q[bad & row][0][1]+cfg.origin[1]:.1f}')
        if (off | bad).any(): print(f'plants.geojson: dropped {bad.sum()} plants on a driven surface and {off.sum()} off the ground')
        keep = ~(off | bad); near = [(*plants[i], z[i]) for i in np.flatnonzero(keep & ~far)]; away = [(*plants[i], z[i]) for i in np.flatnonzero(keep & far)]; protos = sorted({x[0] for x in near})
        for k in protos:
            w = WIDTH.get(k, .33); t = np.radians([0, 60, 120]); e = np.stack([np.cos(t), np.sin(t)], 1)*w; o = np.zeros((3, 1)); add(k, 0, *quads(np.stack([np.c_[-e, o-.01], np.c_[e, o-.01], np.c_[e, o+1], np.c_[-e, o+1]], 1), *plant_uv(k)), .9)
        inst = [(protos.index(k), x, y, zz-.05, rng.uniform(0, 2*np.pi), h) for k, x, y, h, zz in near]; print('plants:', ', '.join(f'{k} {n}' for k, n in sorted(collections.Counter(x[0] for x in near+away).items())))
        if away: far_plants(cfg, away, rng, far_file)

    # --- tufts
    if a.tufts:
        g = cfg.surfaces['grass']['code']; road = np.isin(K, [s['code'] for s in cfg.surfaces.values() if s['driven']]); dt = lambda m: cv2.distanceTransform(np.pad(m, 1, constant_values=True).astype('uint8'), cv2.DIST_L2, 5)[1:-1, 1:-1]/R
        if not road.any() or not (K == g).any(): sys.exit('--tufts needs both grass and a driven surface in model/classes.npz')
        dr, free = dt(~road), dt(K == g); P = []
        for lo, hi, n in BANDS:
            r, c = np.nonzero((dr >= lo) & (dr < hi) & (free > .2)); m = rng.poisson(len(r)*n*a.tufts/R**2); i = rng.integers(0, max(len(r), 1), m) if len(r) else []; P.append(np.c_[x0+(c[i]+rng.random(m))/R, y1-(r[i]+rng.random(m))/R] if len(r) else np.empty((0, 2)))
        P = np.concatenate(P); s = np.random.default_rng(a.seed+1).random((64, 64)); dry = s[(P[:, 1]//9 % 64).astype(int), (P[:, 0]//9 % 64).astype(int)]      # short or mixed grass changes in patches of 9 m
        t = rng.uniform(0, np.pi, len(P)); o = np.stack([np.cos(t), np.sin(t)], 1)*rng.uniform(.32, .5, len(P))[:, None]/2; h = rng.uniform(.14, .27, len(P)); L, Q = P-o, P+o; zl, zr = np.split(height(MV, MF, np.r_[L, Q])[0], 2); k = np.isfinite(zl+zr); P, L, Q, h, dry, zl, zr = (x[k] for x in (P, L, Q, h, dry, zl, zr))      # a blade may stick out of the edge of the mesh
        row = np.minimum((rng.random(len(P)) < .25+.6*dry).astype(int), TUFT_ROWS-1); uv = np.array([[tuft_uv(r, c) for c in (0, 1)] for r in range(TUFT_ROWS)])[row, rng.integers(0, 2, len(P))]; tone = rng.uniform(.8, .95, len(P))
        box = np.stack([np.c_[L, zl-.03], np.c_[Q, zr-.03], np.c_[Q, zr+h], np.c_[L, zl+h]], 1); key = np.floor(P/CHUNK).astype(int)
        for k in np.unique(key, axis=0): i = np.flatnonzero((key == k).all(1)); add(f'tufts_{k[0]}_{k[1]}'.replace('-', 'm'), 1, *quads(box[i], *uv[i].T), np.repeat(tone[i], 2))
        print(f'tufts: {len(P)} ({2*len(P)} triangles) in {len(np.unique(key, axis=0))} pieces')

    j = cfg.path('model/materials.json'); J = json.load(open(j, encoding='utf-8')) if os.path.isfile(j) else {}
    J.update({n: {'texture': n+'.png', 'alpha': True, 'type': 'OBJECT_BLOCK', 'block': 'BOTH', 'clamp': True} for n in ('plants', 'tufts')}); J['plants_far'] = {'texture': 'plants.png', 'alpha': True, 'type': 'SUPER_BOWL', 'clamp': True}; json.dump(J, open(j, 'w', encoding='utf-8'), indent=1)
    for n in ('plants', 'tufts'):
        if (n == 'tufts' and a.tufts or n == 'plants' and plants) and not os.path.isfile(cfg.path(f'model/textures/{n}.png')): print(f'MISSING model/textures/{n}.png: run rbr_textures.py')
    if not V:
        if os.path.isfile(cfg.path('model/objects_plants.npz')): os.remove(cfg.path('model/objects_plants.npz'))
        return print('no plant near the line: no model/objects_plants.npz')

    # sway: quads() gives foot, foot, top, top; frequency .16-.24 as in the official examples, one phase per plane of a tuft and one per picture for trees
    n = sum(map(len, V))//4; g = np.random.default_rng(a.seed+2); W = np.zeros((n, 4, 3)); W[:, 2:, 0] = a.sway; W[..., 1] = g.uniform(.16, .24, n)[:, None]; W[..., 2] = g.random(n)[:, None]; k = 3*len(protos); W[:k, :, 1:] = np.repeat(W[:k:3, :1, 1:], 3, 0)
    V, F, UV, C, M, O = (np.concatenate(x) for x in (V, F, UV, C, M, O)); assert all(np.isfinite(x).all() for x in (V, UV, C)) and F.max() < len(V)
    np.savez_compressed(cfg.path('model/objects_plants.npz'), V=V.astype('float32'), F=F.astype('int32'), uv=UV.astype('float32'), color=C.astype('float32'), mat=M.astype('int32'), materials=['plants', 'tufts'], obj=O.astype('int32'), names=names, sway=W.reshape(-1, 3).astype('float32'), inst=np.array(inst, float).reshape(-1, 6), protos=np.array(protos, dtype='U40'))
    print(f'model/objects_plants.npz: {len(inst)} plants ({6*len(inst)} triangles), {len(F)} stored triangles')


def self_test():
    r = np.random.default_rng(0); q = inside([np.array([(0, 0), (40, 0), (40, 40), (0, 40)], float), np.array([(10, 10), (30, 10), (30, 30), (10, 30)], float)], 2., r)   # a square with a hole
    assert 270 < len(q) < 330 and not ((q > 10) & (q < 30)).all(1).any() and q.min() >= 0 and q.max() <= 40
    q = along(np.array([(0, 0), (10, 0), (10, 10)], float), 1., r); assert len(q) == 21 and q.min() >= 0 and q.max() <= 10 and np.minimum(q[:, 1], 10-q[:, 0]).max() < 1e-9
    print('self-test ok')


if __name__ == '__main__': self_test() if '--self-test' in sys.argv else main()
