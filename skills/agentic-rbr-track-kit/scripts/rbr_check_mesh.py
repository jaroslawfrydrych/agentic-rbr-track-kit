"""Checks model/mesh.npz: topology, NaN, slivers, and height against the ground points in 1 m cells.
Usage: rbr_check_mesh.py [--second OTHER_GROUND.npy] [--offset METRES]     exit code 1 when the mesh is broken (NaN, holes, duplicates, wrong side up)
--second compares a second survey (same format as model/ground.npy, --offset is added to its heights) where the first has no points.
Output: numbers on screen, model/check_heights.csv (groups of cells on driven surfaces where the mesh is over 4 cm off).
height(V, F, xy) is the one way to read the mesh height; other scripts import it."""
import argparse, csv, sys, numpy as np
from scipy.ndimage import label
from scipy.spatial import cKDTree

def height(V, F, q, tree=None, k=24):
    """Mesh height at points q (x, y) and the face number; NaN and -1 outside the mesh."""
    q = np.asarray(q, float)[:, :2]; tree = tree or cKDTree(V[F][:, :, :2].astype(float).mean(1)); k = min(k, len(F))
    z = np.full(len(q), np.nan); nr = np.full(len(q), -1); cand = tree.query(q, k=k, workers=-1 if len(q) > 5000 else 1)[1].reshape(len(q), k)
    for j in range(k):
        w = np.nonzero(nr < 0)[0]
        if not len(w): break
        t = cand[w, j]; a, b, c = np.moveaxis(V[F[t]].astype(float), 1, 0); d = q[w]-a[:, :2]   # only the faces asked for: callers send many small batches
        det = (b[:, 0]-a[:, 0])*(c[:, 1]-a[:, 1])-(c[:, 0]-a[:, 0])*(b[:, 1]-a[:, 1]); det[det == 0] = np.nan
        u = (d[:, 0]*(c[:, 1]-a[:, 1])-(c[:, 0]-a[:, 0])*d[:, 1])/det; v = ((b[:, 0]-a[:, 0])*d[:, 1]-d[:, 0]*(b[:, 1]-a[:, 1]))/det
        ok = (u > -1e-6) & (v > -1e-6) & (u+v < 1+1e-6); z[w[ok]] = (a[:, 2]+u*(b[:, 2]-a[:, 2])+v*(c[:, 2]-a[:, 2]))[ok]; nr[w[ok]] = t[ok]
    w = np.nonzero(nr < 0)[0]
    if k < min(1500, len(F)) and len(w):   # a long thin face can have its centre behind hundreds of nearer ones: search wider for the lost points
        for p in np.array_split(w, len(w)//5000+1): z[p], nr[p] = height(V, F, q[p], tree, 1500)
    return z, nr

def height_or_stop(V, F, q, what):
    z = height(V, F, q)[0]; bad = ~np.isfinite(z)
    if bad.any(): sys.exit(f'{what}: {bad.sum()} of {len(z)} points are outside the mesh, first at local {np.asarray(q)[bad][0][:2].round(1).tolist()}')
    return z

def topology(V, F):
    """dict of defects; every value should be 0."""
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); u, n = np.unique(e, axis=0, return_counts=True); b = V[u[n == 1]][:, :, :2]
    lo, hi = V[:, :2].min(0), V[:, :2].max(0); rim = (abs(b-lo) < 2e-3).all(1).any(1) | (abs(b-hi) < 2e-3).all(1).any(1); t = V[F].astype(float); c = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    return {'NaN vertices': int((~np.isfinite(V)).any(1).sum()), 'hole edges': int((~rim).sum()), 'edges with 3+ faces': int((n > 2).sum()), 'duplicate faces': len(F)-len(np.unique(np.sort(F, 1), axis=0)),
            'faces not facing up': int((c[:, 2] <= 0).sum()), 'doubled vertices': len(V)-len(np.unique(V.round(4), axis=0)), 'unused vertices': len(V)-len(np.unique(F))}

def thin(V, F):
    """Smallest height of each triangle (m)."""
    t = V[F].astype(float); return np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1)/np.linalg.norm(t-np.roll(t, 1, 1), axis=2).max(1)

def cells(p, lo, W, H):
    """1 m cells: number of points and their mean x, y, z."""
    i = np.floor(p[:, :2]-lo).astype(int); ok = ((i >= 0) & (i < (W, H))).all(1); k = i[ok, 1]*W+i[ok, 0]; n = np.bincount(k, minlength=W*H)
    return n, np.stack([np.bincount(k, p[ok, j].astype(float), W*H) for j in range(3)], 1)/np.maximum(n, 1)[:, None]

def groups(cell, r, lo, W, H, limit):
    """Connected groups of cells with |r| > limit: (cells, x, y, worst difference), biggest first."""
    A = np.zeros(W*H); A[cell] = r; A = A.reshape(H, W); L, n = label(abs(A) > limit, np.ones((3, 3))); y, x = np.nonzero(L); o = L[y, x]; out = []
    for s in np.split(np.argsort(o, kind='stable'), np.cumsum(np.bincount(o, minlength=n+1)[1:])[:-1]) if n else []: v = A[y[s], x[s]]; out.append((len(s), x[s].mean()+.5+lo[0], y[s].mean()+.5+lo[1], v[abs(v).argmax()]))
    return sorted(out, reverse=True)

