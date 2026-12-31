"""Blender helpers for RBR scenes: materials, meshes, collisions, interactive objects, fences, driveline, brake wall, start clock, weather.
Usage: import only, inside Blender 5.3 with RBR Track Exporter 1.0.0-rc.8 enabled: sys.path.insert(0, SCRIPTS_FOLDER); import rbr_scene_lib as lib
rbr_scene.py uses it, and tools/scene_extra.py of a project gets it as `lib`. Units: metres, Z up. Numbers marked "one site" worked in one finished stage only."""
import os, sys
import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import interpolate_bezier
import rbr_brake_wall
from rbr_config import AGES, fallbacks
try:
    from bl_ext.rbr.rbr_track_exporter.shaders.texture import setup_texture_node_tree
    from bl_ext.rbr.rbr_track_exporter.types import MaterialId
except ImportError: sys.exit('RBR Track Exporter is not enabled in this Blender (install 1.0.0-rc.8; do not run with --factory-startup)')

COLOR = 'Color'   # vertex colour attribute of every mesh; its alpha blends Texture 2
MAX_WHITE = 1/1.2   # brighter vertex colour x texture burns out in game (one site)
RAMP = lambda n: .74+.26*np.clip(n[:, 2], 0, 1)-.3*np.clip(-n[:, 2], 0, 1)-.07*n[:, 1]*(1-abs(n[:, 2]))   # the RBR shader adds no light: sky from above, north side darker; eyeballed
WEATHER = dict(sky='HEAVY_CLOUD', cloud_name='OVERCAST', auto_balance=False, light_direction=(.583690, -.469298, .662620), sun_intensity=85, extinction=.15, mie_multiplier=.005, turbidity=.234,   # one site: overcast day,
    use_fog=True, fog_color=(.91, .9, .92), skybox_saturation=0, fog_start=-500, fog_end=10000, superbowl_scale=1., superbowl_fog_start=-500, superbowl_fog_end=10000, inscattering=.111,   # sun 41.5 deg up so that the
    rayleigh_multiplier=.233, terrain_reflectance_color=(.884335, .916378, .982206), terrain_reflectance_multiplier=.119, specular_alpha=.2, car_shadow_alpha=.2,   # game leaves the car's headlights off
    car_ambient_lighting=1.2, car_diffuse_lighting=1., character_lighting=.7)
_trees, _images = {}, {}


# --- scene
def new_scene(name, tint_set='OVERCAST', weather=None):
    """Empty scene with one dry weather. weather: dict that overrides WEATHER."""
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True); _trees.clear(); _images.clear()
    sc = bpy.context.scene; r = sc.rbr_scene_settings; tints = ('MORNING', 'NOON', 'EVENING', 'OVERCAST')
    if tint_set not in tints: sys.exit(f'tint set {tint_set}: use one of {tints}')
    setattr(r, 'tint_set_'+tint_set.lower(), True); r.active_tint_set = tint_set
    for t in tints: setattr(r, 'tint_set_'+t.lower(), t == tint_set)
    r.surface_type_dry = True; r.surface_type_damp = r.surface_type_wet = False; r.track_name = name
    sc.world = bpy.data.worlds.new('weather'); r.get_active_weathers().add().world = sc.world; r.active_world_weather = 0; r.update_world_context(bpy.context)
    w = sc.world.rbr_world_settings; raw = w.bl_system_properties_get()
    for k, v in {**WEATHER, **(weather or {})}.items():
        setattr(w, k, v)
        if k.endswith('fog_start') and v < 0: raw[k] = float(v)   # the add-on clamps at 0, the game accepts negative values (one site)
    return sc


def collection(name):
    c = bpy.data.collections.get(name)
    if not c: c = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c)
    return c


def add_object(name, data, at=(0, 0, 0), rot=0., scale=1., coll=None):
    o = bpy.data.objects.new(name, data); o.location = tuple(map(float, at[:3])); o.rotation_euler.z = float(rot); o.scale = (float(scale),)*3
    if not np.isfinite([*o.location, *o.rotation_euler, *o.scale]).all(): sys.exit(f'{name}: position, rotation or scale is not a number')
    (collection(coll) if coll else bpy.context.scene.collection).objects.link(o); return o


