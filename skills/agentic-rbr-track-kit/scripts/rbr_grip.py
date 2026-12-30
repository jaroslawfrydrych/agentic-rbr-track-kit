"""Decides which part of each ground texture has which grip: 16 x 16 maps -> model/grip.json, and a live page to look at them -> model/grip.html.
Usage: rbr_grip.py [--watch | --self-test]   (Python, after rbr_textures.py and before rbr_scene.py)
--watch: works again after every change of a texture, a mask, stage.json or this script. The open page reads the new data by itself, no server and no reload.
A map follows the picture. Which pixels show which surface comes from model/grip_masks/NAME.png, same proportions as the texture: black = first surface, green = dirty middle, red = second.
rbr_textures.py writes the masks of its own textures. For your own picture paint a mask by hand and save it after the texture; an older mask is ignored with a warning.
Grip of the surfaces comes from "surfaces" in stage.json. "grip" in stage.json overrides one texture: {"asphalt_worn": ["TARMAC_COARSE_CLEAN_DRY", "GRAVEL_FINE_SHALLOW_DRY", "TARMAC_MEDIUM_CLEAN_DRY"]} = first, middle, second.
sources/route/grip_paint.json holds cells painted by hand in the 3D preview (rbr_preview.py, Surfaces). They go on top of the maps and win: {"asphalt": [[0, 0, 1, 1, row, column, "TARMAC_COARSE_CLEAN_DRY"]]}; the first four numbers are the box of the region, row 0 is at the bottom. On the worn texture a painted TARMAC_FINE_CLEAN cell still becomes one step dirtier, like the rest of the map.
A texture without a mask keeps one grip, the "physical" of its class. Rules: references/exporter.md, "How to fill the 16 x 16 grid". The choice of names and limits is eyeballed, tune in the game."""
import argparse, copy, glob, json, os, subprocess, sys, time
import cv2, numpy as np
from rbr_config import load
from rbr_textures import VERGES, VERGE_N

N, AGES = 16, ('new', 'normal', 'worn')
PAINT = 'sources/route/grip_paint.json'
DRY = [f'{n}_DRY' for n in (*(f'TARMAC_{a}_{b}' for a in ('FINE', 'MEDIUM', 'COARSE') for b in ('CLEAN', 'SPRINKLED', 'COVERED')), *(f'GRAVEL_{a}_{b}' for a in ('FINE', 'MEDIUM', 'COARSE') for b in ('SHALLOW', 'DEEP', 'DEEPER')),
    *(f'{k}_{a}' for k in ('DIRT', 'GRASS') for a in ('HARD', 'MEDIUM', 'SOFT')), 'COBBLE', 'SETT', 'ROUGH_ROUGH', 'ROUGH_VERYROUGH')]   # dry ground names of the exporter (MaterialId), the palette for painting
SECOND, MIDDLE = .5, .4   # share of a cell that must show the surface (eyeballed)


def dirtier(n): return n.replace('_SPRINKLED_', '_COVERED_').replace('_CLEAN_', '_SPRINKLED_') if n.startswith('TARMAC_') else n   # one step more loose dirt
def aged(n, age): return dirtier(n) if age == 'worn' and '_FINE_CLEAN_' in n else n   # traffic brings dirt onto good asphalt


def names_of(tex, cfg):
    """(first, middle, second) physical names of a texture that shows more than one surface."""
    own = cfg.raw.get('grip', {}).get(tex)
    if own:
        if len(own) != 3: sys.exit(f'stage.json, grip, {tex}: give 3 names (first, middle, second)')
        return own
    p = lambda c: cfg.surfaces[c]['physical']; pair = next((k for k, v in VERGES.items() if v == tex), None)
    if pair: return p(pair[0]), dirtier(p(pair[0])), p(pair[1])
    if tex not in ('asphalt', 'asphalt_worn', 'asphalt_sand'): sys.exit(f'texture {tex} has a mask but no grip names: add "grip": {{"{tex}": [first, middle, second]}} to stage.json')
    a = p('asphalt'); size = lambda s: a.replace('_FINE_', f'_{s}_')   # only good asphalt is varied; another choice of yours stays
    return (a, dirtier(a), dirtier(dirtier(a))) if tex == 'asphalt_sand' else (a, size('COARSE'), size('MEDIUM'))   # else: ravelled, patched