def main(a):
    from rbr_config import load
    cfg = load(); d = np.load(cfg.path('model/mesh.npz')); V, F, cls, dist = (d[k] for k in ('V', 'F', 'cls', 'dist')); name = {s['code']: n for n, s in cfg.surfaces.items()}
    T = topology(V, F); print(f'{len(F)} triangles, {len(V)} vertices;', ', '.join(f'{k} {v}' for k, v in T.items())); broken = any(T.values())
    kerb = d['kerb'] > 0 if 'kerb' in d.files else np.zeros(len(F), bool); h = thin(V, F); on = (dist <= 0) & ~kerb; s = np.nonzero(on & (h < .1))[0]
    print(f'slivers on driven surfaces (under 10 cm high, kerbs not counted): {len(s)} of {on.sum()}'); [print('   E%.1f N%.1f  %.1f cm' % (*(V[F[i], :2].mean(0)+cfg.origin), 100*h[i])) for i in s[np.argsort(h[s])][:5]]
    if T['NaN vertices']: sys.exit('mesh has NaN heights: the height check was not run')
    lo = np.floor(V[:, :2].min(0)); W, H = (np.ceil(V[:, :2].max(0))-lo).astype(int); G = np.load(cfg.path('model/ground.npy')); G = G[((G[:, :2] > V[:, :2].min(0)) & (G[:, :2] < V[:, :2].max(0))).all(1)]
    if not len(G): sys.exit('no ground points inside the mesh')
    G = G[::len(G)//4_000_000+1]; z, nr = height(V, F, G); lost = nr < 0; print(f'ground points {len(G)}, without a face {lost.sum()}'); broken |= bool(lost.any()); G, z, nr = G[~lost], z[~lost], nr[~lost]; r = z-G[:, 2]
    print('mesh minus ground points (cm): median, 5%, 95%')
    for zone, m in (('driven', dist[nr] <= 0), ('to 6 m', (dist[nr] > 0) & (dist[nr] <= 6)), ('further', dist[nr] > 6)):
        for c in np.unique(cls):
            q = r[m & (cls[nr] == c)]*100
            if len(q) > 200: print(f'  {zone:8s}{name[int(c)]:12s} n {len(q):8d}  {np.median(q):6.1f} {np.percentile(q, 5):6.1f} {np.percentile(q, 95):6.1f}')
    m = (dist[nr] <= 0) & ~kerb[nr]; i = np.floor(G[m, :2]-lo).astype(int); k = i[:, 1]*W+i[:, 0]; o = np.argsort(k, kind='stable'); u, p, n = np.unique(k[o], return_index=True, return_counts=True)
    if len(u):
        need = int(np.clip(np.median(n), 2, 4)); med = np.array([np.median(x) for x in np.split(r[m][o], p[1:])])[n >= need]; u = u[n >= need]   # sparse surveys: accept 2 points in a cell
        print(f'driven surfaces, {len(u)} cells of 1 m with {need}+ points: RMS {100*np.sqrt((med**2).mean()):.1f} cm, '+', '.join(f'over {x} cm {100*np.mean(abs(med) > x/100):.2f}%' for x in (2, 4, 8)))
        g = groups(u, med, lo, W, H, .04)
        with open(cfg.path('model/check_heights.csv'), 'w', newline='') as f: csv.writer(f).writerows([('cells_m2', 'E', 'N', 'mesh_minus_ground_cm')]+[(n, round(x+cfg.origin[0], 1), round(y+cfg.origin[1], 1), round(100*v, 1)) for n, x, y, v in g])
        print(f'groups over 4 cm: {len(g)} (bumps from bumps.csv show up here too)'); [print(f'   {n:4d} m2  E{x+cfg.origin[0]:.1f} N{y+cfg.origin[1]:.1f}  {100*v:.1f} cm') for n, x, y, v in g[:10]]
    if a.second:
        n1 = cells(np.load(cfg.path('model/ground.npy')), lo, W, H)[0]; n2, c = cells(np.load(a.second), lo, W, H); q = np.nonzero((n1 == 0) & (n2 >= 2))[0]
        if not len(q): print('second survey: no cell is missing in the first and present in the second')
        else:
            z, nr = height(V, F, c[q]); ok = nr >= 0; ok[ok] = dist[nr[ok]] < 20; q = q[ok]; e = z[ok]-c[q, 2]-a.offset; print(f'second survey, {len(q)} cells only it has, up to 20 m from the road:', f'median {100*np.median(e):.1f} cm, over 8 cm {(abs(e) > .08).sum()}' if len(q) else '')
            [print(f'   {n:4d} m2  E{x+cfg.origin[0]:.1f} N{y+cfg.origin[1]:.1f}  {100*v:.1f} cm') for n, x, y, v in groups(q, e, lo, W, H, .08)[:15]]
    if broken: sys.exit('MESH IS BROKEN: see the counts above')
    print('mesh OK')

if __name__ == '__main__':
    V, F = np.array([[0, 0, 0], [4, 0, 4], [0, 4, 0], [4, 4, 4.]]), np.array([[0, 1, 2], [1, 3, 2]]); assert np.allclose(height(V, F, [[1, 1], [3, 2.]])[0], [1, 3]) and height(V, F, [[9, 9.]])[1][0] == -1
    assert not any(topology(V, F).values()) and topology(V, F[:, ::-1])['faces not facing up'] == 2 and topology(V, np.r_[F, F[:1]])['duplicate faces'] == 1
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('--second'); p.add_argument('--offset', type=float, default=0.); main(p.parse_args())
