"""Moving effects from our own meshes and textures: feather flags that flap and flags waved by spectators. They use the sway of the exporter's Object Block; no game or foreign asset is copied.
Usage in tools/scene_extra.py:   import rbr_effects as X;   X.feather_flag('motodesk', [(x, y, z, rot)]);   X.hand_flag('poland', [(x, y, z, rot)]);
NOT TESTED IN GAME yet: amplitude and frequency are estimates. See references/effects.md. Textures: rbr_effect_textures.py."""
import numpy as np
import rbr_scene_lib as lib
import rbr_assets as A
from rbr_config import load
import os, shutil
import bpy

WIDTH, LOW, BEND, TOP = .75, .55, 2.9, 3.7   # feather flag in metres: cloth width, lowest cloth, where the pole starts to bend, tip (by eye)
AMPLITUDE, FREQUENCY = 1.6, 5.5   # at the free edge; in the exporter's preview one unit = 7.5 cm, and frequency is in radians per second


def _texture(name):
    to = load().path(f'model/textures/{name}.png'); os.makedirs(os.path.dirname(to), exist_ok=True)
    if not os.path.isfile(to):
        src = os.path.join(A.SRC, name+'.png')
        if not os.path.isfile(src): raise SystemExit(f'texture {name}: make {to} with rbr_effect_textures.py')
        shutil.copyfile(src, to)
    return lib.image(to)


def _material(key, tex, **k): return bpy.data.materials.get(key) or lib.material(key, _texture(tex), **k)


def pole_x(z): t = np.clip((np.asarray(z, float)-BEND)/(TOP-BEND), 0, 1); return WIDTH*(1-np.sqrt(np.maximum(1-t*t, 0)))   # quarter of an ellipse


def feather_flag(logo, places, amplitude=AMPLITUDE, frequency=FREQUENCY, collision=True, rows=18, cols=6, back=None):
    """Feather flags about 3.7 m high at places (x, y, z, rot); cloth from the pole towards local +X, print on both sides (mirrored at the back, like real ones).
    back: NAME of a second texture flag_NAME.png for the back, for a print that reads correctly from both sides. Same layout as the front (pole, seams and folds in the same place), only the print itself mirrored, because the back uses the same UV.
    The back is a second cloth with reversed triangles in the same place. Both cloths get a material of their own with backface culling, so only one of them is drawn and they do not flicker.
    The exporter's preview moves sway along world X only. So the cloth should lie along world Y (rot near +-90 degrees): there it flaps, along X it would only stretch. Farther than 45 degrees from that is an error.
    Every flag gets its own mesh, so that no two move together."""
    out = []; cloth = lambda key, tex: _material(key, 'flag_'+tex, type='OBJECT_BLOCK', block='BOTH', sway=True); pole = A.material(None, False); mats = [cloth('fx_flag_'+logo, logo), pole]
    if back:   # names of their own: the same logo may also hang somewhere as a two-sided flag
        mats = [cloth(f'fx_flag_{logo}_one_sided', logo), pole, cloth(f'fx_flag_{back}_one_sided', back)]; mats[0].use_backface_culling = mats[2].use_backface_culling = True
    for n, (x, y, z, rot) in enumerate(places):
        if abs(np.sin(rot)) < .7: raise SystemExit(f'feather_flag {logo} {n}: rot {np.degrees(rot):.0f} deg; the cloth must lie within 45 deg of world Y, or it stretches instead of flapping')
        v, u = np.meshgrid(np.linspace(0, 1, rows+1)**.8, np.linspace(0, 1, cols+1), indexing='ij'); h = LOW+v*(TOP-LOW); left = pole_x(h); X = left+u*(WIDTH-left); H = h+.22*u*(1-v)   # slanted lower edge
        V = np.stack([X, 0*X, H], -1).reshape(-1, 3); i = np.arange(rows*(cols+1)).reshape(rows, -1)[:, :-1].ravel(); a, b, c, d = i, i+1, i+cols+2, i+cols+1
        F = np.r_[np.c_[a, b, c], np.c_[a, c, d]]; F = F[np.linalg.norm(np.cross(V[F[:, 1]]-V[F[:, 0]], V[F[:, 2]]-V[F[:, 0]]), axis=1) > 1e-7]   # no empty triangles at the tip
        away = (X-left).ravel()/WIDTH; s = np.c_[amplitude*away**1.3, np.full(len(V), frequency*(1+.06*np.sin(7*n))), -4.5*away-1.3*V[:, 2]+2.1*n]; uv = np.c_[V[:, 0]/WIDTH, (V[:, 2]-LOW)/(TOP-LOW)][F]
        shade = np.repeat(np.full(len(F), .93*lib.MAX_WHITE)[:, None], 9, 1).reshape(-1, 3, 3); uv = uv*[.98, .996]+[.01, .002]
        mat = np.zeros(len(F), int)
        if back: V, F, s, mat = np.r_[V, V], np.r_[F, F[:, ::-1]+len(V)], np.r_[s, s], np.r_[mat, mat+2]; uv, shade = (np.r_[q, q[:, ::-1]] for q in (uv, shade))   # vertices of its own: Blender does not keep two faces on the same ones
        Z = np.r_[0, 1.5, BEND, np.linspace(BEND, TOP-.01, 7)[1:]]; p = A.tube([(pole_x(q)-.012, 0, q) for q in Z], .013, A.DARK, 5)+A.slab(-.2, .2, -.2, .2, -.03, .05, A.BLACK)
        W = np.array([f[0] for f in p], float).reshape(-1, 3); G = np.arange(len(W)).reshape(-1, 4)[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3); c = np.repeat([f[1] for f in p], 2, 0)*lib.RAMP(lib.normals(W, G))[:, None]   # pole and foot: same mesh, no sway
        me = lib.mesh(f'feather_flag_{logo}_{n}', np.r_[V, W], np.r_[F, G+len(V)], mats, np.r_[mat, np.ones(len(G), int)], np.r_[uv, np.zeros((len(G), 3, 2))+.5],
                      color=np.r_[shade, np.repeat(np.minimum(c, lib.MAX_WHITE)[:, None], 3, 1)], sway=np.r_[s, np.zeros((len(W), 3))]); out.append(lib.add_object(me.name, me, (x, y, z), rot, coll='effects'))
        if collision: lib.soft_collision(f'feather_flag_{logo}_{n}', x, y, z, .12, 2.)
    return out


