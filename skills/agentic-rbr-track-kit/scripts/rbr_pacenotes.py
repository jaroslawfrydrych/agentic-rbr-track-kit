"""Puts the newest saved pacenotes (pacenotes/*.ini, written by the Pacenotes panel of rbr_preview.py or by the RallySimFans editor) into a finished export. Blender is not needed.
Usage: rbr_pacenotes.py [FILE.ini] [--to FOLDER] [--if-saved] | rbr_pacenotes.py --self-test
       rbr_pacenotes.py FILE.ini --move-from OLD_LINE.npz --out NEW.ini [--window 25]
--to: the export folder; without it the folder of the newest track-*_?.dls under model/export; the letter is the tint set (M, N, E, O) and all of them get the notes. --if-saved: no saved notes is not an error (for the steps of an export).
Start, finish, split and end of stage (types 21-24) always stay as exported. If those of the notes lie more than 3 m elsewhere, the line was changed after the notes were written: nothing is written, open the notes in the panel and save them again.
Only a new table at the end of the .dls, its counter and its pointer change; a second run is safe. Calls of a codriver pack that the player does not have stay silent.
--move-from: the driving line changed after FILE.ini was written. OLD_LINE.npz = a copy of model/line.npz from before the change. Each note goes to the nearest point of the present model/line.npz, so it stays
at the same place on the road; start, finish and end of stage (21, 22, 24) shift with the line. Only points within --window metres of the old distance count, so another lap is not picked. Writes NEW.ini, never an
existing file, and leaves the export alone. In pacenotes/ the newest file goes into the next export. Drive the result once.
Standard library only; --move-from needs numpy."""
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

NOTE = re.compile(r'^(type = )(\d+)(\s+distance = )([\d.]+)(\s+flag = )(-?\d+)(?=\s*$)', re.M)
def move(raw, old, new, window=25.):
    """old, new: line.npz contents (P, d and start, finish, stop in metres). -> new file, [(type, old metre, new metre)], distance between the lines at each note"""
    import numpy as np
    A, B, da, db = old['P'][:, :2], new['P'][:, :2], old['d'], new['d']; ev = {21: 'start', 22: 'finish', 24: 'stop'}; third = lambda z, k: float(z['start']+(z['finish']-z['start'])*k/3); gap = []
    def place(t, m):
        if t in ev: return m+float(new[ev[t]])-float(old[ev[t]])
        k = next((k for k in (1, 2) if t == 23 and abs(m-third(old, k)) <= 3), 0)
        if k: return m+third(new, k)-third(old, k)   # the scene builder puts the splits at 1/3 and 2/3, so they follow start and finish
        if not da[0] <= m <= da[-1]: raise ValueError(f'type {t} at {m:.2f} m is not on the old line ({da[-1]:.0f} m long)')
        p = np.array([np.interp(m, da, A[:, i]) for i in (0, 1)]); i, j = np.searchsorted(db, (m-window, m+window)); i = max(i-1, 0); Q, D = B[i:j+1], db[i:j+1]
        if len(Q) < 2: raise ValueError(f'type {t} at {m:.2f} m: the new line has no point within {window:g} m of that distance')
        W = np.diff(Q, axis=0); u = np.clip(((p-Q[:-1])*W).sum(1)/np.maximum((W**2).sum(1), 1e-12), 0, 1); r = np.hypot(*(Q[:-1]+W*u[:, None]-p).T); n = int(r.argmin()); x = float(D[n]+u[n]*(D[n+1]-D[n]))
        if (x <= D[0] and i > 0) or (x >= D[-1] and j < len(db)): raise ValueError(f'type {t} at {m:.2f} m: the nearest point lies outside the window of {window:g} m, the line became longer or shorter by more. Try a larger --window, but less than a lap')
        gap.append(float(r[n])); return x
    read_ini(raw); text = raw.decode('utf-8'); rows = [[int(x[2]), float(x[4]), x[6]] for x in NOTE.finditer(text)]; out, last = [], 0.
    for t, m, f in rows:
        x = place(t, m)
        if t != 23:   # a split may pass a call, the others keep their order
            if x < last-.01: raise ValueError(f'type {t} at {m:.2f} m would go to {x:.2f} m, before the note in front of it ({last:.2f} m). Correct the notes there by hand')
            x = last = max(x, last)
        out.append((t, m, x, f))
    it = iter(sorted(out, key=lambda o: round(o[2], 2)))
    def put(x): t, _, m, f = next(it); return f'{x[1]}{t}{x[3]}{m:.2f}{x[5]}{f}'
    raw = NOTE.sub(put, text).encode('utf-8')
    if len(read_ini(raw)) != len(rows): raise ValueError('the number of notes would change')
    return raw, [o[:3] for o in out], gap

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
    try: import numpy as np
    except ImportError: print('self-test ok (--move-from not tested: no numpy)'); return
    def line(q, start, finish, stop): d = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]; return dict(P=np.c_[q, 0*d], d=d, start=start, finish=finish, stop=stop)
    x = np.arange(0, 1000.5, .5); a = line(np.c_[x, 0*x], 40., 900., 950.); b = line(np.c_[x-7, 0*x+1], 45., 920., 960.)   # begins 7 m earlier, runs 1 m beside the old one
    src = ini([(21, 0, 40.), (5, 0, 200.25), (23, 0, 326.67), (12, -1, 330.), (22, 0, 900.), (24, 0, 950.)]); r, moved, gap = move(src, a, b)
    assert read_ini(r) == [(21, 0, 45.), (5, 0, 207.25), (23, 0, 336.67), (12, 0xffffffff, 337.), (22, 0, 920.), (24, 0, 960.)] and max(gap) < 1.001 and r.count(b'\r\n') == src.count(b'\n') and b'flag = -1' in r, r
    assert move(src, a, a)[0] == src
    t = np.arange(0, 4*np.pi, .5/50); lap = lambda k, s, e: line(np.c_[k*np.cos(t), k*np.sin(t)], s, e, e+5); a, b = lap(50, 20., 600.), lap(51, 20., 612.)   # two laps on top of each other, the second line 2 % longer
    laps = ini([(21, 0, 20.), (5, 0, 100.), (6, 0, 100+100*np.pi), (22, 0, 600.), (24, 0, 605.)]); n = read_ini(move(laps, a, b)[0]); assert abs(n[1][2]-102) < .02 and abs(n[2][2]-102-102*np.pi) < .02, n
    for x, w in ((ini([(21, 0, 20.), (5, 0, 20.5), (22, 0, 600.), (24, 0, 605.)]), dict(b, start=40.)), (laps, lap(56, 20., 660.)), (ini([(21, 0, 20.), (5, 0, 5000.)]), b)):   # start passes a call; more than the window; not on the line
        try: move(x, a, w)
        except ValueError: continue
        raise SystemExit('moved notes that cannot be moved')
    print('self-test ok')

