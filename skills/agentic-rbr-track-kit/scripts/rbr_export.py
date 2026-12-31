"""Exports model/stage.blend with the RBR Track Exporter and prints its errors and warnings, then checks the brake wall in the exported .col. Exit code 1 = errors. The scene file is not changed.
Usage: Blender -b model/stage.blend --python-exit-code 1 --python scripts/rbr_export.py -- [--trial] [--to FOLDER]
--trial: quick check with a temporary id and uncompressed textures into model/export/trial; never publish it. Without it: name, track_id and country come from stage.json,
output goes to model/export/stage, or to --to (for example the game folder).
tools/export_extra.py, if the project has it, runs on the scene in memory right before the export (names: lib, cfg, sc, line, out, trial, np, bpy); rbr_lighten.py has ready functions for it."""
import argparse, collections, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, rbr_brake_wall
from rbr_config import load

TRIAL_ID = 9999   # placeholder, not reserved by anybody
ap = argparse.ArgumentParser(prog='rbr_export.py'); ap.add_argument('--trial', action='store_true'); ap.add_argument('--to'); a = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
cfg = load(); sc = bpy.context.scene; ADDON = 'bl_ext.rbr.rbr_track_exporter'
if ADDON not in bpy.context.preferences.addons: sys.exit('RBR Track Exporter is not enabled in this Blender (install 1.0.0-rc.8; do not run with --factory-startup)')
if not bpy.data.filepath: sys.exit('open the scene first: Blender -b model/stage.blend ...')
if a.trial and a.to: sys.exit('--trial always writes to model/export/trial; leave out --to')
if not cfg.name.isascii(): sys.exit(f'stage name {cfg.name!r}: use plain ASCII letters')
if not a.trial:
    if not cfg.track_id: sys.exit('track_id is missing in stage.json: pick a free number from https://www.rallysimfans.hu/rbr/stages.php, or use --trial to test')
    if not (isinstance(cfg.track_id, int) and cfg.track_id > 0): sys.exit(f'track_id {cfg.track_id!r}: a positive whole number is needed')
    if not (isinstance(cfg.country, str) and len(cfg.country) == 2 and cfg.country.isalpha()): sys.exit('country is missing in stage.json: two letters, ISO 3166-1 alpha-2')
out = os.path.abspath(a.to or cfg.path('model/export/'+('trial' if a.trial else 'stage'))); os.makedirs(out, exist_ok=True)
s = sc.rbr_scene_settings; dirs = bpy.context.preferences.addons[ADDON].preferences.export_directories; d = dirs.add(); d.name = 'rbr_kit'; d.directory = out
s.export_to = 'rbr_kit'; s.track_name = ('TRIAL ' if a.trial else '')+cfg.name; s.track_id = TRIAL_ID if a.trial else cfg.track_id; s.compress_textures = not a.trial
if cfg.country: s.country_code = cfg.country.upper()
x = cfg.path('tools/export_extra.py')
if os.path.isfile(x):   # the project's own changes to the exported copy, like tools/scene_extra.py for the scene
    import numpy as np, rbr_scene_lib
    bpy.context.view_layer.update(); exec(compile(open(x, encoding='utf-8').read(), x, 'exec'), dict(lib=rbr_scene_lib, cfg=cfg, sc=sc, line=np.load(cfg.path('model/line.npz')), out=out, trial=a.trial, np=np, bpy=bpy, __file__=x, __name__='export_extra')); print('tools/export_extra.py: done')
bpy.context.view_layer.update(); failed = None
try: result = bpy.ops.rbr.export_track()
except RuntimeError as e: failed = str(e).strip()
else: failed = None if result == {'FINISHED'} else f'exporter returned {result}'
finally: dirs.remove(len(dirs)-1)   # preferences are not saved either
for title, l in (('ERRORS', s.export_errors), ('WARNINGS', s.export_warnings)):
    print(f'== {title} {len(l)}')
    for (m, o), n in collections.Counter((e.message, ' / '.join(x.name for x in (e.object, e.material) if x)) for e in l).most_common(40): print(f'{n} x {m} | {o}')
files = [os.path.join(p, x) for p, _, f in os.walk(out) for x in f]; print(f'{len(files)} files, {sum(map(os.path.getsize, files))/2**20:.1f} MB in {out}')
if failed or s.export_errors: sys.exit(f'export failed: {failed or "see ERRORS above"}')
exported = lambda x: [f for f in files if re.fullmatch(rf'track-{s.track_id}_[MNEO]\.{x}', os.path.basename(f))]   # the letter is the tint set: morning, noon, evening, overcast
if s.brake_wall:   # read back what the game gets
    col = exported('col')
    if not col: sys.exit('no track .col file in the export, the brake wall is not checked')
    if not all([rbr_brake_wall.check(*rbr_brake_wall.read(f), os.path.basename(f)) for f in col]): sys.exit('brake wall is wrong in the exported file, see above')
from rbr_check_export import check_soft
trk = exported('trk'); near = set(sc.objects) | {o for e in sc.objects if e.instance_collection for o in e.instance_collection.all_objects}
want = collections.Counter(o.rbr_object_settings.collision_physics.physics for o in near if o.type == 'EMPTY' and o.rbr_object_settings.soft_collision)
if want and not trk: sys.exit('no .trk file in the export, the soft collisions are not checked')
if want and not all([check_soft(open(f, 'rb').read(), {k: want[k] for k in ('SPECTATOR', 'BENDABLE_TREE')}) for f in trk]): sys.exit('soft collisions are wrong in the exported file, see above')
print(f'export finished: {s.track_name}, id {s.track_id}'+(' (temporary, do not publish)' if a.trial else ''))
