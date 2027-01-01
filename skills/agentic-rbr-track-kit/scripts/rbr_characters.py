"""Adds the game's own animated people (marshals, press, start and finish crew) and birds to a copy of a finished export. The exporter cannot do this. Blender is not needed.
Usage: rbr_characters.py IN OUT [--force]   IN and OUT are stage folders with one track-*_?.lbs (one tint set). IN is only read. --force replaces an earlier result in OUT
       rbr_characters.py --places           before the export: prints and checks the places, and where a table fits the start and finish crew
       rbr_characters.py --self-test        synthetic data, no project needed
Input: stage.json, model/line.npz, model/mesh.npz; sources/route/characters.csv if present; for the checks model/collision_objects.npz and spectators in
model/objects_*.npz (people, person, spectator or crowd in the group or object name).
characters.csv: E,N,kind in the project CRS; other columns are ignored, lines with # are comments. kind: marshal_stand, marshal_walk, media, start, finish, bird.
The start and finish crew are always added; a row only moves them. Without a row the start crew stands 2.2 m before the start line, 2.76 m left of the driven line [seen in the
game on one site], the finish crew 36 m before End of Stage [measured on one stage of the original game], 3.2 m right of the line [one site]. Put a finish row beside your own STOP boards.
The start crew works only on the left of the driving direction, the finish crew only on the right. All others stand 4.5 m or more from the driven line [one site] and
nobody in a collision box, a bush or a spectator. A person beside several laps gets one trigger for each lap.
bird: one row is one bird. It sits on the road, also on the driven line, and flies off when the car comes. A flock is 3 to 5 rows, 0.4 to 0.7 m apart [measured on one stage of the
original game]. A bird flies off once in a run, so only the first passing gets a trigger: on a later lap it is not there to fly off again [read from the script of the game].
Output: OUT, the whole export with a new .lbs (segments 15 and 14) and .dls (new tables at the end). Run it again after every export, and after rbr_pacenotes.py. Format: references/post-export.md.
Seen working in the game on one site: the start and the finish crew. Unverified in the game: all other people, the birds, and stages without replay cameras (the finish crew is then switched off
at the end of the line). The people come with the game; nothing is copied into the stage."""
import argparse, contextlib, csv, glob, io, os, pathlib, re, shutil, struct, sys, tempfile
import numpy as np
from scipy.spatial import cKDTree
from rbr_check_mesh import height_or_stop
from rbr_config import load

S = 'MAPS/GENERIC OBJECTS/SCRIPTS/'
# LOAD, RUN, yaw of the pattern, centre of the box from the position (x, height, z), half size: read from one stage of the original game; the box of media is a guess
PEOPLE = {'marshal_stand': ('LOAD_MARSHAL_STAND', 'RUN_SINGLESTATE_NOIDLE', 51, (-.32, .04, -.33), (.63, 1.76, .66)),
          'marshal_walk': ('LOAD_MARSHAL_WALK', 'RUN_CYCLETWOSTATE_NOIDLE', -115, (-.28, -.01, -1.34), (1.96, 1.77, 2.09)),
          'media': ('LOAD_MEDIA_STAND', 'RUN_SINGLESTATE_NOIDLE', 0, (0, 0, 0), (1.4, 1.8, 1.4)),
          'bird': ('LOAD_BIRD', 'RUN_THREESTATE', 0, (0, 0, 0), (.9, .3, .9)),   # box: typical for the birds of one stage of the original game
          'start1': ('LOAD_START_RACE01B', 'RUN_THREESTATE', 75, (-5.04, -.01, -3.48), (6.9, 1.92, 6.4)),
          'start2': ('LOAD_START_RACE01C', 'RUN_STARTRACE01C', 75, (-5.62, -.03, -3.44), (6.9, 1.92, 6.4)),
          'finish1': ('LOAD_END_RACE01B', 'RUN_END_RACE01B', -64, (-2.6, -.04, -5.47), (7.96, 1.79, 9.09)),
          'finish0': ('LOAD_END_RACE01A', 'RUN_END_RACE01A', -64, (-2.6, -.04, -5.47), (7.96, 1.79, 9.09))}
