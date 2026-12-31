"""Drives a 4.2 x 1.8 m car body along model/line.npz every 0.25 m and lists what it touches: collision shapes, movable objects, soft volumes and visible geometry. Also checks shape limits.
Usage: Blender -b model/stage.blend --python-exit-code 1 --python scripts/rbr_check_drive.py -- [--width 1.8] [--ignore PREFIX ...]   (exit code 1 = something to correct)
Positive control: a body made wider until it hits something. If even 40 m hits nothing, a clean result proves nothing.
--ignore: objects meant to be driven through, by name prefix (a finish gantry stays checked: the body is only 1.4 m high)."""
import argparse, collections, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from rbr_config import load
from rbr_scene_lib import drop_far

ap = argparse.ArgumentParser(prog='rbr_check_drive.py'); ap.add_argument('--width', type=float, default=1.8); ap.add_argument('--ignore', nargs='*', default=[]); a = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
cfg = load(); g = bpy.data.objects.get('ground'); f = cfg.path('model/line.npz'); bad = 0; drop_far(); bpy.context.view_layer.update()
if not g: sys.exit('no object "ground": open model/stage.blend')
if not os.path.isfile(f): sys.exit('model/line.npz not found')
CUBE = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]; SIDES = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
kind = lambda o: o.data.rbr_mesh_settings.mesh_type; M = [o for o in bpy.context.scene.objects if o.type == 'MESH']; static = [o for o in M if kind(o) == 'STATIC_SHAPE_COLLISION']; moving = [o for o in M if kind(o) == 'INTERACTIVE_OBJECT']
soft = [o for o in bpy.context.scene.objects if o.type == 'EMPTY' and o.rbr_object_settings.soft_collision]; hidden = {o.data.rbr_mesh_settings.interactive_object_colmesh for o in moving}; seen = [o for o in M if o is not g and o not in hidden and o not in static and o not in moving and len(o.data.polygons)]


def fault(title, l):
    global bad
    if l: bad += len(l); print(f'ERROR {title}: {len(l)}, {sorted(l)[:8]}')


# --- shapes
fault('movable object without collision mesh', {o.name for o in moving if not o.data.rbr_mesh_settings.interactive_object_colmesh}); fault('movable object with a scale other than 1', {o.name for o in moving if max(abs(v-1) for v in o.scale) > 1e-4})
shapes = {o.data: o for o in static} | {k.data: k for k in hidden if k}; big, odd = [], []
for m, o in shapes.items():
    m.calc_loop_triangles(); c = sum((v.co for v in m.vertices), Vector())/max(len(m.vertices), 1)
    if len(m.vertices) > 30 or len(m.edges) > 84 or len(m.loop_triangles) > 56: big.append(o.name)
    if not len(m.polygons) or min(p.normal.dot(p.center-c) for p in m.polygons) <= 0 or max((v.co-p.center).dot(p.normal) for p in m.polygons for v in m.vertices) > 1e-3: odd.append(o.name)
fault('shape above 30 vertices, 84 edges or 56 triangles', big); fault('shape not convex or normals inside', odd)
if len(shapes)+len(soft) > 8192: fault('shape collision meshes (different static and movable shapes + every soft box), limit 8192', [f'{len(shapes)} + {len(soft)}'])   # every soft box counts: an export with 27456 of them failed
long = [o.name for o in static if max(o.dimensions[:2]) > 5.01]
if long: print(f'WARNING collision boxes longer than 5 m: {len(long)}, {long[:8]} (split them: long ones were not reliable on one site, cause unverified)')
count = lambda l: dict(collections.Counter(l)); print(f'static {len(static)}', count(o.data.rbr_mesh_settings.collision_physics.physics for o in static), f'| movable {len(moving)}', count(o.data.rbr_mesh_settings.interactive_object_physics for o in moving), f'| soft {len(soft)}', count(o.rbr_object_settings.collision_physics.physics for o in soft))

