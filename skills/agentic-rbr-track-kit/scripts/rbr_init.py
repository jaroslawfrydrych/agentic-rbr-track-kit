"""Sets up a stage project: folders, stage.json, docs/*.md and knowledge/ from templates, and a short block in AGENTS.md. Safe to run again: existing files are kept.
Usage: rbr_init.py [PROJECT_FOLDER] [--name My_Stage]   create or complete a project (default: current folder)
       rbr_init.py --check                              only report which programs and Python packages are present
Standard library only."""
import argparse, importlib.util, json, os, pathlib, re, shutil, subprocess, sys
import rbr_build

SKILL = pathlib.Path(__file__).resolve().parent.parent
START, END = '<!-- agentic-rbr-track-kit:start -->', '<!-- agentic-rbr-track-kit:end -->'
PACKAGES = {'numpy': 'numpy', 'scipy': 'scipy', 'cv2': 'opencv-python-headless', 'PIL': 'pillow', 'pyproj': 'pyproj', 'laspy': 'laspy[lazrs]', 'tifffile': 'tifffile', 'imagecodecs': 'imagecodecs', 'certifi': 'certifi'}

def blender():
    c = [os.environ.get('BLENDER'), shutil.which('blender'), '/Applications/Blender.app/Contents/MacOS/Blender']
    c += sorted(map(str, pathlib.Path('C:/Program Files/Blender Foundation').glob('*/blender.exe')), reverse=True) if os.name == 'nt' else []
    return next((x for x in c if x and pathlib.Path(x).is_file()), None)

def check(root):
    ok = True
    def line(good, what, hint=''):
        print(('ok      ' if good else 'MISSING ')+what+('' if good else f'  -> {hint}'))
    for mod, pip in PACKAGES.items():
        good = importlib.util.find_spec(mod) is not None; ok &= good; line(good, f'python package {mod}', f'install {pip} (see scripts/requirements.txt)')
    b = blender()
    line(b, f'Blender {b or ""}', 'install Blender 5.3.x or set the BLENDER variable; see references/exporter.md'); ok &= bool(b)
    if b:
        code = "import bpy,importlib;print('KIT',bpy.app.version_string);m=importlib.import_module('bl_ext.rbr.rbr_track_exporter');print('KIT_ADDON')"
        try: out = subprocess.run([b, '-b', '--python-expr', code], capture_output=True, text=True, timeout=180).stdout
        except (OSError, subprocess.TimeoutExpired) as e: out = ''; print(f'        Blender did not answer: {e}')
        v = re.search(r'KIT (\S+)', out); good = bool(v and v[1].startswith('5.3')); line(good, f'Blender version {v[1] if v else "unknown"}', 'the kit was tested with 5.3.x'); ok &= good
        good = 'KIT_ADDON' in out; line(good, 'RBR Track Exporter add-on', 'add the extension repository; see references/exporter.md'); ok &= good
    for x, why in (('ffmpeg', 'only for onboard video'), ('7z', 'only to unpack the official samples'), ('node', 'only for the 3D preview, rbr_preview.py')): line(shutil.which(x), f'{x} (optional)', why)
    print(f'        free disk: {shutil.disk_usage(root).free/1e9:.0f} GB'); return ok

def put(path, text):
    if path.exists(): print(f'kept    {path}'); return
    path.write_text(text, encoding='utf-8'); print(f'created {path}')

def init(root, name):
    root.mkdir(parents=True, exist_ok=True)
    for d in ('docs', 'knowledge/changes', 'knowledge/specs', 'model/textures', 'tools', *(f'sources/{x}' for x in ('route', 'maps', 'lidar', 'buildings', 'photos', 'video', 'samples'))): (root/d).mkdir(parents=True, exist_ok=True)
    put(root/'stage.json', json.dumps({'name': name, 'track_id': None, 'country': None, 'epsg': None, 'origin': None, 'bounds': None, 'raster_res': 10, 'stage': {'start_m': None, 'finish_m': None, 'end_m': None}}, indent=2)+'\n')
    for t in sorted((SKILL/'assets/templates').glob('*.md')):
        if t.name != 'AGENTS-block.md': put(root/'docs'/t.name, t.read_text(encoding='utf-8').replace('{{NAME}}', name))
    put(root/'knowledge/README.md', (SKILL/'assets/templates/knowledge/README.md').read_text(encoding='utf-8').replace('{{NAME}}', name))
    put(root/'.gitignore', '.venv/\n__pycache__/\n# large or third-party files: keep them local, list them in docs/SOURCES.md\nsources/*\n!sources/route/\nmodel/\n# 3D preview: copied from the kit by rbr_preview.py\ntools/preview/\n# codriver files of the game: third-party, each user copies their own\npacenotes/codrivers/\n')
    rbr_build.init(root)   # tools/build.json: the steps that the Build buttons of the 3D preview run
    try: rel = SKILL.relative_to(root.resolve()).as_posix()
    except ValueError: rel = str(SKILL)
    block = f'{START}\n'+(SKILL/'assets/templates/AGENTS-block.md').read_text(encoding='utf-8').replace('{{SKILL}}', rel).strip()+f'\n{END}\n'
    a = root/'AGENTS.md'; old = a.read_text(encoding='utf-8') if a.exists() else ''
    if START in old and END in old: new = old[:old.index(START)]+block+old[old.index(END)+len(END):].lstrip('\n')
    else: new = (old.rstrip('\n')+'\n\n' if old else '')+block
    if new != old: a.write_text(new, encoding='utf-8'); print(f'updated {a} (only the block between the kit markers)')
    c = root/'CLAUDE.md'
    if not c.exists(): put(c, '@AGENTS.md\n')
    elif not c.is_symlink() and 'AGENTS.md' not in c.read_text(encoding='utf-8'): print(f'note    {c} does not mention AGENTS.md: ask the user before adding the line "@AGENTS.md"')
    print('\nNext: read references/workflow.md, phase 0, and fill in docs/STAGE.md and stage.json together with the user.')

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('folder', nargs='?', default='.'); p.add_argument('--name', default='My_Stage'); p.add_argument('--check', action='store_true'); a = p.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', a.name): sys.exit('--name: use ASCII letters, digits, _ and - only (the game and the exporter need a plain name)')
    root = pathlib.Path(a.folder)
    if a.check: sys.exit(0 if check(root) else 1)
    init(root, a.name)