if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('file', nargs='?'); a.add_argument('--to'); a.add_argument('--move-from', metavar='OLD_LINE.npz'); a.add_argument('--out', metavar='NEW.ini'); a.add_argument('--window', type=float, default=25.)
    for o in ('--if-saved', '--self-test'): a.add_argument(o, action='store_true')
    a = a.parse_args()
    if a.self_test: self_test(); sys.exit()
    from rbr_config import load
    if a.move_from:
        import zipfile, numpy as np
        if not a.file or not a.out or a.to or a.if_saved: sys.exit('--move-from needs FILE.ini and --out NEW.ini, without --to and --if-saved')
        if not a.window > 0: sys.exit('--window must be more than 0')
        if pathlib.Path(a.out).exists(): sys.exit(f'{a.out} exists already: give a new name')
        try:
            z = []
            for f in (a.move_from, load().path('model/line.npz')):
                with np.load(f) as n: z.append({k: n[k] for k in ('P', 'd', 'start', 'finish', 'stop')})
            new, moved, gap = move(pathlib.Path(a.file).read_bytes(), *z, a.window)
            with open(a.out, 'xb') as f: f.write(new)
        except (OSError, ValueError, KeyError, zipfile.BadZipFile) as e: sys.exit(f'{a.file}: {e}')
        for t, m, _ in moved:
            k = {21: 'start', 22: 'finish'}.get(t)
            if k and abs(m-float(z[0][k])) > 3: print(f'WARNING {k} is at {m:.2f} m in the notes and at {float(z[0][k]):.2f} m on the old line: is this the line the notes were written for?')
        print(f'{len(moved)} notes written to {a.out}; moved by up to {max((abs(x-m) for _, m, x in moved), default=0):.2f} m, the lines are up to {max(gap, default=0):.2f} m apart at the notes'); sys.exit()
    if a.out: sys.exit('--out belongs to --move-from')
    root = load().root; age = lambda f: (f.stat().st_mtime, f.name)   # same order as pacenotes.mjs
    ini = pathlib.Path(a.file) if a.file else max((root/'pacenotes').glob('*.ini'), key=age, default=None)
    if not ini:
        if a.if_saved: print('no saved pacenotes in pacenotes/, the export keeps its own'); sys.exit()
        sys.exit('no saved pacenotes: save them in the Pacenotes panel first, or copy an .ini into pacenotes/')
    dls = max((root/(a.to or 'model/export')).glob('**/track-*_[MNEO].dls'), key=age, default=None)
    if not dls: sys.exit('no finished export (track-*_?.dls): run an export first')
    try: new = {f: insert(f.read_bytes(), read_ini(ini.read_bytes())) for f in sorted(dls.parent.glob(dls.stem[:-1]+'[MNEO].dls'))}   # all are computed before the first one is written
    except (ValueError, struct.error) as e: sys.exit(f'{ini.name}: {e}')
    for dls, (b, n) in new.items(): part = dls.with_suffix('.part'); part.write_bytes(b); part.replace(dls); print(f'{n} pacenotes from {ini.name} are in {dls.relative_to(root) if root in dls.parents else dls}')
