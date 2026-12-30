"""Turns a picture of road edges (a map layer with thin dark lines) into closed areas, and draws surfaces over an orthophoto to check them by eye.
Usage: rbr_outlines.py EDGES.png [EDGES2.png ...] [--px 10] [--dark 170] [--join .3] [--least 2] [--speck 3]
       rbr_outlines.py --show ORTHO OUT.jpg E,N,HALF_WIDTH,PIXELS_PER_M [next window ...] [--surfaces FILE.geojson]
       rbr_outlines.py --self-test
First form. Pictures need a world file and the project EPSG. --px: cells per metre. --dark: grey below this is a line. --join: closes gaps up to so many metres, for dashed lines; a strip narrower than that is lost. --least: areas under so many m2 go to
their neighbour. --speck: drops loose marks shorter than so many metres, such as letters.
  sources/route/closures.csv, if present: column points, lines "E N;E N;..." that close an outline where the map has none (tree crowns, the end of the layer).
  sources/route/area_classes.csv, if present: E,N,class; a point inside an area gives it a surface class. Two classes in one area = the outline leaks there: add a closure.
Output: model/outlines.geojson, areas with a class, in the form rbr_classes.py reads (check it, then copy it to sources/route/surfaces.geojson); model/outlines.csv with every area, so that you see what still has no class.
Second form: windows round the points E,N side by side, borders of surfaces.geojson with the class name. Dashed = property certainty is not "certain"."""
import argparse, csv, json, os, sys, numpy as np, cv2
from scipy.ndimage import distance_transform_edt

def areas(line, least):
    """Label picture (0, 1, 2...) of the areas between lines; a border runs along the middle of its line. least in cells."""
    n, l, s, _ = cv2.connectedComponentsWithStats(1-line, connectivity=4); small = s[:, 4] < least; small[0] = True; l[small[l]] = 0
    if not l.any(): sys.exit('no closed area: check --dark, --join and closures.csv')
    i = distance_transform_edt(l == 0, return_distances=False, return_indices=True); return np.unique(l[tuple(i)], return_inverse=True)[1].reshape(l.shape).astype('int32')

def widen(line, gap):
    """Lines thick enough to close gaps of so many cells. Only widened, not thinned again: areas() puts the border in the middle anyway, and thinning would open a gap in a thin line again."""
    k = 2*int(np.ceil(gap/2))+1; return cv2.dilate(line, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))

def rings(m):
    """Polygons of a mask as [[outer, hole, ...], ...] in cell corners."""
    big = cv2.copyMakeBorder(np.repeat(np.repeat(m.astype('uint8'), 2, 0), 2, 1), 1, 1, 1, 1, cv2.BORDER_CONSTANT); C, h = cv2.findContours(big, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE); out = {}
    ring = lambda c: (cv2.approxPolyDP(c, 1.5, True)[:, 0]-.5)/2   # doubled picture: the outline is at most a quarter of a cell from the true border, then simplified by 0.75 cell
    for i, c in enumerate(C):
        if h[0, i, 3] < 0 and len(ring(c)) > 2: out[i] = [ring(c)]
    for i, c in enumerate(C):
        if h[0, i, 3] in out and len(ring(c)) > 2: out[h[0, i, 3]].append(ring(c))
    return list(out.values())

def points(text, where):
    try: p = np.array([[float(v) for v in q.split()] for q in text.split(';') if q.strip()]).reshape(-1, 2)
    except (ValueError, AttributeError): sys.exit(f'{where}: points must be "E N;E N;..."')
    return p

def rows(path, *cols):
    if not os.path.isfile(path): return []
    with open(path, encoding='utf-8-sig', newline='') as f: R = list(csv.DictReader(f))
    if R and set(cols)-set(R[0]): sys.exit(f'{path}: needs the columns {",".join(cols)}')
    return R

