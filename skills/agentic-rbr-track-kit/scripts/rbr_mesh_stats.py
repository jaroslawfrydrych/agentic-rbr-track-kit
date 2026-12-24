"""Mesh density: triangles and median edge length by distance from the driveline, for any Blender scene or for model/mesh.npz.
Usage: blender -b FILE.blend -P rbr_mesh_stats.py     every mesh group of a scene (official samples, your stage)
       python rbr_mesh_stats.py [mesh.npz]            the ground mesh of the project; needs model/line.npz or sources/route/line.csv
Both use the same measure: mean edge length of each face, then the median per distance band. Compare with the table in references/mesh.md."""
import collections, os, sys, numpy as np
BANDS = [2, 4, 6, 10, 20, 40, 80, 160, 320, 1e9]

def table(name, d, e):
    b = np.searchsorted(BANDS, d, side='right'); print(f'DENSITY {name}: '+' | '.join(f'{f"<{BANDS[i]:g} m" if i < 9 else "further"} n={(b == i).sum()} edge={np.median(e[b == i]):.2f}' for i in range(10) if (b == i).any()))

def scene():
    import bpy
    from mathutils import kdtree
    ms = [o for o in bpy.data.objects if o.type == 'MESH']; cs = [o for o in bpy.data.objects if o.type == 'CURVE']; key = lambda o: o.name.split('.')[0][:28]
    print('FILE', bpy.data.filepath); g, n = collections.Counter(), collections.Counter()
    for o in ms: g[key(o)] += sum(len(p.vertices)-2 for p in o.data.polygons); n[key(o)] += 1
    print(f'{len(ms)} mesh objects, {sum(g.values())} triangles (instanced collections and geometry nodes are not counted)')
    for k, v in g.most_common(30): print(f'  {k:28s} objects {n[k]:5d}  triangles {v}')
    line = [o for o in cs if 'driveline' in o.name.lower()] or sorted(cs, key=lambda o: -sum(len(s.bezier_points) for s in o.data.splines))[:1]
    if not line: print('no curve in the scene: density by distance skipped'); return
    pts = []; o = line[0]
    for s in o.data.splines:
        b = s.bezier_points
        for p, q in zip(b[:-1], b[1:]):
            for t in np.arange(20)/20: u = 1-t; pts.append(o.matrix_world@(p.co*u**3+p.handle_right*3*u*u*t+q.handle_left*3*u*t*t+q.co*t**3))
        pts += [o.matrix_world@p.co.to_3d() for p in s.points]
    print(f'driveline {o.name}: {sum((b-a).length for a, b in zip(pts[:-1], pts[1:])):.0f} m'); kd = kdtree.KDTree(len(pts)); [kd.insert((p.x, p.y, 0), i) for i, p in enumerate(pts)]; kd.balance(); per = collections.defaultdict(list)
    for o in ms:
        if g[key(o)] < .01*sum(g.values()): continue
        w = [o.matrix_world@v.co for v in o.data.vertices]
        for p in o.data.polygons: c = o.matrix_world@p.center; v = [w[i] for i in p.vertices]; per[key(o)].append((kd.find((c.x, c.y, 0))[2], sum((a-b).length for a, b in zip(v, v[1:]+v[:1]))/len(v)))
    for k, x in per.items(): table(k, *np.array(x).T)

def ground(path):
    from scipy.spatial import cKDTree
    from rbr_config import load
    from rbr_classes import read_line
    cfg = load(); d = np.load(path or cfg.path('model/mesh.npz')); V, F = d['V'].astype(float), d['F']; lp = cfg.path('model/line.npz'); p = np.load(lp)['P'][:, :2] if os.path.isfile(lp) else read_line(cfg)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; t = np.arange(0, s[-1], .5); p = np.c_[np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])]
    T = V[F]; dl = cKDTree(p).query(T[:, :, :2].mean(1))[0]; e = np.linalg.norm(T-np.roll(T, 1, 1), axis=2).mean(1); k = d['kerb'] > 0 if 'kerb' in d.files else np.zeros(len(F), bool)
    print(f'{len(F)} triangles, kerbs {k.sum()}, driveline {s[-1]:.0f} m'); table('ground', dl[~k], e[~k])
    if k.any(): table('kerbs', dl[k], e[k])

if __name__ == '__main__':
    try: import bpy
    except ImportError: bpy = None
    if bpy: scene()
    elif {'-h', '--help'} & set(sys.argv): print(__doc__)
    else: ground(sys.argv[1] if len(sys.argv) > 1 else None)
