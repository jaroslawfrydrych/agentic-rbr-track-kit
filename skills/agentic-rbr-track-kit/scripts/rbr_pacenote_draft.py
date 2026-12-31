"""First draft of the pacenotes from the driving line: corners graded by how far the line turns, distances between them, long corners, surface changes and places that you name. Every lap gets its own calls.
Usage: rbr_pacenote_draft.py [--pack PACK.json] [--place CALL E N]... [--out FILE.ini]
       rbr_pacenote_draft.py --print-pack > PACK.json | rbr_pacenote_draft.py --self-test
Input: model/line.npz; model/classes.npz for the surface calls (without it there are none). --place: a gate, bridge and so on, in the project CRS; CALL = a name from "places" of the pack or a number.
It is called 12 m before each pass within 7 m.
Output: model/pacenotes_draft.ini, replaced on every run; a file named with --out is never replaced. Put it into the export with rbr_pacenotes.py FILE.ini, or copy it into pacenotes/ and correct it in the Pacenotes panel.
IT IS A DRAFT: it knows only the angle, not radius, width, speed or what the driver sees. Drive it and correct it.
The numbers of the calls belong to ONE codriver pack. The built-in table is an example of one pack: check every number against the .ini files of your own pack, a wrong one is silent or says something else.
For another pack save the table with --print-pack, change it and give it with --pack; it replaces the whole table, and a part that you leave out gives no such calls:
  corners [[up to degrees, name, number left, number right], ...]   distances {"metres": number}   long [from metres, number]   to_finish number   surfaces {class of stage.json: [name, number]}   places {name: number}"""
import argparse, json, os, sys, numpy as np
from scipy.ndimage import gaussian_filter1d

PACK = {   # EXAMPLE of one pack; the 45 m of long is a [guess]; limits in degrees: smallest mean error against the notes of 355 stages, bends tighter than 60 m [measured]. The angle hardly tells FLAT, EASY and FAST apart
    'corners': [[14, 'FLAT', 26, 25], [15, 'EASY', 5, 6], [17, 'FAST', 4, 7], [28, 'MEDIUM', 3, 8], [67, 'K', 2, 9], [120, 'SQUARE', 1, 10], [999, 'HAIRPIN', 0, 11]],
    'distances': {'20': 150, '30': 151, '40': 152, '50': 153, '60': 154, '70': 155, '80': 156, '90': 157, '100': 158, '120': 159, '140': 160, '150': 161, '160': 162, '180': 163, '200': 164, '250': 165, '300': 166, '350': 167,
                  '400': 168, '450': 169, '500': 170, '600': 171},
    'long': [45, 263], 'to_finish': 2105, 'places': {'NARROW_GATE': 2214, 'BRIDGE': 27},
    'surfaces': {'asphalt': ['ONTO_TARMAC', 541], 'concrete': ['ONTO_CONCRETE', 542], 'paving': ['ONTO_COBBLES', 543], 'pavement': ['ONTO_CONCRETE', 542]}}
MIN_ANGLE, RADIUS, GAP = 13, 60, 6   # [guess], tuned on one site: a corner turns at least 13 degrees, is tighter than 60 m, and goes on over a gap under 6 m
HOLD, NEAR, AHEAD = 15, 7, 12        # [guess] metres: a new surface lasts at least 15 m; a place is within 7 m of the line and is called 12 m before

