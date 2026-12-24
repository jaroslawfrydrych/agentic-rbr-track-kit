"""Cuts buildings (LoD1 or LoD2) for the stage bounds out of a ZIP with CityGML files and writes one OBJ in local coordinates (Z up, metres).
Usage: rbr_buildings_lod2.py ARCHIVE.zip OUT.obj [--epsg CODE] [--dz METRES] [--swap] [--bounds E0,N0,E1,N1]
The EPSG is read from the files; --epsg replaces it. --swap is for files that store north before east. --dz moves heights: old building models are often
in another height system than new LiDAR, so compare the bases with the ground first. Objects: building_001...; groups: RoofSurface, WallSurface
(LoD2) or Solid (LoD1). Holes in walls and roofs are ignored. Read the licence of the data."""
import argparse, re, sys, zipfile
import xml.etree.ElementTree as ET

tag = lambda el: el.tag.rpartition('}')[2]    # any CityGML version

def polygons(el):
    for p in el.iter():
        if tag(p) != 'Polygon': continue
        ring = next((r for x in p if tag(x) == 'exterior' for r in x if tag(r) == 'LinearRing'), None)
        t = ' '.join(x.text for x in ring if x.text).split() if ring is not None else []; v = [tuple(map(float, t[i:i+3])) for i in range(0, len(t)-2, 3)]
        if len(v) > 1 and v[0] == v[-1]: v.pop()
        if len(v) > 2: yield v

def cut(archive, out, b, origin, epsg, code, dz, swap):
    from pyproj import Transformer
    nv = nb = 0; e0, n0, e1, n1 = b; systems = set()
    with zipfile.ZipFile(archive) as z, open(out, 'w') as o:
        o.write(f'# EPSG:{epsg}, local origin {origin[0]} {origin[1]}\n')
        for name in z.namelist():
            if not name.lower().endswith(('.gml', '.xml')): continue
            with z.open(name) as f: head = f.read(20000).decode('utf-8', 'ignore')
            m = re.search(r'srsName="[^"]*?EPSG[^"0-9]*(?:[\d.]+/)?(\d{4,6})', head); src = code or (int(m[1]) if m else epsg); systems.add(f'{src}' + ('' if code or m else ' (assumed)'))
            t = None if src == epsg else Transformer.from_crs(src, epsg, always_xy=True); q = b if t is None else t.transform_bounds(*b, direction='INVERSE')
            r = [[float(v) for v in c.split()[:2]] for c in re.findall(r'<gml:(?:lower|upper)Corner>([^<]+)<', head)[:2]]
            if swap: r = [c[::-1] for c in r]
            if len(r) == 2 and (r[0][0] > q[2] or r[1][0] < q[0] or r[0][1] > q[3] or r[1][1] < q[1]): continue
            with z.open(name) as f:
                for _, el in ET.iterparse(f):
                    if tag(el) != 'Building': continue
                    S = [(tag(s), v) for k in ('RoofSurface', 'WallSurface') for s in el.iter() if tag(s) == k for v in polygons(s)] or [('Solid', v) for v in polygons(el)]; el.clear()
                    if swap: S = [(k, [(y, x, h) for x, y, h in v]) for k, v in S]
                    if t: S = [(k, [(*t.transform(x, y), h) for x, y, h in v]) for k, v in S]
                    P = [p for _, v in S for p in v]
                    if not any(e0 <= p[0] <= e1 and n0 <= p[1] <= n1 for p in P): continue
                    zs = [p[2]+dz for p in P]; nb += 1; o.write(f'o building_{nb:03d}\n')
                    print(f'{nb} E {sum(p[0] for p in P)/len(P):.0f} N {sum(p[1] for p in P)/len(P):.0f} base {min(zs):.1f} height {max(zs)-min(zs):.1f} faces {len(S)}')
                    for k, v in S:
                        o.writelines(f'v {x-origin[0]:.2f} {y-origin[1]:.2f} {h+dz:.2f}\n' for x, y, h in v)
                        o.write(f'g {k}\nf '+' '.join(str(nv+i+1) for i in range(len(v)))+'\n'); nv += len(v)
    if not nb: sys.exit(f'no buildings inside the bounds (EPSG in the files: {", ".join(sorted(systems)) or "no GML files"}; try --epsg or --swap)')
    print(f'{out}: {nb} buildings, {nv} vertices, EPSG in the files: {", ".join(sorted(systems))}')

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('archive'); p.add_argument('out'); p.add_argument('--epsg', type=int); p.add_argument('--dz', type=float, default=0); p.add_argument('--swap', action='store_true'); p.add_argument('--bounds')
    if len(sys.argv) < 2: sys.exit(__doc__)
    a = p.parse_args()
    from rbr_config import load
    from rbr_wms_tiles import parse_bounds
    if not zipfile.is_zipfile(a.archive): sys.exit(f'{a.archive}: not a ZIP file')
    cfg = load(); cut(a.archive, a.out, parse_bounds(a.bounds) if a.bounds else cfg.bounds, cfg.origin, cfg.epsg, a.epsg, a.dz, a.swap)

if __name__ == '__main__': main()