TURN = {'marshal_stand': (-72, 65), 'marshal_walk': (-50, 50), 'media': (-36, 40), 'bird': (0, 0), 'start1': (-92, None), 'start2': (-92, None), 'finish1': (None, 92), 'finish0': (None, 92)}   # degrees added to the driving direction for people on the left, on the right
NAMED = {'start1': ('start_animation1', 0xbb59), 'start2': ('start_animation2', 0xbb5a), 'finish1': ('end_animation1', 0xb067), 'finish0': ('end_animation0', 0xb069)}
KINDS = ('marshal_stand', 'marshal_walk', 'media', 'start', 'finish', 'bird')
LEAD, FINISH_ON = 114., 200.            # the animation starts this far before the person; the finish crew is on from this far before End of Stage
LEAD_BIRD, BIRD_STEP = 26., 3.7         # birds on the line of one add-on stage fly off 14 to 61 m before the bird, mostly 18 to 31 m [measured]; each bird of a flock up to 10 m earlier than that
START_BACK, START_LEFT, START2 = 2.2, 2.76, (.17, .60)   # start crew: before the line, left of the driven line; the second figure from the first: along, left
FINISH_BACK, FINISH_RIGHT = 36., 3.2
TABLE = {'start': (-1.342, .230, 2.37), 'finish': (1.16, .59, 180.)}   # table centre from the figure: along, left, turn to the left in degrees (measured on one stage of the original game)
CLEAR, CLEAR_CREW = 4.5, 2.             # least distance from the driven line; for the start and finish crew [guess]
CROWD = {'people', 'person', 'spectator', 'spectators', 'crowd'}

# --- file formats
def head(dls): t, = struct.unpack_from('<I', dls, 16); return t, list(struct.unpack_from('<12I', dls, t)), list(struct.unpack_from('<8I', dls, t+48))
def table(dls, fmt, p, n): return [struct.unpack_from(fmt, dls, p+struct.calcsize(fmt)*i) for i in range(n)]
def tables(dls):
    """ids (id, kind), on/off (index of the id, metres, 0 = on), triggers (index of the id, metres, .3), events (type, flags, metres)."""
    _, c, p = head(dls); return table(dls, '<2I', p[0], c[4]), table(dls, '<IfI', p[1], c[5]), table(dls, '<Iff', p[2], c[6]), table(dls, '<IIf', p[5], c[9])

def segments(lbs):
    o, r = 0, []
    while o < len(lbs):
        a = struct.unpack_from('<4I', lbs, o) if o+16 <= len(lbs) else (0,)*4
        if a[0] != 8 or o+16+a[3] > len(lbs): sys.exit(f'.lbs: unknown format at byte {o}')
        r.append((a, lbs[o+16:o+16+a[3]])); o += 16+a[3]
    return r

def read14(b):
    def s(o): e = b.index(0, o); return b[o:e].decode(), e+1
    n, = struct.unpack_from('<I', b); o, r = 4, []
    for _ in range(n):
        name, o = s(o); a = struct.unpack_from('<3I', b, o); lo, o = s(o+12); ru, o = s(o); r.append((name, a, lo, ru, struct.unpack_from('<15f', b, o))); o += 64
    if o != len(b): raise ValueError('segment 14 has another length')
    return r

def event(dls, k):
    m = [q[2] for q in tables(dls)[3] if q[0] == k]
    if len(m) != 1: sys.exit(f'.dls: {len(m)} events of type {k}, expected 1')
    return m[0]

