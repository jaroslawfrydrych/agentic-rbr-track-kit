"""Builds model/stage.blend from every file of the data contract that exists (see references/scripts.md). Needs only model/mesh.npz; model/line.npz adds the driveline.
Usage: Blender -b --python-exit-code 1 --python scripts/rbr_scene.py -- [--no-stage] [--near 60] [--clock FILE.blend]   (from the project folder, never with --factory-startup)
--no-stage: surroundings only, without driveline, Car Location and brake wall. --near: metres from the driven area that get a drivable collision, used only without surface.npz.
--clock: .blend with START_CLOCK* objects. tools/scene_extra.py, if present, runs before saving with these names: lib, cfg, sc, ob (ground), ground, line, stage, np, bpy.
The scene is built from zero every time: shadows are lost, so run rbr_shadows.py last."""
import argparse, csv, glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
import rbr_scene_lib as lib
from rbr_config import load

ap = argparse.ArgumentParser(prog='rbr_scene.py'); ap.add_argument('--no-stage', action='store_true'); ap.add_argument('--near', type=float, default=60.); ap.add_argument('--clock')
a = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []); cfg = load(); stage = not a.no_stage
PLAIN = {'grass': (.33, .4, .2), 'asphalt': (.33, .33, .34), 'concrete': (.55, .54, .51), 'paving': (.5, .46, .43), 'pavement': (.6, .59, .57), 'gravel': (.55, .5, .42), 'dirt': (.4, .32, .24)}   # placeholders, not measured


def npz(rel, need=()):
    if not os.path.isfile(cfg.path(rel)): return None
    d = np.load(cfg.path(rel)); miss = [k for k in need if k not in d.files]
    if miss: sys.exit(f'{rel}: missing {", ".join(miss)}')
    return d


me_, ln, sf = npz('model/mesh.npz', 'VF'), npz('model/line.npz', ('P', 'd', 'start', 'finish', 'stop')), npz('model/surface.npz', ('uv', 'color', 'mat', 'materials'))
if me_ is None: sys.exit('model/mesh.npz not found: run rbr_mesh.py first')
if stage and ln is None: sys.exit('model/line.npz not found: run rbr_line.py first, or use --no-stage')
J = json.load(open(cfg.path('model/materials.json'), encoding='utf-8')) if os.path.isfile(cfg.path('model/materials.json')) else {}
GRIP = {}
if os.path.isfile(cfg.path('model/grip.json')):
    GRIP = json.load(open(cfg.path('model/grip.json'), encoding='utf-8')); late = [n for n in GRIP if os.path.isfile(f := cfg.path(f'model/textures/{n}.png')) and os.path.getmtime(f) > os.path.getmtime(cfg.path('model/grip.json'))]
    if late: sys.exit(f'model/grip.json is older than the textures {", ".join(late)}: run rbr_grip.py')
if os.path.isfile(f := cfg.path('sources/route/grip_paint.json')) and (not GRIP or os.path.getmtime(f) > os.path.getmtime(cfg.path('model/grip.json'))): sys.exit('sources/route/grip_paint.json (cells painted by hand) is not in model/grip.json yet: run rbr_grip.py')
sc = lib.new_scene(cfg.name); plain = set()


def picture(file, base):
    f = cfg.path('model/textures/'+(file or base+'.png'))
    if file or os.path.isfile(f): return lib.image(f)
    plain.add(base); return lib.plain_image('plain_'+base, PLAIN.get(base, (.6, .6, .58)))


def has_alpha(im):
    if im.channels < 4: return False
    p = np.empty(len(im.pixels), 'float32'); im.pixels.foreach_get(p); return bool(p[3::4].min() < .99)


