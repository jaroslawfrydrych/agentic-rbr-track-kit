"""Lists visible objects that cut into driven surfaces, float above the ground or are sunk in it, trees and poles that stand inside another object or under a roof, and objects that cut into each other.
Usage: Blender -b model/stage.blend --python-exit-code 1 --python scripts/rbr_check_overlap.py -- [--gap .08] [--deep .12] [--ignore PREFIX ...] [--movable [PREFIX ...]] [--trees WORD ...]   (exit code 1 = something found)
--gap: allowed gap under the lowest point. --deep: a movable object may be this far below the ground; fixed objects may have foundations and are reported only when wholly under it.
--ignore: name prefixes, for example overhead wires, roofs held by other objects or road paint. Movable objects may stand on the road.
--movable: an object that cuts into a movable one (fence panel, base, toilet) or lies inside it is an ERROR, not a LOOK line: in game the movable object jumps away from it. The outer 3 cm of the movable object do not count. Two movable objects may touch; PREFIX names other objects that may touch too.
Trees and poles are known by a word in the name (see TREE, POLE; --trees adds words of your own names); one object must be one tree or pole, a merged group is counted as not checked. LOOK lines are pairs that cut into each other: often right (a post in a fence), so
they do not change the exit code; look at each once. Plants, people, flat objects (paint, tape on the ground) are left out of the pairs. Overlaps inside one merged object are not seen."""
import argparse, collections, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from rbr_config import load
from rbr_scene_lib import drop_far

ap = argparse.ArgumentParser(prog='rbr_check_overlap.py'); ap.add_argument('--gap', type=float, default=.08); ap.add_argument('--deep', type=float, default=.12); ap.add_argument('--ignore', nargs='*', default=[]); ap.add_argument('--movable', nargs='*'); ap.add_argument('--trees', nargs='*', default=[]); a = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
cfg = load(); g = bpy.data.objects.get('ground'); drop_far(); bpy.context.view_layer.update()
if not g or 'cls' not in g.data.attributes: sys.exit('no object "ground" from rbr_scene.py: open model/stage.blend')
driven = {s['code']: k for k, s in cfg.surfaces.items() if s['driven']}; cls = np.zeros(len(g.data.polygons), 'int32'); g.data.attributes['cls'].data.foreach_get('value', cls)
GV = [g.matrix_world @ v.co for v in g.data.vertices]; GF = [tuple(p.vertices) for p in g.data.polygons]; road = [i for i, c in enumerate(cls) if int(c) in driven]
G, R = BVHTree.FromPolygons(GV, GF), BVHTree.FromPolygons(GV, [GF[i] for i in road]) if road else None; rows = []; n = 0; S = {}; flat = set()
TREE, POLE, ROOF = {'tree', 'trees', 'trunk', 'poplar', 'conifer'}, {'pole', 'lamp', 'post', 'mast', 'sign', 'bollard'}, {'building', 'house', 'hall', 'roof'}
SOFT = {'hedge', 'hedges', 'bush', 'bushes', 'shrub', 'shrubs', 'grass', 'tuft', 'tufts', 'line', 'lines', 'marking', 'markings', 'tape', 'decal', 'leaves', 'people', 'person', 'spectator', 'spectators', 'crowd'}   # as SKIP in rbr_collision_objects.py, which Blender's Python cannot import
TREE |= {w.lower() for w in a.trees}
words = lambda o: set(re.split(r'[^a-z]+', o.name.lower()))
backdrop = lambda o: any(x.bl_idname == 'ShaderNodeRBR' and x.mesh_type == 'SUPER_BOWL' for m in o.data.materials if m and m.node_tree for x in m.node_tree.nodes)   # far land and horizon lie outside the ground on purpose
kind = lambda o: o.data.rbr_mesh_settings.mesh_type; M = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o is not g]; hidden = {o.data.rbr_mesh_settings.interactive_object_colmesh for o in M}
for o in M:
    if o in hidden or kind(o) in ('STATIC_SHAPE_COLLISION', 'FENCE') or backdrop(o) or not len(o.data.polygons) or o.name.startswith(('hand_flag_', *a.ignore)): continue   # flags of rbr_effects.py are held by spectators, above the ground
    n += 1; V = [o.matrix_world @ v.co for v in o.data.vertices]; W = np.array(V); c = (W.min(0)+W.max(0))/2; moving = kind(o) == 'INTERACTIVE_OBJECT'; S[o] = (V, W); report = lambda what: rows.append((what, o.name, *(c[:2]+cfg.origin).round(1)))
    q = [(v.z-h.z) for v in V for h in [G.ray_cast(Vector((v.x, v.y, v.z+50)), Vector((0, 0, -1)))[0]] if h]   # height of every vertex above the ground
    if not q: report('outside the ground mesh'); continue
    if max(q) < .1: flat.add(o)
    if min(q) > a.gap: report(f'floats {min(q):.2f} m')
    elif max(q) < 0: report(f'wholly under the ground, top {max(q):.2f} m')
    elif moving and min(q) < -a.deep: report(f'sunk {-min(q):.2f} m')
    if R and not moving:
        k = BVHTree.FromPolygons(V, [tuple(p.vertices) for p in o.data.polygons]).overlap(R)
        if k: report('cuts into '+', '.join(sorted({driven[int(cls[road[j]])] for _, j in k})))
