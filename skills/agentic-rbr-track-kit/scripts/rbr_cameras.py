"""Replay cameras along the whole driveline: trackside cameras that see the car, picked automatically, plus your own from a file.
Usage: Blender -b model/stage.blend --python-exit-code 1 --python scripts/rbr_cameras.py -- [--reach 100] [--shot 85] [--verge 1.0] [--off]
Run it after rbr_shadows.py: rbr_scene.py builds the scene from zero and drops the cameras. Saves stage.blend and model/cameras.csv.
Your own cameras: sources/route/cameras.csv with from_m,to_m,E,N,height,mm (metres of the driveline, height above the ground, mm empty = zoom by distance). They are used as they are; the script fills the rest.
How: places every 8 m on both sides, 4-45 m from the line, on ground that is no driven surface within --verge metres. For each one, rays every 2 m to the centre and the sides of the car, at .9 m and at the wheels.
Leaves and other pictures with transparent parts let a ray through by their share; fences count as solid. Then the cheapest row of shots of about --shot metres without a gap, from metre 0.
The numbers for distance, zoom and shot length are taste, accepted on one site. Look at some shots, and at the replay in the game. --off removes the cameras."""
import argparse, csv, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from rbr_config import load
from rbr_scene_lib import shader

STEP, CELL, NEAR, NAME = 2, 2, 4., 'replay_'   # m between line samples; samples per planning step; m from the line; prefix of our objects
PLACES = (4.3, 1.7), (5.5, 1.7), (7.5, 1.7), (9, 1.7), (11, 2.4), (13.5, 2.4), (16, 2.4), (20, 2.4), (24, 3.2), (30, 3.2), (37, 3.2), (45, 3.2)   # m from the line, m above the ground
ap = argparse.ArgumentParser(prog='rbr_cameras.py'); ap.add_argument('--reach', type=float, default=100.); ap.add_argument('--shot', type=float, default=85.); ap.add_argument('--verge', type=float, default=1.); ap.add_argument('--off', action='store_true')
a = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []); cfg = load(); sc = bpy.context.scene; t0 = time.time()
if not bpy.data.filepath or not bpy.data.objects.get('ground'): sys.exit('no object "ground": open model/stage.blend')
if a.reach < 20 or a.shot < 20 or a.verge < 0: sys.exit('--reach and --shot must be 20 or more, --verge not negative')
if other := [m.name for m in sc.timeline_markers if m.camera and not m.camera.name.startswith(NAME)]: sys.exit(f'the scene has its own replay cameras ({other[0]}): remove their markers first')
for m in [m for m in sc.timeline_markers if m.name.startswith(NAME)]: sc.timeline_markers.remove(m)
for o in [o for o in bpy.data.objects if o.name.startswith(NAME)]: c = o.data; bpy.data.objects.remove(o); bpy.data.cameras.remove(c)
if a.off: bpy.ops.wm.save_mainfile(); print('replay cameras removed'); sys.exit(0)
for f in ('model/line.npz', 'model/classes.npz'):
    if not os.path.isfile(cfg.path(f)): sys.exit(f'{f} not found')
ln = np.load(cfg.path('model/line.npz')); P, d = ln['P'].astype(float), ln['d']-ln['d'][0]; END = int(d[-1]); at = lambda s: np.stack([np.interp(s, d, P[:, k]) for k in range(3)], -1); A = at(np.arange(0, END+1, STEP, float)); N = len(A)
K = np.load(cfg.path('model/classes.npz'))['cls']; road = np.isin(K, [s['code'] for s in cfg.surfaces.values() if s['driven']]); R = cfg.raster_res; x0, _, _, y1 = cfg.local_bounds

