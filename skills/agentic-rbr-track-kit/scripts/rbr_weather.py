"""Checks the weathers of an exported TrackSettings file, and can repair them. A missing or empty weather gives another light in the game than the one you exported.
Usage: python rbr_weather.py PATH/TrackSettingsNNNN.ini [--fill] [--daylight]   (exit code 1 = something to correct)
       python rbr_weather.py FILE --all-weathers BASE --sun-morning AZIMUTH HEIGHT --sun-evening AZIMUTH HEIGHT
       python rbr_weather.py --self-test
Without options it only reads. --fill: rename N_ sections to n_, copy the first weather to every missing or empty day name. --daylight: write the tested daylight set into every weather.
Both change the file in place: run it after every export, because the exporter writes the file again.
The daylight set gave normal daylight in one weather on one stage [game]; the copies were not driven.
--all-weathers: writes 32 weathers, 4 times of day (morning, noon, evening, night) x 8 weathers, each = section BASE x a factor for the time x a factor for the weather. BASE is a section of the file, an OVERCAST NOON
weather that you have checked in the game. It stays as it is and everything is computed from it, so a second run gives the same file. The factors are assumed values, not tested in the game [guess].
No weather is brighter than BASE, the clear ones only have thinner clouds and a longer view: the user of one overcast stage wanted no overexposed, sunny versions [user decision, one site].
stage.json can change the fog of --all-weathers: "weather": {"range": {"crisp_clear": [40, 2500]}, "fog": {"e": [0.66, 0.58, 0.54]}}: FogStart and FogEnd in metres for one of the 8 weathers, colour factors for a time of day (m, n, e, night).
Sun: degrees, azimuth clockwise from north, height above the horizon. Compute them for the place and date of the stage; there is no default. Noon and night keep the sun of BASE (at night it stands for the moon).
Beware of a low sun: with the sun about 15 degrees high the car headlights came on in daylight on one stage [game]; they went out after the sun was raised to about 40 degrees AND made stronger. See exporter.md, section 9.
Shadows are baked for one sun, that of the scene. They do not follow the other times of day."""
import argparse, math, os, re, sys, tempfile
from pathlib import Path

KINDS = 'crisp_clear', 'hazy_partcloud', 'norain_lightcloud', 'lightfog_lightcloud', 'lightrain_lightcloud', 'o_norain_heavycloud', 'o_heavyfog_heavycloud', 'o_heavyrain_heavycloud'
LIGHT = dict(Car_Ambient_Lighting=1.5, Car_Diffuse_Lighting=1, Car_Shadow_Alpha=.11, Cloud_Scale=.749, Extinction=.45, FogRed=.608503, FogGreen=.625483, FogBlue=.647687, FogStart=0, SuperbowlFogStart=0,
             Inscattering=.177, Mie_Multiplier=.001, Rayleigh_Multiplier=.054, SkyboxSaturation=.5, Skybox_Scale=130.24, Specular_Alpha=.3, Specular_Glossiness=8, Sun_Intensity=95, Terrain_Reflectance=.092,
             Terrain_Reflectance_Red=.44, Terrain_Reflectance_Green=.45, Terrain_Reflectance_Blue=.48, Turbidity=.234)
RANGE = dict(Sun_Intensity=(85, 125), Extinction=(.15, .45), Car_Ambient_Lighting=(1, 2))   # noon weathers of working stages (95-125, .4-.45) and the overcast WEATHER of rbr_scene_lib.py (85, .15), all daylight in game; see exporter.md. The last range is eyeballed
# Factors for --all-weathers. All of them, the fog ranges and the sky saturation are assumed, not tested in the game [guess]. 'fog' = red, green, blue; 'far' = FogEnd; 'ambient' = AmbientRed, Green, Blue
TIMES = {
    'm': dict(fog=(.8, .78, .85), far=1, ambient=.8, Sun_Intensity=.65, Extinction=.8, Terrain_Reflectance=.8, Car_Ambient_Lighting=.8, Car_Diffuse_Lighting=.8, Character_Lighting=.6, Particle_Lighting=.7),
    'n': dict(fog=(1, 1, 1), far=1, ambient=1),
    'e': dict(fog=(.72, .56, .45), far=1, ambient=.7, Sun_Intensity=.6, Extinction=1.5, Mie_Multiplier=2, Terrain_Reflectance=.4, Car_Ambient_Lighting=.75, Car_Diffuse_Lighting=.6, Character_Lighting=.5, Particle_Lighting=.7),
    'night': dict(fog=(.06, .07, .09), far=.7, ambient=.2, Sun_Intensity=15/85, Extinction=1.4, Inscattering=.6, Mie_Multiplier=3, Terrain_Reflectance=.18, Car_Ambient_Lighting=.7, Car_Diffuse_Lighting=.8,
                  Car_Deep_Shadow_Alpha=0, Car_Shadow_Alpha=0, Character_Lighting=.2, Particle_Lighting=.2)}
