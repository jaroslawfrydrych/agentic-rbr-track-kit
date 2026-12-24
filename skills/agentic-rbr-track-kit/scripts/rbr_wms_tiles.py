"""Downloads map tiles from any WMS as images with world files (.pgw/.jgw/.tfw). Existing tiles are kept, so an interrupted run can be repeated.
Usage: rbr_wms_tiles.py OUT_FOLDER WMS_URL LAYER[,LAYER] [--res 0.05] [--tile 100] [--bounds E0,N0,E1,N1] [--epsg N] [--format image/png] [--styles S]
Example: rbr_wms_tiles.py sources/maps/ortho https://example.org/wms Raster --res 0.1
Bounds and EPSG default to stage.json. Tiles are named by their south-west corner: E_N.png. --res is metres per pixel, --tile the side in metres.
Servers limit the image size: 2000 px a side worked and 4000 px was refused on one city server (measured there only).
Read the terms of the service before you publish anything made from it."""
import argparse, concurrent.futures as cf, io, math, os, ssl, sys, urllib.parse, urllib.request

EXT = {'image/png': ('.png', '.pgw'), 'image/jpeg': ('.jpg', '.jgw'), 'image/tiff': ('.tif', '.tfw')}

def fetch(url, params=None, method='GET', timeout=120):
    """Open response. Uses the certifi list (comes with pyproj): some map servers fail with the certificates of the system Python."""
    import certifi
    if params: url += ('' if url[-1] in '?&' else '&' if '?' in url else '?')+urllib.parse.urlencode(params, safe=':,/()')
    r = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; map-client/1.0)'}, method=method)
    return urllib.request.urlopen(r, timeout=timeout, context=ssl.create_default_context(cafile=certifi.where()))

def parse_bounds(text):
    try: b = [float(v) for v in text.split(',')]; assert len(b) == 4 and b[0] < b[2] and b[1] < b[3]
    except (ValueError, AssertionError): sys.exit('--bounds must be Emin,Nmin,Emax,Nmax')
    return b

def world_file(path, res, e0, n1):
    """e0, n1 = outer north-west corner of the image; a world file stores the centre of the first pixel."""
    with open(path, 'w') as f: f.write(f'{res}\n0\n0\n{-res}\n{e0+res/2}\n{n1-res/2}\n')

def main():
    from PIL import Image
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('out'); p.add_argument('url'); p.add_argument('layers'); p.add_argument('--res', type=float, default=.05); p.add_argument('--tile', type=int, default=100)
    p.add_argument('--bounds'); p.add_argument('--epsg', type=int); p.add_argument('--format', default='image/png', choices=EXT); p.add_argument('--styles', default='')
    if len(sys.argv) < 2: sys.exit(__doc__)
    a = p.parse_args()
    if not (a.bounds and a.epsg): from rbr_config import load; cfg = load()
    b = parse_bounds(a.bounds) if a.bounds else cfg.bounds; epsg = a.epsg or cfg.epsg; T = a.tile
    if T <= 0 or a.res <= 0: sys.exit('--tile and --res must be positive')
    px = round(T/a.res); ext, wext = EXT[a.format]; os.makedirs(a.out, exist_ok=True)
    if abs(px*a.res-T) > 1e-6: sys.exit(f'--tile {T} is not a whole number of pixels of {a.res} m')

    def get(en):
        e, n = en; f = f'{a.out}/{e}_{n}'
        if os.path.exists(f+ext): return 'kept', None
        for _ in range(3):
            d = b''
            try:
                with fetch(a.url, dict(SERVICE='WMS', VERSION='1.1.1', REQUEST='GetMap', SRS=f'EPSG:{epsg}', BBOX=f'{e},{n},{e+T},{n+T}', WIDTH=px, HEIGHT=px,
                           LAYERS=a.layers, STYLES=a.styles, FORMAT=a.format)) as r: d = r.read()
                im = Image.open(io.BytesIO(d)); im.load()   # an error message in XML fails here
                if im.size != (px, px): raise ValueError(f'got {im.size} px instead of {px}')
                world_file(f+wext, a.res, e, n+T)
                with open(f+'.part', 'wb') as o: o.write(d)
                os.replace(f+'.part', f+ext); return 'blank' if all(lo == hi for lo, hi in im.convert('RGB').getextrema()) else 'new', None
            except Exception as x: err = f'{en}: {x} {d[:300] if d[:1] == b"<" else ""}'
        return 'failed', err

    tiles = [(e, n) for e in range(math.floor(b[0]/T)*T, math.ceil(b[2]), T) for n in range(math.floor(b[1]/T)*T, math.ceil(b[3]), T)]
    print(f'{len(tiles)} tiles of {px} px, EPSG:{epsg}', flush=True)
    with cf.ThreadPoolExecutor(6) as ex: R = list(ex.map(get, tiles))
    print(a.out, ', '.join(f'{k} {sum(r[0] == k for r in R)}' for k in ('new', 'blank', 'kept', 'failed')), '(blank = one colour: outside the data, wrong layer or wrong EPSG?)')
    bad = [r[1] for r in R if r[1]]
    if bad: sys.exit('first error: '+bad[0])

if __name__ == '__main__': main()
