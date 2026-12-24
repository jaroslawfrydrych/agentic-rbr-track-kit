"""Joins orthophoto sheets (GeoTIFF in any projected EPSG) into one PNG with a world file in the project EPSG.
Usage: rbr_ortho_reproject.py TIF_FILE_OR_FOLDER OUT.png [--res 0.1] [--bounds E0,N0,E1,N1] [--epsg CODE]
--res is metres per pixel, bounds default to stage.json, --epsg replaces the code in the GeoTIFF tags. Later files (by name) win.
Every target pixel is looked up in the source, so rotated systems leave no holes. Black = no data. Check the result against road edges."""
import argparse, glob, os, sys, numpy as np

def tifs(path):
    F = sorted(f for x in ('tif', 'tiff', 'TIF') for f in glob.glob(f'{glob.escape(path)}/*.{x}')) if os.path.isdir(path) else [path]
    F = list(dict.fromkeys(F))
    if not F or not os.path.isfile(F[0]): sys.exit(f'{path}: no GeoTIFF files')
    return F

def georef(page, name, epsg=None):
    """(west, north, pixel width, pixel height, EPSG) of the outer corner of a GeoTIFF page."""
    t = {x.name: x.value for x in page.tags if x.name in ('ModelPixelScaleTag', 'ModelTiepointTag', 'GeoKeyDirectoryTag')}
    if 'ModelPixelScaleTag' not in t or 'ModelTiepointTag' not in t: sys.exit(f'{name}: no GeoTIFF position tags (a .tfw alone is not read)')
    k = t.get('GeoKeyDirectoryTag', ()); K = {k[i]: k[i+3] for i in range(4, len(k)-3, 4) if k[i+1] == 0}; e = epsg or K.get(3072)
    if not e or e == 32767: sys.exit(f'{name}: no EPSG code in the file, pass --epsg CODE')
    sx, sy = t['ModelPixelScaleTag'][:2]; i, j, _, x, y = t['ModelTiepointTag'][:5]; h = .5 if K.get(1025) == 2 else 0   # 2 = position of the pixel centre
    return x-(i+h)*sx, y+(j+h)*sy, sx, sy, int(e)

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('tif'); p.add_argument('out'); p.add_argument('--res', type=float, default=.1); p.add_argument('--bounds'); p.add_argument('--epsg', type=int)
    if len(sys.argv) < 2: sys.exit(__doc__)
    a = p.parse_args(); r = a.res
    if not a.out.lower().endswith('.png'): sys.exit('OUT must end with .png')
    if r <= 0: sys.exit('--res must be positive')
    import cv2, tifffile
    from pyproj import Transformer
    from rbr_config import load
    from rbr_wms_tiles import parse_bounds, world_file
    cfg = load(); E0, N0, E1, N1 = parse_bounds(a.bounds) if a.bounds else cfg.bounds; W, H = round((E1-E0)/r), round((N1-N0)/r)
    if W*H > 2**30: sys.exit(f'{W}x{H} px is too much for one PNG: use a larger --res or smaller --bounds')
    out = np.zeros((H, W, 3), 'uint8'); B = 1000
    for f in tifs(a.tif):
        with tifffile.TiffFile(f) as T:
            pg = T.pages[0]; x0, y0, sx, sy, e = georef(pg, f, a.epsg); t = Transformer.from_crs(cfg.epsg, e, always_xy=True)
            q = t.transform_bounds(E0, N0, E1, N1)
            if x0 > q[2] or x0+pg.imagewidth*sx < q[0] or y0 < q[1] or y0-pg.imagelength*sy > q[3]: print(f'{os.path.basename(f)}: outside'); continue
            im = pg.asarray(); im = np.repeat(im[..., None], 3, 2) if im.ndim == 2 else im[..., :3]
        if im.dtype != np.uint8 or im.shape[2] != 3: sys.exit(f'{f}: expected an 8-bit grey or RGB image, got {im.dtype} {im.shape}')
        k = max(1, int(r/sx+.01)); used = 0
        for r0 in range(0, H, B):       # blocks: cv2.remap takes at most 32767 px a side, and an affine fit stays exact on a small block
            for c0 in range(0, W, B):
                yy, xx = np.mgrid[r0:min(r0+B, H), c0:min(c0+B, W)].astype('float64')
                gx, gy = (v.ravel() for v in np.meshgrid(np.linspace(c0, c0+B, 4), np.linspace(r0, r0+B, 4))); A = np.c_[gx, gy, np.ones(16)]
                x, y = t.transform(E0+(gx+.5)*r, N1-(gy+.5)*r); cx, cy = (np.linalg.lstsq(A, v, rcond=None)[0] for v in (x, y))
                if max(abs(A@cx-x).max(), abs(A@cy-y).max()) > .2*r: sys.exit('the two systems differ too much inside one block: is one of them geographic (degrees)?')
                px = (cx[0]*xx+cx[1]*yy+cx[2]-x0)/sx-.5; py = (y0-(cy[0]*xx+cy[1]*yy+cy[2]))/sy-.5
                l, g = max(0, int(px.min())-k-2), max(0, int(py.min())-k-2); R, D = min(im.shape[1], int(px.max())+k+3), min(im.shape[0], int(py.max())+k+3)
                if R <= l or D <= g: continue
                s = .5*(k % 2 == 0)     # an even blur kernel is centred half a pixel to the left
                w = cv2.remap(cv2.blur(im[g:D, l:R], (k, k)), (px-l+s).astype('float32'), (py-g+s).astype('float32'), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                m = (px >= -.5) & (px < im.shape[1]-.5) & (py >= -.5) & (py < im.shape[0]-.5) & w.any(2); out[r0:r0+B, c0:c0+B][m] = w[m]; used += m.sum()
        print(f'{os.path.basename(f)}: EPSG:{e}, {sx:g} m/px, fills {used/(W*H):.1%}', flush=True); del im
    if not out.any(): sys.exit('no sheet covers the bounds: check the EPSG codes')
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    if not cv2.imwrite(a.out, out[..., ::-1]): sys.exit(f'cannot write {a.out}')
    world_file(a.out[:-3]+'pgw', r, E0, N1); print(f'{a.out}: {W}x{H} px, EPSG:{cfg.epsg}, empty {(~out.any(2)).mean():.1%}')

if __name__ == '__main__': main()
