"""Replaces an installed stage with a new version, all or nothing. Ask the user before you change their game. Standard library only; no project needed.
Usage: rbr_install.py NEW.zip OLD.zip STAGE_FOLDER [--wait HOURS]     rbr_install.py --self-test
NEW.zip and OLD.zip are packages from rbr_zip.py; OLD.zip is the version that is installed now. STAGE_FOLDER is <game>/Maps/<id>-<name>, also on a network share.
Order: 1. every installed file must have the CRC it has in OLD.zip, else stop: the user changed something. 2. NEW.zip is unpacked beside, in <game>/_<id>-<name>_<NEW>/new, and checked.
3. Wait (--wait, default 8 hours) until RichardBurnsRally_SSE.exe and the stage files are free. 4. Both checks again. 5. Swap by renaming, check the CRC; on any error everything is renamed back.
Nothing is deleted: the old files stay in <game>/_<id>-<name>_<NEW>/old, both zips stay as they are, and so do extra files of the user in the stage folder.
A first installation is not a replacement: unpack the zip in the game folder by hand.
A run that was stopped while it waited can be started again; good files in new/ are used.
Untested with this script: the wait for a real running game, and a real game folder on a share (an earlier version did one swap there). The game is recognised only by its locked files:
on one network share the .exe, and with a loaded stage its .col, .mat and .trk, could not be opened for writing. A share that does not pass locks on looks free, so ask the user to close the game too."""
import argparse, contextlib, io, os, pathlib, shutil, sys, tempfile, time, zipfile, zlib

EXE = 'RichardBurnsRally_SSE.exe'

def crc(p):
    c = 0
    with open(p, 'rb') as f:
        while b := f.read(1 << 20): c = zlib.crc32(b, c)
    return c

def listing(z, stage):
    """{path in the stage folder: ZipInfo}. Stops when a path is not plainly inside Maps/<stage>/."""
    out, low = {}, set()
    try: infos = zipfile.ZipFile(z).infolist()
    except (OSError, zipfile.BadZipFile) as e: sys.exit(f'{z}: {e}')
    for i in infos:
        raw = getattr(i, 'orig_filename', i.filename); q = raw.rstrip('/').split('/') if i.is_dir() else raw.split('/')
        if '\\' in raw or ':' in raw or '\0' in raw or any(x in ('', '.', '..') or x != x.rstrip(' .') for x in q): sys.exit(f'{z}: unsafe path {raw!r}')
        if i.is_dir(): continue
        if len(q) < 3 or q[:2] != ['Maps', stage]: sys.exit(f'{z}: {raw!r} is not in Maps/{stage}/')
        f = '/'.join(q[2:])
        if f.lower() in low: sys.exit(f'{z}: {f!r} is there twice (Windows ignores upper and lower case)')
        low.add(f.lower()); out[f] = i
    if not out: sys.exit(f'{z}: no files')
    return out

def differ(folder, want): return [f for f, i in want.items() if not (folder/f).is_file() or crc(folder/f) != i.CRC]

def free(p):
    try: open(p, 'r+b').close(); return True   # opens for writing, writes nothing
    except OSError: return False

def wait(exe, files, hours, free=free, sleep=time.sleep, clock=time.monotonic):
    end, said = clock()+hours*3600, False
    while True:
        if free(exe):
            sleep(10)   # second look: the game restarts between two drives
            if free(exe) and all(map(free, files)): return
        if clock() > end: sys.exit('time is over: the game still runs or a stage file is in use. The installed stage was not changed')
        if not said: print('waiting until the game is closed', flush=True); said = True
        sleep(15)

