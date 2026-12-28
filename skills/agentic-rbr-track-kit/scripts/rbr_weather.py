"""Checks the weathers of an exported TrackSettings file, and can repair them. A missing or empty weather gives another light in the game than the one you exported.
Usage: python rbr_weather.py PATH/TrackSettingsNNNN.ini [--fill] [--daylight]   (exit code 1 = something to correct)
       python rbr_weather.py --self-test
Without options it only reads. --fill: rename N_ sections to n_, copy the first weather to every missing or empty day name. --daylight: write the tested daylight set into every weather.
Both change the file in place: run it after every export, because the exporter writes the file again.
The daylight set gave normal daylight in one weather on one stage [game]; the copies were not driven."""
import argparse, os, re, sys, tempfile

KINDS = 'crisp_clear', 'hazy_partcloud', 'norain_lightcloud', 'lightfog_lightcloud', 'lightrain_lightcloud', 'o_norain_heavycloud', 'o_heavyfog_heavycloud', 'o_heavyrain_heavycloud'
LIGHT = dict(Car_Ambient_Lighting=1.5, Car_Diffuse_Lighting=1, Car_Shadow_Alpha=.11, Cloud_Scale=.749, Extinction=.45, FogRed=.608503, FogGreen=.625483, FogBlue=.647687, FogStart=0, SuperbowlFogStart=0,
             Inscattering=.177, Mie_Multiplier=.001, Rayleigh_Multiplier=.054, SkyboxSaturation=.5, Skybox_Scale=130.24, Specular_Alpha=.3, Specular_Glossiness=8, Sun_Intensity=95, Terrain_Reflectance=.092,
             Terrain_Reflectance_Red=.44, Terrain_Reflectance_Green=.45, Terrain_Reflectance_Blue=.48, Turbidity=.234)
RANGE = dict(Sun_Intensity=(85, 125), Extinction=(.15, .45), Car_Ambient_Lighting=(1, 2))   # noon weathers of working stages (95-125, .4-.45) and the overcast WEATHER of rbr_scene_lib.py (85, .15), all daylight in game; see exporter.md. The last range is eyeballed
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


def self_test():
    s = '[77N_crisp_clear]\r\nSunDir=1 2 3\r\nSun_Intensity=50\r\nExtinction=.07\r\nCar_Ambient_Lighting=.8\r\n\r\n[77m_crisp_clear]\r\n'
    bad, warn = check(read(s)[1]); assert len(warn) == 3 and any('is empty' in b for b in bad) and any('lower case' in b for b in bad) and sum('missing' in b for b in bad) == 22, (bad, warn)
    t = repair(s, True, True); assert check(read(t)[1]) == ([], []) and len(read(t)[1]) == 24 and t.count('SunDir=1 2 3') == 24 and '\n' not in t.replace('\r\n', '') and repair(t, True, True) == t
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'x.ini'); save(p, t); assert open(p, newline='', encoding='latin-1').read() == t
    assert check([])[0]; print('self-test passed')


def save(p, s):
    with open(p, 'w', newline='', encoding='latin-1') as f: f.write(s)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(prog='rbr_weather.py', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('file', nargs='?'); [ap.add_argument(o, action='store_true') for o in ('--fill', '--daylight', '--self-test')]; a = ap.parse_args()
    if a.self_test: self_test(); sys.exit()
    if not a.file or not os.path.isfile(a.file): sys.exit(f'file not found: {a.file}')
    with open(a.file, newline='', encoding='latin-1') as f: s = f.read()
    if a.fill or a.daylight: s = repair(s, a.fill, a.daylight); save(a.file, s); print('written:', a.file)
    sec = read(s)[1]; bad, warn = check(sec)
    for b in bad: print('ERROR', b)
    for w in warn: print('WARNING', w)
    print(f'{len(sec)} weathers, {len(bad)} errors, {len(warn)} warnings'); sys.exit(1 if bad else 0)
