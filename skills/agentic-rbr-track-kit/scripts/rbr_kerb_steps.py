"""Height of the step (kerb) along the edges of driven surfaces, from sources/route/surfaces.geojson and model/ground.npy, averaged in windows.
Usage: rbr_kerb_steps.py OUT.csv [--window 20] [--min-points 40] [--ground model/ground.npy] [--surfaces sources/route/surfaces.geojson]
Output: feature,driven,other,from_m,to_m,E,N,step_cm,stat_error_cm,scatter_cm,points. from_m/to_m run along the ring of polygon number `feature`
(from 0); E,N is the middle of the window. A positive step = the ground beside the driven surface is higher.
Model: z = a + b*s + slope_inside*u + slope_outside*u + step*(u>0), with 0.25 < |u| < 1.2 m from the edge.
It is the MEAN of a window, NOT one kerb stone: dropped kerbs, grass and parked cars lower or blur it. Draw the edge exactly: measured on one site,
edges about 0.2-0.5 m off gave a median of 5 cm where exact edges gave 10.5 cm.
Edges between two driven surfaces are measured once, seen from the later polygon."""
import argparse, json, sys, numpy as np
DS, GAP, FAR = .1, .25, 1.2

def step(s, u, z):
    """Robust fit (tolerates grass and leaves): step, statistical error, scatter, all in metres."""
    H = (u > 0)*1.; A = np.c_[np.ones_like(u), s-s.mean(), u*(1-H), u*H, H]; w = np.ones_like(u)
    for _ in range(8):
        c = np.linalg.lstsq(A*w[:, None], z*w, rcond=None)[0]; r = z-A@c; sg = 1.4826*np.median(abs(r))+1e-4; w = np.sqrt(np.minimum(1, 1.5*sg/np.maximum(abs(r), 1e-6)))
    return c[4], sg*np.sqrt(np.linalg.pinv(A.T@A)[4, 4]), sg

def inside(rings, P):
    """Even-odd test, so holes work."""
    r = np.zeros(len(P), bool); lo, hi = rings[0].min(0), rings[0].max(0); k = np.nonzero(((P >= lo) & (P <= hi)).all(1))[0]
    if not len(k): return r
    x, y = P[k].T; c = np.zeros(len(k), bool)
    for R in rings:
        for (x0, y0), (x1, y1) in zip(R[:-1], R[1:]):
            if y0 != y1: q = (y0 > y) != (y1 > y); c[q] ^= x[q] < (x1-x0)*(y[q]-y0)/(y1-y0)+x0
    r[k] = c; return r

def read_surfaces(path, cfg):
    try:
        with open(path, encoding='utf-8') as f: F = json.load(f)['features']
    except (OSError, ValueError, KeyError) as x: sys.exit(f'{path}: {x!r}')
    out = []
    for i, f in enumerate(F):
        c, g = (f.get('properties') or {}).get('class'), f.get('geometry') or {}
        if c not in cfg.surfaces: sys.exit(f'{path}: feature {i} has class {c!r}, not in stage.json ({", ".join(cfg.surfaces)})')
        if g.get('type') != 'Polygon': sys.exit(f'{path}: feature {i} is {g.get("type")}, only Polygon is allowed')
        R = [np.array(r, float)[:, :2]-cfg.origin for r in g['coordinates']]; out.append((c, [r if (r[0] == r[-1]).all() else np.r_[r, r[:1]] for r in R]))
    return out

