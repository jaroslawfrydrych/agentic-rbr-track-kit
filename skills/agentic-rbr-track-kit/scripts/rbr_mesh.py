"""Ground mesh: roads, squares, kerbs and terrain as one mesh with shared vertices.
Usage: rbr_mesh.py      (after rbr_ground_points.py and rbr_classes.py; starts Blender in the background for the triangulation)
Input: model/classes.npz, model/ground.npy; optional sources/route/line.csv (which roads are used), sources/route/bumps.csv, a kerb CSV from rbr_kerb_steps.py.
Output: model/mesh.npz: V, F (counter-clockwise from above), cls (code from stage.json), dist (m from the used driven surfaces, 0 on them),
kerb (per face: 0 no, 1 side, 2 top; cls of a kerb face is the surface behind it), names, codes; model/mesh_gaps.csv: places without measurements.
Edges follow the real surface borders, not the driving line. Settings: key "mesh" in stage.json, defaults in OPT below."""
import csv, os, subprocess, sys, tempfile, numpy as np, cv2
from scipy.ndimage import gaussian_filter1d, map_coordinates, median_filter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from rbr_check_mesh import thin, topology
from rbr_classes import grid, read_csv, read_line
from rbr_config import load
from rbr_init import blender
from rbr_kerb_steps import step

# All numbers were tuned on one site (urban asphalt); change them in stage.json, for example "mesh": {"kerbs": false}
OPT = {'zones': [[6, 1.6], [20, 3.4], [40, 6.8], [120, 13.6], [None, 20]],   # up to this distance from used driven surfaces: edge length (m)
       'used_m': 12,               # a driven surface within this distance of line.csv is "used"
       'kerbs': True, 'kerb_csv': 'model/kerb_steps.csv', 'kerb_min': .03, 'kerb_max': .15,   # height range (m); below = no kerb, above = clipped
       'kerb_dist': 25, 'kerb_fill': 40, 'kerb_points': 40,   # kerbs up to this distance from used roads; longest gap filled along the edge; ground points needed on each side
       'outlier': .25}             # a ground point this far (m) from its smoothed surroundings is dropped
TOP, BACK = .03, .18               # top edge and back of the kerb, distance from the road edge (m)
BANK = (.6, 1.3)                   # rows of points beside the road where the terrain leaves the road level (m from the edge)
BUMP_IN, BUMP_FADE = .25, .3        # bump points start this far (m) inside the road edge; a bump grows to full height over this width (m) (eyeballed on one site)
CELLS = 4                          # height rasters: cells per metre


