"""Finds visible walls the car can reach that have no collision. The reverse of rbr_check_drive.py.
Usage: rbr_check_walls.py [--reach M] [--tol M]     (after rbr_collision_objects.py)
       rbr_check_walls.py --self-check              synthetic walls, no project needed
Input: model/objects_*.npz, mesh.npz, line.npz, collision_objects.npz; sources/route/walls.csv if present (brake wall, E,N).
Output: list with coordinates and model/check_walls.png (green: reachable, blue: collision, red: wall without collision); exit code 1 when something is missing.
Method: flood fill from the driven line; collision shapes, grown by half a car, stop it. A wall counts when it reaches into 0.25-1.2 m above the ground.
--reach: how far from the line to look, default 30 m, as in the automatic brake wall. --tol: largest gap between wall and shape, default 0.3 m.
Not checked: objects that rbr_collision_objects.py skips by name, walls shorter than 0.6 m, and anything added only in Blender."""
import argparse, csv, glob, os, sys, numpy as np, cv2
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from rbr_check_mesh import height
from rbr_collision_objects import SKIP, TREE, POLE, foot, load_objects, outline, walls, words

CELL, HALF, SHORT = .1, .8, .6            # m: grid, half a car, shortest reported wall
WINDOW, STEP = 200., 100.                 # m of line per grid. ponytail: a place reachable only through ground outside its window is missed; widen WINDOW

def samples(objects, ground):
    """Points to test: (xy, object number, single post or trunk)."""
    P, O, S = [], [], []
    for i, (name, T, _) in enumerate(objects):
        w = words(name)
        if w & SKIP: continue
        T = np.asarray(T, float); f = foot(T, ground(T.reshape(-1, 3)[:, :2].mean(0)[None])[0]+.4)
        if f and (f[1].max() < 1 or w & TREE or w & POLE and f[1].max() < 1.5): P.append(f[0][None]); O.append([i]); S.append([True]); continue
        for a, b, *_ in walls(T, ground):
            n = max(2, int(np.hypot(*(b-a))/CELL)+1); P.append(a+(b-a)*np.linspace(0, 1, n)[:, None]); O.append([i]*n); S.append([False]*n)
    return (np.concatenate(P), np.concatenate(O), np.concatenate(S)) if P else (np.zeros((0, 2)), np.zeros(0, int), np.zeros(0, bool))

def check(objects, ground, line, boxes, soft, reach=30., tol=.3, wall=None, picture=None):
    """Returns a list of (object name, points without collision)."""
    P, O, S = samples(objects, ground); bad = np.zeros(len(P), bool); d = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]; shapes = [outline(b[[0, 1, 3, 4, 6]]) for b in boxes]; views = []
    for s0 in np.arange(0, max(d[-1]-WINDOW+STEP, 1), STEP):
        L = line[(d >= s0) & (d <= s0+WINDOW)]
        if len(L) < 2: continue
        lo = L.min(0)-reach-2; size = np.ceil((L.max(0)+reach+2-lo)/CELL).astype(int); px = lambda p: np.round(((np.asarray(p, float)-lo)/CELL-.5)*16).astype('int32'); grid = lambda v: np.full(size[::-1], v, 'uint8')
        away = grid(1); cv2.polylines(away, [px(L)], False, 0, 1, shift=4); free = cv2.distanceTransform(away, cv2.DIST_L2, 5)*CELL <= reach
        if wall is not None: g = grid(0); cv2.fillPoly(g, [px(wall)], 1, shift=4); free &= g > 0
        solid = grid(0)
        for q in shapes:
            if (q.max(0) > lo).all() and (q.min(0) < lo+size*CELL).all(): cv2.fillPoly(solid, [px(q)], 1, shift=4)
        for x, y, _, r, _ in soft:
            if (np.array([x, y])+r > lo).all() and (np.array([x, y])-r < lo+size*CELL).all(): cv2.circle(solid, tuple(px((x, y)).tolist()), int(r/CELL*16), 1, -1, shift=4)
        gap = cv2.distanceTransform(1-solid, cv2.DIST_L2, 5)*CELL; _, lab = cv2.connectedComponents(((gap > HALF) & free).astype('uint8'), connectivity=4)
        on = np.unique(lab[away == 0]); body = np.isin(lab, on[on > 0]); hit = cv2.distanceTransform((~body).astype('uint8'), cv2.DIST_L2, 5)*CELL <= HALF+.25   # where the side of the car gets
        i = np.floor((P-lo)/CELL).astype(int); k = np.flatnonzero(((i >= 0) & (i < size)).all(1)); c = i[k, 1], i[k, 0]; bad[k] |= hit[c] & (gap[c] > tol); views.append((lo, hit, solid))
    out = []
    for n in np.unique(O[bad]):
        k = bad & (O == n); p = np.unique(P[k].round(2), axis=0)
        e = np.array(list(cKDTree(p).query_pairs(.35)), int).reshape(-1, 2); m, g = connected_components(coo_matrix((np.ones(len(e)), e.T), shape=(len(p),)*2), directed=False)
        out += [(objects[n][0], q) for q in (p[g == j] for j in range(m)) if S[k].any() or np.hypot(*np.ptp(q, 0)) >= SHORT]
    if picture and views:
        lo = np.min([v[0] for v in views], 0); hi = np.max([v[0]+np.array(v[1].shape[::-1])*CELL for v in views], 0); s = min(1/CELL, 6000/max(hi-lo)); im = np.full((*np.ceil((hi-lo)*s).astype(int)[::-1]+1, 3), 255, 'uint8')
        for o, hit, solid in views:
            for m, col in ((hit, (215, 240, 215)), (solid > 0, (170, 90, 20))): y, x = np.nonzero(m); q = ((np.c_[x, y]*CELL+o-lo)*s).astype(int); im[q[:, 1], q[:, 0]] = col
        at = lambda p: np.round((np.asarray(p)-lo)*s).astype('int32'); cv2.polylines(im, [at(line)], False, (200, 0, 200), 1, cv2.LINE_AA)
        for _, q in out:
            for c in at(q): cv2.circle(im, tuple(c.tolist()), 3, (0, 0, 230), -1)
        cv2.imwrite(picture, im[::-1])
    return out

