"""Brake wall: width of its soft zone, and a check of the exported one. Only numpy, so it also runs inside Blender.
Usage: python scripts/rbr_brake_wall.py STAGE_?.col [...] | --self-check
The game stores the wall as pairs of points. OUTER is the hard stop: the points of the curve. INNER is where the resistance starts; it must lie INSIDE the loop, towards the road.
Prints for each file: pairs, how many inner points are inside, thickness min/median/max. Exit code 1 = inner points outside the loop, or folded pairs. rbr_scene_lib and rbr_export use this module."""
import os, sys
import numpy as np

THICK, MAX_THICK = 10., 25.   # wanted and largest distance outer-inner; five finished stages have a median of 6-20 m [measured]
BEFORE, LEAST, FROM_LINE = 2., 2., 6.   # start this far in front of a fixed object; thinner than LEAST only where the loop is too narrow; keep the soft zone this far from the driven line
STEP, MOVE = 4., .25   # distance of the points along the curve, step of the search inwards
LIMIT = 8191           # points the exporter takes


def area(P): return .5*np.sum(P[..., 0]*np.roll(P[..., 1], -1, -1)-np.roll(P[..., 0], -1, -1)*P[..., 1], -1)   # > 0: counter-clockwise


def inside(q, W):
    a, b = W, np.roll(W, -1, 0); out = np.zeros(len(q), bool)
    for i in range(0, len(q), 500):
        p = q[i:i+500, None]; d = (a[:, 1] > p[..., 1]) != (b[:, 1] > p[..., 1])
        with np.errstate(divide='ignore', invalid='ignore'): x = (b[:, 0]-a[:, 0])*(p[..., 1]-a[:, 1])/(b[:, 1]-a[:, 1])+a[:, 0]
        out[i:i+500] = ((p[..., 0] < x) & d).sum(1) % 2 == 1
    return out


def folded(O, I):
    """Indices of pairs whose piece of wall is turned over, or whose inner edge crosses another inner edge."""
    kr = lambda p, q, r: (q[..., 0]-p[..., 0])*(r[..., 1]-p[..., 1])-(q[..., 1]-p[..., 1])*(r[..., 0]-p[..., 0])
    n = len(O); Q = np.stack([O, np.roll(O, -1, 0), np.roll(I, -1, 0), I], 1); bad = [np.flatnonzero(area(Q)*np.sign(area(O)) < -.05)]; a, b = I, np.roll(I, -1, 0)
    for i in range(0, n, 500):   # ponytail: all against all, a few seconds per pass at 8000 points
        A, B, C, D = a[i:i+500, None], b[i:i+500, None], a[None], b[None]
        x = np.argwhere((kr(A, B, C)*kr(A, B, D) < -1e-6) & (kr(C, D, A)*kr(C, D, B) < -1e-6)); x[:, 0] += i; bad.append(x[~np.isin((x[:, 0]-x[:, 1]) % n, (0, 1, n-1))].ravel())
    return np.unique(np.concatenate(bad)).astype(int)


def _near(P, Q, r):
    """For each P the indices of the points Q closer than r, padded with len(Q)."""
    l = [np.flatnonzero(np.hypot(*(Q-p).T) < r) for p in P]; out = np.full((len(P), max(1, max(map(len, l)))), len(Q))
    for i, x in enumerate(l): out[i, :len(x)] = x
    return out


def _distance(p, a, b):
    """Signed distance of points p (n,2) to their own segments a-b (n,k,2) of a clockwise loop, positive inside."""
    ab, ap = b-a, p[:, None]-a; L2 = np.maximum((ab**2).sum(-1), 1e-12); t = np.clip((ap*ab).sum(-1)/L2, 0, 1); d2 = ((ap-t[..., None]*ab)**2).sum(-1); side = (ab[..., 1]*ap[..., 0]-ab[..., 0]*ap[..., 1])/np.sqrt(L2)
    i = (d2-1e-6*side**2).argmin(1)[:, None]   # at a corner two segments are equally near: the one seen more from the front has the right sign
    return (np.sqrt(np.take_along_axis(d2, i, 1))*np.where(np.take_along_axis(side, i, 1) >= 0, 1, -1))[:, 0]


