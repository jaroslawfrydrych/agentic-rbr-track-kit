"""Damp, wet and worn pictures made from the dry ones, for a stage that also has rain. Optional: without it the stage stays dry.
Usage: rbr_conditions.py [--states damp,wet] [--gloss NAME...] [--mud NAME...] [--force] | --off | --self-test   (Python, after rbr_textures.py and rbr_grip.py)
  model/textures/NAME.png -> model/textures/{dry,damp,wet}_{new,normal,worn}/NAME.png, and model/conditions.json, which switches the states on in rbr_scene.py.
  Ground textures (names of surface classes) get three ages, all others only new. NAME is a file name without .png; a name ending in * matches the beginning.
  --states: damp, wet or both. --gloss: lacquer and print, darkened half as much (default: the pictures of the bundled objects). --mud: ground with a ragged edge that collects mud when worn.
  --force: make all pictures again; else only those older than their dry picture. --off: back to dry only, the pictures stay.
Run it again after every change of a texture: rbr_scene.py stops when a picture is missing or older than its dry one. Objects from rbr_assets.py copy their picture during the first scene build: build, run this, build again.
Darkening: hard ground x .76 damp and x .45 wet with the grain kept, the numbers of an official sample [measured]; soft ground and objects lose a constant instead [one site]. Wear is 3 units per age, mud is assumed. Not compared with the game.
Three states with three ages make the package several times larger."""
import argparse, glob, json, os, sys

TYPES, AGES = ('dry', 'damp', 'wet'), ('new', 'normal', 'worn')
SOFT = 'GRASS', 'GRAVEL', 'DIRT', 'MUD', 'SAND', 'SNOW', 'ICE'   # beginnings of physical materials that do not darken like stone


def variant(folder, name, t, age): return os.path.join(folder, f'{t}_{age}', name+'.png')


def wanted(states, ground): return [(t, a) for t in TYPES if t in ('dry', *states) for a in (AGES if ground else AGES[:1]) if (t, a) != ('dry', 'new')]


def match(name, patterns): return any(name.startswith(p[:-1]) if p.endswith('*') else name == p for p in patterns)


# --- inside Blender
def apply(folder, flag):
    """Sets the pictures of every texture node tree in the open scene. rbr_scene.py calls it last, only when model/conditions.json exists."""
    import bpy
    from bl_ext.rbr.rbr_track_exporter.shaders.texture import all_rbr_texture_node_trees, link_context_active_texture
    states = json.load(open(flag, encoding='utf-8'))['states']; r = bpy.context.scene.rbr_scene_settings; r.surface_type_damp, r.surface_type_wet = 'damp' in states, 'wet' in states; bad, same, folder = [], set(), os.path.realpath(folder)
    for nt in all_rbr_texture_node_trees():
        i, dry = nt.nodes['internal'], nt.nodes['dry/new'].image
        if not dry: continue
        path = os.path.realpath(bpy.path.abspath(dry.filepath)) if dry.filepath else ''; ours = os.path.dirname(path) == folder
        for t, age in wanted(states, i.is_road_surface):
            node = nt.nodes[f'{t}/{age}']
            if ours:
                p = variant(folder, os.path.splitext(os.path.basename(path))[0], t, age)
                if not os.path.isfile(p) or os.path.getmtime(p) < os.path.getmtime(path): bad.append(os.path.relpath(p, folder))
                else: node.image = bpy.data.images.load(p, check_existing=True)
            elif not node.image: node.image = dry; same.add(dry.name)   # plain colour or a picture from outside model/textures
        i.auto_wetness.set_all(True); i.auto_wetness.sync(); link_context_active_texture(bpy.context, nt)
    if bad: sys.exit(f'{len(bad)} pictures for damp, wet or wear are missing or older than the dry one, first {sorted(set(bad))[0]}: run rbr_conditions.py, then build the scene again')
    print('surface states: dry,', ', '.join(states)+(f'; same picture in all states: {", ".join(sorted(same))}' if same else ''))


# --- pictures
def shade(rgb, mean, t, hard, gloss):
    import numpy as np
    if t == 'dry': return rgb
    w = t == 'wet'
    if hard: return mean*(.45 if w else .76)+(rgb-mean)*.85   # moves the mean, keeps the grain
    return rgb-np.minimum((10 if gloss else 20)*(1+w), mean.mean()*(.45 if w else .25))


