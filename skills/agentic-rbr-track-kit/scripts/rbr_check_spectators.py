"""Checks that no SPECTATOR shape sticks out in front of the barrier its people stand behind: a car sliding along the fence would end the stage there. Exit code 1 = found one.
Usage: Blender -b model/stage.blend --python-exit-code 1 --python scripts/rbr_check_spectators.py -- [--people PREFIX ...] [--tape PREFIX ...] [--lines sources/route/spectators.csv] [--zones NAME ...]
Barriers: METAL_BARRIER static shapes, edges of meshes whose name starts with --tape (default tape), and --lines (column points: "E N; E N", EPSG:2180 like the rest of the kit) for groups with no fence of their own.
--people: name prefixes of the people meshes (default people, spectator, person_). The person nearest to the middle of a shape tells which side of the barrier it belongs to; without such meshes the middle itself does.
--zones: collections or name prefixes of short-cut zones (default shortcut_zones, as in rbr_leak_check); they are meant to stand in the open and are left out.
A barrier across the road (more than 60 degrees from the line) has no road side and is skipped. Hard SPECTATOR shapes are an error too: they stop the car like a tree.
Self-test: Blender -b --factory-startup --python-exit-code 1 --python scripts/rbr_check_spectators.py -- --test"""
import argparse, collections, csv, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
SQUARE = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)], float)
nearest = lambda A, q: np.hypot(*(A-q).T).argmin()


def outline(c): return np.concatenate([a+(b-a)*np.arange(0, 1, .125)[:, None] for a, b in zip(c, np.roll(c, -1, 0))])
def segments(name, p): return [(name, (a+b)/2, (b-a)/l, l/2, 0.) for a, b in zip(p, p[1:]) for l in [np.hypot(*(b-a))] if l > .05]


def check(line, shapes, barriers, people):
    """line (n, 2); shapes [(name, corners in order (4, 2))]; barriers [(name, middle, direction, half length, half thickness)]; people (n, 2) vertices. Returns {barrier: [(shape, metres in front of it)]}."""
    bad = collections.defaultdict(list)
    if not barriers: return bad
    C, U = np.array([b[1] for b in barriers]), np.array([b[2] for b in barriers]); L, T = np.array([b[3] for b in barriers]), np.array([b[4] for b in barriers])
    N = np.c_[-U[:, 1], U[:, 0]]; x = np.array([line[nearest(line, c)] for c in C])-C; x /= np.maximum(np.hypot(*x.T), 1e-9)[:, None]; side = (N*x).sum(1); N *= np.sign(side)[:, None]   # N points to the road
    for name, corners in shapes:
        q = outline(corners); m = q.mean(0); c = m
        if len(people): d = np.hypot(*(people-m).T); i = np.argsort(d)[:24]; c = people[i].mean(0) if d[i[0]] < 3 else m
        for i in np.flatnonzero((abs(side) > .5) & (np.hypot(*(C-c).T) < L+4) & (abs(((c-C)*U).sum(1)) < L+.5) & (((c-C)*N).sum(1) < 0)):
            along = abs((q-C[i])@U[i]) < L[i]
            if along.any() and (out := ((q-C[i])@N[i])[along].max()-T[i]) > 1e-4: bad[barriers[i][0]].append((name, float(out)))
    return bad