WEATHERS = {   # sky, fog range in metres (None = of BASE), brightness of the fog, SkyboxSaturation, factors
    'crisp_clear': ('Us_partly_clouded', (-500, 15000), .92, .3, {}),
    'hazy_partcloud': ('Us_partly_clouded', (-500, 7000), .92, .25, {}),
    'norain_lightcloud': ('Us_clouded', (-500, 10000), .96, .15, {}),
    'lightfog_lightcloud': ('Us_clouded02', (0, 280), .9, .1, dict(Sun_Intensity=.95)),
    'lightrain_lightcloud': ('Us_precipitation_pc', (-200, 1500), .7, .1, dict(Sun_Intensity=.9, Car_Ambient_Lighting=.95, Car_Diffuse_Lighting=.9, Car_Shadow_Alpha=.5)),
    'o_norain_heavycloud': ('Us_overcast', None, 1, 0, {}),
    'o_heavyfog_heavycloud': ('Us_overcast02', (0, 110), .8, 0, dict(Sun_Intensity=.8, Car_Ambient_Lighting=.9)),
    'o_heavyrain_heavycloud': ('Us_precipitation', (-200, 600), .55, 0, dict(Sun_Intensity=.7, Car_Ambient_Lighting=.85, Car_Diffuse_Lighting=.8, Car_Shadow_Alpha=.25, Particle_Lighting=.7))}
BRIGHT = 'Sun_Intensity', 'Inscattering', 'Terrain_Reflectance', 'Car_Ambient_Lighting', 'Car_Diffuse_Lighting', 'Character_Lighting'   # with the fog and ambient colours: never above BASE
FOG, AMBIENT = ('FogRed', 'FogGreen', 'FogBlue'), ('AmbientRed', 'AmbientGreen', 'AmbientBlue')
HEAD = re.compile(r'^\[([^\]\r\n]+)\][^\r\n]*(?:\r?\n|$)', re.M)


def read(s):   # text before the first section, [(name, body)]
    p = HEAD.split(s); return p[0], [(n, b.strip()) for n, b in zip(p[1::2], p[2::2])]


def track(names):
    i = {m[0] for n in names for m in [re.match(r'\d+', n)] if m}
    if len(i) != 1: sys.exit(f'section names must start with one track id, found {sorted(i) or "none"}')
    return i.pop()


def names(i):   # id, o_ for overcast, time of day (m, n, e), weather
    return [i+('o_' if k.startswith('o_') else '')+t+'_'+k.removeprefix('o_') for t in 'mne' for k in KINDS]


def check(sections):
    bad, warn = [], []; have = {n for n, _ in sections}; low = {n.lower() for n in have}
    if not sections: return ['the file has no weather: the tint set of the scene has an empty weather list'], []
    for n, b in sections:
        if not b: bad.append(f'[{n}] is empty'); continue
        if re.match(r'\d+(o_)?N_', n): bad.append(f'[{n}]: working stages write n_ in lower case')
        v = dict(re.findall(r'^\s*(\w+)\s*=\s*([^\r\n;]*)', b, re.M))
        for k in ('SunDir', *RANGE):
            if k not in v: bad.append(f'[{n}] has no {k}')
        if not re.match(r'\d+(o_)?n_', n, re.I): continue   # the ranges come from noon weathers
        for k, (a, z) in RANGE.items():
            if k in v and not a <= float(v[k]) <= z: warn.append(f'[{n}] {k}={v[k]}, usual {a}-{z}')
    if low: bad += [f'[{n}] is missing' for n in names(track(have)) if n.lower() not in low]
    return bad, warn


def repair(s, fill, daylight):
    nl = '\r\n' if '\r\n' in s else '\n'; head, sec = read(s); src = next((b for _, b in sec if 'Sun_Intensity' in b and 'SunDir' in b), None)
    if src is None: sys.exit('no complete weather to copy from: set one in the scene and export again')
    if fill:
        sec = [(re.sub(r'^(\d+(?:o_)?)N_', r'\1n_', n), b or src) for n, b in sec]; low = {n.lower() for n, _ in sec}; sec += [(n, src) for n in names(track({n for n, _ in sec})) if n.lower() not in low]
    if daylight:
        for i, (n, b) in enumerate(sec):
            for k, v in LIGHT.items():
                b, m = re.subn(rf'^{k}[ \t]*=[^\r\n]*', f'{k}={v}', b, flags=re.M)
                if b and not m: b += f'{nl}{k}={v}'
            sec[i] = n, b
    return head+''.join(f'[{n}]{nl}{b}{nl}{nl}' for n, b in sec)