def edge_samples(S, driven):
    """Points every 10 cm on visible edges: P, outward normal n, tangent t, columns (feature, ring, distance along it, stretch, neighbour feature or -1)."""
    P, N, T, M = [], [], [], []
    for i, (c, rings) in enumerate(S):
        for j, R in enumerate(rings):
            R = R[np.r_[True, np.hypot(*np.diff(R, axis=0).T) > 1e-6]]; v = np.diff(R, axis=0); l = np.hypot(*v.T)
            if len(l) < 3: continue
            v /= l[:, None]; d = np.r_[0, l.cumsum()]; s = np.arange(DS/2, d[-1], DS); k = np.searchsorted(d, s, 'right')-1
            turn = np.r_[False, (v[1:]*v[:-1]).sum(1) < np.cos(np.radians(30))].cumsum()    # a sharp corner ends a stretch
            area = np.sum(R[:-1, 0]*R[1:, 1]-R[1:, 0]*R[:-1, 1]); g = np.sign(area)*(1 if j == 0 else -1)   # outward for the outer ring, into the hole for holes
            P.append(R[k]+v[k]*(s-d[k])[:, None]); T.append(v[k]); N.append(np.c_[v[k, 1], -v[k, 0]]*g); M.append(np.c_[np.full(len(s), i), np.full(len(s), j), s, turn[k]])
    P, N, T, M = map(np.concatenate, (P, N, T, M)); top = np.full((2, len(P)), -1)
    for i, (c, rings) in enumerate(S):
        for q, sg in enumerate((-.3, .3)): top[q][inside(rings, P+N*sg)] = i      # later features win
    cl = np.array([c for c, _ in S]+['grass'], object); k = (top[0] == M[:, 0]) & (cl[top[0]] != cl[top[1]])
    return P[k], N[k], T[k], np.c_[M[k], top[1][k]], cl

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('out'); p.add_argument('--window', type=float, default=20); p.add_argument('--min-points', type=int, default=40); p.add_argument('--ground'); p.add_argument('--surfaces')
    if len(sys.argv) < 2: sys.exit(__doc__)
    a = p.parse_args()
    if a.window <= 1: sys.exit('--window must be more than 1 m')
    from scipy.spatial import cKDTree
    from rbr_config import load
    cfg = load(); S = read_surfaces(a.surfaces or cfg.path('sources/route/surfaces.geojson'), cfg); driven = {c for c, s in cfg.surfaces.items() if s.get('driven')}
    if not S: sys.exit('surfaces.geojson has no polygons')
    try: X = np.load(a.ground or cfg.path('model/ground.npy'))
    except OSError as x: sys.exit(f'{x}: run rbr_ground_points.py first')
    P, N, T, M, cl = edge_samples(S, driven)
    if not len(P): sys.exit('no visible edges between different surfaces')
    # two polygons that touch share an edge: keep the driven one, then the later one
    rank = np.array([len(S)*(c in driven)+i for i, (c, _) in enumerate(S)])[M[:, 0].astype(int)]; twin = np.array(list(cKDTree(P).query_pairs(.3, output_type='ndarray'))).reshape(-1, 2)
    twin = twin[rank[twin[:, 0]] != rank[twin[:, 1]]]; drop = np.where(rank[twin[:, 0]] < rank[twin[:, 1]], twin[:, 0], twin[:, 1]); k = np.ones(len(P), bool); k[drop] = 0
    P, N, T, M = P[k], N[k], T[k], M[k]
    # every ground point belongs to its nearest edge, so a second edge close by does not disturb the fit
    dist, i = cKDTree(P).query(X[:, :2], distance_upper_bound=FAR+.1); q = np.isfinite(dist); X, i = X[q], i[q]; o = X[:, :2]-P[i]; u = (o*N[i]).sum(1)
    q = (abs((o*T[i]).sum(1)) < DS) & (abs(u) > GAP) & (abs(u) < FAR); i, u, z = i[q], u[q], X[q, 2]; s = M[i, 2]
    f, nb = M[:, 0].astype(int), M[:, 4].astype(int); key = np.c_[M[:, (0, 1, 3)], [cl[j] != 'grass' and list(cfg.surfaces).index(cl[j]) or -1 for j in nb]]
    run = np.r_[0, ((key[1:] != key[:-1]).any(1) | (np.diff(M[:, 2]) > 1)).cumsum()]; order = np.argsort(run[i], kind='stable'); ri = run[i][order]; out, few = [], 0
    for r in range(run[-1]+1):
        m = np.nonzero(run == r)[0]; me, other = cl[f[m[0]]], cl[nb[m[0]]]
        if not {me, other} & driven: continue
        flip = 1 if me in driven else -1; q = order[np.searchsorted(ri, r):np.searchsorted(ri, r, 'right')]; s0, s1 = M[m[0], 2], M[m[-1], 2]; n = max(1, round((s1-s0)/a.window))
        if s1-s0 < a.window/2: continue
        for w0, w1 in zip(np.linspace(s0, s1, n+1)[:-1], np.linspace(s0, s1, n+1)[1:]):
            h = q[(s[q] >= w0) & (s[q] < w1)]; v = u[h]*flip
            if min((v > 0).sum(), (v < 0).sum()) < a.min_points: few += 1; continue
            c = P[m[np.argmin(abs(M[m, 2]-(w0+w1)/2))]]+cfg.origin; j, e, sg = step(s[h], v, z[h])
            out.append((f[m[0]], me if flip > 0 else other, other if flip > 0 else me, w0, w1, *c, j*100, e*100, sg*100, len(h)))
    with open(a.out, 'w') as o:
        o.write('feature,driven,other,from_m,to_m,E,N,step_cm,stat_error_cm,scatter_cm,points\n'); o.writelines('%d,%s,%s,%.0f,%.0f,%.2f,%.2f,%.1f,%.1f,%.1f,%d\n' % r for r in out)
    print(f'{a.out}: {len(out)} windows, {few} skipped (fewer than {a.min_points} points on one side)')
    for c in sorted({r[1:3] for r in out}): v = np.array([r[7] for r in out if r[1:3] == c]); print(f'  {c[0]} / {c[1]}: median {np.median(v):+.1f} cm, P10..P90 {np.percentile(v, 10):+.1f}..{np.percentile(v, 90):+.1f}, {len(v)} windows')

if __name__ == '__main__':
    g = np.random.default_rng(0); s_, u_ = g.uniform(0, 20, 900), g.uniform(-1.2, 1.2, 900)     # self-check: a known 8 cm step
    assert abs(step(s_, u_, .01*s_-.02*u_+.08*(u_ > 0)+g.normal(0, .02, 900))[0]-.08) < .01
    main()
