"""Checks how much of the driving line lies on the orthophoto sheets (GeoTIFF in any projected EPSG). Exit code 1 when a part is missing.
Usage: rbr_coverage.py TIF_FOLDER [LINE.csv] [--epsg CODE]
LINE.csv: header E,N in the project EPSG, default sources/route/line.csv. --epsg replaces the code in the GeoTIFF tags."""
import argparse, os, sys, numpy as np

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('tif'); p.add_argument('line', nargs='?'); p.add_argument('--epsg', type=int)
    if len(sys.argv) < 2: sys.exit(__doc__)
    a = p.parse_args()
    import tifffile
    from pyproj import Transformer
    from rbr_config import load
    from rbr_ortho_reproject import georef, tifs
    from rbr_profile import read_line
    cfg = load(); s, P = read_line(a.line or cfg.path('sources/route/line.csv')); ok = np.zeros(len(P), bool)
    for f in tifs(a.tif):
        with tifffile.TiffFile(f) as T: g = T.pages[0]; x0, y0, sx, sy, e = georef(g, f, a.epsg); w, h = g.imagewidth*sx, g.imagelength*sy
        x, y = Transformer.from_crs(cfg.epsg, e, always_xy=True).transform(P[:, 0], P[:, 1]); i = (x >= x0) & (x < x0+w) & (y <= y0) & (y > y0-h); ok |= i
        print(f'{os.path.basename(f)}: EPSG:{e}, {sx:g} m/px, line on it {i.mean():.1%}')
    gap = s[~ok]; print(f'covered {ok.mean():.1%} of {s[-1]:.0f} m'+(f', missing between {gap[0]:.0f} and {gap[-1]:.0f} m' if len(gap) else '')); sys.exit(int(len(gap) > 0))

if __name__ == '__main__': main()