def swap(stage, new, old, names_new, names_old, check, rename=os.rename):
    """All old files out, then all new files in. Any error, also Ctrl+C, puts everything back."""
    moves, made = [], []
    def move(a, b):
        d = b.parent; miss = []
        while not d.exists(): miss.append(d); d = d.parent
        for d in reversed(miss): d.mkdir(); made.append(d)
        if b.exists(): raise OSError(f'{b} is in the way')
        moves.append((a, b)); rename(a, b)
    try:
        for f in names_old: move(stage/f, old/f)
        for f in names_new: move(new/f, stage/f)
        bad = check()
        if bad: raise OSError(f'wrong CRC after the swap: {bad[:5]}')
    except BaseException as e:
        left = []
        for a, b in reversed(moves):
            if a.exists() or not b.exists(): continue   # this rename did not happen
            try: a.parent.mkdir(parents=True, exist_ok=True); rename(b, a)
            except OSError as x: left.append(f'{b} -> {a}: {x}')
        for d in reversed(made):
            try: d.rmdir()
            except OSError: pass
        if left: sys.exit(f'FAILED: {e!r}\nNOT everything could be put back. Rename by hand:\n'+'\n'.join(left))
        sys.exit(f'failed, the old version is back: {e!r}')

def install(znew, zold, stage, hours=8., waiting=wait, rename=os.rename):
    stage = pathlib.Path(stage).resolve(); game = stage.parent.parent
    if not stage.is_dir() or stage.parent.name.lower() != 'maps': sys.exit(f'{stage}: must be the installed stage folder <game>/Maps/<id>-<name>')
    if not (game/EXE).is_file(): sys.exit(f'{game/EXE} not found: this is not a game folder')
    new, old = listing(znew, stage.name), listing(zold, stage.name); aside = game/f'_{stage.name}_{pathlib.Path(znew).stem}'
    def unchanged():
        bad = differ(stage, old)
        if bad: sys.exit(('NEW.zip is already installed. ' if not differ(stage, new) else '')+f'{len(bad)} installed files are not as in {zold}: {bad[:10]}. Nothing changed')
        low = {f.lower() for f in old}; own = [f for f in new if f.lower() not in low and (stage/f).exists()]
        if own: sys.exit(f'these files are not from {zold}, but {znew} would replace them: {own[:10]}. Nothing changed')
    unchanged()
    if (aside/'old').exists(): sys.exit(f'{aside/"old"} exists from an earlier swap: rename or move {aside} away first')
    todo = differ(aside/'new', new); need = sum(new[f].file_size for f in todo)+50*2**20
    if shutil.disk_usage(game).free < need: sys.exit(f'not enough space in {game}: {need/2**20:.0f} MB needed')
    with zipfile.ZipFile(znew) as z:
        for f in todo:
            (aside/'new'/f).parent.mkdir(parents=True, exist_ok=True)
            try:
                with z.open(new[f]) as a, open(aside/'new'/f, 'wb') as b: shutil.copyfileobj(a, b, 1 << 20)
            except (OSError, zipfile.BadZipFile, zlib.error) as e: sys.exit(f'{f}: {e}. The installed stage was not changed')
    def ready():
        bad = differ(aside/'new', new)
        if bad: sys.exit(f'damaged files in {aside/"new"}: {bad[:10]}. The installed stage was not changed')
    ready(); print(f'{len(new)} files unpacked beside, CRC right', flush=True)
    waiting(game/EXE, [stage/f for f in old], hours); unchanged(); ready()
    swap(stage, aside/'new', aside/'old', list(new), list(old), lambda: differ(stage, new), rename)
    print(f'installed: {len(new)} files in {stage}\nthe old version is in {aside/"old"}'); extra = sorted(str(p.relative_to(stage)) for p in stage.rglob('*') if p.is_file() and p.relative_to(stage).as_posix() not in new)
    if extra: print('left alone, not from the package:', ', '.join(extra[:10]))

