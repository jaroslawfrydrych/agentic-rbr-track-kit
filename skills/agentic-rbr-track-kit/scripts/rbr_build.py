"""Runs a build task of the project: a list of steps from tools/build.json, one after another. The Build panel of rbr_preview.py starts the same tasks.
Usage: rbr_build.py TASK [--version X.Y.Z] [--logs FOLDER]   run a task (from the project folder; default logs: model/build_logs/TASK)
       rbr_build.py --list                                   show the tasks of this project
       rbr_build.py --init                                   write tools/build.json with the default tasks (an existing file is kept)
       rbr_build.py --self-test
A step is one line of text: `python NAME OPTIONS` or `blender NAME OPTIONS`. NAME is a script of this kit without .py, or a path in your project such as tools/my_trees.py.
Blender steps open model/stage.blend, except rbr_scene, which builds it. {version} is replaced by --version. A * in an option finds files in the project, newest first, one is used.
A step with "check" in its script name only warns when it fails; any other failed step stops the task. For a script of your own with another name write "check" first: `check python tools/walls.py`.
Prints one line per step: name, exit code, seconds. The text of each step is in the log folder, and result.json there has the summary. Exit code: 0 done, 3 done but a check failed, 1 failed.
Standard library only."""
import argparse, json, os, pathlib, re, shlex, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
RECIPE = 'tools/build.json'
SCENE = ['python rbr_collision_objects', 'python rbr_check_walls', 'blender rbr_scene', 'blender rbr_check_drive', 'blender rbr_check_overlap', 'blender rbr_check_foliage', 'blender rbr_shadows']
def export(kind, opt): return [f'blender rbr_export{opt}', 'python rbr_pacenotes --if-saved --to model/export/'+kind, 'python rbr_check_export model/export/'+kind, f'python rbr_weather model/export/{kind}/**/TrackSettings*.ini --fill']
DEFAULT = {   # order = order in the panel; group: scene, game
    'full': dict(label='Full scene rebuild', about='Everything: ground, roads, objects, shadows, checks.', group='scene', changes_scene=True,
                 steps=['python rbr_classes', 'python rbr_mesh', 'python rbr_check_mesh', 'python rbr_textures', 'python rbr_grip', 'python rbr_surface', 'python rbr_backdrop', 'python rbr_scatter --tufts', 'python rbr_line', *SCENE]),
    'scene': dict(label='Scene without terrain', about='Smaller: keeps the ground and roads, rebuilds the rest. Enough after painting surfaces.', group='scene', changes_scene=True, steps=['python rbr_grip', *SCENE]),
    'export': dict(label='Full RBR export', about='The whole track with the latest pacenotes. Needs track_id and country in stage.json.', group='game', steps=export('stage', '')),
    'trial': dict(label='Trial export', about='The same with a temporary id, to test only. Never publish it.', group='game', steps=export('trial', ' --trial')),
    'pacenotes': dict(label='Pacenotes only', about='Smaller: puts the latest saved pacenotes into the last export. A few seconds.', group='game', steps=['python rbr_pacenotes', 'python rbr_check_export']),
    'zip': dict(label='Zip', about='Packs the full export for the PC.', group='game', steps=['python rbr_zip {version}'])}

def init(root):
    f = pathlib.Path(root)/RECIPE
    if f.exists(): print(f'kept    {f}'); return
    f.parent.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps(DEFAULT, indent=2)+'\n', encoding='utf-8'); print(f'created {f}')

def recipe(root):
    f = pathlib.Path(root)/RECIPE
    if not f.is_file(): sys.exit(f'no {RECIPE} in this project. Write the default one with rbr_build.py --init, then add the steps of your own scripts to it.')
    r = json.loads(f.read_text(encoding='utf-8'))
    for k, t in r.items():
        if not re.fullmatch(r'[a-z0-9_-]+', k) or not isinstance(t.get('steps'), list) or not t['steps'] or not all(isinstance(s, str) for s in t['steps']): sys.exit(f'{RECIPE}: task {k!r} needs a plain lower-case name and a list "steps"')
    return r

def command(step, root, version=None, blender='blender'):
    """-> (name, command line). Wrong steps raise ValueError before anything runs."""
    w = shlex.split(step); soft = w[:1] == ['check']; kind, name, *opt = [*w[soft:], '', ''][:max(len(w)-soft, 2)]
    if kind not in ('python', 'blender') or not name: raise ValueError(f'step {step!r}: write "python NAME ..." or "blender NAME ..."')
    f = HERE/f'{name}.py' if re.fullmatch(r'rbr_\w+', name) else (root/name).resolve()
    if not f.is_file() or not (f.parent == HERE or root in f.parents): raise ValueError(f'step {step!r}: no script {f}')
    if '{version}' in step and not version: raise ValueError(f'step {step!r}: give --version')
    opt = [o.replace('{version}', version or '') for o in opt]; opt = [o for o in opt if o]
    label = f'check_{f.stem}' if soft and 'check' not in f.stem else f.stem
    if kind == 'python': return label, [sys.executable, str(f), *opt]
    return label, [blender, '-b', *([] if f.stem == 'rbr_scene' else ['model/stage.blend']), '--python-exit-code', '1', '--python', str(f), '--', *opt]

