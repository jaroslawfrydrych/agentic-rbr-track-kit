"""Makes normal maps for the road surfaces of a finished export and puts them into its texture package. RBRHUD 0.5.0.23 or newer shows them; the exporter does not write them.
Usage: rbr_normals.py STAGE [--png FOLDER]   STAGE is a stage folder with track-*_textures.rbz (every tint set). The package is changed in place; earlier maps are replaced, so it can run again
       rbr_normals.py --png FOLDER           only pictures to look at, no export needed: texture | normal map | relief lit from the top of the picture
       rbr_normals.py --self-test            synthetic data, no project needed
Input: the dry pictures of model/textures and "normal_maps" in stage.json. Without that section nothing is changed. "normal_maps": {} is enough for the ground textures of rbr_textures.py.
  "textures": folder of the pictures (default model/textures; pictures of an age are in dry_normal and dry_worn inside it, as rbr_conditions.py writes them)
  "surfaces": {NAME: settings or null}. NAME is the file name without .png. null = no map. Every road texture of the package needs settings, else the script stops and lists them.
    tile      [m along U, m along V] of one repeat. Needed for your own textures
    joint_mm  depth of the joints between slabs or blocks; joints: "hv" (default), "h", "v" = straight dark lines, "any" = dark lines of any direction (hexagons, crazy paving)
    joint_m   shortest straight joint in metres, default .06. Take about 2/3 of the shortest side of a slab, so that stains do not count as joints
    fill      0 to 1, only with "any": how full of dirt the joints are
    crack_mm  depth of dark cracks. hole_mm: depth of holes, with holes: a .npy (or .npz and holes_key) of the same tile, 0 = road, 1 = bottom; hole_range [a, b] if it has other numbers
    grain_mm  height of the fine grain, default .6 pixel of the map
    flat      true: painted lines and patches get no edge. edge: true: the picture does not repeat. by_age: true: the picture changes with wear, so each age gets its own map
    like      NAME of another surface with the same layout: its picture and settings, and only what differs here
Order after an export: rbr_weather, rbr_pacenotes, rbr_characters IN OUT, rbr_normals OUT, rbr_zip.
The relief comes from shape only. Stains, patches and paint stay flat. All depths are eyeballed. What is known about the format and what was seen in the game: references/normal-maps.md."""
import argparse, os, pathlib, re, shutil, struct, sys, tempfile, zipfile
import cv2, numpy as np
from rbr_config import AGES, load
from rbr_textures import TILE, VERGE_N, VERGE_U, VERGE_W, VERGES

SIDE = 1024                             # largest side of a map: the format has no compression, 2048 is 22 MB for each file
GRAIN, JOINT_M = .6, .06                # height in pixels for 20 steps of brightness [eyeballed]; metres
KEYS = {'tile', 'joint_mm', 'joints', 'joint_m', 'fill', 'crack_mm', 'hole_mm', 'holes', 'holes_key', 'hole_range', 'grain_mm', 'flat', 'edge', 'by_age', 'like'}
DEFAULT = {**{n: {'tile': TILE[n]} for n in ('asphalt', 'asphalt_worn', 'asphalt_sand', 'concrete', 'gravel', 'dirt', 'grass', 'grass_worn', 'snow')},
           'paving': {'tile': TILE['paving'], 'joint_mm': 4}, 'pavement': {'tile': TILE['pavement'], 'joint_mm': 3, 'joint_m': .32}, 'kerb': {'tile': TILE['kerb'], 'joint_mm': 4, 'joints': 'v', 'joint_m': .32, 'edge': True},
           **{n: {'tile': (VERGE_U, VERGE_W*VERGE_N)} for n in VERGES.values()}}
ROAD = re.compile(r'(.*/(new|normal|worn)/([^/]+?))(_normal)?\.dds')   # only a Road Surface has the three ages

# --- relief
def padded(a, f, edge=False, p=64): return f(np.pad(a, p, mode='symmetric' if edge else 'wrap'))[p:-p, p:-p]   # a filter without a seam
def blur(a, s, edge=False): return padded(a, lambda b: cv2.GaussianBlur(b, (0, 0), s), edge)

