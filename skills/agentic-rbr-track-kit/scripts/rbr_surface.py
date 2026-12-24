"""UVs, vertex colours and materials of the ground -> model/surface.npz and entries in model/materials.json.
Usage: rbr_surface.py [--ortho IMAGE] [--seed 1] [--near 40] [--far 650] [--gain 0.9]      (after rbr_mesh.py; textures come from rbr_textures.py)
--ortho: GeoTIFF, or PNG/JPG with a world file, in the project EPSG (see rbr_ortho_reproject.py). Only its brightness is used, never its picture.
  Without it the ground gets a slow invented change of tone (+-8%), which only hides repetition.
--near: metres from the driven surfaces with collision, --far: beyond this the material goes to the Far blocks. The exporter draws Near up to
  about 600 m and Far from about 550 m, so keep --far above 600.  --gain: brightness of flat ground; the rest is headroom for lighter spots.
Material '<class>.<variant>_<near|any|far>': worn/sand = patches and sand on asphalt, worn on grass, verge_* = edge strip, plain = one texture.
Colour = tone x sky light by slope, because the RBR shader does not light the ground from its normals. Alpha = share of Texture 2.
All widths and strengths below were eyeballed on one site (urban asphalt). Run again after every new mesh."""
import argparse, json, os, sys, cv2, numpy as np
from scipy.ndimage import map_coordinates
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from rbr_classes import grid
from rbr_config import load
from rbr_textures import TILE, VERGES, VERGE_N, VERGE_U, VERGE_W, verge_v

HARD = 'concrete', 'paving', 'pavement'     # no strips of their own: the softer side gets the asphalt strip
STEP = .25                                   # metres between samples of an edge line
KERB_LINE = .33                              # V of the front top edge of a kerb (m): the side goes down from it, the top goes up
ANGLE = np.radians(2.3)                      # patches do not run parallel to the first texture


