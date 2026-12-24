"""Bakes soft sky shadows onto the ground of model/stage.blend and saves them in it. Always the LAST step before the export: rbr_scene.py builds the scene from zero and drops them.
Usage: Blender -b model/stage.blend --python-exit-code 1 --python scripts/rbr_shadows.py -- [--px 4] [--samples 64] [--full 15] [--zero 35] [--bounce .3] [--skip PREFIX ...]
--px: pixels per metre; try 1 with --samples 8 first. --full, --zero: metres from the driven area where the shadow is at full strength and gone;
only NEAR ground has a map, so both shrink when the NEAR zone ends earlier.
--bounce: light added back for walls and ground, which the bake ignores (0 = black under roofs; .3 eyeballed on one site). --skip: objects that cast no shadow, by name prefix (flat decals, grass tufts)."""
import argparse, sys, time
import bpy, numpy as np

ap = argparse.ArgumentParser(prog='rbr_shadows.py')
for n, t, d in (('px', float, 4.), ('samples', int, 64), ('full', float, 15.), ('zero', float, 35.), ('bounce', float, .3)): ap.add_argument('--'+n, type=t, default=d)
ap.add_argument('--skip', nargs='*', default=[]); a = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
sc = bpy.context.scene; ob = bpy.data.objects.get('ground'); t0 = time.time()
if not hasattr(sc, 'rbr_shadow_bake'): sys.exit('RBR Track Exporter is not enabled in this Blender (install 1.0.0-rc.8; do not run with --factory-startup)')
if not ob or 'dist_m' not in ob.data.attributes: sys.exit('no object "ground" from rbr_scene.py: open model/stage.blend')
if any(i.name.startswith('RBR Shadow') for i in bpy.data.images): sys.exit('this scene already has baked shadows: run rbr_scene.py again first')
if not 0 <= a.full < a.zero or min(a.px, a.samples) <= 0 or not 0 <= a.bounce < 1: sys.exit('need 0 <= full < zero, px and samples above 0, bounce from 0 to below 1')
me, u = ob.data, sc.rbr_shadow_bake; node = lambda m: next((n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeRBR'), None) if m and m.node_tree else None

flip = []


def cycles_output(m, ground):
    """Cycles cannot read the RBR shader. Ground: white, so that the map holds only the shadow; others: grey, cut out by the texture alpha."""
    nt, s = m.node_tree, node(m); N, L = nt.nodes.new, nt.links.new
    for o in nt.nodes:
        if o.bl_idname == 'ShaderNodeOutputMaterial': o.target = 'EEVEE'
    o, d = N('ShaderNodeOutputMaterial'), N('ShaderNodeBsdfDiffuse'); o.target = 'CYCLES'; d.inputs['Color'].default_value = (.2, .2, .2, 1); end = d.outputs[0]
    if ground:   # 0 * strength ^ 2.2 + 1 = white; the bake of the strength itself flips the two numbers (the map is sRGB, hence the power)
        c, p, f = N('ShaderNodeAttribute'), N('ShaderNodeMath'), N('ShaderNodeMath'); c.attribute_name = u.strength_attribute; p.operation = 'POWER'; p.inputs[1].default_value = 2.2
        f.operation = 'MULTIPLY_ADD'; f.inputs[1].default_value, f.inputs[2].default_value = 0, 1; flip.append(f); L(c.outputs['Fac'], p.inputs[0]); L(p.outputs[0], f.inputs[0]); L(f.outputs[0], d.inputs['Color'])
    elif s.mesh_type in ('OBJECT_BLOCK', 'INTERACTIVE_OBJECT_VISUAL'):
        t = next((i for i in s.inputs if i.name in ('Texture', 'Texture 1') and i.is_linked), None); q = t and t.links[0].from_node; q = q and getattr(q, 'node_tree', None); im = q and next((n.image for n in q.nodes if getattr(n, 'image', None)), None)
        if im:
            i, v, x, r = N('ShaderNodeTexImage'), N('ShaderNodeUVMap'), N('ShaderNodeMixShader'), N('ShaderNodeBsdfTransparent'); i.image = im; v.uv_map = 'UVMap'
            L(v.outputs[0], i.inputs[0]); L(i.outputs['Alpha'], x.inputs[0]); L(r.outputs[0], x.inputs[1]); L(d.outputs[0], x.inputs[2]); end = x.outputs[0]
    L(end, o.inputs['Surface'])


u.pixels_per_metre = a.px; u.missing_strength = 'ZERO'
if sc.rbr_scene_settings.driveline: u.centreline = sc.rbr_scene_settings.driveline
# strength on vertices, averaged from the faces, so that the edge has no steps
s = np.zeros(len(me.polygons), 'float32'); me.attributes['dist_m'].data.foreach_get('value', s); vi = np.zeros(len(me.loops), 'int32'); me.loops.foreach_get('vertex_index', vi)
near = np.array([bool(n and n.geom_block_type == 'NEAR') for n in map(node, me.materials)]); mi = np.zeros(len(s), 'int32'); me.polygons.foreach_get('material_index', mi); far = ~near[mi]
if not near.any(): sys.exit('the ground has no NEAR material: nothing to bake')
if far.any() and s[far].min() < a.zero: k = float(s[far].min())/a.zero; a.zero *= k; a.full *= k; print(f'NEAR ground ends {a.zero:.1f} m from the driven area: full strength to {a.full:.1f} m, none from {a.zero:.1f} m')
if a.zero <= 0: sys.exit('ground without a NEAR material touches the driven area: correct the blocks in surface.npz')
d = np.bincount(vi, np.repeat(s, 3), len(me.vertices))/np.maximum(np.bincount(vi, minlength=len(me.vertices)), 1)
w = np.clip((a.zero-d)/(a.zero-a.full), 0, 1).astype('float32'); w[vi[np.repeat(far, 3)]] = 0; me.attributes.new(u.strength_attribute, 'FLOAT', 'POINT').data.foreach_set('value', w)
# the add-on bakes every NEAR material; only the ground needs a map
own = set(me.materials); other = [n for m in bpy.data.materials if m not in own for n in [node(m)] if n and n.mesh_type == 'GEOM_BLOCK' and n.geom_block_type == 'NEAR']
for n in other: n.geom_block_type = 'ANY'
for m in bpy.data.materials:
    if node(m): cycles_output(m, m in own)
quiet = lambda o: o.type == 'MESH' and (o.data.rbr_mesh_settings.mesh_type in ('STATIC_SHAPE_COLLISION', 'FENCE') or o.name.startswith(('col_', *a.skip)) or any(n and n.mesh_type == 'SUPER_BOWL' for n in map(node, o.data.materials)))
was = [(o, o.hide_render) for o in bpy.data.objects if quiet(o)]
for o, _ in was: o.hide_render = True
world = sc.world; sky = bpy.data.worlds.new('bake_sky'); sky.use_nodes = True; t = sky.node_tree.nodes; t.clear(); b, w = t.new('ShaderNodeBackground'), t.new('ShaderNodeOutputWorld')
b.inputs[0].default_value = (1, 1, 1, 1); sky.node_tree.links.new(b.outputs[0], w.inputs[0]); sc.world = sky; engine = sc.render.engine; sc.render.engine = 'CYCLES'
c = sc.cycles; c.samples = a.samples; c.transparent_max_bounces = 64; c.max_bounces = 0; c.use_adaptive_sampling = False
for k in ('unwrap_shadow_uvs', 'create_shadow_images', 'add_shadow_readback', 'wire_shadow_materials', 'prepare_for_shadow_texture_bake'):
    if (r := getattr(bpy.ops.rbr, k)()) != {'FINISHED'}: sys.exit(f'shadow step {k}: {r}')
# "Blend" would move the vertex brightness into the map; in the Blender preview mapped ground then came out darker than its
# neighbour (85 against 103 of 255, measured; probably the clamp of vertex colour x scattering; the game itself is unverified).
# "Multiply" keeps the vertex colour, and a map of 1 changes nothing.
for m in own:
    if (n := node(m)) and n.geom_block_type == 'NEAR': n.shadow_mode = 'MULTIPLY'
print(f'atlas {u.atlas_size}, {a.px:g} px/m, {a.samples} samples, device {c.device}')
def bake(samples):
    c.samples = samples; r = bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'COLOR'}, margin=u.bake_margin, use_selected_to_active=False); out = {}
    if r != {'FINISHED'}: sys.exit(f'bake: {r}')
    for im in bpy.data.images:
        if im.is_dirty and im.name.startswith('RBR Shadow'): p = np.empty(len(im.pixels), 'float32'); im.pixels.foreach_get(p); out[im.name] = p.reshape(-1, 4)
    return out


