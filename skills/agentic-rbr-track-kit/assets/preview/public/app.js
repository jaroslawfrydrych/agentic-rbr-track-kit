import * as THREE from 'three'
import { rawColor, NAMES, LAYERS, load } from './scene.js'
import { surfacesView } from './surfaces.js'
import { buildPanel } from './build.js'
import { pacenotesPanel } from './pacenotes.js'
import { motion } from './motion.js'

const $ = (q, e = document) => e.querySelector(q), $$ = (q) => [...document.querySelectorAll(q)]
const el = (tag, props = {}, ...children) => { const e = Object.assign(document.createElement(tag), props); e.append(...children); return e }
const num = (n, m = 0) => n.toLocaleString('en-US', { minimumFractionDigits: m, maximumFractionDigits: m })

let toastTimer
function toast(t) { const k = $('#toast'); k.textContent = t; k.hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => (k.hidden = true), 3500) }
async function api(url, method = 'GET', data) {
  const r = await fetch(`/api/${url}`, { method: method, ...(method !== 'GET' && { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data ?? {}) }) })
  const o = await r.json(); if (!r.ok) throw Object.assign(new Error(o.error), { status: r.status }); return o
}
const attempt = (f) => async (...a) => { try { return await f(...a) } catch (e) { console.error(e); toast(e instanceof TypeError ? 'No connection to the server. Start the preview again.' : e.message) } }

// ---------- start: wait for the data, then the scene ----------
const loader = $('#loading')
let state = await api('state')
const KEY = `preview2:${state.stage}`
const memory = JSON.parse(localStorage[KEY] ?? '{}'), remember = (what) => { Object.assign(memory, what); localStorage[KEY] = JSON.stringify(memory) }
while (!state.ready) {
  $('p', loader).textContent = state.error ? `Scene export failed: ${state.error}` : 'First run: preparing data from the Blender scene. This takes about 15 seconds.'
  await new Promise((r) => setTimeout(r, 1000)); state = await api('state')
}
$('p', loader).textContent = ''
const canvas = $('#view'), R = new THREE.WebGLRenderer({ canvas: canvas, context: canvas.getContext('webgl2', { alpha: false, antialias: true, powerPreference: 'high-performance' }), reversedDepthBuffer: true })
R.outputColorSpace = THREE.LinearSRGBColorSpace; const SKY = rawColor('#dfe4e8')   // the shader writes final sRGB, so no conversion; alpha: false, otherwise branches get bright outlines
let K = null
const S = await load(R.capabilities.getMaxAnisotropy(), (q) => ($('progress').value = q), () => K?.redraw()), { L } = S
let saveTimer
K = motion(L, (s) => { clearTimeout(saveTimer); saveTimer = setTimeout(() => remember({ camera: { mode: s.mode, speed: s.speed, top: s.top, fly: s.fly, drive: s.drive } }), 400) })
if (memory.camera) Object.assign(K.s, memory.camera); else K.toMetre(0, false)
$('#name').textContent = S.data.name; document.title = `${S.data.name}: preview`
const version = state.version
if (!state.surfaces) Object.assign($('[data-view=surfaces]'), { disabled: true, title: 'No grip map yet: it is made with the scene (Build, or rbr_grip.py)' })

// ---------- layers ----------
const ALL = Object.keys(NAMES), COLLIDERS = ALL.filter((w) => w.startsWith('col_') || w === 'brake_wall')
const PRESETS = { Appearance: ALL.filter((w) => !COLLIDERS.includes(w) && w !== 'cameras' && w !== 'clipping'), Collisions: ['driveline', 'terrain', 'lines', 'tapes', ...COLLIDERS], Everything: ALL }
let visibleLayers = new Set(memory.layers ?? PRESETS.Appearance)
if (!memory.pacenotesLayer) { visibleLayers.add('pacenotes'); remember({ pacenotesLayer: true }) }   // a layer newer than the saved settings
function layers() {
  for (const w of ALL) { S.showLayer(w, visibleLayers.has(w)); const p = $(`#layers [value=${w}]`); if (p) p.checked = visibleLayers.has(w) }
  remember({ layers: [...visibleLayers] })
}
$('#layers').append(el('div', { className: 'presets' }, ...Object.entries(PRESETS).map(([n, z]) => el('button', { textContent: n, onclick: () => { visibleLayers = new Set(z); layers() } }))),
  ...LAYERS.flatMap(([title, list]) => [el('h2', { textContent: title }), ...list.map(([id, name, color]) => {
    const i = el('i'); if (color) i.style.background = color
    return el('label', {}, el('input', { type: 'checkbox', value: id, onchange: (e) => { e.target.checked ? visibleLayers.add(id) : visibleLayers.delete(id); layers() } }), name, i)
  })]))
