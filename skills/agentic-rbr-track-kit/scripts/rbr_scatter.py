"""Trees and bushes from evidence, and grass tufts only when asked -> model/objects_plants.npz and entries in model/materials.json.
Usage: rbr_scatter.py [--tufts [DENSITY]] [--sway .2] [--season summer|autumn|winter|snow] [--seed 1]      (after rbr_mesh.py; pictures come from rbr_textures.py)
Reads sources/route/plants.csv with the columns E,N,kind,height_m,source: one row per real plant, project EPSG. source says how you know it (lidar, photo, survey).
  kind: tree (bare or leafy by season), bush, or one exact picture: tree_bare_a, tree_bare_b, tree_leafy_a, tree_leafy_b, poplar, conifer, bush_evergreen.
This script never invents a tree. No row = no tree. A plant on a driven surface is an error in the data and stops the script.
--tufts: random grass on class grass only, dense beside the road and thin further away; DENSITY 1 = 3.2 per m2 at the edge (eyeballed on one site). About 2 triangles each.
--sway: amplitude at the top of a plant, 0 at its foot, 0 = still. .2 is the most in the official examples; one site found that hard to see in the game. Copies of one picture move together.
Season: --season, else "season" in stage.json, else summer. A plant is three crossed planes, instanced; tufts are single planes baked into 80 m pieces. Bushes near the line get collision from rbr_collision_objects.py, tufts get none."""
import argparse, collections, csv, json, math, os, sys, cv2, numpy as np
from rbr_check_mesh import height, height_or_stop
from rbr_classes import grid
from rbr_config import load
from rbr_textures import PLANTS, SEASONS, TUFT_ROWS, plant_uv, tuft_uv

WIDTH = {'poplar': .11, 'conifer': .23, 'bush': .5, 'bush_evergreen': .5}      # half the picture width per metre of height; trees .33 (eyeballed)
BANDS = (.35, 2, 3.2), (2, 6, 1.5), (6, 12, .5), (12, 28, .14)                 # from, to (m from the driven surface), tufts per m2
CHUNK = 80


def quads(p, u0, u1, v0, v1):
    """(n,4,3) corners foot-left, foot-right, top-right, top-left -> vertices, triangles, UVs."""
    n = len(p); F = (np.arange(n)[:, None, None]*4+np.array([[0, 1, 2], [0, 2, 3]])).reshape(-1, 3); uv = np.stack([np.stack(np.broadcast_arrays(u, v, np.zeros(n))[:2], -1) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))], 1)
    return p.reshape(-1, 3), F, uv.reshape(-1, 2)[F]


