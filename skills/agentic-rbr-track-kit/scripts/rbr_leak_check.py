"""Leak check: finds the places where the car can leave the route, to the brake wall or to another part of the route, and draws them on a plan from above.
Usage: Blender -b COPY.blend --python-exit-code 1 --python scripts/rbr_leak_check.py -- DUMP.npz [--ground NAME]     (reads the scene, never saves it; work on a copy when another session builds)
       rbr_leak_check.py DUMP.npz [OUT_FOLDER] [--zones NAME ...] [--cell M]
       rbr_leak_check.py --self-test              synthetic corridors, no project needed
Input: collisions, fences and brake wall of the scene, found through the exporter properties; model/line.npz. --ground: ground object, default "ground" (its attribute cls gives the road edges on the plan).
Output (default model/leak_check/): openings.csv, plan.png, plan.svg, closeup_NN.png (1600 x 900, 8 px/m; together they cover every opening), and the list on screen. An opening is a finding, not an error: exit code 0.
O = stretch of 6 m or more without a barrier, looking square to the line. S = gap of 1.8-25 m between two barriers that is seen from the line. A gap with another wall behind it is a "pocket" and stands only in the table.
Method: the car is a circle of 0.9 m radius. A barrier is a chain of obstacles longer than 5 m with gaps up to 1.8 m, so a lone tree, post or tyre stack is none. Only shapes that reach into 0.15-1.4 m above the ground count.
Hedges (BENDABLE_TREE), tapes, light objects and steps in the ground do not stop the car. Heavy movable objects (TRAFFIC_PIG) count as a barrier, although the car may push them.
Counted twice: walls only, and walls with spectators and short-cut zones. The numbers O1, S1 on the plan belong to the second count. Numbers change with every run: quote the coordinates too.
Short-cut zones: SPECTATOR shapes in a collection or with a name prefix from --zones (default shortcut_zones). The brake wall is where an opening leads, not a barrier: a place closed only by it stays in the list.
Laps are found from the line itself: places driven more than once are reported once, a point-to-point stage has none. "Skips" is the route left out; "back" means the place was driven before, so the short cut is the same opening the other way.
Where the start or finish lane runs beside the lap, an O that skips a whole lap or more is a true finding when nothing stands between the lanes.
Not tested in the game: whether spectators and zones end the run, and whether the car gets through each opening. The limits come from one site [one site]."""
import argparse, os, sys
import numpy as np
try: import bpy
except ImportError: bpy = None