if (!S.data.objects.some(([, w]) => w === 'clipping')) $('#layers [value=clipping]').parentElement.after(el('small', { textContent: 'This scene has no clipping walls.' }))
layers()
for (const w of ['lines', 'col_zones']) if (!S.has(w)) $(`#layers [value=${w}]`).parentElement.remove()   // optional: most stages have none

// ---------- fog of the weathers in TrackSettings ----------
const fogs = await api('fogs').catch(() => ({}))
if (Object.keys(fogs).length) {
  const picker = el('select', { ariaLabel: 'Fog', onchange: () => { remember({ fog: picker.value }); K.redraw() } }, el('option', { value: '', textContent: 'Off' }), ...Object.entries(fogs).map(([n, w]) => el('option', { value: n, textContent: `${n[0].toUpperCase() + n.slice(1)}, ${num(w.far)} m` })))
  picker.value = memory.fog in fogs ? memory.fog : ''
  $('#layers').append(el('h2', { textContent: 'Fog' }), picker, el('small', { textContent: 'Fog of each weather in the track settings. Rain, clouds and light are not shown. Not used in the top view.' }))
}
for (const w of Object.values(fogs)) { w.color = new THREE.Color().setRGB(...w.color, THREE.LinearSRGBColorSpace); w.backdrop = w.color.clone().lerp(SKY, w.sky) }   // SkyboxSaturation: 0 = sky in the fog colour

// ---------- panels and views ----------
function panel(id) { for (const b of $$('[data-panel]')) { const on = b.dataset.panel === id && b.ariaExpanded !== 'true'; b.ariaExpanded = on; $(`#${b.dataset.panel}`).hidden = !on } remember({ panel: $('.panel:not([hidden])')?.id }); K.redraw() }
for (const b of $$('[data-panel]')) b.onclick = () => panel(b.dataset.panel)
const surfaces = surfacesView({ el, api, toast, memory, remember })
const setView = attempt(async (id) => {
  const on = id === 'surfaces'; remember({ surfaces: on }); K.keys.clear()
  if (on) { if (K.s.playing) K.play(); document.body.dataset.mode = id; mark(id); try { await surfaces.open() } catch (e) { setView(K.s.mode); throw e } } else { surfaces.close(); K.setView(id); K.redraw(); canvas.focus() }
})
const mark = (id) => { for (const b of $$('[data-view]')) b.toggleAttribute('aria-current', b.dataset.view === id) }
for (const b of $$('[data-view]')) b.onclick = () => setView(b.dataset.view)

const slider = $('#slider'), end = Math.floor(L.stop); slider.max = end
for (let m = 0; m < L.finish - 200; m += 500) { const s = el('span', { textContent: m ? num(m) : 'start' }); s.style.left = `${(m / end) * 100}%`; $('#ticks').append(s) }
{ const s = el('span', { className: 'finish', textContent: 'finish' }); s.style.left = `${(L.finish / end) * 100}%`; $('#ticks').append(s) }
slider.oninput = () => K.toMetre(+slider.value, false)
$('#go').onclick = () => { K.play(); canvas.focus() }
for (const b of $$('[data-v]')) b.onclick = () => K.speed(+b.dataset.v)