# --- what stands in the way
pictures, masks = {}, [None]
def cover(m):   # number of the coverage picture of a material, 0 = solid
    if m is None: return 0
    if m not in pictures:
        s = shader(m); q = next((l.from_node for k in ('Texture 1', 'Texture') if s and k in s.inputs for l in s.inputs[k].links), None); im = next((n.image for n in q.node_tree.nodes if getattr(n, 'image', None)), None) if q and getattr(q, 'node_tree', None) else None; pictures[m] = 0
        if im and im.size[0] and im.channels == 4 and 'fence' not in im.name.lower():
            w, h = im.size; p = np.empty(w*h*4, 'f4'); im.pixels.foreach_get(p); p = p.reshape(h, w, 4)[..., 3]
            if p.min() < .5: n = max(1, w//64); p = p[:h//n*n, :w//n*n].reshape(h//n, n, w//n, n).mean((1, 3)); pictures[m] = len(masks); masks.append(sum(np.roll(p, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1))/9)
    return pictures[m]
V, F, U, M, n0, gr = [], [], [], [], 0, None
for it in bpy.context.evaluated_depsgraph_get().object_instances:
    o = it.object
    if o.type != 'MESH' or o.hide_render or o.data.rbr_mesh_settings.mesh_type in ('STATIC_SHAPE_COLLISION', 'FENCE'): continue
    me = o.data; me.calc_loop_triangles(); nv, nt = len(me.vertices), len(me.loop_triangles)
    if not nt: continue
    v, t, l, mi = np.empty(nv*3), np.empty(nt*3, 'i4'), np.empty(nt*3, 'i4'), np.empty(nt, 'i4'); me.vertices.foreach_get('co', v); T = me.loop_triangles; T.foreach_get('vertices', t); T.foreach_get('loops', l); T.foreach_get('material_index', mi)
    W = np.array(it.matrix_world); v = v.reshape(-1, 3)@W[:3, :3].T+W[:3, 3]; t = t.reshape(-1, 3); c = np.array([cover(m) for m in me.materials] or [0]); mi = c[mi.clip(0, len(c)-1)]; uv = np.zeros((nt, 3, 2), 'f4')
    if mi.any() and me.uv_layers: u = np.empty(len(me.loops)*2, 'f4'); me.uv_layers[0].uv.foreach_get('vector', u); uv = u.reshape(-1, 2)[l].reshape(nt, 3, 2)
    if o.name == 'ground': gr = BVHTree.FromPolygons(v.tolist(), t.tolist())
    V.append(v); F.append(t+n0); U.append(uv); M.append(mi); n0 += nv
if gr is None: sys.exit('the object "ground" is hidden or empty')
V, F, U, M = map(np.concatenate, (V, F, U, M)); B = BVHTree.FromPolygons(V.tolist(), F.tolist())


def ground(x, y): h = gr.ray_cast(Vector((x, y, 9000)), Vector((0, 0, -1)))[0]; return h.z if h else None


def clear(k, w, l):   # ray of length l from k in direction w; stops when less than .55 of the light is left
    light, s = 1., 0.
    for _ in range(40):
        p, _n, i, r = B.ray_cast(k+w*s, w, l-s)
        if p is None: return True
        if not M[i]: return False
        q0, q1, q2 = V[F[i]]; e1, e2, e3 = q1-q0, q2-q0, np.array(p)-q0; d1, d2, d3, d4, d5 = e1@e1, e1@e2, e2@e2, e3@e1, e3@e2; m = d1*d3-d2*d2
        if m > 1e-12: x, y = (d3*d4-d2*d5)/m, (d1*d5-d2*d4)/m; u = U[i][0]*(1-x-y)+U[i][1]*x+U[i][2]*y; C = masks[M[i]]; light *= 1-C[int(u[1] % 1*C.shape[0]) % C.shape[0], int(u[0] % 1*C.shape[1]) % C.shape[1]]
        s += r+.01
        if light < .55: return False
        if s >= l: return True
    return False


def seen(k, p):
    k = Vector(k); q = Vector((p[0]-k.x, p[1]-k.y, 0)); q.normalize(); side = Vector((-q.y, q.x, 0))*.8
    for s, h in ((0, .9), (0, .35), (1, .9), (-1, .9), (1, .35), (-1, .35)):
        w = Vector((p[0], p[1], p[2]+h))+side*s-k; l = w.length
        if l > 1.5 and not clear(k, w/l, l-.9): return False
    return True


disc = np.arange(-a.verge, a.verge+.01, 1/R); disc = np.array([(x, y) for x in disc for y in disc if x*x+y*y <= a.verge**2+1e-6])
def verge(x, y):
    r, c = np.floor((y1-y-disc[:, 1])*R).astype(int), np.floor((x-x0+disc[:, 0])*R).astype(int); return ((r >= 0) & (r < K.shape[0]) & (c >= 0) & (c < K.shape[1])).all() and not road[r, c].any()


# --- places: position, first and last sample of the line in reach, running count of samples where the car is hidden
pos, lo, hi, hid = [], [], [], []
for s in range(0, END, 8):
    p = at(float(s)); t = (at(min(s+1., d[-1]))-at(max(s-1., 0)))[:2]; t /= np.linalg.norm(t)+1e-9
    for side in (1, -1):
        for off, h in PLACES:
            x, y = p[:2]+np.array([-t[1], t[0]])*side*off
            if np.hypot(*(A[:, :2]-(x, y)).T).min() < NEAR or not verge(x, y): continue
            z = ground(x, y)
            if z is None: continue
            k = np.array((x, y, z+h)); v = Vector(k)
            if B.find_nearest(v, .45)[0] is not None or B.ray_cast(v, Vector((0, 0, 1)), 3)[0] is not None: continue   # inside something or under a roof
            near = np.flatnonzero(np.linalg.norm(A-k, axis=1) < a.reach)
            for g in np.split(near, np.flatnonzero(np.diff(near) > 1)+1):
                if len(g) < 8: continue
                no = np.array([not seen(k, A[i]) for i in g])
                if no.mean() > .8: continue
                pos.append(k); lo.append(g[0]); hi.append(g[-1]); q = np.zeros(N+1, 'i4'); q[g+1] = no; hid.append(q.cumsum())
if not pos: sys.exit('no free place for a camera beside the line: look at the surface classes and the walls near the line')
pos, lo, hi, hid = np.array(pos), np.array(lo), np.array(hi), np.array(hid); print(f'{len(pos)} possible views, {time.time()-t0:.0f} s')


def plan(s0, s1):
    """Cheapest row of shots from s0 to s1 (dynamic programming over the end of each shot)."""
    g = np.unique(np.r_[np.arange(s0/STEP, s1/STEP, CELL), s1/STEP].round().astype(int)); J = np.full(len(g), np.inf); J[0] = 0; S = [None]*len(g)
    for j, u in enumerate(g[:-1]):
        if not np.isfinite(J[j]): continue
        for q in range(j+1, len(g)):
            w = g[q]; n = (w-u)*STEP
            if n > 1.8*a.shot: break
            if n < 16 and q < len(g)-1: continue
            k = np.flatnonzero((lo <= u) & (hi >= w))
            if not len(k): break
            D = np.linalg.norm(pos[k][:, None]-A[u:w+1:4][None], axis=2); best = D.argmin(1)/max(1, D.shape[1]-1)   # the car passes the camera a little after the middle
            cost = 1+abs(n-a.shot)/70+max(0, 44-n)/8+abs(best-.6)*.8+np.maximum(0, D.max(1)-60)/40+np.maximum(0, D.min(1)-14)/12+1.5*(hid[k, w+1]-hid[k, u])
            if S[j]: cost = cost+3*(np.linalg.norm(pos[k]-pos[S[j][1]], axis=1) < 22)   # another place than the shot before
            x = cost.argmin()
            if J[j]+cost[x] < J[q]: J[q] = J[j]+cost[x]; S[q] = j, k[x]
    q, out = len(g)-1, []
    if S[q] is None: sys.exit(f'no camera reaches the line after {g[np.flatnonzero(np.isfinite(J))[-1]]*STEP} m: add one to sources/route/cameras.csv or raise --reach')
    while q: j, k = S[q]; out.append((g[j]*STEP, min(g[q]*STEP, END), pos[k], None, 'auto')); q = j
    return out[::-1]


shots, f = [], cfg.path('sources/route/cameras.csv')
if os.path.isfile(f):
    for i, q in enumerate(csv.DictReader(open(f, encoding='utf-8-sig')), 2):
        try: s0, s1, x, y, h = (float(q[k]) for k in ('from_m', 'to_m', 'E', 'N', 'height')); mm = float(q['mm']) if (q.get('mm') or '').strip() else None
        except (KeyError, TypeError, ValueError): sys.exit(f'sources/route/cameras.csv line {i}: need numbers in from_m,to_m,E,N,height, and mm or nothing')
        x, y = x-cfg.origin[0], y-cfg.origin[1]; z = ground(x, y)
        if z is None: sys.exit(f'sources/route/cameras.csv line {i}: no ground under this place')
        if not 0 <= s0 < s1: sys.exit(f'sources/route/cameras.csv line {i}: from_m must be smaller than to_m')
        shots.append((s0, min(s1, END), np.array((x, y, z+h)), mm, 'own'))
    shots.sort(key=lambda s: s[0])
    for u, w in zip(shots, shots[1:]):
        if w[0] < u[1]: sys.exit(f'sources/route/cameras.csv: shots overlap at {w[0]:g} m')
last, gaps = 0, []
for s in [*shots, (END, END)]:
    if s[0]-last >= STEP: gaps.append((last, s[0]))
    last = s[1]
for g in gaps: shots += plan(*g)
shots.sort(key=lambda s: s[0]); assert shots[0][0] == 0, shots[0]   # a first camera after metre 0 broke replays once

# --- into the scene
C = bpy.data.collections.get('Replay cameras') or bpy.data.collections.new('Replay cameras')
if C.name not in sc.collection.children: sc.collection.children.link(C)
sc.frame_start, sc.frame_end = 0, END; rows, hidden = [], 0
for i, (s0, s1, k, mm, kind) in enumerate(shots):
    n = f'{NAME}{i:02d}'; c = bpy.data.cameras.new(n); o = bpy.data.objects.new(n, c); C.objects.link(o); o.location = k; c.clip_start, c.clip_end = .1, 3000   # 1 m showed the underside of the ground from a low camera
    c.sensor_fit, c.sensor_height = 'VERTICAL', 20.25; c.lens = mm or 50   # the exporter reads the angle as vertical
    if not mm:
        for m in np.unique(np.r_[np.arange(s0, s1, 8), s1]): c.lens = float(np.clip(np.linalg.norm(at(float(m))-k)*2.4, 22, 135)); c.keyframe_insert('lens', frame=float(m))   # zoom keeps the car near a third of the picture
    c.rbr_camera_settings.look_at_car = True; c.rbr_camera_settings.shake = .12
    if not any(t.type == 'TRACK_TO' and t.target for t in o.constraints): sys.exit(f'{n}: the exporter did not link the camera to the car: is there a driveline in the scene?')
    sc.timeline_markers.new(n, frame=int(s0)).camera = o; no = sum(not seen(k, p) for p in A[int(s0//STEP):int(s1//STEP)+1]); hidden += no; rows.append((n, f'{s0:.0f}', f'{s1:.0f}', kind, *(f'{v:.1f}' for v in (k[0]+cfg.origin[0], k[1]+cfg.origin[1], k[2])), mm or 'zoom', no*STEP))
    if no*STEP >= 10: print(f'WARNING {n} at {s0:.0f}-{s1:.0f} m: car hidden for about {no*STEP} m')
with open(cfg.path('model/cameras.csv'), 'w', newline='', encoding='utf-8') as f: w = csv.writer(f); w.writerow(('name', 'from_m', 'to_m', 'kind', 'E', 'N', 'z', 'mm', 'hidden_m')); w.writerows(rows)
bpy.ops.wm.save_mainfile(); print(f'{len(shots)} replay cameras for {END} m, {sum(s[4] == "own" for s in shots)} own; car hidden {100*hidden/N:.1f}% of the way; {time.time()-t0:.0f} s')
