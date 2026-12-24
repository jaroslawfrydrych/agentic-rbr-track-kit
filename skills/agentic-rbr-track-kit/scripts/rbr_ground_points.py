"""Collects LiDAR ground points (class 2) from many .laz/.las files, clips them to the stage and writes model/ground.npy (float32 X,Y,Z, local).
Usage: rbr_ground_points.py LAZ_FILE_OR_FOLDER... [--out model/ground.npy] [--epsg [PART=]CODE] [--offset PART=METRES] [--deck E0,N0,E1,N1,Z0,Z1] [--jobs 4]
Every file is reprojected from its own EPSG, read from the header. --epsg overrides it, for all files or for those whose path contains PART.
--offset adds a height correction (repeatable). Two flights can differ by several cm, and two height systems by more: measure the
  difference on hard flat ground first, never copy it from another place.
--deck keeps class 6 and 17 points inside a box (project EPSG, heights as in the file): bridge decks are often classed as buildings.
Other scripts import read_points() from here."""
import argparse, glob, os, sys, numpy as np

def laz_files(paths):
    F = [f for p in paths for f in (sorted(glob.glob(glob.escape(p)+'/*.la[sz]')) if os.path.isdir(p) else [p])]
    if not F: sys.exit(f'no .laz/.las files in {", ".join(paths)}')
    for f in F:
        if not os.path.isfile(f): sys.exit(f'{f}: no such file')
    return list(dict.fromkeys(F))

def pick(specs, name, default=None):
    """Last matching value from ['PART=1', '2']; a value without PART matches every file."""
    for s in reversed(specs or []):
        part, _, v = s.rpartition('=')
        if part in name: return v
    return default

def header_epsg(h):
    import struct
    for v in h.vlrs:   # GeoTIFF key 3072 = projected CRS
        if v.record_id == 34735:
            b = v.record_data_bytes(); k = struct.unpack(f'<{len(b)//2}H', b[:len(b)//2*2])
            for i in range(4, len(k)-3, 4):
                if k[i] == 3072 and k[i+1] == 0 and k[i+3] not in (0, 32767): return k[i+3]
    try: c = h.parse_crs(); c = c.sub_crs_list[0] if c is not None and c.is_compound else c; return c.to_epsg() if c is not None else None
    except Exception: return None

def file_epsg(path, h, specs):
    e = pick(specs, path) or header_epsg(h)
    if not e: sys.exit(f'{path}: no EPSG code in the header. Find it in the metadata and pass --epsg CODE')
    return int(e)

def read_points(path, bounds, epsg_to, specs=None):
    """Yields (E, N, Z, class) arrays inside bounds, in epsg_to. Reads in chunks and skips files that lie outside."""
    import laspy
    from pyproj import Transformer
    with laspy.open(path) as L:
        h = L.header; src = file_epsg(path, h, specs); t = None if src == epsg_to else Transformer.from_crs(src, epsg_to, always_xy=True)
        q = bounds if t is None else t.transform_bounds(*bounds, direction='INVERSE')
        if h.maxs[0] < q[0] or h.mins[0] > q[2] or h.maxs[1] < q[1] or h.mins[1] > q[3]: return
        for c in L.chunk_iterator(4_000_000):
            x, y = np.asarray(c.x), np.asarray(c.y); k = (x >= q[0]) & (x <= q[2]) & (y >= q[1]) & (y <= q[3])
            if not k.any(): continue
            x, y, z, cl = x[k], y[k], np.asarray(c.z)[k], np.asarray(c.classification)[k]
            if t: x, y = t.transform(x, y); k = (x >= bounds[0]) & (x <= bounds[2]) & (y >= bounds[1]) & (y <= bounds[3]); x, y, z, cl = x[k], y[k], z[k], cl[k]
            yield x, y, z, cl

def ground(job):
    f, bounds, origin, epsg, specs, dz, decks = job; X = [np.zeros((0, 3), 'f4')]
    for e, n, z, c in read_points(f, bounds, epsg, specs):
        k = c == 2
        for a, b, a1, b1, z0, z1 in decks: k |= np.isin(c, (6, 17)) & (e > a) & (e < a1) & (n > b) & (n < b1) & (z > z0) & (z < z1)
        X.append(np.c_[e[k]-origin[0], n[k]-origin[1], z[k]+dz].astype('f4'))
    return np.concatenate(X)

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('laz', nargs='+'); p.add_argument('--out'); p.add_argument('--epsg', action='append'); p.add_argument('--offset', action='append')
    p.add_argument('--deck', action='append', default=[]); p.add_argument('--jobs', type=int, default=4)
    if len(sys.argv) < 2: sys.exit(__doc__)
    a = p.parse_args()
    from multiprocessing import Pool
    from rbr_config import load
    cfg = load(); F = laz_files(a.laz); out = a.out or cfg.path('model/ground.npy')
    try: decks = [tuple(float(v) for v in d.split(',')) for d in a.deck]; dz = [float(pick(a.offset, f, 0)) for f in F]; assert all(len(d) == 6 for d in decks)
    except (ValueError, AssertionError): sys.exit('--deck needs six numbers E0,N0,E1,N1,Z0,Z1 and --offset PART=METRES')
    for s in (a.epsg or [])+(a.offset or []):
        if not any(s.rpartition('=')[0] in f for f in F): sys.exit(f'{s}: matches no file')
    with Pool(max(1, min(a.jobs, len(F)))) as P: R = P.map(ground, [(f, cfg.bounds, cfg.origin, cfg.epsg, a.epsg, d, decks) for f, d in zip(F, dz)], chunksize=1)
    for f, r, d in zip(F, R, dz): print(f'{os.path.basename(f)}: {len(r)} ground points'+(f', heights {d:+.3f} m' if d else ''))
    X = np.concatenate(R)
    if not len(X): sys.exit('no ground points inside the bounds: check the EPSG of the files and bounds in stage.json')
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True); np.save(out, X); e0, n0, e1, n1 = cfg.bounds
    H = np.histogram2d(X[:, 0], X[:, 1], [np.arange(cfg.local_bounds[0], cfg.local_bounds[2]+10, 10), np.arange(cfg.local_bounds[1], cfg.local_bounds[3]+10, 10)])[0]
    print(f'{out}: {len(X)} points, {len(X)/((e1-e0)*(n1-n0)):.1f}/m2, Z {X[:, 2].min():.2f} to {X[:, 2].max():.2f} m, 10 m cells without ground {np.mean(H == 0):.1%}')

if __name__ == '__main__': main()
