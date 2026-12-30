"""Bakes soft sky shadows onto the ground of model/stage.blend and saves them in it. Always the LAST step before the export: rbr_scene.py builds the scene from zero and drops them.
Usage: Blender -b model/stage.blend --python-exit-code 1 --python scripts/rbr_shadows.py -- [--px 4] [--samples 64] [--full 15] [--zero 35] [--bounce .3] [--kerb .5] [--kerb-width .6] [--wall 0] [--tuft-min .3] [--skip PREFIX ...]
--px: pixels per metre; try 1 with --samples 8 first. --full, --zero: metres from the driven area where the shadow is at full strength and gone;
only NEAR ground has a map, so both shrink when the NEAR zone ends earlier.
--bounce: light added back for walls and ground, which the bake ignores (0 = black under roofs; .3 eyeballed on one site). --kerb: darkness of the band on the road at the foot of a kerb (0 = none), --kerb-width: its width in metres; a kerb below 4 cm gives a weaker band (all eyeballed on one site).
--wall: darkness of the band on the ground at the foot of walls, fence bases, steps and other upright solid faces (0 = none, the default; .55 fits the reference stage, eyeballed, not seen in the game). Width .6 to 1.2 m by height, full from 40 cm; mesh and bars (texture with alpha) and movable objects get none.
--skip: objects that cast no shadow, by name prefix (flat decals). Grass tufts never cast one: it is only noise.
Tufts have no shadow map, so each one takes the shade of the ground at its foot into its vertex colour, never below --tuft-min (.3, eyeballed; 1 = leave them bright)."""
import argparse, os, shutil, sys, tempfile, time
import bpy, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rbr_scene_lib import COLOR
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