class Raster:
    """Local coordinates <-> raster cells."""
    def __init__(s, x0, y1, W, H, R): s.x0, s.y1, s.W, s.H, s.R = x0, y1, W, H, R; s.x1, s.y0 = x0+W/R, y1-H/R
    def at(s, A, P): r, c = (s.y1-P[:, 1])*s.R, (P[:, 0]-s.x0)*s.R; return A[np.clip(r.astype(int), 0, s.H-1), np.clip(c.astype(int), 0, s.W-1)]   # nearest cell
    def dist(s, m): return cv2.distanceTransform(m.astype('uint8'), cv2.DIST_L2, 5)/s.R if not m.all() else np.full(m.shape, 1e4, 'f4')   # metres to the nearest zero
    def corner(s, L): return np.c_[s.x0+(L % (s.W+1))/s.R, s.y1-(L//(s.W+1))/s.R]
    def rim(s, P): return np.minimum.reduce([P[:, 0]-s.x0, s.x1-P[:, 0], P[:, 1]-s.y0, s.y1-P[:, 1]]) < 1e-3

def runs(f, l, loop, dl=4):
    """Closes gaps under dl metres in mask f, then removes stretches shorter than dl. l = metres along the line."""
    f = f.copy()
    if len(f) < 4: return f*False
    for val in (False, True):
        if f.all() or not f.any(): break
        s = np.argmax(f != np.roll(f, 1)) if loop else 0; g = np.roll(f, -s); L = np.r_[0, np.cumsum(np.roll(np.diff(np.r_[l, l[-1]+(l[1]-l[0])]), -s))]; z = np.r_[0, np.nonzero(np.diff(g.astype(int)))[0]+1, len(g)]
        for a, b in zip(z[:-1], z[1:]):
            if g[a] == val and L[b-1]-L[a]+(0 if val else 1.5) < dl and (loop or val or (a > 0 and b < len(g))): g[a:b] = not val
        f = np.roll(g, s)
    return f

def clean(K, near, R, low):
    """Gives tiny areas to their surroundings and removes cells that touch only diagonally."""
    for _ in range(3):
        bad = np.zeros(K.shape, bool)
        for k in np.unique(K):
            n, l, s, _c = cv2.connectedComponentsWithStats((K == k).astype('uint8'), connectivity=4); a = s[:, 4]/R/R
            b6, b40 = (np.bincount(l[near < x], minlength=n) > 0 for x in (6, 40)); b = a < np.select([b6, b40], [4, 15], 80); b[0] = False; bad |= b[l]
        if not bad.any() or bad.all(): break
        i = cv2.distanceTransformWithLabels(bad.astype('uint8'), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)[1]; t = np.zeros(i.max()+1, 'uint8'); t[i[~bad]] = K[~bad]; K = t[i]
    for _ in range(50):
        x = np.zeros((K.shape[0]-1, K.shape[1]-1), bool)
        for M in (K, low[K]): a, b, c, d = M[:-1, :-1], M[:-1, 1:], M[1:, :-1], M[1:, 1:]; x |= ((a == d) | (b == c)) & (a != b) & (a != c) & (d != b) & (d != c)
        if not x.any(): break
        r, q = np.nonzero(x); K[r, q] = K[r, q+1]
    return K

def chains(ver, hor, stop):
    """ver[r, c]: edge between corners (r, c)-(r+1, c); hor: (r, c)-(r, c+1). Lists of corner numbers; a loop ends with its first corner."""
    W = ver.shape[1]; r, c = np.nonzero(ver); a = np.c_[r*W+c, (r+1)*W+c]; r, c = np.nonzero(hor); a = np.r_[a, np.c_[r*W+c, r*W+c+1]]; s = {}
    for i, (p, q) in enumerate(a.tolist()): s.setdefault(p, []).append((q, i)); s.setdefault(q, []).append((p, i))
    used = bytearray(len(a)); node = {p for p, v in s.items() if len(v) != 2} | (stop & s.keys()); out = []
    def walk(p, q, i):
        L = [p, q]; used[i] = 1
        while q not in node and q != L[0]:
            n = [(x, j) for x, j in s[q] if not used[j]]
            if not n: break
            q, i = n[0]; used[i] = 1; L.append(q)
        return L
    for p in node:
        for q, i in s[p]:
            if not used[i]: out.append(walk(p, q, i))
    for p, v in s.items():
        if not used[v[0][1]]: out.append(walk(p, *v[0]))
    return [np.array(L) for L in out]

def smooth(P, corners, loop, R):
    """Removes the raster steps; corners and ends stay in place."""
    sg = .4*R; pad = int(4*sg)
    if loop and not len(corners): q = gaussian_filter1d(P[:-1], sg, axis=0, mode='wrap'); return np.r_[q, q[:1]]
    S = P.copy(); k = np.unique(np.r_[0, corners, len(P)-1]).astype(int)
    for a, b in zip(k[:-1], k[1:]):
        if b-a < 3: continue
        q = P[a:b+1]; n = min(pad, b-a); z = np.r_[2*q[0]-q[n:0:-1], q, 2*q[-1]-q[-2:-n-2:-1]]; S[a:b+1] = gaussian_filter1d(z, sg, axis=0, mode='nearest')[n:n+b-a+1]; S[a], S[b] = q[0], q[-1]
    return S

def corners(P, loop, R):
    """Indices of bends over 35 degrees, measured over 0.8 m on each side."""
    m = max(2, round(.8*R)); q = P[:-1] if loop else P; n = len(q)
    if n < 5*m: return np.array([], int)
    s = gaussian_filter1d(q, .3*R, axis=0, mode='wrap' if loop else 'nearest'); i = np.arange(n); ix = (lambda j: j % n) if loop else (lambda j: np.clip(j, 0, n-1))
    a, b = s-s[ix(i-m)], s[ix(i+m)]-s; k = abs(np.degrees(np.arctan2(a[:, 0]*b[:, 1]-a[:, 1]*b[:, 0], (a*b).sum(1)))); out = []
    if not loop: k[:m] = k[-m:] = 0
    for j in np.argsort(-k):
        if k[j] < 35: break
        if all(min(abs(j-o), n-abs(j-o) if loop else n) > m for o in out): out.append(j)
    return np.array(sorted(out), int)

def divide(S, fixed, t, d, loop):
    """Indices of samples on a smoothed line: spacing from t, fixed points kept, chord error under a tolerance that grows with distance d."""
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(S, axis=0).T))]; g = np.r_[0, np.cumsum(np.diff(L)/((t[1:]+t[:-1])/2))]; k = np.unique(np.r_[0, fixed, len(S)-1]).astype(int); out = [0]
    def split(a, b):
        v = S[b]-S[a]; l = np.hypot(*v)
        if b-a > 9 and L[b]-L[a] > .9:
            q = S[a+1:b]-S[a]; e = abs(q[:, 0]*v[1]-q[:, 1]*v[0])/l if l > .05 else np.hypot(*q.T)
            if e.max() > np.interp(d[a], [6, 20, 40, 80], [.05, .12, .3, .5]): m = np.searchsorted(L, (L[a]+L[b])/2); split(a, m); split(m, b); return
        out.append(b)
    for a, b in zip(k[:-1], k[1:]):
        n = max(3 if loop and len(k) == 2 else 1, int(round(g[b]-g[a]))); w = np.unique(np.r_[a, np.searchsorted(g, g[a]+(g[b]-g[a])*np.arange(1, n)/n), b])
        for x, y in zip(w[:-1], w[1:]): split(x, y)
    return np.array(out)