def values(b): return {k: v.strip() for k, v in re.findall(r'^[ \t]*(\w+)[ \t]*=[ \t]*([^\r\n;]*)', b, re.M)}


def section(base, time, kind, sun):   # sun: {time: (azimuth, height)}
    s, t = dict(base), TIMES[time]; sky, fog, bright, sat, factors = WEATHERS[kind]
    def times(k, f):
        if f != 1: s[k] = f'{float(s[k])*f:.6g}'
    for k, f in (*t.items(), *factors.items()):
        if k in base: times(k, f)
    for k, f in zip(FOG, t['fog']): times(k, f*bright)
    for k in AMBIENT: times(k, t['ambient'])
    if fog: s['FogStart'], s['FogEnd'] = map(str, fog)
    times('FogEnd', t['far']); s.update(SuperbowlFogStart=s['FogStart'], SuperbowlFogEnd=s['FogEnd'], CloudName=sky, SkyboxSaturation=str(sat))
    if time in sun: a, h = map(math.radians, sun[time]); s['SunDir'] = ' '.join(f'{-v:.6g}' for v in (math.cos(h)*math.sin(a), math.sin(h), math.cos(h)*math.cos(a)))   # points away from the sun: -(east, up, north)
    return s


def project(w):   # "weather" of stage.json changes the tables above
    nums = lambda v, n: isinstance(v, list) and len(v) == n and all(type(x) in (int, float) and math.isfinite(x) for x in v)
    if not isinstance(w, dict) or (x := set(w)-{'range', 'fog'}): sys.exit(f'stage.json, "weather": only "range" and "fog" are known{", not "+", ".join(sorted(x)) if isinstance(w, dict) else ""}')
    kinds = {k.removeprefix('o_'): k for k in WEATHERS}
    for k, v in w.get('range', {}).items():
        if k not in kinds or not nums(v, 2) or v[0] >= v[1]: sys.exit(f'stage.json, "weather", "range", {k!r}: needs [FogStart, FogEnd] for one of {", ".join(kinds)}')
        t = WEATHERS[kinds[k]]; WEATHERS[kinds[k]] = (t[0], tuple(v), *t[2:])
    for k, v in w.get('fog', {}).items():
        if k not in TIMES or not nums(v, 3): sys.exit(f'stage.json, "weather", "fog", {k!r}: needs [red, green, blue] for one of {", ".join(TIMES)}')
        TIMES[k]['fog'] = tuple(v)


