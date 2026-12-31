"""Data for the 3D preview: geometry grouped by layer and texture, collisions, driveline, replay cameras.
Usage (the preview server runs it on a COPY of the scene; nothing is saved to the .blend):
  blender -b COPY.blend --python-exit-code 1 -P export.py -- OUTPUT_FOLDER TEXTURE_FOLDER SCENE_MTIME STAGE      (STAGE = JSON from stage.mjs)

Coordinates stay as in Blender (X, Y, Z up). geo.bin: per group positions f32x3, and for groups with a texture uv f32x2, [uv2 f32x2], colour u8x4.
scena.json: groups with offsets, object ranges, driveline."""
import json, os, sys, time
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

FORMAT = 3   # raise it together with FORMAT in server.mjs when the data change: the server then makes them again
OUT, TEKST, MTIME, TRASA = sys.argv[sys.argv.index('--')+1:]; TRASA = json.loads(TRASA)
os.makedirs(OUT, exist_ok=True); os.makedirs(TEKST, exist_ok=True); t0 = time.time()
KOLEKCJE = {'buildings': 'budynki', 'people': 'kibice', 'interactive': 'trasa', 'start_clock': 'trasa', 'plants': 'zielen', 'plants_far': 'zielen', 'backdrop': 'tlo', 'painted_lines': 'linie'}   # other collections = 'otoczenie' (Surroundings)
KOLEKCJA = {}   # o.users_collection searches the whole scene every time (75,000 objects = many minutes)
for k_ in bpy.data.collections:
    for o in k_.objects: KOLEKCJA.setdefault(o.name, k_.name)
dg = bpy.context.evaluated_depsgraph_get()
grupy, obiekty, tekstury = {}, [], {}

def warstwa(o):
    if o.name == 'ground': return 'teren'
    if o.data.rbr_mesh_settings.mesh_type == 'FENCE': return 'tasmy'
    return KOLEKCJE.get(KOLEKCJA.get(o.name), 'otoczenie')

def obiekt(o, w, fiz=''): obiekty.append([o.name, w, fiz]); return len(obiekty)-1
def dodaj(klucz, nr, poz, reszta=()):
    g = grupy.setdefault(klucz, dict(ob=[], n=[], poz=[], reszta=[])); g['ob'].append(nr); g['n'].append(len(poz)); g['poz'].append(poz.astype('<f4')); g['reszta'].append(reszta)