class Heights:
    """Two surfaces from the ground points, low (driven) and high (the rest), so heights do not blend across a kerb. Gaps are filled from wider windows; NaN where even the widest is empty."""
    def __init__(s, r, P, low, edge, outlier):
        s.r, s.w, s.h = r, int(np.ceil((r.x1-r.x0)*CELLS)), int(np.ceil((r.y1-r.y0)*CELLS)); s.z0 = float(np.median(P[:, 2])); s.A = {}
        m = np.floor(P[:, :2]).astype('i8'); s.density = len(P)/len(np.unique(m[:, 0]*10**7+m[:, 1])); s.full = min(.15, .6*s.density/CELLS**2)   # weight at which a window is trusted
        for n, sg in ((1, .6), (0, 1.)): q = P[(low == n) & ~edge]; q = q[abs(q[:, 2]-s.read(s.blur(q, 1.), q)) < outlier]; s.A[n] = s.blur(q, sg)
        s.A[4] = s.blur(q, .3)     # sharp high surface, for banks (q = high points, the last of the loop)
    def ij(s, q): return (s.r.y1-q[:, 1])*CELLS, (q[:, 0]-s.r.x0)*CELLS
    def blur(s, q, sigma):
        r, c = s.ij(q); i = np.clip(r.astype(int), 0, s.h-1)*s.w+np.clip(c.astype(int), 0, s.w-1); out = None
        W, Z = (np.bincount(i, x, s.w*s.h).reshape(s.h, s.w).astype('f4') for x in (np.ones(len(q)), q[:, 2].astype(float)-s.z0))
        for sg in (30, 8, 2.5, sigma):
            f = max(1, int(sg*CELLS/8)); a, b = (cv2.GaussianBlur(cv2.resize(x, (max(1, s.w//f), max(1, s.h//f)), interpolation=cv2.INTER_AREA), (0, 0), sg*CELLS/f) for x in (W, Z))
            if f > 1: a, b = (cv2.resize(x, (s.w, s.h), interpolation=cv2.INTER_LINEAR) for x in (a, b))
            v = np.where(a > 1e-7, b/np.maximum(a, 1e-9), np.nan)
            o = np.clip(a/s.full, 0, 1); out = v if out is None else np.where(o > 0, out*(1-o)+np.nan_to_num(v)*o, out)
        return out+s.z0
    def read(s, A, q): r, c = s.ij(q); return map_coordinates(A, [r-.5, c-.5], order=1, mode='nearest')
    def __call__(s, n, q): return s.read(s.A[n], q)

def hexgrid(t, x0, y0, x1, y1):
    y, x = np.meshgrid(np.arange(y0+t*.433, y1, t*.866), np.arange(x0+t/2, x1, t), indexing='ij'); x = x+(np.arange(len(x)) % 2)[:, None]*t/2; return np.c_[x.ravel(), y.ravel()]

def spread(P, r):
    """Greedy thinning: no two points closer than r, earlier points win."""
    live = np.ones(len(P), bool)
    if len(P) > 1:
        for i, j in sorted(map(tuple, np.sort(cKDTree(P).query_pairs(r, output_type='ndarray'), 1).tolist())):
            if live[i] and live[j]: live[j] = False
    return P[live]

def cdt(P, E):
    """Constrained Delaunay triangulation in Blender: vertices, edges, faces, st = edge comes from E, ov = input point of a vertex or -1."""
    exe = blender() or sys.exit('Blender not found: it does the triangulation (see rbr_init.py for where it is searched)')
    with tempfile.TemporaryDirectory() as t:
        a, b = os.path.join(t, 'in.npz'), os.path.join(t, 'out.npz'); np.savez(a, P=P, E=E)
        k = (f"import numpy as np;from mathutils import Vector;from mathutils.geometry import delaunay_2d_cdt as c;d=np.load({a!r});"
             "v,e,f,ov,oe,of=c([Vector(p) for p in d['P'].tolist()],d['E'].tolist(),[],0,1e-4);"
             f"np.savez({b!r},V=np.array([tuple(x) for x in v]),E=np.array(e),F=np.array(f),st=np.array([len(x)>0 for x in oe]),ov=np.array([x[0] if x else -1 for x in ov]))")
        r = subprocess.run([exe, '-b', '--python-exit-code', '1', '--python-expr', k], capture_output=True, text=True)
        if r.returncode or not os.path.isfile(b): sys.exit('Blender triangulation failed:\n'+(r.stdout+r.stderr)[-1500:])
        with np.load(b) as d: return {k: d[k] for k in d.files}

class Bumps:
    """bumps.csv: E,N centre, height (negative = dip), length along the road, width across it. Only proven bumps belong there.
    They act on the driven surface only: I = raster of metres inside its edge, 0 beside it. A bump may be wider than the road; the bank stays as it is without bumps."""
    def __init__(s, cfg, line, r, I):
        s.r, s.I = r, I; path = cfg.path('sources/route/bumps.csv'); s.b = []
        if not os.path.isfile(path): return
        v = read_csv(path, 'E', 'N', 'height_m', 'length_m', 'width_m')
        with open(path, encoding='utf-8-sig', newline='') as f: src = [(r.get('source') or '').strip() for r in csv.DictReader(f)]
        if len(v) and line is None: sys.exit('bumps.csv needs sources/route/line.csv: the direction of a bump comes from it')
        for (e, n, h, l, w), q in zip(v, src):
            if l <= 0 or w <= 0: sys.exit(f'{path}: length_m and width_m must be positive')
            if not q: print(f'WARNING bump at E{e:.1f} N{n:.1f} has no source: is it proven?')
            c = np.array([e, n])-cfg.origin; a, b = line[:-1], line[1:]; t = np.clip(((c-a)*(b-a)).sum(1)/((b-a)**2).sum(1), 0, 1); i = np.hypot(*(a+(b-a)*t[:, None]-c).T).argmin(); u = (b-a)[i]/np.hypot(*(b-a)[i])
            s.b.append((c, u, h, l, w, float(np.clip(l/6, .3, .5))))
            if not (s.inside(s.grid(s.b[-1])) > BUMP_IN).any(): s.b.pop(); print(f'WARNING bump at E{e:.1f} N{n:.1f} is beside the driven surface: ignored')
    def inside(s, P): return map_coordinates(s.I, [(s.r.y1-P[:, 1])*s.r.R-.5, (P[:, 0]-s.r.x0)*s.r.R-.5], order=1, mode='nearest')
    def uv(s, b, P): d = P-b[0]; return d@b[1], d@np.array([-b[1][1], b[1][0]])
    def height(s, P):
        z = np.zeros(len(P))
        for b in s.b: (u, v), (_, _, h, l, w, _) = s.uv(b, P), b; side = min(.5, w/4); z += h*np.cos(np.pi*np.clip(u/l, -.5, .5))**2*np.sin(np.pi/2*np.clip((w/2-abs(v))/side, 0, 1))**2
        if s.b: t = np.clip((s.inside(P)-1/s.r.R)/BUMP_FADE, 0, 1); z *= t*t*(3-2*t)   # 0 at the road edge and one raster cell inside it
        return z
    def area(s, P): return (s.inside(P) > 0) & np.any([(abs(u) < b[3]/2+.5) & (abs(v) < b[4]/2+.5) for b in s.b for u, v in [s.uv(b, P)]], axis=0) if s.b else np.zeros(len(P), bool)
    def grid(s, b):
        c, u, h, l, w, t = b; i, j = np.meshgrid(np.arange(-np.ceil((l/2+.5)/t), np.ceil((l/2+.5)/t)+1), np.arange(-np.ceil((w/2+.5)/t), np.ceil((w/2+.5)/t)+1), indexing='ij'); i, j = i.ravel(), j.ravel(); return c+(i*t)[:, None]*u+((j+.5*(i % 2))*t)[:, None]*np.array([-u[1], u[0]])
    def points(s): q = np.concatenate([np.zeros((0, 2))]+[s.grid(b) for b in s.b]); return q[s.inside(q) > BUMP_IN] if len(q) else q

def kerb_heights(edges, r, K, D, G, side_low, dg, paved, hi, opt, csvpath):
    """Kerb height for every point of every edge. A height comes from the kerb CSV or from a step fitted to the ground points, always within one class behind the edge. Returns (heights, unmeasured points, report)."""
    pts = np.concatenate([e['S'] for e in edges]); idc = np.concatenate([np.full(len(e['S']), i) for i, e in enumerate(edges)]); along = np.concatenate([e['l'] for e in edges]); tree = cKDTree(pts)
    b = (r.at(dg, G) < 1.3) & (r.at(D, G) < opt['kerb_dist']+2); q = G[b]; dd, j = tree.query(q[:, :2], workers=-1); u = np.where(side_low[b], -dd, dd); b = (dd > .25) & (dd < 1.2); q, u, ci, si = q[b], u[b], idc[j[b]], along[j[b]]
    o = np.lexsort((si, ci)); q, u, ci, si = q[o], u[o], ci[o], si[o]; kq = r.at(K, q); table = np.zeros((0, 3)); HK, miss, rep = [], [], []
    if csvpath:
        with open(csvpath, encoding='utf-8-sig', newline='') as f: head = next(csv.reader(f), [])
        col = next((c for c in ('step_m', 'step_cm') if c in head), None) or sys.exit(f'{csvpath}: no column step_m or step_cm'); v = read_csv(csvpath, 'E', 'N', col); v[:, 2] /= 100 if col == 'step_cm' else 1
        if {'stat_error_cm', 'scatter_cm'} <= set(head): e = read_csv(csvpath, 'stat_error_cm', 'scatter_cm'); v = v[(e[:, 0] < 2) & (e[:, 1] < 6)]
        table = np.c_[v[:, :2]-hi['origin'], v[:, 2]]; print(f'kerb heights from {os.path.basename(csvpath)}: {len(table)} usable rows')
    dt, jt = tree.query(table[:, :2]) if len(table) else (np.zeros(0), np.zeros(0, int)); jt = jt[dt < 2]; table = table[dt < 2]
    for i, e in enumerate(edges):
        S, l = e['S'], e['l']; sr = np.arange(min(.75, l[-1]/2), max(l[-1], .8), 1.5); at = np.searchsorted(l, sr).clip(0, len(S)-1); ic, oc = r.at(K, S-e['n']*.3)[at], r.at(K, S+e['n']*.3)[at]; ok_in = paved[ic] & ~hi['low'][oc] & (r.at(D, S[at]) < opt['kerb_dist'])
        a, z = np.searchsorted(ci, [i, i+1]); ss, uu, zz, kk = si[a:z], u[a:z], q[a:z, 2].astype(float), kq[a:z]; f = np.zeros(len(sr)); known = np.zeros(len(sr), bool); mine = idc[jt] == i; tl, th = along[jt[mine]], table[mine, 2]; to = r.at(K, (S+e['n']*.3)[np.searchsorted(l, tl).clip(0, len(S)-1)]) if mine.any() else np.zeros(0, int)
        for c in np.unique(oc[ok_in]):
            w = np.nonzero(ok_in & (oc == c))[0]; t = to == c
            if t.any():
                s = np.argsort(tl[t]); f[w] = np.interp(sr[w], tl[t][s], th[t][s]); known[w] = abs(sr[w][:, None]-tl[t][None]).min(1) <= opt['kerb_fill']; w = w[~known[w]]
            hh = np.full(len(w), np.nan)
            for m, x in enumerate(sr[w]):
                for half in (2.5, 5, 10):   # sparse surveys need a longer window
                    p0, p1 = np.searchsorted(ss, [x-half, x+half]); v = np.nonzero((uu[p0:p1] < 0) | (kk[p0:p1] == c))[0]+p0
                    if min((uu[v] > 0).sum(), (uu[v] < 0).sum()) < opt['kerb_points']: continue
                    h, err, sc = step(ss[v].astype(float), uu[v], zz[v])
                    if err < .02 and sc < .06: hh[m] = h
                    break
            ok = np.isfinite(hh)
            if ok.any(): near = abs(sr[w][:, None]-sr[w][ok][None]).min(1) <= opt['kerb_fill']; f[w] = np.where(near, median_filter(np.interp(sr[w], sr[w][ok], hh[ok]), 3, mode='nearest'), 0); known[w] = near
        bad = ok_in & ~known & (r.at(D, S[at]) < 1); miss += [S[at[x]] for x in np.nonzero(bad)[0]]
        h = np.interp(l, sr, f); h[~np.isin(np.searchsorted(sr, l-.75).clip(0, len(sr)-1), np.nonzero(ok_in)[0])] = 0; g = runs(h >= opt['kerb_min'], l, e['loop']); w = g & (h < opt['kerb_min'])
        if w.any(): h[w] = np.interp(l[w], l[g & ~w], h[g & ~w])
        h[~g] = 0; HK.append(np.minimum(h, opt['kerb_max'])); rep.append((l[-1], (g*np.gradient(l)).sum(), np.median(h[g]) if g.any() else 0))
    return HK, np.array(miss).reshape(-1, 2), rep

def main():
    cfg = load(); extra = cfg.raw.get('mesh') or {}; r = Raster(*grid(cfg)); R = r.R
    if set(extra)-set(OPT): sys.exit(f'stage.json "mesh": unknown {sorted(set(extra)-set(OPT))}, known {sorted(OPT)}')
    opt = {**OPT, **extra}; zones = [(1e9 if a is None else a, t) for a, t in opt['zones']]; t0 = zones[0][1]
    if zones != sorted(zones) or zones[-1][0] < 1e9: sys.exit('stage.json "mesh": zones must grow and end with [null, size]')
    for f, w in (('classes.npz', 'rbr_classes.py'), ('ground.npy', 'rbr_ground_points.py')):
        if not os.path.isfile(cfg.path('model/'+f)): sys.exit(f'model/{f} not found: run {w} first')
    K = np.load(cfg.path('model/classes.npz'))['cls']; codes = {n: s['code'] for n, s in cfg.surfaces.items()}
    if K.shape != (r.H, r.W): sys.exit('model/classes.npz does not match bounds and raster_res in stage.json: run rbr_classes.py again')
    if set(np.unique(K))-set(codes.values()): sys.exit('model/classes.npz has codes that are not in stage.json: run rbr_classes.py again')
    low, paved = np.zeros(256, bool), np.zeros(256, bool)
    for s in cfg.surfaces.values(): low[s['code']] = s.get('driven', False); paved[s['code']] = s['physical'].startswith(('TARMAC', 'COBBLE', 'SETT'))
    line = read_line(cfg) if os.path.isfile(cfg.path('sources/route/line.csv')) else None; m = np.ones(K.shape, 'uint8')
    if line is not None: cv2.polylines(m, [np.round((line-(r.x0, r.y1))*(R, -R)).astype('int32')], False, 0)
    near = r.dist(m) if line is not None else np.zeros(K.shape, 'f4'); K = clean(K, near, R, low); L_ = low[K]; I = r.dist(L_); bumps = Bumps(cfg, line, r, I); used = L_ & (near < opt['used_m'])
    if not used.any(): sys.exit(f'no driven surface within {opt["used_m"]} m of line.csv: check surfaces.geojson and the line')
    D = r.dist(~used); T = np.select([D <= a for a, _ in zones], [t for _, t in zones]).astype('f4'); size = lambda q: r.at(T, q)
    Tz = T.copy()
    for c, u, h, l, w, t in bumps.b: n = np.array([-u[1], u[0]]); cv2.fillConvexPoly(T, np.round((np.array([c+u*a*(l/2+.5)+n*b*(w/2+.5) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])-(r.x0, r.y1))*(R, -R)).astype('int32'), t)
    T = np.where(I > BUMP_IN, T, Tz)   # edge and bank keep their own spacing

    # --- borders between low and high surfaces (A), then between classes on the same level (B)
    def borders(M): a, b = np.zeros((r.H+1, r.W+1), bool), np.zeros((r.H+1, r.W+1), bool); a[:r.H, 1:r.W] = M[:, 1:] != M[:, :-1]; b[1:r.H, :r.W] = M[1:] != M[:-1]; return a, b
    av, ah = borders(L_); bv, bh = borders(K); A = chains(av, ah, set()); onA = {}
    for i, L in enumerate(A):
        for j, p in enumerate(L.tolist()): onA.setdefault(p, (i, j))
    B = chains(bv & ~av, bh & ~ah, set(onA)); joint = [[] for _ in A]; edges = []
    for L in B:
        for p in (L[0], L[-1]):
            if p in onA: joint[onA[p][0]].append(onA[p][1])
    for i, L in enumerate(A):
        q = r.corner(L); loop = L[0] == L[-1]; co = corners(q, loop, R); st = np.unique(joint[i]).astype(int); mm = len(q)-1; off = 0
        if len(st) and len(co): co = co[(abs(co[:, None]-st) > .6*R).all(1)]
        if loop and len(co): off = co[0]; q = np.r_[q[off:-1], q[:off+1]]; co = co-off; st = (st-off) % mm   # start a loop at a corner
        S = smooth(q, co, loop, R); ix = divide(S, np.r_[co, st], size(S), r.at(D, S), loop); w = max(1, round(.3*R)); n = len(S)-1
        t = S[(np.arange(n+1)+w) % n]-S[(np.arange(n+1)-w) % n] if loop else S[np.minimum(np.arange(n+1)+w, n)]-S[np.maximum(np.arange(n+1)-w, 0)]
        nn = np.c_[-t[:, 1], t[:, 0]]/np.maximum(np.hypot(*t.T), 1e-9)[:, None]
        if r.at(L_, S+nn*.25).mean() > r.at(L_, S-nn*.25).mean(): nn = -nn    # n points away from the driven surface
        edges.append(dict(S=S, loop=loop, off=off, mm=mm, ix=ix, n=nn, l=np.r_[0, np.cumsum(np.hypot(*np.diff(S, axis=0).T))]))

    # --- ground points
    G = np.load(cfg.path('model/ground.npy')).astype(float)
    if G.ndim != 2 or G.shape[1] != 3 or not np.isfinite(G).all(): sys.exit('model/ground.npy: expected finite numbers, N x 3')
    G = G[(G[:, 0] > r.x0) & (G[:, 0] < r.x1) & (G[:, 1] > r.y0) & (G[:, 1] < r.y1)]
    if len(G) < 100: sys.exit('model/ground.npy has almost no points inside the bounds: check the coordinate system')
    dg = np.where(L_, I, r.dist(~L_)); gl = r.at(L_, G); Z = Heights(r, G, gl, r.at(dg, G) < .2, opt['outlier']); print(f'{len(G)} ground points, {Z.density:.1f} per m2')
    path = cfg.path(opt['kerb_csv']) if opt['kerb_csv'] else ''
    if 'kerb_csv' in extra and path and not os.path.isfile(path): sys.exit(f'stage.json "mesh": {opt["kerb_csv"]} not found')
    HK, miss, rep = kerb_heights(edges, r, K, D, G, gl, dg, paved, dict(origin=cfg.origin, low=low), opt, path if os.path.isfile(path) else '') if opt['kerbs'] and edges else ([np.zeros(len(e['S'])) for e in edges], np.zeros((0, 2)), [])

    # --- vertices of borders and kerbs. kind: 1 low surface, 0 high, 3 kerb top, 4 sharp high
    P, kind, E, bank, top, kerbv = [], [], [], [np.zeros((0, 2))], set(), {}; outside = np.where(L_, 0, r.dist(~L_)); ring = []
    def add(p, k): P.append(p); kind.append(k); return len(P)-1
    for e, hk in zip(edges, HK):
        S, loop, ix = e['S'], e['loop'], e['ix']; p = S[ix[:-1] if loop else ix]; n_ = len(p); hk = hk[ix[:n_]]
        a, b = (np.roll(p, 1, 0), np.roll(p, -1, 0)) if loop else (np.r_[p[:1], p[:-1]], np.r_[p[1:], p[-1:]]); d1, d2 = p-a, b-p; l1, l2 = np.hypot(*d1.T)[:, None], np.hypot(*d2.T)[:, None]
        d1 = np.where(l1 > 1e-6, d1/np.maximum(l1, 1e-9), d2/np.maximum(l2, 1e-9)); d2 = np.where(l2 > 1e-6, d2/np.maximum(l2, 1e-9), d1); n1, n2 = np.c_[-d1[:, 1], d1[:, 0]], np.c_[-d2[:, 1], d2[:, 0]]; nn = n1+n2; nn /= np.maximum((nn*n1).sum(1), .5)[:, None]
        if (nn*e['n'][ix[:n_]]).sum() < 0: nn = -nn
        k = (hk >= opt['kerb_min']) & (r.at(outside, p+nn*.35) > .2) & ~r.rim(p)
        if n_ > 2:
            prev, nxt = np.roll(k, 1), np.roll(k, -1)
            if not loop: prev[0] = nxt[-1] = False
            k &= prev | nxt; k &= runs(k, np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))], loop)
        lo = [add(x, 1) for x in p]; g = [add(x, 3) if f else y for x, f, y in zip(p+nn*TOP, k, lo)]; t = [add(x, 3) if f else y for x, f, y in zip(p+nn*BACK, k, lo)]; behind = r.at(K, p+nn*.35)
        for j in np.nonzero(k)[0]: kerbv[g[j]] = kerbv[t[j]] = (lo[j], hk[j], behind[j]); top.add(g[j])
        for x in range(n_ if loop else n_-1):
            y = (x+1) % n_; E.append((lo[x], lo[y])); E += [(z[x], z[y]) for z in (g, t) if (z[x], z[y]) != (lo[x], lo[y]) and z[x] != z[y]]
        for od in BANK:   # only where the terrain leaves the level of the road (plus its kerb)
            x = p+nn*od; bank.append(x[(r.at(D, p) < opt['kerb_dist']) & (abs(r.at(outside, x)-od) < .15) & (abs(Z(4, p+nn*BANK[-1])-Z(1, p)-hk) > .06) & ~r.rim(x)])
        ring.append((ix, lo, t))
    ends = {}
    def end(p, high):
        if p in onA:
            i, j = onA[p]; e = edges[i]; j = (j-e['off']) % e['mm'] if e['loop'] else j; ix, lo, t = ring[i]; return (t if high else lo)[int(np.argmin(abs(ix-j))) % len(lo)]
        if p not in ends: ends[p] = add(r.corner(np.array([p]))[0], 0 if high else 1)
        return ends[p]
    for L in B:
        q = r.corner(L); loop = L[0] == L[-1] and L[0] not in onA; co = corners(q, False, R); S = smooth(q, co, loop and not len(co), R); ix = divide(S, co, size(S), r.at(D, S), loop); high = not r.at(L_, q[len(q)//2][None])[0]; w = ix[1:-1]
        if high: w = w[r.at(dg, S[w]) > .4]
        a = add(S[0], 0 if high else 1) if loop else end(L[0], high); z = a if loop else end(L[-1], high); c = [a]+[add(S[x], 0 if high else 1) for x in w]+[z]; E += [(x, y) for x, y in zip(c[:-1], c[1:]) if x != y]
    q = np.array(P).reshape(-1, 2); br = np.nonzero(r.rim(q))[0].tolist() if len(q) else []; C = np.array([(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1)])
    for a, b in zip(C, np.roll(C, -1, 0)):
        l = np.hypot(*(b-a)); s = 0
        while s < l-.5:
            p = a+(b-a)*s/l; h = float(size(p[None])[0])
            if not br or np.hypot(*(np.array([P[i] for i in br])-p).T).min() > (.6*h if s else .05): br.append(add(p, int(r.at(L_, p[None])[0])))
            s += h
    q = np.array([P[i] for i in br])
    for v, ax in ((r.y0, 1), (r.y1, 1), (r.x0, 0), (r.x1, 0)): i = np.nonzero(abs(q[:, ax]-v) < 1e-3)[0]; i = i[np.argsort(q[i, 1-ax])]; E += [(br[x], br[y]) for x, y in zip(i[:-1], i[1:])]

    # --- points inside: bumps, banks, rows parallel to the edges of used roads, triangular grids elsewhere
    g = np.array(P); inner = lambda q: q[(q[:, 0] > r.x0+.3) & (q[:, 0] < r.x1-.3) & (q[:, 1] > r.y0+.3) & (q[:, 1] < r.y1-.3)]; far = lambda q, d: q[cKDTree(g).query(q)[0] > d] if len(q) else q
    q = spread(inner(np.concatenate(bank)), .45); q = far(q[~bumps.area(q)], .35); g = np.r_[g, q]; nB = len(g); q = far(spread(inner(bumps.points()), .2), .2); g = np.r_[g, q]
    ch = np.zeros(K.shape, 'uint8'); ch[1:] |= K[1:] != K[:-1]; ch[:, 1:] |= K[:, 1:] != K[:, :-1]; f = np.where(L_ & (D < 3), r.dist(1-ch), 0); rows = [np.zeros((0, 2))]; f[f > 1e3] = 0
    for lev in np.arange(t0, f.max(), t0):
        for c in cv2.findContours((f > lev).astype('uint8'), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)[0]:
            if len(c) < 1.6*R: continue
            q = np.c_[r.x0+(c[:, 0, 0]+.5)/R, r.y1-(c[:, 0, 1]+.5)/R]; q = gaussian_filter1d(np.r_[q, q[:1]], .4*R, axis=0, mode='wrap'); l = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]; n = max(3, int(l[-1]/t0)); rows.append(np.c_[tuple(np.interp(np.arange(n)*l[-1]/n, l, q[:, a]) for a in (0, 1))])
    q = np.concatenate(rows); q = q[r.at(used, q) & ~bumps.area(q)]; g = np.r_[g, spread(far(q, .62*t0), .69*t0)]
    for t in sorted({t for _, t in zones}): q = inner(hexgrid(t, r.x0, r.y0, r.x1, r.y1)); q = q[(abs(size(q)-t) < .01) & (r.at(dg, q) > .25)]; q = q[~bumps.area(q)]; g = np.r_[g, far(q, .62*t)]
    print(f'{len(g)} points, {len(E)} fixed edges; triangulating in Blender', flush=True)

    # --- triangulation and face classes
    o = cdt(g, np.array(E)); V, F, ov = o['V'].astype(float), o['F'], o['ov']; NV = len(V); p = V[F]; u, w = p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]; area = (u[:, 0]*w[:, 1]-u[:, 1]*w[:, 0])/2; F[area < 0] = F[area < 0][:, ::-1]; area = abs(area)
    zt = np.r_[np.array(kind), np.full(nB-len(P), 4), np.where(r.at(L_, g[nB:]), 1, 0)]; Zv = np.where(ov >= 0, zt[ov], -1); isg = np.isin(ov, list(top)); on_kerb = isg[F].any(1)
    key = lambda e: np.minimum(e[:, 0], e[:, 1]).astype('i8')*NV+np.maximum(e[:, 0], e[:, 1]); fe = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); fi = np.tile(np.arange(len(F)), 3); hh = key(fe); fixed = np.isin(hh, key(o['E'][o['st']]))
    s = np.argsort(hh, kind='stable'); par = hh[s][1:] == hh[s][:-1]; a, b, free = fi[s][:-1][par], fi[s][1:][par], ~fixed[s][:-1][par]; part = connected_components(coo_matrix((np.ones(free.sum()), (a[free], b[free])), (len(F), len(F))), directed=False)[1]
    vote = np.zeros((part.max()+1, 256))   # all faces between fixed edges get the class that covers most of them
    for x in ((1/3, 1/3, 1/3), (.6, .2, .2), (.2, .6, .2), (.2, .2, .6)): np.add.at(vote, (part, r.at(K, np.einsum('ijk,j->ik', V[F], x))), area/4)
    cls = vote.argmax(1)[part]; agree = vote.max(1).sum()/vote.sum(); dol = Zv == 1; kerb = np.where(on_kerb, np.where(dol[F].any(1) & (isg[F].sum(1)+dol[F].sum(1) == 3), 1, 2), 0).astype('uint8')
    for i in np.nonzero(on_kerb)[0]: cls[i] = kerbv[ov[next(v for v in F[i] if isg[v])]][2]

    # --- heights
    z = np.full(NV, np.nan)
    for n in (0, 1, 4): z[Zv == n] = Z(n, V[Zv == n])
    i = np.nonzero(Zv == 3)[0]
    if len(i): kv = [kerbv[ov[x]] for x in i]; z[i] = Z(1, g[[x[0] for x in kv]])+[x[1] for x in kv]
    for i in np.nonzero(Zv < 0)[0]: s = np.unique(F[(F == i).any(1)]); s = s[(s != i) & (Zv[s] >= 0)]; z[i] = z[s].mean() if len(s) else Z(int(r.at(L_, V[i][None])[0]), V[i][None])[0]   # crossings of fixed edges
    bad = ~np.isfinite(z)
    if bad.any():
        c = np.unique(np.floor(V[bad]/50).astype(int), axis=0)*50+25+np.array(cfg.origin); sys.exit(f'{bad.sum()} vertices have no height: no ground points within about 120 m. Get more data or shrink the bounds. Areas of 50 m around:\n'+'\n'.join(f'  E{e:.0f} N{n:.0f}' for e, n in c[:20]))
    z += bumps.height(V); dist = r.at(D, V[F].mean(1)); V = np.c_[V, z].astype('f4'); F = F.astype('int32')
    np.savez_compressed(cfg.path('model/mesh.npz'), V=V, F=F, cls=cls.astype('uint8'), dist=dist.astype('f4'), kerb=kerb, names=np.array(list(codes)), codes=np.array(list(codes.values())))

    # --- places without measurements
    n = 2; W, H = int(np.ceil((r.x1-r.x0)*n)), int(np.ceil((r.y1-r.y0)*n)); m = np.ones((H, W), 'uint8'); m[np.clip(((r.y1-G[:, 1])*n).astype(int), 0, H-1), np.clip(((G[:, 0]-r.x0)*n).astype(int), 0, W-1)] = 0; lim = max(1.5, 3/np.sqrt(Z.density))
    m = (cv2.distanceTransform(m, cv2.DIST_L2, 5)/n > lim) & (cv2.resize(D, (W, H), interpolation=cv2.INTER_NEAREST) < 20); k, lab, st, c = cv2.connectedComponentsWithStats(m.astype('uint8')); gaps = [('ground', r.x0+(c[i, 0]+.5)/n, r.y1-(c[i, 1]+.5)/n, st[i, 4]/n/n) for i in range(1, k)]
    if len(miss): q = connected_components(coo_matrix((np.ones(len(x := cKDTree(miss).query_pairs(2.5, output_type='ndarray'))), tuple(x.T)), (len(miss),)*2), directed=False)[1]; gaps += [('kerb', *miss[q == i][len(miss[q == i])//2], 1.5*(q == i).sum()) for i in range(q.max()+1)]
    gaps.sort(key=lambda x: (x[0], -x[3]))
    with open(cfg.path('model/mesh_gaps.csv'), 'w', newline='') as f: csv.writer(f).writerows([('kind', 'E', 'N', 'm2_or_m')]+[(k, round(x+cfg.origin[0], 1), round(y+cfg.origin[1], 1), round(s, 1)) for k, x, y, s in gaps])

    # --- report
    X = topology(V, F); print(f'{len(F)} triangles, {NV} vertices ({(Zv < 0).sum()} added at crossings);', ', '.join(f'{k} {v}' for k, v in X.items())); print(f'classes agree with the raster on {100*agree:.2f}% of the area')
    dl = np.linalg.norm(V[fe[:, 0]]-V[fe[:, 1]], axis=1); al = thin(V, F); lims = [-1, 0]+[a for a, _ in zones]
    for a, b in zip(lims, lims[1:]):
        s = (dist > a) & (dist <= b) & (kerb == 0)
        if s.any(): print(f'  {"used surfaces" if b == 0 else f"over {a:g} m" if b > 1e8 else f"{a:g}-{b:g} m":14s} {s.sum():7d} triangles, median edge {np.median(dl[np.tile(s, 3)]):5.2f} m, under 10 cm high: {(al[s] < .1).sum()}')
    print(f'kerbs: {(kerb > 0).sum()} triangles,', ', '.join(f'{b:.0f} of {a:.0f} m median {100*h:.1f} cm' for a, b, h in sorted(rep, key=lambda x: -x[1]) if b) or 'none found'); print(f'without measurements: {sum(k == "ground" for k, *_ in gaps)} areas over {lim:.1f} m from a ground point, {sum(s for k, *_, s in gaps if k == "kerb"):.0f} m of edges with unknown kerb -> model/mesh_gaps.csv')
    if bumps.b: print(f'{len(bumps.b)} bumps added')
    if any(X.values()) or abs(area.sum()-(r.x1-r.x0)*(r.y1-r.y0)) > 1: sys.exit(f'THE MESH IS BROKEN (area {area.sum():.0f}, expected {(r.x1-r.x0)*(r.y1-r.y0):.0f} m2): do not use it')

if __name__ == '__main__':
    v = np.zeros((6, 6), bool); h = v.copy(); M = np.zeros((5, 5), int); M[1:4, 1:4] = 1; v[:5, 1:5] = M[:, 1:] != M[:, :-1]; h[1:5, :5] = M[1:] != M[:-1]; L = chains(v, h, set()); assert len(L) == 1 and len(L[0]) == 13 and L[0][0] == L[0][-1]
    t = np.array([1]*6+[0]+[1]*6+[0]*6+[1]+[0]*6, bool); assert runs(t, np.arange(26)*1.5, False).tolist() == [True]*13+[False]*13
    if len(sys.argv) > 1: sys.exit(__doc__)
    main()
