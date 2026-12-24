"""POLAND ONLY: finds open LiDAR sheets (.laz) and the terrain model of the national Geoportal for the stage bounds.
Usage: rbr_lidar_find.py --list [--only TEXT] [--kron86] [--step 250] [--bounds E0,N0,E1,N1]   print sheets with date, system, density, size, URL
       rbr_lidar_find.py --download [--only TEXT]                      the same, then download them into sources/lidar/ (ask the user first: often 50-400 MB each)
       rbr_lidar_find.py --dtm [--margin 2000] [--cell 5]              terrain model for the far background -> sources/lidar/dtm_<cell>m.tif
--only keeps sheets whose date, sheet number or URL contains TEXT, e.g. 2025. --kron86 asks the older index in the PL-KRON86-NH height system.
--step is the spacing of the questions in metres: it must be smaller than a sheet. --bounds and stage.json are in the project EPSG.
The terrain model is in PL-KRON86-NH, new LiDAR in PL-EVRF2007-NH: measure the difference at your place on hard ground, do not mix them.
Take the flight nearest to the event date. Credit GUGiK, geoportal.gov.pl, and check the current licence."""
import argparse, concurrent.futures as cf, os, re, shutil, sys, urllib.parse, numpy as np
from rbr_wms_tiles import fetch, parse_bounds
BASE = 'https://mapy.geoportal.gov.pl/wss/service/PZGIK/'
INDEX = BASE+'DanePomiaroweNMT/WMS/SkorowidzeUklad'
WCS, COVERAGE = BASE+'NMT/GRID1/WCS/DigitalTerrainModelFormatTIFF', 'DTM_PL-KRON86-NH_TIFF'
HOST, RESERVE = '.geoportal.gov.pl', 2e9     # bytes that stay free on the disk

def ask(url, params):
    for i in range(3):
        try:
            with fetch(url, params) as r: return r.read().decode('utf-8', 'replace')
        except OSError as x: err = x
    raise OSError(f'{url}: {err}')

def parse(html):
    """The answer is a web page with push({url:"...", godlo:"...", ...}) for every sheet."""
    return [dict(re.findall(r'(\w+):\s*"([^"]*)"', m)) for m in re.findall(r'\.push\(\{(.*?)\}\)', html, re.S)]

def size(url):
    try:
        with fetch(url, method='HEAD') as r: return int(r.headers.get('Content-Length') or 0)
    except OSError: return 0

def find(b, index, step):
    layers = [x for x in dict.fromkeys(re.findall(r'<Name>([^<]+)', ask(index, dict(SERVICE='WMS', VERSION='1.1.1', REQUEST='GetCapabilities')))) if x.startswith('Skorowidze')]
    if not layers: sys.exit('the service lists no index layers: it may have changed, open its GetCapabilities')
    ax = [np.linspace(b[i], b[i+2], int(np.ceil((b[i+2]-b[i])/step))+1) for i in (0, 1)]; jobs = [(e, n, l) for l in layers for e in ax[0] for n in ax[1]]
    print(f'{len(jobs)} questions, layers: {", ".join(layers)}', flush=True)
    def one(j):
        e, n, l = j
        return parse(ask(index, dict(SERVICE='WMS', VERSION='1.1.1', REQUEST='GetFeatureInfo', SRS='EPSG:2180', BBOX=f'{e-100:.2f},{n-100:.2f},{e+100:.2f},{n+100:.2f}', WIDTH=101, HEIGHT=101,
            LAYERS=l, QUERY_LAYERS=l, STYLES='', FORMAT='image/png', INFO_FORMAT='text/html', X=50, Y=50, FEATURE_COUNT=100)))
    try:
        with cf.ThreadPoolExecutor(6) as ex: R = {d['url']: d for r in ex.map(one, jobs) for d in r if d.get('url')}
    except OSError as x: sys.exit(str(x))
    return sorted(R.values(), key=lambda d: (d.get('aktualnosc', ''), d['url']))

def download(url, path, expect):
    """Writes to .part, checks size and file type, then renames: a broken download never looks finished."""
    if os.path.exists(path): return 'kept'
    for i in range(3):
        try:
            with fetch(url) as r, open(path+'.part', 'wb') as o: n = int(r.headers.get('Content-Length') or expect); shutil.copyfileobj(r, o, 1 << 20)
            got = os.path.getsize(path+'.part')
            with open(path+'.part', 'rb') as f: head = f.read(4)
            if n and got != n: raise OSError(f'{got} bytes instead of {n}')
            if head != b'LASF': raise OSError(f'not a LAS/LAZ file, starts with {head!r}')
            os.replace(path+'.part', path); return 'ok'
        except OSError as x: err = x
    if os.path.exists(path+'.part'): os.remove(path+'.part')
    return f'FAILED: {err}'

