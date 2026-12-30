"""Driving line: smooths the hand-made line, keeps it on driven surfaces and puts it on the mesh. The mesh itself does not change.
Usage: rbr_line.py [--margin M]      M = wanted distance from the centre of the car to the edge of the driven surface, default 1.4 m; 0 = only smooth
Input: sources/route/line.csv (E,N in driving order; two laps = the points twice), model/classes.npz, model/mesh.npz, stage.json "stage": {"start_m", "finish_m", "end_m"}.
start_m, finish_m, end_m = metres along the finished line (this script prints them with E,N). null = start 10 m after the first point, finish 150 m before the last,
end of stage 100 m after the finish. Set end_m when the stage ends at a gate or when STOP stands farther away; with end_m alone the finish lies 100 m before it.
Output: model/line.npz: P (x, y, z every 0.5 m), d (metres along P), start, finish, stop = end_m, where the stage ends for the exporter (End of Stage; the STOP boards stand before it)."""
import argparse, sys, numpy as np, cv2
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from rbr_check_mesh import height_or_stop
from rbr_classes import grid, read_line
from rbr_config import load

STEP, STOP, TAIL = .5, 100., 50.    # point spacing; finish -> end of stage; line left after that (the scene builder needs 20 m)
length = lambda q: np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]

def even(q, step):
    """The same line with points every ~step metres."""
    s = length(q); return np.c_[tuple(np.interp(np.linspace(0, s[-1], max(2, round(s[-1]/step)+1)), s, q[:, i]) for i in range(q.shape[1]))]

def settle(q0, sample, margin):
    """Smooths a line with 1 m spacing and pushes it off the edges. sample(q) -> (metres to the edge, negative outside; direction away from the edge)."""
    q = q0.copy()
    for _ in range(400):    # weights from one site: push .35, back to the drawn line .01, smoothing .08
        m, g = sample(q); w = q+gaussian_filter1d(g*np.clip(margin-m, 0, 1)[:, None]*.35, 2, axis=0)*(margin > 0)+(q0-q)*.01
        w[1:-1] += .08*(w[:-2]+w[2:]-2*w[1:-1]); q = w
    return q

def spans(f):
    """[first, last] index of every True run."""
    e = np.flatnonzero(np.diff(np.r_[0, f.astype(int), 0])); return np.c_[e[::2], e[1::2]-1]