trees = {}
def bvh(o):
    if o not in trees: trees[o] = BVHTree.FromPolygons(S[o][0], [tuple(p.vertices) for p in o.data.polygons])
    return trees[o]
solid = [o for o in S if o not in flat and not words(o) & (SOFT | TREE)]; box = {o: (W.min(0)-.02, W.max(0)+.02) for o, (_, W) in S.items()}
near = lambda lo, hi, L: [o for o in L if (box[o][0] <= hi).all() and (box[o][1] >= lo).all()]
feet = merged = 0
for o in S:   # one tree or pole: its axis must be clear of solid objects, and no building above its foot
    if not words(o) & (TREE | POLE) or words(o) & ROOF: continue
    W = S[o][1]; low = W[W[:, 2] < W[:, 2].min()+.3]
    if np.ptp(low[:, :2], axis=0).max() > 1.5: merged += 1; continue
    feet += 1; p = np.array((*low[:, :2].mean(0), low[:, 2].min())); top = W[:, 2].max(); rest = [x for x in solid if x is not o]; hit = None
    for x in near(p-(.2, .2, 0), p+(.2, .2, 4.2), rest):
        if any(p[2]+dz < top and bvh(x).find_nearest(Vector(p+(0, 0, dz)), .2)[0] for dz in (.3, 1, 2, 4)): hit = f'stands in {x.name}'; break
    if not hit:
        for x in near(p, p+(0, 0, 60), [x for x in rest if words(x) & ROOF]):
            if bvh(x).ray_cast(Vector(p+(0, 0, 60)), Vector((0, 0, -1)), 58)[0]: hit = f'under a roof: {x.name}'; break
    if hit: rows.append((hit, o.name, *(p[:2]+cfg.origin).round(1)))
movable = lambda o: kind(o) == 'INTERACTIVE_OBJECT'
centres = {}
def core(o):   # box around o in its own axes, 3 cm in from its sides
    b = np.array(o.bound_box); m = np.minimum(.03, np.ptp(b, axis=0)*.25); return b.min(0)+m, b.max(0)-m
def hits(o, x):   # x goes through the core of o, or a face of x is in it
    lo, hi = core(o); k = [o.matrix_world @ Vector(np.clip(v.co, lo, hi)) for v in o.data.vertices]
    if BVHTree.FromPolygons(k, [tuple(p.vertices) for p in o.data.polygons]).overlap(bvh(x)): return True
    if x not in centres: centres[x] = np.array([x.matrix_world @ f.center for f in x.data.polygons])
    C = np.c_[centres[x], np.ones(len(centres[x]))]@np.linalg.inv(np.array(o.matrix_world)).T; return ((C[:, :3] > lo) & (C[:, :3] < hi)).all(1).any()
look = []; LO, HI = (np.array([box[o][k] for o in solid]).reshape(-1, 3) for k in (0, 1))
for i, o in enumerate(solid):
    for j in np.nonzero(((LO[i+1:] <= HI[i]) & (HI[i+1:] >= LO[i])).all(1))[0]+i+1:
        x = solid[j]; k = bvh(o).overlap(bvh(x))
        if a.movable is not None and movable(o) != movable(x):
            m, other = (o, x) if movable(o) else (x, o)
            if not other.name.startswith(tuple(a.movable)) and hits(m, other): c = np.array(m.matrix_world.translation[:2]); rows.append((f'cuts into {other.name}', m.name, *(c+cfg.origin).round(1))); continue
        if k: C = np.array([o.data.polygons[f].center for f in {f for f, _ in k}]); C = C@np.array(o.matrix_world)[:2, :3].T+np.array(o.matrix_world)[:2, 3]; look += [(o.name, x.name, *(np.array(c)*6+3+cfg.origin).round(0)) for c in sorted(set(map(tuple, np.floor(C/6).astype(int).tolist())))]   # one line for every 6 m square
for r in look[:60]: print('LOOK', r[0], '|', 'cuts into', r[1], f'| E {r[2]:.0f} N {r[3]:.0f}')
for r in sorted(rows)[:60]: print('ERROR', r[1], '|', r[0], f'| E {r[2]} N {r[3]}')
print(f'{n} objects checked, {len(rows)} problems', dict(collections.Counter(r[0].split()[0] for r in rows)), f'| {feet} trees and poles checked, {merged} merged groups not checked | {len(look)} places where objects cut into each other, first 60 listed')
if rows: sys.exit(1)
