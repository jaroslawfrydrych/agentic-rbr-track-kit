"""Picture of heights above the ground from LiDAR (highest point in each cell), for finding buildings, trees, posts and stands.
Usage: rbr_lidar_raster.py OUT.png LAZ_FILE_OR_FOLDER... [--cell 0.5] [--max-height 25] [--epsg [PART=]CODE] [--bounds E0,N0,E1,N1]
Grey = height, white = --max-height or more; red channel full = building (class 6); purple = no points. North is up, a world file (.pgw) is written.
Heights are measured from the mean ground of 5 m cells, filled from the nearest cell under buildings: +-1 m on slopes is normal."""
import argparse, sys, numpy as np
from rbr_ground_points import laz_files, read_points
from rbr_wms_tiles import parse_bounds, world_file

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('out'); p.add_argument('laz', nargs='+'); p.add_argument('--cell', type=float, default=.5); p.add_argument('--max-height', type=float, default=25)
    p.add_argument('--epsg', action='append'); p.add_argument('--bounds')
    if len(sys.argv) < 2: sys.exit(__doc__)
    a = p.parse_args(); r = a.cell
    if not a.out.lower().endswith('.png'): sys.exit('OUT must end with .png')
    if r <= 0: sys.exit('--cell must be positive')
    from PIL import Image
    from scipy.ndimage import distance_transform_edt
    from rbr_config import load
    cfg = load(); b = parse_bounds(a.bounds) if a.bounds else cfg.bounds; G = 5.
    W, H = int(np.ceil((b[2]-b[0])/r)), int(np.ceil((b[3]-b[1])/r)); w, h = int((b[2]-b[0])//G)+1, int((b[3]-b[1])//G)+1
    top = np.full(W*H, -np.inf); roof = np.zeros(W*H, bool); s, n = np.zeros(w*h), np.zeros(w*h); count = {}
    for f in laz_files(a.laz):
        for x, y, z, c in read_points(f, b, cfg.epsg, a.epsg):
            i = ((x-b[0])/r).astype(int).clip(0, W-1)+W*((b[3]-y)/r).astype(int).clip(0, H-1); k = ~np.isin(c, (7, 18))   # 7, 18 = noise
            np.maximum.at(top, i[k], z[k]); roof[i[c == 6]] = 1; g = c == 2
            j = ((x[g]-b[0])//G).astype(int)+w*((b[3]-y[g])//G).astype(int); s += np.bincount(j, z[g], w*h); n += np.bincount(j, minlength=w*h)
            for v, q in zip(*np.unique(c, return_counts=True)): count[int(v)] = count.get(int(v), 0)+int(q)
    if not n.any(): sys.exit('no ground points (class 2) inside the bounds: check the EPSG of the files')
    m = np.where(n > 0, s/np.maximum(n, 1), 0).reshape(h, w); m = m[tuple(distance_transform_edt((n == 0).reshape(h, w), return_distances=False, return_indices=True))]
    yy, xx = np.divmod(np.arange(W*H), W); empty = np.isinf(top)
    z = np.where(empty, 0, top)-m[((yy+.5)*r//G).astype(int).clip(0, h-1), ((xx+.5)*r//G).astype(int).clip(0, w-1)]
    im = np.repeat((z/a.max_height*255).clip(0, 255).astype('uint8')[:, None], 3, 1); im[empty] = (60, 0, 60); im[roof, 0] = 255
    Image.fromarray(im.reshape(H, W, 3)).save(a.out); world_file(a.out[:-3]+'pgw', r, b[0], b[3])
    print(f'{a.out}: {W}x{H} px, points per class {dict(sorted(count.items()))}, empty cells {empty.mean():.1%}, highest {z[~empty].max():.1f} m above ground')

if __name__ == '__main__': main()