// ---------- notes ----------
let notes = [], session = null, newSession = false, card = null, draft = ''
// Images of the open note: added = not saved yet (data URLs), removed = saved ones to remove on Save. A new note keeps its draft.
let draftImages = [], added = draftImages, removed = new Set()
const F = $('#card'), field = $('textarea', F)
const shortPlace = (u) => u.track.split('; ').join(' / ')
async function loadNotes() {
  if (!newSession && !state.sessions.some((s) => s.id === session)) session = state.sessions[0]?.id ?? null
  notes = session && !newSession ? await api(`sessions/${session}`) : []; drawNotes()
}
function drawNotes() {
  const picker = $('#session'); picker.replaceChildren(...(newSession || !state.sessions.length ? [el('option', { value: '', textContent: 'New session' })] : []), ...state.sessions.map((s) => { const [d, n] = s.id.split('_'); return el('option', { value: s.id, textContent: `${d}, session ${n} (${s.open} of ${s.count} open)` }) }))
  picker.value = newSession ? '' : session ?? ''
  $('#counter').textContent = notes.filter((u) => u.status === 'open').length
  $('#list').replaceChildren(...(notes.length ? notes.map((u) => el('li', { className: u.status }, el('button', { onclick: () => openNote(u, true) }, el('b', { className: 'no', textContent: u.no }), el('span', { textContent: u.text }), el('small', { textContent: [u.images.length && `${u.images.length} image${u.images.length > 1 ? 's' : ''}`, shortPlace(u)].filter(Boolean).join(' · ') })))) : [el('p', { textContent: 'Click a place on the track to stick a note. It is saved in the markdown file of this session.' })]))
  $('#file').hidden = !notes.length; $('#file code').textContent = `notes/${session}.md`
  for (const z of markers) if (z.note) z.e.remove()
  markers = markers.filter((z) => !z.note)
  for (const u of notes) if (u.place) marker(u.place, el('button', { className: `no ${u.status}`, textContent: u.no, title: u.text, onclick: () => openNote(u) }), { note: true, x: 0, y: -100 })
  K.redraw()
}
$('#session').onchange = attempt(async (e) => { newSession = !e.target.value; session = e.target.value || null; closeNote(); await loadNotes() })
$('#new-session').onclick = () => { newSession = true; closeNote(); notes = []; drawNotes(); toast('The next note starts a new session.') }
$('#file button').onclick = async () => { await navigator.clipboard.writeText(`notes/${session}.md`); toast('Path copied.') }