def check_pack(p):
    call = lambda n: isinstance(n, int) and not isinstance(n, bool) and 0 <= n < 2**32 and not 21 <= n <= 24   # 21-24 are start, finish, split, end of stage
    try:
        if unknown := p.keys()-PACK.keys(): sys.exit(f'pack: unknown part {", ".join(sorted(unknown))}; known: {", ".join(PACK)}')
        c = [(float(a), str(n), l, r) for a, n, l, r in p['corners']]; d = {float(k): v for k, v in p.get('distances', {}).items()}; s = {k: (str(n), i) for k, (n, i) in p.get('surfaces', {}).items()}; places = dict(p.get('places', {}))
        long = p.get('long'); long = long and (float(long[0]), long[1]); end = p.get('to_finish')
    except (KeyError, TypeError, ValueError, AttributeError, IndexError) as e: sys.exit(f'pack: wrong layout ({type(e).__name__}: {e}); compare it with --print-pack')
    if not c or any(a[0] >= b[0] for a, b in zip(c, c[1:])): sys.exit('pack: the limits in corners must rise')
    bad = [n for n in [x for k in c for x in k[2:]]+list(d.values())+[x[1] for x in s.values()]+list(places.values())+([long[1]] if long else [])+([end] if end is not None else []) if not call(n)]
    if bad: sys.exit(f'pack: not a number of a call: {bad} (21-24 are start, finish, split and end of stage)')
    return dict(corners=c, distances=d, surfaces=s, places=places, long=long, to_finish=end)

def corners(P, start, finish):
    """P: points every metre; start, finish: indexes. -> [(first point, last point, degrees, left = plus)]"""
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P[:, :2], axis=0).T))]; t = np.gradient(P[:, :2], axis=0); h = gaussian_filter1d(np.unwrap(np.arctan2(t[:, 1], t[:, 0])), 2); k = np.gradient(h, d); g = []
    for i in np.flatnonzero(abs(k) > 1/RADIUS):
        if g and np.sign(k[i]) == g[-1][2] and d[i]-d[g[-1][1]] < GAP: g[-1][1] = i
        else: g.append([i, i, np.sign(k[i])])
    w, g = g, []   # two corners the same way, joined by a gentle bend: split where the curvature falls below 40 % of the weaker one
    while w:
        a, b, s = w.pop(0); q = abs(k[a:b+1]); c = [i for i in range(5, len(q)-5) if q[i] < .4*min(q[:i].max(), q[i:].max())]
        if c: m = a+min(c, key=lambda i: q[i]); w[:0] = [[a, m, s], [m, b, s]]
        else: g.append([a, b, s])
    return [(int(a), int(b), float(np.degrees(h[b]-h[a]))) for a, b, _ in g if abs(np.degrees(h[b]-h[a])) >= MIN_ANGLE and start < a < finish]

def grade(angle, pack):
    _, n, l, r = next((c for c in pack['corners'] if abs(angle) < c[0]), pack['corners'][-1]); return n, l if angle > 0 else r

def draft(line, pack, surface=None, places=()):
    """line: contents of line.npz. surface(points) -> class name of each. places: (name, number, x, y), local. -> [(number, metre, text)] with start, splits, finish and end of stage"""
    d, a, b, e = line['d'], *(float(line[k]) for k in ('start', 'finish', 'stop'))
    if not d[0] <= a < b <= e <= d[-1]: sys.exit(f'line.npz: start {a:.1f}, finish {b:.1f} and stop {e:.1f} do not fit on the line of {d[-1]:.1f} m')
    u = np.arange(0, d[-1], 1.); P = np.c_[tuple(np.interp(u, d, line['P'][:, i]) for i in (0, 1))]; S, M = round(a), min(round(b), len(u)-1); Z = corners(P, S, M); W = []
    def distance(i, metres, text):
        k = max((x for x in pack['distances'] if x <= metres+5), default=None)
        if k is not None: W.append((i, pack['distances'][k], f'{k:g} m {text}'.strip()))
    for q, (i, j, angle) in enumerate(Z):
        n, no = grade(angle, pack); W.append((i, no, f'{"LEFT" if angle > 0 else "RIGHT"} {n} ({abs(angle):.0f} degrees)'))
        if pack['long'] and j-i > pack['long'][0]: W.append((i+1, pack['long'][1], 'LONG'))
        last = q+1 == len(Z)
        if j+1 < M:
            distance(j, (M if last else Z[q+1][0])-j, 'to the finish' if last else '')
            if last and pack['to_finish'] is not None: W.append((j+1, pack['to_finish'], 'TO_FINISH'))
    distance(S+2, (Z[0][0] if Z else M)-S, 'from the start')
    if surface:
        k = surface(P); calls = pack['surfaces']; now = calls.get(k[S], (0, None))[1]
        for i in range(S, M-HOLD):
            c = calls.get(k[i])
            if c and c[1] != now and all(x == k[i] for x in k[i:i+HOLD]): W.append((i, c[1], c[0])); now = c[1]
    for name, no, x, y in places:
        r = np.hypot(P[:, 0]-x, P[:, 1]-y); i = S; n = len(W)
        while i < M:
            j = i+int(r[i:min(i+400, M)].argmin())
            if r[j] < NEAR and r[j] == r[max(S, j-60):j+60].min(): W.append((max(S+3, j-AHEAD), no, name)); i = j+300
            else: i += 200
        if len(W) == n: print(f'WARNING {name}: the line does not pass within {NEAR} m of it between start and finish')
    W = [(no, float(i), t) for i, no, t in sorted(set(W)) if a < i < b]
    return sorted([(21, a, 'START'), (23, a+(b-a)/3, 'SPLIT'), (23, a+(b-a)*2/3, 'SPLIT'), (22, b, 'FINISH'), (24, e, 'END OF STAGE')]+W, key=lambda x: x[1])

