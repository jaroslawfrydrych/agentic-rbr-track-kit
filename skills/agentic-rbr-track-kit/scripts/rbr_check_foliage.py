"""Visible leaves inside the space a car needs. rbr_check_drive.py counts the whole plane of a plant, also its transparent parts; this one reads the picture. Use both.
Usage: Blender -b model/stage.blend --python-exit-code 1 --python scripts/rbr_check_foliage.py -- [--half 1.0] [--top 1.4] [--ignore PREFIX ...]   (exit code 1 = something in the way)
Checks every mesh whose texture has transparent pixels, sampled each 0.15 m. A sample counts when alpha >= .5, it is within --half of the driven line and .15 to --top above it.
Also lists samples over any other driven surface, such as side roads: information only.
Positive control: the same with 6 m to each side. If even that finds nothing, a clean result proves nothing."""
import argparse, collections, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from rbr_config import load
from rbr_scene_lib import drop_far, shader

LOW, WIDE = .15, 6.
ap = argparse.ArgumentParser(prog='rbr_check_foliage.py'); ap.add_argument('--half', type=float, default=1.); ap.add_argument('--top', type=float, default=1.4); ap.add_argument('--ignore', nargs='*', default=[])
a = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []); cfg = load(); g = bpy.data.objects.get('ground'); drop_far(); bpy.context.view_layer.update()
if not g: sys.exit('no object "ground": open model/stage.blend')
for f in ('model/line.npz', 'model/classes.npz'):
    if not os.path.isfile(cfg.path(f)): sys.exit(f'{f} not found')
line = np.load(cfg.path('model/line.npz')); P, d = line['P'].astype(float), line['d']; R = cfg.raster_res; x0, _, _, y1 = cfg.local_bounds
road = np.isin(np.load(cfg.path('model/classes.npz'))['cls'], [s['code'] for s in cfg.surfaces.values() if s['driven']])
G = BVHTree.FromPolygons([g.matrix_world @ v.co for v in g.data.vertices], [tuple(p.vertices) for p in g.data.polygons]); pictures = {}


def alpha(m):   # alpha channel of Texture 1, None without transparent pixels
    if m not in pictures:
        s = shader(m); q = next((l.from_node for k in ('Texture 1', 'Texture') if s and k in s.inputs for l in s.inputs[k].links), None); im = next((n.image for n in q.node_tree.nodes if getattr(n, 'image', None)), None) if q and getattr(q, 'node_tree', None) else None; A = None
        if im and im.size[0] and im.channels == 4: A = np.empty(len(im.pixels), 'f4'); im.pixels.foreach_get(A); A = A.reshape(im.size[1], im.size[0], 4)[..., 3] >= .5
        pictures[m] = None if A is None or A.all() else A
    return pictures[m]


def samples(me):   # points of the mesh where its picture is visible
    L = {i: A for i, m in enumerate(me.materials) for A in [alpha(m)] if A is not None}; out = []
    if not L or not me.uv_layers: return np.empty((0, 3))
    me.calc_loop_triangles(); n = len(me.loop_triangles); T, V, U, M = np.empty((n, 3), 'i4'), np.empty((len(me.vertices), 3), 'f4'), np.empty((len(me.loops), 2), 'f4'), np.empty(n, 'i4'); Q = np.empty((n, 3), 'i4')
    me.loop_triangles.foreach_get('vertices', T.ravel()); me.loop_triangles.foreach_get('loops', Q.ravel()); me.loop_triangles.foreach_get('material_index', M); me.vertices.foreach_get('co', V.ravel()); me.uv_layers[0].uv.foreach_get('vector', U.ravel())
    v, uv = V[T], U[Q]; steps = np.clip(np.ceil(np.maximum(np.linalg.norm(v[:, 1]-v[:, 0], axis=1), np.linalg.norm(v[:, 2]-v[:, 0], axis=1))/.15), 2, 400).astype(int)
    for (k, s) in {*zip(M.tolist(), steps.tolist())}:
        if k not in L: continue
        A = L[k]; t = (M == k) & (steps == s); i, j = np.mgrid[:s+1, :s+1]; o = i+j <= s; b = np.c_[s-i[o]-j[o], i[o], j[o]]/s
        w = np.einsum('sc,tcd->tsd', b, v[t]).reshape(-1, 3); q = np.einsum('sc,tcd->tsd', b, uv[t]).reshape(-1, 2) % 1
        out.append(w[A[np.minimum((q[:, 1]*A.shape[0]).astype(int), A.shape[0]-1), np.minimum((q[:, 0]*A.shape[1]).astype(int), A.shape[1]-1)]])
    return np.vstack(out) if out else np.empty((0, 3))


