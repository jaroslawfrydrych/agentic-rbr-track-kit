"""Makes the exported copy lighter: thinner grass away from the line and one material instead of identical ones. Imported by tools/export_extra.py, which rbr_export.py runs on the scene in memory; stage.blend is not changed.
Usage in tools/export_extra.py: from rbr_lighten import merge_materials, thin_tufts; thin_tufts('tufts_', line['P']); merge_materials()
Self-test: Blender -b --factory-startup --python-exit-code 1 --python scripts/rbr_lighten.py -- --test"""
import sys, zlib
import bpy, bmesh, numpy as np


def thin_tufts(prefix, P, full=5., sparse=10., share=.1, seed=1):
    """Deletes part of the tufts in objects whose name starts with prefix. A tuft = one upright plane: 4 vertices, one quad or two triangles.
    Up to `full` metres from the line P all stay, from `sparse` on only `share` of them, linear in between. The engine has no detail level for Object Block closer than 1500 m, so the distance from the line is the only useful measure.
    share: a number, or a function (corners n x 4 x 3 in object space, uv n x 4 x 2 or None) -> n shares, for example more for tall dry grass. Returns (before, after)."""
    P = np.asarray(P, float)[:, :2]; before = after = 0
    for o in sorted((o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith(prefix)), key=lambda o: o.name):
        q = o.data; n = len(q.vertices)//4; f = len(q.polygons)
        L = np.empty(len(q.loops), 'int32'); q.loops.foreach_get('vertex_index', L); per = f//n if n else 0; corners = len(L)//f if f else 0
        if q.users != 1 or len(q.vertices) != 4*n or (per, corners) not in ((1, 4), (2, 3)) or f != per*n or (L//4 != np.repeat(np.arange(n), len(L)//n)).any(): raise ValueError(f'{o.name}: not a mesh of its own made of separate planes with 4 vertices each')
        if len(q.materials) != 1: raise ValueError(f'{o.name}: one material is needed')   # bmesh drops an all-zero material_index, harmless with one material only
        v = np.empty(12*n, 'float32'); q.vertices.foreach_get('co', v); T = v.reshape(n, 4, 3); M = np.array(o.matrix_world); c = (T.mean(1)@M[:3, :3].T+M[:3, 3])[:, :2]
        uv = None
        if q.uv_layers:
            u = np.empty(2*len(L), 'float32'); q.uv_layers[0].uv.foreach_get('vector', u); uv = np.empty((4*n, 2), 'float32'); uv[L] = u.reshape(-1, 2); uv = uv.reshape(n, 4, 2)
        d = np.min([np.hypot(*(c-p).T) for p in P], 0); s = share(T, uv) if callable(share) else share
        keep = np.random.default_rng([seed, zlib.crc32(o.name.encode())]).random(n) < 1-(1-s)*np.clip((d-full)/max(sparse-full, 1e-9), 0, 1)
        b = bmesh.new(); b.from_mesh(q); b.verts.ensure_lookup_table(); bmesh.ops.delete(b, geom=[b.verts[i] for i in np.flatnonzero(np.repeat(~keep, 4))], context='VERTS'); b.to_mesh(q); b.free(); q.update()
        assert len(q.vertices) == 4*keep.sum() and len(q.polygons) == per*keep.sum(), o.name
        before += n; after += int(keep.sum())
        if not keep.any(): bpy.data.objects.remove(o)
    if not before: raise ValueError(f'no object name starts with {prefix!r}')
    print(f'tufts {prefix}*: {before} -> {after} (all kept within {full:g} m of the line)')
    return before, after


SKIP = {'name', 'label', 'location', 'location_absolute', 'internal_links', 'inputs', 'outputs', 'rna_type', 'dimensions', 'select', 'parent', 'width', 'height', 'warning_propagation', 'color_tag', 'node_tree'}
def signature(m):
    N = sorted(m.node_tree.nodes, key=lambda x: (x.bl_idname, x.name)); number = {x.name: i for i, x in enumerate(N)}
    def value(i): v = i.default_value; return tuple(v) if hasattr(v, '__len__') and not isinstance(v, str) else v
    def tree(x): t = getattr(x, 'node_tree', None); return (t.name, sorted(y.image.filepath for y in t.nodes if getattr(y, 'image', None))) if t else ()
    return repr(([(x.bl_idname, [(k.identifier, str(getattr(x, k.identifier))) for k in x.bl_rna.properties if k.identifier not in SKIP], [(i.name, str(value(i))) for i in x.inputs if hasattr(i, 'default_value')], tree(x)) for x in N],
                 sorted((number[l.from_node.name], l.from_socket.identifier, number[l.to_node.name], l.to_socket.identifier) for l in m.node_tree.links), m.use_backface_culling))


def merge_materials():
    """Materials with the same nodes, links, pictures and RBR settings become one: fewer draw groups. The exporter merges only some of them. Returns {removed name: kept name}."""
    first, swap = {}, {}
    for m in sorted((m for m in bpy.data.materials if m.users and m.node_tree and any(x.bl_idname == 'ShaderNodeRBR' for x in m.node_tree.nodes)), key=lambda m: m.name):
        kept = first.setdefault(signature(m), m)
        if kept != m: swap[m] = kept
    def index(q): a = np.empty(len(q.polygons), 'int32'); q.polygons.foreach_get('material_index', a); return np.minimum(a, len(q.materials)-1)
    for q in bpy.data.meshes:
        if not set(q.materials) & set(swap): continue
        want = [swap.get(m, m) for m in q.materials]; new = list(dict.fromkeys(want)); a = index(q)
        q.materials.clear()
        for m in new: q.materials.append(m)
        q.polygons.foreach_set('material_index', np.array([new.index(m) for m in want], 'int32')[a]); q.update()
        assert all(q.materials[j] == want[i] for i, j in set(zip(a.tolist(), index(q).tolist()))), q.name
    print(f'identical materials merged: {len(swap)}'); return {a.name: b.name for a, b in swap.items()}


def test():
    line = np.c_[np.arange(0., 200), np.zeros(200)]; n = 4000; rng = np.random.default_rng(0); xy = np.c_[rng.uniform(20, 180, n), rng.uniform(0, 40, n)]
    for name, faces in (('tufts_quad', [(0, 1, 2, 3)]), ('tufts_tri', [(0, 1, 2), (0, 2, 3)])):
        V = np.concatenate([[(x-.2, y, 0), (x+.2, y, 0), (x+.2, y, .4), (x-.2, y, .4)] for x, y in xy]); me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], [tuple(4*i+k for k in f) for i in range(n) for f in faces])
        me.materials.append(bpy.data.materials.new(name)); uv = me.uv_layers.new(name='UVMap'); uv.uv.foreach_set('vector', np.full(2*len(me.loops), .5, 'float32')); bpy.context.collection.objects.link(o := bpy.data.objects.new(name, me))
        assert thin_tufts(name, line)[0] == n; y = np.array([v.co.y for v in me.vertices])[::4]; near = (xy[:, 1] <= 5).sum()
        assert (y <= 5).sum() == near and abs((y >= 10).sum()/(xy[:, 1] >= 10).sum()-.1) < .03, ((y <= 5).sum(), near)
    try: thin_tufts('missing', line)
    except ValueError: pass
    else: raise AssertionError('missing prefix must fail')
    print('rbr_lighten: self-test PASS (materials are tested by the export of a real scene)')


if __name__ == '__main__' and '--test' in sys.argv: test()
