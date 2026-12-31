"""Shared project configuration: finds and reads stage.json. Standard library only, so it also works inside Blender's Python.
Usage: from rbr_config import load; cfg = load(); cfg.epsg, cfg.origin, cfg.path('model/mesh.npz')
Lookup order: $RBR_STAGE (path to a stage.json), then stage.json in the current directory or any parent."""
import json, os, pathlib, sys
from types import SimpleNamespace

DEFAULT_SURFACES = {  # class -> code stored in rasters/meshes, physical material (exporter MaterialId), driven = car is meant to use it
    'grass':    {'code': 0, 'physical': 'GRASS_HARD_DRY', 'driven': False},
    'asphalt':  {'code': 1, 'physical': 'TARMAC_FINE_CLEAN_DRY', 'driven': True},
    'concrete': {'code': 2, 'physical': 'TARMAC_FINE_CLEAN_DRY', 'driven': True},
    'paving':   {'code': 3, 'physical': 'TARMAC_COARSE_CLEAN_DRY', 'driven': True},
    'pavement': {'code': 4, 'physical': 'TARMAC_FINE_CLEAN_DRY', 'driven': False},
    'gravel':   {'code': 5, 'physical': 'GRAVEL_MEDIUM_SHALLOW_DRY', 'driven': True},
    'dirt':     {'code': 6, 'physical': 'DIRT_MEDIUM_DRY', 'driven': True},
}

AGES = 'new', 'normal', 'worn'
def dirtier(n): return n.replace('_SPRINKLED_', '_COVERED_').replace('_CLEAN_', '_SPRINKLED_') if n.startswith('TARMAC_') else n   # one step more loose dirt
def aged(n, age, tex=None, wear=None):
    """Grip name n on a road of this age. wear: "grip_wear" of stage.json, {age: [textures that get dirtier]}. Without it traffic brings dirt onto all good asphalt of a worn road."""
    if wear is None: return dirtier(n) if age == 'worn' and '_FINE_CLEAN_' in n else n
    return dirtier(n) if tex in wear.get(age, ()) and n.startswith('TARMAC_FINE_') else n
def fallbacks(n, tex=None, wear=None): return {a: n if wear is None else aged(n, a, tex, wear) for a in AGES}   # the one grip outside the maps, per age

def load(path=None):
    p = path or os.environ.get('RBR_STAGE')
    if p: p = pathlib.Path(p).resolve()
    else:
        here = pathlib.Path.cwd().resolve()
        p = next((d/'stage.json' for d in (here, *here.parents) if (d/'stage.json').is_file()), None)
    if not p or not p.is_file(): sys.exit('stage.json not found: run rbr_init.py in the project folder first, or set RBR_STAGE')
    c = json.loads(p.read_text(encoding='utf-8'))
    missing = [k for k in ('name', 'epsg', 'origin', 'bounds') if c.get(k) in (None, [], '')]
    if missing: sys.exit(f'{p}: fill in {", ".join(missing)} (see references/workflow.md, phase 0)')
    e0, n0, e1, n1 = c['bounds']
    if not (e0 < e1 and n0 < n1): sys.exit(f'{p}: bounds must be [Emin, Nmin, Emax, Nmax]')
    c.setdefault('track_id', None); c.setdefault('country', None); c.setdefault('raster_res', 10)
    c['surfaces'] = {**DEFAULT_SURFACES, **c.get('surfaces', {})}
    codes = [s['code'] for s in c['surfaces'].values()]
    if len(set(codes)) != len(codes): sys.exit(f'{p}: two surfaces share one code')
    cfg = SimpleNamespace(**c, root=p.parent, raw=c)
    cfg.path = lambda rel: str(p.parent/rel)
    cfg.local_bounds = (e0-c['origin'][0], n0-c['origin'][1], e1-c['origin'][0], n1-c['origin'][1])
    return cfg

if __name__ == '__main__':
    c = load(); print(json.dumps({k: v for k, v in c.raw.items() if k != 'surfaces'}, indent=1)); print('surfaces:', ', '.join(c.surfaces))
