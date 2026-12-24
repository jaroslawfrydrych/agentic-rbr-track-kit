"""Draws surfaces.geojson into a raster of surface classes.
Usage: rbr_classes.py [surfaces.geojson]     default: sources/route/surfaces.geojson of the project
Input: Polygon/MultiPolygon features in the project EPSG with property "class" (a key of cfg.surfaces). Later features win; uncovered = grass.
Output: model/classes.npz (cls uint8, row 0 = north, cell 1/raster_res m, names, codes), model/classes.png (preview, north up, driving line in red).
A pixel belongs to a polygon when its centre is inside, so edges are not widened."""
import csv, json, os, re, sys, numpy as np, cv2
from rbr_config import load

COLOR = {'grass': (70, 150, 75), 'asphalt': (105, 105, 105), 'concrete': (200, 205, 200), 'paving': (80, 150, 230), 'pavement': (165, 200, 225), 'gravel': (60, 130, 190), 'dirt': (40, 80, 125)}  # BGR

def grid(cfg):
    """x of the west edge, y of the north edge, columns, rows, cells per metre."""
    x0, y0, x1, y1 = cfg.local_bounds; R = cfg.raster_res; W, H = round((x1-x0)*R), round((y1-y0)*R)
    # ponytail: the whole stage is one raster in memory; cut it into tiles if a lower raster_res is not good enough
    if W*H > 4e8: sys.exit(f'raster {W} x {H} is too big for memory: lower raster_res in stage.json (now {R}) or tighten bounds')
    return x0, y1, W, H, R

def fill(rings, W, H):
    """Even-odd fill at pixel centres. rings = arrays of (col, row) in pixels. Returns (mask, row offset, column offset) for the touched part, or None."""
    a = np.concatenate(rings); b = np.concatenate([np.roll(r, -1, 0) for r in rings])
    c0, r0 = np.clip(np.floor(a.min(0)).astype(int), 0, (W, H)); c1, r1 = np.clip(np.ceil(a.max(0)).astype(int)+1, 0, (W, H))
    if c0 >= c1 or r0 >= r1: return None
    t = np.zeros((r1-r0, c1-c0+1), 'uint8')
    for (xa, ya), (xb, yb) in zip(a, b):
        if ya > yb: xa, ya, xb, yb = xb, yb, xa, ya
        r = np.arange(max(int(np.ceil(ya-.5)), r0), min(int(np.ceil(yb-.5)), r1))
        if len(r): t[r-r0, np.clip(np.ceil(xa+(r+.5-ya)*(xb-xa)/(yb-ya)-.5).astype(int), c0, c1)-c0] ^= 1
    return np.bitwise_xor.accumulate(t, 1)[:, :-1] > 0, r0, c0

def main(src):
    cfg = load(); x0, y1, W, H, R = grid(cfg); src = src or cfg.path('sources/route/surfaces.geojson')
    if not os.path.isfile(src): sys.exit(f'{src} not found: draw the surfaces first (see references/workflow.md)')
    d = json.load(open(src, encoding='utf-8')); crs = re.search(r'EPSG:+(?:[\d.]*:)?(\d+)', json.dumps(d.get('crs') or ''))
    if crs and int(crs[1]) != cfg.epsg: sys.exit(f'{src} is in EPSG:{crs[1]}, the project uses EPSG:{cfg.epsg}: reproject it first')
    K = np.full((H, W), cfg.surfaces['grass']['code'], 'uint8'); out = 0
    for i, f in enumerate(d['features']):
        c, g = (f.get('properties') or {}).get('class'), f.get('geometry') or {}
        if c not in cfg.surfaces: sys.exit(f'feature {i}: class {c!r} is not in cfg.surfaces ({", ".join(cfg.surfaces)})')
        if g.get('type') not in ('Polygon', 'MultiPolygon'): sys.exit(f'feature {i} ({c}): geometry {g.get("type")}, expected Polygon or MultiPolygon')
        for poly in [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']:
            m = fill([(np.array([q[:2] for q in r], float)-cfg.origin-(x0, y1))*(R, -R) for r in poly], W, H)
            if m is None: out += 1; print(f'WARNING feature {i} ({c}) lies outside the bounds; first point {poly[0][0]}'); continue
            m, r, k = m; K[r:r+m.shape[0], k:k+m.shape[1]][m] = cfg.surfaces[c]['code']
    if out and out == len(d['features']): sys.exit('every feature is outside the bounds: check the coordinate system')
    names = list(cfg.surfaces); codes = [cfg.surfaces[n]['code'] for n in names]
    np.savez_compressed(cfg.path('model/classes.npz'), cls=K, names=np.array(names), codes=np.array(codes))
    lut = np.full((256, 3), 255, 'uint8')
    for n, c in zip(names, codes): lut[c] = COLOR.get(n, tuple(np.random.default_rng(c).integers(60, 230, 3)))
    s = min(1, 4000/max(W, H)); im = lut[cv2.resize(K, (max(1, int(W*s)), max(1, int(H*s))), interpolation=cv2.INTER_NEAREST)]
    if os.path.isfile(cfg.path('sources/route/line.csv')):
        p = read_line(cfg); cv2.polylines(im, [np.round((p-(x0, y1))*(R*s, -R*s)).astype('int32')], False, (0, 0, 230), 2, cv2.LINE_AA)
    cv2.imwrite(cfg.path('model/classes.png'), im)
    print(f'{W} x {H} cells of {1/R:g} m;', ', '.join(f'{n} {(K == c).sum()/R/R:.0f} m2' for n, c in zip(names, codes) if (K == c).any()), '-> model/classes.npz, model/classes.png')

def read_csv(path, *cols):
    """Numeric columns of a CSV as an (n, len(cols)) array; a clear error when a column or a number is missing."""
    with open(path, encoding='utf-8-sig', newline='') as f: rows = list(csv.DictReader(f))
    try: return np.array([[float(r[c]) for c in cols] for r in rows], float).reshape(-1, len(cols))
    except (KeyError, TypeError, ValueError) as e: sys.exit(f'{path}: needs numeric columns {",".join(cols)} ({type(e).__name__}: {e})')

def read_line(cfg):
    """The hand-made driving line in local coordinates, without repeated points."""
    path = cfg.path('sources/route/line.csv')
    if not os.path.isfile(path): sys.exit(f'{path} not found: draw the driving line first (header E,N)')
    p = read_csv(path, 'E', 'N')-cfg.origin
    if len(p): p = p[np.r_[True, np.hypot(*np.diff(p, axis=0).T) > .01]]
    if len(p) < 4: sys.exit(f'{path}: at least 4 different points are needed')
    return p

if __name__ == '__main__':
    m, r, c = fill([np.array([(1, 1), (9, 1), (9, 9), (1, 9)], float), np.array([(3, 3), (5, 3), (5, 5), (3, 5)], float)], 20, 20); assert m.sum() == 60   # 8 x 8 square with a 2 x 2 hole
    if len(sys.argv) > 2 or '-h' in sys.argv or '--help' in sys.argv: sys.exit(__doc__)
    main(sys.argv[1] if len(sys.argv) == 2 else None)