def make(a):
    from rbr_config import load
    from rbr_surface import load_ortho
    cfg = load(); x0, y0, x1, y1 = cfg.local_bounds; R = a.px; W, H = round((x1-x0)*R), round((y1-y0)*R)
    if W*H > 4e8: sys.exit(f'raster {W} x {H} is too big for memory: lower --px')
    line, seen = np.zeros((H, W), 'uint8'), np.zeros((H, W), bool); cell = lambda p: np.round((np.asarray(p, float)-cfg.origin-(x0, y1))*(R, -R)).astype('int32')
    for f in a.edges:   # the darkest pixel of a cell counts, so that thin lines survive
        im, w, n, sx, sy = load_ortho(f, cfg); k = int(np.ceil(max(sx, sy)*R)); im = np.repeat(np.repeat(im, k, 0), k, 1); sx /= k; sy /= k   # pixels bigger than a cell fill all their cells
        r, c = ((y1-(n-(np.arange(im.shape[0])+.5)*sy))*R).astype(int), ((w+(np.arange(im.shape[1])+.5)*sx-x0)*R).astype(int)
        i, j = np.nonzero(im < a.dark); i, j = r[i], c[j]; k = (i >= 0) & (i < H) & (j >= 0) & (j < W); line[i[k], j[k]] = 1
        seen[max(r[0], 0):max(r[-1]+1, 0), max(c[0], 0):max(c[-1]+1, 0)] = True
    if not line.any(): sys.exit('no dark line inside the bounds of stage.json: check the coordinate system and --dark')
    line = widen(line, a.join*R)
    n, l, s, _ = cv2.connectedComponentsWithStats(line, connectivity=8); keep = np.maximum(s[:, 2], s[:, 3]) > a.speck*R; keep[0] = False; line = keep[l].astype('uint8')
    for i, r in enumerate(rows(cfg.path('sources/route/closures.csv'), 'points')): cv2.polylines(line, [cell(points(r['points'], f'closures.csv row {i+1}'))], False, 1, 2)
    edge = seen ^ cv2.erode(seen.astype('uint8'), np.ones((3, 3), 'uint8'), borderValue=1).astype(bool); line[edge] = 1   # where the layer ends an area ends too, instead of running into the unknown
    L = areas(line, a.least*R*R); n = L.max()+1; size = np.bincount(L.ravel())/R/R; cls, bad = {}, 0
    for r in rows(cfg.path('sources/route/area_classes.csv'), 'E', 'N', 'class'):
        x, y = cell((float(r['E']), float(r['N'])))
        if r['class'] not in cfg.surfaces: sys.exit(f'area_classes.csv: class {r["class"]!r} is not in cfg.surfaces ({", ".join(cfg.surfaces)})')
        if not (0 <= x < W and 0 <= y < H): sys.exit(f'area_classes.csv: {r["E"]}, {r["N"]} is outside the bounds')
        i = int(L[y, x])
        if cls.setdefault(i, r['class']) != r['class']: bad += 1; print(f'ERROR {r["E"]}, {r["N"]}: {r["class"]} lies in the same area as {cls[i]}: the outline leaks, add a line to closures.csv')
    F = []; C = np.zeros((n, 2)); yy, xx = np.indices(L.shape, 'int32'); C[:, 0] = np.bincount(L.ravel(), xx.ravel())/size/R/R; C[:, 1] = np.bincount(L.ravel(), yy.ravel())/size/R/R; del yy, xx
    world = lambda p: (np.asarray(p, float)/(R, -R)+(x0, y1)+cfg.origin).round(3)
    for i, c in sorted(cls.items(), key=lambda q: -size[q[0]]):   # large first: later features win in rbr_classes
        P = [[np.vstack([world(r), world(r[:1])]).tolist() for r in poly] for poly in rings(L == i)]; F.append({'type': 'Feature', 'properties': {'class': c, 'certainty': 'derived', 'source': ', '.join(map(os.path.basename, a.edges))}, 'geometry': {'type': 'MultiPolygon', 'coordinates': P}})
    os.makedirs(cfg.path('model'), exist_ok=True)
    with open(cfg.path('model/outlines.geojson'), 'w', encoding='utf-8') as f: json.dump({'type': 'FeatureCollection', 'crs': {'type': 'name', 'properties': {'name': f'urn:ogc:def:crs:EPSG::{cfg.epsg}'}}, 'features': F}, f)
    with open(cfg.path('model/outlines.csv'), 'w', encoding='utf-8') as f:
        f.write('E,N,m2,class\n')   # centre of the area; in a bent area it can lie outside: move the point before you copy it to area_classes.csv
        for i in np.argsort(-size): e, m = world(C[i]); f.write(f'{e:.1f},{m:.1f},{size[i]:.0f},{cls.get(int(i), "")}\n')
    print(f'{n} areas, {len(cls)} with a class ({sum(size[i] for i in cls):.0f} m2), {bad} contradictions -> model/outlines.geojson, model/outlines.csv')
    if bad: sys.exit(1)