def make(name, ground):
    """Material from its entry in materials.json (full name, name without block, class) with defaults. Ground names are '<class>.<variant>_<near|any|far>'."""
    if name in bpy.data.materials: return bpy.data.materials[name]
    base, _, blk = name.rpartition('_') if name.endswith(('_near', '_any', '_far')) else (name, '', 'near' if name.endswith('.collision') else 'any'); cls, _, var = base.partition('.')
    j = {**J.get(cls, {}), **J.get(base, {}), **J.get(name, {})}; typ, block = j.get('type', 'GEOM_BLOCK'), j.get('block', blk.upper()); t2 = j.get('texture2')
    if typ == 'OBJECT_BLOCK' and block == 'ANY': block = 'BOTH'
    if ground and not t2 and var and os.path.isfile(cfg.path(f'model/textures/{cls}_{var}.png')): t2 = f'{cls}_{var}.png'
    im = picture(j.get('texture'), cls if ground else base); own = cfg.raw.get('grip_fallback', {}).get(lib.grip_name(im)) or cfg.surfaces.get(cls, {}).get('physical', 'TARMAC_FINE_CLEAN_DRY'); phys = j.get('physical') or own
    return lib.material(name, im, lib.image(cfg.path('model/textures/'+t2)) if t2 else None, typ, block, ground and block == 'NEAR', phys, j.get('alpha', has_alpha(im)), sway=typ == 'OBJECT_BLOCK', grip=GRIP if phys == own else {}, wear=cfg.raw.get('grip_wear'), clamp=j.get('clamp', False))   # another "physical" in materials.json means one grip everywhere, no maps


# --- ground
V, F = me_['V'], me_['F']; dist = me_['dist'] if 'dist' in me_.files else np.zeros(len(F), 'float32'); names = {s['code']: k for k, s in cfg.surfaces.items()}
if 'cls' in me_.files: cls = me_['cls'].astype(int)
else: sys.exit('model/mesh.npz: missing cls')
if set(np.unique(cls)) - set(names): sys.exit(f'model/mesh.npz: class codes {sorted(set(np.unique(cls))-set(names))} are not in stage.json')
if sf is not None:
    if len(sf['mat']) != len(F): sys.exit(f'model/surface.npz has {len(sf["mat"])} faces, mesh.npz {len(F)}: run the surface step again')
    mats, mat, kw = [str(x) for x in sf['materials']], sf['mat'], dict(uv=sf['uv'], uv2=sf['uv2'] if 'uv2' in sf.files else None, color=sf['color'])
