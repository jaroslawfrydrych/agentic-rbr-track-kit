"""A feather flag with a texture of its own for the back: both cloths must match point by point and face opposite ways; without `back` nothing may change.
Usage: blender -b --python-exit-code 1 -P tests/test_flag_back.py      (the exporter add-on must be enabled)"""
import json, os, pathlib, sys, tempfile
import bpy, numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]; t = tempfile.TemporaryDirectory(); d = pathlib.Path(t.name)
(d/'model/textures').mkdir(parents=True)
(d/'stage.json').write_text(json.dumps({'name': 'Flag_Test', 'epsg': 2180, 'origin': [0, 0], 'bounds': [-40, -20, 40, 20]})); os.environ['RBR_STAGE'] = str(d/'stage.json'); os.chdir(d)
for n in ('a', 'a_back'):
    im = bpy.data.images.new(n, 8, 32); im.filepath_raw = str(d/f'model/textures/flag_{n}.png'); im.file_format = 'PNG'; im.save()
sys.path.insert(0, str(ROOT/'skills/agentic-rbr-track-kit/scripts'))
import rbr_effects as X

def cloth(ob, slot):
    me = ob.data; out = {}; normals = []
    for p in me.polygons:
        if p.material_index != slot: continue
        normals.append(p.normal[1])
        for l in p.loop_indices:
            v = me.loops[l].vertex_index; row = list(me.vertices[v].co)
            for layer in me.uv_layers: row += list(layer.data[l].uv)
            for a in me.attributes:
                if a.domain in ('CORNER', 'POINT') and a.data_type in ('FLOAT_COLOR', 'BYTE_COLOR', 'FLOAT', 'FLOAT_VECTOR') and a.name != 'position':
                    q = a.data[l if a.domain == 'CORNER' else v]; row += list(getattr(q, 'color', None) or getattr(q, 'vector', None) or [q.value])
            out.setdefault(tuple(np.round(me.vertices[v].co, 5)), set()).add(tuple(np.round(row, 5)))
    return out, np.array(normals), me

place = [(0, 0, 0, -np.pi/2)]
one = X.feather_flag('a', place)[0]; two = X.feather_flag('a', place, back='a_back', collision=False)[0]
old, n0, me0 = cloth(one, 0); front, n1, me = cloth(two, 0); back, n2, _ = cloth(two, 2)
assert [m.name for m in me0.materials][0] == 'fx_flag_a' and len(me0.materials) == 2 and not me0.materials[0].use_backface_culling, 'the flag without back changed'
assert len(n0) == len(n1) == len(n2) and (n1 < -.99).all() and (n2 > .99).all(), 'the cloths do not face opposite ways'
assert old == front == back, 'position, UV, colour or sway differ between the cloths'
assert any(len(next(iter(r))) >= 3+2+3+3 for r in back.values()), 'the test does not see UV, colour and sway'
assert me.materials[0].use_backface_culling and me.materials[2].use_backface_culling, 'a cloth of a two-texture flag is two-sided'
assert len(me.polygons)-len(me0.polygons) == len(n0), 'the pole or the foot is doubled'
print('attributes:', [(a.name, a.domain, a.data_type) for a in me.attributes]); print(f'ok: {len(n1)} triangles on each side')