# --- materials
def image(path):
    path = os.path.abspath(path)
    if path not in _images:
        if not os.path.isfile(path): sys.exit(f'texture not found: {path}')
        _images[path] = im = bpy.data.images.load(path)
        if any(s & (s-1) for s in im.size): print(f'WARNING {path}: sides {tuple(im.size)} are not powers of two')
    return _images[path]


def plain_image(name, rgb):
    """32 x 32 image of one sRGB colour, packed in the .blend: stands in until a real texture exists."""
    if name not in _images: _images[name] = im = bpy.data.images.new(name, 32, 32); im.pixels.foreach_set(np.tile(np.float32([*rgb, 1]), 1024)); im.pack()
    return _images[name]


def physical_id(name):
    if name not in MaterialId.__members__: sys.exit(f'unknown physical material {name}; names are in MaterialId of the exporter, for example {", ".join(list(MaterialId.__members__)[:4])}')
    return MaterialId[name].value




def texture_tree(im, physical, alpha, road=False):
    """One texture node tree per (image, physical material, road): the physics sit in the tree, so a shared tree would share them.
    road: "Road Surface" of the exporter. Without it only the New maps count. It wants an image for every age: here the same one."""
    k = im.name, physical, alpha, road
    if k not in _trees: _trees[k] = setup_texture_node_tree(bpy.context, f'{im.name}.{physical}', road, mip_levels=0, texture_format='DXT5' if alpha else 'DXT1', images={('dry', age): im for age in (AGES if road else AGES[:1])})
    return _trees[k]


SWAY = ('sway_amplitude', 'Amplitude'), ('sway_frequency', 'Frequency'), ('sway_phase', 'Phase Offset')


def grip_name(im): return os.path.splitext(os.path.basename(im.filepath))[0]


def paint_grip(i, im, maps):
    """16 x 16 grip regions of rbr_grip.py on the node tree of one image; before auto_wetness.sync(), which derives damp and wet from dry."""
    i.material_maps.clear()
    for r in maps.get(grip_name(im), ()):
        q = i.material_maps.add(); q._init(); q.position_1, q.position_2, q.repeat_x, q.repeat_y = r['box'][:2], r['box'][2:], r['repeat_x'], r['repeat_y']
        for k, age in enumerate(AGES):
            for row, names in zip(q.maps[k].rows, r[age]):   # row 0 = lowest V
                for cell, n in zip(row.cols, names): cell.material_id = physical_id(n)


def material(name, tex, tex2=None, type='GEOM_BLOCK', block='ANY', collision=False, physical='TARMAC_FINE_CLEAN_DRY', alpha=False, invisible=False, sway=False, grip={}, wear=None, clamp=False):
    """RBR Shader material. tex, tex2: Blender images. type: GEOM_BLOCK (block NEAR|ANY|FAR), OBJECT_BLOCK (NEAR|FAR|BOTH), INTERACTIVE_OBJECT_VISUAL, SUPER_BOWL...
    collision: drivable surface (NEAR Geom Block only). physical: fallback for the whole texture. grip: content of model/grip.json, 16 x 16 maps by texture name. wear: "grip_wear" of stage.json, the fallback per age.
    sway: OBJECT_BLOCK only; reads the attributes SWAY, which mesh() writes on every mesh with such a material (a missing one is an export error).
    clamp: "V Clamp" of the texture, for plant pictures: without it small mips mix the top row with the bottom row and draw streaks in the air. Not on a texture that repeats upwards."""
    if collision and (type, block) != ('GEOM_BLOCK', 'NEAR'): sys.exit(f'material {name}: a drivable collision needs GEOM_BLOCK and NEAR')
    m = bpy.data.materials.new(name); m.use_nodes = True; m.use_backface_culling = False; nt = m.node_tree; nt.nodes.clear(); N, L = nt.nodes.new, nt.links.new
    s = N('ShaderNodeRBR'); s.mesh_type = type; c = N('ShaderNodeAttribute'); c.attribute_name = COLOR; out = N('ShaderNodeOutputMaterial')
    if type == 'GEOM_BLOCK': s.geom_block_type = block; s.is_geom_block_collision = collision; s.is_geom_block_invisible = invisible
    elif type == 'OBJECT_BLOCK': s.object_block_type = block
    for im, sockets, uv_name in ((tex, ('Texture 1', 'Texture'), 'UVMap'), (tex2, ('Texture 2',), 'UV2')):
        if not im: continue
        to = next((s.inputs[x] for x in sockets if x in s.inputs), None)
        if not to: sys.exit(f'material {name}: {type} has no input {sockets[0]}')
        q, uv = N('ShaderNodeRBRTexture'), N('ShaderNodeUVMap'); uv.uv_map = uv_name; road = collision and grip_name(im) in grip; q.node_tree = texture_tree(im, physical, alpha, road); i = q.get_internal()
        i.auto_wetness.set_all(True); paint_grip(i, im, grip if road else {})
        for age, n in fallbacks(physical, grip_name(im), wear).items(): getattr(i.fallback_materials, 'dry_'+age).material_id = physical_id(n)
        i.auto_wetness.sync(); q.inputs['V Clamp'].default_value = clamp; L(uv.outputs[0], q.inputs['UV']); L(q.outputs[0], to)
    if 'Color' in s.inputs: L(c.outputs['Color'], s.inputs['Color'])
    if tex2: L(c.outputs['Alpha'], s.inputs['Blend'])
    if sway:
        if type != 'OBJECT_BLOCK': sys.exit(f'material {name}: only OBJECT_BLOCK can sway')
        for k, v in SWAY: q = N('ShaderNodeAttribute'); q.attribute_name = k; L(q.outputs['Fac'], s.inputs[v])
    L(s.outputs['Surface'], out.inputs['Surface']); return m