def main(reach, tol):
    from rbr_config import load
    cfg = load(); files = sorted(glob.glob(cfg.path('model/objects_*.npz')))
    if not files: sys.exit('no model/objects_*.npz: nothing to check')
    try: m, line, c = np.load(cfg.path('model/mesh.npz')), np.load(cfg.path('model/line.npz'))['P'][:, :2], np.load(cfg.path('model/collision_objects.npz'))
    except FileNotFoundError as e: sys.exit(f'{e.filename} not found: run rbr_mesh.py, rbr_line.py and rbr_collision_objects.py first')
    V, F = m['V'], m['F']; tree = cKDTree(V[F][:, :, :2].astype(float).mean(1)); near = cKDTree(line); w = cfg.path('sources/route/walls.csv')
    def ground(q): return height(V, F, q, tree)[0]
    objects = [o for o in load_objects(files, line, reach) if near.query(np.r_[o[1].reshape(-1, 3), o[1].mean(1)][:, :2])[0].min() < reach+20]; ok = [o for o in objects if np.isfinite(ground(o[1].reshape(-1, 3))).all()]
    wall = np.array([(float(r['E']), float(r['N'])) for r in csv.DictReader(open(w, encoding='utf-8-sig'))])-cfg.origin if os.path.isfile(w) else None
    out = check(ok, ground, line, c['boxes'], c['soft'], reach, tol, wall, cfg.path('model/check_walls.png'))
    for n in sorted({o[0] for o in objects} - {o[0] for o in ok}): print(f'WARNING not checked, reaches outside the ground mesh: {n}')
    skipped = sorted({n for n, *_ in ok if words(n) & SKIP})
    if skipped: print('not checked, no collision by name:', ', '.join(skipped))
    for n, q in sorted(out, key=lambda x: -np.hypot(*np.ptp(x[1], 0))): a, b = q.min(0)+cfg.origin, q.max(0)+cfg.origin; print(f'NO COLLISION {n}: E{a[0]:.1f}-{b[0]:.1f} N{a[1]:.1f}-{b[1]:.1f}, {near.query(q)[0].min():.1f} m from the line')
    print(f'{len(ok)} objects and instances, {len(out)} reachable walls without collision'); sys.exit(len(out) > 0)

def self_check():
    """Line along y = 0. A covered wall passes, the same wall without its box fails, a wall behind a closed one is out of reach."""
    def sheet(x0, x1, y): a, b = (x0, y), (x1, y); return np.array([((*a, 0), (*b, 0), (*b, 2)), ((*a, 0), (*b, 2), (*a, 2))], float)
    ground = lambda q: np.zeros(len(np.atleast_2d(q))); line = np.c_[np.arange(0, 400, .5), np.zeros(800)]; box = lambda x, y, l, w=.3: [x, y, -.5, l, w, 2.5, 0, 0]
    obj = [('fence', sheet(20, 30, 5), False), ('far_wall', sheet(300, 310, -6), False), ('hidden', sheet(-40, 440, 12), False), ('hedge', sheet(50, 60, 4), False), ('post', np.array([((80, 3, 0), (80.1, 3, 0), (80.1, 3, 2)), ((80, 3, 0), (80.1, 3.1, 2), (80, 3, 2))], float), False)]
    full = np.array([box(25, 5.15, 10), box(305, -6.15, 10), box(200, 9, 500), box(80, 3, .15, .15)], float); none = np.zeros((0, 5)); names = lambda B, s=none: sorted(n for n, _ in check(obj, ground, line, B, s))
    assert names(full) == [], names(full)
    for i, n in enumerate(['fence', 'far_wall', 'hidden', 'post']): assert names(np.delete(full, i, 0)) == [n], (n, names(np.delete(full, i, 0)))
    assert names(np.delete(full, 3, 0), np.array([[80, 3, 0, .3, 1.]])) == []; short = full.copy(); short[0, 3] = 6; short[0, 0] = 23; assert names(short) == ['fence']; print('self-check OK')

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--reach', type=float, default=30); ap.add_argument('--tol', type=float, default=.3); ap.add_argument('--self-check', action='store_true'); a = ap.parse_args()
    self_check() if a.self_check else main(a.reach, a.tol)