def self_test():
    def tree(d): return {p.relative_to(d).as_posix(): p.read_bytes() for p in d.rglob('*') if p.is_file()}
    def pack(p, files):
        with zipfile.ZipFile(p, 'w') as z:
            for k, v in files.items(): z.writestr(k, v)
        return p
    def stop(text, f, *a, **k):
        try: f(*a, **k)
        except SystemExit as e: assert text in str(e), e
        else: raise AssertionError(f'did not stop: {text}')
    A = {'track-1_O.lbs': b'old', 'gone/x.txt': b'g', 'Same.ini': b's'}; B = {'track-1_O.lbs': b'new', 'more/deep/y.txt': b'y', 'same.ini': b's2'}; go = lambda *_: None
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t).resolve(); full = lambda d: {f'Maps/1-X/{k}': v for k, v in d.items()}; za, zb = pack(t/'a.zip', full(A)), pack(t/'b.zip', full(B)); zips = za.read_bytes(), zb.read_bytes()
        def game(n, **more):
            g = t/n; s = g/'Maps/1-X'
            for k, v in {**A, 'user.txt': b'u', **more}.items(): (s/k).parent.mkdir(parents=True, exist_ok=True); (s/k).write_bytes(v)
            (g/EXE).write_bytes(b''); return g, s
        g, s = game('clean'); install(zb, za, s, waiting=go); assert tree(s) == {**B, 'user.txt': b'u'} and tree(g/'_1-X_b/old') == A; stop('already installed', install, zb, za, s, waiting=go)
        g, s = game('changed', **{'track-1_O.lbs': b'mine'}); was = tree(g); stop('not as in', install, zb, za, s, waiting=go); assert tree(g) == was
        g, s = game('own', **{'more/deep/y.txt': b'mine'}); was = tree(g); stop('would replace', install, zb, za, s, waiting=go); assert tree(g) == was
        for k in range(1, 7):   # error at every rename, before it and after it, and Ctrl+C
            for after, err in ((0, OSError('test')), (1, KeyboardInterrupt())):
                g, s = game(f'fail{k}{after}'); was = tree(s); dirs = sorted(p for p in s.rglob('*')); n = [0]
                def bad(a, b):
                    n[0] += 1
                    if n[0] == k and not after: raise err
                    os.rename(a, b)
                    if n[0] == k: raise err
                stop('the old version is back', install, zb, za, s, waiting=go, rename=bad); assert tree(s) == was and sorted(p for p in s.rglob('*')) == dirs and tree(g/'_1-X_b/new') == B; install(zb, za, s, waiting=go); assert tree(s) == {**B, 'user.txt': b'u'}   # a second try works
        g, s = game('late')
        def user(*_): (s/'track-1_O.lbs').write_bytes(b'mine')
        stop('not as in', install, zb, za, s, waiting=user); assert tree(s)['track-1_O.lbs'] == b'mine'
        g, s = game('crc'); was = tree(s)
        def broken(a, b):
            os.rename(a, b)
            if b == s/'track-1_O.lbs' and b.read_bytes() == b'new': b.write_bytes(b'bad')
        stop('the old version is back', install, zb, za, s, waiting=go, rename=broken); assert tree(s) == was
        now, seen = [0.], iter([False, True, False, True, True, True]); sleep = lambda x: now.__setitem__(0, now[0]+x)
        wait('exe', ['f'], 1, lambda p: next(seen), sleep, lambda: now[0]); assert now[0] == 10+15+15+10, now
        stop('time is over', wait, 'exe', [], 1, lambda p: False, sleep, lambda: now[0]); stop('time is over', wait, 'exe', ['f'], 1, lambda p: p == 'exe', sleep, lambda: now[0])
        g, s = game('paths'); was = tree(g)
        for n in ('Maps/1-X/../../evil', '/Maps/1-X/a', 'Maps/1-X/..\\evil', 'Maps/1-X/C:evil', 'Maps/2-Y/a', 'evil', 'Maps/1-X/.. /a', 'Maps/1-X//a'): stop('.zip: ', install, pack(t/'e.zip', {**full(B), n: b'e'}), za, s, waiting=go)
        stop('twice', install, pack(t/'e.zip', full({**B, 'SAME.ini': b''})), za, s, waiting=go); (g/EXE).unlink(); stop('not a game folder', install, zb, za, s, waiting=go); assert tree(g) == {k: v for k, v in was.items() if k != EXE}
        assert (za.read_bytes(), zb.read_bytes()) == zips and free(za) and not free(t/'nothing')

if __name__ == '__main__':
    if '--self-test' in sys.argv[1:]:
        with contextlib.redirect_stdout(io.StringIO()): self_test()
        print('self-test OK'); sys.exit()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for a in ('NEW', 'OLD', 'STAGE_FOLDER'): ap.add_argument(a)
    ap.add_argument('--wait', type=float, default=8, metavar='HOURS'); a = ap.parse_args(); install(a.NEW, a.OLD, a.STAGE_FOLDER, a.wait)