def shader(m): return next((n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeRBR'), None) if m and m.node_tree else None


# --- meshes
def drop_far():
    """Takes the faces that the game shows only from a distance (Object Block FAR) out of all meshes. For checks only: never save the scene after it."""
    import bmesh
    for me in bpy.data.meshes:
        far = {i for i, m in enumerate(me.materials) for s in [shader(m)] if s and s.mesh_type == 'OBJECT_BLOCK' and s.object_block_type == 'FAR'}
        if not far: continue
        b = bmesh.new(); b.from_mesh(me); bmesh.ops.delete(b, geom=[f for f in b.faces if f.material_index in far], context='FACES'); b.to_mesh(me); b.free()


def normals(V, F):
    T = np.asarray(V, float)[F]; n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); return n/np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]


def box_uv(V, F, tile=4.):
    """Planar UVs for faces without any: top view on flat faces, along the wall on steep ones. One texture repeat = tile metres."""
    T, n = np.asarray(V, float)[F], normals(V, F); wall = abs(n[:, 2]) < .7; h = np.c_[-n[:, 1], n[:, 0]]; h /= np.maximum(np.linalg.norm(h, axis=1), 1e-9)[:, None]
    uv = np.stack([np.where(wall[:, None], (T[..., :2]*h[:, None]).sum(-1), T[..., 0]), np.where(wall[:, None], T[..., 2], T[..., 1])], -1)/tile; return uv-np.floor(uv.mean(1))[:, None]


def mesh(name, V, F, materials, mat=None, uv=None, uv2=None, color=None, sway=None):
    """Triangle mesh. mat (m), uv and uv2 (m,3,2), color (m,3,3 or 4). No uv: planar; no color: simple light from the normals. sway (n,3): amplitude, frequency, phase per vertex."""
    V, F = np.asarray(V, float), np.asarray(F, int)
    if not np.isfinite(V).all(): sys.exit(f'{name}: a vertex is not a number')
    if len(F) and (F.min() < 0 or F.max() >= len(V)): sys.exit(f'{name}: a face points to a missing vertex')
    me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], F.tolist())
    for x in materials: me.materials.append(x)
    if mat is not None: me.polygons.foreach_set('material_index', np.asarray(mat, 'int32'))
    if color is None: color = np.repeat(np.minimum(RAMP(normals(V, F)), MAX_WHITE)[:, None], 9, 1).reshape(-1, 3, 3)
    color = np.asarray(color, 'float32'); color = color if color.shape[-1] == 4 else np.concatenate([color, np.ones((*color.shape[:2], 1), 'float32')], -1)
    for n, u in (('UVMap', box_uv(V, F) if uv is None else uv), ('UV2', uv2)):
        if u is not None: me.uv_layers.new(name=n).data.foreach_set('uv', np.asarray(u, 'float32').ravel())
    me.color_attributes.new(COLOR, 'FLOAT_COLOR', 'CORNER').data.foreach_set('color', color.ravel())
    if any(x.bl_idname == 'ShaderNodeAttribute' and x.attribute_name == SWAY[0][0] for m in materials if m and m.node_tree for x in m.node_tree.nodes):
        w = np.zeros((len(V), 3), 'float32') if sway is None else np.asarray(sway, 'float32')
        for i, (k, _) in enumerate(SWAY): me.attributes.new(k, 'FLOAT', 'POINT').data.foreach_set('value', w[:, i].copy())
    return me