const objectText = (t) => `\`${t.name}\` (${[NAMES[t.layer] ?? t.layer, t.physics].filter(Boolean).join(', ')})`
function openNote(u, flyThere) {   // u: a saved note, or a hit on a new place
  const isNew = !u.no, same = card && !card.no && isNew
  if (card && !card.no) draft = field.value
  card = u; F.hidden = false; const p = u.place
  $('header strong', F).textContent = isNew ? 'New note' : `Note ${u.no}`
  $('.what', F).textContent = u.object.replaceAll('`', '')
  $('.where', F).textContent = [p && `X ${p[0].toFixed(2)}  Y ${p[1].toFixed(2)}  Z ${p[2].toFixed(2)}`, isNew ? u.passes.map((q) => `${num(q.m)} m, ${num(Math.abs(q.side), 1)} m ${q.side > 0 ? 'right' : 'left'}`).join(' / ') : shortPlace(u)].filter(Boolean).join('\n')
  $('.where', F).style.whiteSpace = 'pre-line'
  if (!same) { field.value = isNew ? draft : u.text; added = isNew ? draftImages : []; removed = new Set() }
  drawImages()
  $('.followups', F).hidden = !u.followups; $('.followups', F).textContent = u.followups ?? ''
  for (const q of ['.remove', '.status']) $(q, F).hidden = isNew
  $('.remove', F).className = 'remove'; $('.remove', F).textContent = 'Delete'; $('.status', F).textContent = u.status === 'done' ? 'Reopen' : 'Done'
  pin.e.hidden = !isNew; if (isNew) pin.p = p
  S.highlight(isNew ? u.ob : null); if (flyThere && p) K.toPoint(p)
  K.redraw(); frame(); field.focus({ preventScroll: true })
}
function drawImages() {
  const thumbnail = (src, remove) => el('span', {},
    el('button', { type: 'button', className: 'large', ariaLabel: 'Show the image', onclick: () => { $('#lightbox img').src = src; $('#lightbox').showModal() } }, el('img', { src, alt: '' })),
    el('button', { type: 'button', className: 'detach', textContent: '×', ariaLabel: 'Remove the image', title: 'Remove', onclick: () => { remove(); drawImages() } }))
  const list = added, saved = (card?.images ?? []).filter((f) => !removed.has(f)), k = $('.images', F)
  k.replaceChildren(...saved.map((f) => thumbnail(`/notes/images/${f}`, () => removed.add(f))), ...list.map((d) => thumbnail(d, () => list.splice(list.indexOf(d), 1))))
  k.hidden = !k.childElementCount; K.redraw()   // the card changed its height
}
const IMAGE_TYPES = $('.choose', F).accept.split(',')
async function attach(files) {
  const list = added   // the reading takes a moment: the images stay with the note that was open
  for (const p of files) {
    if (!IMAGE_TYPES.includes(p.type)) { toast('Only PNG, JPEG, GIF or WebP images.'); continue }
    if (p.size > 15e6) { toast('This image is larger than 15 MB.'); continue }
    if (list.length >= 10) { toast('At most 10 images at once. Save, then add more.'); break }
    list.push(await new Promise((ok, fail) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = () => fail(r.error); r.readAsDataURL(p) }))
  }
  if (list === added && card) drawImages()
}
const toSend = () => added.map((d) => d.slice(d.indexOf(',') + 1))
$('.attach', F).onclick = () => $('.choose', F).click()
$('.choose', F).onchange = attempt(async (e) => { const files = [...e.target.files]; e.target.value = ''; await attach(files) })
addEventListener('paste', attempt(async (e) => {
  const files = [...e.clipboardData.files].filter((p) => p.type.startsWith('image/'))
  if (!files.length || surfaces.isOpen || (e.target === field && e.clipboardData.types.includes('text/plain'))) return   // text pastes as usual
  e.preventDefault()
  if (!card) return toast('First click a place on the track or open a note, then paste.')
  await attach(files)
}))
$('#lightbox').onclick = () => $('#lightbox').close()
function closeNote() { if (!card) return; if (!card.no) draft = field.value; card = null; F.hidden = true; pin.e.hidden = true; S.highlight(null); canvas.focus() }
const afterChange = async () => { state = await api('state'); await loadNotes() }
F.onsubmit = attempt(async (e) => {
  e.preventDefault(); const k = card, text = field.value
  if (!k || !text.trim() || F.inert) return
  F.inert = true
  try {
    if (k.no) await api(`sessions/${session}/notes/${k.no}`, 'PATCH', { text, images: toSend(), removed: [...removed] })
    else { const w = await api('notes', 'POST', { session: newSession ? null : session, place: k.place, passes: k.passes, object: k.object, text, images: toSend() }); session = w.id; newSession = false; field.value = draft = ''; added = draftImages = [] }
  } finally { F.inert = false }
  closeNote(); if (!k.no) draft = ''; await afterChange()
})
$('.close', F).onclick = closeNote
$('.status', F).onclick = attempt(async () => { const k = card; await api(`sessions/${session}/notes/${k.no}`, 'PATCH', { status: k.status === 'done' ? 'open' : 'done', ...(field.value.trim() && field.value !== k.text && { text: field.value }), images: toSend(), removed: [...removed] }); closeNote(); await afterChange() })
$('.remove', F).onclick = attempt(async (e) => { const b = e.target; if (!b.classList.contains('sure')) { b.classList.add('sure'); b.textContent = 'Delete for good?'; return } await api(`sessions/${session}/notes/${card.no}`, 'DELETE'); closeNote(); await afterChange() })

// ---------- HTML markers above the scene ----------
let markers = []; const overlay = $('#markers'), vec = new THREE.Vector3()
function marker(p, e, w = {}) { const z = { p, e, x: -50, y: -50, dist: 600, ...w }; overlay.append(e); markers.push(z); return z }
const pin = marker([0, 0, 0], el('div', { className: 'pin', hidden: true }), { dist: Infinity })
for (let m = 0; m < L.finish - 50; m += 100) { const p = L.atMetre(m).p; marker([p[0], p[1], p[2] + 0.3], el('div', { className: m ? 'metre' : 'metre bar', textContent: m ? num(m) : 'START' }), { metre: m, dist: 160 }) }
marker(L.atMetre(L.finish).p, el('div', { className: 'metre bar', textContent: 'FINISH' }), { metre: 0, dist: 400 })
const toScreen = (p, cam) => { vec.set(...p).applyMatrix4(cam.matrixWorldInverse); const dist = -vec.z; vec.applyMatrix4(cam.projectionMatrix); return { x: (vec.x + 1) / 2 * innerWidth, y: (1 - vec.y) / 2 * innerHeight, dist } }
function placeMarkers(cam) {
  const top = K.s.mode === 'top', scale = K.s.top.s, showLine = visibleLayers.has('driveline'), every = scale > 0.7 ? 500 : 100, showPacenotes = visibleLayers.has('pacenotes') || !$('#pacenotes').hidden, here = K.metre()
  for (const z of markers) {
    if (z === pin && !(card && !card.no)) continue
    const q = toScreen(z.p, cam), visible = q.dist > 0 && (top || q.dist < z.dist) && q.x > -40 && q.y > -40 && q.x < innerWidth + 40 && q.y < innerHeight + 40 && (z.pacenotes == null || (showPacenotes && (top ? scale < 0.35 : z.pacenotes > here - 5 && z.pacenotes < here + 220))) && (z.metre == null || (showLine && z.metre % (top ? every : 100) === 0))
    z.e.style.display = visible ? '' : 'none'; if (visible) z.e.style.transform = `translate(${q.x.toFixed(1)}px,${q.y.toFixed(1)}px) translate(${z.x}%,${z.y}%)${z.pacenotes == null || top ? '' : ` scale(${Math.max(0.8, Math.min(1.35, 40 / q.dist)).toFixed(2)})`}`
  }
  if (!card) return
  const q = card.place && toScreen(card.place, cam), cardWidth = F.offsetWidth, cardHeight = F.offsetHeight, clamp = (x, a, b) => Math.max(a, Math.min(b, x))
  const x = q && q.dist > 0 ? (q.x + 24 + cardWidth < innerWidth - 12 ? q.x + 24 : q.x - 24 - cardWidth) : 12, y = q && q.dist > 0 ? q.y - 40 : 68
  F.style.transform = `translate(${clamp(x, 12, innerWidth - cardWidth - 12).toFixed(1)}px,${clamp(y, 68, innerHeight - cardHeight - 76).toFixed(1)}px)`
}