def show(a):
    from rbr_config import load
    from rbr_surface import load_ortho
    cfg = load(); ortho, out, *win = a.show; src = a.surfaces or cfg.path('sources/route/surfaces.geojson')
    if not win: sys.exit('--show ORTHO OUT.jpg needs at least one window E,N,HALF_WIDTH,PIXELS_PER_M')
    if 'sources' in os.path.abspath(out).split(os.sep): sys.exit('do not write into sources/')
    if not os.path.isfile(src): sys.exit(f'{src}: no such file')
    im, w, n, sx, sy = load_ortho(ortho, cfg); col = cv2.imread(ortho); im = col if col is not None and col.shape[:2] == im.shape else cv2.cvtColor(im, cv2.COLOR_GRAY2BGR); F = json.load(open(src, encoding='utf-8'))['features']; tiles = []
    for k in win:
        try: e, m, half, z = map(float, k.split(','))
        except ValueError: sys.exit(f'{k}: need E,N,HALF_WIDTH,PIXELS_PER_M')
        x, y = np.array((e, m))-cfg.origin; S = round(2*half*z); T = np.float32([[1/z/sx, 0, (x-half-w)/sx], [0, 1/z/sy, (n-y-half)/sy]]); t = cv2.warpAffine(im, T, (S, S), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
        for f in F:
            g = f['geometry']; p = f['properties']; sure = p.get('certainty') in (None, 'certain', 'measured'); c = (0, 0, 255) if sure else (0, 200, 255)
            for poly in [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']:
                for r in poly:
                    q = (np.array([v[:2] for v in r], float)-(e-half, m+half))*(z, -z)
                    if (q.max(0) < 0).any() or (q.min(0) > S).any(): continue
                    if sure: cv2.polylines(t, [q.round().astype('int32')], True, c, 2, cv2.LINE_AA)
                    else:
                        for u, v in zip(q, np.roll(q, -1, 0)):
                            j = max(1, int(np.hypot(*(v-u))/8)); h = u+(v-u)*np.linspace(0, 1, 2*j+1)[:, None]
                            for b in range(0, 2*j, 2): cv2.line(t, h[b].round().astype(int).tolist(), h[b+1].round().astype(int).tolist(), c, 2, cv2.LINE_AA)
                    v = q[((q > 0) & (q < S)).all(1)]
                    if len(v): cv2.putText(t, str(p.get('class')), (int(min(v[0][0]+6, S-90)), int(max(v[0][1]-6, 14))), 0, .5, (0, 0, 0), 3, cv2.LINE_AA); cv2.putText(t, str(p.get('class')), (int(min(v[0][0]+6, S-90)), int(max(v[0][1]-6, 14))), 0, .5, c, 1, cv2.LINE_AA)
        tiles.append(t)
    h = max(t.shape[0] for t in tiles); sheet = np.hstack([cv2.copyMakeBorder(t, 0, h-t.shape[0], 0, 8, cv2.BORDER_CONSTANT) for t in tiles])
    if not cv2.imwrite(out, sheet): sys.exit(f'cannot write {out}')
    print(out, sheet.shape[1::-1])

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('edges', nargs='*'); ap.add_argument('--show', nargs='+'); ap.add_argument('--surfaces'); ap.add_argument('--self-test', action='store_true')
    for n, d in (('px', 10.), ('dark', 170.), ('join', .3), ('least', 2.), ('speck', 3.)): ap.add_argument('--'+n, type=float, default=d)
    a = ap.parse_args()
    if a.self_test:
        t = np.zeros((100, 100), 'uint8'); t[:, 48:52] = 1; o = areas(t, 4); assert o.max() == 1 and abs((o[50] == o[50, 0]).sum()-50) <= 1
        t = np.zeros((100, 100), 'uint8'); t[50] = 1; t[50, 5::12] = t[50, 6::12] = t[50, 7::12] = 0; o = areas(widen(t, 3), 4); assert o.max() == 1 and abs((o[:, 50] == o[0, 50]).sum()-50) <= 1   # dashed line, one cell thin
        m = np.zeros((40, 40), bool); m[5:35, 5:35] = True; m[15:25, 15:25] = False; (r,) = rings(m); assert len(r) == 2 and abs(cv2.contourArea(r[0].astype('float32'))-900) < 40 and abs(cv2.contourArea(r[1].astype('float32'))-100) < 25
        print('self-test ok')
    elif a.show and len(a.show) > 1: show(a)
    elif a.edges and min(a.px, a.join, a.least) > 0: make(a)
    else: sys.exit(__doc__)