def prism(name, bottom, top):
    """Closed convex solid between two rings of equal length, counter-clockwise from above."""
    n = len(bottom); q = bpy.data.meshes.new(name); q.from_pydata([tuple(map(float, p)) for p in (*bottom, *top)], [], [tuple(range(n))[::-1], tuple(range(n, 2*n))]+[(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)]); return q


def rect(l, w, z): return [(-l/2, -w/2, z), (l/2, -w/2, z), (l/2, w/2, z), (-l/2, w/2, z)]
def ring(r, z, n=8): return [(r*np.cos(2*np.pi*i/n), r*np.sin(2*np.pi*i/n), z) for i in range(n)]


# --- collisions
def static_shape(name, me, physics='METAL_BARRIER', at=(0, 0, 0), rot=0., scale=1.):
    """Invisible fixed obstacle; me: convex mesh, at most 30 vertices and 56 triangles. physics: TREE, TREE_STUMP, METAL_BARRIER, METAL_POLE, ROCK... Not SPECTATOR: it stopped the car like a tree; use soft_collision."""
    me.rbr_mesh_settings.mesh_type = 'STATIC_SHAPE_COLLISION'; me.rbr_mesh_settings.collision_physics.physics = physics
    o = add_object('col_'+name, me, at, rot, scale, 'collisions'); o.hide_render = True; o.display_type = 'WIRE'; return o


_boxes = {}
SHAPE_MESHES = 8192   # exporter limit: different static shape meshes + every soft box + collision meshes of interactive objects
def static_box(name, x, y, z, length, width, height, rot=0., physics='METAL_BARRIER'):
    """Box standing on z. Equal boxes share one mesh (the exporter allows 8192 different ones)."""
    k = (*(round(float(v), 2) for v in (length, width, height)), physics)
    if min(k[:3]) <= 0: sys.exit(f'{name}: collision box has a zero side: {k[:3]}')
    if k not in _boxes or _boxes[k] not in bpy.data.meshes.values(): _boxes[k] = prism('col_box', rect(*k[:2], 0), rect(*k[:2], k[2]))
    return static_shape(name, _boxes[k], physics, (x, y, z), rot)


def soft_collision(name, x, y, z, radius, height, physics='BENDABLE_TREE', coll='collisions'):
    """Bendable volume (hedge, young tree) standing on z. No soft hedge is confirmed in game: on one site the shapes were misplaced, so only the fixed trunks were surely there.
    The place is on a parent Empty: without one the exporter writes the centre in world coordinates, far from the instance."""
    p = add_object('soft_place_'+name, None, (x, y, z+height/2), coll=coll); p.empty_display_size = .1
    o = add_object('soft_'+name, None, coll=coll); o.parent = p; o.empty_display_type = 'CUBE'; o.empty_display_size = 1; o.scale = (radius, radius, height/2)  # a SPHERE keeps only one radius in the .trk
    o.rbr_object_settings.soft_collision = True; o.rbr_object_settings.collision_physics.physics = physics; return o


# --- interactive objects
def interactive(name, visual, collision, places, physics='TRAFFIC_PIG'):
    """Movable object at every (x, y, z, rot) of places. Only faces with an INTERACTIVE_OBJECT_VISUAL material show up in game. collision: convex mesh, for example prism().
    physics: TRAFFIC_CONE, TRAFFIC_PIG (heavy block), STREET_SIGN, BANNER_FENCE, LOG, LOG_POLE... There is no tyre preset; tyre_stack() uses LOG."""
    k = add_object('col_'+name, collision, (*places[0][:2], places[0][2]-20), coll='collisions'); k.hide_render = True
    s = visual.rbr_mesh_settings; s.mesh_type = 'INTERACTIVE_OBJECT'; s.interactive_object_colmesh = k; s.interactive_object_physics = physics
    return [add_object(name, visual, p, p[3] if len(p) > 3 else 0., coll='interactive') for p in places]