ap = argparse.ArgumentParser(prog='rbr_shadows.py')
for n, t, d in (('px', float, 4.), ('samples', int, 64), ('full', float, 15.), ('zero', float, 35.), ('bounce', float, .3), ('kerb', float, .5), ('kerb-width', float, .6), ('wall', float, 0.), ('tuft-min', float, .3)): ap.add_argument('--'+n, type=t, default=d)
ap.add_argument('--skip', nargs='*', default=[]); a = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
sc = bpy.context.scene; ob = bpy.data.objects.get('ground'); t0 = time.time()
if not hasattr(sc, 'rbr_shadow_bake'): sys.exit('RBR Track Exporter is not enabled in this Blender (install 1.0.0-rc.8; do not run with --factory-startup)')
if not ob or 'dist_m' not in ob.data.attributes: sys.exit('no object "ground" from rbr_scene.py: open model/stage.blend')
if any(i.name.startswith('RBR Shadow') for i in bpy.data.images): sys.exit('this scene already has baked shadows: run rbr_scene.py again first')
if not 0 <= a.full < a.zero or min(a.px, a.samples) <= 0 or not 0 <= a.bounce < 1 or not 0 <= a.kerb <= 1 or not 0 <= a.wall <= 1 or a.kerb_width <= 0 or not 0 <= a.tuft_min <= 1: sys.exit('need 0 <= full < zero, px, samples and kerb-width above 0, bounce from 0 to below 1, kerb, wall and tuft-min from 0 to 1')
me, u = ob.data, sc.rbr_shadow_bake; node = lambda m: next((n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeRBR'), None) if m and m.node_tree else None

KERB_FULL, MAP_PX, TILE = .04, .1, 300.   # m: height of a kerb that gives the full band; pixel and tile of the band map
flip, band, look = [], [], []


def kerb_foot(V, F, side):
    """Points every MAP_PX along the foot of the kerbs, the horizontal direction to the road, and strength from the kerb height, smoothed over about 1 m so that the band does not flicker."""
    T = F[side]; e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1); top = np.concatenate([T[:, 2], T[:, 0], T[:, 1]])
    n = np.cross(V[T[:, 1]]-V[T[:, 0]], V[T[:, 2]]-V[T[:, 0]])[:, :2]; n = np.tile(n/np.maximum(np.hypot(*n.T), 1e-9)[:, None], (3, 1))
    _, i, c = np.unique(e, axis=0, return_inverse=True, return_counts=True); a, b = V[e[:, 0]], V[e[:, 1]]; d = b-a; l = np.hypot(d[:, 0], d[:, 1])
    t = ((V[top]-a)[:, :2]*d[:, :2]).sum(1)/np.maximum(l, 1e-9)**2; h = V[top][:, 2]-a[:, 2]-t*d[:, 2]   # the foot is the outer edge of the side strip with the third corner above it
    k = np.flatnonzero((c[i.ravel()] == 1) & (l > .02) & (h > .005)); m = np.ceil(l[k]/MAP_PX).astype(int)
    if not len(k): return np.zeros((0, 2)), np.zeros((0, 2)), np.zeros(0)
    j = np.repeat(k, m); f = (np.arange(len(j))-np.repeat(np.cumsum(m)-m, m)+.5)/np.repeat(m, m); P = a[j, :2]+d[j, :2]*f[:, None]; N = n[j]; s = np.clip(h[j]/KERB_FULL, 0, 1); tree = KDTree(len(P))
    for q, (x, y) in enumerate(P): tree.insert((x, y, 0), q)
    tree.balance(); out = np.empty(len(P))
    for q, (x, y) in enumerate(P):
        z = [(i, r) for _, i, r in tree.find_range((x, y, 0), 2)]; i = np.array([i for i, _ in z]); w = np.exp(-.5*np.array([r for _, r in z])**2)*(N[i]@N[q] > .7); out[q] = (w*s[i]).sum()/w.sum()
    return P, N, out


def wall_foot(V, F, objects):
    """Points every MAP_PX along the foot of upright solid faces that stand on the ground, their direction outwards, strength and width from the height."""
    G = BVHTree.FromPolygons(V.tolist(), F.tolist()); clear = {}; P, N, S, B = [], [], [], []
    def opaque(m):
        if m and m not in clear:
            n = node(m); t = n and next((i for i in n.inputs if i.name in ('Texture', 'Texture 1') and i.is_linked), None); q = t and t.links[0].from_node; q = q and getattr(q, 'node_tree', None); im = q and next((x.image for x in q.nodes if getattr(x, 'image', None)), None)
            v = np.ones(4, 'float32')
            if im and len(im.pixels): v = np.empty(len(im.pixels), 'float32'); im.pixels.foreach_get(v)
            clear[m] = im is None or im.channels < 4 or v[3::4].min() > .5
        return not m or clear[m]
    for o in objects:
        W = np.array([o.matrix_world @ v.co for v in o.data.vertices]); ms = o.data.materials; faces = []
        for f in o.data.polygons:
            q = W[list(f.vertices)]; n = sum(np.cross(q[i]-q[0], q[i+1]-q[0]) for i in range(1, len(q)-1)); l = np.linalg.norm(n)
            if l < 1e-6 or abs(n[2]) > .05*l or not opaque(ms[f.material_index] if ms else None): continue
            t = np.array((-n[1], n[0]))/np.hypot(*n[:2]); u_ = q[:, :2]@t; low = q[u_.argmin(), :2]; faces.append((low, low+t*np.ptp(u_), n[:2]/np.hypot(*n[:2]), q[:, 2].min(), q[:, 2].max()))
        if not faces: continue
        tree = KDTree(len(faces))   # a wall cut into strips by height counts with its full height
        for i, (a_, b_, *_) in enumerate(faces): tree.insert((*(a_+b_)/2, 0), i)
        tree.balance()
        for a_, b_, n, z0, _ in faces:
            c = (a_+b_)/2; h = G.ray_cast(Vector((*c, z0+2)), Vector((0, 0, -1)), 10)[0]; l = np.hypot(*(b_-a_))
            if not h or z0-h.z > .15 or l < .02: continue
            H = min(max(faces[i][4] for _, i, _ in tree.find_range((*c, 0), .1))-h.z, 2*l)   # a narrow post casts less than its height says
            if H < .15: continue
            m = int(np.ceil(l/MAP_PX)); P.append(a_+(b_-a_)*((np.arange(m)+.5)/m)[:, None]); N.append(np.tile(n, (m, 1))); S.append(np.full(m, min(H/.4, 1))); B.append(np.full(m, np.clip(.4+.5*H, .6, 1.2)))
    return [np.concatenate(x) for x in (P, N, S, B)] if P else [np.zeros((0, 2)), np.zeros((0, 2)), np.zeros(0), np.zeros(0)]


def band_maps(P, N, s, width):
    """The band seen from above, in tiles: (corner, size in m, rows from south to north). Drawn from the kerb line and not from triangle corners: road triangles are metres long, so corner values gave wedges and gaps."""
    tree = KDTree(len(P)); w = int(np.ceil(width.max()/MAP_PX))+1; o = np.stack(np.meshgrid(*[np.arange(-w, w+1)]*2), -1).reshape(-1, 2)
    for q, (x, y) in enumerate(P): tree.insert((x, y, 0), q)
    tree.balance(); tile = np.floor(P/TILE).astype(int)
    for t in np.unique(tile, axis=0):
        p = P[(tile == t).all(1)]; r = p.min(0)-(w+2)*MAP_PX; W, H = np.ceil((p.max(0)-r)/MAP_PX).astype(int)+w+2; M = np.zeros((H, W), 'float32')
        cell = np.unique(np.floor((p-r)/MAP_PX).astype(int), axis=0); use = np.zeros((H, W), bool)
        for i, j in o: use[cell[:, 1]+j, cell[:, 0]+i] = True
        for y, x in np.argwhere(use):
            X = r+(np.array((x, y))+.5)*MAP_PX; _, i, d = tree.find((*X, 0))
            if d < width[i] and (X-P[i])@N[i] > -.15: M[y, x] = s[i]*.5*(1+np.cos(np.pi*d/width[i]))   # 15 cm behind the foot only feeds the filtering; the kerb itself is masked out
        yield r, np.array((W, H))*MAP_PX, M


def cycles_output(m, ground):
    """Cycles cannot read the RBR shader. Ground: white, so that the map holds only the shadow; others: grey, cut out by the texture alpha."""
    nt, s = m.node_tree, node(m); N, L = nt.nodes.new, nt.links.new
    for o in nt.nodes:
        if o.bl_idname == 'ShaderNodeOutputMaterial': o.target = 'EEVEE'
    o, d = N('ShaderNodeOutputMaterial'), N('ShaderNodeBsdfDiffuse'); o.target = 'CYCLES'; d.inputs['Color'].default_value = (.2, .2, .2, 1); end = d.outputs[0]
    if ground:   # 0 * strength ^ 2.2 + 1 = white; the bake of the strength itself flips the two numbers (the map is sRGB, hence the power)
        c, p, f = N('ShaderNodeAttribute'), N('ShaderNodeMath'), N('ShaderNodeMath'); c.attribute_name = u.strength_attribute; p.operation = 'POWER'; p.inputs[1].default_value = 2.2
        f.operation = 'MULTIPLY_ADD'; f.inputs[1].default_value, f.inputs[2].default_value = 0, 1; flip.append(f); L(c.outputs['Fac'], p.inputs[0]); L(p.outputs[0], f.inputs[0])
        def M(op, x, y, clamp=False):
            n = N('ShaderNodeMath'); n.operation = op; n.use_clamp = clamp
            for i, v in enumerate((x, y)):
                if isinstance(v, (int, float)): n.inputs[i].default_value = v
                else: L(v, n.inputs[i])
            return n.outputs[0]
        e, g, x, v, q = N('ShaderNodeAttribute'), N('ShaderNodeMath'), N('ShaderNodeTexCoord'), N('ShaderNodeVectorMath'), N('ShaderNodeTexImage'); e.attribute_name = 'kerb_low'; v.operation = 'MULTIPLY_ADD'; q.extension = 'CLIP'; look.append((v, q))
        L(x.outputs['Object'], v.inputs[0]); L(v.outputs[0], q.inputs[0]); g.operation = 'MULTIPLY_ADD'; g.inputs[1].default_value = 0; band.append(g)
        L(M('POWER', M('MULTIPLY', q.outputs['Color'], e.outputs['Fac']), 2.2), g.inputs[0]); L(f.outputs[0], g.inputs[2]); L(g.outputs[0], d.inputs['Color'])   # on only for its own bake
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
V = np.zeros(len(me.vertices)*3); me.vertices.foreach_get('co', V); side = np.zeros(len(s), 'int32')
if 'kerb' in me.attributes: me.attributes['kerb'].data.foreach_get('value', side)
quiet = lambda o: o.type == 'MESH' and (o.data.rbr_mesh_settings.mesh_type in ('STATIC_SHAPE_COLLISION', 'FENCE') or o.name.startswith(('col_', 'tufts_', *a.skip)) or any(n and n.mesh_type == 'SUPER_BOWL' for n in map(node, o.data.materials)))
low = side == 0; side = (side == 1) & (s < a.zero); bands = []
if a.kerb > 0 and side.any(): f = kerb_foot(V.reshape(-1, 3), vi.reshape(-1, 3), side); bands.append(('kerb', a.kerb, *f, np.full(len(f[0]), a.kerb_width)))
if a.wall > 0:
    bpy.context.view_layer.update(); f = wall_foot(V.reshape(-1, 3), vi.reshape(-1, 3)[s < a.zero], [o for o in sc.objects if o.type == 'MESH' and o is not ob and not o.hide_render and not quiet(o) and o.data.rbr_mesh_settings.mesh_type != 'INTERACTIVE_OBJECT']); bands.append(('wall', a.wall, *f))
bands = [b for b in bands if len(b[2])]
if bands: me.attributes.new('kerb_low', 'FLOAT', 'FACE').data.foreach_set('value', low.astype('float32'))
for b in bands: print(f'{b[0]} band: {len(b[2])*MAP_PX:.0f} m of {b[0]} foot, mean strength {b[4].mean():.2f}')
# the add-on bakes every NEAR material; only the ground needs a map
own = set(me.materials); other = [n for m in bpy.data.materials if m not in own for n in [node(m)] if n and n.mesh_type == 'GEOM_BLOCK' and n.geom_block_type == 'NEAR']
for n in other: n.geom_block_type = 'ANY'
for m in bpy.data.materials:
    if node(m): cycles_output(m, m in own)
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
if bands:
    for f, g in zip(flip, band): f.inputs[1].default_value = 0; g.inputs[1].default_value = 1
    foot = {}; tmp = tempfile.mkdtemp()
    for kind, dark, *line in bands:
        for r, size, M in band_maps(*line):   # one bake per tile, so that a long stage does not need one huge picture
            M *= dark
            im = bpy.data.images.new('kerb_band', M.shape[1], M.shape[0], float_buffer=True, is_data=True); im.pixels.foreach_set(np.repeat(M.ravel(), 4))
            im.file_format = 'OPEN_EXR'; im.filepath_raw = os.path.join(tmp, f'{kind}_{r[0]:.0f}_{r[1]:.0f}.exr'); im.save(); im.source = 'FILE'   # the Cycles bake reads a picture that is only in memory as black (Blender 5.3.1, measured)
            for v, q in look: q.image = im; v.inputs[1].default_value, v.inputs[2].default_value = (*1/size, 0), (*-r/size, 0)
            for n, p in bake(8).items(): foot[n] = np.maximum(foot[n], p) if n in foot else p
            bpy.data.images.remove(im)
    shutil.rmtree(tmp)
    if max(p[:, :3].max() for p in foot.values()) == 0: sys.exit('the band did not reach the map')
for f, g in zip(flip, band): f.inputs[1].default_value, f.inputs[2].default_value, g.inputs[1].default_value = 0, 1, 0
for o, h in objects: o.hide_render = h
full = bake(a.samples)
for o, h in was: o.hide_render = h
for n in other: n.geom_block_type = 'NEAR'
sc.world = world; bpy.data.worlds.remove(sky); sc.render.engine = engine; found = 0
for name, p in full.items():
    im = bpy.data.images[name]; m = bare[name][:, :3].max(1) > 0
    if not m.any(): sys.exit(f'{name}: the bake is empty')
    b = bare[name][:, :3].max(1); g = np.maximum(b, .05); k = np.clip(fade[name][:, :3].max(1)/g, 0, 1); o = np.where(b > .05, np.clip(p[:, :3].max(1)/g, 0, 1), 1)
    v = 1-k*(1-a.bounce)*(1-o)
    if bands: v *= 1-k*np.clip(foot[name][:, :3].max(1)/g, 0, 1)   # after the division, which cancels what the ground does to itself
    v[~m] = 1; p[:, :3] = v[:, None]; v = v[m]
    im.pixels.foreach_set(p.ravel()); im.pack(); found += 1; print(name, tuple(im.size), 'brightness p1/p50/p99', np.percentile(v, [1, 50, 99]).round(3), f'| darkened by objects: {(v < .95).mean():.1%} of the map')
if not found: sys.exit('no baked shadow image')


def shade_tufts(tufts):
    """Multiplies the vertex colour of every tuft (4 vertices, foot first) by the shadow of the ground under the middle of its foot."""
    G = V.reshape(-1, 3); T = vi.reshape(-1, 3); tree = BVHTree.FromPolygons(G.tolist(), T.tolist()); uv = np.zeros(len(me.loops)*2, 'float32'); me.uv_layers[u.uv_map].data.foreach_get('uv', uv); uv = uv.reshape(-1, 3, 2)
    w = np.zeros(len(me.vertices), 'float32'); me.attributes[u.strength_attribute].data.foreach_get('value', w); maps = [full[n][:, 0].reshape(bpy.data.images[n].size[::-1]) for n in full]; out, lost = [], 0
    for o in tufts:
        q = np.zeros(len(o.data.vertices)*3); o.data.vertices.foreach_get('co', q); q = q.reshape(-1, 3)
        if len(q) % 4: sys.exit(f'{o.name}: a tuft must have 4 vertices, foot first, as rbr_scatter.py writes them')
        q = q.reshape(-1, 4, 3)[:, :2].mean(1)+np.array(o.matrix_world.translation); hit = [tree.ray_cast(Vector((x, y, z+.5)), Vector((0, 0, -1)), 2)[2] for x, y, z in q]
        ok = np.array([h is not None for h in hit]); lost += (~ok).sum(); f = np.array([h or 0 for h in hit]); A, B, C = np.moveaxis(G[T[f]][..., :2], 1, 0); d = q[:, :2]-A; b, c = B-A, C-A
        det = b[:, 0]*c[:, 1]-c[:, 0]*b[:, 1]; det[det == 0] = 1; s = (d[:, 0]*c[:, 1]-c[:, 0]*d[:, 1])/det; t = (b[:, 0]*d[:, 1]-d[:, 0]*b[:, 1])/det; k = np.stack([1-s-t, s, t], 1)
        p = (uv[f]*k[..., None]).sum(1); dark = np.mean([1-m[tuple(np.clip((p[:, ::-1]*m.shape).astype(int), 0, np.array(m.shape)-1).T)] for m in maps], 0)
        g = np.where(ok, np.clip(1-dark*(w[T[f]]*k).sum(1), a.tuft_min, 1), 1); out.append(g)   # strength 0 = ground without a map
        i = np.zeros(len(o.data.loops), 'int32'); o.data.loops.foreach_get('vertex_index', i); x = o.data.color_attributes[COLOR].data; y = np.zeros(len(x)*4, 'float32'); x.foreach_get('color', y); y = y.reshape(-1, 4); y[:, :3] *= g[i//4][:, None]; x.foreach_set('color', y.ravel())
    out = np.concatenate(out); print(f'tufts: {len(out)}, brightness p1/p50/p99', np.percentile(out, [1, 50, 99]).round(3), f'| {(out < .95).mean():.1%} darkened by the ground under them')
    if lost: print(f'WARNING: {lost} tufts have no ground under them and stay as they are')


if tufts := [o for o in sc.objects if o.type == 'MESH' and o.name.startswith('tufts_')]: shade_tufts(tufts)
if bands: me.attributes.remove(me.attributes['kerb_low'])
bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_mainfile(compress=True); print(f'shadows saved in {bpy.data.filepath}, {time.time()-t0:.0f} s')