// ---------- pacenotes and build ----------
const pacenotes = state.pacenotes && pacenotesPanel({ memory, remember, el, api, attempt, toast, num, L, K, marker, open: () => panel('pacenotes'), clearMarkers: () => { for (const z of markers) if (z.pacenotes != null) z.e.remove(); markers = markers.filter((z) => z.pacenotes == null) } })
if (!pacenotes) $('#layers [value=pacenotes]').parentElement.remove()
if (!pacenotes) Object.assign($('[data-panel=pacenotes]'), { disabled: true, title: 'No pacenotes yet: export the stage once, or put an .ini into the pacenotes folder' })
const build = buildPanel({ el, api, attempt, toast, refresh: () => refreshScene() })
$('[data-panel=build]').addEventListener('click', build.readState)
if (memory.panel && (pacenotes || memory.panel !== 'pacenotes') && $(`[data-panel=${memory.panel}]`)) panel(memory.panel)

// ---------- map ----------
const minimap = $('#minimap'), mapCtx = minimap.getContext('2d'), MW = 230, MH = 170, bounds = [Infinity, Infinity, -Infinity, -Infinity]
for (let i = 0; i < L.n; i++) { const x = L.p[i * 3], y = L.p[i * 3 + 1]; bounds[0] = Math.min(bounds[0], x); bounds[1] = Math.min(bounds[1], y); bounds[2] = Math.max(bounds[2], x); bounds[3] = Math.max(bounds[3], y) }
const ms = Math.min((MW - 28) / (bounds[2] - bounds[0]), (MH - 28) / (bounds[3] - bounds[1])), onMap = (x, y) => [MW / 2 + (x - (bounds[0] + bounds[2]) / 2) * ms, MH / 2 - (y - (bounds[1] + bounds[3]) / 2) * ms]
function drawMinimap() {
  const g = Math.min(devicePixelRatio, 2); if (minimap.width !== MW * g) { minimap.width = MW * g; minimap.height = MH * g }
  mapCtx.setTransform(g, 0, 0, g, 0, 0); mapCtx.clearRect(0, 0, MW, MH); mapCtx.beginPath(); for (let i = 0; i < L.n; i += 4) mapCtx.lineTo(...onMap(L.p[i * 3], L.p[i * 3 + 1])); mapCtx.lineWidth = 3; mapCtx.lineJoin = 'round'; mapCtx.strokeStyle = '#a9adb3'; mapCtx.stroke()
  for (const u of notes) if (u.place) { mapCtx.beginPath(); mapCtx.arc(...onMap(...u.place), 3.5, 0, 7); mapCtx.fillStyle = u.status === 'open' ? '#ffd21f' : '#8ccf9e'; mapCtx.fill(); mapCtx.lineWidth = 1; mapCtx.strokeStyle = '#212a3a'; mapCtx.stroke() }
  const q = K.pose(); mapCtx.save(); mapCtx.translate(...onMap(q.x, q.y)); mapCtx.rotate(-q.yaw); mapCtx.beginPath(); mapCtx.moveTo(9, 0); mapCtx.lineTo(-6, 6); mapCtx.lineTo(-3, 0); mapCtx.lineTo(-6, -6); mapCtx.closePath(); mapCtx.fillStyle = '#d4551f'; mapCtx.fill(); mapCtx.lineWidth = 1.5; mapCtx.strokeStyle = 'white'; mapCtx.stroke(); mapCtx.restore()
}
minimap.onclick = (e) => { K.toXY((e.offsetX - MW / 2) / ms + (bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2 - (e.offsetY - MH / 2) / ms); canvas.focus() }

// ---------- mouse ----------
let grab = null
function hitAt(px, py) {
  const cam = K.camera(), a = new THREE.Vector3((px / innerWidth) * 2 - 1, 1 - (py / innerHeight) * 2, 0.5).unproject(cam)
  if (K.s.mode === 'top') return S.treeNear(a.x, a.y, Math.max(0.7, 6 * K.s.top.s)) ?? S.pick([a.x, a.y, cam.position.z], [1e-9, 1e-9, -1])
  const d = a.sub(cam.position).normalize(); return S.pick(cam.position.toArray(), d.toArray().map((q) => q || 1e-9))
}
canvas.onpointerdown = (e) => { if (e.button) return; canvas.focus(); canvas.setPointerCapture(e.pointerId); grab = { x: e.clientX, y: e.clientY, moved: 0 } }
canvas.onpointermove = (e) => { if (!grab) return; const dx = e.clientX - grab.x, dy = e.clientY - grab.y; grab.moved += Math.hypot(dx, dy); grab.x = e.clientX; grab.y = e.clientY; if (grab.moved > 4) { canvas.classList.add('dragging'); K.drag(dx, dy) } }
canvas.onpointercancel = () => { grab = null; canvas.classList.remove('dragging') }
canvas.onpointerup = (e) => {
  const isClick = grab && grab.moved <= 4; canvas.onpointercancel(); if (!isClick || e.detail > 1) return
  const t = hitAt(e.clientX, e.clientY); if (!t) return closeNote()
  openNote({ place: t.p, ob: t.ob, object: objectText(t), passes: L.passes(t.p[0], t.p[1]).map(({ m, side }) => ({ m, side })) })
}
canvas.ondblclick = (e) => { const t = hitAt(e.clientX, e.clientY); if (card && !card.no && !field.value.trim() && !added.length) closeNote(); if (t) K.toPoint(t.p, K.s.mode === 'top' ? 'fly' : K.s.mode) }
canvas.addEventListener('wheel', (e) => { e.preventDefault(); K.wheel(e.deltaY * (e.deltaMode ? 20 : 1) * (e.ctrlKey ? 5 : 1), e.clientX, e.clientY) }, { passive: false })

// ---------- keyboard ----------
const MOVE_KEYS = /^(Arrow|Key[WASDQE]$|Page|Shift)/
addEventListener('keydown', (e) => {
  if ($('#lightbox').open) return   // Escape closes the picture, not the note behind it
  if (surfaces.isOpen && !(/^Digit[1-4]$/.test(e.code) && !e.metaKey && !e.ctrlKey && !e.altKey)) return surfaces.onKey(e)
  if (e.key === 'Escape') { if (card) closeNote(); else if ($('.panel:not([hidden])')) panel($('.panel:not([hidden])').id); return }
  if (e.target.matches('textarea, select, input:not([type=range], [type=checkbox])')) { if (e.target === field && e.key === 'Enter' && (e.metaKey || e.ctrlKey)) F.requestSubmit(); return }
  if (e.metaKey || e.ctrlKey || e.altKey) return K.keys.clear()
  if (MOVE_KEYS.test(e.code)) { if (e.target.closest?.('aside')) return; if (e.code[0] !== 'S') e.preventDefault(); if (e.target === slider) canvas.focus(); return K.keys.add(e.code) }
  if (e.target.matches('button, input:not(#slider)') && (e.code === 'Space' || e.code === 'Enter')) return
  const what = { Digit1: () => setView('top'), Digit2: () => setView('fly'), Digit3: () => setView('drive'), Digit4: () => setView('surfaces'), KeyL: () => panel('layers'), KeyU: () => panel('notes'), KeyO: () => (pacenotes ? panel('pacenotes') : toast('No pacenotes yet: export the stage once')), KeyB: () => { panel('build'); build.readState() }, KeyC: K.straighten, Space: () => K.play(), Minus: () => K.speed(-1), Equal: () => K.speed(1), NumpadAdd: () => K.speed(1), NumpadSubtract: () => K.speed(-1) }[e.code] ?? (e.key === '?' && (() => panel('help')))
  if (what) { e.preventDefault(); what() }
})
addEventListener('keyup', (e) => K.keys.delete(e.code)); addEventListener('blur', () => K.keys.clear())
field.addEventListener('focus', () => K.keys.clear())

// ---------- loop: draws only when something changed ----------
function frame() {
  const s = K.s, cam = K.camera(), top = s.mode === 'top', m = Math.max(0, Math.min(end, Math.round(K.metre())))
  const w = !top && fogs[memory.fog]; S.fog(w); R.setClearColor(w ? w.backdrop : SKY)
  S.setScale(top, s.top.s, R.getPixelRatio()); R.render(S.scene, cam); placeMarkers(cam); if (!top) drawMinimap()
  const heading = top ? 0 : ((90 - K.pose().yaw * 180 / Math.PI) % 360 + 360) % 360, degrees = Math.round(heading) % 360   // +Y = grid north
  $('#compass g').setAttribute('transform', `rotate(${(-heading).toFixed(1)})`); $('#compass output').textContent = `${degrees}° ${['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'][Math.round(heading / 45) % 8]}`
  pacenotes?.frame(m); document.body.dataset.mode = s.mode; mark(s.mode)
  $('#metre').textContent = `${num(m)} m`; if (document.activeElement !== slider || !slider.matches(':active')) slider.value = m; slider.style.setProperty('--p', `${(m / end) * 100}%`)
  $('#go').classList.toggle('playing', s.playing); $('#go').ariaLabel = s.playing ? 'Stop' : 'Drive'
  $('#speed').textContent = top ? `${num(s.top.s * 100, s.top.s < 0.1 ? 1 : 0)} m/100 px` : `${num(s.speed * 3.6)} km/h`
}
function resize() { R.setPixelRatio(Math.min(devicePixelRatio, 2)); R.setSize(innerWidth, innerHeight, false); K.resize(innerWidth, innerHeight) }
addEventListener('resize', resize); resize()
let prev = performance.now()
R.setAnimationLoop((t) => { const dt = Math.min(0.1, Math.max(0, (t - prev) / 1000)); prev = t; if (!surfaces.isOpen && K.step(dt)) frame() })

// ---------- server state: changed scene, notes changed by an agent ----------
const button = $('#state')
function drawState() {
  const fresh = state.version !== version, stale = state.stale && !build.changesScene(state)   // while a build makes the scene, do not suggest a refresh
  button.hidden = !(state.running || state.error || stale || fresh); button.disabled = state.running; button.classList.toggle('error', !!state.error); button.title = state.error ?? ''
  button.textContent = state.running ? 'Loading scene from Blender…' : state.error ? 'Export failed, retry' : fresh && !state.stale ? 'Show new version' : 'Scene changed, refresh'
}
let refreshing = false
async function refreshScene() { refreshing = true; state = await api('refresh', 'POST'); drawState() }
button.onclick = attempt(async () => { if (state.version !== version && !state.stale) return location.reload(); await refreshScene() })
const HAS = { surfaces: !!state.surfaces, pacenotes: !!state.pacenotes }, unsaved = () => !!(card && (field.value.trim() || added.length || removed.size)) || !!pacenotes?.changes()
async function check() {
  try {
    const n = await api('state'), changed = JSON.stringify(n.sessions) !== JSON.stringify(state.sessions); state = n; drawState(); pacenotes?.check(n.pacenotes); build.check(n)
    if (refreshing && !n.running) { refreshing = false; if (n.version !== version && !unsaved()) return location.reload() }
    if ((!!n.surfaces !== HAS.surfaces || !!n.pacenotes !== HAS.pacenotes) && !n.build.running && !unsaved()) return location.reload()   // the first scene or export just made them possible
    if (changed && !card) await loadNotes()
  } catch {}
  setTimeout(check, state.running ? 1000 : 4000)
}
await attempt(loadNotes)(); drawState(); check(); loader.remove(); canvas.focus(); if (memory.surfaces && state.surfaces) setView('surfaces')
window.preview = { K, S, R, frame }