objects = [(o, o.hide_render) for o in bpy.data.objects if o.type in ('MESH', 'CURVE') and o is not ob]
for o, _ in objects: o.hide_render = True
bare = bake(8)   # the ground alone: the map keeps only what the objects take away, because the light by slope is already in the vertex colours
for f in flip: f.inputs[1].default_value, f.inputs[2].default_value = 1, 0
fade = bake(8)
for f in flip: f.inputs[1].default_value, f.inputs[2].default_value = 0, 1
for o, h in objects: o.hide_render = h
full = bake(a.samples)
for o, h in was: o.hide_render = h
for n in other: n.geom_block_type = 'NEAR'
sc.world = world; bpy.data.worlds.remove(sky); sc.render.engine = engine; found = 0
for name, p in full.items():
    im = bpy.data.images[name]; m = bare[name][:, :3].max(1) > 0
    if not m.any(): sys.exit(f'{name}: the bake is empty')
    b = bare[name][:, :3].max(1); g = np.maximum(b, .05); k = np.clip(fade[name][:, :3].max(1)/g, 0, 1); o = np.where(b > .05, np.clip(p[:, :3].max(1)/g, 0, 1), 1)
    v = 1-k*(1-a.bounce)*(1-o); v[~m] = 1; p[:, :3] = v[:, None]; v = v[m]
    im.pixels.foreach_set(p.ravel()); im.pack(); found += 1; print(name, tuple(im.size), 'brightness p1/p50/p99', np.percentile(v, [1, 50, 99]).round(3), f'| darkened by objects: {(v < .95).mean():.1%} of the map')
if not found: sys.exit('no baked shadow image')
bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_mainfile(compress=True); print(f'shadows saved in {bpy.data.filepath}, {time.time()-t0:.0f} s')
