// Surfaces view: a board of 16 x 16 grip cells on a texture. Row 0 is the bottom of the picture (small V), column 0 the left side (small U).
const materialName = (id) => { const [a, ...r] = id.toLowerCase().split('_'); return a[0].toUpperCase() + a.slice(1) + (r.length ? ` ${r.join(', ')}` : '') }   // TARMAC_FINE_CLEAN_DRY -> Tarmac fine, clean, dry

const $ = (q, e = document) => e.querySelector(q)

export function surfacesView({ el, api, toast, memory, remember }) {
  const W = $('#surfaces'), ob = $('#board img'), pl = $('#board canvas'), c = pl.getContext('2d'), ST = $('#save-state')
  let D = null, tex = null, layers = [], level = 0, wear = 0, brush = memory.brush ?? 'TARMAC_FINE_CLEAN_DRY', size = 1, isOpen = false
  let M = new Map(), S = new Map(), undoStack = [], cursor = null, painting = false, saving = false, error = null, timer

  const key = (x, r, i, j) => [x, r[0], r[1], r[2], r[3], i, j].join()
  const toMap = (m) => new Map(Object.entries(m).flatMap(([x, cells]) => cells.map((p) => [[x, ...p.slice(0, 6)].join(), p[6]])))
  const toFile = (m) => { const o = {}; for (const [k, n] of m) { const [x, ...q] = k.split(','); (o[x] ??= []).push([...q.map(Number), n]) } return o }
  const mat = (n) => D.mat.find((q) => q[0] === n) ?? [n, '#808080', materialName(n), ''], fromLetter = (l) => D.mat[l.charCodeAt(0) - 65][0]
  const beside = (a, b) => a[2] <= b[0] || b[2] <= a[0] || a[3] <= b[1] || b[3] <= a[1]
  const count = (x) => { let n = 0; for (const k of M.keys()) if (k.startsWith(`${x},`)) n++; return n }

  // Regions, the largest first; those that do not overlap make one board. No map: the whole texture has its one grip.
  function choose(x) {
    tex = D.tex.find((t) => t.x === x) ?? D.tex[0]; layers = []
    const reg = tex.reg.length ? tex.reg : [[0, 0, 1, 1, tex.fallback.map((l) => l.repeat(256))]]
    for (const r of reg) { const w = layers.find((q) => q[0][2] - q[0][0] === r[2] - r[0] && q[0][3] - q[0][1] === r[3] - r[1] && q.every((p) => beside(p, r))); w ? w.push(r) : layers.push([r]) }
    level = Math.min(level, layers.length - 1)
  }
  const grid = () => { const r = layers[level][0]; return { nu: Math.round(16 / (r[2] - r[0])), nv: Math.round(16 / (r[3] - r[1])) } }
  function cell(i, j) {   // i = row from the bottom, j = column, counted over the whole texture
    const { nu, nv } = grid(), u = (j + 0.5) / nu, v = (i + 0.5) / nv, r = layers[level].find((q) => u > q[0] && u < q[2] && v > q[1] && v < q[3]); if (!r) return null
    const a = i - Math.round(r[1] * nv), b = j - Math.round(r[0] * nu), k = key(tex.x, r, a, b), m = M.get(k), s = S.get(k)
    return { k, a, b, manual: m != null, n: m === s || (!m && !s) ? fromLetter(r[4][wear][a * 16 + b]) : m ?? null }   // null: erased, waits for the new maps
  }

  // ---------- board ----------
  function draw() {
    if (!tex || !isOpen) return
    const { nu, nv } = grid(), g = Math.min(devicePixelRatio, 2), width = pl.clientWidth, height = pl.clientHeight; if (!width) return
    pl.width = width * g; pl.height = height * g; c.setTransform(g, 0, 0, g, 0, 0)
    const X = (j) => Math.round((j / nu) * width), Y = (i) => Math.round((1 - i / nv) * height), opacity = $('#opacity').value / 100
    const dots = []
    for (let i = 0; i < nv; i++) for (let j = 0; j < nu; j++) {
      const p = cell(i, j); if (!p) continue
      const x = X(j), y = Y(i + 1), a = X(j + 1) - x, b = Y(i) - y
      if (p.n) { c.globalAlpha = opacity; c.fillStyle = mat(p.n)[1]; c.fillRect(x, y, a, b) }
      if (p.manual) dots.push([x + a / 2, y + b / 2, Math.max(1.6, Math.min(4, Math.min(a, b) / 6))])
    }
    c.globalAlpha = 1; c.lineWidth = 1
    for (const [n, step, color] of [[nu, 1, '#0002'], [nu, 16, '#000a']]) { c.strokeStyle = color; c.beginPath(); for (let j = step; j < n; j += step) { c.moveTo(X(j) + 0.5, 0); c.lineTo(X(j) + 0.5, height) } for (let i = step; i < nv; i += step) { c.moveTo(0, Y(i) + 0.5); c.lineTo(width, Y(i) + 0.5) } c.stroke() }
    for (const [x, y, r] of dots) { c.beginPath(); c.arc(x, y, r, 0, 7); c.fillStyle = '#ffd21f'; c.fill(); c.lineWidth = 1.2; c.strokeStyle = '#212a3a'; c.stroke() }
    if (cursor) { const [i0, j0, i1, j1] = range(); c.lineWidth = 4; c.strokeStyle = '#212a3a'; c.strokeRect(X(j0), Y(i1), X(j1) - X(j0), Y(i0) - Y(i1)); c.lineWidth = 2; c.strokeStyle = 'white'; c.strokeRect(X(j0), Y(i1), X(j1) - X(j0), Y(i0) - Y(i1)) }
    const p = cursor && cell(...cursor)
    $('#under-cursor').replaceChildren(...(!p ? ['Hover a cell to see its material.'] : p.n ? [swatch(mat(p.n)[1]), mat(p.n)[2] + (p.manual ? ' (painted by hand)' : '')] : ['Will return to the computed one']))
  }
  const range = () => { const { nu, nv } = grid(), w = (size - 1) >> 1, i = Math.max(0, cursor[0] - w), j = Math.max(0, cursor[1] - w); return [i, j, Math.min(nv, i + size), Math.min(nu, j + size)] }
  const fromMouse = (e) => { const r = pl.getBoundingClientRect(), { nu, nv } = grid(), clamp = (q, n) => Math.max(0, Math.min(n - 1, Math.floor(q * n))); return [clamp(1 - (e.clientY - r.top) / r.height, nv), clamp((e.clientX - r.left) / r.width, nu)] }
  function paintCells() { const [i0, j0, i1, j1] = range(); for (let i = i0; i < i1; i++) for (let j = j0; j < j1; j++) { const p = cell(i, j); if (p) brush ? M.set(p.k, brush) : M.delete(p.k) } }
  function strokeTo(a, b) { const n = Math.max(Math.abs(a[0] - b[0]), Math.abs(a[1] - b[1]), 1); for (let q = 1; q <= n; q++) { cursor = [0, 1].map((k) => Math.round(a[k] + ((b[k] - a[k]) * q) / n)); paintCells() } }   // a fast mouse leaves no gaps
  const equal = (a, b) => a.size === b.size && [...a].every(([k, n]) => b.get(k) === n)
  const endStroke = (earlier) => { if (!equal(earlier, M)) { undoStack.push(earlier); if (undoStack.length > 100) undoStack.shift(); save() } refreshAll() }
  function change(f) { const earlier = new Map(M); f(); endStroke(earlier) }

  let earlier = null
  pl.onpointerdown = (e) => {
    if (e.button) return; cursor = fromMouse(e)
    if (e.altKey) { const p = cell(...cursor); if (p?.n) takeBrush(p.n); return }
    pl.setPointerCapture(e.pointerId); earlier = new Map(M); painting = true; paintCells(); draw()
  }
  pl.onpointermove = (e) => { const k = fromMouse(e); if (cursor && k.join() === cursor.join()) return; if (painting) strokeTo(cursor, k); cursor = k; draw() }
  pl.onpointerup = pl.onpointercancel = () => { if (painting) { painting = false; endStroke(earlier) } }
  pl.onpointerleave = () => { if (!painting) { cursor = null; draw() } }
  pl.onkeydown = (e) => {
    const d = { ArrowUp: [1, 0], ArrowDown: [-1, 0], ArrowRight: [0, 1], ArrowLeft: [0, -1] }[e.key], { nu, nv } = grid()
    if (d) { cursor = cursor ? [Math.max(0, Math.min(nv - 1, cursor[0] + d[0])), Math.max(0, Math.min(nu - 1, cursor[1] + d[1]))] : [nv - 1, 0]; draw() } else if ((e.key === ' ' || e.key === 'Enter') && cursor) change(paintCells); else return
    e.preventDefault()
  }
  const undo = () => { if (painting || !undoStack.length) return; M = undoStack.pop(); save(); refreshAll() }

  // ---------- saving: one at a time, after every stroke ----------
  function accept(o) { const current = tex?.x ?? memory.texture; D = { ...o.data, mat: o.data.mat.map(([n, color, , about]) => [n, color, materialName(n), about]) }; S = toMap(o.paint); choose(current) }
  function save() { clearTimeout(timer); timer = setTimeout(send, 500); showSaveState() }
  async function send() {
    if (saving || painting) return saving ? undefined : save()
    if (equal(M, S)) { error = null; return showSaveState() }
    saving = true; error = null; showSaveState(); const sent = new Map(M)
    try { accept(await api('surfaces', 'PUT', { paint: toFile(sent), before: toFile(S) })) } catch (e) {
      error = e instanceof TypeError ? 'No connection to the server. Start rbr_preview.py again.' : e.message
      if (e.status === 409) try { accept(await api('surfaces')); M = new Map(S); undoStack = []; toast(error); error = null } catch {}
    }
    saving = false; refreshAll(); if (!error && !equal(M, S)) send()
  }
  function showSaveState() {
    const pending = !equal(M, S); ST.classList.toggle('error', !!error)
    $('span', ST).textContent = error ? `Not saved. ${error}` : saving || pending ? 'Saving and recalculating…' : M.size ? `Saved, hand-painted cells: ${M.size}` : 'No manual changes'
    $('button', ST).hidden = !error; $('#undo').disabled = !undoStack.length; $('#clear').disabled = !tex || !count(tex.x)
  }
  $('button', ST).onclick = send
  addEventListener('beforeunload', (e) => { if (D && !equal(M, S)) e.preventDefault() })

  // ---------- list, palette, settings ----------
  const swatch = (color) => { const i = el('i'); i.style.background = color; return i }
  function takeBrush(n) { brush = n; remember({ brush: n }); drawPalette() }
  function drawPalette() {
    $('#palette').replaceChildren(...[['', 'none', 'Eraser', 'Restores the material computed from the texture image.'], ...D.mat].map(([n, color, name, about]) => {
      const b = el('button', { title: [n, about].filter(Boolean).join('\n'), onclick: () => takeBrush(n) }, swatch(color), name); b.setAttribute('aria-pressed', brush === n); if (!n) b.className = 'eraser'; return b
    }))
    $('#brush-info').textContent = brush || 'Restores the material computed from the texture image.'
  }
  function drawList() {
    const L = $('#textures'), groups = [['On the track, with a grid', (t) => t.used && t.reg.length], ['On the track, single material', (t) => t.used && !t.reg.length], ['Not used in the scene', (t) => !t.used]], y = L.scrollTop
    L.replaceChildren(...groups.flatMap(([title, f]) => { const T = D.tex.filter(f); return T.length ? [el('h2', { textContent: title }), ...T.map((t) => {
      const n = count(t.x), im = el('img', { src: `/data/textures/${t.x}.png`, alt: '', loading: 'lazy', onerror: () => { im.onerror = null; im.src = `/textures/${t.x}.png` } })
      const b = el('button', { onclick: () => { cursor = null; level = 9; choose(t.x); remember({ texture: t.x }); refreshAll() } }, im, el('span', {}, el('b', { textContent: t.x }), el('small', { textContent: t.about })), ...(n ? [el('b', { className: 'no', textContent: n, title: 'Hand-painted cells' })] : []))
      b.toggleAttribute('aria-current', t.x === tex.x); return b
    })] : [] })); L.scrollTop = y
  }
  const choice = (q, options, current, f) => $(q).replaceChildren(...options.map(([n, w]) => { const b = el('button', { textContent: n, onclick: () => { f(w); refreshAll() } }); b.setAttribute('aria-pressed', w === current); return b }))
  function refreshAll() {
    if (!D || !isOpen) return
    const src = `/textures/${tex.x}.png?${tex.t}`; if (ob.getAttribute('src') !== src) { ob.src = src; ob.alt = `Texture ${tex.x}` }
    $('#surface-name').textContent = tex.x; $('#surface-info').textContent = tex.about
    $('#areas').hidden = $('#areas-info').hidden = layers.length < 2
    choice('#areas', layers.map((w, i) => [w.length > 1 ? `Regions (${w.length})` : 'Whole texture', i]), level, (w) => { level = w; cursor = null })
    choice('#wear', [['New', 0], ['Medium', 1], ['High', 2]], wear, (w) => (wear = w))
    choice('#brush-size', [['1', 1], ['2', 2], ['4', 4], ['8', 8]], size, (w) => (size = w))
    $('#fallback').textContent = mat(fromLetter(tex.fallback[wear]))[2].toLowerCase()
    drawList(); drawPalette(); showSaveState(); draw()
  }
  $('#opacity').oninput = draw; $('#undo').onclick = undo
  $('#clear').onclick = () => change(() => { for (const k of [...M.keys()]) if (k.startsWith(`${tex.x},`)) M.delete(k) })
  new ResizeObserver(draw).observe(pl)
  ob.onload = () => { $('#board').style.setProperty('--shape', ob.naturalWidth / ob.naturalHeight); draw() }

  return {
    get isOpen() { return isOpen },
    async open() {
      isOpen = true; W.hidden = false
      if (!saving && equal(M, S)) { try { const o = await api('surfaces'); if (!saving && equal(M, S)) { const next = toMap(o.paint); if (!equal(next, S)) undoStack = []; const first = !D; if (first) level = 9; accept(o); M = new Map(S) } } catch (e) { if (!D) { isOpen = false; W.hidden = true } throw e } }
      refreshAll()
    },
    close() { isOpen = false; W.hidden = true },
    onKey(e) { if ((e.metaKey || e.ctrlKey) && !e.shiftKey && e.code === 'KeyZ') { e.preventDefault(); undo() } }
  }
}
