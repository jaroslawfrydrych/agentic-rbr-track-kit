"""Data for the 3D preview: geometry grouped by layer and texture, collisions, driveline, replay cameras.
Usage (the preview server runs it on a COPY of the scene; nothing is saved to the .blend):
  blender -b COPY.blend --python-exit-code 1 -P export.py -- OUTPUT_FOLDER TEXTURE_FOLDER SCENE_MTIME STAGE      (STAGE = JSON from stage.mjs)

Coordinates stay as in Blender (X, Y, Z up). geo.bin: per group positions f32x3, and for groups with a texture uv f32x2, [uv2 f32x2], colour u8x4.
scene.json: groups with offsets, object ranges, driveline."""
import json, os, sys, time
from fnmatch import fnmatchcase
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

FORMAT = 5   # raise it together with FORMAT in server.mjs when the data change: the server then makes them again
OUT, TEXTURE_DIR, MTIME, STAGE = sys.argv[sys.argv.index('--')+1:]; STAGE = json.loads(STAGE)
os.makedirs(OUT, exist_ok=True); os.makedirs(TEXTURE_DIR, exist_ok=True); t0 = time.time()
COLLECTION_LAYER = {'buildings': 'buildings', 'people': 'spectators', 'interactive': 'props', 'start_clock': 'props', 'plants': 'plants', 'plants_far': 'plants', 'backdrop': 'backdrop', 'painted_lines': 'lines'}   # other collections = 'surroundings'
COLLECTION_LAYER |= STAGE['layers']['collections']; NAME_LAYER = STAGE['layers']['objects']   # stage.json, "preview"
COLLECTION_OF = {}   # o.users_collection searches the whole scene every time (75,000 objects = many minutes)
for k_ in bpy.data.collections:
    for o in k_.objects: COLLECTION_OF.setdefault(o.name, k_.name)
dg = bpy.context.evaluated_depsgraph_get()
groups, objects, textures = {}, [], {}

def named(o): return next((w for p, w in NAME_LAYER.items() if fnmatchcase(o.name, p)), None)
def layer(o):
    if w := named(o): return w
    if o.name == 'ground': return 'terrain'
    if o.data.rbr_mesh_settings.mesh_type == 'FENCE': return 'tapes'
    return COLLECTION_LAYER.get(COLLECTION_OF.get(o.name), 'surroundings')

def add_object(o, w, phys=''): objects.append([o.name, w, phys]); return len(objects)-1
def add(key, index, pos, rest=()):
    g = groups.setdefault(key, dict(ob=[], n=[], pos=[], rest=[])); g['ob'].append(index); g['n'].append(len(pos)); g['pos'].append(pos.astype('<f4')); g['rest'].append(rest)

