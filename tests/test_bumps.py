"""A bump field wider than a narrow road must leave the bank alone and still move the road.
Usage: python tests/test_bumps.py      (needs scripts/requirements.txt and Blender, like rbr_mesh.py; the stage is invented)"""
import json, os, pathlib, subprocess, sys, tempfile, numpy as np

SCRIPTS = pathlib.Path(__file__).resolve().parents[1]/'skills/agentic-rbr-track-kit/scripts'
HALF = 1.3                                                              # half the road width (m)

def build(d, bumps):
    (d/'sources/route').mkdir(parents=True); (d/'model').mkdir()
    (d/'stage.json').write_text(json.dumps({'name': 'Bump_Test', 'epsg': 2180, 'origin': [0, 0], 'bounds': [-40, -20, 40, 20]}))
    ring = [[-41, -HALF], [41, -HALF], [41, HALF], [-41, HALF], [-41, -HALF]]
    (d/'sources/route/surfaces.geojson').write_text(json.dumps({'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'properties': {'class': 'gravel'}, 'geometry': {'type': 'Polygon', 'coordinates': [ring]}}]}))
    (d/'sources/route/line.csv').write_text('E,N\n'+''.join(f'{x},0\n' for x in range(-38, 39, 4)))
    if bumps: (d/'sources/route/bumps.csv').write_text('E,N,height_m,length_m,width_m,source\n-6,0,-0.06,3,8,test\n0,0,0.06,3,8,test\n6,0,-0.06,3,8,test\n')
    x, y = (a.ravel() for a in np.meshgrid(np.arange(-39.9, 40, .2), np.arange(-19.9, 20, .2)))
    np.save(d/'model/ground.npy', np.c_[x, y, 10+.5*np.clip(abs(y)-HALF, 0, 1.2)].astype('f4'))   # banks 60 cm high on both sides
    for s in ('rbr_classes.py', 'rbr_mesh.py', 'rbr_check_mesh.py'):
        r = subprocess.run([sys.executable, str(SCRIPTS/s)], cwd=d, env={**os.environ, 'RBR_STAGE': str(d/'stage.json')}, capture_output=True, text=True)
        assert r.returncode == 0, f'{s} failed:\n{r.stdout}{r.stderr}'
    with np.load(d/'model/mesh.npz') as m: return m['V'].astype(float)

with tempfile.TemporaryDirectory() as t:
    A, B = (build(pathlib.Path(t)/n, b) for n, b in (('without', False), ('with', True)))
beside = lambda V: (q := V[abs(V[:, 1]) > HALF-.05])[np.lexsort(q.round(3).T)]   # road edge and everything outside it
a, b = beside(A), beside(B); near = lambda V: ((abs(V[:, 0]) < 8) & (abs(V[:, 1]) < 4.5)).sum()
road = B[abs(B[:, 1]) < HALF-.4][:, 2]; road = road-np.median(road)
print(f'edge and bank vertices at the bumps: {near(a)} without, {near(b)} with bumps; bumps on the road {100*road.min():.1f} to {100*road.max():.1f} cm')
assert a.shape == b.shape and np.allclose(a, b, atol=1e-3), 'the bumps changed the bank'
assert road.min() < -.04 and road.max() > .04, 'the bumps are gone from the road'
print('ok')