def ini(notes): return ('; Pacenote draft computed from the driving line. Drive it and correct it.\r\n\r\n'+f'[PACENOTES]\r\ncount = {len(notes)}\r\n\r\n'+'\r\n'.join(f'[P{i}]\r\ntype = {n}\r\ndistance = {m:.2f}\r\nflag = 0\r\n' for i, (n, m, _) in enumerate(notes))).encode()

def self_test():
    from rbr_pacenotes import read_ini
    pack = check_pack(json.loads(json.dumps(PACK)))
    def road(*parts, start=20., tail=40.):   # (metres, degrees to the left) one after the other, a point every .5 m
        h = np.concatenate([np.radians(t)*(np.arange(2*m)+.5)/(2*m)+sum(np.radians(x[1]) for x in parts[:i]) for i, (m, t) in enumerate(parts)]); q = np.r_[[(0, 0)], np.cumsum(np.c_[np.cos(h), np.sin(h)]*.5, axis=0)]
        L = (len(q)-1)*.5; return dict(P=np.c_[q, 0*q[:, 0]], d=np.arange(len(q))*.5, start=start, finish=L-tail, stop=L-10)
    r = road((120, 0), (24, 90), (100, 0), (24, -90), (150, 0)); n = draft(r, pack); at = {t.split(' (')[0]: m for _, m, t in n}
    assert [x[0] for x in n if x[0] in (1, 10)] == [1, 10] and abs(at['LEFT SQUARE']-120) < 5 and abs(at['RIGHT SQUARE']-244) < 5 and at['100 m from the start'] == 22 and '100 m' in at and '100 m to the finish' in at and 'TO_FINISH' in at, n
    assert [x[:2] for x in read_ini(ini(n))] == [(x[0], 0) for x in n] and sorted(x[0] for x in n if 21 <= x[0] <= 24) == [21, 22, 23, 23, 24]
    assert [x[2].split(' (')[0] for x in draft(road((80, 0), (30, 45), (8, 5), (30, 45), (150, 0)), pack) if 'LEFT' in x[2]] == ['LEFT K']*2   # two corners the same way
    n = draft(road((100, 0), (70, -180), (150, 0)), pack); assert any(x[0] == 11 for x in n) and any(x[2] == 'LONG' for x in n), n
    assert len(draft(road((300, 0)), pack)) == 6   # no corner: events and one distance
    lap = [(100, 0), (50, 180), (100, 0), (50, 180)]; r = road(*lap, *lap, (100, 0)); surf = lambda P: ['concrete' if 30 < x < 60 and y < 5 else 'asphalt' for x, y in P]; n = draft(r, pack, surf, [('BRIDGE', 27, 80., 2.)])
    c = [m for t, m, _ in n if t == 0]; assert len(c) == 4 and abs(c[2]-c[0]-300) < 2 and abs(c[3]-c[1]-300) < 2, c   # two laps on top of each other
    b = [m for t, m, _ in n if t == 27]; assert [round(x) for x in b] == [68, 368] and [round(m) for t, m, _ in n if t == 542] == [31, 331, 631], n
    own = check_pack({'corners': [[60, 'A', 100, 101], [90.5, 'B', 102, 103]]}); assert [x[0] for x in draft(road((120, 0), (24, 88), (100, 0), (60, -200), (150, 0)), own) if not 21 <= x[0] <= 24] == [102, 103]
    for x in ({}, {'corners': [[60, 'A', 21, 5]]}, {'corners': [[60, 'A', 1, 5], [50, 'B', 1, 5]]}, {'corners': [[60, 'A', 1]]}, {**PACK, 'other': 1}):
        try: check_pack(x)
        except SystemExit: continue
        raise SystemExit(f'accepted a wrong pack: {x}')
    print('self-test ok')

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('--pack'); p.add_argument('--place', nargs=3, action='append', default=[], metavar=('CALL', 'E', 'N')); p.add_argument('--out')
    for o in ('--print-pack', '--self-test'): p.add_argument(o, action='store_true')
    a = p.parse_args()
    if a.self_test: return self_test()
    if a.print_pack: return print('{\n'+',\n'.join(f' {json.dumps(k)}: {json.dumps(v)}' for k, v in PACK.items())+'\n}')
    try:
        with open(a.pack, encoding='utf-8-sig') if a.pack else open(os.devnull) as f: pack = check_pack(json.load(f) if a.pack else PACK)
    except (OSError, ValueError) as e: sys.exit(f'{a.pack}: {e}')
    from rbr_config import load
    cfg = load(); out = a.out or cfg.path('model/pacenotes_draft.ini'); places = []; surface = None
    if a.out and os.path.exists(out): sys.exit(f'{out} exists already: give a new name')
    for c, e, n in a.place:
        no = int(c) if c.isdigit() else {k.upper(): v for k, v in pack['places'].items()}.get(c.upper())
        if no is None or 21 <= no <= 24: sys.exit(f'--place {c}: not a number of a call and not in "places" of the pack ({", ".join(pack["places"]) or "none"})')
        try: places.append((c.upper(), no, float(e)-cfg.origin[0], float(n)-cfg.origin[1]))
        except ValueError: sys.exit(f'--place {c} {e} {n}: E and N must be numbers')
    try:
        with np.load(cfg.path('model/line.npz')) as z: line = {k: z[k] for k in ('P', 'd', 'start', 'finish', 'stop')}
    except (OSError, KeyError, ValueError) as e: sys.exit(f'model/line.npz: {e}. Run rbr_line.py first')
    if not os.path.isfile(cfg.path('model/classes.npz')): print('no model/classes.npz: no surface calls')
    elif pack['surfaces']:
        from rbr_classes import grid
        K = np.load(cfg.path('model/classes.npz'))['cls']; x0, y1, w, h, R = grid(cfg); name = {s['code']: k for k, s in cfg.surfaces.items()}
        if K.shape != (h, w): sys.exit('model/classes.npz does not match stage.json: run rbr_classes.py again')
        if m := pack['surfaces'].keys()-cfg.surfaces.keys(): print(f'WARNING the pack names surfaces that stage.json does not have: {", ".join(sorted(m))}')
        surface = lambda P: [name.get(int(c)) for c in K[np.clip(((y1-P[:, 1])*R).astype(int), 0, h-1), np.clip(((P[:, 0]-x0)*R).astype(int), 0, w-1)]]
    notes = draft(line, pack, surface, places)
    try:
        with open(out, 'xb' if a.out else 'wb') as f: f.write(ini(notes))
    except OSError as e: sys.exit(f'{out}: {e}')
    for n, m, t in notes: print(f'{m:9.2f} m  {n:5}  {t}')
    if not a.pack: print('WARNING built-in example numbers of one codriver pack: check them against the .ini files of your own pack')
    print(f'{len(notes)} notes, {sum(t.startswith(("LEFT ", "RIGHT ")) for _, _, t in notes)} corners: {out}. A draft: drive it and correct it')

if __name__ == '__main__': main()