def draw(rgba, t, age, hard=False, gloss=False, mud=False):
    """RGBA float picture -> uint8. Alpha stays; the mean is taken from visible pixels."""
    import numpy as np
    rgb, a = rgba[..., :3], rgba[..., 3:]; seen = a[..., 0] > 127 if (a > 127).any() else np.ones(a.shape[:2], bool); mean = rgb[seen].mean(0); k = AGES.index(age); q = shade(rgb, mean, t, hard, gloss)-3*k
    if mud and k:   # the darkest .35 per age collects mud first
        g = rgb.mean(-1); rank = np.interp(g, np.sort(g[seen]), np.linspace(0, 1, seen.sum())); m = (np.clip((.35*k-rank)/.15+.5, 0, 1)*.7)[..., None]
        brown = shade(np.broadcast_to(np.float32([112, 98, 80]), rgb.shape), np.float32([112, 98, 80]), t, False, False); q = q*(1-m)+brown*m
    return np.concatenate([q, a], -1).clip(0, 255).round().astype('uint8'), seen


def self_test():
    import numpy as np
    g = np.random.default_rng(1); im = np.concatenate([g.normal(130, 12, (64, 64, 3)), np.full((64, 64, 1), 255.)], -1).clip(0, 255).astype('float32'); im[:8, :, 3] = 0
    for kw in (dict(hard=True), dict(), dict(gloss=True), dict(hard=True, mud=True)):
        for age in AGES:
            m = [(lambda o, s: o[s][:, :3].mean())(*draw(im, t, age, **kw)) for t in TYPES]; assert m[0] > m[1] > m[2] > 5, (kw, age, m)
    o, s = draw(im, 'damp', 'new', hard=True); assert abs(o[s][:, :3].mean()/im[s][:, :3].mean()-.76) < .01 and (o[..., 3] == im[..., 3]).all()
    assert len(wanted(['damp', 'wet'], True)) == 8 and wanted(['wet'], False) == [('wet', 'new')] and match('banner_x', ['banner_*']) and not match('banner', ['ban'])
    print('self-test ok')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--states', default='damp,wet'); p.add_argument('--gloss', nargs='+', default=[]); p.add_argument('--mud', nargs='+', default=[])
    for o in ('--force', '--off', '--self-test'): p.add_argument(o, action='store_true')
    a = p.parse_args()
    if a.self_test: return self_test()
    from rbr_config import load
    cfg = load(); folder, flag = cfg.path('model/textures'), cfg.path('model/conditions.json')
    if a.off:
        if os.path.isfile(flag): os.remove(flag)
        return print('dry only: build the scene again')
    states = [t for t in TYPES[1:] if t in a.states.split(',')]
    if not states or set(a.states.split(','))-set(states): sys.exit('--states: damp, wet or damp,wet')
    import numpy as np
    from PIL import Image
    from rbr_grip import ground
    names = [os.path.splitext(os.path.basename(f))[0] for f in sorted(glob.glob(os.path.join(folder, '*.png')))]; G = ground(cfg)
    if not names: sys.exit('no pictures in model/textures: run rbr_textures.py first')
    for n in a.gloss+a.mud:
        if not any(match(x, [n]) for x in names): sys.exit(f'no texture matches {n}')
    gloss = a.gloss+[os.path.splitext(os.path.basename(f))[0] for f in glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'objects', '*.png'))]; made = 0; dark = []
    for x in names:
        src = os.path.join(folder, x+'.png'); todo = [(t, w) for t, w in wanted(states, x in G) if a.force or not os.path.isfile(f := variant(folder, x, t, w)) or os.path.getmtime(f) < os.path.getmtime(src)]
        if not todo: continue
        im = Image.open(src); rgba = np.asarray(im.convert('RGBA')).astype('float32'); alpha = 'A' in im.getbands() or 'transparency' in im.info
        for t, w in todo:
            o, seen = draw(rgba, t, w, x in G and not G[x].startswith(SOFT), match(x, gloss), x in G and match(x, a.mud)); f = variant(folder, x, t, w); os.makedirs(os.path.dirname(f), exist_ok=True)
            if o[seen][:, :3].mean() < 5: dark.append(f'{t}_{w}/{x}')
            Image.fromarray(o if alpha else o[..., :3]).save(f); made += 1
    json.dump({'states': states}, open(flag, 'w', encoding='utf-8'))
    print(f'{len(names)} textures ({len(G)} ground), states dry, {", ".join(states)}: {made} pictures made'+(f'; almost black, check: {", ".join(dark[:5])}' if dark else ''))


if __name__ == '__main__': main()