ap = argparse.ArgumentParser(prog='rbr_leak_check.py', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('dump', nargs='?'); ap.add_argument('out', nargs='?'); ap.add_argument('--ground', default='ground'); ap.add_argument('--zones', nargs='+', default=['shortcut_zones']); ap.add_argument('--cell', type=float, default=.1); ap.add_argument('--self-test', action='store_true')

def dump(path, ground):
    """Blender half: everything the check needs from the open scene, as one .npz."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    sc = bpy.context.scene; sc.view_layers[0].update(); g = sc.objects.get(ground); w = sc.rbr_scene_settings.brake_wall
    if not g or g.type != 'MESH': sys.exit(f'no ground mesh "{ground}" in the scene: name it with --ground')
    if not w or w.type != 'CURVE' or not w.data.splines: sys.exit('the scene has no brake wall curve (scene settings of the exporter)')
    me = g.data; me.calc_loop_triangles(); V = np.array([g.matrix_world @ v.co for v in me.vertices]); F = np.array([t.vertices for t in me.loop_triangles]); face = [t.polygon_index for t in me.loop_triangles]
    def attribute(n):
        if n not in me.attributes or me.attributes[n].domain != 'FACE': return np.zeros(0, int)
        return np.array([x.value for x in me.attributes[n].data], int)[face]
    B = BVHTree.FromPolygons(V.tolist(), F.tolist()); top = V[:, 2].max()+10; cube = [(a, b, c) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]; P, I, N, K, C, Z, T = [], [0], [], [], [], [], []
    home = {}   # collections of each object: o.users_collection searches all collections every time, over 10 minutes on a large scene
    for x in (sc.collection, *bpy.data.collections):
        for o in x.objects: home.setdefault(o.name, []).append(x.name)
    for o in sc.objects:
        if o.type == 'MESH':
            s = o.data.rbr_mesh_settings
            if s.mesh_type == 'FENCE': T += [[c for i in e.vertices for c in (o.matrix_world @ o.data.vertices[i].co)[:2]] for e in o.data.edges]
            if s.mesh_type == 'STATIC_SHAPE_COLLISION': role, physics, v = 'static', s.collision_physics.physics, [a.co for a in o.data.vertices]
            elif s.mesh_type == 'INTERACTIVE_OBJECT' and s.interactive_object_colmesh: k = s.interactive_object_colmesh; k = getattr(k, 'data', k); role, physics, v = 'movable', s.interactive_object_physics, [a.co for a in k.vertices]
            else: continue
        elif o.type == 'EMPTY' and o.rbr_object_settings.soft_collision: role, physics, v = 'soft', o.rbr_object_settings.collision_physics.physics, map(Vector, cube)
        else: continue
        q = [o.matrix_world @ a for a in v]
        if len(q) < 3: continue
        c = sum(q, Vector())/len(q); h = B.ray_cast(Vector((c.x, c.y, top)), Vector((0, 0, -1)))[0]
        P += q; I.append(len(P)); N.append(o.name); K.append((role, physics)); C.append('|'.join(home.get(o.name, ()))); Z.append(h.z if h else np.nan)
    s = w.data.splines[0]; wall = [(w.matrix_world @ p.co.to_3d())[:2] for p in (s.points or s.bezier_points)]
    np.savez_compressed(path, V=V, F=F, cls=attribute('cls'), kerb=attribute('kerb'), P=np.array(P, float).reshape(-1, 3), I=I, N=np.array(N, str), K=np.array(K, str).reshape(-1, 2), C=np.array(C, str), Z=np.array(Z, float), T=np.array(T, float).reshape(-1, 4), wall=np.array(wall), time=os.path.getmtime(bpy.data.filepath) if bpy.data.filepath else 0.)
    print(f'dump: {len(N)} collisions, {len(T)} fence edges, {len(wall)} brake wall points -> {path}')

if bpy:
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    if not a.dump: sys.exit('give the .npz to write after "--"')
    dump(a.dump, a.ground); sys.exit(0)

import csv, datetime, functools, re
from types import SimpleNamespace
import cv2
from scipy.spatial import Delaunay, QhullError, cKDTree
from PIL import Image, ImageDraw, ImageFont

CAR, CHAIN, BAND, GAP_MAX = .9, 5., (.15, 1.4), 25.   # m: radius of the car, shortest barrier, height band above the ground, widest S
SAME, NEAR, BACK = 60., 4., 400.                      # m along the route that still count as the same place; distance of two passes of one road; up to here a place behind is reported as "back"
LIMIT, REACH = 1e8, 150.                              # grid cells at once; m around the line when a big stage is cut into windows
HARD, HEAVY, PEOPLE, ZONE, WALL, HEDGE, LIGHT, OTHER = 1, 2, 3, 4, 5, 6, 7, 8   # what a shape is, or what a ray meets (WALL: brake wall, OTHER: another part of the route)
SETS = {'walls only': (HARD, HEAVY), 'with spectators and zones': (HARD, HEAVY, PEOPLE, ZONE)}

# --- route
def route(P, d, start, finish, stop):
    """The line at 1 m steps between start and stop: xy, m (metres from the start), heading t, left normal n, passes (metres of every pass over the same place), lap length or None."""
    if not d[0] <= start < finish <= stop <= d[-1]+1e-6: sys.exit(f'line.npz: need start < finish <= stop on the line, got {start}, {finish}, {stop}')
    m = np.arange(int(stop-start)+1.); at = lambda s: np.stack([np.interp(s, d, P[:, i]) for i in (0, 1)], 1); L = at(start+m)
    t = at(np.minimum(start+m+3, d[-1]))-at(np.maximum(start+m-3, d[0])); t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]; passes = []
    for i, j in enumerate(cKDTree(L).query_ball_point(L, NEAR, return_sorted=True)):   # same place, same direction, 50 m or more apart along the line
        j = np.array(j); j = j[t[j] @ t[i] > .5]; g = np.split(j, np.flatnonzero(np.diff(j) > 50)+1); passes.append([i if i in x else int(x[np.hypot(*(L[x]-L[i]).T).argmin()]) for x in g])
    k = max(map(len, passes)); A = np.full((len(L), k), np.inf)
    for i, x in enumerate(passes): A[i, :len(x)] = x
    off = np.array([min(b-i for b in x if b > i) for i, x in enumerate(passes) if x[-1] > i]); lap = None
    if len(off):
        c = float(np.median(off))
        if len(off) > .5*c and (abs(off-c) < max(5, .02*c)).mean() > .8: lap = c   # half a lap or more is driven again, always the same distance later
    turn = (m//lap).astype(int) if lap else np.array([x.index(i) for i, x in enumerate(passes)])
    return SimpleNamespace(xy=L, m=m, t=t, n=np.c_[-t[:, 1], t[:, 0]], passes=passes, A=A, lap=lap, turn=turn, finish=int(round(finish-start)), stop=len(L)-1)

def other(r, a, b):
    """True where line points a and b are different places of the route."""
    x, y = r.A[a], r.A[b]; y = np.where(np.isinf(y), -np.inf, y); return abs(x[:, :, None]-y[:, None]).min((1, 2)) > SAME if len(a) else np.zeros(0, bool)

def skipped(r, i, j):
    """Metres of route left out when the car goes from line point i to j; negative: it comes back to a place driven before."""
    i = r.passes[i][0]; f = [q-i for q in r.passes[j] if q > i]; b = [i-q for q in r.passes[j] if q <= i]
    return -min(b) if b and (not f or min(b) <= BACK and min(b) < min(f)) else min(f)

# --- obstacles
def shapes(d, zones):
    """Outline and kind of every collision; use: it reaches into the height band."""
    I, P, Z = d['I'], d['P'], d['Z']; ab = list(zip(I, I[1:])); hull = [cv2.convexHull(P[a:b, :2].astype('float32'))[:, 0].astype(float) for a, b in ab]; role, physics = d['K'].reshape(-1, 2).T
    lo, hi = (np.array([f(P[a:b, 2]) for a, b in ab]).reshape(-1)-Z for f in (np.min, np.max)); zone = np.array([str(n).startswith(tuple(zones)) or bool(set(str(c).split('|')) & set(zones)) for n, c in zip(d['N'], d['C'])], bool)
    kind = np.select([(physics == 'SPECTATOR') & zone, physics == 'SPECTATOR', physics == 'BENDABLE_TREE', physics == 'TRAFFIC_PIG', role == 'static'], [ZONE, PEOPLE, HEDGE, HEAVY, HARD], LIGHT) if len(ab) else np.zeros(0, int)
    if (zone & (physics != 'SPECTATOR')).any(): print(f'WARNING {(zone & (physics != "SPECTATOR")).sum()} short-cut zones have physics other than SPECTATOR and are not counted as zones:', ', '.join(sorted(set(physics[zone & (physics != "SPECTATOR")]))))
    if np.isnan(Z).any(): print(f'WARNING {np.isnan(Z).sum()} collisions lie outside the ground mesh and are not counted')
    return hull, kind, (hi > BAND[0]) & (lo < BAND[1])

def windows(r, wall, cell):
    """(first, last line point, lower and upper corner). One window when the whole area fits into LIMIT cells, as on the reference site."""
    lo, hi = wall.min(0)-3, wall.max(0)+3; size = lambda a, b: np.prod(np.ceil((b-a)/cell)); todo, out = [(0, r.stop)], []
    if size(lo, hi) <= LIMIT: return [(0, r.stop, lo, hi)]
    while todo:   # ponytail: beyond a window everything counts as open; raise REACH when the brake wall is over 150 m away
        a, b = todo.pop(0); q = r.xy[a:b+1]; p, s = np.maximum(q.min(0)-REACH, lo), np.minimum(q.max(0)+REACH, hi)
        if size(p, s) <= LIMIT: out.append((a, b, p, s))
        elif b-a < 100: sys.exit(f'grid of {size(p, s):.0f} cells is too big: use a larger --cell than {cell}')
        else: todo[:0] = [(a, (a+b)//2), ((a+b)//2+1, b)]
    return out

class Window:
    """Grids over one part of the stage: free area inside the brake wall, kinds of shapes, line point by place."""
    def __init__(self, r, wall, hull, kind, use, lo, hi, cell):
        self.r, self.R, self.o = r, cell, lo; self.W, self.H = W, H = np.ceil((hi-lo)/cell).astype(int).tolist(); grid = lambda v, t='uint8': np.full((H, W), v, t); self.inside, self.kl, self.line = grid(0), grid(0), grid(-1, 'int32')
        cv2.fillPoly(self.inside, [self.px(wall)], 1, 8, 8); self.inside[[0, -1]] = 0; self.inside[:, [0, -1]] = 0; near = np.array([(h.max(0) > lo).all() and (h.min(0) < hi).all() for h in hull], bool)
        for t in (ZONE, PEOPLE, HEAVY, HARD):   # hard ones on top
            for i in np.flatnonzero(use & (kind == t) & near): cv2.fillConvexPoly(self.kl, self.px(hull[i]), t, 8, 8)
        p = self.px(r.xy)
        for i in np.flatnonzero(((r.xy > lo-5) & (r.xy < hi+5)).all(1)[:-1]): cv2.line(self.line, tuple(p[i].tolist()), tuple(p[i+1].tolist()), int(i), max(1, round(2.5/cell)), 8, 8)
    def px(self, p): return np.round((np.asarray(p)[..., :2]-self.o)/self.R*256).astype('int32')
    def at(self, A, p): q = np.round((np.asarray(p)-self.o)/self.R).astype(int); return A[np.clip(q[..., 1], 0, self.H-1), np.clip(q[..., 0], 0, self.W-1)]
    def barriers(self, kinds):
        """B: kind of barrier wherever the centre of the car cannot go (chains only); D: distance to an obstacle; G: obstacles that are part of a chain."""
        Z = np.isin(self.kl, kinds).astype('uint8')
        if not Z.any(): return np.where(self.inside == 0, WALL, 0).astype('uint8'), np.full(Z.shape, 1e3, 'float32'), Z
        D, near = cv2.distanceTransformWithLabels(1-Z, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL); D = D*self.R; k = np.zeros(near.max()+1, 'uint8'); k[near[Z > 0]] = self.kl[Z > 0]
        _, ch, st, _ = cv2.connectedComponentsWithStats((D <= CAR).astype('uint8'), connectivity=8); big = np.maximum(st[:, 2], st[:, 3])*self.R > CHAIN+2*CAR; big[0] = False
        B = np.where(big[ch], k[near], 0).astype('uint8'); B[self.inside == 0] = WALL; return B, D, (big[ch] & (Z > 0) & (self.inside > 0)).astype('uint8')
    def rays(self, B, a, X, U, step=.15):
        """From points X (line point a) along U: kind of the first thing met, distance, line point of the other part of the route."""
        n = len(X); k, t, to, z, g = np.zeros(n, 'uint8'), np.zeros(n), np.full(n, -1), np.arange(n), 0.
        while len(z):
            g += step; p = X[z]+U[z]*g; b = self.at(B, p); q = self.at(self.line, p); s = q >= 0; s[s] = other(self.r, a[z[s]], q[s]); b = np.where((b == 0) & s, OTHER, b)
            h = b > 0; k[z[h]] = b[h]; t[z[h]] = g; e = h & (b == OTHER); to[z[e]] = q[e]; z = z[~h]
        return k, t, to
    def gaps(self, B, D, G, idx):
        """Gaps between barrier chains that are the first thing seen from the line."""
        r, o, R = self.r, self.o, self.R; Q = [c[:, 0] for c in cv2.findContours(G, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)[0]]
        if not Q: return []
        Q = np.concatenate(Q); Q = Q[np.unique(Q//max(1, round(.4/R)), axis=0, return_index=True)[1]].astype(float)*R+o
        try: S = Delaunay(Q).simplices
        except (QhullError, ValueError): return []   # too few points or all in a row
        E = np.unique(np.sort(np.concatenate([S[:, k] for k in ([0, 1], [1, 2], [0, 2])]), 1), axis=0); a, b = Q[E[:, 0]], Q[E[:, 1]]; w = np.hypot(*(a-b).T); k = (w > 2*CAR) & (w < GAP_MAX); a, b, w = a[k], b[k], w[k]; m = (a+b)/2
        if not len(w): return []
        k = cKDTree(Q).query(m)[0] > w/2-.35; a, b, w, m = a[k], b[k], w[k], m[k]                # nothing else inside the circle over a-b (Gabriel)
        u = np.linspace(0, 1, 60)[:, None, None]; tt = a+(b-a)*u; free = 2*self.at(D, tt).max(0); mid = np.minimum(u[..., 0], 1-u[..., 0])*w > .6
        k = (free > 2*CAR) & ~((self.at(G, tt) > 0) & mid).any(0) & ~((self.at(self.line, tt) >= 0) & mid).any(0); a, b, w, m, free = a[k], b[k], w[k], m[k], np.minimum(free, w)[k]
        X, U, J = [], [], []
        for side in (1, -1):
            for f in np.radians(np.arange(-70, 71, 10)): X.append(r.xy[idx]); U.append(r.n[idx]*side*np.cos(f)+r.t[idx]*np.sin(f)); J.append(idx)
        X, U, J = map(np.concatenate, (X, U, J)); kk, t, to = self.rays(B, J, X, U); best, which = np.full(len(X), 1e9), np.full(len(X), -1)
        for i in np.argsort(w)[::-1]:   # where each ray crosses a-b
            e = b[i]-a[i]; c = a[i]-X; den = U[:, 0]*e[1]-U[:, 1]*e[0]; den = np.where(abs(den) < 1e-9, 1e-9, den); tp = (c[:, 0]*e[1]-c[:, 1]*e[0])/den; v = (c[:, 0]*U[:, 1]-c[:, 1]*U[:, 0])/den
            h = (v > 0) & (v < 1) & (tp > 0) & (tp < t) & (tp < 60) & (tp < best); best[h] = tp[h]; which[h] = i
        out = []
        for i in np.argsort(w):
            z = np.flatnonzero(which == i)
            if len(z) < 3: continue
            z8 = z[kk[z] == OTHER]; g = z[np.argmin(best[z])]
            out.append(dict(a=a[i], b=b[i], m=m[i], raw=w[i], w=float(free[i]), i=int(J[g]), side='left' if U[g] @ r.n[J[g]] > 0 else 'right', wall=int((kk[z] == WALL).sum()), other=len(z8), to=int(to[z8[len(z8)//2]]) if len(z8) else -1))
        return out

# --- findings
def stretches(r, rays):
    """Runs of line points without a barrier beside them; the same place from several passes is one finding."""
    out = []
    for side, (k, _, to) in rays.items():
        for kind in (WALL, OTHER):
            x = []
            for a, b in np.flatnonzero(np.diff(np.r_[0, k == kind, 0])).reshape(-1, 2).tolist():
                if x and a-x[-1][1] < 6: x[-1][1] = b
                else: x.append([a, b])
            for a, b in x:
                if b-a >= 6: e = to[a:b][k[a:b] == kind]; out.append(dict(kind=kind, side=side, a=a, b=b, to=int(np.median(e))))
    def same(x, y):
        if (x['kind'], x['side']) != (y['kind'], y['side']): return False
        q = cKDTree(r.xy[x['a']:x['b']]).query(r.xy[y['a']:y['b']])[0] < NEAR; return q.mean() > .3 or q.sum() > 10
    out.sort(key=lambda x: x['a']); g = list(range(len(out)))
    for i in range(len(out)):
        for j in range(i):
            if g[i] != g[j] and same(out[i], out[j]): z = g[i]; g = [g[j] if q == z else q for q in g]
    return sorted(([x for x, q in zip(out, g) if q == n] for n in dict.fromkeys(g)), key=lambda x: x[0]['a'])

def study(d, r, zones=('shortcut_zones',), cell=.1):
    """The whole check without files. Returns the shapes and, for both SETS, O (groups of stretches), S (gaps), pockets and rays per side."""
    wall = np.asarray(d['wall'], float)[:, :2]; hull, kind, use = shapes(d, zones); n = len(r.xy); res = {k: SimpleNamespace(rays={s: (np.zeros(n, 'uint8'), np.zeros(n), np.full(n, -1)) for s in ('left', 'right')}, gaps=[]) for k in SETS}
    out = cv2.pointPolygonTest; far = [i for i, p in enumerate(r.xy) if out(wall.astype('float32'), tuple(map(float, p)), False) < 0]
    if far: sys.exit(f'{len(far)} line points lie outside the brake wall, first at {far[0]} m: the dump does not fit model/line.npz')
    for a, b, lo, hi in windows(r, wall, cell):
        w = Window(r, wall, hull, kind, use, lo, hi, cell); I = np.arange(a, b+1); wide = np.arange(max(a-60, 0), min(b+60, r.stop)+1)
        for name, kinds in SETS.items():
            B, D, G = w.barriers(kinds); q = res[name]; q.gaps += w.gaps(B, D, G, wide)
            for side, s in (('left', 1), ('right', -1)):
                for A, v in zip(q.rays[side], w.rays(B, I, r.xy[I], r.n[I]*s)): A[I] = v
        del w
    for q in res.values():
        keep, real = [], lambda x: x['wall'] >= 3 or x['other'] >= 3
        for x in sorted(q.gaps, key=lambda x: (not real(x), x['raw'])):   # narrowest first; a wider one at the same place is the same gap. Pockets last: they must not hide a way out
            if all(np.hypot(*(x['m']-y['m'])) >= max(6, .6*(x['raw']+y['raw'])) for y in keep): keep.append(x)
        q.O = stretches(r, q.rays); q.S = sorted(filter(real, keep), key=lambda x: r.passes[x['i']][0]); q.pockets = [x for x in keep if not real(x)]
    return SimpleNamespace(wall=wall, hull=hull, kind=kind, use=use, res=res)

# --- words and table
def place(r, i): return ' / '.join(map(str, r.passes[i]))+' m'
def leads(r, i, j): s = skipped(r, i, j); return f'to the road at {place(r, j)}, '+(f'skips {s} m' if s > 0 else f'back {-s} m; the other way it skips {skipped(r, j, i)} m')
def middle(x): return (x['a']+x['b'])//2
def row_o(r, g): x = g[0]; w = x['kind'] == WALL; return dict(at=', '.join(f"{y['a']}-{y['b']-1}" for y in g)+' m', side=x['side'], width='', to='only to the brake wall' if w else leads(r, middle(x), x['to']), skip='' if w else skipped(r, middle(x), x['to']), xy=r.xy[middle(x)])
def row_s(r, x):
    to = ['to the brake wall']*(x['wall'] >= 3)+([leads(r, x['i'], x['to'])] if x['other'] >= 3 else [])
    return dict(at=place(r, x['i']), side=x['side'], width=f"{x['w']:.1f}", to=' and '.join(to) or 'pocket: another wall behind it', skip=skipped(r, x['i'], x['to']) if x['other'] >= 3 else '', xy=x['m'])
def rows(r, q): return [(f'O{i}', 'stretch', row_o(r, g)) for i, g in enumerate(q.O, 1)]+[(f'S{i}', 'gap', row_s(r, x)) for i, x in enumerate(q.S, 1)]
def text(w): return (f"{w['width']} m, at " if w['width'] else '')+f"{w['at']}, {w['side']}: {w['to']}"

# --- drawing
COL = dict(road='#d9dde3', paved='#eef0f3', edge='#64748b', hard='#111827', heavy='#0f766e', light='#9ca3af', hedge='#84cc16', wall='#c026d3', tape='#475569', people='#eab308', zone='#fde68a', first='#1e3a8a', later='#38bdf8',
           ok='#22c55e', soft='#eab308', short='#f97316', out='#dc2626', gap='#ef4444')
LEGEND = [('first', 'driven line, first time (arrows = direction)', 5), ('later', 'driven line, next laps', 3), ('edge', 'road edge', 2), ('hard', 'hard: walls, fences, buildings, trees', 8), ('heavy', 'heavy movable: concrete, panels', 8), ('light', 'light: boards, cones, tyre stacks', 8),
          ('hedge', 'hedge: slows, lets through', 8), ('tape', 'tape (no collision)', 2), ('wall', 'brake wall', 5), ('people', 'spectator shapes', 8), ('zone', 'short-cut zone', 8)]
RIBBON = [('ok', 'closed: hard or heavy barrier', 6), ('soft', 'only spectators or a zone', 6), ('short', 'O: open to another part of the route', 6), ('out', 'O: open to the brake wall', 6), ('gap', 'S: gap between barriers, width', 5)]
NOTES = ['The car is a circle of 0.9 m radius. A gap counts from 1.8 m to 25 m; a wider one is an O.', 'A barrier is a chain of obstacles longer than 5 m. A lone tree, post or tyre stack does not close the road.', 'Heavy movable objects count as a barrier, although the car may push them.',
         'Steps in the ground, hedges, tapes and light objects do not stop the car.', 'Spectators and zones are meant to end the run; they are no walls. Not tested in the game.', 'Red and orange stretches shorter than 6 m are only drawn, without a number.', 'O is measured square to the line, +-2 m. "Skips" = route that can be left out.']

def loops(V, F):
    """Closed outlines of a set of triangles (edges that belong to one triangle)."""
    if not len(F): return []
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); u, n = np.unique(np.sort(E, 1), axis=0, return_counts=True); rim = set(map(tuple, u[n == 1].tolist())); nxt, out = {}, []
    for a, b in E.tolist():
        if (min(a, b), max(a, b)) in rim: nxt.setdefault(a, []).append(b)
    for a in list(nxt):
        while nxt[a]:
            p = [a]
            while nxt.get(p[-1]): p.append(nxt[p[-1]].pop())
            out.append(V[p, :2])
    return out

def runs(z): return np.flatnonzero(np.diff(np.r_[0, z, 0])).reshape(-1, 2).tolist()

def primitives(d, r, st, driven, paved=()):
    """What the plan shows, in metres: shapes (layer, sort, points, colour, width, dash) and labels (point, text, size, colour, background, priority)."""
    D, T, q = [], [], st.res['with spectators and zones']; add = lambda layer, sort, p, c, g=1., dash=0: D.append((layer, sort, p, c, g, dash)); L, N = r.xy, r.n
    if len(d['cls']): add('pavements', 'area', loops(d['V'], d['F'][np.isin(d['cls'], paved)]), COL['paved']); road = loops(d['V'], d['F'][np.isin(d['cls'], driven) & (d['kerb'] == 0 if len(d['kerb']) else True)]); add('roads', 'area', road, COL['road']); add('road_edges', 'line', road, COL['edge'], 1.6)
    else: print('WARNING the ground has no face attribute cls: the plan shows no road edges')
    for t, n in ((ZONE, 'zone'), (PEOPLE, 'people'), (HEDGE, 'hedge'), (LIGHT, 'light'), (HEAVY, 'heavy'), (HARD, 'hard')):
        X = [st.hull[i] for i in np.flatnonzero(st.kind == t)]; add(n, 'fill', X, COL['zone' if t == PEOPLE else n]); add(n, 'ring', X, '#a16207' if t == ZONE else COL[n], 1.4)
    add('tapes', 'line', [x.reshape(2, 2) for x in d['T']], COL['tape'], 1.6, 1.); add('brake_wall', 'ring', [st.wall], COL['wall'], 5); means = {HARD: 'ok', HEAVY: 'ok', PEOPLE: 'soft', ZONE: 'soft', OTHER: 'short', WALL: 'out'}
    for c in ('ok', 'soft', 'short', 'out'):   # worst on top
        add('ribbon', 'line', [(L+N*s*1.6)[a:b+1] for side, s in (('left', 1), ('right', -1)) for a, b in runs(np.array([means[int(k)] == c for k in q.rays[side][0]])) if b-a > 1], COL[c], 4 if c == 'ok' else 6)
    first = r.turn == 0; arrow = lambda i, s: np.array([L[i]+r.t[i]*s, L[i]-r.t[i]*s*.6+N[i]*s*.7, L[i]-r.t[i]*s*.6-N[i]*s*.7]); cross = lambda i, s=4.: np.array([L[i]-N[i]*s, L[i]+N[i]*s])
    for layer, z, c, g, s in (('line_first', first, 'first', 4.5, 1.7), ('line_later', ~first, 'later', 2.2, 1.1)): add(layer, 'line', [L[a:b+1] for a, b in runs(z) if len(L[a:b+1]) > 1], COL[c], g); add('direction', 'fill', [arrow(i, s) for i in range(25, len(L), 50) if z[i]], COL[c])
    add('start_finish', 'line', [cross(0), cross(r.finish), cross(r.stop)], '#000000', 6)
    for i, n in ((0, 'START'), (r.finish, f'FINISH {r.finish} m'), (r.stop, f'STOP {r.stop} m')): T.append((L[i], n, 20, '#ffffff', '#111827', 0))
    for g, n in enumerate(q.O, 1):
        x = max(n, key=lambda y: y['b']-y['a']); s = 1.6 if x['side'] == 'left' else -1.6
        for a in range(x['a'], x['b'], 120): j = min((a+min(a+120, x['b']))//2, x['b']-1); T.append((L[j]+N[j]*s, f'O{g}', 21, '#ffffff', COL['out'] if x['kind'] == WALL else '#c2410c', 1))
    for g, x in enumerate(q.S, 1): T.append((x['m'], f"S{g}  {x['w']:.1f} m", 18, '#111827', '#ffffff', 2))
    add('gaps', 'line', [np.array([x['a'], x['b']]) for x in q.S], COL['gap'], 5); add('gaps', 'dot', np.array([p for x in q.S for p in (x['a'], x['b'])]).reshape(-1, 2), COL['gap'], 5)
    hundred = [i for i in range(100, r.stop, 100) if r.passes[i][0] == i]; add('distance', 'line', [cross(i, 1.2) for i in hundred], '#000000', 2.5); T += [(L[i], place(r, i)[:-2], 13, COL['first'], None, 5) for i in hundred]; return D, T

@functools.lru_cache(None)
def font(size): return ImageFont.load_default(max(int(round(size)), 6))
def rgb(c): return tuple(int(c[i:i+2], 16) for i in (1, 3, 5))
def dashes(p, m): n = max(int(np.hypot(*(p[1]-p[0]))/m), 1); u = np.linspace(0, 1, n+1); return [np.array([p[0]+(p[1]-p[0])*a, p[0]+(p[1]-p[0])*b]) for a, b in list(zip(u, u[1:]))[::2]]

def labels(T, to, w, h, f, busy):
    """Labels without overlap: the cheapest place around each point. busy: 4 px cells."""
    out = []
    for p, n, s, c, back, rank in sorted(T, key=lambda t: t[5]):
        x, y = to(p)
        if not (0 <= x < w and 0 <= y < h): continue
        tw, th, best = font(s*f).getlength(n)+10*f, s*f*1.35, None; cells = lambda X, Y: (slice(int(Y/4), int((Y+th)/4)+1), slice(int(X/4), int((X+tw)/4)+1))
        for ring in (1, 1.6, 2.4, 3.6, 5.2):
            for a in np.radians(np.arange(0, 360, 30)):
                X, Y = x+np.cos(a)*(tw/2+11*f*ring)-tw/2, y+np.sin(a)*(th/2+11*f*ring)-th/2
                if X < 2 or Y < 2 or X+tw > w-2 or Y+th > h-2: continue
                q = busy[cells(X, Y)]; e = float(q.sum())/max(q.size, 1)+ring*.06
                if best is None or e < best[0]: best = e, X, Y
        if best is None or rank == 5 and best[0] > 1.3: continue   # a bare distance may be left out
        X, Y = best[1:]; busy[cells(X, Y)] = 6; out.append((x, y, X, Y, tw, th, n, s, c, back, rank))
    return out

def picture(prims, x0, y1, w, h, k, f, origin):
    """Map of w x h px with the corner (x0, y1) at top left, k px/m, f = size of text and lines."""
    D, T = prims; A = np.full((h, w, 3), 255, 'uint8'); to = lambda p: np.stack([(np.asarray(p, float)[..., 0]-x0)*k, (y1-np.asarray(p, float)[..., 1])*k], -1); q = lambda p: np.round(to(p)*16).astype('int32')
    step = next((s for s in (50, 100, 200, 500) if s*k > 130*f), 1000); gx = np.arange(np.ceil((x0+origin[0])/step), (x0+w/k+origin[0])/step)*step; gy = np.arange(np.ceil((y1-h/k+origin[1])/step), (y1+origin[1])/step)*step
    px, py = [int((e-origin[0]-x0)*k) for e in gx], [int((y1-n+origin[1])*k) for n in gy]; A[:, [a for a in px if 0 <= a < w]] = 226; A[[b for b in py if 0 <= b < h]] = 226
    for layer, sort, p, c, g, dash in D:
        c, g2 = rgb(c), max(1, int(round(g*f)))
        if sort == 'area' and p: cv2.fillPoly(A, [q(x) for x in p], c, cv2.LINE_AA, 4)
        elif sort == 'fill': [cv2.fillConvexPoly(A, q(x), c, cv2.LINE_AA, 4) for x in p]
        elif sort == 'dot': [cv2.circle(A, tuple(x), int(g*f*16), c, -1, cv2.LINE_AA, 4) for x in q(p).tolist()]
        elif sort in ('line', 'ring') and len(p): cv2.polylines(A, [q(y) for x in p for y in (dashes(x, dash) if dash else [x])], sort == 'ring', c, g2, cv2.LINE_AA, 4)
    busy = np.zeros((h//4+2, w//4+2), 'float32')
    for layer, sort, p, c, g, dash in D:
        if layer in ('line_first', 'line_later', 'ribbon', 'gaps', 'brake_wall', 'hard', 'start_finish') and sort != 'dot' and len(p): cv2.polylines(busy, [np.round(to(x)/4).astype('int32') for x in p], sort != 'line', 1., max(1, int(g*f/4)))
    lab = labels(T, to, w, h, f, busy)
    for x, y, X, Y, tw, th, n, s, c, back, rank in lab:
        if rank < 4: cv2.line(A, (int(x), int(y)), (int(np.clip(x, X, X+tw)), int(np.clip(y, Y, Y+th))), (60, 60, 60), max(1, int(1.2*f)), cv2.LINE_AA)
    im = Image.fromarray(A); P = ImageDraw.Draw(im)
    for x, y, X, Y, tw, th, n, s, c, back, rank in lab:
        if back: P.rounded_rectangle((X, Y, X+tw, Y+th), 4*f, fill=back, outline=COL['out'] if rank == 2 else back, width=max(1, int(1.5*f)))
        P.text((X+tw/2, Y+th/2), n, font=font(s*f), fill=c, anchor='mm', stroke_width=0 if back else int(2*f), stroke_fill='#ffffff')
    for e, a in zip(gx, px):
        if 0 <= a < w-90*f: P.text((a+3, 3), f'E {e:.0f}', font=font(10*f), fill='#64748b')
    for n, b in zip(gy, py):
        if 25*f <= b < h-12*f: P.text((3, b+2), f'N {n:.0f}', font=font(10*f), fill='#64748b')
    return im, lab

def sample(P, x, y, length, c, g, f):
    if g == 8: P.rectangle((x, y-5*f, x+length, y+5*f), fill=COL[c], outline='#a16207' if c in ('zone', 'people') else COL[c])
    elif c == 'tape': [P.line((x+length*i/5, y, x+length*(i+.6)/5, y), fill=COL[c], width=max(1, int(g*f))) for i in range(5)]
    else: P.line((x, y, x+length, y), fill=COL[c], width=max(1, int(g*f)))

def north(P, x, y, s): P.polygon([(x, y-s), (x+s*.45, y+s*.5), (x, y+s*.2), (x-s*.45, y+s*.5)], fill='#111827'); P.text((x, y+s*.6), 'N', font=font(s*.8), fill='#111827', anchor='mt')

def panel(items, z, width):
    """Lays out (text, size, colour, legend sample or None); returns lines (x, baseline, text, size, colour), samples and height."""
    lines, samples, y = [], [], 60*z
    for t, s, c, k in items:
        s *= z; dx = 190*z if k else 0; words, cur = t.split(' '), ''
        if k: samples.append((0, y+s*.55, *k))
        for w in words+[None]:
            if w is not None and (not cur.strip() or font(s).getlength(cur+' '+w) <= width-dx): cur = cur+' '+w if cur else w; continue
            lines.append((dx, y+s*.8, cur, s, c)); y += s*1.3; cur = f'     {w}'
        if not t: y += 10*z
    return lines, samples, y

def write_svg(path, title, prims, x0, y1, W, H, k, f, lab, lines, samples, X, z, bar):
    esc = lambda t: t.replace('&', '&amp;').replace('<', '&lt;'); q = lambda p: (np.asarray(p, float)-[x0, y1])*[k, -k]; sc = lambda p, close: 'M'+'L'.join('%.1f %.1f' % tuple(a) for a in q(p))+('Z' if close else '')
    Y = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="Arial, sans-serif"><title>{esc(title)}</title><rect width="100%" height="100%" fill="#fff"/>']
    for layer, sort, p, c, g, dash in prims[0]:
        if not len(p): continue
        if sort == 'dot': Y.append(f'<g class="{layer}" fill="{c}">'+''.join('<circle cx="%.1f" cy="%.1f" r="%.1f"/>' % (*a, g*f) for a in q(p))+'</g>')
        elif sort in ('area', 'fill'): Y.append(f'<path class="{layer}" fill="{c}" fill-rule="{"evenodd" if sort == "area" else "nonzero"}" d="{"".join(sc(x, 1) for x in p)}"/>')
        else: Y.append(f'<path class="{layer}" fill="none" stroke="{c}" stroke-width="{g*f:.1f}" stroke-linejoin="round"'+(f' stroke-dasharray="{dash*k:.1f}"' if dash else '')+f' d="{"".join(sc(x, sort == "ring") for x in p)}"/>')
    for a, b, x, y, tw, th, n, s, c, back, rank in lab:
        if rank < 4: Y.append(f'<path stroke="#3c3c3c" stroke-width="{1.2*f:.1f}" d="M{a:.0f} {b:.0f}L{np.clip(a, x, x+tw):.0f} {np.clip(b, y, y+th):.0f}"/>')
    for a, b, x, y, tw, th, n, s, c, back, rank in lab:
        if back: Y.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="{tw:.0f}" height="{th:.0f}" rx="{4*f:.0f}" fill="{back}" stroke="{COL["out"] if rank == 2 else back}" stroke-width="{1.5*f:.1f}"/>')
        Y.append(f'<text x="{x+tw/2:.0f}" y="{y+th/2+s*f*.35:.0f}" text-anchor="middle" font-size="{s*f:.0f}" fill="{c}"'+('' if back else f' stroke="#fff" stroke-width="{4*f:.0f}" paint-order="stroke"')+f'>{esc(n)}</text>')
    for a, b, c, g in samples: Y.append(f'<path stroke="{COL[c]}" stroke-width="{(22 if g == 8 else g*2.2)*z:.0f}"'+(f' stroke-dasharray="{18*z:.0f} {12*z:.0f}"' if c == 'tape' else '')+f' d="M{X} {b:.0f}h{150*z:.0f}"/>')
    for a, b, t, s, c in lines: Y.append(f'<text xml:space="preserve" x="{X+a:.0f}" y="{b:.0f}" font-size="{s:.0f}" fill="{c}">{esc(t)}</text>')
    x, y, m = bar; Y.append(f'<path stroke="#111827" stroke-width="{16*z:.0f}" d="M{x} {y:.0f}h{m*k:.0f}"/><text x="{x}" y="{y+60*z:.0f}" font-size="{42*z:.0f}">{m} m, north is up</text></svg>')
    with open(path, 'w', encoding='utf-8') as h: h.write('\n'.join(Y))

def plan(out, cfg, r, st, prims, when):
    """plan.png (at most 8000 px a side: larger ones may not open on a phone) and plan.svg from the same shapes."""
    q = st.res['with spectators and zones']; table = rows(r, q); red = COL['out']; dark, grey = '#111827', '#475569'; title = f'{cfg.name}: ways off the route'
    head = [(title, 80, dark, None), (f'Scene of {when}. Metres from the start along the driven line; "a / b" = the same place on lap 1 / 2.' if r.lap else f'Scene of {when}. Metres from the start along the driven line.', 42, grey, None), ('', 20, dark, None)]
    for L_, t in ((LEGEND, 'Legend'), (RIBBON, 'Ribbon beside the line (left and right apart)')): head += [(t, 56, dark, None)]+[(n, 42, dark, (c, g)) for c, n, g in L_]+[('', 20, dark, None)]
    lists = []
    for sign, t in (('O', 'O: no barrier along a stretch'), ('S', 'S: gaps between barriers')): lists += [(t, 56, red, None)]+([(f'{n}  {text(w)}', 38, dark, None) for n, _, w in table if n[0] == sign] or [('none', 38, dark, None)])+[('', 20, dark, None)]
    tail = [('Assumptions', 56, dark, None)]+[('- '+t, 38, grey, None) for t in NOTES]; PW, MAX = 2600, 8000; lo, hi = st.wall.min(0)-8, st.wall.max(0)+8; size = hi-lo; k = float(min(12, (MAX-PW-120)/size[0], MAX/size[1])); f = max(2.2*k/12, .9); w, h = (int(v*k) for v in size)
    for z in (1, .85, .7, .6, .5):
        lines, samples, ph = panel(head+lists+tail, z, PW*z)
        if ph+260*z <= max(h, 4000): break
    while ph+260*z > MAX: lists = lists[:-max(4, len(lists)//20)]; lines, samples, ph = panel(head+lists+[('... the rest is in openings.csv', 38, red, None), ('', 20, dark, None)]+tail, z, PW*z)
    W, H, X = int(w+60+PW*z+60), int(max(h, ph+260*z)), w+60; im, lab = picture(prims, lo[0], hi[1], w, h, k, f, cfg.origin); full = Image.new('RGB', (W, H), '#ffffff'); full.paste(im, (0, 0)); P = ImageDraw.Draw(full)
    for a, b, c, g in samples: sample(P, X, b, 150*z, c, g, 2.2*z)
    for a, b, t, s, c in lines: P.text((X+a, b), t, font=font(s), fill=c, anchor='ls')
    m = next((s for s in (100, 200, 500, 1000, 2000) if s*k > 250*z), 5000); y = ph+110*z; P.rectangle((X, y-8*z, X+m*k, y+8*z), fill=dark); P.text((X, y+20*z), f'{m} m', font=font(42*z), fill=dark); north(P, X+m*k+120*z, y, 70*z)
    full.save(f'{out}/plan.png', optimize=True); write_svg(f'{out}/plan.svg', title, prims, lo[0], hi[1], W, H, k, f, lab, lines, samples, X, z, (X, y, m)); print(f'plan.png {W} x {H}, {k:.1f} px/m')

def closeups(out, cfg, r, st, prims):
    """Fewest 1600 x 900 pictures that hold every O and S. Returns {number: [close-ups]}."""
    K, W, H, BAR = 8, 1600, 900, 92; q = st.res['with spectators and zones']; aim = [(x['m'], f'S{g}') for g, x in enumerate(q.S, 1)]+[(r.xy[i], f'O{g}') for g, n in enumerate(q.O, 1) for x in n for i in (*range(x['a'], x['b'], 25), x['b']-1)]
    for f in os.listdir(out):
        if re.fullmatch(r'closeup_\d+\.png', f): os.remove(f'{out}/{f}')
    if not aim: return {}
    C = np.array([p for p, _ in aim]); half = np.array([W/2, (H-BAR)/2])/K-14; left = np.ones(len(C), bool); found = []
    while left.any():   # greedy: the place that holds most of what is left
        G = np.unique(np.round(np.concatenate([C[left]+[a, b] for a in np.linspace(-half[0], half[0], 7)[1:-1] for b in np.linspace(-half[1], half[1], 7)[1:-1]])/4)*4, axis=0); hit = (abs(G[:, None]-C[left][None]) <= half).all(2); t = C[left][hit[hit.sum(1).argmax()]]
        c = (t.min(0)+t.max(0))/2; found.append(c); left &= ~(abs(C-c) <= half).all(1)
    tree = cKDTree(r.xy); found.sort(key=lambda c: tree.query(c)[1]); where = {}
    for nr, c in enumerate(found, 1):
        for (_, n), inside in zip(aim, (abs(C-c) <= half).all(1)):
            if inside and nr not in where.setdefault(n, []): where[n].append(nr)
        im, _ = picture(prims, c[0]-W/2/K, c[1]+(H-BAR)/2/K, W, H-BAR, K, 1., cfg.origin); full = Image.new('RGB', (W, H), '#ffffff'); full.paste(im, (0, 0)); P = ImageDraw.Draw(full); P.line((0, H-BAR, W, H-BAR), fill='#111827', width=2)
        for i, (k, t, g) in enumerate(RIBBON+LEGEND): a, b = 10+i % 5*296, H-BAR+14+i//5*21; sample(P, a, b, 26, k, g, .8); P.text((a+32, b), t, font=font(12), fill='#111827', anchor='lm')
        P.rectangle((1510, H-30, 1510+10*K, H-25), fill='#111827'); P.text((1510, H-22), '10 m', font=font(13), fill='#111827'); north(P, 1575, H-68, 14); P.text((1500, H-78), f'close-up {nr}', font=font(11), fill='#111827', anchor='lt'); full.save(f'{out}/closeup_{nr:02d}.png', optimize=True)
    return where

def main(a):
    from rbr_config import load
    if not a.dump: ap.error('give the dump written by the Blender half, or --self-test')
    if not .02 <= a.cell <= .3: ap.error('--cell: 0.02 to 0.3 m; a coarser grid cannot see a gap of 1.8 m')
    cfg = load(); line = cfg.path('model/line.npz')
    for p, how in ((a.dump, 'run the Blender half first'), (line, 'run rbr_line.py first')):
        if not os.path.isfile(p): sys.exit(f'{p} not found: {how}')
    d = dict(np.load(a.dump)); l = np.load(line); r = route(l['P'], l['d'], *(float(l[k]) for k in ('start', 'finish', 'stop'))); twice = sum(len(x) > 1 for x in r.passes)
    print(f'route {r.stop} m, '+(f'lap {r.lap:.0f} m' if r.lap else 'no laps')+(f', {twice} m on road driven more than once' if twice else '')); st = study(d, r, a.zones, a.cell); names = dict(zip((HARD, HEAVY, PEOPLE, ZONE, HEDGE, LIGHT), ('hard', 'heavy movable', 'spectators', 'zones', 'hedges', 'light')))
    print('collisions:', ', '.join(f'{n} {(st.kind == k).sum()}' for k, n in names.items()), f'| in the height band {st.use.sum()}')
    out = a.out or cfg.path('model/leak_check'); os.makedirs(out, exist_ok=True); when = datetime.datetime.fromtimestamp(float(d['time'])).strftime('%Y-%m-%d %H:%M')
    prims = primitives(d, r, st, [s['code'] for s in cfg.surfaces.values() if s['driven']], [s['code'] for s in cfg.surfaces.values() if not s['driven'] and 'GRASS' not in s['physical']]); plan(out, cfg, r, st, prims, when); where = closeups(out, cfg, r, st, prims)
    with open(f'{out}/openings.csv', 'w', newline='', encoding='utf-8') as f:
        c = csv.writer(f); c.writerow(['counted', 'number', 'sort', 'at_m', 'side', 'width_m', 'leads', 'skips_m', 'E', 'N', 'closeups'])
        for name, q in reversed(st.res.items()):
            main_ = name != 'walls only'   # only this count has its numbers on the plan
            for n, sort, w in rows(r, q)+[('', 'pocket', row_s(r, x)) for x in q.pockets]: c.writerow([name, n, sort, w['at'], w['side'], w['width'], w['to'], w['skip'], *(w['xy']+np.array(cfg.origin)).round(1), ' '.join(map(str, where.get(n, []))) if main_ else ''])
    for name, q in st.res.items(): print(f'{name}: {len(q.O)} open stretches, {len(q.S)} gaps, {len(q.pockets)} pockets')
    for n, _, w in rows(r, st.res['with spectators and zones']): print(n, text(w))
    print(f'-> {out}')

def self_test():
    global LIMIT, REACH
    def scene(boxes, wall):   # boxes: (x0, y0, x1, y1, physics, z0, z1, collection)
        P = [(x, y, z) for x0, y0, x1, y1, _, z0, z1, _ in boxes for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        return dict(P=np.array(P, float).reshape(-1, 3), I=np.arange(len(boxes)+1)*8, N=np.array([f'b{i}' for i in range(len(boxes))]), K=np.array([('soft' if b[4] in ('SPECTATOR', 'BENDABLE_TREE') else 'static', b[4]) for b in boxes]), C=np.array([b[7] for b in boxes]), Z=np.zeros(len(boxes)), wall=np.array(wall, float))
    box = lambda x0, y0, x1, y1, physics='METAL_BARRIER', z0=0, z1=1, coll='collisions': (x0, y0, x1, y1, physics, z0, z1, coll)
    def line(P, start, finish, stop): P = np.array(P, float); return route(P, np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))], start, finish, stop)
    x = np.arange(0, 200.1, .5); r = line(np.c_[x, 0*x], 10, 150, 180); W = [(-15, -30), (215, -30), (215, 30), (-15, 30)]; assert r.lap is None and all(len(p) == 1 for p in r.passes)
    def corridor(hole=0, *more): return scene([box(-6, 5, 206, 5.3), box(-6, -5, -5.7, 5), box(205.7, -5, 206, 5), box(-6, -5.3, 100-hole/2, -5), box(100+hole/2, -5.3, 206, -5), *more], W)
    def count(d, r=r): st = study(d, r); return [(len(q.O), len(q.S)) for q in st.res.values()], st.res['with spectators and zones']
    assert count(corridor())[0] == [(0, 0), (0, 0)], 'closed corridor'; assert count(corridor(1.5))[0] == [(0, 0), (0, 0)], 'opening narrower than the car'
    n, q = count(corridor(4)); s = q.S[0]; assert n == [(0, 1), (0, 1)] and abs(s['w']-4) < .3 and s['side'] == 'right' and np.hypot(*(s['m']-[100, -5])) < .5 and s['wall'] >= 3 and not s['other'], (n, s)
    n, q = count(corridor(12)); o = q.O[0][0]; assert len(q.O) == 1 and o['kind'] == WALL and o['side'] == 'right' and abs(o['a']+10-94) <= 2 and abs(o['b']+10-106) <= 2, (n, q.O)
    plug = lambda *k: box(98, -5.3, 102, -5, *k); assert count(corridor(4, plug('SPECTATOR', 0, 1, 'shortcut_zones')))[0] == [(0, 1), (0, 0)], 'a zone closes only the second count'
    assert count(corridor(4, plug('BENDABLE_TREE')))[0][1] == (0, 1) and count(corridor(4, plug('METAL_BARRIER', 2, 3)))[0][1] == (0, 1), 'a hedge and a high beam close nothing'
    assert count(scene([], W))[0] == [(2, 0), (2, 0)], 'no collisions at all'
    keep = LIMIT, REACH; LIMIT, REACH = 1.2e6, 40.; assert len(windows(r, np.array(W, float), .1)) > 1; n, q = count(corridor(4)); assert n == [(0, 1), (0, 1)] and count(corridor())[0] == [(0, 0), (0, 0)], ('windows', n); LIMIT, REACH = keep
    a = np.arange(0, 4*np.pi+.5, .01); c = line(np.c_[60*np.cos(a), 60*np.sin(a)], 5, 700, 750); assert c.lap and abs(c.lap-2*np.pi*60) < 2 and c.turn.max() == 1 and skipped(c, 20, 80) == 60 and skipped(c, 80, 20) == -60, c.lap
    u = np.r_[np.c_[x, 0*x], np.array([(200+20*np.sin(t), 20-20*np.cos(t)) for t in np.linspace(0, np.pi, 100)[1:-1]]), np.c_[x[::-1], 0*x+40]]; h = line(u, 10, 430, 455); assert h.lap is None   # out and back with a wall between
    n, q = count(scene([box(-6, -5.3, 226, -5), box(-6, 45, 226, 45.3), box(-6, -5, -5.7, 45), box(225.7, -5, 226, 45), box(-6, 19.8, 98, 20.2), box(102, 19.8, 206, 20.2)], [(-15, -30), (240, -30), (240, 70), (-15, 70)]), h)
    s = [s for s in q.S if s['other'] >= 3]; assert len(s) == 1 and abs(abs(skipped(h, s[0]['i'], s[0]['to']))-263) < 25, (n, q.S); print('self-test OK')

if __name__ == '__main__':
    a = ap.parse_args(); self_test() if a.self_test else main(a)
