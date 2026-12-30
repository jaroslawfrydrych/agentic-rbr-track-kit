"""Low-poly land around the stage, joined to the edge of the ground mesh, and a flat horizon -> model/objects_backdrop.npz and entries in model/materials.json.
Usage: rbr_backdrop.py [--dtm COARSE.tif] [--radius 2000] [--treeline HEIGHT_M] [--max 2000] [--texture grass]      (after rbr_mesh.py)
--dtm: GeoTIFF of heights in the project EPSG, 5-30 m cells are enough. Without it the land goes on flat from the edge of the mesh.
  A constant difference between the DTM and the mesh is found at the edge and faded out over 80 m, so the edge itself has no step.
--treeline: a strip of trees at 2700 m, this high. Off by default: use it only where the real horizon is wooded.  --max: triangle budget.
Everything is the exporter type Super Bowl: always drawn, behind all else, no collision. The car must not reach it, and nothing in it may stand in front of the stage.
Spacing 30/60/130 m (wider when the budget needs it), 8 km horizon: from one site. Run again after every new mesh, or gaps appear along the edge."""
import argparse, json, os, sys, cv2, numpy as np
from scipy.ndimage import map_coordinates
from scipy.spatial import Delaunay, cKDTree
from rbr_config import load
from rbr_textures import TILE

SECTORS, HORIZON, TREES = 48, 8000., 2700.


def outline(V, F):
    """Outer edge of the mesh as one loop of vertex numbers, counter-clockwise."""
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); u, first, n = np.unique(np.sort(e, 1), axis=0, return_index=True, return_counts=True); nxt = {}
    for a, b in e[first[n == 1]].tolist(): nxt.setdefault(a, []).append(b)
    loops = []
    while nxt:
        s = a = next(iter(nxt)); loop = []
        while a in nxt:
            loop.append(a); b = nxt[a].pop()
            if not nxt[a]: del nxt[a]
            a = b
            if a == s: break
        if a == s and len(loop) > 2: loops.append(loop)
    area = [abs(cross2(V[l][:, :2])) for l in loops]
    if not loops: sys.exit('model/mesh.npz: the outer edge is not closed, check it with rbr_check_mesh.py')
    if len(loops) > 1: print(f'{len(loops)-1} smaller open loops (holes) in the mesh are left alone, largest {sorted(area)[-2]:.2f} m2')
    return np.array(loops[int(np.argmax(area))])