def shift(trk, dls, line):
    """East and north offset of the export: "Centre stage" moves the whole stage. Stops when model/line.npz is not the line that was exported."""
    P = line['P']; h = struct.unpack_from('<5I', trk)
    if h[0] != 8 or h[3] != 4+32*h[4] or len(trk) < 20+32*h[4]: sys.exit('.trk: unknown format')
    Q = np.frombuffer(trk, '<f4', 8*h[4], 20).reshape(-1, 8).astype(float); Q = Q[Q[:, 6] <= line['d'][-1], :3]; m = Q[0]-P[0]   # without a straight tail added after the line
    off = cKDTree(P[:, :2]).query(Q[:, :2]-m[:2])[0].max()
    bad = [f'{n} {event(dls, k):.1f} m in the export, {float(line[n]):.1f} m in the line' for k, n in ((21, 'start'), (22, 'finish'), (24, 'stop')) if abs(event(dls, k)-float(line[n])) > 1]
    if abs(m[2]) > .3 or off > .5 or bad: sys.exit(f'model/line.npz is not the line of this export (height differs {m[2]:.2f} m, line up to {off:.2f} m away{"".join("; "+b for b in bad)}): export again')
    return float(m[0]), float(m[1])

# --- places
def at(P, d, m): i = min(max(int(np.searchsorted(d, m)), 1), len(P)-2); t = P[i+1, :2]-P[i-1, :2]; t = t/np.hypot(*t); return P[i, :2]+t*(m-d[i]), t, np.array((-t[1], t[0]))
def nearest(P, tree, p): od, i = tree.query(p); i = min(max(int(i), 1), len(P)-2); return od, i, P[i+1, :2]-P[i-1, :2]

def read_people(cfg):
    f = cfg.path('sources/route/characters.csv'); out = []
    if not os.path.isfile(f): print('sources/route/characters.csv not found: start and finish crew only, at the default places'); return out
    with open(f, encoding='utf-8-sig', newline='') as h: rows = list(csv.DictReader(x for x in h if x.strip() and not x.lstrip().startswith('#')))
    for i, r in enumerate(rows, 1):
        try: k, p = (r['kind'] or '').strip(), np.array((float(r['E']), float(r['N'])))-cfg.origin[:2]
        except (KeyError, TypeError, ValueError) as e: sys.exit(f'{f}, row {i}: needs E,N,kind with numbers in E and N ({type(e).__name__}: {e})')
        if k not in KINDS or not np.isfinite(p).all(): sys.exit(f'{f}, row {i}: kind {k!r}, use one of {", ".join(KINDS)}; E and N must be finite')
        out.append((k, p))
    for k in ('start', 'finish'):
        if sum(q[0] == k for q in out) > 1: sys.exit(f'{f}: more than one {k} row')
    return out

def crew(line, rows):
    """[(kind, xy)]: start and finish crew first, then the others in the order of the CSV; {table: (x, y, rotation in degrees)}."""
    P, d, own = line['P'], line['d'], dict(q for q in rows if q[0] in ('start', 'finish')); tree = cKDTree(P[:, :2]); tab = {}
    p, t, n = at(P, d, float(line['start'])-START_BACK); s = own.get('start', p+n*START_LEFT); m = float(line['stop'])-FINISH_BACK
    if 'finish' not in own and m <= float(line['finish']): sys.exit(f'the default finish crew ({FINISH_BACK:g} m before End of Stage) would stand before the finish: add a finish row to sources/route/characters.csv, beside your STOP boards')
    p, u, n = at(P, d, m); f = own.get('finish', p-n*FINISH_RIGHT)
    if 'start' in own: t = nearest(P, tree, s)[2]; t = t/np.hypot(*t)
    if 'finish' in own: u = nearest(P, tree, f)[2]; u = u/np.hypot(*u)
    for k, q, v in (('start', s, t), ('finish', f, u)): a, b, r = TABLE[k]; tab[k] = (*(q+v*a+np.array((-v[1], v[0]))*b), float(np.degrees(np.arctan2(v[1], v[0]))+r+180) % 360-180)
    return [('start1', s), ('start2', s+t*START2[0]+np.array((-t[1], t[0]))*START2[1]), ('finish1', f), ('finish0', f)]+[q for q in rows if q[0] not in own], tab

