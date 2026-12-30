"""Tyre marks of a rally car: racing line, speed, then dark strips where cars start, brake hard and take tight slow corners.
Usage: rbr_tyre_marks.py [--on asphalt concrete paving] [--slow 40] [--grip 6.7] [--accel 3.7] [--brake 10] [--top 42] [--seed 1]     (from the project folder, after rbr_line.py, rbr_mesh.py and rbr_collision_objects.py)
       rbr_tyre_marks.py --self-test
Input: model/line.npz, classes.npz, mesh.npz; collision_objects.npz if present (tyres, walls: the car keeps clear of them). Output: model/objects_tyre_marks.npz, which rbr_scene.py takes by itself, model/textures/tyre_marks.png, and model/tyre_marks.png, a plan from above: blue = path of the car, red = braking, orange = corner, green = start.
sources/route/tyre_marks.csv, optional, metres of the driveline: from_m,to_m,kind,offset. kind none: no marks here; braking or corner: marks of one more car, its path offset metres to the left in the middle of the range (other crews take other lines).
The places are computed, not seen: check them with onboard video and show the user the plan before the scene. Compare the printed stage time with the onboard, and change --grip, --accel, --brake and --top until it fits.
Defaults: one asphalt stage in December. --on: only hard surfaces; rubber leaves no marks on gravel, dirt or grass. Then run rbr_shadows.py with --skip tyre_marks."""
import argparse, csv, os, sys, numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter1d as smooth
from scipy.optimize import lsq_linear
from scipy.sparse import diags, eye, vstack

HALF, REACH = 1.15, 3.2   # half a car with a margin; how far the car may leave the driveline, m
ROWS = 30, 42, 56, 72, 90, 42   # strength of the texture rows: five marks from weak to strong, then the rubbered strip of all crews
TRACK, LIFT = .75, .015   # wheels left and right of the path; height above the road, m


def normals(q): t = np.gradient(q, axis=0); t /= np.hypot(*t.T)[:, None]+1e-12; return np.c_[-t[:, 1], t[:, 0]]


def bend(q, s=2):   # curvature, 1/m, left positive
    g = np.gradient(q, axis=0); d = smooth(g, s, axis=0); return np.gradient(np.unwrap(np.arctan2(d[:, 1], d[:, 0])))/(np.hypot(*g.T)+1e-12)