def cross2(p): x, y = (p-p[0]).astype(float).T; return (x*np.roll(y, -1)-y*np.roll(x, -1)).sum()/2


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('--dtm'); p.add_argument('--radius', type=float, default=2000); p.add_argument('--treeline', type=float); p.add_argument('--max', type=int, default=2000); p.add_argument('--texture', default='grass'); a = p.parse_args()
    cfg = load(); rng = np.random.default_rng(5); f = cfg.path('model/mesh.npz')
    if not os.path.isfile(f): sys.exit('model/mesh.npz not found: run rbr_mesh.py first')
    if not 300 <= a.radius < TREES*.95: sys.exit(f'--radius must be between 300 and {TREES*.95:.0f}')
    if a.treeline is not None and not 2 <= a.treeline <= 60: sys.exit('--treeline must be 2-60 m')
    d = np.load(f); MV = d['V'].astype(float); rim = MV[outline(MV, d['F'])]; NB = len(rim); mid = (rim[:, :2].min(0)+rim[:, :2].max(0))/2; reach = np.hypot(*(rim[:, :2]-mid).T).max(); Ro = reach+a.radius
    if Ro > HORIZON/2: sys.exit('the stage is too large for one horizon ring: lower --radius')
    far = max(TREES, Ro*1.2)
    poly = rim[:, :2].astype('float32').reshape(-1, 1, 2)

    def outside(q):    # metres from the outline, negative inside
        return np.array([-cv2.pointPolygonTest(poly, (float(x), float(y)), True) for x, y in q])

    # --- points, thinner with distance; the outer rim is a circle
    k = 1.
    while True:
        P = []
        for step, lo, hi in ((30*k, 14, 150), (60*k, 150, 420), (130*k, 420, np.inf)):
            x = np.arange(-Ro, Ro+step, step); q = np.stack(np.meshgrid(x, x), -1).reshape(-1, 2)+rng.uniform(-.15, .15, (len(x)**2, 2))*step+mid; q = q[np.hypot(*(q-mid).T) < Ro-60]; e = outside(q); P.append(q[(e >= lo) & (e < hi)])
        if 2*sum(map(len, P))+NB+8*SECTORS <= a.max or k > 4: break
        k *= 1.1
    if k > 1: print(f'spacing raised {k:.1f} times to keep the triangle budget (--max)')
    t = np.arange(SECTORS)/SECTORS*2*np.pi; ray = np.stack([np.cos(t), np.sin(t)], 1); P = np.concatenate(P); q, l = (rim+np.roll(rim, -1, 0))[:, :2]/2, np.hypot(*(np.roll(rim, -1, 0)-rim)[:, :2].T)/2
    P = np.r_[P[(np.hypot(*(P[:, None]-q[None]).transpose(2, 0, 1)) > l*1.01).all(1)], mid+ray*Ro]      # no point inside the circle over an edge, so Delaunay must keep that edge

    # --- heights
    w = 1/np.maximum(np.hypot(*(P[:, None]-rim[None, :, :2]).transpose(2, 0, 1)), 1)**2; near = cKDTree(rim[:, :2]).query(P)[0]; blend = lambda x: (w*x).sum(1)/w.sum(1)
    if a.dtm:
        import tifffile
        from rbr_ortho_reproject import georef
        if not os.path.isfile(a.dtm): sys.exit(f'{a.dtm}: no such file')
        with tifffile.TiffFile(a.dtm) as T: page = T.pages[0]; west, north, sx, sy, epsg = georef(page, a.dtm); D = page.asarray().astype(float); nd = page.tags.get(42113)
        if epsg != cfg.epsg: sys.exit(f'{a.dtm}: EPSG:{epsg}, the project uses EPSG:{cfg.epsg}: reproject it first')
        if D.ndim != 2: sys.exit(f'{a.dtm}: needs one band of heights')
        bad = ~np.isfinite(D) | (abs(D) > 9000)
        if nd: bad |= D == float(str(nd.value).strip('\x00 '))
        D[bad] = 0
        def dtm(q):    # bilinear over valid cells only; NaN where there are none
            c = [(north-q[:, 1]-cfg.origin[1])/sy-.5, (q[:, 0]+cfg.origin[0]-west)/sx-.5]; ok = (c[0] >= -.5) & (c[0] <= D.shape[0]-.5) & (c[1] >= -.5) & (c[1] <= D.shape[1]-.5)
            v, m = (map_coordinates(x, c, order=1, mode='nearest') for x in (D, (~bad).astype(float))); return np.where(ok & (m > .5), v/np.maximum(m, 1e-9), np.nan)
        zr, zp = dtm(rim), dtm(P); ok = np.isfinite(zr)
        if ok.mean() < .5: sys.exit(f'{a.dtm}: covers only {ok.mean():.0%} of the mesh edge')
        diff = np.where(ok, rim[:, 2]-zr, np.median((rim[:, 2]-zr)[ok])); lost = ~np.isfinite(zp); print(f'mesh minus DTM at the edge: median {np.median(diff):.2f} m, largest {abs(diff).max():.2f} m; {lost.mean():.0%} of the points outside the DTM')
        fill = zp.copy()
        if lost.any(): fill[lost] = zp[~lost][cKDTree(P[~lost]).query(P[lost])[1]] if (~lost).any() else np.median(rim[:, 2])
        Z = fill+np.median(diff)+blend(diff-np.median(diff))*np.clip(1-near/80, 0, 1)
    else: Z = blend(rim[:, 2]); Z = np.median(rim[:, 2])+(Z-np.median(rim[:, 2]))*np.clip(1-near/400, 0, 1)

    # --- triangles between the edge and the circle
    A = np.r_[np.c_[rim[:, :2]], P]; S = Delaunay(A-mid).simplices; S = S[outside(A[S].mean(1)) > 0]; q = A[S]; n = (q[:, 1, 0]-q[:, 0, 0])*(q[:, 2, 1]-q[:, 0, 1])-(q[:, 1, 1]-q[:, 0, 1])*(q[:, 2, 0]-q[:, 0, 0]); S[n < 0] = S[n < 0][:, ::-1]; S = S[abs(n) > 1e-3]
    e, c = np.unique(np.sort(np.concatenate([S[:, [0, 1]], S[:, [1, 2]], S[:, [2, 0]]]), 1), axis=0, return_counts=True); inner = {tuple(x) for x in e[(c == 1) & (e < NB).all(1)].tolist()}; want = {tuple(sorted((i, (i+1) % NB))) for i in range(NB)}
    if inner != want: sys.exit(f'the ring does not close against the mesh: {len(want-inner)} of {NB} edges are open, {len(inner-want)} extra. Is the outline of the mesh very jagged? Use simpler bounds')
    V = [np.c_[A, np.r_[rim[:, 2], Z]]]; F = [S]; tu, tv = TILE.get(a.texture, (5, 5)); names, O, M = ['land', 'horizon', 'treeline'], [np.zeros(len(S), int)], [np.zeros(len(S), int)]; T = V[0][S]; UV = [T[..., :2]/(tu, tv)]

    # --- horizon: from the circle to 8 km, falling to the lowest level so that it never hides the land
    zo = Z[-SECTORS:]; low = min(zo.min(), np.median(rim[:, 2]))-2; r = [np.full(SECTORS, Ro), np.full(SECTORS, (Ro+HORIZON)/2.5), np.full(SECTORS, HORIZON)]; zz = [zo, np.full(SECTORS, low), np.full(SECTORS, low-4)]; i = np.arange(SECTORS); j = (i+1) % SECTORS
    def band(p0, p1, uv0, uv1, top, name, mat):
        base = sum(map(len, V)); V.append(np.concatenate([p0, p1])); f = np.concatenate([np.c_[i, i+SECTORS, j+SECTORS], np.c_[i, j+SECTORS, j]]) if not top else np.concatenate([np.c_[i, j, j+SECTORS], np.c_[i, j+SECTORS, i+SECTORS]])
        F.append(f+base); O.append(np.full(len(f), name)); M.append(np.full(len(f), mat)); k = f % SECTORS; k = np.where((k == 0) & (np.r_[i, i] == SECTORS-1)[:, None], SECTORS, k); UV.append(np.stack([k*uv0, np.where(f >= SECTORS, uv1, 0.)], -1))
    for q in (0, 1): band(np.c_[mid+ray*r[q][:, None], zz[q]], np.c_[mid+ray*r[q+1][:, None], zz[q+1]], 4., 4., False, 1, 0)      # stretched on purpose: it is kilometres away
    if a.treeline:
        rr = np.full(SECTORS, far); base = np.interp(rr, [Ro, (Ro+HORIZON)/2.5], [np.median(zo), low]); foot = np.minimum(base, low)-3; h = a.treeline*(1+.08*np.sin(i*1.7)); p0 = np.c_[mid+ray*rr[:, None], foot]; band(p0, np.c_[p0[:, :2], base+h], max(1, round(2*np.pi*far/SECTORS/TILE['treeline'][0])), .99, True, 2, 1)
        F[-1] = F[-1][:, ::-1]; UV[-1] = UV[-1][:, ::-1]                 # seen from inside

    V, F, O, M = (np.concatenate(x) for x in (V, F, O, M)); UV = np.concatenate(UV); UV -= np.floor(UV.mean(1))[:, None]; T = V[F]; N = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); N /= np.linalg.norm(N, axis=1)[:, None]; assert np.isfinite(T).all() and (N[O < 2, 2] > 0).all(), 'a face points down'
    C = np.repeat(np.where(O == 2, .85, .9*(.5+.5*np.clip(N[:, 2], 0, 1)))[:, None, None], 9, 1).reshape(-1, 3, 3)      # same slope light as rbr_surface.py
    sky = rim[:, 2].max(); hill = V[NB:NB+len(P)-SECTORS, 2].max()
    np.savez_compressed(cfg.path('model/objects_backdrop.npz'), V=V.astype('float32'), F=F.astype('int32'), uv=UV.astype('float32'), color=C.astype('float32'), mat=M.astype('int32'), materials=['backdrop', 'backdrop_trees'], obj=O.astype('int32'), names=names)
    j = cfg.path('model/materials.json'); J = json.load(open(j, encoding='utf-8')) if os.path.isfile(j) else {}; J['backdrop'] = {'texture': a.texture+'.png', 'alpha': False, 'type': 'SUPER_BOWL'}; J['backdrop_trees'] = {'texture': 'treeline.png', 'alpha': True, 'type': 'SUPER_BOWL', 'clamp': True}; json.dump(J, open(j, 'w', encoding='utf-8'), indent=1)
    print(f'model/objects_backdrop.npz: {len(F)} triangles (land {len(S)}), {NB} edge vertices shared with the mesh; land up to {hill-sky:+.1f} m against the highest edge point')
    if len(F) > a.max: print(f'WARNING: over the budget of {a.max}: {NB} edge vertices alone need {NB} triangles. Lower --radius, or thin the edge in rbr_mesh.py')
    for t in {a.texture+'.png'} | ({'treeline.png'} if a.treeline else set()):
        if not os.path.isfile(cfg.path('model/textures/'+t)): print(f'MISSING model/textures/{t}: run rbr_textures.py')


if __name__ == '__main__': main()