def spectators(files):
    """Points of the spectators in objects_*.npz: positions of copies, corners of other meshes."""
    crowd = lambda s: bool(set(re.split(r'[^a-z]+', str(s).lower())) & CROWD); out = []
    for f in files:
        o = np.load(f); g = crowd(pathlib.Path(f).stem[8:])
        if 'inst' in o.files and len(o['inst']): I = o['inst']; w = np.array([g or crowd(x) for x in o['protos']], bool); out.append(I[w[I[:, 0].astype(int)], 1:3])
        elif 'V' in o.files and 'names' in o.files and len(o['F']): w = np.array([g or crowd(x) for x in o['names']], bool); out.append(o['V'][np.unique(o['F'][w[o['obj']]]), :2])
    return np.concatenate(out).astype(float) if out else np.empty((0, 2))

def places(line, L, z, origin, col=None, W=()):
    """[(kind, xy, z, yaw, metres of every lap that passes, on the left)]. Prints a list; stops when somebody stands wrong."""
    P, d = line['P'], line['d']; tree = cKDTree(P[:, :2]); out, bad = [], []; W = np.asarray(W, float).reshape(-1, 2)
    bx = col['boxes'] if col is not None else np.empty((0, 8)); so = np.concatenate([col[k][:, [0, 1, 3]] for k in ('soft', 'bushes')]) if col is not None else np.empty((0, 3))   # x, y, radius or half side
    for j, ((r, p), h) in enumerate(zip(L, z)):
        od, i, t = nearest(P, tree, p); q = p-P[i, :2]; left = bool(t[0]*q[1]-t[1]*q[0] > 0); k = TURN[r][0 if left else 1]; why = []
        m = np.hypot(*(P[:, :2]-p).T); near = np.flatnonzero(m < od+12); mm = [float(d[g[m[g].argmin()]]) for g in np.split(near, np.flatnonzero(np.diff(d[near]) > 40)+1)]
        if r == 'bird': k, mm = j*137.5 % 360, mm[:1]   # every bird looks another way; RUN_THREESTATE plays once
        c = p-bx[:, :2]; co, si = np.cos(bx[:, 6]), np.sin(bx[:, 6]); lim = 0 if r == 'bird' else CLEAR if r in KINDS else CLEAR_CREW; man = np.hypot(*(W-p).T).min() if len(W) else np.inf
        if k is None: why.append(f'must stand on the {"right" if left else "left"} of the driving direction')
        if od < lim: why.append(f'closer than {lim:g} m to the driven line')
        if ((abs(c[:, 0]*co+c[:, 1]*si) < bx[:, 3]/2+.3) & (abs(-c[:, 0]*si+c[:, 1]*co) < bx[:, 4]/2+.3)).any(): why.append('in a collision box')
        if (np.hypot(*(so[:, :2]-p).T) < np.maximum(so[:, 2], .5)).any(): why.append('in a bush or soft object')
        if man < .7: why.append('in a spectator')
        print(f'{r:13} E {p[0]+origin[0]:.1f} N {p[1]+origin[1]:.1f}  {od:4.1f} m {"left" if left else "right"} of the line, passed at m {[round(x) for x in mm]}'+(f'  WRONG: {", ".join(why)}' if why else ''))
        bad += why; out.append((r, p, float(h), float(np.degrees(np.arctan2(*t))+(k or 0)+180) % 360-180, mm, left))
    if bad: sys.exit('nothing written: move the people marked WRONG in sources/route/characters.csv')
    return out

def project(cfg):
    try: line, mesh = dict(np.load(cfg.path('model/line.npz'))), np.load(cfg.path('model/mesh.npz'))
    except FileNotFoundError as e: sys.exit(f'{e.filename} not found: run rbr_mesh.py and rbr_line.py first')
    L, tab = crew(line, read_people(cfg)); f = cfg.path('model/collision_objects.npz'); col = np.load(f) if os.path.isfile(f) else None; W = spectators(sorted(glob.glob(glob.escape(cfg.path('model'))+'/objects_*.npz')))
    if col is None: print('model/collision_objects.npz not found: NOT checked against collision boxes (run rbr_collision_objects.py)')
    if not len(W): print('no spectators in model/objects_*.npz: NOT checked against spectators; those from tools/scene_extra.py are not seen here')
    return line, places(line, L, height_or_stop(mesh['V'], mesh['F'], np.array([p for _, p in L]), 'characters'), cfg.origin, col, W), tab