MAT, PLIKI = {}, {}
def mat(m):   # (texture 1, texture 2, invisible, clipping wall)
    if m is None: return (None, None, False, None)
    if m.name not in MAT:
        s = next((n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeRBR'), None) if m.node_tree else None; t = {}
        for i in (s.inputs if s else ()):
            for l in i.links:
                q = l.from_node
                if i.name in ('Texture', 'Texture 1', 'Texture 2') and q.bl_idname == 'ShaderNodeRBRTexture' and q.node_tree:
                    im = q.node_tree.nodes['dry/new'].image; plik = f"{os.path.dirname(TRASA['scena'])}/{im.filepath[2:]}" if im and im.filepath.startswith('//') else ''
                    if not os.path.isfile(plik): continue   # for example the digits of the start clock: the game puts them in
                    x = os.path.splitext(os.path.relpath(plik, TRASA['tekstury']))[0].replace('../', '').replace('/', '__')
                    t[i.name] = x; e = tekstury.setdefault(x, dict(clamp=False, alfa=False)); PLIKI[x] = plik
                    e['clamp'] |= bool(q.inputs['V Clamp'].default_value); e['alfa'] |= q.node_tree.nodes['formatAlphaMode'].outputs[0].default_value > 0
        MAT[m.name] = (t.get('Texture 1') or t.get('Texture'), t.get('Texture 2'), bool(s and s.is_geom_block_invisible),
            ('one-sided' if s.inputs[0].default_value else 'two-sided') if s and s.mesh_type == 'CLIPPING_PLANE' else None)   # the only input of this type is backface cull
    return MAT[m.name]

SIATKI = {}
def siatka(me, klucz=None):   # triangle corners in local space, once per shared mesh
    klucz = klucz or me.name
    if klucz not in SIATKI:
        me.calc_loop_triangles(); n = len(me.loop_triangles); L = np.empty(n*3, 'i4'); V = np.empty(n*3, 'i4'); M = np.empty(n, 'i4')
        me.loop_triangles.foreach_get('loops', L); me.loop_triangles.foreach_get('vertices', V); me.loop_triangles.foreach_get('material_index', M)
        co = np.empty(len(me.vertices)*3, 'f4'); me.vertices.foreach_get('co', co)
        def uv(x):
            if x not in me.uv_layers: return np.zeros((n*3, 2), '<f4')
            a = np.empty(len(me.loops)*2, 'f4'); me.uv_layers[x].data.foreach_get('uv', a); return a.reshape(-1, 2)[L].astype('<f4')
        k = np.ones((n*3, 4)); c = me.color_attributes.get('Color')
        if c: a = np.empty(len(c.data)*4, 'f4'); c.data.foreach_get('color', a); k = a.reshape(-1, 4)[L if c.domain == 'CORNER' else V]
        SIATKI[klucz] = co.reshape(-1, 3)[V], uv('UVMap'), uv('UV2'), (k.clip(0, 1)*255).round().astype('u1'), M
    return SIATKI[klucz]

def swiat(o, v): m = np.array(o.matrix_world); return v@m[:3, :3].T+m[:3, 3]
def kolizja(o, w, v, fiz): dodaj((w, None, None), obiekt(o, w, fiz), swiat(o, v))

KOSTKA = np.array([list(f) for f in [
    [(-1,-1,-1),(1,1,-1),(1,-1,-1)], [(-1,-1,-1),(-1,1,-1),(1,1,-1)], [(-1,-1,1),(1,-1,1),(1,1,1)], [(-1,-1,1),(1,1,1),(-1,1,1)],
    [(-1,-1,-1),(1,-1,-1),(1,-1,1)], [(-1,-1,-1),(1,-1,1),(-1,-1,1)], [(1,-1,-1),(1,1,-1),(1,1,1)], [(1,-1,-1),(1,1,1),(1,-1,1)],
    [(1,1,-1),(-1,1,-1),(-1,1,1)], [(1,1,-1),(-1,1,1),(1,1,1)], [(-1,1,-1),(-1,-1,-1),(-1,-1,1)], [(-1,1,-1),(-1,-1,1),(-1,1,1)]]], 'f4').reshape(-1, 3)
def kula(a=8, b=5):
    p = lambda i, j: (np.sin(np.pi*j/b)*np.cos(2*np.pi*i/a), np.sin(np.pi*j/b)*np.sin(2*np.pi*i/a), np.cos(np.pi*j/b))
    return np.array([p(*q) for i in range(a) for j in range(b) for q in ((i, j), (i, j+1), (i+1, j+1), (i, j), (i+1, j+1), (i+1, j))], 'f4')
KULA = kula()

for o in bpy.context.scene.objects:
    if o.type == 'EMPTY' and o.rbr_object_settings.soft_collision:
        kolizja(o, 'kol_strefy' if KOLEKCJA.get(o.name) == 'shortcut_zones' else 'kol_miekkie', KULA if o.empty_display_type == 'SPHERE' else KOSTKA, o.rbr_object_settings.collision_physics.physics)
    if o.type != 'MESH': continue
    s = o.data.rbr_mesh_settings; ty = s.mesh_type
    if ty == 'STATIC_SHAPE_COLLISION': kolizja(o, 'kol_stale', siatka(o.data)[0], s.collision_physics.physics); continue
    if ty == 'INTERACTIVE_OBJECT':
        k = s.interactive_object_colmesh; k = k.data if isinstance(k, bpy.types.Object) else k
        if k: kolizja(o, 'kol_ruchome', siatka(k)[0], s.interactive_object_physics)
    me, klucz = o.data, None
    if ty == 'FENCE': me, klucz = o.evaluated_get(dg).to_mesh(), '*'+o.name   # the mesh of a tape comes from its modifier
    mats = [mat(m) for m in me.materials] or [(None, None, False, None)]
    if o.hide_render and not any(m[2] or m[3] for m in mats): continue   # collision shapes of movable things lie under the ground
    v, uv, uv2, kol, M = siatka(me, klucz); v = swiat(o, v); w = warstwa(o); nr = {}
    for i in np.unique(M):
        t1, t2, niew, scian = mats[min(i, len(mats)-1)]; z = np.repeat(M == i, 3); w_ = 'clipping' if scian else 'kol_niewidoczne' if niew else w
        if w_ not in nr: nr[w_] = obiekt(o, w_, scian or ('invisible surface' if niew else ''))
        if niew or scian: dodaj((w_, None, None), nr[w_], v[z])
        else: dodaj((w_, t1 or '', t2), nr[w_], v[z], (uv[z],)+((uv2[z],) if t2 else ())+(kol[z],))
b = bpy.data.objects.get('Brake Wall')
if b:   # in the scene the wall is flat at Z = 0, often far below the road: the preview stands it on the ground
    v = swiat(b, siatka(b.evaluated_get(dg).to_mesh(), '*brake')[0]); T = [p for (w, _, _), g in grupy.items() if w == 'teren' for p in g['poz']]
    if T:
        T = np.concatenate(T); bvh = BVHTree.FromPolygons(T.tolist(), np.arange(len(T)).reshape(-1, 3).tolist()); gora, sr = float(T[:, 2].max())+1, float(np.median(T[:, 2]))
        xy, nr = np.unique(v[:, :2].round(3), axis=0, return_inverse=True)
        z = [(bvh.ray_cast((x, y, gora), (0, 0, -1))[0] or bvh.find_nearest((x, y, sr))[0]).z for x, y in xy.tolist()]   # outside the ground: its nearest point
        v[:, 2] += np.array(z)[nr.ravel()]-v[:, 2].min()
    dodaj(('brake_wall', None, None), obiekt(b, 'brake_wall', 'end of stage'), v)

l = np.load(TRASA['linia']); i0, im, ik = (int(np.searchsorted(l['d'], l[x])) if l[x].dtype.kind == 'f' else int(l[x]) for x in ('start', 'finish', 'stop'))
ik = min(ik, len(l['d'])-1)

# Every frame_set below evaluates the whole scene. Thousands of plants make that take minutes, and no camera needs them: drop the meshes from this copy (it is never saved).
print(f'meshes ready after {time.time()-t0:.0f} s', flush=True)
_cel = {c.target for o in bpy.context.scene.objects for c in o.constraints if getattr(c, 'target', None)} | {o.parent for o in bpy.context.scene.objects if o.type == 'CAMERA'}
bpy.data.batch_remove([o for o in bpy.context.scene.objects if o.type == 'MESH' and o not in _cel])

# Direction of the replay cameras: a frame = a metre of the driveline, a camera is on from its marker to the next one. Segments are in scene metres.
sc = bpy.context.scene; sc.render.resolution_x, sc.render.resolution_y, sc.render.pixel_aspect_x, sc.render.pixel_aspect_y = 1920, 1080, 1, 1
zn = sorted((z for z in sc.timeline_markers if z.camera), key=lambda z: z.frame); zakresy, kamery = {}, []
for a, b_ in zip(zn, zn[1:]+[None]): zakresy.setdefault(a.camera.name, []).append((a.frame, max(a.frame, b_.frame if b_ else int(l['d'][ik]))))
def auto(m): return np.array([np.interp(m, l['d'], l['P'][:, i]) for i in range(3)])+(0, 0, .7)
def kadr(p, osie, cd, g):   # 16:9 view pyramid of depth g with a triangle above the upper edge, as in Blender
    r = [p+osie@(np.array(v)*g/-v.z) for v in cd.view_frame(scene=sc)]; r = [r[k] for k in (0, 3, 2, 1)]   # from the upper right one, to the left, down
    u = osie[:, 1]; sz = np.linalg.norm(r[0]-r[1]); t = [r[1]*.7+r[0]*.3+u*sz*.06, r[1]*.3+r[0]*.7+u*sz*.06, (r[0]+r[1])/2+u*sz*.25]
    for q in r: kamery.extend((p, q))
    for w in (r, t):
        for k in range(len(w)): kamery.extend((w[k], w[(k+1) % len(w)]))
for o in [o for o in sc.objects if o.type == 'CAMERA']:
    s_ = o.data.rbr_camera_settings; srodek = None
    for f0, f1 in zakresy.get(o.name) or [(sc.frame_current,)*2]:
        tor = []
        for i, f in enumerate(np.linspace(f0, f1, 13 if s_.follow_path else 3)):
            sc.frame_set(int(f)); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); p = np.array(e.matrix_world.translation); tor.append(p)
            if srodek is None: srodek = p
            if i % (6 if s_.follow_path else 1): continue   # start, middle and end of the range
            if s_.look_at_car and o.name in zakresy:   # the rotation in Blender does not count: the game aims at the car
                c = auto(f); d = c-p; n = np.linalg.norm(d); d /= n; x = np.cross(d, (0, 0, 1)); x /= np.linalg.norm(x); kamery.extend((p, c)); kadr(p, np.stack([x, np.cross(x, d), -d], 1), e.data, min(6, n*.6))
            elif i == 0: M_ = np.array(e.matrix_world.to_3x3().normalized()); kadr(p, M_, e.data, 12); kamery.extend((p, p-M_[:, 2]*25))
        if s_.follow_path: kamery.extend(q for w in zip(tor, tor[1:]) for q in w)
    dodaj(('kamery', None, None), obiekt(o, 'kamery'), srodek+KOSTKA*.4)
assert np.isfinite(np.array(kamery)).all()

for x, a in PLIKI.items():   # smaller copies, only when the source is newer
    c = f'{TEKST}/{x}.png'
    if not os.path.exists(c) or os.path.getmtime(c) < os.path.getmtime(a):
        obraz = bpy.data.images.load(a); obraz.alpha_mode = 'CHANNEL_PACKED'; sk = min(1, 512/max(obraz.size)); obraz.scale(max(1, round(obraz.size[0]*sk)), max(1, round(obraz.size[1]*sk))); obraz.filepath_raw = c; obraz.file_format = 'PNG'; obraz.save()

G, poz = [], 0
with open(f'{OUT}/geo.bin', 'wb') as f:
    for (w, t1, t2), g in grupy.items():
        czesci = [np.concatenate(g['poz'])]+[np.concatenate(c) for c in zip(*g['reszta'])]
        n = len(czesci[0]); assert all(len(c) == n for c in czesci) and np.isfinite(czesci[0]).all(), (w, t1)
        G.append(dict(warstwa=w, t1=t1, t2=t2, od=poz, n=n, ob=g['ob'], ile=g['n']))
        for c in czesci: b_ = c.tobytes(); f.write(b_); poz += len(b_)
json.dump(dict(nazwa=TRASA['nazwa'], id=TRASA['id'], origin=TRASA['origin'], mtime=float(MTIME), grupy=G, obiekty=obiekty, tekstury=tekstury,
    linia=dict(p=l['P'].round(3).ravel().tolist(), m=(l['d']-l['d'][i0]).round(2).tolist(), start=i0, meta=im, stop=ik),
    kamery=np.array(kamery).round(2).ravel().tolist()), open(f'{OUT}/scena.json', 'w'), ensure_ascii=False)
json.dump(dict(mtime=float(MTIME), format=FORMAT), open(f'{OUT}/zrodlo.json', 'w'))
print(f'PREVIEW ok: {len(obiekty)} objects, {len(G)} groups, {sum(g["n"] for g in G)//3} triangles, {len(tekstury)} textures, {poz/1e6:.1f} MB, {time.time()-t0:.1f} s')