def events(stage, L):
    """start, finish, stop in metres; exits when they do not fit on a line of length L."""
    a, b, e = (stage.get(k) for k in ('start_m', 'finish_m', 'end_m'))
    for k, v in (('start_m', a), ('finish_m', b), ('end_m', e)):
        if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))): sys.exit(f'stage.json "stage": {k} must be a number or null')
    a = 10. if a is None else float(a); b = (L-TAIL if e is None else float(e))-STOP if b is None else float(b); e = b+STOP if e is None else float(e)
    if a < 4: sys.exit(f'start_m is {a:g}: it must be at least 4 (the exporter needs Start > 0, the car stands 4 m before it). Begin line.csv further back')
    if b <= a: sys.exit(f'finish at {b:.0f} m is not after the start at {a:.0f} m; the line has {L:.0f} m and must go on after the finish')
    if e <= b: sys.exit(f'end_m is {e:.0f} m: it must be after the finish at {b:.0f} m')
    if e+20 > L: sys.exit(f'line.csv is too short: the stage ends at {e:.0f} m and the line must go on at least 20 m, but it has {L:.0f} m. Add {e+TAIL-L:.0f} m at the end')
    return a, b, e

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--margin', type=float, default=1.4); margin = ap.parse_args().margin
    cfg = load(); x0, y1, W, H, R = grid(cfg); p = read_line(cfg); p = p[np.r_[True, np.hypot(*np.diff(p, axis=0).T) > .01]]
    try: K, mesh = np.load(cfg.path('model/classes.npz'))['cls'], np.load(cfg.path('model/mesh.npz'))
    except FileNotFoundError as e: sys.exit(f'{e.filename} not found: run rbr_classes.py and rbr_mesh.py first')
    if K.shape != (H, W): sys.exit('model/classes.npz does not match stage.json: run rbr_classes.py again')
    if len(p) < 2: sys.exit('line.csv needs at least 2 different points')
    V, F = mesh['V'], mesh['F']; on = np.isin(K, [s['code'] for s in cfg.surfaces.values() if s.get('driven')]).astype('uint8')
    if not on.any(): sys.exit('model/classes.npz has no driven surface')
    D = np.minimum(cv2.distanceTransform(on, cv2.DIST_L2, 5), 20*R)/R-np.minimum(cv2.distanceTransform(1-on, cv2.DIST_L2, 5), 20*R)/R
    def cell(q): return np.clip(((y1-q[:, 1])*R).astype(int), 1, H-2), np.clip(((q[:, 0]-x0)*R).astype(int), 1, W-2)
    def sample(q): r, c = cell(q); g = np.c_[D[r, c+1]-D[r, c-1], D[r-1, c]-D[r+1, c]]; return D[r, c], g/np.maximum(np.hypot(*g.T), 1e-6)[:, None]
    s = length(p); u = np.append(np.arange(0, s[-1], .25), s[-1]); q0 = even(np.c_[PchipInterpolator(s, p[:, 0])(u), PchipInterpolator(s, p[:, 1])(u)], 1.); q = settle(q0, sample, margin); moved = np.hypot(*(q-q0).T)
    s = length(q); q = even(CubicSpline(s, q)(np.arange(0, s[-1], .1)), STEP); P = np.c_[q, height_or_stop(V, F, q, 'driving line')]; d = length(P)
    a, b, stop = events(cfg.raw.get('stage') or {}, d[-1]); np.savez(cfg.path('model/line.npz'), P=P, d=d, start=a, finish=b, stop=stop)

    at = lambda x: 'E%.1f N%.1f' % tuple(np.array([np.interp(x, d, P[:, i]) for i in (0, 1)])+cfg.origin)
    print(f'line {d[-1]:.0f} m, {len(P)} points; start {a:.1f} ({at(a)}), finish {b:.1f} ({at(b)}), end of stage {stop:.1f} ({at(stop)}); stage {b-a:.0f} m')
    t = np.unwrap(np.arctan2(*np.diff(q, axis=0).T[::-1])); k = abs(gaussian_filter1d(np.diff(t), 1.5/STEP))/STEP; i = k.argmax()
    print(f'tightest radius {1/max(k[i], 1e-9):.1f} m at {d[i+1]:.0f} m ({at(d[i+1])}); moved from the drawn line: median {np.median(moved):.2f}, most {moved.max():.2f} m')
    g = np.degrees(np.arctan(np.diff(P[:, 2])/np.hypot(*np.diff(q, axis=0).T))); print(f'height {P[:, 2].min():.1f}-{P[:, 2].max():.1f} m, steepest {abs(g).max():.1f} degrees')
    m = D[cell(q)]; n = 0; drawn = D[cell(q0)]; s0 = length(q0); xy = lambda p: 'E%.1f N%.1f' % tuple(p+cfg.origin)
    for i, j in spans(drawn < 0): n += 1; print(f'WARNING line.csv itself is off the driven surface from {xy(q0[i])} to {xy(q0[j])} ({s0[j]-s0[i]:.0f} m, by up to {-drawn[i:j+1].min():.1f} m): check the line or surfaces.geojson')
    for f, what in ((m < 0, 'LEAVES the driven surface'), ((m >= 0) & (m < .9), 'is under 0.9 m (half a car) from the edge')):
        for i, j in spans(f): n += 1; print(f'WARNING {d[i]:.0f}-{d[j]:.0f} m, {at(d[i])}: the finished line {what}, worst {m[i:j+1].min():.1f} m')
    print(f'smallest distance to an edge {m.min():.2f} m; {n} warnings')

if __name__ == '__main__':
    x = np.arange(0, 60.); q = settle(np.c_[x, np.full(60, 2.5)], lambda q: (3-abs(q[:, 1]), np.c_[0*q[:, 0], -np.sign(q[:, 1])]), 1.4); assert abs(q[30, 1]-1.6) < .1, q[30]   # straight road, 6 m wide
    assert events({}, 760) == (10, 610, 710) and events({'start_m': 20, 'finish_m': None}, 500) == (20, 350, 450) and events({'finish_m': 500, 'end_m': 670}, 700) == (10, 500, 670) and events({'end_m': 670}, 700) == (10, 570, 670) and spans(np.array([1, 1, 0, 1], bool)).tolist() == [[0, 1], [3, 3]]
    main()