def straight(L, lines, edge, shortest):
    """0 to 1: narrow dark straight lines. Black-hat across the line, opening along it. shortest: pixels along h, v."""
    w = np.zeros_like(L)
    for o, n in zip('hv', shortest):
        if o not in lines: continue
        box = lambda n, along: np.ones((1, n) if (o == 'h') == along else (n, 1), 'u1')
        m = padded(blur(L, .7, edge), lambda b: cv2.morphologyEx(cv2.morphologyEx(b, cv2.MORPH_BLACKHAT, box(13, False)), cv2.MORPH_OPEN, box(n, True)), edge, max(64, n+16))
        w = np.maximum(w, np.clip(m/max(.5*np.percentile(m, 99), 1e-6)-.35, 0, 1))
    return w

def any_shape(L, s, edge):
    """mm: joints of any direction. Wide dark lines are joints, narrow ones are cracks. The wide bevel keeps the joint alive in the mipmaps. Tuned for 1024 px over about 3 m."""
    dark = np.clip((blur(L, 12, edge)-blur(L, 1.5, edge)-10)/25, 0, 1)
    wide = np.clip(blur(dark, 4, edge)*2.2-.35, 0, 1); f = np.maximum(dark*wide, wide*.6)
    return -s['joint_mm']*(1-s.get('fill', 0))*(.6*blur(f, 1.5, edge)+.7*blur(f, 4, edge))-s.get('crack_mm', 0)*dark*(1-wide)

def relief(L, s, holes=None):
    """Height in mm of a grey picture (float32). s: settings of the surface."""
    edge = s.get('edge', False); g = np.clip((blur(L, .7, edge)-blur(L, 3, edge))/20, -1, 1)
    if s.get('flat'): g *= np.clip(1.6-abs(blur(L, 2.5, edge)-blur(L, 10, edge))/6, 0, 1)
    h = (s['grain_mm'] if 'grain_mm' in s else GRAIN*s['tile'][0]*1000/L.shape[1])*g; kind = s.get('joints', 'hv')
    if kind == 'any': h = any_shape(L, s, edge)+h
    else:
        if 'joint_mm' in s: f = straight(L, kind, edge, [max(3, round(s.get('joint_m', JOINT_M)*n/t)) for n, t in zip(L.shape[::-1], s['tile'])]); h = h*(1-f)-s['joint_mm']*f
        if 'crack_mm' in s: h -= s['crack_mm']*np.clip((blur(L, 5, edge)-blur(L, .8, edge)-12)/20, 0, 1)
    return h if holes is None else h-s['hole_mm']*cv2.resize(holes, L.shape[::-1], interpolation=cv2.INTER_LINEAR)

def normals(h, tile, edge=False):
    """Unit normals: red to the right, green DOWN the picture, blue away from the road. Green up looks right on a picture and turns every joint into a ridge in the game."""
    mm = np.array(tile)*1000/np.array(h.shape[::-1]); b = np.pad(h, 1, mode='edge' if edge else 'wrap')
    dx = (b[1:-1, 2:]-b[1:-1, :-2])/(2*mm[0]); dy = (b[2:, 1:-1]-b[:-2, 1:-1])/(2*mm[1])
    n = np.dstack([-dx, dy, np.ones_like(h)]); return n/np.linalg.norm(n, axis=2, keepdims=True)*[1, -1, 1]

