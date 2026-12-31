"""3D preview of a stage in the web browser: top view, free flight, drive along the driveline, layers, collisions, replay cameras, fog, notes,
grip painting (Surfaces), pacenote editing (Pacenotes) and buttons that run the scripts of the stage (Build).
Usage: rbr_preview.py [PROJECT_FOLDER] [--port 5180] [--open]   (default: current folder; Ctrl+C stops it)
Copies assets/preview/ to PROJECT/tools/preview/ (replaced on every run, so do not edit it there), installs its npm packages on the first run
and starts the server on this computer only. Needs Node.js 20+, npm and Blender (BLENDER=path if it is not found).
The view never changes the .blend; only a Build task that you start does (tools/build.json).
It writes PROJECT/notes/*.md, sources/route/grip_paint.json and pacenotes/*.ini. Notes and codriver files: references/scripts.md. Standard library only."""
import argparse, json, os, pathlib, re, shutil, subprocess, sys

SOURCE = pathlib.Path(__file__).resolve().parent.parent/'assets/preview'

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('folder', nargs='?', default='.'); p.add_argument('--port', type=int, default=5180); p.add_argument('--open', action='store_true', help='open the web browser'); a = p.parse_args()
    root = pathlib.Path(a.folder).resolve(); target = root/'tools/preview'; node, npm = shutil.which('node'), shutil.which('npm')
    if not (root/'stage.json').is_file(): sys.exit(f'{root}: no stage.json. Give the stage project folder (made by rbr_init.py).')
    if not (root/'model/stage.blend').is_file(): print('No model/stage.blend yet: build the scene with rbr_scene.py or in the Build panel, then press Refresh.')
    if not node or not npm: sys.exit('Node.js with npm not found. Install version 20 or newer from https://nodejs.org')
    v = subprocess.run([node, '--version'], capture_output=True, text=True).stdout.strip(); major = re.match(r'v(\d+)', v)
    if not major or int(major[1]) < 20: sys.exit(f'Node.js {v or "?"} is too old: 20 or newer is needed.')
    if target.exists():   # never overwrite a tool that is not ours
        try: ours = json.loads((target/'package.json').read_text(encoding='utf-8')).get('name') == 'rbr-stage-preview'
        except (OSError, ValueError): ours = not any(target.iterdir())
        if not ours: sys.exit(f'{target} holds something else than the kit preview. Move it away first.')
    lock = target/'package-lock.json'; old = lock.read_bytes() if lock.is_file() else None
    shutil.copytree(SOURCE, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns('node_modules', 'data'))
    (target/'kit.json').write_text(json.dumps({'python': sys.executable, 'scripts': str(pathlib.Path(__file__).resolve().parent)}), encoding='utf-8')   # the Build, Surfaces and Pacenotes panels run the kit scripts
    if old != lock.read_bytes() or not (target/'node_modules/.package-lock.json').is_file():   # npm writes that file last
        print('Installing npm packages (three.js and three fonts)...', flush=True)
        if subprocess.run([npm, 'ci', '--no-audit', '--no-fund'], cwd=target).returncode: lock.unlink(); sys.exit('npm ci failed: see the text above.')
    try: return subprocess.run([node, 'server.mjs', *(['--open'] if a.open else [])], cwd=target, env={**os.environ, 'PORT': str(a.port), 'PROJECT': str(root)}).returncode
    except KeyboardInterrupt: return 0

if __name__ == '__main__': sys.exit(main())