# --- writing
def add(lbs, dls, people, move, last):
    """New .lbs and .dls. move = shift(...); last = metres where the finish crew is switched off when the stage has no replay cameras."""
    sg = segments(lbs); kinds = [a[2] for a, _ in sg]; ids0, on0, tr0, _ = tables(dls); end = event(dls, 24)
    if {14, 15} & set(kinds) or tr0: sys.exit('this export already has animated characters: use a clean export')
    if 18 not in kinds: sys.exit('.lbs has no segment 18: not a finished export')
    G, O, ids, onoff, trig, nid = [('start_race', 0xbb57), ('end_race', 0xb062)], [], [], [], [], 0xc036; off = on0[-1][1] if on0 else last
    for j, (r, p, z, yaw, mm, left) in enumerate(people):
        lo, ru, y0, c, h = PEOPLE[r]; a = np.radians(yaw-y0); co, si = np.cos(a), np.sin(a); x, y = p[0]+move[0], p[1]+move[1]; name, i = NAMED.get(r, ('bird' if r == 'bird' else 'Untitled', None))
        if i is None:
            i = nid+1; nid += 2
            if r.startswith('marshal'): G.append(('marshal_left_flat' if left else 'marshal_Right_Flat', i-1))
        v = (x, z, y, 0, yaw, 0, 1, 1, 1, x+c[0]*co+c[2]*si, z+c[1], y-c[0]*si+c[2]*co, abs(co)*h[0]+abs(si)*h[2], h[1], abs(si)*h[0]+abs(co)*h[2])
        O.append(name.encode()+b'\0'+struct.pack('<3I', i, 0, 0)+f'{S}{lo}.LUA'.encode()+b'\0'+f'{S}{ru}.LUA'.encode()+b'\0'+struct.pack('<15fI', *v, 0xffffffff)); ids.append((i, 0))
        if r.startswith('finish'): onoff += [(j, max(end-FINISH_ON, 1.), 0), (j, off, 1)]
        elif not r.startswith('start'): trig += [(j, max(m-(LEAD_BIRD+j*BIRD_STEP % 10 if r == 'bird' else LEAD), 1.), .3) for m in mm]
    I = ids+ids0
    if len({a for a, _ in I}) < len(I): sys.exit('.dls: an id of a character is already in use')
    s15 = struct.pack('<I', len(G))+b''.join(n.encode()+b'\0'+struct.pack('<3I', i, 0, 0) for n, i in G); s14 = struct.pack('<I', len(O))+b''.join(O)
    k = kinds.index(18); sg[k:k] = [((8, 2, 15, len(s15)), s15), ((8, 2, 14, len(s14)), s14)]
    on = sorted([(a+len(ids), m, w) for a, m, w in on0]+onoff, key=lambda q: q[1]); t, c, p = head(dls); b = bytearray(dls+b'\0'*(-len(dls) % 4))   # the old tables stay in the file, unused
    for ip, ic, fmt, tb in ((0, 4, '<2I', I), (1, 5, '<IfI', on), (2, 6, '<Iff', sorted(trig, key=lambda q: q[1]))): p[ip], c[ic] = len(b), len(tb); b += b''.join(struct.pack(fmt, *q) for q in tb)
    struct.pack_into('<12I8I', b, t, *c, *p); return b''.join(struct.pack('<4I', *a)+x for a, x in sg), bytes(b)

