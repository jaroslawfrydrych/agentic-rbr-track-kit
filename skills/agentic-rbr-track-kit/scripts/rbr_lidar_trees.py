"""Finds trees in classified LiDAR, for places where the city map or the orthophoto shows none -> rows for sources/route/plants.csv.
Usage: rbr_lidar_trees.py OUT.csv LAZ_FILE_OR_FOLDER... [--kind tree] [--min-height 7] [--spacing 5] [--known FILE.csv] [--clear 4] [--cell 0.5] [--epsg [PART=]CODE] [--bounds E0,N0,E1,N1]
       rbr_lidar_trees.py --self-test
A tree is a local top of the smoothed crowns (vegetation classes 4 and 5 above ground class 2), --spacing metres or more from a higher one.
The height is measured. The position is the TOP OF THE CROWN, not the trunk: check it on the orthophoto. Two crowns that touch may count as one; a tree that hangs over a yard may land on the yard.
--known: rows with E,N (default sources/route/plants.csv when it exists); no new tree within --clear metres of them. OUT is always a new file: look at it, then add its rows to plants.csv yourself.
Files without vegetation classes give nothing."""
import argparse, csv, os, sys, numpy as np


def tops(ground, veg, r, low, spacing):
    """Grids of lowest ground and highest vegetation (inf / -inf = no points), row 0 in the south -> rows, columns, heights of tree tops."""
    from scipy.ndimage import distance_transform_edt, gaussian_filter, maximum_filter
    g = ground[tuple(distance_transform_edt(np.isinf(ground), return_distances=False, return_indices=True))]; c = np.where(np.isinf(veg), 0, veg-g); c[(c < 0) | (c > 60)] = 0   # above 60 m: a bird or noise
    s = gaussian_filter(c, .75/r); top = maximum_filter(c, 2*round(1.25/r)+1); j, i = np.nonzero((s == maximum_filter(s, 2*round(spacing/2/r)+1)) & (top > low) & (s > .55*low)); return j, i, top[j, i]


def self_test():
    r = .5; y, x = np.mgrid[:120, :120]*r; veg = np.full(x.shape, -np.inf)
    for cx, cy, h in ((15, 15, 12), (40, 20, 18), (30, 45, 5)): d = np.hypot(x-cx, y-cy); k = d < 4; veg[k] = np.maximum(veg[k], (100+h-.15*d**2)[k])
    ground = np.where((x*2 % 3 == 0), 100., np.inf); j, i, h = tops(ground, veg, r, 7, 5)
    assert sorted(zip((i*r).round(), (j*r).round(), h.round())) == [(15, 15, 12), (40, 20, 18)], (i*r, j*r, h); print('self-test ok')


def main():
    if sys.argv[1:] == ['--self-test']: return self_test()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('out'); p.add_argument('laz', nargs='+'); p.add_argument('--kind', default='tree'); p.add_argument('--known')
    for o, v in (('--min-height', 7), ('--spacing', 5), ('--clear', 4), ('--cell', .5)): p.add_argument(o, type=float, default=v)
    p.add_argument('--epsg', action='append'); p.add_argument('--bounds'); a = p.parse_args(); r = a.cell
    if not a.out.lower().endswith('.csv'): sys.exit('OUT must end with .csv')
    if os.path.exists(a.out): sys.exit(f'{a.out} exists: choose a new name, this script never overwrites')
    if min(r, a.spacing, a.min_height) <= 0 or a.clear < 0: sys.exit('--cell, --spacing and --min-height must be positive, --clear not negative')
    from rbr_config import load
    from rbr_ground_points import laz_files, read_points
    from rbr_wms_tiles import parse_bounds
    cfg = load(); b = parse_bounds(a.bounds) if a.bounds else cfg.bounds; W, H = int(np.ceil((b[2]-b[0])/r)), int(np.ceil((b[3]-b[1])/r)); g, v = np.full(W*H, np.inf), np.full(W*H, -np.inf)
    for f in laz_files(a.laz):
        for x, y, z, c in read_points(f, b, cfg.epsg, a.epsg):
            i = ((x-b[0])/r).astype(int).clip(0, W-1)+W*((y-b[1])/r).astype(int).clip(0, H-1); k = c == 2; np.minimum.at(g, i[k], z[k]); k = (c == 4) | (c == 5); np.maximum.at(v, i[k], z[k])
    if np.isinf(g).all(): sys.exit('no ground points (class 2) inside the bounds: check the EPSG of the files')
    if np.isinf(v).all(): sys.exit('no vegetation points (class 4 or 5) inside the bounds: these files cannot show trees')
    j, i, h = tops(g.reshape(H, W), v.reshape(H, W), r, a.min_height, a.spacing); P = np.column_stack([b[0]+(i+.5)*r, b[1]+(j+.5)*r]); known = a.known or cfg.path('sources/route/plants.csv'); n = len(P)
    if a.known or os.path.isfile(known):
        K = np.array([(float(q['E']), float(q['N'])) for q in csv.DictReader(open(known, encoding='utf-8-sig'))]).reshape(-1, 2)
        if len(K) and n: from scipy.spatial import cKDTree; k = cKDTree(K).query(P)[0] >= a.clear; P, h = P[k], h[k]
    with open(a.out, 'w', newline='', encoding='utf-8') as f: w = csv.writer(f); w.writerow(('E', 'N', 'kind', 'height_m', 'source')); w.writerows((f'{e:.2f}', f'{o:.2f}', a.kind, f'{q:.1f}', 'lidar') for (e, o), q in zip(P, h))
    print(f'{a.out}: {len(P)} trees, {n-len(P)} skipped as known'+(f', height {np.median(h):.1f} m median, {h.max():.1f} m highest' if len(P) else ''))


if __name__ == '__main__': main()
