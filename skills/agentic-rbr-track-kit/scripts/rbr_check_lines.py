"""Checks painted road lines: asphalt below, 0.2-3.5 cm above the ground, at least 4 cm away from a kerb.
Usage: rbr_check_lines.py [--group NAME] [--prefix P ...] [--skip P ...] [--material M ...] [--on CLASS ...]     (after rbr_mesh.py and your script that makes the lines)
       rbr_check_lines.py --self-test              synthetic strips, no project needed
Input: model/mesh.npz and model/objects_<group>.npz, default group painted_lines (instances included). --prefix, --skip and --material choose objects and faces by the start of the name, for a group that holds other things too.
--on: surface classes a line may lie on, default asphalt.
Output: numbers on screen and the faulty objects with their place (E, N); exit code 1 when a point is wrong.
Method: 45 points in every face, corners almost included, each compared with the mesh triangle under it, not with the nearest vertex. Top and side faces of a kerb are never asphalt. The distance goes to the nearest kerb face in plan.
Limits from one site [one site]; flicker at less height is not tested in the game. Not seen: lines added only in Blender, and faults smaller than the space between the points (1/8 of a face)."""
import argparse, os, sys, numpy as np
from collections import Counter
from scipy.spatial import cKDTree
from rbr_check_mesh import height

LOW, HIGH, KERB = .002, .035, .04   # m
STEP = .01                          # m between the points along kerb edges
u = np.linspace(.01, .98, 9); W = np.array([(a, b, 1-a-b) for a in u for b in u if a+b < .995])   # places in a triangle, as weights of its corners

def load_lines(path, prefix=(), skip=(), material=()):
    """(name, triangles) of every chosen object and instance."""
    d = np.load(path); names, mats, T = [str(x) for x in d['names']], [str(x) for x in d['materials']], d['V'][d['F']].astype(float); protos = [str(x) for x in d['protos']] if 'protos' in d.files else []
    if material: k = np.array([m.startswith(tuple(material)) for m in mats], bool)[d['mat']]
    else: k = np.ones(len(T), bool)
    want = lambda n: (not prefix or n.startswith(tuple(prefix))) and not (skip and n.startswith(tuple(skip))); geo = {n: T[(d['obj'] == i) & k] for i, n in enumerate(names) if want(n)}
    out = [(n, t) for n, t in geo.items() if n not in protos and len(t)]
    for i, x, y, z, rot, s in (d['inst'] if protos and 'inst' in d.files else []):
        t = geo.get(protos[int(i)], ()); c, n = np.cos(rot), np.sin(rot)
        if len(t): out.append((protos[int(i)], t@np.array([[c, n, 0], [-n, c, 0], [0, 0, 1]])*s+(x, y, z)))
    return out

def check(lines, V, F, cls, kerb, allowed):
    """(points, object number, class or -1, height above the ground, distance to a kerb, {fault: mask})."""
    T = np.concatenate([t for _, t in lines]); ob = np.repeat(np.repeat(np.arange(len(lines)), [len(t) for _, t in lines]), len(W)); P = np.einsum('kj,njc->nkc', W, T).reshape(-1, 3)
    z, nr = height(V, F, P); dz = P[:, 2]-z; c = np.where(nr < 0, -1, cls[nr].astype(int)); k = V[F[kerb > 0]].astype(float); dist = np.full(len(P), np.inf)
    if len(k):
        a, b = k.reshape(-1, 3)[:, :2], np.roll(k, -1, 1).reshape(-1, 3)[:, :2]; e = np.stack([a, b], 1)
        near = cKDTree(P[:, :2]).query(e.mean(1), distance_upper_bound=np.hypot(*(e[:, 1]-e[:, 0]).T).max()/2+1)[0]; e = e[np.isfinite(near)]   # only edges that can matter
        if len(e): n = np.ceil(np.hypot(*(e[:, 1]-e[:, 0]).T)/STEP).astype(int)+1; i = np.repeat(np.arange(len(e)), n); t = (np.arange(len(i))-np.repeat(np.cumsum(n)-n, n))/np.maximum(n[i]-1, 1); dist = cKDTree(e[i, 0]+(e[i, 1]-e[i, 0])*t[:, None]).query(P[:, :2])[0]
    top = (nr >= 0) & (kerb[nr] > 0)
    return P, ob, c, dz, dist, {'not on '+'/'.join(allowed): ~np.isin(c, list(allowed.values())) | top, f'under {100*KERB:.0f} cm from a kerb': (dist < KERB) | top, f'height outside {100*LOW:.1f}-{100*HIGH:.1f} cm': ~((dz > LOW) & (dz < HIGH))}

