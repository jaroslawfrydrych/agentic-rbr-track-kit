"""Renders stills of model/stage.blend into model/views: driver view along the driveline or given cameras. A preview: the game adds its own sky, fog and headlights.
Usage: Blender -b model/stage.blend --python-exit-code 1 --python scripts/rbr_view.py -- [--at 100 250 ...] [--every 200] [--height 1.2] [--back 0] [--mm 24] [--cam NAME,E,N,H,E2,N2,H2,MM ...] [--replay [.55 ...]] [--part 0/3] [--size 1600x1000] [--ground NAME]
--at: metres from the first line point. --every: one frame each so many metres. --back: camera this far behind the point (with --height 4: chase view).
--cam: camera and target in the coordinates of stage.json, H = height above the ground (outside the mesh: above its median height), MM = focal length. --ground: ground object, default "ground".
--replay: every replay camera of the scene, at these fractions of its shot, with a plain stand-in car on the line. --part I/N: only every Nth picture from I, to share the work between N processes."""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Vector
import rbr_scene_lib as lib
from rbr_config import load

ap = argparse.ArgumentParser(prog='rbr_view.py'); ap.add_argument('--at', type=float, nargs='*', default=[]); ap.add_argument('--every', type=float); ap.add_argument('--height', type=float, default=1.2); ap.add_argument('--back', type=float, default=0.)
ap.add_argument('--mm', type=float, default=24.); ap.add_argument('--cam', nargs='*', default=[]); ap.add_argument('--replay', type=float, nargs='*'); ap.add_argument('--part', default='0/1'); ap.add_argument('--ground', default='ground'); ap.add_argument('--size', default='1600x1000'); a = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
cfg = load(); sc = bpy.context.scene; ob = bpy.data.objects.get(a.ground)
if a.cam and not ob: sys.exit(f'no object "{a.ground}": open model/stage.blend or give --ground NAME')
g = lib.Ground(ob) if a.cam else None; mid = float(np.median([(ob.matrix_world @ v.co).z for v in ob.data.vertices])) if a.cam else 0.; shots = []; f = cfg.path('model/line.npz')
if a.replay == []: a.replay = [.55]
drive = a.at or a.every or not a.cam and a.replay is None
if drive or a.replay:
    if not os.path.isfile(f): sys.exit('model/line.npz not found: use --cam')
    ln = np.load(f); P, d = ln['P'], ln['d']; at = lambda s: Vector([float(np.interp(s, d, P[:, i])) for i in range(3)])
    for s in a.at or np.arange(float(ln['start']), float(ln['stop']), a.every or 200) if drive else []:
        if not d[0] <= s <= d[-1]: sys.exit(f'--at {s:g}: the line runs from {d[0]:.0f} to {d[-1]:.0f} m')
        up = Vector((0, 0, a.height)); p = at(max(s-a.back, d[0])); q = at(min(s+12, d[-1])); q = q if (q-p).length > 1 else p+(p-at(s-5)); shots.append((f'line_{s:05.0f}', p+up, q+up*.8, a.mm))
for c in a.cam:
    try: n, *v = c.split(','); e, n1, h, e2, n2, h2, mm = map(float, v)
    except ValueError: sys.exit(f'--cam {c}: need NAME,E,N,H,E2,N2,H2,MM')
    pts = []
    for x, y, z in ((e, n1, h), (e2, n2, h2)):
        x, y = x-cfg.origin[0], y-cfg.origin[1]; k = g.z(x, y)
        if k is None: k = mid; print(f'--cam {n}: no ground under {x+cfg.origin[0]:.1f}, {y+cfg.origin[1]:.1f}, using the median height {mid:.1f}')
        pts.append(Vector((x, y, k+z)))
    shots.append((n, *pts, mm))
marks = sorted((m for m in sc.timeline_markers if m.camera), key=lambda m: m.frame); replay = []
if a.replay:
    if not marks: sys.exit('no replay cameras in the scene: run rbr_cameras.py')
    for i, m in enumerate(marks):
        end = marks[i+1].frame if i+1 < len(marks) else min(sc.frame_end, d[-1])
        for x in a.replay: s = m.frame+x*(end-m.frame); replay.append((f'{m.camera.name}_{s:05.0f}', m.camera, s))
    car = bpy.data.meshes.new('stand_in'); V, F = [], []
    for w, y0, y1, z0, z1 in ((.9, -2, 2, .25, .9), (.65, -.9, 1.5, .9, 1.4)): k = len(V); V += [(x, y, z) for x in (-w, w) for y in (y0, y1) for z in (z0, z1)]; F += [tuple(k+j for j in f) for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))]
    car.from_pydata(V, [], F); car = bpy.data.objects.new('stand_in', car); sc.collection.objects.link(car); car.hide_render = True
try: part, parts = map(int, a.part.split('/')); assert 0 <= part < parts
except (ValueError, AssertionError): sys.exit('--part: need I/N with I from 0 to N-1')
sc.render.engine = 'BLENDER_EEVEE'; sc.eevee.taa_render_samples = 16; sc.render.resolution_x, sc.render.resolution_y = map(int, a.size.lower().split('x')); sc.render.resolution_percentage = 100; sc.view_settings.view_transform = 'Standard'
cam = bpy.data.objects.new('view', bpy.data.cameras.new('view')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_end = 12000; os.makedirs(cfg.path('model/views'), exist_ok=True)
lib.drop_far()   # the Far version stands in the same place as the Near one
sc.timeline_markers.clear()   # replay cameras bound to markers would take over every picture (the scene is not saved)
for n, p, q, mm in shots[part::parts]:
    cam.location = p; cam.rotation_euler = (q-p).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = mm; sc.render.filepath = cfg.path(f'model/views/{n}.png'); bpy.ops.render.render(write_still=True); print('view', sc.render.filepath)
if replay: car.hide_render = False
for n, c, s in replay[part::parts]:
    sc.frame_set(int(s)); e = c.evaluated_get(bpy.context.evaluated_depsgraph_get()); p, t = e.matrix_world.translation.copy(), at(s); car.location = t; car.rotation_euler = (at(min(s+1, d[-1]))-at(max(s-1, d[0]))).to_track_quat('-Y', 'Z').to_euler()
    cam.data = c.data.copy(); cam.data.lens = e.data.lens; aimed = any(k.type == 'TRACK_TO' for k in c.constraints)   # in the game such a camera follows the car
    cam.location = p; cam.rotation_euler = (t+Vector((0, 0, .7))-p).to_track_quat('-Z', 'Y').to_euler() if aimed else e.matrix_world.to_euler(); sc.render.filepath = cfg.path(f'model/views/{n}.png'); bpy.ops.render.render(write_still=True); print('view', sc.render.filepath)