def pairs(W, line, boxes=(), soft=()):
    """Outer and inner points (n,2) for the outline W (k,2) of the hard edge, in any direction. line: driven line; boxes, soft: arrays of collision_objects.npz.
    The outer edge stays on W. The inner one moves inwards, away from the nearest edge, and stops in the middle of a narrow loop and before the driven line."""
    W = np.asarray(W, float)[:, :2]; line = np.asarray(line, float)[:, :2]
    if area(W) > 0: W = W[::-1]   # clockwise: at tilt 0 the exporter puts the inner edge to the right of the curve
    nxt = np.roll(W, -1, 0); size = np.hypot(*(nxt-W).T); step = max(STEP, size.sum()/max(1, LIMIT-len(W)))
    O = np.concatenate([a+(b-a)*np.arange(m)[:, None]/m for a, b, m in zip(W, nxt, np.maximum(1, np.ceil(size/step)).astype(int))]); n = len(O); far = np.full((1, 2), 1e6)
    k = _near(O, O, 2*MAX_THICK+2*step+2); A, B = np.r_[O, far][k], np.r_[np.roll(O, -1, 0), far+1][k]
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]; t = np.linspace(0, s[-1], int(s[-1])+2); L = np.c_[np.interp(t, s, line[:, 0]), np.interp(t, s, line[:, 1])]; L = np.r_[L, far][_near(O, L, MAX_THICK+FROM_LINE+1)]
    # fixed and soft objects as rotated boxes x, y, half length, half width, angle; .5 m is added all around
    X = np.array([(b[0], b[1], b[3]/2+.5, b[4]/2+.5, b[6]) for b in boxes]+[(s[0], s[1], s[3]+.5, s[3]+.5, 0) for s in soft]+[(1e6, 1e6, 0, 0, 0)], float); r = np.hypot(X[:-1, 2], X[:-1, 3]).max(initial=0); X = X[_near(O, X[:-1, :2], MAX_THICK+r)]; c, si = np.cos(X[..., 4]), np.sin(X[..., 4])
    P = O.copy(); path = [P.copy()]; way = np.zeros(n); hit = np.zeros(n); go = np.ones(n, bool); D = lambda p: _distance(p, A, B)
    for _ in range(int(MAX_THICK/MOVE)):
        g = np.c_[D(P+(1, 0))-D(P-(1, 0)), D(P+(0, 1))-D(P-(0, 1))]/2; d = np.hypot(*g.T); q = P+g/np.maximum(d, 1e-6)[:, None]*MOVE   # the slope gets small in the middle of the loop
        go &= ((d > .2) | (way < LEAST)) & ((np.hypot(*(L-q[:, None]).transpose(2, 0, 1)).min(1) > FROM_LINE) | (way < LEAST)); P[go] = q[go]; way[go] += MOVE; path.append(P.copy())
        x, y = P[:, None, 0]-X[..., 0], P[:, None, 1]-X[..., 1]; t = go & ((abs(c*x+si*y) < X[..., 2]) & (abs(c*y-si*x) < X[..., 3])).any(1); hit[t] = way[t]
    w = np.maximum(THICK, hit+BEFORE); w = np.max([np.roll(w, i) for i in range(-2, 3)], 0); g = np.exp(-np.arange(-6, 7)**2/8.); w = sum(np.roll(w, i)*v for i, v in zip(range(-6, 7), g/g.sum()))
    I = np.array(path)[np.round(np.minimum(w, way)/MOVE).astype(int), np.arange(n)]
    for _ in range(60):   # corners and narrow places: shorten folded pairs and their neighbours
        bad = folded(O, I)
        if not len(bad): break
        k = np.unique((bad[:, None]+np.arange(-1, 2)) % n); I[k] = O[k]+(I[k]-O[k])*.85
    return O, I


def read(file):
    """Outer and inner points of a .col file. Layout read from five files [eyeballed]: int32 at 0x3c = 2 x pairs, from 0x48 float32 inner x, y, outer x, y; the first pair is repeated at the end."""
    b = open(file, 'rb').read(); n = int(np.frombuffer(b, '<i4', 1, 0x3c)[0])//2 if len(b) >= 0x48 else 0
    if n < 4 or 0x48+16*n > len(b): sys.exit(f'{file}: no brake wall found')
    P = np.frombuffer(b, '<f4', n*4, 0x48).reshape(-1, 2, 2).astype(float)
    if not np.isfinite(P).all() or not np.allclose(P[0], P[-1], atol=.01): sys.exit(f'{file}: the brake wall is not a closed loop, or the file has another layout')
    return P[:-1, 1], P[:-1, 0]


def check(O, I, name):
    """Prints one line and returns True when the wall is right."""
    d = np.hypot(*(O-I).T); a = int(inside(I, O).sum()); f = len(folded(O, I)); ok = a == len(O) and not f; m = np.median(d)
    print(f'{name}: {len(O)} pairs, inner edge inside the loop {a}, folded {f}, thickness min/median/max {d.min():.1f}/{m:.1f}/{d.max():.1f} m: '+('OK' if ok else 'WRONG, the car hits it hard in empty places'))
    if ok and m < 4: print(f'{name}: WARNING, median thickness {m:.1f} m; finished stages have 6 m or more. Move the outline away from the road if there is room')
    return ok


def self_check():
    t = np.linspace(0, 2*np.pi, 60, endpoint=False); ring = np.c_[90*np.cos(t), 45*np.sin(t)]; line = np.c_[np.linspace(-60, 60, 50), np.zeros(50)]
    ell = np.array([(0, 0), (120, 0), (120, 30), (30, 30), (30, 120), (0, 120)], float); bend = np.array([(15, 110), (15, 15), (110, 15)], float); thin = np.array([(0, 0), (100, 0), (100, 5), (0, 5)], float)
    for W, l in ((ring, line), (ell, bend), (thin, np.array([(5, 2.5), (95, 2.5)]))):
        for w in (W, W[::-1]): O, I = pairs(w, l); assert area(O) < 0 and inside(I, O).all() and not len(folded(O, I))
    O, I = pairs(ring, line); d = np.hypot(*(O-I).T); assert 8 < np.median(d) <= THICK+.3, np.median(d)
    s = np.r_[[np.hypot(*(l-I).T) for l in np.c_[np.linspace(-60, 60, 500), np.zeros(500)]]]; assert s.min() > FROM_LINE-MOVE, s.min()
    O, J = pairs(ring, line, [(0, 33, 0, 10, 1, 2, 0, 0)]); i = np.hypot(*(O-(0, 45)).T).argmin(); assert np.hypot(*(O-J)[i]) > np.hypot(*(O-I)[i])+2   # the soft zone starts in front of the object
    assert not inside(O+(O-I)*.1, O).any() and len(folded(O, 2*O-I)) == len(O)   # a wall turned outwards must be found
    print('self-check passed')


if __name__ == '__main__':
    if '--self-check' in sys.argv: self_check()
    elif len(sys.argv) < 2: sys.exit(__doc__)
    else: sys.exit(0 if all([check(*read(f), os.path.basename(f)) for f in sys.argv[1:]]) else 1)