def load_ortho(path, cfg):
    """Grey image, west, north, pixel size x and y."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    if not os.path.isfile(path): sys.exit(f'{path}: no such file')
    base, ext = os.path.splitext(path); w = next((base+x for x in ('.pgw', '.jgw', '.tfw', '.wld', ext+'w') if os.path.isfile(base+x)), None)
    if w:
        a, d, b, e, x, y = (float(v) for v in open(w).read().split()[:6])
        if abs(b)+abs(d) > 1e-9 or a <= 0 or e >= 0: sys.exit(f'{w}: rotated or mirrored image, run rbr_ortho_reproject.py first')
        pos = x-a/2, y-e/2, a, -e
    elif ext.lower() in ('.tif', '.tiff'):
        import tifffile
        from rbr_ortho_reproject import georef
        with tifffile.TiffFile(path) as T: *pos, epsg = georef(T.pages[0], path)
        if epsg != cfg.epsg: sys.exit(f'{path}: EPSG:{epsg}, the project uses EPSG:{cfg.epsg}: run rbr_ortho_reproject.py first')
    else: sys.exit(f'{path}: no world file (.pgw, .jgw, .tfw) beside it')
    try: im = np.asarray(Image.open(path).convert('L'))
    except Exception: import tifffile; im = tifffile.imread(path); im = im if im.ndim == 2 else im[..., :3].mean(2).astype('uint8')
    return im, pos[0]-cfg.origin[0], pos[1]-cfg.origin[1], pos[2], pos[3]


def ortho_on_grid(path, cfg):
    """Brightness on the class raster, 0 = no data. No rotation, so rows and columns can be looked up separately."""
    im, x, y, sx, sy = load_ortho(path, cfg); x0, y1, W, H, R = grid(cfg); k = max(1, round(1/R/sx)); im = cv2.blur(im, (k, k)) if k > 1 else im
    c, r = np.floor((x0+(np.arange(W)+.5)/R-x)/sx).astype(int), np.floor((y-(y1-(np.arange(H)+.5)/R))/sy).astype(int); L = np.zeros((H, W), 'float32'); i, j = (r >= 0) & (r < im.shape[0]), (c >= 0) & (c < im.shape[1])
    if not i.any() or not j.any(): sys.exit(f'{path}: does not touch the stage bounds')
    L[np.ix_(i, j)] = im[np.ix_(r[i], c[j])]; print(f'ortho covers {(L > 0).mean():.0%} of the bounds'); return L


def chains(V, e, rng):
    """Edges -> samples every STEP m along connected lines: x, y, z, length, direction (2), strip number.
    The strip changes every 16-32 m, only at a vertex, and the length is stretched a little so that this happens where all strips are identical."""
    at = {}; out = []; s = 0.; used = np.zeros(len(e), bool); P = np.array((.35, .3, .2, .15)[:VERGE_N])
    for j, (a, b) in enumerate(e.tolist()): at.setdefault(a, []).append((j, b)); at.setdefault(b, []).append((j, a))
    for start in sorted(at, key=lambda v: len(at[v]) == 2):       # open ends and junctions first, closed loops last
        for j, v in at[start]:
            a = start; w = []; sw = [0.]
            while not used[j]:
                used[j] = True; p, q = V[a].astype(float), V[v].astype(float); l = np.hypot(*(q-p)[:2]); k = np.r_[np.arange(0, l, STEP), l]; f = k/max(l, 1e-9)
                w.append(np.c_[p+(q-p)*f[:, None], sw[-1]+k, np.tile((q-p)[:2]/max(l, 1e-9), (len(k), 1))]); sw.append(sw[-1]+l); more = [x for x in at[v] if not used[x[0]]]
                if len(at[v]) != 2 or not more: break
                a, (j, v) = v, more[0]
            if not w: continue
            w = np.vstack(w); sw = np.array(sw); cut = [0.]; strip = [int(rng.choice(len(P), p=P/P.sum()))]
            while sw[-1]-cut[-1] > 22:
                x = sw[abs(sw-cut[-1]-rng.choice((16, 24, 32), p=(.5, .3, .2))).argmin()]
                if x < cut[-1]+6 or x > sw[-1]-6: break
                p = P.copy(); p[strip[-1]] = 0; cut.append(x); strip.append(int(rng.choice(len(P), p=p/p.sum())))
            nr = np.clip(np.searchsorted(cut, w[:, 3], 'right')-1, 0, len(strip)-1); cut.append(sw[-1])
            if sw[-1] > 6: w[:, 3] = np.interp(w[:, 3], cut, np.r_[0, np.cumsum(np.maximum(np.round(np.diff(cut)/VERGE_U), 1)*VERGE_U)])
            out.append(np.c_[w[:, :3], s+w[:, 3], w[:, 4:], np.array(strip)[nr]]); s = np.ceil((s+w[-1, 3])/VERGE_U)*VERGE_U+7*VERGE_U
    return np.vstack(out)


def along(T, C, W, near, near_c):
    """Length along the line for each corner. Where the corners hit different lines or go round an end, the direction at the face centre decides."""
    u = W[near, 3]; al = W[near_c, 3][:, None]+((T[..., :2]-W[near_c, :2][:, None])*W[near_c, 4:6][:, None]).sum(-1); bad = abs(u-al).max(1) > .9; return np.where(bad[:, None], al, u)


def whole(uv): return uv-np.floor(uv.mean(1))[:, None]           # keeps UVs small: the game stores them with limited precision


def area(q): return abs((q[:, 1, 0]-q[:, 0, 0])*(q[:, 2, 1]-q[:, 0, 1])-(q[:, 1, 1]-q[:, 0, 1])*(q[:, 2, 0]-q[:, 0, 0]))


def shared_edges(F):
    """Sorted vertex pairs, and the two faces of every edge that has two."""
    e = np.sort(np.stack([F, np.roll(F, -1, 1)], -1).reshape(-1, 2), 1); face = np.repeat(np.arange(len(F)), 3); o = np.lexsort(e.T); a, b = o[:-1], o[1:]; m = (e[a] == e[b]).all(1); rim = np.ones(len(e), bool); rim[a[m]] = rim[b[m]] = False
    return e[a[m]], face[a[m]], face[b[m]], face[rim]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--ortho'); p.add_argument('--seed', type=int, default=1); p.add_argument('--near', type=float, default=40); p.add_argument('--far', type=float, default=650); p.add_argument('--gain', type=float, default=.9); a = p.parse_args()
    if not 0 < a.near < a.far: sys.exit('--near must be smaller than --far')
    cfg = load(); rng = np.random.default_rng(a.seed)
    for f in ('mesh', 'classes'):
        if not os.path.isfile(cfg.path(f'model/{f}.npz')): sys.exit(f'model/{f}.npz not found: run rbr_{f}.py first')
    d = np.load(cfg.path('model/mesh.npz')); V, F, dist = d['V'], d['F'], d['dist']; K = np.load(cfg.path('model/classes.npz'))['cls']; x0, y1, W, H, R = grid(cfg)
    if K.shape != (H, W): sys.exit('model/classes.npz does not fit the bounds in stage.json: run rbr_classes.py and rbr_mesh.py again')
    code = {n: s['code'] for n, s in cfg.surfaces.items()}; label = {c: n for n, c in code.items()}; miss = set(np.unique(d['cls']).tolist())-set(label)
    if miss: sys.exit(f'model/mesh.npz: class codes {sorted(miss)} are not in stage.json')
    name = np.array([label[c] for c in d['cls'].tolist()], dtype='U40'); kerb = d['kerb'] if 'kerb' in d.files else np.zeros(len(F), int); name[kerb > 0] = 'kerb'; is_ = lambda n: name == n
    T = V[F].astype(float); C = T.mean(1); N = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); N /= np.linalg.norm(N, axis=1)[:, None]+1e-12
    cell = lambda q: (np.clip((y1-q[..., 1])*R, 0, H-1).astype(int), np.clip((q[..., 0]-x0)*R, 0, W-1).astype(int)); inside = T*.98+C[:, None]*.02      # just inside the face, so that an edge is read from its own side
    def noise(metres):    # smooth 0..1, one value about every `metres`
        g = rng.random((256, 256)); return np.clip(map_coordinates(g, [T[..., 1]/metres % 256, T[..., 0]/metres % 256], order=1, mode='grid-wrap')*1.3-.15, 0, 1)
    spots, slow = noise(3.), .5*(noise(25.)+noise(60.))
    def depth(n): return cv2.distanceTransform(np.pad(K == code[n], 1, constant_values=True).astype('uint8'), cv2.DIST_L2, 5)[1:-1, 1:-1][cell(inside)]/R     # metres to the nearest other class

    # --- tone
    tone = 1+.16*(slow-.5)
    if a.ortho:
        L = ortho_on_grid(a.ortho, cfg)
        for n in np.unique(name[kerb == 0]):
            f = is_(n); m = ((K == code[n]) & (L > 0)).astype('float32')
            if not m.any(): continue
            s = (15 if n == 'grass' else 4)*R/10; w = cv2.GaussianBlur(m, (0, 0), s); q = cell(T[f]*.92+C[f][:, None]*.08); t = (cv2.GaussianBlur(L*m, (0, 0), s)/np.maximum(w, 1e-3))[q]/np.median(L[m > 0])
            tone[f] = np.where(w[q] < .05, 1, np.clip(t, .6, 1.5))**{'grass': .55, 'asphalt': .4}.get(n, .8)        # damped: the photo also holds shadows and cars
        del L

    # --- texture 1: planar, kerbs along their line
    UV = T[..., :2].copy(); tile = np.array([TILE.get(n, (4, 4)) for n in name], float); e2, fa, fb, rim = shared_edges(F); m = (np.minimum(kerb[fa], kerb[fb]) == 1) & (np.maximum(kerb[fa], kerb[fb]) == 2); k = np.flatnonzero(kerb)
    if len(k) and m.any():
        S = chains(V, e2[m], rng); g = cKDTree(S[:, :3]); r, i = g.query(T[k].reshape(-1, 3)); i = i.reshape(-1, 3); r = np.where(np.isin(F[k], e2[m]), 0, r.reshape(-1, 3)); UV[k, :, 0] = along(T[k], C[k], S, i, g.query(C[k])[1]); UV[k, :, 1] = KERB_LINE+np.where(kerb[k] == 1, -1, 1)[:, None]*r
    elif len(k): sys.exit('model/mesh.npz: kerb faces without an edge between side (1) and top (2)')
    UV = whole(UV/tile[:, None])

    # --- texture 2: patches, sand, worn grass
    A = np.zeros(F.shape); var = np.full(len(F), 'plain', dtype='U24'); rot = T[..., :2] @ np.array([[np.cos(ANGLE), -np.sin(ANGLE)], [np.sin(ANGLE), np.cos(ANGLE)]]); tex = np.full(len(F), '', dtype='U24')
    if is_('asphalt').any():
        f = is_('asphalt'); D = depth('asphalt'); s = np.clip(1-D/(.5+1.8*spots), 0, 1)*(.25+.6*spots); sand = f & (s.max(1) > .3); var[f], var[sand] = 'worn', 'sand'; A[sand] = s[sand]; f &= ~sand
        A[f] = (np.clip(.15+1.7*(spots-.35)+1.2*(1-tone), 0, 1)*.8*np.clip((D-1)/1.5, 0, 1))[f]; tex[f], tex[sand] = 'asphalt_worn', 'asphalt_sand'
    if is_('grass').any(): f = is_('grass'); A[f] = (np.clip(1-depth('grass')/2.2, 0, 1)*(.45+.6*spots)+.5*np.clip(slow*2-1.1, 0, 1))[f]; var[f] = 'worn'; tex[f] = 'grass_worn'
    UV2 = whole(rot/np.array([TILE.get(t, (4, 4)) for t in tex])[:, None]); UV0, var0, tex0, A0 = UV2.copy(), var.copy(), tex.copy(), A.copy()

    # --- edges between two surfaces: UV2 along the edge, strip atlas as texture 2
    on = np.zeros(F.shape, bool); best = np.full(len(F), np.inf); blend = np.zeros(len(F), bool); pairs = [((x,), (y,), t, False) for (x, y), t in VERGES.items()]+[(HARD, (y,), t, True) for (x, y), t in VERGES.items() if x == 'asphalt']
    for A_, B_, t, soft_only in pairs:
        ia, ib = np.isin(name, A_), np.isin(name, B_); m = ((ia[fa] & ib[fb]) | (ib[fa] & ia[fb])) & (np.minimum(dist[fa], dist[fb]) < 25)
        if not m.any(): continue
        S = chains(V, e2[m], rng); g = cKDTree(S[:, :2]); edge = np.zeros(len(V), bool); edge[e2[m]] = True; f = np.flatnonzero((ib if soft_only else ia | ib) & edge[F].any(1)); r, ic = g.query(C[f, :2]); w = r < best[f]; f, ic = f[w], ic[w]; best[f] = r[w]
        r, i = g.query(T[f][..., :2].reshape(-1, 2)); r = np.where(edge[F[f]], 0, r.reshape(-1, 3)); side = np.where(ib[f], 1, -1)[:, None]
        UV2[f] = whole(np.stack([along(T[f], C[f], S, i.reshape(-1, 3), ic)/VERGE_U, 0*r], -1)); UV2[f, :, 1] = verge_v(S[ic, 6][:, None], side*np.minimum(r, VERGE_W/2-.15)); on[f] = A[f] = edge[F[f]]; var[f] = tex[f] = t; blend[f] = not soft_only
    strip = np.char.startswith(var, 'verge_'); flat = strip & (VERGE_U*VERGE_W*VERGE_N*area(UV2) < .3*area(T[..., :2])); on[flat] = False       # a face lying wholly on the edge has one V: it would show streaks
    UV2[flat], var[flat], tex[flat], A[flat] = UV0[flat], var0[flat], tex0[flat], A0[flat]

    # a vertex shared by two variants of one class shows Texture 1 only, so there is no seam
    _, cn = np.unique(name, return_inverse=True); _, vn = np.unique(var, return_inverse=True); q = np.unique(np.c_[F.ravel(), np.repeat(cn, 3), np.repeat(vn, 3)], axis=0); q, many = np.unique(q[:, 0]*64+q[:, 1], return_counts=True); A[np.isin(F.astype('int64')*64+cn[:, None], q[many > 1]) & ~on] = 0

    # --- colour
    up = np.clip(N[:, 2:], 0, 1); RGB = np.clip(a.gain*tone*np.where(kerb[:, None] > 0, .62+.38*up, .5+.5*up), 0, 1); m = on & blend[:, None]; mean = np.bincount(F[m], RGB[m], len(V))/np.maximum(np.bincount(F[m], minlength=len(V)), 1); RGB[m] = mean[F[m]]     # same tone on both sides of an edge

    # --- blocks. Ground without collision inside the course would be a hole for the car: such islands stay near
    off = dist > a.near; m = off[fa] & off[fb]; comp = connected_components(coo_matrix((np.ones(m.sum()), (fa[m], fb[m])), (len(F),)*2), False)[1]; island = off & ~np.isin(comp, np.unique(comp[rim[off[rim]]])); off &= ~island
    full = np.char.add(np.char.add(np.char.add(name, '.'), var), np.where(~off, '_near', np.where(dist > a.far, '_far', '_any'))); mats, mat = np.unique(full, return_inverse=True)
    color = np.dstack([RGB, RGB, RGB, np.clip(A, 0, 1)]).astype('float32'); assert all(np.isfinite(x).all() for x in (UV, UV2, color)), 'NaN in the result: check the mesh with rbr_check_mesh.py'
    np.savez_compressed(cfg.path('model/surface.npz'), uv=UV.astype('float32'), uv2=UV2.astype('float32'), color=color, mat=mat.astype('int32'), materials=mats)

    # --- materials.json: only the names made here are replaced, other entries stay
    j = cfg.path('model/materials.json'); J = json.load(open(j, encoding='utf-8')) if os.path.isfile(j) else {}; J = {k: v for k, v in J.items() if v.get('by') != 'rbr_surface'}; need = set()
    for x in np.unique(np.char.add(np.char.add(name, '|'), np.char.add(np.char.add(var, '|'), tex))):
        n, v, t = str(x).split('|'); J[f'{n}.{v}'] = {'texture': n+'.png', **({'texture2': t+'.png'} if t else {}), 'alpha': False, 'type': 'GEOM_BLOCK', 'physical': cfg.surfaces['pavement' if n == 'kerb' else n]['physical'], 'by': 'rbr_surface'}; need |= {n+'.png'} | ({t+'.png'} if t else set())
    json.dump(J, open(j, 'w', encoding='utf-8'), indent=1); lost = [x for x in sorted(need) if not os.path.isfile(cfg.path('model/textures/'+x))]
    for x, c in zip(mats, np.bincount(mat)): print(f'  {x:44s}{c:8d}')
    print(f'{len(F)} triangles, {len(mats)} materials; edge strips on {int((strip & ~flat).sum())} faces, {int(flat.sum())} faces on the edge itself left out; islands kept near: {int(island.sum())}; largest UV {abs(UV).max():.1f}; tone {tone.min():.2f}-{tone.max():.2f}')
    if lost: print('MISSING in model/textures (run rbr_textures.py or draw them):', ', '.join(lost))


if __name__ == '__main__': main()