def solid(name, rings, mat, colors):
    """Visible solid of stacked rings, closed on top; colors: one RGB per band, the last one also for the top."""
    n = len(rings[0]); V = [p for r in rings for p in r]; F, K = [], []
    for j in range(len(rings)-1):
        for i in range(n): a, b = j*n+i, j*n+(i+1) % n; F += [(a, b, b+n), (a, b+n, a+n)]; K += [colors[j]]*2
    t = (len(rings)-1)*n; F += [(t, t+i, t+i+1) for i in range(1, n-1)]; K += [colors[-1]]*(n-2)
    k = np.minimum(np.array(K)*RAMP(normals(V, np.array(F)))[:, None], MAX_WHITE); return mesh(name, V, F, [mat], color=np.repeat(k[:, None], 3, 1))


def tyre_stack(name, places, mat, count=4, radius=.31, tyre=.2, color=(.12, .12, .125), physics='LOG'):
    """Stack of car tyres as one movable body. Sizes: about 62 x 20 cm a tyre, eyeballed. The shape is 6 cm wider than the tyre, 12-sided and at least 3 tyres high:
    a wheel that touched a low 8-sided TRAFFIC_PIG stack overturned the car in game. This shape with LOG stood in a stage that was driven and accepted; a rear wheel touch was not tested."""
    if count < 3: raise ValueError(f'{name}: a stack needs at least 3 tyres; a wheel may climb a lower one')
    rings, cols = [], []
    for i in range(count):
        for r, h in ((radius*.9, .02), (radius, .22), (radius, .78), (radius*.9, .98)): rings.append(ring(r, (i+h)*tyre, 12)); cols.append(np.array(color)*(.4 if h == .98 else 1))
    return interactive(name, solid(name, rings, mat, cols[:-1]+[cols[0]]), prism('col_'+name, ring(radius+.06, 0, 12), ring(radius+.06, count*tyre, 12)), places, physics)


def block(name, places, mat, length=2., width=.6, height=.8, color=(.55, .55, .53)):
    """Movable concrete block, narrower at the top."""
    a, b = rect(length, width, 0), rect(length, width*.4, height); return interactive(name, solid(name, [a, b], mat, [color]), prism('col_'+name, a, b), places)


def fence(name, posts, kind='TAPE', tile=None):
    """Tape, net or barbed wire between ground points (x, y, z). tile: own image or None for a built-in one."""
    if len(posts) < 2: sys.exit(f'fence {name}: at least two posts')
    q = bpy.data.meshes.new(name); q.from_pydata([tuple(map(float, p)) for p in posts], [(i, i+1) for i in range(len(posts)-1)], []); o = add_object(name, q, coll='fences')
    q.rbr_mesh_settings.mesh_type = 'FENCE'; f = q.rbr_mesh_settings.fence; f.fence_kind = kind
    if tile: f.fence_tile_source = 'CUSTOM'; f.fence_tile_texture = tile
    return o


# --- ground lookup
class Ground:
    """Height and face of the ground under a point. solid_only: only faces with a drivable collision."""
    def __init__(self, ob, solid_only=False):
        me = ob.data; ok = [bool(s and s.is_geom_block_collision) for s in map(shader, me.materials)]; self.faces = [p.index for p in me.polygons if not solid_only or ok[p.material_index]]
        self.tree = BVHTree.FromPolygons([ob.matrix_world @ v.co for v in me.vertices], [tuple(me.polygons[i].vertices) for i in self.faces])
        self.top = max((v.co.z for v in me.vertices), default=0)+10
    def hit(self, x, y, below=None):   # (z, face index) or (None, None); below: start height, for bridges
        p, _, i, _ = self.tree.ray_cast(Vector((x, y, self.top if below is None else below)), Vector((0, 0, -1))); return (p.z, self.faces[i]) if p else (None, None)
    def z(self, x, y): return self.hit(x, y)[0]


