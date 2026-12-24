"""Height profile along the driving line from model/ground.npy, and deviations from a smoothed line (hints for bumps and dips).
Usage: rbr_profile.py OUT.csv [LINE.csv] [--ground model/ground.npy] [--radius 0.75]
LINE.csv: header E,N in the project EPSG, default sources/route/line.csv. Output every 1 m: distance_m,E,N,z_m,deviation_m,points.
LiDAR noise is about 5 cm a point (one site): a deviation under about 3 cm is NOT evidence of a bump. Confirm bumps on video or photos."""
import argparse, csv, sys, numpy as np

def read_line(path, step=1.):
    """(distance, Nx2 E,N) resampled every step metres from a CSV with columns E,N."""
    try:
        with open(path, encoding='utf-8-sig') as f: P = np.array([[float(r['E']), float(r['N'])] for r in csv.DictReader(f)])
    except (OSError, KeyError, ValueError, TypeError) as x: sys.exit(f'{path}: cannot read a CSV with the header E,N ({x!r})')
    if len(P) < 2: sys.exit(f'{path}: needs at least two points')
    d = np.r_[0, np.hypot(*np.diff(P, axis=0).T).cumsum()]; s = np.arange(0, d[-1]+1e-6, step); k = np.r_[True, np.diff(d) > 0]
    return s, np.c_[np.interp(s, d[k], P[k, 0]), np.interp(s, d[k], P[k, 1])]

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('out'); p.add_argument('line', nargs='?'); p.add_argument('--ground'); p.add_argument('--radius', type=float, default=.75)
    if len(sys.argv) < 2: sys.exit(__doc__)
    a = p.parse_args()
    from scipy.spatial import cKDTree
    from rbr_config import load
    cfg = load(); s, P = read_line(a.line or cfg.path('sources/route/line.csv')); Q = P-cfg.origin
    try: X = np.load(a.ground or cfg.path('model/ground.npy'))
    except OSError as x: sys.exit(f'{x}: run rbr_ground_points.py first')
    X = X[(X[:, 0] > Q[:, 0].min()-5) & (X[:, 0] < Q[:, 0].max()+5) & (X[:, 1] > Q[:, 1].min()-5) & (X[:, 1] < Q[:, 1].max()+5)]
    if not len(X): sys.exit('no ground points near the line: check origin, EPSG and bounds')
    near = cKDTree(X[:, :2]).query_ball_point(Q, a.radius); n = np.array([len(i) for i in near]); z = np.array([np.median(X[i, 2]) if len(i) > 3 else np.nan for i in near])
    ok = ~np.isnan(z)
    if ok.mean() <= .5: sys.exit(f'only {ok.mean():.0%} of the line has enough ground points: wrong place, or bridges and trees in the way')
    h = np.hanning(23)[1:-1]; f = np.convolve(np.pad(np.interp(s, s[ok], z[ok]), 10, 'edge'), h/h.sum(), 'valid'); d = np.where(ok, z-f, np.nan)
    with open(a.out, 'w') as o:
        o.write('distance_m,E,N,z_m,deviation_m,points\n'); o.writelines(f'{v[0]:.0f},{v[1]:.2f},{v[2]:.2f},{v[3]:.3f},{v[4]:.3f},{v[5]:.0f}\n' for v in np.c_[s, P, z, d, n])
    print(f'{a.out}: {s[-1]:.0f} m, covered {ok.mean():.0%} (median {np.median(n):.0f} points), Z {np.nanmin(z):.2f} to {np.nanmax(z):.2f} m, deviation RMS {np.nanstd(d)*100:.1f} cm')
    top = []
    for i in np.argsort(-abs(np.nan_to_num(d))):
        if len(top) < 25 and ok[i] and all(abs(s[i]-s[j]) > 15 for j in top): top.append(i)
    print('largest deviations:'); [print(f'  {s[i]:.0f} m (E {P[i, 0]:.0f} N {P[i, 1]:.0f}) {d[i]*100:+.0f} cm, {n[i]} points') for i in sorted(top)]

if __name__ == '__main__': main()
