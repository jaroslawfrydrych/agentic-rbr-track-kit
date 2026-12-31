"""Count parts and triangles in view every 25 m, and collision shapes, from an exported stage (also one made by someone else).

Usage: python rbr_performance.py PATH/track-123_O [MORE/track-456_O ...]    (no extension; needs .trk, .lbs and, if the stage has it, .lb2)

Part = one mesh with one pair of textures inside one exporter block. The view is a flat 90 degree wedge against the boxes of the parts, without
occlusion or render distance: compare stages with it, it does not predict FPS. Transparent layers and movable objects are not counted.
See references/performance.md. File layout read from exports of add-on 1.0.0-rc.8 and from original stages.
"""
import os
import struct
import sys

import numpy as np

VERTEX = [0x10, 0x18, 0x30, 0x24, 0x3c, 0x20, 0x38, 0x2c, 0x44]   # vertex sizes of the buffers in a geom block, in file order


def segments(path):
    with open(path, 'rb') as f:
        b = f.read()
    o, out = 0, {}
    while o + 16 <= len(b):
        a = struct.unpack_from('<4I', b, o)
        out[a[2]] = b[o + 16:o + 16 + a[3]]
        o += 16 + a[3]
    if o != len(b):
        sys.exit(f'{path}: unknown file layout')
    return out


def u32(d, o):
    return struct.unpack_from('<I', d, o)[0]


def geom(d):
    """Rows: centre xyz, half size xyz, triangles (y is height)."""
    o, rows = 4, []
    for _ in range(u32(d, 0)):
        o += 4
        for size in VERTEX:
            o += 4 + 2 * u32(d, o)
            o += 4 + size * u32(d, o)
        n = u32(d, o)
        o += 4
        for _ in range(n):
            rows.append((*struct.unpack_from('<6f', d, o + 28), u32(d, o + 16)))
            o += 112
        o += 20
    assert o + 4 == len(d), 'geom blocks: unknown layout'
    return rows


def objects(d):
    o, rows = 4, []
    for _ in range(u32(d, 0)):
        used = u32(d, o)
        o += 4
        if not used:
            continue
        for _ in range(2):
            n = u32(d, o)
            o += 4
            for _ in range(n):
                h = struct.unpack_from('<7I', d, o)
                assert h[4] == 36, 'object blocks: unknown layout'
                o += 28 + 2 * h[6]
                buffers = d[o]
                o += 1
                if buffers == 2:
                    o += 4 + 2 * u32(d, o)
                v = u32(d, o)
                o += 4
                q = np.frombuffer(d, '<f4', v * 9, o).reshape(-1, 9)[:, :3]
                lo, hi = q.min(0), q.max(0)
                rows.append((*((lo + hi) / 2), *((hi - lo) / 2), h[6] // 3))
                o += 36 * v + 24
    return rows


def in_view(rows, p, d, half=45):
    c, h, ok = rows[:, [0, 2]] - p, rows[:, [3, 5]], np.ones(len(rows), bool)
    for sign in (1, -1):
        a = np.radians(90 - half) * sign
        n = np.array([d[0] * np.cos(a) - d[1] * np.sin(a), d[0] * np.sin(a) + d[1] * np.cos(a)])
        ok &= c @ n + h @ abs(n) > 0
    return ok


def load(path):
    seg = {}
    for ext in ('.lbs', '.lb2'):
        if os.path.exists(path + ext):
            seg.update({k: v for k, v in segments(path + ext).items() if k in (0, 1)})
    trk = segments(path + '.trk')
    line = np.frombuffer(trk[20], '<f4', u32(trk[20], 0) * 8, 4).reshape(-1, 8)
    s = np.arange(0, line[-1, 6], 25)
    p = np.c_[np.interp(s, line[:, 6], line[:, 0]), np.interp(s, line[:, 6], line[:, 1])]
    rows = [np.array(f(seg[k]) if k in seg else [], float).reshape(-1, 7) for f, k in ((geom, 0), (objects, 1))]
    return *rows, s, p, u32(trk[22], 0)


def self_check():
    box = np.array([[x, 0, z, .1, 1, .1, 1] for x, z in ((10, 0), (-10, 0), (1, 9))], float)
    assert in_view(box, np.zeros(2), np.array([1., 0])).tolist() == [True, False, False]


def main(paths):
    self_check()
    for path in paths:
        path = path[:-4] if path.endswith(('.trk', '.lbs', '.lb2')) else path
        g, ob, s, p, shapes = load(path)
        d = np.diff(p, axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None] + 1e-9
        a, b = (np.array([in_view(r, x, y) for x, y in zip(p, d)]) for r in (g, ob))
        n, t = a.sum(1) + b.sum(1), (a @ g[:, 6] + b @ ob[:, 6]) / 1e3
        print(f'{os.path.basename(path)}: parts {len(g)} geom + {len(ob)} object, triangles {g[:, 6].sum():.0f} + {ob[:, 6].sum():.0f}, collision shapes {shapes}\n'
              f'  in view, median / highest: parts {np.median(n):.0f} / {n.max()}, thousand triangles {np.median(t):.0f} / {t.max():.0f}'
              f'; most parts at m {s[np.argsort(-n)[:4]].astype(int).tolist()}')


if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'):
        sys.exit(__doc__)
    main(sys.argv[1:])