# --- driveline
def driveline(P, d, start, finish, stop, step=5.):
    """Bezier through the line, events in metres along the curve, Car Location 4 m before the start. Returns (curve object, car empty)."""
    P, d = np.asarray(P, float), np.asarray(d, float)
    if not (d[0]+4 <= start < finish <= stop): sys.exit(f'line: need start (at least 4 m after the first point) < finish <= stop, got {start:.1f}, {finish:.1f}, {stop:.1f}')
    if d[-1] < stop+20: sys.exit(f'line: it must go on after the stop control (50 m in the reference project), only {d[-1]-stop:.1f} m left')
    at = lambda s: np.array([np.interp(s, d, P[:, i]) for i in range(3)]); n = max(2, round((d[-1]-d[0])/step))+1; s = np.linspace(d[0], d[-1], n); Q = at(s).T; e = .5
    T = at(np.minimum(s+e, d[-1])).T-at(np.maximum(s-e, d[0])).T; T /= np.linalg.norm(T, axis=1)[:, None]; gap = np.linalg.norm(np.diff(Q, axis=0), axis=1); h = np.minimum(np.r_[gap, gap[-1]], np.r_[gap[0], gap])*.345
    cu = bpy.data.curves.new('Driveline', 'CURVE'); cu.dimensions = '3D'; cu.twist_mode = 'Z_UP'; sp = cu.splines.new('BEZIER'); sp.bezier_points.add(n-1)
    for b, p, t, k in zip(sp.bezier_points, Q, T, h): b.handle_left_type = b.handle_right_type = 'ALIGNED'; b.co = p; b.handle_left = p-t*k; b.handle_right = p+t*k
    o = add_object('Driveline', cu); bp = o.data.splines[0].bezier_points
    seg = [np.array(interpolate_bezier(a.co, a.handle_right, b.handle_left, b.co, 17)) for a, b in zip(bp[:-1], bp[1:])]; along = np.r_[0, np.cumsum([np.linalg.norm(np.diff(x, axis=0), axis=1).sum() for x in seg])]
    m = lambda v: float(np.interp(v, s, along)); a, b = m(start), m(finish); c = o.data.rbr_curve_settings
    c.event_start, c.event_split_1, c.event_split_2, c.event_finish, c.event_end_of_stage = a, a+(b-a)/3, a+(b-a)*2/3, b, m(stop); c.render_distance_scale = 1; c.alpha_far = 3000
    p, q = at(start-4), at(start); k = q-p; car = add_object('Car Location', None, p, np.arctan2(-k[0], k[1])); r = bpy.context.scene.rbr_scene_settings; r.driveline = o; r.car_location = car
    print(f'driveline: {n} points, {along[-1]:.1f} m, start {a:.1f}, finish {b:.1f}, end of stage {c.event_end_of_stage:.1f}'); return o, car


def start_clock(blend, x, y, z, rot):
    """Appends the START_CLOCK* objects of a .blend (the exporter's documentation offers one). Names must stay as they are."""
    if not os.path.isfile(blend): sys.exit(f'start clock file not found: {blend}')
    with bpy.data.libraries.load(os.path.abspath(blend), link=False) as (src, dst): dst.objects = [n for n in src.objects if n.startswith('START_CLOCK')]
    if not dst.objects: sys.exit(f'{blend}: no objects named START_CLOCK*')
    for o in dst.objects: collection('start_clock').objects.link(o)
    o = bpy.data.objects['START_CLOCK']; o.location = (x, y, z+o.location.z); o.rotation_euler.z = rot; return o


# --- brake wall
def _outline(M):
    """Longest closed outline of the True cells of M, as (column, row) grid corners, counter-clockwise when rows go up."""
    M = np.pad(M, 1); e = {}
    for (dr, dc), a, b in (((-1, 0), (0, 0), (0, 1)), ((0, 1), (0, 1), (1, 1)), ((1, 0), (1, 1), (1, 0)), ((0, -1), (1, 0), (0, 0))):
        for r, c in np.argwhere(M & ~np.roll(M, (-dr, -dc), (0, 1))): e.setdefault((r+a[0], c+a[1]), []).append((r+b[0], c+b[1]))
    best = []
    while e:
        p = first = next(iter(e)); loop = []
        while p in e:
            loop.append(p); n = e[p]; q = n.pop()
            if not n: del e[p]
            p = q
            if p == first: break
        best = max(best, loop, key=len)
    return np.array(best)[:, ::-1]-1 if best else np.zeros((0, 2))


