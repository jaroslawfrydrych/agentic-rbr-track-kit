"""Packs the full export model/export/stage into model/export/<folder>_v<version>.zip for the game PC. Inside is Maps/<folder>/..., so the zip is unpacked in the main folder of Richard Burns Rally.
Usage: rbr_zip.py X.Y.Z | rbr_zip.py --self-test
Refuses the trial export, a missing track file and a version that is already packed. Standard library only."""
import pathlib, re, sys, tempfile, zipfile

def pack(root, version):
    if not re.fullmatch(r'(0|[1-9]\d*)(\.(0|[1-9]\d*)){2}', version): raise ValueError('version: three numbers such as 0.19.0')
    out = pathlib.Path(root)/'model/export'; trk = [f for f in out.glob('stage/**/track-*_O.trk')]
    if len(trk) != 1: raise ValueError(f'{len(trk)} finished tracks in {out/"stage"}, one is needed. Run the full export first'+(' (the trial export has a temporary id and is never packed)' if (out/'trial').is_dir() else ''))
    d = trk[0].parent; ident = re.fullmatch(r'track-(\d+)_O\.trk', trk[0].name)[1]
    if ident == '9999' or d == out/'stage': raise ValueError(f'{d}: not a full export of this kit')
    z = out/f'{d.name}_v{version}.zip'
    if z.exists(): raise ValueError(f'{z.name} already exists, raise the version')
    part = z.with_suffix('.part')
    try:
        with zipfile.ZipFile(part, 'w', zipfile.ZIP_DEFLATED) as f:
            for x in sorted(d.rglob('*')):
                if x.is_file() and x.name != '.DS_Store': f.write(x, pathlib.PurePosixPath('Maps', d.name, *x.relative_to(d).parts))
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
        (d/'track-12_O.trk').rename(d/'track-9999_O.trk'); bad('1.0.1')
    print('self-test ok')

if __name__ == '__main__':
    if len(sys.argv) != 2 or sys.argv[1] in ('-h', '--help'): sys.exit(__doc__)
    if sys.argv[1] == '--self-test': self_test(); sys.exit()
    from rbr_config import load
    try: z = pack(load().root, sys.argv[1])
    except ValueError as e: sys.exit(str(e))
    print(f'{z}  {z.stat().st_size/2**20:.1f} MB')
