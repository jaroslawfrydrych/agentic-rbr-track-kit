"""Lists visible objects that cut into driven surfaces, float above the ground or are sunk in it.
Usage: Blender -b model/stage.blend --python-exit-code 1 --python scripts/rbr_check_overlap.py -- [--gap .08] [--deep .12] [--ignore PREFIX ...]   (exit code 1 = something found)
--gap: allowed gap under the lowest point. --deep: a movable object may be this far below the ground; fixed objects may have foundations and are reported only when wholly under it.
--ignore: name prefixes, for example overhead wires, roofs held by other objects or road paint. Movable objects may stand on the road."""
import argparse, collections, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from rbr_config import load

ap = argparse.ArgumentParser(prog='rbr_check_overlap.py'); ap.add_argument('--gap', type=float, default=.08); ap.add_argument('--deep', type=float, default=.12); ap.add_argument('--ignore', nargs='*', default=[]); a = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
cfg = load(); g = bpy.data.objects.get('ground'); bpy.context.view_layer.update()
if not g or 'cls' not in g.data.attributes: sys.exit('no object "ground" from rbr_scene.py: open model/stage.blend')
driven = {s['code']: k for k, s in cfg.surfaces.items() if s['driven']}; cls = np.zeros(len(g.data.polygons), 'int32'); g.data.attributes['cls'].data.foreach_get('value', cls)
GV = [g.matrix_world @ v.co for v in g.data.vertices]; GF = [tuple(p.vertices) for p in g.data.polygons]; road = [i for i, c in enumerate(cls) if int(c) in driven]
G, R = BVHTree.FromPolygons(GV, GF), BVHTree.FromPolygons(GV, [GF[i] for i in road]) if road else None; rows = []; n = 0
backdrop = lambda o: any(x.bl_idname == 'ShaderNodeRBR' and x.mesh_type == 'SUPER_BOWL' for m in o.data.materials if m and m.node_tree for x in m.node_tree.nodes)   # far land and horizon lie outside the ground on purpose
kind = lambda o: o.data.rbr_mesh_settings.mesh_type; M = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o is not g]; hidden = {o.data.rbr_mesh_settings.interactive_object_colmesh for o in M}
for o in M:
    if o in hidden or kind(o) in ('STATIC_SHAPE_COLLISION', 'FENCE') or backdrop(o) or not len(o.data.polygons) or o.name.startswith(tuple(a.ignore)): continue
    n += 1; V = [o.matrix_world @ v.co for v in o.data.vertices]; W = np.array(V); c = (W.min(0)+W.max(0))/2; moving = kind(o) == 'INTERACTIVE_OBJECT'; report = lambda what: rows.append((what, o.name, *(c[:2]+cfg.origin).round(1)))
    q = [(v.z-h.z) for v in V for h in [G.ray_cast(Vector((v.x, v.y, v.z+50)), Vector((0, 0, -1)))[0]] if h]   # height of every vertex above the ground
    if not q: report('outside the ground mesh'); continue
    if min(q) > a.gap: report(f'floats {min(q):.2f} m')
    elif max(q) < 0: report(f'wholly under the ground, top {max(q):.2f} m')
    elif moving and min(q) < -a.deep: report(f'sunk {-min(q):.2f} m')
    if R and not moving:
        k = BVHTree.FromPolygons(V, [tuple(p.vertices) for p in o.data.polygons]).overlap(R)
        if k: report('cuts into '+', '.join(sorted({driven[int(cls[road[j]])] for _, j in k})))
for r in sorted(rows)[:60]: print('ERROR', r[1], '|', r[0], f'| E {r[2]} N {r[3]}')
print(f'{n} objects checked, {len(rows)} problems', dict(collections.Counter(r[0].split()[0] for r in rows)))
if rows: sys.exit(1)