def files(cmd, root):   # * in an option: only known when the step starts, an earlier step may write the file
    out = []
    for o in cmd:
        if '*' in o:
            hit = sorted(root.glob(o), key=lambda p: p.stat().st_mtime)
            if not hit: raise ValueError(f'no file {o}')
            o = str(hit[-1])
        out.append(o)
    return out

def run(root, steps, logs):
    lock = root/'model/build_logs/running.pid'; lock.parent.mkdir(parents=True, exist_ok=True); lock.write_text(str(os.getpid()))   # the preview reads it on Windows, where it cannot list the processes of a project
    try: return run_steps(root, steps, logs)
    finally: lock.unlink(missing_ok=True)

def run_steps(root, steps, logs):
    logs.mkdir(parents=True, exist_ok=True)
    for f in logs.glob('[0-9][0-9]_*.txt'): f.unlink()
    done, bad, warn = [], [], []; env = {**os.environ, 'RBR_STAGE': str(root/'stage.json'), 'PYTHONUNBUFFERED': '1', 'PYTHONIOENCODING': 'utf-8'}
    def save(end=None): (logs/'result.json').write_text(json.dumps({'result': end, 'notes': bad+warn, 'steps': done}, indent=1), encoding='utf-8')
    save()
    for i, (name, cmd) in enumerate(steps, 1):
        log = logs/f'{i:02}_{name}.txt'; t = time.time()
        with open(log, 'wb') as f:
            try: code = subprocess.run(files(cmd, root), cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT).returncode
            except (OSError, ValueError, NotImplementedError) as e: f.write(str(e).encode()); code = 1
        s = round(time.time()-t); done.append({'step': name, 'code': code, 'seconds': s}); print(f'{i:2}/{len(steps)} {name}: {code}  {s} s', flush=True)
        if code:
            last = [x.strip() for x in log.read_text(encoding='utf-8', errors='replace').splitlines() if x.strip() and not x.startswith(('Blender quit', 'RBR Addon: reached'))]; note = f'{name}: {last[-1][:300] if last else f"exit code {code}"}'
            (warn if 'check' in name else bad).append(note); print(f'     {note}', flush=True)
        save()
        if bad: break
    save('failed' if bad else 'checks' if warn else 'ok'); return 1 if bad else 3 if warn else 0

def self_test():
    with tempfile.TemporaryDirectory(prefix='rbr build ') as d:
        root = pathlib.Path(d).resolve(); (root/'tools').mkdir(); (root/'a1.ini').write_text('')
        for n, t in (('good', 'import sys;print(sys.argv[1:])'), ('check_x', 'print("one bad place");raise SystemExit(1)'), ('bad', 'raise SystemExit("no luck")')): (root/f'tools/{n}.py').write_text(t)
        go = lambda *s: (run(root, [command(x, root, '1.2.3') for x in s], root/'logs'), json.loads((root/'logs/result.json').read_text()))
        c, r = go('python tools/good.py {version} a*.ini', 'python tools/check_x.py', 'python tools/good.py'); assert c == 3 and r['result'] == 'checks' and r['notes'] == ['check_x: one bad place'] and len(r['steps']) == 3
        assert "'1.2.3'" in (root/'logs/01_good.txt').read_text() and 'a1.ini' in (root/'logs/01_good.txt').read_text()
        c, r = go('python tools/bad.py', 'python tools/good.py'); assert c == 1 and r['notes'] == ['bad: no luck'] and len(r['steps']) == 1 and not (root/'logs/02_check_x.txt').exists()
        c, r = go('check python tools/bad.py', 'python tools/good.py'); assert c == 3 and r['notes'] == ['check_bad: no luck'] and len(r['steps']) == 2
        assert go('python tools/good.py nothing*.x')[0] == 1
        for s in ('zsh x', 'python', 'check', 'check python', 'check check python tools/good.py', 'python ../x.py', 'python rbr_nothing', 'python /etc/hosts'):
            try: command(s, root); raise SystemExit(f'accepted {s!r}')
            except ValueError: pass
        for t in DEFAULT.values():
            for s in t['steps']: command(s, root, '1.0.0')
    print('self-test ok')

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('task', nargs='?'); p.add_argument('--version'); p.add_argument('--logs')
    for o in ('--list', '--init', '--self-test'): p.add_argument(o, action='store_true')
    a = p.parse_args()
    if a.self_test: self_test(); sys.exit()
    if a.init: init('.'); sys.exit()
    from rbr_config import load
    root = load().root
    r = recipe(root)
    if a.list or not a.task:
        for k, t in r.items(): print(f'{k:10} {t.get("label", k)}: {t.get("about", "")}\n           '+' > '.join(' '.join(s.removeprefix('check ').split()[1:2]) or s for s in t['steps']))
        sys.exit()
    if a.task not in r: sys.exit(f'no task {a.task!r} in {RECIPE}: {", ".join(r)}')
    if a.version and not re.fullmatch(r'(0|[1-9]\d*)(\.(0|[1-9]\d*)){2}', a.version): sys.exit('--version: three numbers such as 0.19.0')
    from rbr_init import blender
    b = blender(); need = any('blender' in s.split()[:2] for s in r[a.task]['steps'])
    if need and not b: sys.exit('Blender not found: install it or set the BLENDER variable')
    try: steps = [command(s, root, a.version, b) for s in r[a.task]['steps']]
    except ValueError as e: sys.exit(str(e))
    sys.exit(run(root, steps, pathlib.Path(a.logs or root/'model/build_logs'/a.task)))