def hand_flag(logo, places, amplitude=4., frequency=4.2, low=.95, length=1.75, size=(1.04, .65), rows=6, cols=10):
    """Flags on a stick in the hands of spectators, at places (x, y, z of the ground, rot); cloth from the stick towards local +X, so rot near +-90 degrees as for feather_flag. Texture flag_LOGO.png, 2:1, stretched to `size` (rbr_effect_textures.py bands).
    The hand is at the height `low` above z. For the raised hand of the person 'wave' see "Flags" in references/effects.md. The stick turns about the hand and its tip moves by `amplitude`; the cloth follows it and flaps later towards its free edge. No collision: a hand holds it."""
    out = []; mats = [_material('fx_hand_flag_'+logo, 'flag_'+logo, type='OBJECT_BLOCK', block='BOTH', sway=True)]; top = low+length; foot = low-.12   # the lower end of the stick does not move
    lean = lambda h: amplitude*np.clip((np.asarray(h, float)-foot)/(top-foot), 0, None)
    for n, (x, y, z, rot) in enumerate(places):
        if abs(np.sin(rot)) < .7: raise SystemExit(f'hand_flag {logo} {n}: rot {np.degrees(rot):.0f} deg; the cloth must lie within 45 deg of world Y, or it stretches instead of flapping')
        v, u = np.meshgrid(np.linspace(0, 1, rows+1), np.linspace(0, 1, cols+1), indexing='ij'); X = u*size[0]; H = top-size[1]+v*size[1]-.12*u**2   # the free end hangs a little
        V = np.stack([X, 0*X, H], -1).reshape(-1, 3); i = np.arange(rows*(cols+1)).reshape(rows, -1)[:, :-1].ravel(); F = np.r_[np.c_[i, i+1, i+cols+2], np.c_[i, i+cols+2, i+cols+1]]; away = u.ravel(); f = frequency*(1+.13*np.sin(7*n+1)); ph = 2.1*n
        S = np.c_[lean((top-size[1]+v*size[1]).ravel())*(1-.35*away), np.full(len(V), f), ph-2.6*away]   # u = 0 moves exactly with the stick
        W = np.array([q[0] for q in A.tube([(-.012, 0, h) for h in (foot, top+.03)], .012, A.DARK, 5)], float).reshape(-1, 3); G = np.arange(len(W)).reshape(-1, 4)[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)
        uv = np.r_[np.c_[away*.98+.01, v.ravel()*.98+.01][F], np.zeros((len(G), 3, 2))+.02]; col = np.r_[np.full((len(F), 3, 3), .93*lib.MAX_WHITE), np.repeat(np.minimum(np.array(A.DARK)[None]*lib.RAMP(lib.normals(W, G))[:, None], lib.MAX_WHITE)[:, None], 3, 1)]
        me = lib.mesh(f'hand_flag_{logo}_{n}', np.r_[V, W], np.r_[F, G+len(V)], mats, np.zeros(len(F)+len(G), int), uv, color=col, sway=np.r_[S, np.c_[lean(W[:, 2]), np.full(len(W), f), np.full(len(W), ph)]]); out.append(lib.add_object(me.name, me, (x, y, z), rot, coll='effects'))
    return out


def demo(lib_, ground):
    """Variants side by side on a rbr_demo.py stage, to compare them in the game: three sway amplitudes of both flags."""
    road = lambda x: 45*np.sin(x/95); at = lambda x, side: (x, road(x)+side, ground.z(x, road(x)+side))   # the road of rbr_demo.py
    for i, a in enumerate((.8, 1.6, 3.2)): feather_flag(('motodesk', 'frydrych_racing')[i % 2], [(*at(20+12*i, 9), np.pi/2)], amplitude=a)
    for i, a in enumerate((2., 4., 7.)): hand_flag('poland', [(*at(24+12*i, -9), np.pi/2)], amplitude=a)
