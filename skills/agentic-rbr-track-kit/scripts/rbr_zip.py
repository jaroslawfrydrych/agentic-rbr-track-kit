"""Packs the full export model/export/stage into model/export/<folder>_v<version>.zip for the game PC. Inside is Maps/<folder>/..., so the zip is unpacked in the main folder of Richard Burns Rally.
Usage: rbr_zip.py X.Y.Z [--from FOLDER] | rbr_zip.py --self-test
--from: another folder that holds the stage folder, for example the copy made by rbr_characters.py. The zip still goes to model/export.
stage.json can add to the copy in the zip, the export itself stays as it is:
  "package": {"readme": "docs/README.txt", "files": ["docs/splash.dds"], "tracks": {"Length": "5.38", "Author": "Name", "SplashScreen": "Maps\\12-My Stage\\splash.dds"}}
readme: becomes README.txt in the stage folder, for the Windows Notepad, with {version} replaced. files: copied to the stage folder. tracks: values for Tracks<ID>.ini; a text with a backslash is written in quotes.
Refuses the trial export, a missing track file and a version that is already packed. Standard library only."""
import pathlib, re, sys, tempfile, zipfile

def extras(root, d, ident, version, p):
    """{file name in the stage folder: bytes} from "package" of stage.json."""
    if not isinstance(p, dict) or set(p)-{'readme', 'files', 'tracks'}: raise ValueError('stage.json, "package": only "readme", "files" and "tracks" are known')
    new = {}
    try:
        for x in p.get('files', []): new[pathlib.Path(x).name] = (root/x).read_bytes()
        if p.get('readme'): new['README.txt'] = '\r\n'.join((root/p['readme']).read_text(encoding='utf-8-sig').replace('{version}', version).splitlines()+['']).encode('utf-8-sig')
    except OSError as e: raise ValueError(f'stage.json, "package": {e}')
    if t := p.get('tracks'):
        n = f'Tracks{ident}.ini'
        if not (d/n).is_file(): raise ValueError(f'{d/n} not found, "tracks" of stage.json has no file to go to')
        s = (d/n).read_bytes().decode('latin-1'); nl = '\r\n' if '\r\n' in s else '\n'; low = {k.lower() for k in t}
        if len(re.findall(r'^\[', s, re.M)) != 1: raise ValueError(f'{n}: one section expected')
        keep = [x for x in s.splitlines() if x.split('=')[0].strip().lower() not in low]
        while keep and not keep[-1].strip(): keep.pop()
        new[n] = nl.join(keep+[f'{k}="{v}"' if '\\' in str(v) else f'{k}={v}' for k, v in t.items()]+['']).encode('latin-1')
    return new

