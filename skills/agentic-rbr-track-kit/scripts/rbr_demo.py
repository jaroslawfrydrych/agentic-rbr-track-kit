"""Writes a small invented stage (about 700 m: asphalt with kerb and pavement, then gravel) to try the whole pipeline without any downloads.
Usage: rbr_demo.py NEW_EMPTY_FOLDER     Everything in it is made up: it proves that the tools run, not that a stage looks right."""
import json, pathlib, sys, numpy as np, rbr_build

def main(out):
    d = pathlib.Path(out)
    if d.exists() and any(d.iterdir()): sys.exit(f'{d} is not empty')
    for x in ('sources/route', 'model', 'docs', 'tools'): (d/x).mkdir(parents=True)
    E0, N0 = 500000, 500000; rng = np.random.default_rng(1)
    json.dump({'name': 'Kit_Demo', 'track_id': None, 'country': None, 'epsg': 2180, 'origin': [E0, N0], 'bounds': [E0-60, N0-110, E0+760, N0+110], 'raster_res': 10}, open(d/'stage.json', 'w'), indent=1)
    x = np.arange(-60, 760.1, 2.); y = 45*np.sin(x/95); t = np.gradient(y, x); nrm = np.c_[-t, np.ones_like(t)]/np.hypot(1, t)[:, None]; P = np.c_[x, y]
    strip = lambda a, b, s: np.r_[(P+nrm*a)[s], (P+nrm*b)[s][::-1]]   # polygon between two offsets from the centre line
    al, gr = x <= 402, x >= 398
    feats = [('pavement', strip(3, 5, x <= 300)), ('gravel', strip(-2.5, 2.5, gr)), ('asphalt', strip(-3, 3, al))]
    json.dump({'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'properties': {'class': c, 'certainty': 'invented', 'source': 'rbr_demo.py'},
        'geometry': {'type': 'Polygon', 'coordinates': [np.round(np.r_[q, q[:1]]+[E0, N0], 3).tolist()]}} for c, q in feats]}, open(d/'sources/route/surfaces.geojson', 'w'))
    i = (x >= -10) & (x <= 710); np.savetxt(d/'sources/route/line.csv', P[i]+[E0, N0], fmt='%.2f', delimiter=',', header='E,N', comments='')
    q = np.c_[rng.uniform(-60, 760, 700000), rng.uniform(-110, 110, 700000)]; yc = 45*np.sin(q[:, 0]/95); s = (q[:, 1]-yc)/np.hypot(1, 45/95*np.cos(q[:, 0]/95))
    z = 100+3*np.sin(q[:, 0]/120)+.012*q[:, 1]+.12*((s > 3) & (q[:, 0] < 300))*(s < 40)   # 12 cm kerb on the left side
    z += np.where(abs(s) > 8, .4*np.sin(q[:, 0]/17)*np.sin(q[:, 1]/13)*np.clip((abs(s)-8)/20, 0, 1), 0)+rng.normal(0, .02, len(q))
    np.save(d/'model/ground.npy', np.c_[q, z].astype('float32')); print(f'{d}: stage.json, surfaces.geojson, line.csv, ground.npy ({len(q)} points)')
    rbr_build.init(d)   # the Build buttons of the 3D preview work on the demo too

if __name__ == '__main__':
    main(sys.argv[1]) if len(sys.argv) == 2 else sys.exit(__doc__)