# --- drive
V, F, W = [], [], []
def add(w, vs, fs, n):
    if n.startswith(tuple(a.ignore)): return
    b = len(V); V.extend(w @ Vector(v) for v in vs); F.extend([b+i for i in f] for f in fs); W.extend([n]*len(fs))
for o, m in [(o, o.data) for o in static+seen]+[(o, o.data.rbr_mesh_settings.interactive_object_colmesh.data) for o in moving if o.data.rbr_mesh_settings.interactive_object_colmesh]: add(o.matrix_world, [v.co for v in m.vertices], [p.vertices for p in m.polygons], o.name)
for o in soft: add(o.matrix_world, CUBE, SIDES, o.name)
for o in M:
    if kind(o) == 'FENCE':   # tape or net as a 1 m high wall
        for e in o.data.edges: p, q = (o.data.vertices[i].co for i in e.vertices); u = Vector((0, 0, 1)); add(o.matrix_world, [p, q, q+u, p+u], [(0, 1, 2, 3)], o.name)
T = BVHTree.FromPolygons(V, F) if F else None; G = BVHTree.FromPolygons([g.matrix_world @ v.co for v in g.data.vertices], [tuple(p.vertices) for p in g.data.polygons])
ln = np.load(f); P, d = ln['P'].astype(float), ln['d']; x = np.arange(d[0], d[-1], .25); Q = np.c_[[np.interp(x, d, P[:, i]) for i in range(3)]].T; t = np.gradient(Q[:, :2], axis=0); t /= np.linalg.norm(t, axis=1)[:, None]
down = lambda x, y, z: G.ray_cast(Vector((x, y, z+2)), Vector((0, 0, -1)), 6)[0]; pose, off = [], []
for (X, Y, Z), (tx, ty), m in zip(Q, t, x):   # the body follows the ground: heights under both axles and both sides
    h = [down(X+tx*i-ty*j, Y+ty*i+tx*j, Z) for i, j in ((1.3, 0), (-1.3, 0), (0, .75), (0, -.75))]
    if None in h or down(X, Y, Z) is None: off.append(m); continue
    u = (h[0]-h[1]).normalized(); w = (h[2]-h[3]).normalized(); n = u.cross(w).normalized(); w = n.cross(u); c = (h[0]+h[1]+h[2]+h[3])/4; pose.append((m, Matrix(((u.x, w.x, n.x, c.x), (u.y, w.y, n.y, c.y), (u.z, w.z, n.z, c.z), (0, 0, 0, 1)))))
if off: fault('line without ground within 4 m below or 2 m above', [f'{m:.1f} m' for m in off])


def drive(width, step=1):
    hit = collections.defaultdict(list); body = [(i*2.1, j*width/2, (.25, 1.4)[k > 0]) for i, j, k in CUBE]
    # ponytail: only crossing faces count; a body wholly inside a big shape is missed, but it crosses a face on the way in
    for m, R in pose[::step] if T else []:
        for n in {W[j] for _, j in BVHTree.FromPolygons([R @ Vector(c) for c in body], SIDES).overlap(T)}: hit[n].append(m)
    return hit


hit = drive(a.width); fault(f'car body {a.width:g} m wide touches', [f'{n} at {v[0]:.0f}-{v[-1]:.0f} m' for n, v in hit.items()])
wide = next(((w, h) for w in (2.5, 4, 6, 10, 20, 40) if w > a.width for h in [drive(w, 4)] if h), None)
print(f'line {d[-1]:.0f} m, {len(pose)} positions. Positive control: '+(f'{wide[0]:g} m wide body hits {len(wide[1])} objects, first {next(iter(wide[1]))}' if wide else 'NOTHING hit at 40 m' if F else 'no objects in the scene')+('' if wide else '; a clean result proves nothing'))
sys.exit(f'{bad} errors') if bad else print('drive check: clean')