def verify(lbs, dls, lbs2, dls2, people, move):
    """Compares the written files with the old ones and with the list of people. Raises ValueError."""
    def need(ok, what):
        if not ok: raise ValueError(what)
    s2 = segments(lbs2); need([q for q in s2 if q[0][2] not in (14, 15)] == segments(lbs), 'another segment of the .lbs changed'); need([a[2] for a, _ in s2 if a[2] in (14, 15)] == [15, 14], 'segments 15 and 14')
    ob = read14(next(q for a, q in s2 if a[2] == 14)); (i0, o0, _, e0), (i2, o2, t2, e2) = tables(dls), tables(dls2); n = len(people)
    need(len(ob) == n and [q[1][0] for q in ob] == [i for i, _ in i2[:n]] and all(k == 0 for _, k in i2[:n]) and i2[n:] == i0, 'ids'); need(e2 == e0, 'events and pacenotes changed')
    need(sorted((i2[a], m, w) for a, m, w in o2 if a >= n) == sorted((i0[a], m, w) for a, m, w in o0), 'on/off entries of the cameras changed')
    need(sorted(a for a, *_ in t2) == sorted(j for j, q in enumerate(people) if q[0] in KINDS for _ in q[4]), 'triggers')
    for q, (r, xy, z, *_) in zip(ob, people): need(np.allclose(np.array(q[4][:3])-(move[0], 0, move[1]), (xy[0], z, xy[1]), atol=.01) and q[2] == f'{S}{PEOPLE[r][0]}.LUA', f'place of {r}')
    return f'{len(ob)} people, {len(t2)} triggers, on/off entries {len(o0)} -> {len(o2)}, offset {move[0]:.2f} {move[1]:.2f}, segments {[a[2] for a, _ in s2]}'

def files(folder):
    t = list(pathlib.Path(folder).glob('track-*_[MNEO].trk')) if os.path.isdir(folder) else []
    if len(t) != 1: sys.exit(f'{folder}: needs exactly one track-*.trk (one tint set)')
    f = {x: t[0].with_suffix('.'+x) for x in ('lbs', 'dls', 'trk')}; gone = [q.name for q in f.values() if not q.is_file()]
    if gone: sys.exit(f'{folder}: {", ".join(gone)} not found')
    return f

def write(src, out, people, line, force=False):
    """Builds and checks the copy beside OUT, then renames it. OUT is never half done."""
    src, out = pathlib.Path(src).resolve(), pathlib.Path(out).resolve(); f = files(src); lbs, dls, trk = (f[x].read_bytes() for x in ('lbs', 'dls', 'trk'))
    if src == out or src in out.parents or out in src.parents: sys.exit('OUT must be another folder, not inside IN or around it')
    if out.exists():
        if not force: sys.exit(f'{out} exists: choose another folder, or --force to replace an earlier result')
        if 14 not in [a[2] for a, _ in segments(files(out)['lbs'].read_bytes())]: sys.exit(f'{out} is not an earlier result of this script: not replaced')
    move = shift(trk, dls, line); new = add(lbs, dls, people, move, float(line['d'][-1])); out.parent.mkdir(parents=True, exist_ok=True); tmp = pathlib.Path(tempfile.mkdtemp(prefix='.characters-', dir=out.parent))
    try:
        c = tmp/'new'; shutil.copytree(src, c); g = files(c); g['lbs'].write_bytes(new[0]); g['dls'].write_bytes(new[1])
        try: text = verify(lbs, dls, g['lbs'].read_bytes(), g['dls'].read_bytes(), people, move)
        except (ValueError, struct.error) as e: sys.exit(f'check after writing failed, OUT not changed: {e}')
        old = out.exists()
        if old: out.rename(tmp/'old')
        try: c.rename(out)
        except BaseException:
            if old: (tmp/'old').rename(out)
            raise
    finally: shutil.rmtree(tmp, ignore_errors=True)
    print(f'{out}: {text}'); return move