else:
    lab = np.array([names[c] for c in range(max(names)+1) if c in names]); order = {c: i for i, c in enumerate(sorted(names))}; lab = [names[c] for c in sorted(names)]
    key = np.array([order[c] for c in cls])*2+(dist > a.near); u, mat = np.unique(key, return_inverse=True); mats, kw = [lab[k//2]+('_any' if k % 2 else '_near') for k in u], {}
me = lib.mesh('ground', V, F, [make(x, True) for x in mats], mat, **kw)
me.attributes.new('dist_m', 'FLOAT', 'FACE').data.foreach_set('value', dist.astype('float32')); me.attributes.new('cls', 'INT', 'FACE').data.foreach_set('value', cls.astype('int32'))
if 'kerb' in me_.files: me.attributes.new('kerb', 'INT', 'FACE').data.foreach_set('value', me_['kerb'].astype('int32'))   # rbr_shadows.py darkens the road at the foot of the sides (1)
ob = lib.add_object('ground', me); ground = lib.Ground(ob); area = {}; T = V[F][..., :2].astype(float); sz = abs(np.cross(np.c_[T[:, 1]-T[:, 0], 0*cls], np.c_[T[:, 2]-T[:, 0], 0*cls])[:, 2])/2
for c in np.unique(cls):
    if cfg.surfaces[names[c]]['driven']: p = cfg.surfaces[names[c]]['physical']; k = 'SNOW' if 'SNOW' in p or 'ICE' in p else 'TARMAC' if p.startswith(('TARMAC', 'COBBLE', 'SETT')) else 'GRAVEL'; area[k] = area.get(k, 0)+sz[cls == c].sum()
if area: sc.rbr_scene_settings.surface = max(area, key=area.get)
print(f'ground: {len(F)} triangles, {len(mats)} materials, stage surface {sc.rbr_scene_settings.surface}')

# --- objects
for f in sorted(glob.glob(cfg.path('model/objects_*.npz'))):
    g = os.path.basename(f)[8:-4]; d = npz(f'model/objects_{g}.npz', ('V', 'F', 'mat', 'materials', 'obj', 'names')); on, mn = [str(x) for x in d['names']], [str(x) for x in d['materials']]; protos = [str(x) for x in d['protos']] if 'protos' in d.files else []; made = {}
    if set(protos)-set(on): sys.exit(f'{f}: protos without geometry: {sorted(set(protos)-set(on))}')
    for i, n in enumerate(on):
        w = np.flatnonzero(d['obj'] == i)
        if not len(w): continue
        vi, fi = np.unique(d['F'][w], return_inverse=True); um, mi = np.unique(d['mat'][w], return_inverse=True)
        made[n] = lib.mesh(n, d['V'][vi], fi.reshape(-1, 3), [make(mn[k], False) for k in um], mi, d['uv'][w] if 'uv' in d.files else None, color=d['color'][w] if 'color' in d.files else None, sway=d['sway'][vi] if 'sway' in d.files else None)
        if n not in protos: lib.add_object(n, made[n], coll=g)
    inst = d['inst'] if 'inst' in d.files else []
    for k in inst: n = protos[int(k[0])]; lib.add_object(n, made[n], k[1:4], k[4], k[5], g)
    print(f'objects {g}: {len(on)-len(protos)} objects, {len(inst)} instances of {len(protos)}')

# --- collisions: `kind` is an index into the optional array `kinds` of exporter physics names
d = npz('model/collision_objects.npz'); B = S = P = ()
if d is not None:
    kinds = [str(x) for x in d['kinds']] if 'kinds' in d.files else ['METAL_BARRIER', 'TREE', 'METAL_POLE', 'SPECTATOR']; B = d['boxes'] if 'boxes' in d.files else []; S = d['soft'] if 'soft' in d.files else []; P = d['bushes'] if 'bushes' in d.files else []
    for i, b in enumerate(B):
        if not 0 <= int(b[7]) < len(kinds): sys.exit(f'collision_objects.npz: box {i} has kind {b[7]:g}, only {len(kinds)} kinds: {kinds}')
        lib.static_box(str(i), *b[:7], kinds[int(b[7])])
    for i, s in enumerate(S): lib.soft_collision(str(i), *s)
    # every soft box counts as one shape mesh of its own, trunks share theirs: over the limit only the bushes nearest to the line get one
    room = max(0, lib.SHAPE_MESHES-200-len({(*np.round(b[3:6], 2), b[7]) for b in B})-len(S)); order = range(len(P))   # 200 kept for interactive objects and scene_extra
    if len(P) > room and ln is not None: order = np.argsort([np.hypot(*(ln['P'][:, :2]-p[:2]).T).min() for p in P])
    soft = set(np.array(order[:room], int).tolist())
    for i, (x, y, z, r, h) in enumerate(P): h = max(.1, round(h, 1)); lib.static_box(f'bush_{i}', x, y, z-.2, .2, .2, h+.2, physics='BENDABLE_TREE'); i in soft and lib.soft_collision(f'bush_{i}', x, y, z, r, h)   # equal trunks share a mesh
    print(f'collisions: {len(B)} boxes, {len(S)} soft, {len(P)} bushes (trunk), {len(soft)} of them with a soft box')

# --- stage
line = ln['P'] if ln is not None else None
if stage:
    hard = lib.Ground(ob, True); o, car = lib.driveline(ln['P'], ln['d'], float(ln['start']), float(ln['finish']), float(ln['stop'])); w = cfg.path('sources/route/walls.csv')
    if os.path.isfile(w): W = np.array([(float(r['E']), float(r['N'])) for r in csv.DictReader(open(w, encoding='utf-8-sig'))])-cfg.origin
    else: W = lib.brake_wall_from_line(ln['P'], hard)
    lib.brake_wall(W, hard, ln['P'], B, S)
    if a.clock:   # right-hand side of the start line, 3.6 m from the axis (one site)
        p = np.array([np.interp(float(ln['start']), ln['d'], ln['P'][:, i]) for i in range(3)]); r = car.rotation_euler.z; x, y = p[:2]+3.6*np.array([np.cos(r), np.sin(r)]); z = ground.z(x, y); lib.start_clock(a.clock, x, y, p[2] if z is None else z, r)
x = cfg.path('tools/scene_extra.py')
if os.path.isfile(x): exec(compile(open(x, encoding='utf-8').read(), x, 'exec'), dict(lib=lib, cfg=cfg, sc=sc, ob=ob, ground=ground, line=line, stage=stage, np=np, bpy=bpy, __file__=x, __name__='scene_extra')); print('tools/scene_extra.py: done')
if os.path.isfile(f := cfg.path('model/conditions.json')): import rbr_conditions; rbr_conditions.apply(cfg.path('model/textures'), f)
if plain: print('plain colours, no texture in model/textures:', ', '.join(sorted(plain)))
bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_as_mainfile(filepath=cfg.path('model/stage.blend'), compress=True); print('saved', cfg.path('model/stage.blend'))