def dtm(b, margin, cell, out):
    import io, tifffile
    if os.path.exists(out): sys.exit(f'{out} exists, delete it first')
    e0, n0, e1, n1 = b[0]-margin, b[1]-margin, b[2]+margin, b[3]+margin
    if (e1-e0)*(n1-n0)/cell**2 > 4e7: sys.exit('more than 40 million cells: use a larger --cell or a smaller --margin')
    q = [('SERVICE', 'WCS'), ('VERSION', '2.0.1'), ('REQUEST', 'GetCoverage'), ('COVERAGEID', COVERAGE), ('FORMAT', 'image/tiff'), ('SUBSET', f'x({e0:.0f},{e1:.0f})'), ('SUBSET', f'y({n0:.0f},{n1:.0f})'), ('SCALEFACTOR', f'{1/cell:g}')]
    try:
        with fetch(WCS, q, timeout=300) as r: d = r.read()
    except OSError as x: sys.exit(f'{WCS}: {x}')
    if d[:2] not in (b'II', b'MM'): sys.exit(f'no TIFF in the answer: {d[:400]!r}')
    z = tifffile.imread(io.BytesIO(d)); v = z[(z > -1000) & (z != 0)]
    if not v.size: sys.exit('the terrain model is empty here: outside Poland?')
    with open(out, 'wb') as f: f.write(d)
    print(f'{out}: {z.shape[1]}x{z.shape[0]} cells of {cell:g} m, EPSG:2180, PL-KRON86-NH, Z {v.min():.1f} to {v.max():.1f} m, no data {1-v.size/z.size:.1%}')

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for x in ('--list', '--download', '--dtm', '--kron86'): p.add_argument(x, action='store_true')
    p.add_argument('--only', default=''); p.add_argument('--step', type=float, default=250); p.add_argument('--bounds'); p.add_argument('--margin', type=float, default=2000); p.add_argument('--cell', type=float, default=5)
    a = p.parse_args()
    if not (a.list or a.download or a.dtm): sys.exit(__doc__)
    if a.step <= 0 or a.cell < 1 or a.margin < 0: sys.exit('--step must be positive, --cell at least 1, --margin not negative')
    from pyproj import Transformer
    from rbr_config import load
    cfg = load(); b = parse_bounds(a.bounds) if a.bounds else cfg.bounds
    if cfg.epsg != 2180: b = Transformer.from_crs(cfg.epsg, 2180, always_xy=True).transform_bounds(*b)
    if not (1.4e5 < b[0] < b[2] < 9e5 and 8e4 < b[1] < b[3] < 8.2e5): sys.exit(f'bounds in EPSG:2180 are {[round(v) for v in b]}: not in Poland')
    folder = cfg.path('sources/lidar'); os.makedirs(folder, exist_ok=True)
    if a.dtm: dtm(b, a.margin, a.cell, f'{folder}/dtm_{a.cell:g}m.tif')
    if not (a.list or a.download): return
    S = [d for d in find(b, INDEX+('KRON86' if a.kron86 else 'EVRF2007'), a.step) if a.only in ' '.join((d['url'], d.get('godlo', ''), d.get('aktualnosc', '')))]
    if not S: sys.exit('no sheets found')
    with cf.ThreadPoolExecutor(6) as ex: Z = list(ex.map(size, (d['url'] for d in S)))
    print('date        sheet  horizontal  vertical  density  height error  size  URL')
    for d, z in zip(S, Z): print('  '.join(d.get(k, '?') for k in ('aktualnosc', 'godlo', 'ukladWspolrzednychPoziomych', 'ukladWspolrzednychPionowych', 'charakterystykaPrzestrzenna', 'bladSredniWysokosci')), f' {z/1e6:.0f} MB' if z else ' size unknown', d['url'])
    print(f'{len(S)} sheets, {sum(Z)/1e6:.0f} MB')
    if not a.download: return
    J = []
    for d, z in zip(S, Z):
        u = urllib.parse.urlparse(d['url']); name = os.path.basename(u.path)
        if u.scheme != 'https' or not (u.hostname or '').endswith(HOST) or not re.fullmatch(r'[\w.-]+\.la[sz]', name): print('skipped, not a Geoportal LAZ file:', d['url']); continue
        if not os.path.exists(f'{folder}/{name}'): J.append((d['url'], f'{folder}/{name}', z))
    need, free = sum(j[2] for j in J), shutil.disk_usage(folder).free
    if any(not j[2] for j in J): sys.exit('the server gives no size for some sheets: download them by hand')
    if need+RESERVE > free: sys.exit(f'{need/1e9:.1f} GB to download, {free/1e9:.1f} GB free ({RESERVE/1e9:.0f} GB must stay free): narrow it with --only')
    bad = 0
    for j in J: r = download(*j); bad += r != 'ok'; print(os.path.basename(j[1]), r, flush=True)
    print(f'{len(J)-bad} downloaded, {bad} failed, in {folder}. Note date, system and licence in docs/SOURCES.md'); sys.exit(int(bad > 0))

if __name__ == '__main__': main()
