"""Puts the newest saved pacenotes (pacenotes/*.ini, written by the Pacenotes panel of rbr_preview.py or by the RallySimFans editor) into a finished export. Blender is not needed.
Usage: rbr_pacenotes.py [FILE.ini] [--to FOLDER] [--if-saved] | rbr_pacenotes.py --self-test
--to: the export folder; without it the newest track-*_O.dls under model/export. --if-saved: no saved notes is not an error (for the steps of an export).
Start, finish, split and end of stage (types 21-24) always stay as exported. If those of the notes lie more than 3 m elsewhere, the line was changed after the notes were written: nothing is written, open the notes in the panel and save them again.
Only a new table at the end of the .dls, its counter and its pointer change; a second run is safe. Calls of a codriver pack that the player does not have stay silent. Standard library only."""
import argparse, pathlib, re, struct, sys, tempfile

def read_ini(raw):
    text = raw.decode('utf-8-sig'); n = re.search(r'^count = (\d+)\s*$', text, re.M)
    notes = [(int(t), int(f) & 0xffffffff, float(m)) for t, m, f in re.findall(r'^type = (\d+)\s+distance = ([\d.]+)\s+flag = (-?\d+)\s*$', text, re.M)]
    if not n or len(notes) != int(n[1]): raise ValueError(f'the notes file says count = {n[1] if n else "?"}, but has {len(notes)} complete notes')
    if any(a[2] > b[2] for a, b in zip(notes, notes[1:])): raise ValueError('the notes are not sorted by distance')
    return notes

def head(dls):   # -> position, 12 counters, 8 pointers
    t, = struct.unpack_from('<I', dls, 16); return t, list(struct.unpack_from('<12I', dls, t)), list(struct.unpack_from('<8I', dls, t+48))
def table(dls):
    _, c, p = head(dls); return [struct.unpack_from('<IIf', dls, p[5]+12*i) for i in range(c[9])]

def insert(dls, notes):
    fixed = [x for x in table(dls) if 21 <= x[0] <= 24]; mine = [x for x in notes if 21 <= x[0] <= 24]
    if [x[0] for x in fixed] != [x[0] for x in mine]: raise ValueError(f'start, split, finish or end of stage differ: export {[x[0] for x in fixed]}, notes {[x[0] for x in mine]}. Open the notes in the panel and save them again')
    for a, b in zip(fixed, mine):
        if a[0] != 24 and abs(a[2]-b[2]) > 3: raise ValueError(f'type {a[0]} is at {a[2]:.2f} m in the export and at {b[2]:.2f} m in the notes: the line changed. Open the notes in the panel and save them again')
    it = iter(fixed); new = [next(it) if 21 <= x[0] <= 24 else x for x in notes]
    if any(a[2] > b[2]+.01 for a, b in zip(new, new[1:])): raise ValueError('a note lies on the wrong side of start, split, finish or end of stage')
    t, c, p = head(dls); b = bytearray(dls+b'\0'*(-len(dls) % 4)); c[9], p[5] = len(new), len(b)
    for x in new: b += struct.pack('<IIf', *x)
    struct.pack_into('<12I8I', b, t, *c, *p); b = bytes(b)
    assert len(table(b)) == len(new) and all(x == y or t+36 <= i < t+40 or t+68 <= i < t+72 for i, (x, y) in enumerate(zip(dls, b))), 'the .dls would change outside the notes'
    return b, len(new)

def self_test():
    old = [(21, 0, 40.), (22, 0, 900.), (24, 0, 950.)]
    d = bytearray(200); struct.pack_into('<I', d, 16, 32); c, p = [0]*12, [0]*8; c[9], p[5] = 3, 120; struct.pack_into('<12I8I', d, 32, *c, *p)
    for i, x in enumerate(old): struct.pack_into('<IIf', d, 120+12*i, *x)
    ini = lambda rows, n=None: ('; x\r\n\r\n[PACENOTES]\r\ncount = %d\r\n' % (len(rows) if n is None else n)+''.join(f'\r\n[P{i}]\r\ntype = {t}\r\ndistance = {m:.2f}\r\nflag = {f}\r\n' for i, (t, f, m) in enumerate(rows))).encode()
    good = [(21, 0, 41.5), (5, 0, 200.25), (12, -1, 300.), (22, 0, 899.), (24, 0, 930.)]
    b, n = insert(bytes(d), read_ini(ini(good))); assert n == 5 and table(b) == [old[0], (5, 0, 200.25), (12, 0xffffffff, 300.), old[1], old[2]]
    assert table(insert(b, read_ini(ini(good)))[0]) == table(b)
    for x in (ini(good, 9), ini(good[::-1]), ini([(21, 0, 60.), *good[1:]]), ini(good[1:]), ini([good[0], (5, 0, 40.5), (6, 0, 39.), *good[3:]]), ini([(21, 0, 38.), (5, 0, 39.), *good[3:]])):
        try: insert(bytes(d), read_ini(x))
        except ValueError: continue
        raise SystemExit('accepted wrong notes')
    print('self-test ok')

if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('file', nargs='?'); a.add_argument('--to')
    for o in ('--if-saved', '--self-test'): a.add_argument(o, action='store_true')
    a = a.parse_args()
    if a.self_test: self_test(); sys.exit()
    from rbr_config import load
    root = load().root; age = lambda f: (f.stat().st_mtime, f.name)   # same order as pacenotes.mjs
    ini = pathlib.Path(a.file) if a.file else max((root/'pacenotes').glob('*.ini'), key=age, default=None)
    if not ini:
        if a.if_saved: print('no saved pacenotes in pacenotes/, the export keeps its own'); sys.exit()
        sys.exit('no saved pacenotes: save them in the Pacenotes panel first, or copy an .ini into pacenotes/')
    dls = max((root/(a.to or 'model/export')).glob('**/track-*_O.dls'), key=age, default=None)
    if not dls: sys.exit('no finished export (track-*_O.dls): run an export first')
    try: new, n = insert(dls.read_bytes(), read_ini(ini.read_bytes()))
    except (ValueError, struct.error) as e: sys.exit(f'{ini.name}: {e}')
    part = dls.with_suffix('.part'); part.write_bytes(new); part.replace(dls); print(f'{n} pacenotes from {ini.name} are in {dls.relative_to(root) if root in dls.parents else dls}')