def main(a):
    import bpy
    from mathutils import Vector
    from rbr_config import load
    cfg = load(); line = np.load(cfg.path('model/line.npz'))['P'][:, :2]; bpy.context.view_layer.update()
    physics = lambda s: s.collision_physics.physics
    static = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.data.rbr_mesh_settings.mesh_type == 'STATIC_SHAPE_COLLISION']; hard = [o.name for o in static if physics(o.data.rbr_mesh_settings) == 'SPECTATOR']; B = []; S = []
    for o in static:
        if physics(o.data.rbr_mesh_settings) != 'METAL_BARRIER': continue
        v = np.array([x.co[:2] for x in o.data.vertices]); lo, hi = v.min(0), v.max(0); M = np.array(o.matrix_world); k = int((hi-lo).argmax()); u = M[:2, k]; scale = np.hypot(*M[:2, :2])   # the longer side is the direction, whatever axis it is on
        B.append((o.name, M[:2, :2]@((lo+hi)/2)+M[:2, 3], u/scale[k], (hi-lo)[k]/2*scale[k], (hi-lo)[1-k]/2*scale[1-k]))
    for o in bpy.context.scene.objects:
        if o.type == 'EMPTY' and o.rbr_object_settings.soft_collision and physics(o.rbr_object_settings) == 'SPECTATOR' and not (o.name.startswith(tuple(a.zones)) or {c.name for c in o.users_collection} & set(a.zones)): S.append((o.name, np.array([(o.matrix_world@Vector((*(p*o.empty_display_size), 0)))[:2] for p in SQUARE])))
        if o.type == 'MESH' and o.name.startswith(tuple(a.tape)):
            p = np.array([(o.matrix_world@v.co)[:2] for v in o.data.vertices]); B += [x for e in o.data.edges for x in segments(o.name, p[list(e.vertices)])]
    if a.lines:
        for r in csv.DictReader(l for l in open(cfg.path(a.lines), encoding='utf-8') if l.strip() and l[0] != '#'): B += segments(f'line {next(iter(r.values()))}', np.array([[float(x) for x in p.split()] for p in r['points'].split(';')])-cfg.origin)
    K = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.name.startswith(tuple(a.people)) and len(o.data.vertices)]; people = np.concatenate([np.array([(o.matrix_world@v.co)[:2] for v in o.data.vertices]) for o in K]) if K else np.zeros((0, 2))
    if not S: print('no soft SPECTATOR shapes in the scene, nothing to check')
    bad = check(line, S, B, people)
    for name, r in sorted(bad.items()): print(f'ERROR {len(r)} shapes in front of {name}, up to {max(x for _, x in r):.2f} m:', ', '.join(n for n, _ in r[:6]))
    if hard: print(f'ERROR {len(hard)} hard SPECTATOR shapes, use soft_collision():', ', '.join(hard[:6]))
    n = len({s for r in bad.values() for s, _ in r}); print(f'{len(S)} spectator shapes, {len(B)} barrier pieces, {len(K)} people meshes: {n} shapes in front of a barrier')
    if S: print(f'nearest to the line: {min(np.hypot(*(line-p).T).min() for _, c in S for p in outline(c)):.2f} m')
    if n or hard: sys.exit(1)


def test():
    line = np.c_[np.arange(0., 100), np.zeros(100)]; fence = [('fence', np.array((50., 5.)), np.array((1., 0.)), 10., .05)]; box = lambda y0, y1: [('s', np.array([(49, y0), (51, y0), (51, y1), (49, y1)], float))]
    assert not check(line, box(5.1, 6), fence, np.zeros((0, 2))) and not check(line, box(2, 3), fence, np.zeros((0, 2)))   # behind the fence; wholly on the road side it does not belong to the fence
    r = check(line, box(4.5, 6), fence, np.zeros((0, 2))); assert abs(r['fence'][0][1]-.45) < 1e-6, r
    assert check(line, box(3, 6), fence, np.array([(50, 5.5)]*24, float)) and not check(line, box(3, 6), fence, np.zeros((0, 2)))   # the person decides the side
    across = [('gate', np.array((50., 5.)), np.array((0., 1.)), 10., .05)]; assert not check(line, box(4.5, 6), across, np.zeros((0, 2)))
    assert len(segments('t', np.array([(0, 0), (1, 0), (1, 0), (1, 2.)]))) == 2; print('rbr_check_spectators: self-test PASS')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(prog='rbr_check_spectators.py'); ap.add_argument('--people', nargs='*', default=['people', 'spectator', 'person_']); ap.add_argument('--tape', nargs='*', default=['tape']); ap.add_argument('--lines'); ap.add_argument('--zones', nargs='*', default=['shortcut_zones']); ap.add_argument('--test', action='store_true')
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []); test() if a.test else main(a)