def path(P, room, hold):
    """Least curvature between the edges. P: driveline each metre; room(points) = metres to the next edge or obstacle; a point moves only across the line. The first `hold` points stay."""
    C = smooth(P, 2, axis=0); N = normals(C); k = bend(C, 3); a = np.arange(-REACH, REACH+.05, .1); ok = room((C[:, None]+a[None, :, None]*N[:, None]).reshape(-1, 2)).reshape(len(P), -1) >= HALF
    ok &= a[None]*k[:, None] < .6; lo, hi = np.zeros(len(P)), np.zeros(len(P))   # never through the centre of the bend
    for i, w in enumerate(ok):
        f = np.flatnonzero(w)
        if i < hold or not len(f): continue
        s = f[np.abs(f-len(a)//2).argmin()]
        if abs(a[s]) > .8: continue   # free space beside the line is another road
        l = h = s
        while l > 0 and w[l-1]: l -= 1
        while h < len(a)-1 and w[h+1]: h += 1
        lo[i], hi[i] = a[l], a[h]
    m = len(P); D = diags([1., -2., 1.], [0, 1, 2], shape=(m-2, m)); A = vstack([D@diags(N[:, 0]), D@diags(N[:, 1]), .002*eye(m)]).tocsr()
    x = lsq_linear(A, -np.r_[D@C[:, 0], D@C[:, 1], np.zeros(m)], bounds=(lo-1e-3, hi+1e-3), max_iter=200, lsmr_tol='auto').x; return C+x[:, None]*N


def speed(q, start, grip, accel, brake, top):
    """Speed with braking, speed without braking (both m/s), seconds from the start."""
    ds = np.hypot(*np.diff(q, axis=0).T); f = np.minimum(np.sqrt(grip/np.maximum(np.abs(bend(q)), 1e-4)), top); f[:start+1] = .1
    for i in range(start+1, len(f)): f[i] = min(f[i], np.sqrt(f[i-1]**2+2*accel*ds[i-1]))
    v = f.copy()
    for i in range(len(v)-2, start, -1): v[i] = min(v[i], np.sqrt(v[i+1]**2+2*brake*ds[i]))
    t = np.r_[0, np.cumsum(2*ds/np.maximum(v[1:]+v[:-1], .2))]; return v, f, t-t[start]


def runs(m, n=1): e = np.flatnonzero(np.diff(np.r_[0, np.asarray(m, int), 0])); return [(a, b) for a, b in zip(e[::2], e[1::2]) if b-a >= n]


def marks(q, v, f, start, finish, hard, slow, seed=1, own=(), room=None):
    """List of (kind, texture row, width, points each .5 m). q: path each metre from metre 0 of the driveline; hard(points) = a mark may lie here; own: rows of the csv."""
    r = np.random.default_rng(seed); s = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]; idx = np.arange(len(q)); N = normals(smooth(q, 1.5, axis=0)); k = bend(q); at = lambda i: np.interp(i, idx, s); out = []
    off = lambda i: any(a <= i <= b for a, b, kind, _ in own if kind == 'none')

    def strip(kind, row, width, a, b, side):   # a, b: metres along the path; side: metres left of it, number or function
        x = np.arange(a, b+.01, .5); i = np.interp(x, s, idx); n = np.c_[np.interp(i, idx, N[:, 0]), np.interp(i, idx, N[:, 1])]; n /= np.hypot(*n.T)[:, None]+1e-12
        p = np.c_[np.interp(x, s, q[:, 0]), np.interp(x, s, q[:, 1])]+(side(x) if callable(side) else np.full(len(x), side))[:, None]*n; ok = np.array([not off(j) for j in i], bool)
        for d in (-1, 0, 1): ok &= hard(p+d*(width/2+.05)*n)
        out.extend((kind, int(np.clip(row, 0, 5)), width, p[c:d]) for c, d in runs(ok, 6))

    def corner(a, b, power, side=lambda x: 0*x, crews=1):
        out_ = -np.sign(k[int(a):int(b)+1].mean()) or 1.; A, B = at(a), at(b)
        for j in range(crews):   # the back slides out a little, the outer wheel marks more
            w = r.normal(0, .3) if j else 0; p, e = A+r.uniform(0, .3)*(B-A)*(j > 0), B-r.uniform(0, .3)*(B-A)*(j > 0); arc = lambda x, c: c+w+side(x)+out_*(.12+.25*power)*np.sin(np.pi*np.clip((x-p)/(e-p), 0, 1))
            strip('corner', round(1.4+2.6*power-.8*j), .22, p, e, lambda x: arc(x, out_*TRACK))
            if j < 2: strip('corner', min(round(2*power-.8*j), 3), .18, p+2, e-2, lambda x: arc(x, -out_*TRACK))

    for w, row, l in ((0, 4, 9), (.1, 3, 6.5), (-.12, 2, 5)):   # start: four wheels of a standing car, some crews
        for c in (-TRACK, TRACK): z = at(start); strip('start', row, .22, max(z-1.25+abs(w), 0), z+l, c+w); strip('start', row-1, .22, z+1.25+abs(w), z+l*.6, c+w*.6)
    seen = []
    for a, b in runs(v < f-.05):   # hard braking: 6 m/s or more
        if not start < a < finish or v[a]-v[b-1] <= 6 or any(np.hypot(*(q[a]-q[c])) < 14 and (q[min(a+3, len(q)-1)]-q[a])@(q[c+3]-q[c]) > 0 for c in seen): continue   # second lap: the same place once
        seen.append(a); A, B = at(a), min(at(b), at(a)+34); power = np.clip((v[a]-v[b-1]-5)/12, 0, 1); crews = [(0, 0, r.uniform(.85, 1))]+[(r.uniform(0, .3), r.normal(0, .3), r.uniform(.5, .95)) for _ in range(3)]
        for c in (-TRACK, TRACK):
            strip('braking', 5, .62, A+1, B+4, c)
            for j in range(3+(power > .5)): u, side, e = crews[j]; strip('braking', round(1+3*power-.8*j+(c*k[a:b+8].mean() < 0)*.6) if j else min(4, round(1+3*power)), .2, A+u*(B-A), A+max(e*(B-A), u*(B-A)+5), c+side)   # both wheels of one car together
    seen = []
    for a, b in runs((v < 14.5) & (np.abs(k) > 1/32) & (idx > start+5) & (idx < finish), 5):   # tight and slow
        w = a+v[a:b].argmin()
        if v[w] > slow or any(np.hypot(*(q[w]-q[c])) < 8 for c in seen): continue
        seen.append(w); power = np.clip((slow-v[w])/max(slow-5, 1), 0, 1); corner(max(a, w-14), min(b+2, w+18, len(q)-1), power, crews=2+(power > .3))
    for a, b, kind, o in own:   # another crew: leaves the path and comes back to it
        if kind == 'none': continue
        A, B = at(a), at(b); side = lambda x: o*np.sin(np.pi*np.clip((x-A)/(B-A), 0, 1)); x = np.arange(A, B, 1.); p = np.c_[np.interp(x, s, q[:, 0]), np.interp(x, s, q[:, 1])]; i = np.interp(x, s, idx); p = p+side(x)[:, None]*np.c_[np.interp(i, idx, N[:, 0]), np.interp(i, idx, N[:, 1])]
        if room is not None and (g := room(p).min()) < .95: sys.exit(f'sources/route/tyre_marks.csv {a:g}-{b:g} m: only {g:.2f} m from the path to an edge or obstacle, a car needs .95')
        if (g := 1/max(np.abs(bend(p, 3)[4:-4]).max(initial=0), 1e-6)) < 4.5: sys.exit(f'sources/route/tyre_marks.csv {a:g}-{b:g} m: radius {g:.1f} m, a rally car needs about 4.5')
        if kind == 'corner': corner(a, b, .4, side)
        else: [strip('braking', 3, .2, A, B, lambda x, c=c: side(x)+c) for c in (-TRACK, TRACK)]
    return out


def texture(file):   # U covers a whole mark: builds up slowly, fades at the end; V goes across, one row per strength
    from PIL import Image
    r = np.random.default_rng(7); h, w = 64, 1024; u = (np.arange(w)+.5)/w; v = np.abs((np.arange(h)+.5)/h*2-1)[:, None]; out = []
    for m in ROWS:
        g = smooth(r.normal(size=(h, w)), 40, axis=1); g /= g.std(); f = smooth(smooth(r.normal(size=(h, w)), 1.2, axis=0), 5, axis=1); f /= f.std()   # long streaks and fine grain
        a = m*np.clip((1-v)/.35, 0, 1)*np.clip(u/.1, 0, 1)*np.clip((1-u)/.4, 0, 1)*np.clip(1+.22*g+.16*f, .25, 1.6); a[[0, 1, -2, -1]] = 0; c = 34*(1+.06*f); out.append(np.dstack([c, c, c*1.03, np.clip(a, 0, 175)]))
    Image.fromarray(np.clip(np.vstack(out), 0, 255).astype('uint8'), 'RGBA').save(file)


def build(sl, z):
    """Strips as arrays for objects_*.npz. z(points) = height of the mesh."""
    V, F, U, O, n0, H = [], [], [], [], 0, len(ROWS)
    for j, (kind, row, width, p) in enumerate(sl):
        n = normals(p)*width/2; L, R = p+n, p-n; m = len(p); up = LIFT+.001*(j % 5); u = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; u /= u[-1]; e = 2/64   # marks that cross need different heights, or they flicker
        V.append(np.c_[np.vstack([L, R]), np.r_[z(L), z(R)]+up]); i = np.arange(m-1); F += [np.c_[m+i, m+i+1, i+1]+n0, np.c_[m+i, i+1, i]+n0]
        t = np.r_[np.c_[u, np.full(m, 1-(row+e)/H)], np.c_[u, np.full(m, 1-(row+1-e)/H)]]; U += [t[np.c_[m+i, m+i+1, i+1]], t[np.c_[m+i, i+1, i]]]; O.append(np.full(2*(m-1), j)); n0 += 2*m
    return np.vstack(V), np.vstack(F).astype('int32'), np.vstack(U).astype('float32'), np.concatenate(O)


def plan(file, K, codes, x0, y1, R, P, q, sl, pad=25, most=4000):
    import cv2
    lo, hi = P.min(0)-pad, P.max(0)+pad; s = min(4., most/max(hi-lo)); W, H = ((hi-lo)*s).astype(int); X, Y = lo[0]+(np.arange(W)+.5)/s, hi[1]-(np.arange(H)+.5)/s; c, r = np.floor((X-x0)*R).astype(int), np.floor((y1-Y)*R).astype(int); I = np.zeros((H, W), 'uint8'); a, b = (r >= 0) & (r < K.shape[0]), (c >= 0) & (c < K.shape[1]); I[np.ix_(a, b)] = K[np.ix_(r[a], c[b])]
    im = np.full((H, W, 3), (214, 230, 222), 'uint8'); im[np.isin(I, codes)] = 165; px = lambda p: [np.round((p-(lo[0], hi[1]))*(s, -s)*16).astype('int32')]; col = {'braking': (20, 20, 215), 'corner': (0, 140, 240), 'start': (60, 140, 0)}; cv2.polylines(im, px(q), False, (220, 90, 20), 1, cv2.LINE_AA, 4)
    for k, _, w, p in sl: cv2.polylines(im, px(p), False, col[k], max(1, round(w*s)), cv2.LINE_AA, 4)
    cv2.imencode('.png', im)[1].tofile(file)


def self_test():
    t = np.arange(0, np.pi*8, 1.)/8; P = np.vstack([np.c_[np.arange(-150., 0), np.zeros(150)], np.c_[8*np.sin(t), 8-8*np.cos(t)], np.c_[-np.arange(1., 100), np.full(99, 16.)]])   # straight, hairpin of 8 m to the left, straight
    from scipy.spatial import cKDTree
    T = cKDTree(P); room = lambda p: 4-T.query(p)[0]; q = path(P, room, 13); assert T.query(q)[0].max() <= 4-HALF+.15; e = lambda p: speed(p, 10, 6.7, 3.7, 10., 42.)[2][-1]; assert e(q) < e(smooth(P, 2, axis=0))   # faster than the driveline, inside the road
    v, f, tm = speed(q, 10, 6.7, 3.7, 10., 42.); assert v.argmin() == 0 or v[20:].min() < 11; hard = lambda p: p[:, 0] > -40; sl = marks(q, v, f, 10, 230, hard, 40/3.6, room=room); kinds = {a[0] for a in sl}; assert kinds == {'braking', 'corner'}, kinds   # start lies on soft ground: no marks
    assert all((p[:, 0] > -40).all() for _, _, _, p in sl); assert not [a for a in marks(q, v, f, 10, 230, hard, 40/3.6, own=[(0, 300, 'none', 0)])]
    more = marks(q, v, f, 10, 230, hard, 40/3.6, own=[(155, 172, 'corner', -.5)], room=room); assert len(more) > len(sl)
    try: marks(q, v, f, 10, 230, hard, 40/3.6, own=[(155, 172, 'corner', -9)], room=room); raise AssertionError('a path off the road passed')
    except SystemExit: pass
    V, F, U, O = build(sl, lambda p: p[:, 0]*.1); a, b, c = (V[F[:, i]] for i in range(3)); assert (np.cross(b-a, c-a)[:, 2] > 0).all() and len(U) == len(F) == len(O) and U.min() >= 0 and U.max() <= 1; assert np.allclose(V[:, 2]-V[:, 0]*.1, LIFT, atol=.0041); print('self-test ok')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--on', nargs='+'); [ap.add_argument('--'+n, type=float, default=d) for n, d in (('slow', 40.), ('grip', 6.7), ('accel', 3.7), ('brake', 10.), ('top', 42.))]; ap.add_argument('--seed', type=int, default=1); ap.add_argument('--self-test', action='store_true'); a = ap.parse_args()
    if a.self_test: return self_test()
    if min(a.slow, a.grip, a.accel, a.brake, a.top) <= 0: sys.exit('--slow, --grip, --accel, --brake and --top must be above 0')
    from rbr_config import load
    from rbr_check_mesh import height
    cfg = load(); on = a.on or [n for n in ('asphalt', 'concrete', 'paving') if n in cfg.surfaces]; bad = [n for n in on if n not in cfg.surfaces]
    if bad or not on: sys.exit(f'--on: name surface classes of stage.json: {", ".join(cfg.surfaces)}')
    for f in ('line', 'classes', 'mesh'):
        if not os.path.isfile(cfg.path(f'model/{f}.npz')): sys.exit(f'model/{f}.npz not found')
    ln = np.load(cfg.path('model/line.npz')); d = ln['d']-ln['d'][0]; P = np.stack([np.interp(np.arange(0, d[-1], 1.), d, ln['P'][:, i]) for i in (0, 1)], -1); start, finish = (float(ln[k]-ln['d'][0]) for k in ('start', 'finish'))
    K = np.load(cfg.path('model/classes.npz'))['cls']; x0, _, _, y1 = cfg.local_bounds; R = cfg.raster_res; driven = [s['code'] for s in cfg.surfaces.values() if s['driven']]; cell = lambda p: (np.floor((y1-p[:, 1])*R).astype(int).clip(0, K.shape[0]-1), np.floor((p[:, 0]-x0)*R).astype(int).clip(0, K.shape[1]-1)); free = np.isin(K, driven); f = cfg.path('model/collision_objects.npz')
    if os.path.isfile(f):
        import cv2
        C = np.load(f); w = free.astype('uint8'); px = lambda q: np.round(np.c_[(q[:, 0]-x0)*R, (y1-q[:, 1])*R]).astype('int32')
        for b in C['boxes'] if 'boxes' in C.files else (): c, s = np.cos(b[6]), np.sin(b[6]); cv2.fillConvexPoly(w, px(np.array([(b[0]+c*i*b[3]/2-s*j*b[4]/2, b[1]+s*i*b[3]/2+c*j*b[4]/2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))])), 0)
        for n in ('soft', 'bushes'):
            for b in C[n] if n in C.files else (): cv2.circle(w, px(b[None, :2])[0].tolist(), max(1, round(b[3]*R)), 0, -1)
        free = w.astype(bool)
    else: print('no model/collision_objects.npz: the path may run through tyres and walls')
    gap = distance_transform_edt(free)/R; room = lambda p: gap[cell(p)]; codes = [cfg.surfaces[n]['code'] for n in on]; hard = lambda p: np.isin(K[cell(p)], codes); own, f = [], cfg.path('sources/route/tyre_marks.csv')
    if os.path.isfile(f):
        for i, r in enumerate(csv.DictReader(open(f, encoding='utf-8-sig')), 2):
            try: g = float(r['from_m']), float(r['to_m']), r['kind'].strip(), float(r.get('offset') or 0)
            except (KeyError, TypeError, ValueError, AttributeError): sys.exit(f'sources/route/tyre_marks.csv line {i}: need from_m,to_m,kind,offset')
            if g[2] not in ('none', 'braking', 'corner') or not 0 <= g[0] < g[1] <= len(P)-1: sys.exit(f'sources/route/tyre_marks.csv line {i}: kind is none, braking or corner; 0 <= from_m < to_m <= {len(P)-1}')
            own.append(g)
    s0 = max(int(start)-2, 0); q = path(P, room, int(start)+3); v, f, t = speed(q, s0, a.grip, a.accel, a.brake, a.top); sl = marks(q, v, f, s0, finish, hard, a.slow/3.6, a.seed, own, room)
    if not sl: sys.exit(f'no marks: no start, hard braking or slow corner on {", ".join(on)}')
    me = np.load(cfg.path('model/mesh.npz')); z = lambda p: height(me['V'], me['F'], p)[0]
    V, F, U, O = build(sl, z)
    if not np.isfinite(V).all(): sys.exit(f'{(~np.isfinite(V)).any(1).sum()} points of the marks have no ground under them: is mesh.npz newer than line.npz?')
    os.makedirs(cfg.path('model/textures'), exist_ok=True); texture(cfg.path('model/textures/tyre_marks.png')); m = len(F); np.savez_compressed(cfg.path('model/objects_tyre_marks.npz'), V=V, F=F, uv=U, color=np.ones((m, 3, 3), 'float32'), mat=np.zeros(m, 'int32'), materials=['tyre_marks'], obj=O, names=[f'tyre_marks_decal_{j}' for j in range(len(sl))])   # "decal": no collision
    plan(cfg.path('model/tyre_marks.png'), K, driven, x0, y1, R, P, q, sl); n = {k: sum(s[0] == k for s in sl) for k in ('start', 'braking', 'corner')}; print(f'{len(sl)} marks {n}, {m} triangles; start to finish in {t[min(int(finish), len(t)-1)]:.1f} s: compare with the onboard; plan: model/tyre_marks.png')


if __name__ == '__main__': main()