def cells(mask):
    """16 x 16 indices 0 first, 1 middle, 2 second. mask: h x w x 3 RGB 0..1, top row of the picture first. Row 0 of the result is the bottom, as in the exporter."""
    q = cv2.resize(mask[::-1].astype('float32'), (N, N), interpolation=cv2.INTER_AREA); return np.where(q[..., 0] >= SECOND, 2, np.where(q[..., 0]+q[..., 1] >= MIDDLE, 1, 0))


def regions(tex, mask, names):
    """A verge atlas gets one region per strip, a tile one region."""
    n = VERGE_N if tex in VERGES.values() else 1; H = mask.shape[0]; out = []
    for k in range(n):
        g = cells(mask[H-(k+1)*H//n:H-k*H//n])   # strip 0 is at the bottom
        if n > 1 and not (g[-1] == 2).mean() > .5 > (g[0] == 2).mean(): sys.exit(f'{tex}, strip {k}: the second surface must be at the top (mask upside down?)')
        out.append({'box': [0, k/n, 1, (k+1)/n], 'repeat_x': n > 1, 'repeat_y': False, **{a: [[aged(names[c], a) for c in row] for row in g] for a in AGES}})
    return out


def ground(cfg):
    """{texture: its one grip without a map} for the textures of the ground classes."""
    out = {}
    for f in sorted(glob.glob(cfg.path('model/textures/*.png'))):
        x = os.path.splitext(os.path.basename(f))[0]; pair = next((k for k, v in VERGES.items() if v == x), None); cls = pair[0] if pair else next((c for c in cfg.surfaces if x == c or x.startswith(c+'_')), None)
        if cls: out[x] = cfg.surfaces[cls]['physical']
    return out


def paint(grip, painted, fallback):
    """Puts the cells painted by hand on a copy of the maps. Everything is checked before the result is used."""
    out = copy.deepcopy(grip); known = {*DRY, *fallback.values(), *(n for R in grip.values() for r in R for row in r['new'] for n in row)}; stop = lambda m: sys.exit(f'{PAINT}: {m}')
    if not isinstance(painted, dict): stop('must be an object: {texture: [cells]}')
    for tex, painted_cells in painted.items():
        if not painted_cells: continue
        if tex not in fallback: stop(f'{tex} is not a ground texture of this project')
        R = out.setdefault(tex, [{'box': [0, 0, 1, 1], 'repeat_x': True, 'repeat_y': True, **{a: [[aged(fallback[tex], a)]*N for _ in range(N)] for a in AGES}}])
        for c in painted_cells:
            if len(c) != 7: stop(f'{tex}: a cell needs 7 values, got {c}')
            *box, row, col, name = c; r = next((r for r in R if np.allclose(r['box'], box, atol=1e-6)), None)
            if r is None: stop(f'{tex}: no region {box}. The maps changed after painting: paint these cells again')
            if not (row in range(N) and col in range(N)): stop(f'{tex}: cell {row}, {col} is outside the 16 x 16 grid')
            if name not in known: stop(f'{tex}: unknown surface {name}')
            for a in AGES: r[a][int(row)][int(col)] = aged(name, a)
    return out


def build(cfg):
    grip, notes = {}, []
    for f in sorted(glob.glob(cfg.path('model/grip_masks/*.png'))):
        tex = os.path.splitext(os.path.basename(f))[0]; t = cfg.path(f'model/textures/{tex}.png')
        if not os.path.isfile(t): notes.append(f'{tex}: mask without a texture, ignored'); continue
        if os.path.getmtime(f) < os.path.getmtime(t): notes.append(f'{tex}: the mask is older than the texture, ignored (check it and save it again)'); continue
        im = cv2.imread(f)
        if im is None: sys.exit(f'cannot read {f}')
        grip[tex] = regions(tex, im[..., ::-1]/255., names_of(tex, cfg))
    missing = sorted(set(cfg.raw.get('grip', {}))-set(grip))
    if missing: notes.append(f'stage.json, grip: no usable mask for {", ".join(missing)}')
    if os.path.isfile(cfg.path(PAINT)): grip = paint(grip, json.load(open(cfg.path(PAINT), encoding='utf-8')), ground(cfg))
    return grip, notes


def write(path, text): open(path+'.tmp', 'w', encoding='utf-8').write(text); os.replace(path+'.tmp', path)   # in one step: the page never reads half a file


def color(n):
    """Colour of a physical name: hue by kind, darker = more loose dirt."""
    k = n.split('_')[0]; h = {'TARMAC': 150, 'GRASS': 105, 'GRAVEL': 5, 'DIRT': 28, 'COBBLE': 265, 'SETT': 285, 'SNOW': 200, 'ICE': 190, 'SAND': 48}.get(k, 330)
    if k == 'TARMAC': h = {'FINE': 150, 'MEDIUM': 75, 'COARSE': 48}.get(n.split('_')[1], 170)-(35 if '_SPRINKLED_' in n else 45 if '_COVERED_' in n else 0)
    return f'hsl({h % 360} {45 if k == "GRASS" else 70}% {26 if k == "GRASS" else 34 if "_COVERED_" in n else 46}%)'


def page(cfg, grip, notes):
    out = [{'name': x, 'fallback': n, 'maps': grip.get(x, []), 't': os.path.getmtime(cfg.path(f'model/textures/{x}.png'))} for x, n in ground(cfg).items()]
    out.sort(key=lambda t: (not t['maps'], t['name'])); used = sorted({t['fallback'] for t in out} | {n for t in out for r in t['maps'] for a in AGES for row in r[a] for n in row})
    write(cfg.path('model/grip.js'), 'data('+json.dumps({'time': time.time(), 'stage': cfg.name, 'notes': notes, 'colors': {n: color(n) for n in used}, 'palette': {n: color(n) for n in dict.fromkeys([*DRY, *used])}, 'textures': out})+')\n'); write(cfg.path('model/grip.html'), HTML)


HTML = r'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Grip on the textures</title><style>
body{font:15px/1.45 system-ui,sans-serif;background:#f6f6f4;color:#1c1c1a;margin:0 auto;padding:24px;max-width:1500px}h1{font-size:25px;margin:0 0 4px}h2{font-size:15px;margin:0}p{margin:3px 0}
#bar{position:sticky;top:0;z-index:2;background:#f6f6f4;padding:10px 0;border-bottom:1px solid #d8d8d2;margin-bottom:16px}#bar label{margin-right:18px;white-space:nowrap}#legend{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
button{font:12px ui-monospace,monospace;color:inherit;border:1px solid #cfcfc8;background:#fff;border-radius:6px;padding:4px 9px;cursor:pointer}button[aria-pressed=true]{outline:3px solid #1c1c1a}i{display:inline-block;width:14px;height:14px;border-radius:3px;vertical-align:-2px;margin-right:6px;border:1px solid #0003}
#list{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,620px),1fr));gap:16px}figure{margin:0;background:#fff;border:1px solid #d8d8d2;border-radius:8px;overflow:hidden}.two{display:grid;grid-template-columns:1fr 1fr;gap:4px;align-items:start}.over{position:relative}img,canvas{width:100%;display:block}canvas{position:absolute;inset:0;height:100%}
figcaption{padding:9px 12px}ul{margin:5px 0;padding:0;list-style:none}#error{background:#c4001a;color:#fff;padding:8px 12px;border-radius:6px;white-space:pre-line}#tip{position:fixed;z-index:3;pointer-events:none;background:#1c1c1a;color:#fff;padding:4px 9px;border-radius:5px;font-size:13px}.small{font-size:13px;color:#55554f}</style>
<h1>Which part of the texture has which grip</h1><p>Left: the texture. Right: the same texture with its grip. Point at a cell to read its name. Click a name to show only that grip.</p><p class="small" id="state">Waiting for data…</p><p id="error" hidden></p>
<div id="bar"><label>Age <select id="age"><option>new</option><option>normal</option><option>worn</option></select></label><label>Opacity <input id="opacity" type="range" min="0" max="100" value="55"></label><label><input id="only" type="checkbox"> only textures with maps</label><div id="legend"></div></div><div id="list"></div>
<p class="small">A triangle takes the smallest region that wholly contains it, otherwise the fallback of the texture. Where two textures blend, their grip blends too. This is the dry state; the exporter derives damp and wet.</p><div id="tip" hidden></div>
<script>
let D, pick = null; const $ = i => document.getElementById(i), el = (t, h) => { const e = document.createElement(t); e.innerHTML = h || ''; return e }, dot = n => `<i style="background:${D.colors[n]}"></i>`
function at(t, u, v) { let n = t.fallback; for (const r of t.maps) { const [a, b, c, d] = r.box; if (u >= a && u < c && v >= b && v < d) n = r[$('age').value][Math.floor((v-b)/(d-b)*16)][Math.floor((u-a)/(c-a)*16)] } return n }
function card(t) {
  const f = el('figure'), src = `textures/${t.name}.png?${t.t}`, rows = 16*Math.max(1, t.maps.length), count = {}
  f.innerHTML = `<div class="two"><div class="over"><img loading="lazy" src="${src}" alt="Texture ${t.name}"></div><div class="over"><img loading="lazy" src="${src}" alt=""><canvas width="512" height="${rows*16}" role="img" aria-label="Grip on ${t.name}"></canvas></div></div>`
  const k = f.querySelector('canvas'), c = k.getContext('2d')
  for (let j = 0; j < rows; j++) for (let i = 0; i < 16; i++) { const n = at(t, (i+.5)/16, (j+.5)/rows), y = (rows-1-j)*16, off = pick && pick != n; count[n] = (count[n]||0)+1
    c.globalAlpha = off ? .75 : $('opacity').value/100; c.fillStyle = off ? '#fff' : D.colors[n]; c.fillRect(i*32, y, 32, 16); c.globalAlpha = .3; c.strokeRect(i*32+.5, y+.5, 32, 16) }
  if (pick && !count[pick]) return null
  k.onmousemove = e => { const r = k.getBoundingClientRect(), d = $('tip'), n = at(t, Math.min((e.clientX-r.left)/r.width, .999), Math.max(0, Math.min(1-(e.clientY-r.top)/r.height, .999))); d.hidden = false; d.innerHTML = dot(n)+n; d.style.left = Math.min(e.clientX+14, innerWidth-d.offsetWidth-8)+'px'; d.style.top = e.clientY+16+'px' }; k.onmouseleave = () => $('tip').hidden = true
  f.append(el('figcaption', `<h2>${t.name}</h2><ul>${Object.entries(count).sort((a, b) => b[1]-a[1]).map(([n, q]) => `<li>${dot(n)}${n}, ${Math.max(1, Math.round(q*100/rows/16))}% of cells</li>`).join('')}</ul>${t.maps.length ? `<p class="small">Fallback: ${t.fallback}</p>` : '<p class="small">No map: one grip everywhere</p>'}`)); return f }
function draw() {
  if (!D) return; $('legend').replaceChildren(...Object.keys(D.colors).map(n => { const b = el('button', dot(n)+n); b.setAttribute('aria-pressed', pick == n); b.onclick = () => { pick = pick == n ? null : n; draw() }; return b }))
  $('list').replaceChildren(...D.textures.filter(t => !$('only').checked || t.maps.length).map(card).filter(Boolean)) }
function data(d) { const e = $('error'), text = d.error ? 'The last change failed. '+d.error : (d.notes || []).join('\n'); if (e.textContent != text) e.textContent = text; e.hidden = !text; if (d.error || D && D.time == d.time) return
  D = d; if (!D.colors[pick]) pick = null; $('state').textContent = D.stage+', state of '+new Date(d.time*1000).toLocaleString()+'. With --watch running the page updates itself.'; draw() }
function read() { const s = document.createElement('script'); s.src = 'grip.js?'+Date.now(); s.onload = s.onerror = () => s.remove(); document.head.append(s) }
for (const i of ['age', 'opacity', 'only']) $(i).oninput = draw; read(); setInterval(read, 2000)
</script></html>'''


def self_test():
    A, M = 'TARMAC_FINE_CLEAN_DRY', 'GRAVEL_FINE_DEEP_DRY'; full = [0, 0, 1, 1]; fb = {'asphalt': A, 'gravel': M}
    old = {'asphalt': [{'box': full, 'repeat_x': False, 'repeat_y': False, **{a: [[aged(A, a)]*N for _ in range(N)] for a in AGES}}]}
    g = paint(old, {'asphalt': [[*full, 2, 3, M]], 'gravel': [[*full, 0, 15, A]]}, fb)
    assert all(g['asphalt'][0][a][2][3] == M for a in AGES) and g['asphalt'][0]['new'][2][4] == A and old['asphalt'][0]['new'][2][3] == A
    assert g['gravel'][0]['repeat_x'] and g['gravel'][0]['worn'][0][15] == dirtier(A) and g['gravel'][0]['worn'][1][15] == M
    assert paint(old, {'nothing': []}, fb) == old
    for bad in ([], {'x': [[*full, 0, 0, A]]}, {'asphalt': [[0, 0, 1, .5, 0, 0, A]]}, {'asphalt': [[*full, 16, 0, A]]}, {'asphalt': [[*full, 0, 0, 'NOPE']]}, {'asphalt': [[0, 0]]}):
        try: paint(old, bad, fb)
        except SystemExit: continue
        raise AssertionError(bad)
    print('self-test ok')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--watch', action='store_true'); ap.add_argument('--self-test', action='store_true'); a = ap.parse_args()
    if a.self_test: return self_test()
    cfg = load()
    if not a.watch:
        grip, notes = build(cfg); os.makedirs(cfg.path('model'), exist_ok=True); write(cfg.path('model/grip.json'), json.dumps(grip)); page(cfg, grip, notes)
        for n in notes: print('WARNING', n)
        for x, R in grip.items(): v, c = np.unique([n for r in R for row in r['new'] for n in row], return_counts=True); print(f'{x:22}{len(R)} region(s)  '+', '.join(f'{n} {100*k//c.sum()}%' for n, k in sorted(zip(v, c), key=lambda q: -q[1])))
        return print(f'model/grip.json: {len(grip)} textures with maps; look at model/grip.html')
    seen = None; stage = os.environ.get('RBR_STAGE') or cfg.path('stage.json')
    while True:
        now = [(f, os.path.getmtime(f)) for f in sorted([*glob.glob(cfg.path('model/textures/*.png')), *glob.glob(cfg.path('model/grip_masks/*.png')), cfg.path(PAINT), stage, os.path.abspath(__file__)]) if os.path.isfile(f)]
        if now != seen:
            r = subprocess.run([sys.executable, os.path.abspath(__file__)], capture_output=True, text=True); seen = now; print(time.strftime('%H:%M:%S'), (r.stdout if not r.returncode else r.stderr).strip().split('\n')[-1], flush=True)
            if r.returncode: write(cfg.path('model/grip.js'), 'data('+json.dumps({'time': time.time(), 'error': r.stderr.strip().split('\n')[-1]})+')\n')
        time.sleep(1)


if __name__ == '__main__': main()