def all_weathers(s, name, sun):   # -> new text, remarks
    for t, (a, h) in sun.items():
        if not (0 <= a <= 360 and 0 < h <= 90): sys.exit(f'sun {a:g} {h:g}: azimuth must be 0-360 and height above 0, at most 90 degrees')
    nl = '\r\n' if '\r\n' in s else '\n'; head, sec = read(s); name, body = next(((n, b) for n, b in sec if n.lower() == name.lower()), (None, ''))
    if not name: sys.exit(f'no such base section; the file has: {", ".join(n for n, _ in sec) or "none"}')
    base = values(body); i = track([name]); need = 'Sun_Intensity', 'Car_Ambient_Lighting', *FOG, *AMBIENT, 'FogStart', 'FogEnd', 'SuperbowlFogStart', 'SuperbowlFogEnd', 'SunDir', 'CloudName', 'SkyboxSaturation'
    if m := [k for k in need if k not in base]: sys.exit(f'[{name}] has no {", ".join(m)}')
    out = {(i+'o_e_'+k.removeprefix('o_')+'_night' if t == 'night' else i+('o_' if k.startswith('o_') else '')+t+'_'+k.removeprefix('o_')): (t, k) for t in TIMES for k in WEATHERS}
    noon = i+'o_n_norain_heavycloud'; low = {n.lower() for n in out}; say = []
    if name.lower() in low-{noon}: sys.exit(f'[{name}] is one of the 32 weathers that are written, so a second run would start from another base. Use the overcast noon weather')
    try: v = {n: section(base, *x, sun) for n, x in out.items()}
    except ValueError as e: sys.exit(f'[{name}]: {e}')
    if d := [k for k in base if v[noon][k] != base[k]]: say.append(f'the overcast noon weather differs from [{name}] in {", ".join(d)}: is BASE an overcast noon weather?')
    if m := sorted({k for x in (*TIMES.values(), *(w[4] for w in WEATHERS.values())) for k in x}-{'fog', 'far', 'ambient'}-base.keys()): say.append(f'[{name}] has no {", ".join(m)}: left out')
    if name.lower() == noon: v[noon] = base
    for n, x in v.items():
        if not float(x['FogStart']) < float(x['FogEnd']): sys.exit(f'[{n}]: FogStart {x["FogStart"]} is not below FogEnd {x["FogEnd"]}: change the fog of the base')
        d = list(map(float, x['SunDir'].split()))
        if len(d) != 3 or abs(math.hypot(*d)-1) > 1e-3: sys.exit(f'[{n}]: SunDir {x["SunDir"]} does not have the length 1')
        if any(not 0 <= float(x[k]) <= 1 for k in FOG+AMBIENT): sys.exit(f'[{n}]: a fog or ambient colour is outside 0-1')
        if d := [k for k in BRIGHT+FOG+AMBIENT if k in base and float(x[k]) > float(base[k])]: sys.exit(f'[{n}] is brighter than [{name}] in {", ".join(d)}: lower the factors in TIMES or WEATHERS')
    for k in WEATHERS:   # noon brightest, night darkest
        for q in ('Sun_Intensity', 'AmbientRed', 'FogRed', 'Car_Ambient_Lighting'):
            x = {t: float(v[n][q]) for n, (t, w) in out.items() if w == k}
            if float(base[q]) and not (x['night'] < min(x['m'], x['e']) and max(x['m'], x['e']) < x['n']): sys.exit(f'{k}: {q} must be lowest at night and highest at noon, but is {x}')
    for t, (_, h) in sun.items():
        if h < 40: say.append(f'{dict(m="morning", e="evening")[t]} sun {h:g} degrees high: headlights may come on in daylight (seen at about 15 degrees, gone at about 40 with a stronger sun; the limit is unknown). Test it in the game')
    new = [] if name.lower() == noon else [(name, body)]
    new += [(name, body) if n == noon == name.lower() else (n, nl.join(f'{k}={x}' for k, x in v[n].items())) for n in out]
    new += [(n, b) for n, b in sec if n != name and n.lower() not in low]   # weathers with other names stay
    return head+''.join(f'[{n}]{nl}{b}{nl}{nl}' for n, b in new), say