def _simplify(P, tol):   # Douglas-Peucker on an open chain
    keep, todo = {0, len(P)-1}, [(0, len(P)-1)]
    while todo:
        a, b = todo.pop()
        if b < a+2: continue
        k = P[b]-P[a]; q = P[a+1:b]-P[a]; L = np.hypot(*k); dist = abs(k[0]*q[:, 1]-k[1]*q[:, 0])/L if L > 1e-9 else np.hypot(*q.T); i = dist.argmax()
        if dist[i] > tol: keep.add(a+1+i); todo += [(a, a+1+i), (a+1+i, b)]
    return P[sorted(keep)]


def brake_wall_from_line(P, ground, reach=30., inset=3., cell=1.):
    """Outline (k,2) of the drivable collision within reach metres of the line, moved in by inset metres. ground: Ground(..., solid_only=True)."""
    P = np.asarray(P, float)[:, :2]; lo = P.min(0)-reach-2*cell; n = np.ceil((P.max(0)+reach+2*cell-lo)/cell).astype(int); near = np.zeros((n[1], n[0]), bool)
    def disc(r): k = int(np.ceil(r/cell)); y, x = np.mgrid[-k:k+1, -k:k+1]; ok = np.hypot(x, y)*cell <= r; return np.c_[y[ok], x[ok]]
    idx = np.unique(np.floor((P-lo)/cell).astype(int), axis=0)
    for dy, dx in disc(reach): near[idx[:, 1]+dy, idx[:, 0]+dx] = True
    ok = near.copy()
    for r, c in np.argwhere(near): ok[r, c] = ground.hit(lo[0]+(c+.5)*cell, lo[1]+(r+.5)*cell)[0] is not None
    M = ok.copy()
    for dy, dx in disc(inset): M &= np.roll(ok, (dy, dx), (0, 1))
    W = _outline(M)
    if len(W) < 8: sys.exit('brake wall: no drivable collision around the line; check mesh.npz or write sources/route/walls.csv (E,N)')
    W = _simplify(np.r_[W, W[:1]], 1.)[:-1]*cell+lo; return W


def brake_wall(W, ground, line, boxes=(), soft=()):
    """One closed outline (k,2) around the driven area, in any direction: the hard edge. Every point must lie over the drivable collision. rbr_brake_wall adds the soft zone on the inside."""
    W = np.asarray(W, float)[:, :2]; W = W[np.hypot(*(W-np.roll(W, 1, 0)).T) > 1e-3]; k = len(W)
    a, b = W-np.roll(W, 1, 0), np.roll(W, -1, 0)-W; W = W[(a*b).sum(1) > -.999*np.hypot(*a.T)*np.hypot(*b.T)]   # no turning straight back
    if len(W) < k: print(f'brake wall: {k-len(W)} spike points dropped')
    if len(W) < 3: sys.exit(f'brake wall: {len(W)} points, the exporter needs 3')
    W, I = rbr_brake_wall.pairs(W, line, boxes, soft)
    if len(W) > rbr_brake_wall.LIMIT: sys.exit(f'brake wall: {len(W)} points, the exporter takes {rbr_brake_wall.LIMIT}')
    if not rbr_brake_wall.check(W, I, 'brake wall'): sys.exit('brake wall: the soft zone does not fit into the outline; it may cross itself or be very narrow')
    out = [i for i, (x, y) in enumerate(W) if ground.hit(x, y)[0] is None]
    if out: sys.exit(f'brake wall: {len(out)} of {len(W)} points are not above the drivable collision, first {W[out[0]].round(1)}; correct sources/route/walls.csv')
    cu = bpy.data.curves.new('Brake Wall', 'CURVE'); cu.dimensions = '3D'; cu.twist_mode = 'Z_UP'; sp = cu.splines.new('POLY'); sp.points.add(len(W)-1); sp.use_cyclic_u = True
    for p, a, o, b, i in zip(sp.points, np.roll(W, 1, 0), W, np.roll(W, -1, 0), I):   # radius = thickness; tilt turns the inner point away from the right-hand normal
        t = (Vector(o-a).normalized()+Vector(b-o).normalized()).normalized(); d = Vector(i-o); p.co = (*o, 0, 1); p.radius = d.length; p.tilt = Vector((t.y, -t.x)).angle_signed(d, 0.)
    o = add_object('Brake Wall', cu); bpy.context.scene.rbr_scene_settings.brake_wall = o; return o
