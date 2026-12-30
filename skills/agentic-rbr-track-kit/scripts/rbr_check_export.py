"""Checks a finished export: are the pacenotes in the .dls the ones you saved, and do the soft collision shapes lie at their objects? Blender is not needed.
Usage: rbr_check_export.py [FOLDER] [--notes FILE.ini] | --self-test     (exit code 1 = something is wrong)
FOLDER: an export; default the folder of the newest track-*_?.dls under model/export; the letter is the tint set (M, N, E, O) and every one is checked. --notes: default the newest pacenotes/*.ini; without any file the notes are not compared.
Notes: type, flag and distance must agree (0.02 m; 3 m for the events 21-24; the place of the end of the stage, type 24, may differ on purpose and is only printed).
Soft shapes: the centre must be within 1 m of its object. A shape without a parent Empty gets its centre in world coordinates and stands somewhere else in the game."""
import argparse, collections, pathlib, re, struct, sys

NAMES = {200: 'SPECTATOR', 121: 'BENDABLE_TREE'}   # the two soft kinds whose layout was read from finished files

def soft(trk):
    """[(kind, centre, half sizes or radius)] of the soft shapes in the bytes of a .trk: 1 = box with 3 half sizes, 2 = sphere with one radius."""
    o, d = 0, b''
    while o+16 <= len(trk):
        _, _, t, n = struct.unpack_from('<4I', trk, o)
        if t == 22: d += trk[o+16:o+16+n]
        o += 16+n
    out = []
    for m in re.finditer(rb'[\xc8\x79]\x00[\x01\x02]\x00\x00\x00', d):
        k = 6 if d[m.start()+2] == 1 else 4
        if m.start()+6+4*k > len(d): continue
        v = struct.unpack_from(f'<{k}f', d, m.start()+6)
        if all(.01 < x < 50 for x in v[3:]) and all(abs(x) < 1e5 for x in v[:3]): out.append((NAMES[d[m.start()]], v[:3], v[3:]))   # ponytail: found by pattern, not by reading the whole block; the size filter drops chance hits
    return out

def check_soft(trk, expected=None):
    """True when every shape is at its object and, if given, their number agrees. expected = {kind: number} from the scene."""
    S = soft(trk); n = collections.Counter(s[0] for s in S); far = [s for s in S if max(map(abs, s[1])) > 1]
    print('soft shapes', dict(n), f'| {len(far)} away from their object')
    for k, c, _ in far[:10]: print(f'ERROR {k}: centre {c[0]:.1f} {c[1]:.1f} {c[2]:.1f} m from its object: give the shape a parent Empty (rbr_scene_lib.soft_collision does)')
    bad = expected is not None and {k: v for k, v in expected.items() if v} != dict(n)
    if bad: print('ERROR soft shapes in the scene:', expected, 'in the file:', dict(n))
    return not far and not bad

def compare(want, got):
    """Differences between two lists of (type, flag, metre)."""
    key = lambda q: (q[2], q[0], q[1]); W, D = ([q for q in sorted(x, key=key) if q[0] != 24] for x in (want, got)); out = []
    if len(W) != len(D): out.append(f'{len(W)} notes in the file, {len(D)} in the export')
    # by type and flag first, so that two notes at the same metre in another order are no difference
    A, B = collections.defaultdict(list), collections.defaultdict(list)
    for L, x in ((A, W), (B, D)):
        for t, f, m in x: L[t, f].append(m)
    for k in sorted(A.keys() | B.keys()):
        a, b = A[k], B[k]
        if len(a) != len(b): out.append(f'type {k[0]} flag {k[1]}: {len(a)} in the file, {len(b)} in the export')
        else: out += [f'type {k[0]}: {x:.2f} m in the file, {y:.2f} m in the export' for x, y in zip(a, b) if abs(x-y) > (3 if k[0] in (21, 22, 23) else .02)]
    return out

def self_test():
    box = lambda c, kind=b'\xc8': kind+b'\x00\x01\x00\x00\x00'+struct.pack('<6f', *c, .3, .3, .9); ball = b'\x79\x00\x02\x00\x00\x00'+struct.pack('<4f', 0, 0, .1, .5)
    trk = lambda d: struct.pack('<4I', 0, 0, 7, 3)+b'abc'+struct.pack('<4I', 0, 0, 22, len(d))+d
    assert [s[0] for s in soft(trk(box((0, 0, 0))+ball))] == ['SPECTATOR', 'BENDABLE_TREE'] and soft(b'') == []
    assert check_soft(trk(box((0, 0, 0))+ball), {'SPECTATOR': 1, 'BENDABLE_TREE': 1}) and not check_soft(trk(box((140, 20, 0)))) and not check_soft(trk(ball), {'BENDABLE_TREE': 2})
    N = [(21, 0, 5.), (4, 0, 50.), (5, 0, 50.), (24, 0, 900.)]
    assert not compare(N, [(21, 0, 7.), (5, 0, 50.), (4, 0, 50.), (24, 0, 950.)]) and compare(N, N[1:]) and compare(N, [N[0], (4, 0, 50.1), *N[2:]]) and compare(N, [N[0], (4, 1, 50.), *N[2:]])
    print('self-test ok')

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('folder', nargs='?'); ap.add_argument('--notes'); ap.add_argument('--self-test', action='store_true'); a = ap.parse_args()
    if a.self_test: self_test(); sys.exit()
    from rbr_config import load
    from rbr_pacenotes import read_ini, table
    cfg = load(); new = lambda f: max(f, key=lambda p: p.stat().st_mtime, default=None); base = pathlib.Path(a.folder or cfg.path('model/export'))
    dls = new(base.rglob('track-*_[MNEO].dls')); ini = pathlib.Path(a.notes) if a.notes else new(pathlib.Path(cfg.path('pacenotes')).glob('*.ini'))
    if not dls: sys.exit(f'{base}: no track-*_?.dls, export the stage first')
    if ini and not ini.is_file(): sys.exit(f'{ini}: no such file')
    print(dls.parent); ok = True
    for dls in sorted(dls.parent.glob(dls.stem[:-1]+'[MNEO].dls')):
        trk = dls.with_suffix('.trk'); print(dls.stem)
        if not trk.is_file(): sys.exit(f'{trk.name} is missing beside {dls.name}')
        try: got = table(dls.read_bytes()); want = read_ini(ini.read_bytes()) if ini else None
        except (ValueError, struct.error) as e: sys.exit(f'cannot read the notes: {e}')
        if ini:
            D = compare(want, got); ok &= not D; end = [[m for t, _, m in x if t == 24] for x in (want, got)]; print(f'notes: {ini.name} {len(want)}, export {len(got)}, {len(D)} differences; end of stage {end[0]} in the file, {end[1]} in the export')
            for d in D[:20]: print('ERROR', d)
        else: print(f'notes: {len(got)} in the export, no saved file in pacenotes/ to compare')
        ok &= check_soft(trk.read_bytes())
    if not ok: sys.exit(1)