def pack(root, version, src=None, package=None):
    if not re.fullmatch(r'(0|[1-9]\d*)(\.(0|[1-9]\d*)){2}', version): raise ValueError('version: three numbers such as 0.19.0')
    out = pathlib.Path(root)/'model/export'; src = pathlib.Path(src) if src else out/'stage'; trk = sorted(src.glob('**/track-*_[MNEO].trk'))   # one file for each tint set
    n = len({(x.parent, x.stem[:-2]) for x in trk})
    if n != 1: raise ValueError(f'{n} finished tracks in {src}, one is needed. Run the full export first'+(' (the trial export has a temporary id and is never packed)' if (out/'trial').is_dir() else ''))
    d = trk[0].parent; ident = re.fullmatch(r'track-(\d+)_[MNEO]\.trk', trk[0].name)[1]
    if ident == '9999' or d == src: raise ValueError(f'{d}: not a full export of this kit')
    z = out/f'{d.name}_v{version}.zip'
    if z.exists(): raise ValueError(f'{z.name} already exists, raise the version')
    new = extras(pathlib.Path(root), d, ident, version, package or {}); part = z.with_suffix('.part')
    try:
        with zipfile.ZipFile(part, 'w', zipfile.ZIP_DEFLATED) as f:
            for x in sorted(d.rglob('*')):
                if x.is_file() and x.name != '.DS_Store' and x.relative_to(d).as_posix() not in new: f.write(x, pathlib.PurePosixPath('Maps', d.name, *x.relative_to(d).parts))
            for n, b in new.items(): f.writestr(f'Maps/{d.name}/{n}', b, zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(part) as f:
            if f.testzip() or f'Maps/{d.name}/{trk[0].name}' not in f.namelist(): raise ValueError('the zip is damaged, try again')
        part.rename(z)
    finally: part.unlink(missing_ok=True)
    return z

def self_test():
    with tempfile.TemporaryDirectory() as t:
        r = pathlib.Path(t); d = r/'model/export/stage/12-My Stage'
        def bad(v):
            try: pack(r, v)
            except ValueError: return
            raise SystemExit(f'accepted {v}')
        bad('1.0.0'); d.mkdir(parents=True); (d/'track-12_O.trk').write_text('x'); (d/'.DS_Store').write_text(''); bad('1.0')
        z = pack(r, '1.0.0'); assert z.name == '12-My Stage_v1.0.0.zip' and zipfile.ZipFile(z).namelist() == ['Maps/12-My Stage/track-12_O.trk']; bad('1.0.0')
        c = r/'model/export/people/12-My Stage'; c.mkdir(parents=True); (c/'track-12_O.trk').write_text('y'); z = pack(r, '1.0.2', c.parent); assert zipfile.ZipFile(z).read('Maps/12-My Stage/track-12_O.trk') == b'y' and z.parent == r/'model/export'
        (r/'read.txt').write_text('Zażółć {version}\nend\n', encoding='utf-8'); (r/'s 1.dds').write_bytes(b'dds'); ini = c/'Tracks12.ini'; ini.write_bytes(b'[Map12]\r\nLength=0\r\nSurface=1\r\n\r\n')
        g = {'readme': 'read.txt', 'files': ['s 1.dds'], 'tracks': {'Length': '5.38', 'SplashScreen': 'Maps\\12\\s 1.dds'}}; f = zipfile.ZipFile(pack(r, '1.1.0', c.parent, g)); q = 'Maps/12-My Stage/'
        assert f.read(q+'README.txt').decode('utf-8-sig') == 'Zażółć 1.1.0\r\nend\r\n' and f.read(q+'s 1.dds') == b'dds' and f.read(q+'Tracks12.ini') == b'[Map12]\r\nSurface=1\r\nLength=5.38\r\nSplashScreen="Maps\\12\\s 1.dds"\r\n' and len(f.namelist()) == 4 and b'Length=0' in ini.read_bytes()
        for g in ({'x': 1}, {'files': ['none']}):
            try: pack(r, '1.1.1', c.parent, g)
            except ValueError: continue
            raise SystemExit(f'accepted {g}')
        (d/'track-12_O.trk').rename(d/'track-12_N.trk'); pack(r, '1.0.3'); (d/'track-12_E.trk').write_text('x'); pack(r, '1.0.4')   # another tint set, two tint sets
        (d/'track-13_E.trk').write_text('x'); bad('1.0.5'); (d/'track-13_E.trk').unlink(); (d/'track-12_E.trk').unlink()
        (d/'track-12_N.trk').rename(d/'track-9999_N.trk'); bad('1.0.1')
    print('self-test ok')

if __name__ == '__main__':
    if len(sys.argv) not in (2, 4) or sys.argv[1] in ('-h', '--help') or sys.argv[2:3] not in ([], ['--from']): sys.exit(__doc__)
    if sys.argv[1] == '--self-test': self_test(); sys.exit()
    from rbr_config import load
    c = load()
    try: z = pack(c.root, sys.argv[1], sys.argv[3] if len(sys.argv) == 4 else None, c.raw.get('package'))
    except ValueError as e: sys.exit(str(e))
    print(f'{z}  {z.stat().st_size/2**20:.1f} MB')