MAT, FILES = {}, {}
def mat(m):   # (texture 1, texture 2, invisible, clipping wall)
    if m is None: return (None, None, False, None)
    if m.name not in MAT:
        s = next((n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeRBR'), None) if m.node_tree else None; t = {}
        for i in (s.inputs if s else ()):
            for l in i.links:
                q = l.from_node
                if i.name in ('Texture', 'Texture 1', 'Texture 2') and q.bl_idname == 'ShaderNodeRBRTexture' and q.node_tree:
                    im = q.node_tree.nodes['dry/new'].image; file = f"{os.path.dirname(STAGE['scene'])}/{im.filepath[2:]}" if im and im.filepath.startswith('//') else ''
                    if not os.path.isfile(file): continue   # for example the digits of the start clock: the game puts them in
                    x = os.path.splitext(os.path.relpath(os.path.realpath(file), os.path.realpath(STAGE['textures'])))[0].replace('../', '').replace('/', '__')
                    t[i.name] = x; e = textures.setdefault(x, dict(clamp=False, alpha=False, one_sided=True)); FILES[x] = file
                    e['clamp'] |= bool(q.inputs['V Clamp'].default_value); e['alpha'] |= q.node_tree.nodes['formatAlphaMode'].outputs[0].default_value > 0
                    e['one_sided'] &= m.use_backface_culling   # only when every material with this texture is
        MAT[m.name] = (t.get('Texture 1') or t.get('Texture'), t.get('Texture 2'), bool(s and s.is_geom_block_invisible),
            ('one-sided' if s.inputs[0].default_value else 'two-sided') if s and s.mesh_type == 'CLIPPING_PLANE' else None)   # the only input of this type is backface cull
    return MAT[m.name]

MESHES = {}
def mesh(me, key=None):   # triangle corners in local space, once per shared mesh
    key = key or me.name
    if key not in MESHES:
        me.calc_loop_triangles(); n = len(me.loop_triangles); L = np.empty(n*3, 'i4'); V = np.empty(n*3, 'i4'); M = np.empty(n, 'i4')
        me.loop_triangles.foreach_get('loops', L); me.loop_triangles.foreach_get('vertices', V); me.loop_triangles.foreach_get('material_index', M)
        co = np.empty(len(me.vertices)*3, 'f4'); me.vertices.foreach_get('co', co)
        def uv(x):
            if x not in me.uv_layers: return np.zeros((n*3, 2), '<f4')
            a = np.empty(len(me.loops)*2, 'f4'); me.uv_layers[x].data.foreach_get('uv', a); return a.reshape(-1, 2)[L].astype('<f4')
        k = np.ones((n*3, 4)); c = me.color_attributes.get('Color') or me.color_attributes.active_color
        if c: a = np.empty(len(c.data)*4, 'f4'); c.data.foreach_get('color', a); k = a.reshape(-1, 4)[L if c.domain == 'CORNER' else V]
        MESHES[key] = co.reshape(-1, 3)[V], uv('UVMap'), uv('UV2'), (k.clip(0, 1)*255).round().astype('u1'), M
    return MESHES[key]

def to_world(o, v): m = np.array(o.matrix_world); return v@m[:3, :3].T+m[:3, 3]
def collision(o, w, v, phys): add((w, None, None), add_object(o, w, phys), to_world(o, v))

CUBE = np.array([list(f) for f in [
    [(-1,-1,-1),(1,1,-1),(1,-1,-1)], [(-1,-1,-1),(-1,1,-1),(1,1,-1)], [(-1,-1,1),(1,-1,1),(1,1,1)], [(-1,-1,1),(1,1,1),(-1,1,1)],
    [(-1,-1,-1),(1,-1,-1),(1,-1,1)], [(-1,-1,-1),(1,-1,1),(-1,-1,1)], [(1,-1,-1),(1,1,-1),(1,1,1)], [(1,-1,-1),(1,1,1),(1,-1,1)],
    [(1,1,-1),(-1,1,-1),(-1,1,1)], [(1,1,-1),(-1,1,1),(1,1,1)], [(-1,1,-1),(-1,-1,-1),(-1,-1,1)], [(-1,1,-1),(-1,-1,1),(-1,1,1)]]], 'f4').reshape(-1, 3)
def sphere(a=8, b=5):
    p = lambda i, j: (np.sin(np.pi*j/b)*np.cos(2*np.pi*i/a), np.sin(np.pi*j/b)*np.sin(2*np.pi*i/a), np.cos(np.pi*j/b))
    return np.array([p(*q) for i in range(a) for j in range(b) for q in ((i, j), (i, j+1), (i+1, j+1), (i, j), (i+1, j+1), (i+1, j))], 'f4')
SPHERE = sphere()

for o in bpy.context.scene.objects:
    if o.type == 'EMPTY' and o.rbr_object_settings.soft_collision:
        collision(o, 'col_zones' if COLLECTION_OF.get(o.name) == 'shortcut_zones' or named(o) == 'col_zones' else 'col_soft', SPHERE if o.empty_display_type == 'SPHERE' else CUBE, o.rbr_object_settings.collision_physics.physics)
    if o.type != 'MESH': continue
    s = o.data.rbr_mesh_settings; ty = s.mesh_type
    if ty == 'STATIC_SHAPE_COLLISION': collision(o, 'col_static', mesh(o.data)[0], s.collision_physics.physics); continue
    if ty == 'INTERACTIVE_OBJECT':
        k = s.interactive_object_colmesh; k = k.data if isinstance(k, bpy.types.Object) else k
        if k: collision(o, 'col_movable', mesh(k)[0], s.interactive_object_physics)
    me, key = o.data, None
    if ty == 'FENCE': me, key = o.evaluated_get(dg).to_mesh(), '*'+o.name   # the mesh of a tape comes from its modifier
    mats = [mat(m) for m in me.materials] or [(None, None, False, None)]
    if o.hide_render and not any(m[2] or m[3] for m in mats): continue   # collision shapes of movable things lie under the ground
    v, uv, uv2, color, M = mesh(me, key); v = to_world(o, v); w = layer(o); index = {}
    for i in np.unique(M):
        t1, t2, invisible, clip = mats[min(i, len(mats)-1)]; z = np.repeat(M == i, 3); w_ = 'clipping' if clip else 'col_invisible' if invisible else w
        if w_ not in index: index[w_] = add_object(o, w_, clip or ('invisible surface' if invisible else ''))
        if invisible or clip: add((w_, None, None), index[w_], v[z])
        else: add((w_, t1 or '', t2), index[w_], v[z], (uv[z],)+((uv2[z],) if t2 else ())+(color[z],))
b = bpy.data.objects.get('Brake Wall')
if b:   # in the scene the wall is flat at Z = 0, often far below the road: the preview stands it on the ground
    v = to_world(b, mesh(b.evaluated_get(dg).to_mesh(), '*brake')[0]); T = [p for (w, _, _), g in groups.items() if w == 'terrain' for p in g['pos']]
    if T:
        T = np.concatenate(T); bvh = BVHTree.FromPolygons(T.tolist(), np.arange(len(T)).reshape(-1, 3).tolist()); above, middle = float(T[:, 2].max())+1, float(np.median(T[:, 2]))
        xy, index = np.unique(v[:, :2].round(3), axis=0, return_inverse=True)
        z = [(bvh.ray_cast((x, y, above), (0, 0, -1))[0] or bvh.find_nearest((x, y, middle))[0]).z for x, y in xy.tolist()]   # outside the ground: its nearest point
        v[:, 2] += np.array(z)[index.ravel()]-v[:, 2].min()
    add(('brake_wall', None, None), add_object(b, 'brake_wall', 'end of stage'), v)

l = np.load(STAGE['driveline']); i0, im, ik = (int(np.searchsorted(l['d'], l[x])) if l[x].dtype.kind == 'f' else int(l[x]) for x in ('start', 'finish', 'stop'))
ik = min(ik, len(l['d'])-1)

print(f'meshes ready after {time.time()-t0:.0f} s', flush=True)

# Direction of the replay cameras: a frame = a metre of the driveline, a camera is on from its marker to the next one. Segments are in scene metres.
# Every frame_set evaluates its whole scene, and with thousands of plants that takes minutes. So the cameras get a scene of their own; Blender adds their targets, paths and parents itself.
# Do not delete the other objects instead: batch_remove did not finish in 7 minutes with 105,000 objects.
full = bpy.context.scene; sc = bpy.data.scenes.new('preview_cameras')
for o in full.objects:
    if o.type == 'CAMERA': sc.collection.objects.link(o)
sc.render.resolution_x, sc.render.resolution_y, sc.render.pixel_aspect_x, sc.render.pixel_aspect_y = 1920, 1080, 1, 1
markers = sorted((z for z in full.timeline_markers if z.camera), key=lambda z: z.frame); ranges, cameras = {}, []
for a, b_ in zip(markers, markers[1:]+[None]): ranges.setdefault(a.camera.name, []).append((a.frame, max(a.frame, b_.frame if b_ else int(l['d'][ik]))))
def car_at(m): return np.array([np.interp(m, l['d'], l['P'][:, i]) for i in range(3)])+(0, 0, .7)
def draw_frame(p, axes, cd, g):   # 16:9 view pyramid of depth g with a triangle above the upper edge, as in Blender
    r = [p+axes@(np.array(v)*g/-v.z) for v in cd.view_frame(scene=sc)]; r = [r[k] for k in (0, 3, 2, 1)]   # from the upper right one, to the left, down
    u = axes[:, 1]; width = np.linalg.norm(r[0]-r[1]); t = [r[1]*.7+r[0]*.3+u*width*.06, r[1]*.3+r[0]*.7+u*width*.06, (r[0]+r[1])/2+u*width*.25]
    for q in r: cameras.extend((p, q))
    for w in (r, t):
        for k in range(len(w)): cameras.extend((w[k], w[(k+1) % len(w)]))
for o in [o for o in sc.objects if o.type == 'CAMERA']:
    s_ = o.data.rbr_camera_settings; center = None
    for f0, f1 in ranges.get(o.name) or [(full.frame_current,)*2]:
        path = []
        for i, f in enumerate(np.linspace(f0, f1, 13 if s_.follow_path else 3)):
            sc.frame_set(int(f)); e = o.evaluated_get(sc.view_layers[0].depsgraph); p = np.array(e.matrix_world.translation); path.append(p)
            if center is None: center = p
            if i % (6 if s_.follow_path else 1): continue   # start, middle and end of the range
            if s_.look_at_car and o.name in ranges:   # the rotation in Blender does not count: the game aims at the car
                c = car_at(f); d = c-p; n = np.linalg.norm(d); d /= n; x = np.cross(d, (0, 0, 1)); x /= np.linalg.norm(x); cameras.extend((p, c)); draw_frame(p, np.stack([x, np.cross(x, d), -d], 1), e.data, min(6, n*.6))
            elif i == 0: M_ = np.array(e.matrix_world.to_3x3().normalized()); draw_frame(p, M_, e.data, 12); cameras.extend((p, p-M_[:, 2]*25))
        if s_.follow_path: cameras.extend(q for w in zip(path, path[1:]) for q in w)
    add(('cameras', None, None), add_object(o, 'cameras'), center+CUBE*.4)
assert np.isfinite(np.array(cameras)).all()

for x, a in FILES.items():   # smaller copies, only when the source is newer
    c = f'{TEXTURE_DIR}/{x}.png'
    if not os.path.exists(c) or os.path.getmtime(c) < os.path.getmtime(a):
        image = bpy.data.images.load(a); image.alpha_mode = 'CHANNEL_PACKED'; scale = min(1, 512/max(image.size)); image.scale(max(1, round(image.size[0]*scale)), max(1, round(image.size[1]*scale))); image.filepath_raw = c; image.file_format = 'PNG'; image.save()

G, pos = [], 0
with open(f'{OUT}/geo.bin', 'wb') as f:
    for (w, t1, t2), g in groups.items():
        parts = [np.concatenate(g['pos'])]+[np.concatenate(c) for c in zip(*g['rest'])]
        n = len(parts[0]); assert all(len(c) == n for c in parts) and np.isfinite(parts[0]).all(), (w, t1)
        G.append(dict(layer=w, t1=t1, t2=t2, offset=pos, n=n, ob=g['ob'], count=g['n']))
        for c in parts: b_ = c.tobytes(); f.write(b_); pos += len(b_)
json.dump(dict(name=STAGE['name'], id=STAGE['id'], origin=STAGE['origin'], mtime=float(MTIME), groups=G, objects=objects, textures=textures,
    driveline=dict(p=l['P'].round(3).ravel().tolist(), m=(l['d']-l['d'][i0]).round(2).tolist(), start=i0, finish=im, stop=ik),
    cameras=np.array(cameras).round(2).ravel().tolist()), open(f'{OUT}/scene.json', 'w'), ensure_ascii=False)
json.dump(dict(mtime=float(MTIME), format=FORMAT), open(f'{OUT}/source.json', 'w'))
print(f'PREVIEW ok: {len(objects)} objects, {len(G)} groups, {sum(g["n"] for g in G)//3} triangles, {len(textures)} textures, {pos/1e6:.1f} MB, {time.time()-t0:.1f} s')