def read_plants(cfg, bare):
    path = cfg.path('sources/route/plants.csv'); out = []; same = collections.Counter()
    if not os.path.isfile(path): return out
    with open(path, encoding='utf-8-sig', newline='') as f: rows = list(csv.DictReader(f))
    if rows and {'E', 'N', 'kind', 'height_m', 'source'}-set(rows[0]): sys.exit(f'{path}: needs the columns E,N,kind,height_m,source')
    for i, r in enumerate(rows, 2):
        try: e, n, h = float(r['E']), float(r['N']), float(r['height_m'])
        except (TypeError, ValueError): sys.exit(f'{path} line {i}: E, N and height_m must be numbers')
        k = (r['kind'] or '').strip()
        if k == 'tree': k = f'tree_{"bare" if bare else "leafy"}_{"ab"[int(abs(e*7+n*13)) % 2]}'
        if k not in PLANTS: sys.exit(f'{path} line {i}: unknown kind "{k}"; use tree or one of {", ".join(PLANTS)}')
        if not (math.isfinite(e+n) and .2 <= h <= 60): sys.exit(f'{path} line {i}: height_m {h:g} is outside 0.2-60 m')
        if not (r['source'] or '').strip(): sys.exit(f'{path} line {i}: source is empty; write how you know this plant is there (lidar, photo, survey)')
        same[(round(e, 1), round(n, 1))] += 1; out.append((k, e-cfg.origin[0], n-cfg.origin[1], h))
    if sum(c > 1 for c in same.values()): print(f'WARNING: {sum(c > 1 for c in same.values())} places hold more than one plant')
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--tufts', type=float, nargs='?', const=1.); p.add_argument('--season', choices=list(SEASONS)); p.add_argument('--seed', type=int, default=1); p.add_argument('--sway', type=float, default=.2); a = p.parse_args()
    cfg = load(); rng = np.random.default_rng(a.seed); season = a.season or cfg.raw.get('season', 'summer')
    if season not in SEASONS: sys.exit(f'stage.json: season must be one of {", ".join(SEASONS)}')
    if a.tufts is not None and a.tufts <= 0: sys.exit('--tufts must be above 0')
    for f in ('mesh', 'classes'):
        if not os.path.isfile(cfg.path(f'model/{f}.npz')): sys.exit(f'model/{f}.npz not found: run rbr_{f}.py first')
    plants = read_plants(cfg, season in ('winter', 'snow'))
    if not plants and not a.tufts: sys.exit('nothing to do: sources/route/plants.csv is missing or empty, and --tufts was not given')
    d = np.load(cfg.path('model/mesh.npz')); MV, MF = d['V'], d['F']; K = np.load(cfg.path('model/classes.npz'))['cls']; x0, y1, W, H, R = grid(cfg)
    if K.shape != (H, W): sys.exit('model/classes.npz does not fit the bounds in stage.json: run rbr_classes.py and rbr_mesh.py again')
    cell = lambda q: (np.clip((y1-q[:, 1])*R, 0, H-1).astype(int), np.clip((q[:, 0]-x0)*R, 0, W-1).astype(int)); V, F, UV, C, M, O, names, inst, protos = [], [], [], [], [], [], [], [], []; nv = 0
    def add(name, mat, v, f, uv, c):
        nonlocal nv
        V.append(v); F.append(f+nv); UV.append(uv); C.append(np.broadcast_to(np.asarray(c, float).reshape(-1, 1, 1), (len(f), 3, 3))); M.append(np.full(len(f), mat)); O.append(np.full(len(f), len(names))); names.append(name); nv += len(v)

    # --- plants: one prototype 1 m high per picture, scale = height
    if plants:
        q = np.array([x[1:3] for x in plants]); driven = np.array([s['code'] for s in cfg.surfaces.values() if s['driven']]); bad = np.isin(K[cell(q)], driven)
        z = height_or_stop(MV, MF, q, 'sources/route/plants.csv')
        if bad.any(): sys.exit(f'sources/route/plants.csv: {bad.sum()} plants stand on a driven surface, first at E {q[bad][0][0]+cfg.origin[0]:.1f}, N {q[bad][0][1]+cfg.origin[1]:.1f}')
        protos = sorted({x[0] for x in plants})
        for k in protos:
            w = WIDTH.get(k, .33); t = np.radians([0, 60, 120]); e = np.stack([np.cos(t), np.sin(t)], 1)*w; o = np.zeros((3, 1)); add(k, 0, *quads(np.stack([np.c_[-e, o-.01], np.c_[e, o-.01], np.c_[e, o+1], np.c_[-e, o+1]], 1), *plant_uv(k)), .9)
        inst = [(protos.index(k), x, y, zz-.05, rng.uniform(0, 2*np.pi), h) for (k, x, y, h), zz in zip(plants, z)]; print('plants:', ', '.join(f'{k} {n}' for k, n in sorted(collections.Counter(x[0] for x in plants).items())))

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

    # sway: quads() gives foot, foot, top, top; frequency .16-.24 as in the official examples, one phase per plane of a tuft and one per picture for trees
    n = sum(map(len, V))//4; g = np.random.default_rng(a.seed+2); W = np.zeros((n, 4, 3)); W[:, 2:, 0] = a.sway; W[..., 1] = g.uniform(.16, .24, n)[:, None]; W[..., 2] = g.random(n)[:, None]; k = 3*len(protos); W[:k, :, 1:] = np.repeat(W[:k:3, :1, 1:], 3, 0)
    V, F, UV, C, M, O = (np.concatenate(x) for x in (V, F, UV, C, M, O)); assert all(np.isfinite(x).all() for x in (V, UV, C)) and F.max() < len(V)
    np.savez_compressed(cfg.path('model/objects_plants.npz'), V=V.astype('float32'), F=F.astype('int32'), uv=UV.astype('float32'), color=C.astype('float32'), mat=M.astype('int32'), materials=['plants', 'tufts'], obj=O.astype('int32'), names=names, sway=W.reshape(-1, 3).astype('float32'), inst=np.array(inst, float).reshape(-1, 6), protos=np.array(protos, dtype='U40'))
    j = cfg.path('model/materials.json'); J = json.load(open(j, encoding='utf-8')) if os.path.isfile(j) else {}
    J.update({n: {'texture': n+'.png', 'alpha': True, 'type': 'OBJECT_BLOCK', 'block': 'BOTH'} for n in ('plants', 'tufts')}); json.dump(J, open(j, 'w', encoding='utf-8'), indent=1)
    for n in ('plants', 'tufts'):
        if (n == 'tufts' and a.tufts or n == 'plants' and plants) and not os.path.isfile(cfg.path(f'model/textures/{n}.png')): print(f'MISSING model/textures/{n}.png: run rbr_textures.py')
    print(f'model/objects_plants.npz: {len(inst)} plants, {len(F)} stored triangles')


if __name__ == '__main__': main()