def self_test():
    def stop(text, f, *a, **k):
        try: f(*a, **k)
        except SystemExit as e: assert text in str(e), e
        else: raise AssertionError(f'did not stop: {text}')
    d = np.arange(0, 1200.5, .5); a = d/600*2*np.pi; r = 600/2/np.pi; P = np.c_[r*np.sin(a), r*(1-np.cos(a)), np.full(len(d), 100.)]   # two laps of a circle, to the left
    line = dict(P=P, d=d, start=np.array(10.), finish=np.array(1050.), stop=np.array(1150.)); org = (5000., 7000.)
    L, tab = crew(line, [('marshal_stand', np.array((0., 2*r+6))), ('media', np.array((r-8, r)))]); z = [100.]*len(L); W = places(line, L, z, org)
    assert [len(w[4]) for w in W[4:]] == [2, 2] and np.allclose(W[4][4], (300, 900), atol=1) and [w[5] for w in W] == [True, True, False, False, False, True]
    assert abs(np.hypot(*(np.array(tab['start'][:2])-L[0][1]))-np.hypot(1.342, .23)) < 1e-6
    box = lambda x, y, q: dict(boxes=np.array([(x, y, 99, 4, 1, 3, q, 0.)]), soft=np.empty((0, 5)), bushes=np.empty((0, 5)))
    stop('WRONG', places, line, L, z, org, box(1.5, 2*r+6, 0.)); places(line, L, z, org, box(1.5, 2*r+6, np.pi/2)); stop('WRONG', places, line, L, z, org, None, [(.3, 2*r+6)])
    stop('WRONG', places, line, [('marshal_stand', np.array((0., 2*r+3)))], z, org); stop('WRONG', places, line, [('start1', np.array((0., 2*r+6)))], z, org); stop('before the finish', crew, {**line, 'finish': np.array(1120.)}, [])
    stop('WRONG', places, line, L, z, org, {**box(500, 500, 0.), 'bushes': np.array([(1.2, 2*r+6, 100, 1.5, 1)])})
    birds = [('bird', np.array((.5*i, 2*r+.3*i))) for i in range(3)]; B = places(line, L+birds, [100.]*9, org)[6:]; assert [len(b[4]) for b in B] == [1]*3 and len({round(b[3]) for b in B}) == 3   # on the line, two laps, one trigger
    own, tab = crew(line, [('finish', np.array((r+4, r))), ('start', np.array((r-3, r)))]); places(line, own, z[:4], org); assert np.allclose(own[2][1], (r+4, r)) and np.allclose(own[3][1], own[2][1])   # the car drives north there
    assert np.allclose(own[1][1]-own[0][1], (-.60, .17), atol=.01) and np.allclose(tab['finish'], (r+4-.59, r+1.16, -90), atol=.5) and np.allclose(tab['start'], (r-3-.23, r-1.342, 92.37), atol=.5)
    stop('WRONG', places, line, crew(line, [('finish', np.array((r-4, r)))])[0], z[:4], org)
    seg = lambda *k: b''.join(struct.pack('<4I', 8, 1, i, 5)+bytes([i]*5) for i in k)
    def dls(cam):
        ids, on, ev = [(700, 13), (701, 13)][:2*cam], [(0, 0., 0), (0, 500., 1), (1, 500., 0), (1, 1190., 1)][:4*cam], [(21, 0, 10.), (3, 1, 90.), (22, 0, 1050.), (24, 0, 1150.)]
        c, p, b = [0]*12, [0]*8, b''; c[4], c[5], c[9] = len(ids), len(on), len(ev)
        for i, fmt, q in ((0, '<2I', ids), (1, '<IfI', on), (2, '<Iff', []), (5, '<IIf', ev)): p[i] = 100+len(b); b += b''.join(struct.pack(fmt, *x) for x in q)
        return struct.pack('<5I', 0, 0, 0, 0, 20)+struct.pack('<20I', *c, *p)+b
    Q = np.zeros((153, 8), '<f4'); Q[:, :3] = P[np.linspace(0, len(P)-1, 153).round().astype(int)]+(-350, 20, 0); Q[:, 6] = np.linspace(0, 1200, 153); Q[-1, 0] += 25; Q[-1, 6] = 1225; trk = struct.pack('<5I', 8, 3, 20, 4900, 153)+Q.tobytes()
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t); src = t/'in'; src.mkdir()
        for cam, T in ((1, 'O'), (0, 'N')):   # T = tint set
            for x in src.glob('track-*'): x.unlink()
            old = {'lbs': seg(11, 3, 6, 18), 'dls': dls(cam), 'trk': trk}
            for k, v in old.items(): (src/f'track-1_{T}.{k}').write_bytes(v)
            (src/'other.ini').write_text('x'); out = t/f'out{cam}'; m = write(src, out, W, line); assert np.allclose(m, (-350, 20), atol=.01) and (out/'other.ini').read_text() == 'x' and {k: (src/f'track-1_{T}.{k}').read_bytes() for k in old} == old
            i, o, tr, _ = tables((out/f'track-1_{T}.dls').read_bytes()); assert [x[1] for x in o if x[2] == 1 and x[0] in (2, 3)] == [1190. if cam else 1200.]*2 and [round(x[1]) for x in tr if x[0] == 4] == [186, 786] and o == sorted(o, key=lambda x: x[1])
        lb = (out/f'track-1_{T}.lbs').read_bytes(); assert [a[2] for a, _ in segments(lb)] == [11, 3, 6, 15, 14, 18]
        new = add(old['lbs'], old['dls'], W+B, m, 1200.); verify(old['lbs'], old['dls'], *new, W+B, m); q = read14(next(x for a, x in segments(new[0]) if a[2] == 14))[6:]; i, _, tr, _ = tables(new[1])
        assert [(x[0], x[2][-13:]) for x in q] == [('bird', 'LOAD_BIRD.LUA')]*3 and all(260 <= x[1] <= 276 for x in tr if x[0] > 5) and sum(x[0] > 5 for x in tr) == 3
        new = add(old['lbs'], old['dls'], W, m, 1200.)
        try: verify(old['lbs'], old['dls'], new[0][:20]+b'!'+new[0][21:], new[1], W, m); raise AssertionError('a changed segment was not seen')
        except ValueError: pass
        stop('exists', write, src, out, W, line); write(src, out, W, line, True); stop('another folder', write, src, src/'x', W, line); stop('already has', write, out, t/'z', W, line); assert not (t/'z').exists()
        shutil.copytree(src, t/'user'); stop('not an earlier result', write, src, t/'user', W, line, True); stop('not the line', write, src, t/'z', W, {**line, 'stop': np.array(1140.)}); stop('not the line', write, src, t/'z', W, {**line, 'P': P*(1, 1.05, 1)})
        assert sorted(x.name for x in t.iterdir()) == ['in', 'out0', 'out1', 'user'], 'temporary folders left'
        (t/'sources/route').mkdir(parents=True); f = t/'sources/route/characters.csv'; cfg = argparse.Namespace(path=lambda q: str(t/q), origin=org)
        f.write_text('# note\nE,N,kind,who\n5010,7020,finish,a\n# x\n5001,7002,media,b\n'); q = read_people(cfg); assert [(k, p.tolist()) for k, p in q] == [('finish', [10, 20]), ('media', [1, 2])]
        for text, row in (('more than one', '1,2,finish\n1,2,finish'), ('use one of', '1,2,judge'), ('row 1', '1,x,media'), ('row 1', '1,2')): f.write_text('E,N,kind\n'+row+'\n'); stop(text, read_people, cfg)
        f = t/'objects_a.npz'; np.savez(f, V=np.array([(1., 2, 0), (1, 3, 0), (2, 2, 0), (9, 9, 0), (9, 8, 0), (8, 9, 0)]), F=np.arange(6).reshape(2, 3), obj=[0, 1], names=['spectator_1', 'house']); assert len(spectators([f])) == 3
        f = t/'objects_people.npz'; np.savez(f, V=np.zeros((3, 3)), F=[[0, 1, 2]], obj=[0], names=['a'], protos=['a'], inst=[(0, 4., 5, 0, 0, 1)]); assert spectators([f]).tolist() == [[4, 5]]

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('src', nargs='?', metavar='IN'); ap.add_argument('out', nargs='?', metavar='OUT')
    for o in ('--force', '--places', '--self-test'): ap.add_argument(o, action='store_true')
    a = ap.parse_args()
    if a.self_test:
        with contextlib.redirect_stdout(io.StringIO()): self_test()
        print('self-test OK'); return
    if not a.places and not a.out: ap.error('give IN and OUT, or --places')
    cfg = load(); line, people, tab = project(cfg)
    for k, (x, y, r) in tab.items(): print(f'table for the {k} crew: centre E {x+cfg.origin[0]:.2f} N {y+cfg.origin[1]:.2f}, long side turned {r:.1f} degrees from east, counter-clockwise')
    if not a.places: write(a.src, a.out, people, line, a.force)

if __name__ == '__main__': main()