def self_test():
    # flat ground: asphalt x 0-10, a kerb 0.1 m high as top strip x 10-10.3, grass x 10.3-20
    x, z = [0, 10, 10.001, 10.3, 20], [0, 0, .1, .1, .1]; V = np.array([(a, y, h) for a, h in zip(x, z) for y in (0, 40)], float); F = np.array([f for i in range(4) for f in ((2*i, 2*i+2, 2*i+3), (2*i, 2*i+3, 2*i+1))]); cls, kerb = np.array([1, 1, 1, 1, 1, 1, 0, 0], 'uint8'), np.array([0, 0, 1, 1, 2, 2, 0, 0], 'uint8')
    strip = lambda x0, x1, h, y=5: np.array([[(x0, y, h), (x1, y, h), (x1, y+4, h)], [(x0, y, h), (x1, y+4, h), (x0, y+4, h)]], float)
    bad = lambda *a: [n for n, m in check([('line', strip(*a))], V, F, cls, kerb, {'asphalt': 1})[5].items() if m.any()]; road, near, high = check([('a', strip(1, 1.1, .02))], V, F, cls, kerb, {'asphalt': 1})[5]
    assert bad(1, 1.12, .02) == [] and bad(9.8, 9.95, .02) == [], bad(9.8, 9.95, .02); assert bad(9.8, 9.98, .02) == [near]; assert bad(1, 1.1, .1) == [high] and bad(1, 1.1, .001) == [high] and bad(1, 1.1, -.02) == [high]
    assert bad(12, 12.1, .12) == [road]; assert set(bad(10.1, 10.2, .12)) == {road, near}; assert road in bad(-1, -.9, .02), 'outside the mesh'; print('self-test OK')

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--group', default='painted_lines'); ap.add_argument('--on', nargs='+', default=['asphalt']); ap.add_argument('--self-test', action='store_true')
    for o in ('--prefix', '--skip', '--material'): ap.add_argument(o, nargs='+', default=[])
    a = ap.parse_args()
    if a.self_test: self_test(); sys.exit(0)
    from rbr_config import load
    cfg = load(); p, m = cfg.path(f'model/objects_{a.group}.npz'), cfg.path('model/mesh.npz')
    for f, how in ((m, 'run rbr_mesh.py first'), (p, 'make the lines first, or name their file with --group')):
        if not os.path.isfile(f): sys.exit(f'{f} not found: {how}')
    if set(a.on)-set(cfg.surfaces): sys.exit(f'--on: no such class, use {", ".join(cfg.surfaces)}')
    lines, d = load_lines(p, a.prefix, a.skip, a.material), np.load(m)
    if not lines: sys.exit(f'{p}: no object fits the options')
    P, ob, c, dz, dist, faults = check(lines, *(d[k] for k in ('V', 'F', 'cls', 'kerb')), {n: cfg.surfaces[n]['code'] for n in a.on}); name = {s['code']: n for n, s in cfg.surfaces.items()}
    print(f'{len(lines)} objects, {len(P)} points, outside the mesh {(c < 0).sum()} | below:', ', '.join(f'{name.get(int(k), "nothing")} {n}' for k, n in Counter(c.tolist()).most_common(6)))
    if np.isfinite(dz).any(): print('above the ground [cm] p0/p1/p50/p99/p100:', *(100*np.nanpercentile(dz, [0, 1, 50, 99, 100])).round(1), '| nearest kerb [m]:', dist.min().round(3))
    for t, w in faults.items():
        by = Counter(ob[w].tolist()).most_common(); print(f'{t}: {w.sum()}')
        for i, n in by[:12]: q = P[w & (ob == i), :2].mean(0)+cfg.origin; print(f'   {lines[i][0]}: {n} points around E{q[0]:.1f} N{q[1]:.1f}')
        if len(by) > 12: print(f'   and {len(by)-12} more objects')
    if any(w.any() for w in faults.values()): sys.exit('some lines do not lie flat on the road')
    print('all lines OK')