CELL = .25; code = lambda q: np.floor(q[:, 0]/CELL).astype('i8')*10**7+np.floor(q[:, 1]/CELL).astype('i8')
m = np.arange(-WIDE-1, WIDE+1, CELL); m = np.stack(np.meshgrid(m, m), 2).reshape(-1, 2); m = m[np.hypot(*m.T) < WIDE+.4]; best = {}; cells, first = np.empty(0, 'i8'), np.empty(0, int)
for i in np.array_split(np.arange(len(P)), len(P)//400+1):   # cell of the plan -> nearest point of the line, once for all plants
    q = ((np.floor(P[i, None, :2]/CELL)+np.round(m/CELL)[None]+.5)*CELL); e = np.hypot(q[..., 0]-P[i, None, 0], q[..., 1]-P[i, None, 1]).ravel(); c = code(q.reshape(-1, 2)); o = np.lexsort((e, c)); u, f = np.unique(c[o], return_index=True); best[len(best)] = u, np.repeat(i, len(m))[o][f], e[o][f]
c, i, e = (np.concatenate(x) for x in zip(*best.values())); o = np.lexsort((e, c)); cells, f = np.unique(c[o], return_index=True); first = i[o][f]
local, hit, wide, side, n, floor = {}, {}, 0, collections.Counter(), 0, {}
for o in bpy.context.scene.objects:
    if o.type != 'MESH' or o == g or o.name.startswith(tuple(a.ignore)) or o.data.rbr_mesh_settings.mesh_type in ('STATIC_SHAPE_COLLISION', 'FENCE'): continue
    if o.data not in local: local[o.data] = samples(o.data)
    W = local[o.data]
    if not len(W): continue
    n += 1; M = np.array(o.matrix_world); W = W@M[:3, :3].T+M[:3, 3]; lo, hi = W[:, :2].min(0)-WIDE, W[:, :2].max(0)+WIDE; near = np.flatnonzero(((P[:, :2] >= lo) & (P[:, :2] <= hi)).all(1)); found = []; low = W[W[:, 2] < P[near, 2].max()+a.top] if len(near) else W[:0]   # crowns above the car need no distance
    if len(low):
        c = code(low); j = np.minimum(np.searchsorted(cells, c), len(cells)-1); k = cells[j] == c; w = low[k]; b = np.clip(first[j[k]][:, None]+np.arange(-2, 3), 0, len(P)-1)   # nearest line point of the cell and its neighbours
        q = np.hypot(w[:, None, 0]-P[b, 0], w[:, None, 1]-P[b, 1]); i = q.argmin(1); q = q.min(1); i = b[np.arange(len(b)), i]; z = w[:, 2]-P[i, 2]; k = (z > LOW) & (z < a.top); wide += int((k & (q < WIDE)).sum()); k &= q < a.half; found.append(np.c_[d[i], q, z][k])
    found = np.vstack(found) if found else np.empty((0, 3))
    if len(found): hit[o.name] = found
    r, c = np.floor((y1-W[:, 1])*R).astype(int), np.floor((W[:, 0]-x0)*R).astype(int); k = (r >= 0) & (r < road.shape[0]) & (c >= 0) & (c < road.shape[1]); k[k] = road[r[k], c[k]]
    if k.any():   # ground height once per cell of the road raster, from just above the lowest sample: a ray for every sample took most of an hour on 40,000 plants
        r, c, z = r[k], c[k], W[k, 2]; cell, i = np.unique(r*road.shape[1]+c, return_inverse=True)
        for q in cell.tolist():
            if q not in floor: h = G.ray_cast(Vector((x0+(q % road.shape[1]+.5)/R, y1-(q//road.shape[1]+.5)/R, 9000)), Vector((0, 0, -1)))[0]; floor[q] = h.z if h else np.nan
        e = z-np.array([floor[q] for q in cell.tolist()])[i]; m = int(((e > LOW) & (e < a.top)).sum())
        if m: side[o.name] += m
for k, v in sorted(hit.items(), key=lambda x: -len(x[1]))[:40]: print(f'ERROR {k} at {v[:, 0].min():.0f}-{v[:, 0].max():.0f} m: {len(v)} samples, nearest {v[:, 1].min():.2f} m from the line, height {v[:, 2].min():.2f}-{v[:, 2].max():.2f} m')
if side: print(f'over a driven surface below {a.top} m, also side roads: {len(side)} objects, most samples', side.most_common(8))
if n and not wide: print(f'WARNING nothing within {WIDE:g} m either: no plants near the line, or the pictures were not read')
print(f'{n} objects with transparent pictures checked, {len(hit)} in the space of the car; positive control {WIDE:g} m: {wide} samples'); sys.exit(1 if hit else 0)