def dds(n):
    """A8R8G8B8 without compression, all mipmaps. Alpha is the gloss, 255 everywhere."""
    data, k, w = [], 0, n; H, W = n.shape[:2]
    while True:
        m = w/np.maximum(np.linalg.norm(w, axis=2, keepdims=True), 1e-6); b = np.round(m*127.5+127.5).astype('u1')
        data.append(np.dstack([b[..., 2], b[..., 1], b[..., 0], np.full(b.shape[:2], 255, 'u1')]).tobytes()); k += 1; y, x = w.shape[:2]
        if x == y == 1: break
        fy, fx = min(y, 2), min(x, 2); w = w.reshape(y//fy, fy, x//fx, fx, 3).mean((1, 3))
    return struct.pack('<4s7I44x', b'DDS ', 124, 0x2100F, H, W, W*4, 0, k)+struct.pack('<2I4s5I', 32, 0x41, b'\0'*4, 32, 0xFF0000, 0xFF00, 0xFF, 0xFF000000)+struct.pack('<5I', 0x401008, 0, 0, 0, 0)+b''.join(data)

# --- project
def settings(section):
    """{name: settings or None}, with "like" filled in and every mistake reported."""
    own = section.get('surfaces', {}); S = {**DEFAULT, **own}; out = {}
    for n, s in S.items():
        if s is None: out[n] = None; continue
        if (base := s.get('like')) is not None:
            if not S.get(base) or 'like' in S[base]: raise ValueError(f'normal_maps.{n}: like needs a surface with its own settings, not {base}')
            s = {**S[base], **s}
        if set(s)-KEYS: raise ValueError(f'normal_maps.{n}: unknown {", ".join(sorted(set(s)-KEYS))}')
        if len(s.get('tile', ())) != 2 or min(s['tile']) <= 0: raise ValueError(f'normal_maps.{n}: tile must be [metres along U, metres along V]')
        if s.get('joints', 'hv') not in ('h', 'v', 'hv', 'any'): raise ValueError(f'normal_maps.{n}: joints must be h, v, hv or any')
        if s.get('joints') == 'any' and 'joint_mm' not in s: raise ValueError(f'normal_maps.{n}: joints "any" needs joint_mm')
        if ('hole_mm' in s) != ('holes' in s): raise ValueError(f'normal_maps.{n}: hole_mm and holes belong together')
        out[n] = s
    return out

def grey(path):
    if not path.is_file(): raise ValueError(f'{path}: no such picture')
    L = cv2.imdecode(np.fromfile(path, 'u1'), 0)
    if L is None or any(x & (x-1) for x in L.shape): raise ValueError(f'{path}: not a picture with sides that are powers of 2')
    k = max(1, max(L.shape)//SIDE); return cv2.resize(L, (max(1, L.shape[1]//k), max(1, L.shape[0]//k)), interpolation=cv2.INTER_AREA).astype('f4')

def picture(folder, name, s, age): return folder/(f'dry_{age}' if s.get('by_age') and age != 'new' else '')/f'{s.get("like", name)}.png'

def make(root, folder, name, s, age):
    L, H = grey(picture(folder, name, s, age)), None
    if 'holes' in s:
        H = np.load(root/s['holes']); H = H[s['holes_key']] if 'holes_key' in s else H; a, b = s.get('hole_range', (0, 1)); H = np.clip(H/(b-a)-a/(b-a), 0, 1).astype('f4')
    n = normals(relief(L, s, H), s['tile'], s.get('edge', False)); t = np.degrees(np.arccos(np.clip(n[..., 2], -1, 1)))
    print(f'{name} {age if s.get("by_age") else ""}'.ljust(32), '%d x %d' % n.shape[1::-1], ' slope in degrees, median %.1f, 95 %% %.1f, max %.1f' % tuple(np.percentile(t, [50, 95, 100])), flush=True); return n

def look(out, root, folder, name, s, age, n):
    L = grey(picture(folder, name, s, age)); lit = np.clip(.55*(.35+1.3*np.clip(n@np.array([0, -.77, .64]), 0, 1))*255, 0, 255)   # light from the top of the picture: green points down, so the light has -y
    out.mkdir(parents=True, exist_ok=True); img = np.hstack([np.dstack([L]*3), n[..., ::-1]*127.5+127.5, np.dstack([lit]*3)])
    cv2.imencode('.png', np.round(img).astype('u1'))[1].tofile(out/f'{name}{"_"+age if s.get("by_age") else ""}_normal.png')

def surface(name, S):
    """The package calls a texture of a kit scene asphalt.png.TARMAC_FINE_CLEAN_DRY (picture, then grip), one of your own scene often just asphalt."""
    return name if name in S else re.split(r'\.(?:png|jpe?g|tga|bmp|tiff?|dds)(?:\.|$)', name, flags=re.I)[0]

def add(stage, root, folder, S, png=None):
    packs = sorted(stage.glob('track-*_[MNEO]_textures.rbz'))
    if not packs: raise ValueError(f'{stage}: no track-*_textures.rbz here. Give the folder of the stage')
    names = {p: zipfile.ZipFile(p).namelist() for p in packs}; road = {p: [m for m in map(ROAD.fullmatch, ns) if m and not m[4]] for p, ns in names.items()}
    used = {surface(m[3], S) for r in road.values() for m in r}; lost = sorted(used-set(S))
    if lost: raise ValueError('stage.json, normal_maps.surfaces: no settings for '+', '.join(lost)+'. Give at least the tile, or null for no map')
    if not used: raise ValueError(f'{stage}: the package has no road texture')
    tmp = {p: p.with_name(p.name+'.tmp') for p in packs}
    try:
        for p in packs:
            if not any(m and m[4] for m in map(ROAD.fullmatch, names[p])): shutil.copyfile(p, tmp[p]); continue
            with zipfile.ZipFile(p) as a, zipfile.ZipFile(tmp[p], 'w') as b:   # a second run: everything but the old maps
                for i in a.infolist():
                    if not ((m := ROAD.fullmatch(i.filename)) and m[4]): b.writestr(i, a.read(i))
        Z = {p: zipfile.ZipFile(tmp[p], 'a', zipfile.ZIP_DEFLATED, compresslevel=4) for p in packs}; count = 0
        try:
            for t in sorted(used):
                if not (s := S[t]): print(t.ljust(32), 'no map'); continue
                for age in AGES if s.get('by_age') else ('',):
                    goal = [(p, m[1]) for p in packs for m in road[p] if surface(m[3], S) == t and age in ('', m[2])]
                    if not goal: continue
                    n = make(root, folder, t, s, age or 'new'); d = dds(n); count += 1
                    for p, f in goal: Z[p].writestr(f+'_normal.dds', d)
                    if png: look(png, root, folder, t, s, age or 'new', n)
        finally:
            for z in Z.values(): z.close()
        crc = lambda f, keep: {i.filename: (i.CRC, i.file_size) for i in zipfile.ZipFile(f).infolist() if keep(ROAD.fullmatch(i.filename))}
        for p in packs:
            bad = zipfile.ZipFile(tmp[p]).testzip(); old = lambda m: not (m and m[4])
            if bad or crc(p, old) != crc(tmp[p], old): raise ValueError(f'{p.name}: the new package is damaged ({bad}), the old one is unchanged')
        for p in packs: os.replace(tmp[p], p); print(f'{p}: {count} maps for {len(road[p])} road textures, {p.stat().st_size/1e6:.0f} MB')
    finally:
        for f in tmp.values(): f.unlink(missing_ok=True)

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('stage', nargs='?', type=pathlib.Path); ap.add_argument('--png', type=pathlib.Path, metavar='FOLDER'); ap.add_argument('--self-test', action='store_true'); a = ap.parse_args(argv)
    if a.self_test: return self_test()
    if not (a.stage or a.png): ap.error('give the folder of a stage, or --png FOLDER')
    cfg = load(); section = cfg.raw.get('normal_maps')
    if section is None: print('normal maps: stage.json has no "normal_maps", nothing changed'); return
    try:
        S, folder = settings(section), cfg.root/section.get('textures', 'model/textures')
        if a.stage: return add(a.stage, cfg.root, folder, S, a.png)
        for n, s in S.items():
            if not s or (n not in section.get('surfaces', {}) and not (folder/f'{n}.png').is_file()): continue
            for age in AGES if s.get('by_age') else ('new',): look(a.png, cfg.root, folder, n, s, age, make(cfg.root, folder, n, s, age))
    except (ValueError, OSError, zipfile.BadZipFile) as e: sys.exit(f'rbr_normals: {e}')

def self_test():
    L = np.full((256, 256), 150, 'f4'); L[126:130] = 60; L[40:60, 40:60] = 60   # one straight joint and one dark stain
    s = {'tile': (1, 1), 'joint_mm': 4, 'joint_m': .5}; h = relief(L, s); assert h[128, 10] < -3.5 and abs(h[50, 50]) < .1, (h[128, 10], h[50, 50])
    n = normals(h, s['tile']); assert n[125, 10, 1] > .3 and n[130, 10, 1] < -.3   # the upper edge falls down the picture: with green down its normal has +green
    assert relief(L, {**s, 'joints': 'v'})[128, 10] > -2.5 and normals(relief(L.T, s), (1, 1))[10, 125, 0] > .3
    assert relief(np.roll(L, 128, 0), s)[0, 10] < -3.5   # a joint on the seam
    a = {'tile': (1, 1), 'joints': 'any', 'joint_mm': 18}; full = relief(L, a)[128, 10]; assert full < -5 and relief(L, {**a, 'fill': .5})[128, 10] > full*.6
    d = dds(normals(np.zeros((64, 256)), (4, 1))); H, W = struct.unpack_from('<2I', d, 12); assert (H, W, struct.unpack_from('<I', d, 28)[0]) == (64, 256, 9) and d[128:132] == bytes((255, 128, 128, 255))
    assert len(d) == 128+4*sum(max(1, 64 >> i)*max(1, 256 >> i) for i in range(9))
    def bad(f, *w):
        try: f(*w)
        except ValueError as e: return str(e)
        raise AssertionError(w)
    for x in ({'tile': [1, 1], 'depth': 3}, {'joint_mm': 3}, {'like': 'nothing'}, {'tile': [1, 1], 'hole_mm': 9}, {'tile': [1, 1], 'joints': 'any'}): bad(settings, {'surfaces': {'x': x}})
    assert settings({'surfaces': {'x': {'like': 'paving', 'fill': .5}}})['x']['joint_mm'] == 4
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t); (t/'tex/dry_worn').mkdir(parents=True); (t/'tex/dry_normal').mkdir(); stage = t/'1-A'; stage.mkdir(); pack = stage/'track-1_O_textures.rbz'
        for f, v in (('tex/a', L), ('tex/b', L), ('tex/dry_normal/b', L), ('tex/dry_worn/b', L.T)): cv2.imencode('.png', v.astype('u1'))[1].tofile(t/f'{f}.png')
        np.save(t/'holes.npy', np.full((8, 8), .02, 'f4')); inside = [f'track-1_O_textures/dry/{x}.dds' for x in ('pole', *(f'{g}/{c}' for g in AGES for c in ('a.png.TARMAC_DRY', 'b')))]
        with zipfile.ZipFile(pack, 'w') as z: [z.writestr(f, f) for f in inside]
        S = {'a': {**s, 'hole_mm': 20, 'holes': 'holes.npy', 'hole_range': [-.02, .02]}, 'b': {**s, 'by_age': True}}; before = pack.read_bytes()
        assert 'b' in bad(add, stage, t, t/'tex', {'a': S['a']}) and pack.read_bytes() == before
        bad(add, stage, t, t/'tex', {**S, 'b': {**S['b'], 'like': 'gone'}}); assert pack.read_bytes() == before and list(stage.iterdir()) == [pack]   # a failed run leaves the package alone
        for _ in range(2):   # the second run replaces the maps
            add(stage, t, t/'tex', S, t/'png'); z = zipfile.ZipFile(pack); N = z.namelist(); m = lambda g, c: z.read(f'track-1_O_textures/dry/{g}/{c}_normal.dds')
            assert len(N) == len(set(N)) == 13 and all(z.read(f) == f.encode() for f in inside) and m('new', 'a.png.TARMAC_DRY') == m('worn', 'a.png.TARMAC_DRY') and m('new', 'b') == m('normal', 'b') != m('worn', 'b'); z.close()
        assert len(list((t/'png').iterdir())) == 4
        add(stage, t, t/'tex', {'a': None, 'b': None}); assert len(zipfile.ZipFile(pack).namelist()) == 7
    print('self-test OK')

if __name__ == '__main__': main()
