"""Finds the place on the driven line for moments of an onboard film, cuts those frames out, and prints the commands that render the same places and put film and model side by side.
Usage: rbr_film_frames.py FILM TIMES.csv SECOND [SECOND ...] [--crop x0,y0,x1,y1] | --self-test
TIMES.csv: header t_s,m; moments you can recognise in the film (a corner, a gate, a bridge) and their metre on the line in model/line.npz. Between them the place is interpolated, so it is only
as good as the table: with a mark every 100 to 200 m expect about 5 m either way [eyeballed, one site]. --crop: part of the frame, in fractions from 0 to 1 (cuts off dashboard and overlays).
Needs ffmpeg. The film is only read; frames go to model/views/film_*.png. Film frames belong to their author: use them to compare, do not publish them."""
import argparse, os, shlex, shutil, subprocess, sys
import numpy as np

def place(T, t):
    """Metres on the line for film seconds. T = rows (second, metre)."""
    T = np.asarray(T, float).reshape(-1, 2); T = T[np.argsort(T[:, 0])]
    if len(T) < 2 or (np.diff(T, axis=0) <= 0).any(): raise ValueError('at least 2 rows are needed, and both columns must grow')
    t = np.asarray(t, float)
    if t.min() < T[0, 0] or t.max() > T[-1, 0]: raise ValueError(f'the table covers {T[0, 0]:g} to {T[-1, 0]:g} s')
    return np.interp(t, *T.T)

if __name__ == '__main__':
    if sys.argv[1:] == ['--self-test']:
        assert place([(20, 300), (10, 100)], [15, 20]).tolist() == [200, 300]
        for T, t in (([(10, 100), (20, 90)], [15]), ([(10, 100), (20, 300)], [25]), ([(10, 100)], [10])):
            try: place(T, t)
            except ValueError: continue
            raise AssertionError(T)
        print('self-test ok'); sys.exit()
    ap = argparse.ArgumentParser(); ap.add_argument('film'); ap.add_argument('times'); ap.add_argument('second', type=float, nargs='+'); ap.add_argument('--crop', default=''); a = ap.parse_args()
    from rbr_config import load
    from rbr_classes import read_csv
    cfg = load()
    for f in (a.film, a.times): os.path.isfile(f) or sys.exit(f'{f}: no such file')
    if not shutil.which('ffmpeg'): sys.exit('ffmpeg is not installed')
    try: M = place(read_csv(a.times, 't_s', 'm'), a.second).round().astype(int)
    except ValueError as e: sys.exit(f'{a.times}: {e}')
    here = os.path.dirname(os.path.abspath(__file__)); os.makedirs(cfg.path('model/views'), exist_ok=True); panels = []; q = shlex.quote
    for t, m in zip(a.second, M):
        f = f'model/views/film_{t:06.1f}.png'; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t), '-i', a.film, '-frames:v', '1', cfg.path(f)], check=True)
        if not os.path.isfile(cfg.path(f)): sys.exit(f'no frame at {t:g} s: the film is shorter')
        print(f'{t:g} s = {m} m -> {f}'); panels += [f'{f}|film {t:g} s'+(f'|{a.crop}' if a.crop else ''), f'model/views/line_{m:05.0f}.png|model {m} m']
    print('\nRender the same places (from the project folder), then join the pictures:')
    print('Blender -b model/stage.blend --python-exit-code 1 --python', q(os.path.join(here, 'rbr_view.py')), '-- --at', *M); print('python', q(os.path.join(here, 'rbr_contact_sheet.py')), 'model/views/film_and_model.jpg', *map(q, panels))