def self_test():
    s = '[77N_crisp_clear]\r\nSunDir=1 2 3\r\nSun_Intensity=50\r\nExtinction=.07\r\nCar_Ambient_Lighting=.8\r\n\r\n[77m_crisp_clear]\r\n'
    bad, warn = check(read(s)[1]); assert len(warn) == 3 and any('is empty' in b for b in bad) and any('lower case' in b for b in bad) and sum('missing' in b for b in bad) == 22, (bad, warn)
    t = repair(s, True, True); assert check(read(t)[1]) == ([], []) and len(read(t)[1]) == 24 and t.count('SunDir=1 2 3') == 24 and '\n' not in t.replace('\r\n', '') and repair(t, True, True) == t
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'x.ini'); save(p, t); assert open(p, newline='', encoding='latin-1').read() == t
    base = dict(AmbientRed=.5, AmbientGreen=.5, AmbientBlue=.5, Car_Ambient_Lighting=1.2, CloudName='Us_overcast', Extinction=.15, FogRed=.91, FogGreen=.9, FogBlue=.92, FogStart=-500, FogEnd=10000, SuperbowlFogStart=-500,
                SuperbowlFogEnd=10000, SkyboxSaturation=0, SunDir='-0.6 -0.8 0', Sun_Intensity=85); body = '\r\n'.join(f'{k}={v}' for k, v in base.items()); sun = {'m': (90, 30), 'e': (180, 45)}
    for n in ('77O_M_crisp_heavycloud', '77o_n_norain_heavycloud', '77O_N_norain_heavycloud'):
        t, say = all_weathers(f'[{n}]\r\n{body}\r\n\r\n[77N_crisp_clear]\r\nold=1\r\n', n, sun); v = {k: values(b) for k, b in read(t)[1]}; own = len(v)-32
        assert own == ('crisp' in n) and len({k.lower() for k in v}) == len(v) and v[n] == {k: str(x) for k, x in base.items()} and 'old=1' not in t and len(say) == 2 and 'Terrain_Reflectance' in say[0], (n, len(v), say)
        assert all_weathers(t, n, sun)[0] == t and '\n' not in t.replace('\r\n', '') and not check(read(t)[1])[0]
        d = [float(x) for x in v['77m_crisp_clear']['SunDir'].split()]; e = [float(x) for x in v['77e_crisp_clear']['SunDir'].split()]; assert max(abs(a-b) for a, b in zip(d+e, (-.866025, -.5, 0, 0, -.707107, .707107))) < 1e-5, (d, e)
        assert v['77o_e_heavyfog_heavycloud_night']['FogEnd'] == '77' and v['77o_e_crisp_clear_night']['SunDir'] == base['SunDir'] and all_weathers(t, n, {'m': (90, 60), 'e': (180, 45)})[0] != t
    for x, n, q in ((t, '77m_crisp_clear', sun), (t, '77_none', sun), (t, '77O_N_norain_heavycloud', {'m': (90, 0)}), (t.replace('FogStart=-500', 'FogStart=9000'), '77O_N_norain_heavycloud', sun), (t.replace('-0.6 -0.8 0', '-0.6 -0.9 0'), '77O_N_norain_heavycloud', sun)):
        try: all_weathers(x, n, q)
        except SystemExit: continue
        raise SystemExit(f'accepted a wrong base or sun: {n} {q}')
    keep = WEATHERS['crisp_clear']; WEATHERS['crisp_clear'] = (*keep[:4], dict(Sun_Intensity=1.35))
    try: all_weathers(t, '77O_N_norain_heavycloud', sun)
    except SystemExit as e: assert 'brighter' in str(e), e
    else: raise SystemExit('accepted a weather brighter than the base')
    finally: WEATHERS['crisp_clear'] = keep
    project({'range': {'crisp_clear': [40, 2500]}, 'fog': {'e': [.6, .5, .4]}}); v = {k: values(b) for k, b in read(all_weathers(t, '77O_N_norain_heavycloud', sun)[0])[1]}
    assert (v['77n_crisp_clear']['FogStart'], v['77n_crisp_clear']['SuperbowlFogEnd']) == ('40', '2500') and abs(float(v['77e_crisp_clear']['FogRed'])-.91*.6*.92) < 1e-5
    for w in ([], {'x': 1}, {'range': {'crisp_clear': [5, 5]}}, {'range': {'none': [1, 2]}}, {'fog': {'e': [1, 1]}}):
        try: project(w)
        except SystemExit: continue
        raise SystemExit(f'accepted a wrong setting: {w}')
    assert check([])[0]; print('self-test passed')


def save(p, s):
    with open(p, 'w', newline='', encoding='latin-1') as f: f.write(s)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(prog='rbr_weather.py', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('file', nargs='?'); [ap.add_argument(o, action='store_true') for o in ('--fill', '--daylight', '--self-test')]
    ap.add_argument('--all-weathers', metavar='BASE'); [ap.add_argument(o, nargs=2, type=float, metavar=('AZIMUTH', 'HEIGHT')) for o in ('--sun-morning', '--sun-evening')]; a = ap.parse_args()
    if a.self_test: self_test(); sys.exit()
    if not a.file or not os.path.isfile(a.file): sys.exit(f'file not found: {a.file}')
    with open(a.file, newline='', encoding='latin-1') as f: s = f.read()
    if a.all_weathers:
        if a.fill or a.daylight: sys.exit('--all-weathers does not go together with --fill or --daylight: run them one after the other')
        if not a.sun_morning or not a.sun_evening: sys.exit('--all-weathers needs --sun-morning AZIMUTH HEIGHT and --sun-evening AZIMUTH HEIGHT: compute them for the place and date of the stage. Beware: with the sun about 15 degrees high the headlights came on in daylight on one stage')
        here = Path.cwd().resolve()
        if os.environ.get('RBR_STAGE') or any((d/'stage.json').is_file() for d in (here, *here.parents)):   # works on any INI, also outside a project
            from rbr_config import load
            project(load().raw.get('weather', {}))
        s, say = all_weathers(s, a.all_weathers, {'m': a.sun_morning, 'e': a.sun_evening}); save(a.file, s); print('written:', a.file); [print('WARNING', x) for x in say]
    elif a.sun_morning or a.sun_evening: sys.exit('--sun-morning and --sun-evening belong to --all-weathers')
    if a.fill or a.daylight: s = repair(s, a.fill, a.daylight); save(a.file, s); print('written:', a.file)
    sec = read(s)[1]; bad, warn = check(sec)
    for b in bad: print('ERROR', b)
    for w in warn: print('WARNING', w)
    print(f'{len(sec)} weathers, {len(bad)} errors, {len(warn)} warnings'); sys.exit(1 if bad else 0)
