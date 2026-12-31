import * as THREE from 'three'
import { barwa, NAZWY, WARSTWY, wczytaj } from './scene.js'
import { widokMaterialy } from './surfaces.js'
import { panelBudowy } from './build.js'
import { panelOpisu } from './pacenotes.js'
import { ruch } from './motion.js'

const $ = (q, e = document) => e.querySelector(q), $$ = (q) => [...document.querySelectorAll(q)]
const el = (tag, wlas = {}, ...dzieci) => { const e = Object.assign(document.createElement(tag), wlas); e.append(...dzieci); return e }
const pl = (n, m = 0) => n.toLocaleString('en-US', { minimumFractionDigits: m, maximumFractionDigits: m })

let czasKom
function komunikat(t) { const k = $('#komunikat'); k.textContent = t; k.hidden = false; clearTimeout(czasKom); czasKom = setTimeout(() => (k.hidden = true), 3500) }
async function api(url, metoda = 'GET', dane) {
  const r = await fetch(`/api/${url}`, { method: metoda, ...(metoda !== 'GET' && { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(dane ?? {}) }) })
  const o = await r.json(); if (!r.ok) throw Object.assign(new Error(o.blad), { kod: r.status }); return o
}
const probuj = (f) => async (...a) => { try { return await f(...a) } catch (e) { console.error(e); komunikat(e instanceof TypeError ? 'No connection to the server. Start the preview again.' : e.message) } }

// ---------- start: wait for the data, then the scene ----------
const lad = $('#ladowanie')
let stan = await api('stan')
const KLUCZ = `preview:${stan.trasa}`
const pamiec = JSON.parse(localStorage[KLUCZ] ?? '{}'), zapamietaj = (co) => { Object.assign(pamiec, co); localStorage[KLUCZ] = JSON.stringify(pamiec) }
while (!stan.gotowe) {
  $('p', lad).textContent = stan.blad ? `Scene export failed: ${stan.blad}` : 'First run: preparing data from the Blender scene. This takes about 15 seconds.'
  await new Promise((r) => setTimeout(r, 1000)); stan = await api('stan')
}
$('p', lad).textContent = ''
const obraz = $('#obraz'), R = new THREE.WebGLRenderer({ canvas: obraz, context: obraz.getContext('webgl2', { alpha: false, antialias: true, powerPreference: 'high-performance' }), reversedDepthBuffer: true })
R.outputColorSpace = THREE.LinearSRGBColorSpace; const NIEBO = barwa('#dfe4e8')   // the shader writes final sRGB, so no conversion; alpha: false, otherwise branches get bright outlines
let K = null
const S = await wczytaj(R.capabilities.getMaxAnisotropy(), (q) => ($('progress').value = q), () => K?.odrysuj()), { L } = S
let zapisCzas
K = ruch(L, (s) => { clearTimeout(zapisCzas); zapisCzas = setTimeout(() => zapamietaj({ kamera: { tryb: s.tryb, predkosc: s.predkosc, gora: s.gora, lot: s.lot, jazda: s.jazda } }), 400) })
if (pamiec.kamera) Object.assign(K.s, pamiec.kamera); else K.doMetra(0, false)
$('#nazwa').textContent = S.dane.nazwa; document.title = `${S.dane.nazwa}: preview`
const wersja = stan.wersja
if (!stan.materialy) Object.assign($('[data-widok=materialy]'), { disabled: true, title: 'No grip map yet: it is made with the scene (Build, or rbr_grip.py)' })

// ---------- layers ----------
const WSZYSTKIE = Object.keys(NAZWY), KOL = WSZYSTKIE.filter((w) => w.startsWith('kol_') || w === 'brake_wall')
const ZESTAWY = { Appearance: WSZYSTKIE.filter((w) => !KOL.includes(w) && w !== 'kamery' && w !== 'clipping'), Collisions: ['linia', 'teren', 'linie', 'tasmy', ...KOL], Everything: WSZYSTKIE }
let widoczne = new Set(pamiec.warstwy ?? ZESTAWY.Appearance)
if (!pamiec.opisNaTrasie) { widoczne.add('opis'); zapamietaj({ opisNaTrasie: true }) }   // a layer newer than the saved settings
function warstwy() {
  for (const w of WSZYSTKIE) { S.pokazWarstwe(w, widoczne.has(w)); const p = $(`#warstwy [value=${w}]`); if (p) p.checked = widoczne.has(w) }
  zapamietaj({ warstwy: [...widoczne] })
}
$('#warstwy').append(el('div', { className: 'zestawy' }, ...Object.entries(ZESTAWY).map(([n, z]) => el('button', { textContent: n, onclick: () => { widoczne = new Set(z); warstwy() } }))),
  ...WARSTWY.flatMap(([tytul, lista]) => [el('h2', { textContent: tytul }), ...lista.map(([id, nazwa, kolor]) => {
    const i = el('i'); if (kolor) i.style.background = kolor
    return el('label', {}, el('input', { type: 'checkbox', value: id, onchange: (e) => { e.target.checked ? widoczne.add(id) : widoczne.delete(id); warstwy() } }), nazwa, i)
  })]))
if (!S.dane.obiekty.some(([, w]) => w === 'clipping')) $('#warstwy [value=clipping]').parentElement.after(el('small', { textContent: 'This scene has no clipping walls.' }))
warstwy()
for (const w of ['linie', 'kol_strefy']) if (!S.jest(w)) $(`#warstwy [value=${w}]`).parentElement.remove()   // optional: most stages have none

// ---------- fog of the weathers in TrackSettings ----------
const mgly = await api('mgly').catch(() => ({}))
if (Object.keys(mgly).length) {
  const wyb = el('select', { ariaLabel: 'Fog', onchange: () => { zapamietaj({ mgla: wyb.value }); K.odrysuj() } }, el('option', { value: '', textContent: 'Off' }), ...Object.entries(mgly).map(([n, w]) => el('option', { value: n, textContent: `${n[0].toUpperCase() + n.slice(1)}, ${pl(w.do)} m` })))
  wyb.value = pamiec.mgla in mgly ? pamiec.mgla : ''
  $('#warstwy').append(el('h2', { textContent: 'Fog' }), wyb, el('small', { textContent: 'Fog of each weather in the track settings. Rain, clouds and light are not shown. Not used in the top view.' }))
}
for (const w of Object.values(mgly)) { w.kolor = new THREE.Color().setRGB(...w.kolor, THREE.LinearSRGBColorSpace); w.tlo = w.kolor.clone().lerp(NIEBO, w.niebo) }   // SkyboxSaturation: 0 = sky in the fog colour

// ---------- panels and views ----------
function panel(id) { for (const b of $$('[data-panel]')) { const tak = b.dataset.panel === id && b.ariaExpanded !== 'true'; b.ariaExpanded = tak; $(`#${b.dataset.panel}`).hidden = !tak } zapamietaj({ panel: $('.panel:not([hidden])')?.id }); K.odrysuj() }
for (const b of $$('[data-panel]')) b.onclick = () => panel(b.dataset.panel)
const materialy = widokMaterialy({ el, api, komunikat, pamiec, zapamietaj })
const widok = probuj(async (id) => {
  const tak = id === 'materialy'; zapamietaj({ materialy: tak }); K.klawisze.clear()
  if (tak) { if (K.s.gra) K.graj(); document.body.dataset.tryb = id; oznacz(id); try { await materialy.otworz() } catch (e) { widok(K.s.tryb); throw e } } else { materialy.zamknij(); K.widok(id); K.odrysuj(); obraz.focus() }
})
const oznacz = (id) => { for (const b of $$('[data-widok]')) b.toggleAttribute('aria-current', b.dataset.widok === id) }
for (const b of $$('[data-widok]')) b.onclick = () => widok(b.dataset.widok)

const suwak = $('#suwak'), koniec = Math.floor(L.stop); suwak.max = koniec
for (let m = 0; m < L.meta - 200; m += 500) { const s = el('span', { textContent: m ? pl(m) : 'start' }); s.style.left = `${(m / koniec) * 100}%`; $('#podzialka').append(s) }
{ const s = el('span', { className: 'meta', textContent: 'finish' }); s.style.left = `${(L.meta / koniec) * 100}%`; $('#podzialka').append(s) }
suwak.oninput = () => K.doMetra(+suwak.value, false)
$('#jedz').onclick = () => { K.graj(); obraz.focus() }
for (const b of $$('[data-v]')) b.onclick = () => K.predkosc(+b.dataset.v)

// ---------- notes ----------
let uwagi = [], sesja = null, nowaSesja = false, kartka = null, szkic = ''
// Images of the open note: dodane = not saved yet (data URLs), zdjete = saved ones to remove on Save. A new note keeps its draft.
let szkicObrazy = [], dodane = szkicObrazy, zdjete = new Set()
const F = $('#kartka'), pole = $('textarea', F)
const skrot = (u) => u.trasa.split('; ').join(' / ')
async function wezUwagi() {
  if (!nowaSesja && !stan.sesje.some((s) => s.id === sesja)) sesja = stan.sesje[0]?.id ?? null
  uwagi = sesja && !nowaSesja ? await api(`sesje/${sesja}`) : []; rysujUwagi()
}
function rysujUwagi() {
  const wyb = $('#sesja'); wyb.replaceChildren(...(nowaSesja || !stan.sesje.length ? [el('option', { value: '', textContent: 'New session' })] : []), ...stan.sesje.map((s) => { const [d, n] = s.id.split('_'); return el('option', { value: s.id, textContent: `${d}, session ${n} (${s.otwarte} of ${s.ile} open)` }) }))
  wyb.value = nowaSesja ? '' : sesja ?? ''
  $('#licznik').textContent = uwagi.filter((u) => u.status === 'open').length
  $('#lista').replaceChildren(...(uwagi.length ? uwagi.map((u) => el('li', { className: u.status }, el('button', { onclick: () => otworz(u, true) }, el('b', { className: 'nr', textContent: u.nr }), el('span', { textContent: u.tekst }), el('small', { textContent: [u.obrazy.length && `${u.obrazy.length} image${u.obrazy.length > 1 ? 's' : ''}`, skrot(u)].filter(Boolean).join(' · ') })))) : [el('p', { textContent: 'Click a place on the track to stick a note. It is saved in the markdown file of this session.' })]))
  $('#plik').hidden = !uwagi.length; $('#plik code').textContent = `notes/${sesja}.md`
  for (const z of znaczniki) if (z.uwaga) z.e.remove()
  znaczniki = znaczniki.filter((z) => !z.uwaga)
  for (const u of uwagi) if (u.miejsce) znacznik(u.miejsce, el('button', { className: `nr ${u.status}`, textContent: u.nr, title: u.tekst, onclick: () => otworz(u) }), { uwaga: true, x: 0, y: -100 })
  K.odrysuj()
}
$('#sesja').onchange = probuj(async (e) => { nowaSesja = !e.target.value; sesja = e.target.value || null; zamknij(); await wezUwagi() })
$('#nowa').onclick = () => { nowaSesja = true; zamknij(); uwagi = []; rysujUwagi(); komunikat('The next note starts a new session.') }
$('#plik button').onclick = async () => { await navigator.clipboard.writeText(`notes/${sesja}.md`); komunikat('Path copied.') }

const obiektTxt = (t) => `\`${t.nazwa}\` (${[NAZWY[t.warstwa] ?? t.warstwa, t.fizyka].filter(Boolean).join(', ')})`
function otworz(u, lec) {   // u: a saved note, or a hit on a new place
  const nowa = !u.nr, tenSam = kartka && !kartka.nr && nowa
  if (kartka && !kartka.nr) szkic = pole.value
  kartka = u; F.hidden = false; const p = u.miejsce
  $('header strong', F).textContent = nowa ? 'New note' : `Note ${u.nr}`
  $('.co', F).textContent = u.obiekt.replaceAll('`', '')
  $('.gdzie', F).textContent = [p && `X ${p[0].toFixed(2)}  Y ${p[1].toFixed(2)}  Z ${p[2].toFixed(2)}`, nowa ? u.przejazdy.map((q) => `${pl(q.m)} m, ${pl(Math.abs(q.bok), 1)} m ${q.bok > 0 ? 'right' : 'left'}`).join(' / ') : skrot(u)].filter(Boolean).join('\n')
  $('.gdzie', F).style.whiteSpace = 'pre-line'
  if (!tenSam) { pole.value = nowa ? szkic : u.tekst; dodane = nowa ? szkicObrazy : []; zdjete = new Set() }
  rysujObrazy()
  $('.dopiski', F).hidden = !u.dopiski; $('.dopiski', F).textContent = u.dopiski ?? ''
  for (const q of ['.usun', '.status']) $(q, F).hidden = nowa
  $('.usun', F).className = 'usun'; $('.usun', F).textContent = 'Delete'; $('.status', F).textContent = u.status === 'done' ? 'Reopen' : 'Done'
  punkt.e.hidden = !nowa; if (nowa) punkt.p = p
  S.podswietl(nowa ? u.ob : null); if (lec && p) K.doPunktu(p)
  K.odrysuj(); klatka(); pole.focus({ preventScroll: true })
}
function rysujObrazy() {
  const miniatura = (src, usun) => el('span', {},
    el('button', { type: 'button', className: 'duzy', ariaLabel: 'Show the image', onclick: () => { $('#podglad img').src = src; $('#podglad').showModal() } }, el('img', { src, alt: '' })),
    el('button', { type: 'button', className: 'zdejmij', textContent: '×', ariaLabel: 'Remove the image', title: 'Remove', onclick: () => { usun(); rysujObrazy() } }))
  const lista = dodane, zapisane = (kartka?.obrazy ?? []).filter((f) => !zdjete.has(f)), k = $('.obrazy', F)
  k.replaceChildren(...zapisane.map((f) => miniatura(`/notes/images/${f}`, () => zdjete.add(f))), ...lista.map((d) => miniatura(d, () => lista.splice(lista.indexOf(d), 1))))
  k.hidden = !k.childElementCount; K.odrysuj()   // the card changed its height
}
const TYPY_OBRAZOW = $('.wybierz', F).accept.split(',')
async function dolacz(pliki) {
  const lista = dodane   // the reading takes a moment: the images stay with the note that was open
  for (const p of pliki) {
    if (!TYPY_OBRAZOW.includes(p.type)) { komunikat('Only PNG, JPEG, GIF or WebP images.'); continue }
    if (p.size > 15e6) { komunikat('This image is larger than 15 MB.'); continue }
    if (lista.length >= 10) { komunikat('At most 10 images at once. Save, then add more.'); break }
    lista.push(await new Promise((ok, zle) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = () => zle(r.error); r.readAsDataURL(p) }))
  }
  if (lista === dodane && kartka) rysujObrazy()
}
const doWyslania = () => dodane.map((d) => d.slice(d.indexOf(',') + 1))
$('.dolacz', F).onclick = () => $('.wybierz', F).click()
$('.wybierz', F).onchange = probuj(async (e) => { const pliki = [...e.target.files]; e.target.value = ''; await dolacz(pliki) })
addEventListener('paste', probuj(async (e) => {
  const pliki = [...e.clipboardData.files].filter((p) => p.type.startsWith('image/'))
  if (!pliki.length || materialy.otwarte || (e.target === pole && e.clipboardData.types.includes('text/plain'))) return   // text pastes as usual
  e.preventDefault()
  if (!kartka) return komunikat('First click a place on the track or open a note, then paste.')
  await dolacz(pliki)
}))
$('#podglad').onclick = () => $('#podglad').close()
function zamknij() { if (!kartka) return; if (!kartka.nr) szkic = pole.value; kartka = null; F.hidden = true; punkt.e.hidden = true; S.podswietl(null); obraz.focus() }
const poZmianie = async () => { stan = await api('stan'); await wezUwagi() }
F.onsubmit = probuj(async (e) => {
  e.preventDefault(); const k = kartka, tekst = pole.value
  if (!k || !tekst.trim() || F.inert) return
  F.inert = true
  try {
    if (k.nr) await api(`sesje/${sesja}/uwagi/${k.nr}`, 'PATCH', { tekst, obrazy: doWyslania(), zdjete: [...zdjete] })
    else { const w = await api('uwagi', 'POST', { sesja: nowaSesja ? null : sesja, miejsce: k.miejsce, przejazdy: k.przejazdy, obiekt: k.obiekt, tekst, obrazy: doWyslania() }); sesja = w.id; nowaSesja = false; pole.value = szkic = ''; dodane = szkicObrazy = [] }
  } finally { F.inert = false }
  zamknij(); if (!k.nr) szkic = ''; await poZmianie()
})
$('.zamknij', F).onclick = zamknij
$('.status', F).onclick = probuj(async () => { const k = kartka; await api(`sesje/${sesja}/uwagi/${k.nr}`, 'PATCH', { status: k.status === 'done' ? 'open' : 'done', ...(pole.value.trim() && pole.value !== k.tekst && { tekst: pole.value }), obrazy: doWyslania(), zdjete: [...zdjete] }); zamknij(); await poZmianie() })
$('.usun', F).onclick = probuj(async (e) => { const b = e.target; if (!b.classList.contains('pewne')) { b.classList.add('pewne'); b.textContent = 'Delete for good?'; return } await api(`sesje/${sesja}/uwagi/${kartka.nr}`, 'DELETE'); zamknij(); await poZmianie() })

// ---------- HTML markers above the scene ----------
let znaczniki = []; const nadSceny = $('#znaczniki'), wek = new THREE.Vector3()
function znacznik(p, e, w = {}) { const z = { p, e, x: -50, y: -50, dal: 600, ...w }; nadSceny.append(e); znaczniki.push(z); return z }
const punkt = znacznik([0, 0, 0], el('div', { className: 'punkt', hidden: true }), { dal: Infinity })
for (let m = 0; m < L.meta - 50; m += 100) { const p = L.wMetrze(m).p; znacznik([p[0], p[1], p[2] + 0.3], el('div', { className: m ? 'metr' : 'metr kreska', textContent: m ? pl(m) : 'START' }), { metr: m, dal: 160 }) }
znacznik(L.wMetrze(L.meta).p, el('div', { className: 'metr kreska', textContent: 'FINISH' }), { metr: 0, dal: 400 })
const naEkran = (p, kam) => { wek.set(...p).applyMatrix4(kam.matrixWorldInverse); const dal = -wek.z; wek.applyMatrix4(kam.projectionMatrix); return { x: (wek.x + 1) / 2 * innerWidth, y: (1 - wek.y) / 2 * innerHeight, dal } }
function ustawZnaczniki(kam) {
  const gora = K.s.tryb === 'gora', skala = K.s.gora.s, linia = widoczne.has('linia'), rzad = skala > 0.7 ? 500 : 100, opisy = widoczne.has('opis') || !$('#opis').hidden, tu = K.metr()
  for (const z of znaczniki) {
    if (z === punkt && !(kartka && !kartka.nr)) continue
    const q = naEkran(z.p, kam), widac = q.dal > 0 && (gora || q.dal < z.dal) && q.x > -40 && q.y > -40 && q.x < innerWidth + 40 && q.y < innerHeight + 40 && (z.opis == null || (opisy && (gora ? skala < 0.35 : z.opis > tu - 5 && z.opis < tu + 220))) && (z.metr == null || (linia && z.metr % (gora ? rzad : 100) === 0))
    z.e.style.display = widac ? '' : 'none'; if (widac) z.e.style.transform = `translate(${q.x.toFixed(1)}px,${q.y.toFixed(1)}px) translate(${z.x}%,${z.y}%)${z.opis == null || gora ? '' : ` scale(${Math.max(0.8, Math.min(1.35, 40 / q.dal)).toFixed(2)})`}`
  }
  if (!kartka) return
  const q = kartka.miejsce && naEkran(kartka.miejsce, kam), sz = F.offsetWidth, wy = F.offsetHeight, og = (x, a, b) => Math.max(a, Math.min(b, x))
  const x = q && q.dal > 0 ? (q.x + 24 + sz < innerWidth - 12 ? q.x + 24 : q.x - 24 - sz) : 12, y = q && q.dal > 0 ? q.y - 40 : 68
  F.style.transform = `translate(${og(x, 12, innerWidth - sz - 12).toFixed(1)}px,${og(y, 68, innerHeight - wy - 76).toFixed(1)}px)`
}

// ---------- pacenotes and build ----------
const opis = stan.opis && panelOpisu({ pamiec, zapamietaj, el, api, probuj, komunikat, pl, L, K, znacznik, otworz: () => panel('opis'), zdejmij: () => { for (const z of znaczniki) if (z.opis != null) z.e.remove(); znaczniki = znaczniki.filter((z) => z.opis == null) } })
if (!opis) $('#warstwy [value=opis]').parentElement.remove()
if (!opis) Object.assign($('[data-panel=opis]'), { disabled: true, title: 'No pacenotes yet: export the stage once, or put an .ini into the pacenotes folder' })
const budowa = panelBudowy({ el, api, probuj, komunikat, odswiez: () => odswiezScene() })
$('[data-panel=budowa]').addEventListener('click', budowa.odczyt)
if (pamiec.panel && (opis || pamiec.panel !== 'opis') && $(`[data-panel=${pamiec.panel}]`)) panel(pamiec.panel)

// ---------- map ----------
const mapka = $('#mapka'), mk = mapka.getContext('2d'), MW = 230, MH = 170, brzeg = [Infinity, Infinity, -Infinity, -Infinity]
for (let i = 0; i < L.n; i++) { const x = L.p[i * 3], y = L.p[i * 3 + 1]; brzeg[0] = Math.min(brzeg[0], x); brzeg[1] = Math.min(brzeg[1], y); brzeg[2] = Math.max(brzeg[2], x); brzeg[3] = Math.max(brzeg[3], y) }
const ms = Math.min((MW - 28) / (brzeg[2] - brzeg[0]), (MH - 28) / (brzeg[3] - brzeg[1])), naMape = (x, y) => [MW / 2 + (x - (brzeg[0] + brzeg[2]) / 2) * ms, MH / 2 - (y - (brzeg[1] + brzeg[3]) / 2) * ms]
function rysujMapke() {
  const g = Math.min(devicePixelRatio, 2); if (mapka.width !== MW * g) { mapka.width = MW * g; mapka.height = MH * g }
  mk.setTransform(g, 0, 0, g, 0, 0); mk.clearRect(0, 0, MW, MH); mk.beginPath(); for (let i = 0; i < L.n; i += 4) mk.lineTo(...naMape(L.p[i * 3], L.p[i * 3 + 1])); mk.lineWidth = 3; mk.lineJoin = 'round'; mk.strokeStyle = '#a9adb3'; mk.stroke()
  for (const u of uwagi) if (u.miejsce) { mk.beginPath(); mk.arc(...naMape(...u.miejsce), 3.5, 0, 7); mk.fillStyle = u.status === 'open' ? '#ffd21f' : '#8ccf9e'; mk.fill(); mk.lineWidth = 1; mk.strokeStyle = '#212a3a'; mk.stroke() }
  const q = K.poza(); mk.save(); mk.translate(...naMape(q.x, q.y)); mk.rotate(-q.yaw); mk.beginPath(); mk.moveTo(9, 0); mk.lineTo(-6, 6); mk.lineTo(-3, 0); mk.lineTo(-6, -6); mk.closePath(); mk.fillStyle = '#d4551f'; mk.fill(); mk.lineWidth = 1.5; mk.strokeStyle = 'white'; mk.stroke(); mk.restore()
}
mapka.onclick = (e) => { K.doXY((e.offsetX - MW / 2) / ms + (brzeg[0] + brzeg[2]) / 2, (brzeg[1] + brzeg[3]) / 2 - (e.offsetY - MH / 2) / ms); obraz.focus() }

// ---------- mouse ----------
let chwyt = null
function trafienie(px, py) {
  const kam = K.kamera(), a = new THREE.Vector3((px / innerWidth) * 2 - 1, 1 - (py / innerHeight) * 2, 0.5).unproject(kam)
  if (K.s.tryb === 'gora') return S.drzewoObok(a.x, a.y, Math.max(0.7, 6 * K.s.gora.s)) ?? S.traf([a.x, a.y, kam.position.z], [1e-9, 1e-9, -1])
  const d = a.sub(kam.position).normalize(); return S.traf(kam.position.toArray(), d.toArray().map((q) => q || 1e-9))
}
obraz.onpointerdown = (e) => { if (e.button) return; obraz.focus(); obraz.setPointerCapture(e.pointerId); chwyt = { x: e.clientX, y: e.clientY, droga: 0 } }
obraz.onpointermove = (e) => { if (!chwyt) return; const dx = e.clientX - chwyt.x, dy = e.clientY - chwyt.y; chwyt.droga += Math.hypot(dx, dy); chwyt.x = e.clientX; chwyt.y = e.clientY; if (chwyt.droga > 4) { obraz.classList.add('ciagnie'); K.ciagnij(dx, dy) } }
obraz.onpointercancel = () => { chwyt = null; obraz.classList.remove('ciagnie') }
obraz.onpointerup = (e) => {
  const klik = chwyt && chwyt.droga <= 4; obraz.onpointercancel(); if (!klik || e.detail > 1) return
  const t = trafienie(e.clientX, e.clientY); if (!t) return zamknij()
  otworz({ miejsce: t.p, ob: t.ob, obiekt: obiektTxt(t), przejazdy: L.przejazdy(t.p[0], t.p[1]).map(({ m, bok }) => ({ m, bok })) })
}
obraz.ondblclick = (e) => { const t = trafienie(e.clientX, e.clientY); if (kartka && !kartka.nr && !pole.value.trim() && !dodane.length) zamknij(); if (t) K.doPunktu(t.p, K.s.tryb === 'gora' ? 'lot' : K.s.tryb) }
obraz.addEventListener('wheel', (e) => { e.preventDefault(); K.kolko(e.deltaY * (e.deltaMode ? 20 : 1) * (e.ctrlKey ? 5 : 1), e.clientX, e.clientY) }, { passive: false })

// ---------- keyboard ----------
const RUCH = /^(Arrow|Key[WASDQE]$|Page|Shift)/
addEventListener('keydown', (e) => {
  if ($('#podglad').open) return   // Escape closes the picture, not the note behind it
  if (materialy.otwarte && !(/^Digit[1-4]$/.test(e.code) && !e.metaKey && !e.ctrlKey && !e.altKey)) return materialy.klawisz(e)
  if (e.key === 'Escape') { if (kartka) zamknij(); else if ($('.panel:not([hidden])')) panel($('.panel:not([hidden])').id); return }
  if (e.target.matches('textarea, select, input:not([type=range], [type=checkbox])')) { if (e.target === pole && e.key === 'Enter' && (e.metaKey || e.ctrlKey)) F.requestSubmit(); return }
  if (e.metaKey || e.ctrlKey || e.altKey) return K.klawisze.clear()
  if (RUCH.test(e.code)) { if (e.target.closest?.('aside')) return; if (e.code[0] !== 'S') e.preventDefault(); if (e.target === suwak) obraz.focus(); return K.klawisze.add(e.code) }
  if (e.target.matches('button, input:not(#suwak)') && (e.code === 'Space' || e.code === 'Enter')) return
  const co = { Digit1: () => widok('gora'), Digit2: () => widok('lot'), Digit3: () => widok('przejazd'), Digit4: () => widok('materialy'), KeyL: () => panel('warstwy'), KeyU: () => panel('uwagi'), KeyO: () => (opis ? panel('opis') : komunikat('No pacenotes yet: export the stage once')), KeyB: () => { panel('budowa'); budowa.odczyt() }, KeyC: K.prosto, Space: () => K.graj(), Minus: () => K.predkosc(-1), Equal: () => K.predkosc(1), NumpadAdd: () => K.predkosc(1), NumpadSubtract: () => K.predkosc(-1) }[e.code] ?? (e.key === '?' && (() => panel('pomoc')))
  if (co) { e.preventDefault(); co() }
})
addEventListener('keyup', (e) => K.klawisze.delete(e.code)); addEventListener('blur', () => K.klawisze.clear())
pole.addEventListener('focus', () => K.klawisze.clear())

// ---------- loop: draws only when something changed ----------
function klatka() {
  const s = K.s, kam = K.kamera(), gora = s.tryb === 'gora', m = Math.max(0, Math.min(koniec, Math.round(K.metr())))
  const w = !gora && mgly[pamiec.mgla]; S.mgla(w); R.setClearColor(w ? w.tlo : NIEBO)
  S.skala(gora, s.gora.s, R.getPixelRatio()); R.render(S.scena, kam); ustawZnaczniki(kam); if (!gora) rysujMapke()
  const kurs = gora ? 0 : ((90 - K.poza().yaw * 180 / Math.PI) % 360 + 360) % 360, stopnie = Math.round(kurs) % 360   // +Y = grid north
  $('#kompas g').setAttribute('transform', `rotate(${(-kurs).toFixed(1)})`); $('#kompas output').textContent = `${stopnie}° ${['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'][Math.round(kurs / 45) % 8]}`
  opis?.klatka(m); document.body.dataset.tryb = s.tryb; oznacz(s.tryb)
  $('#metr').textContent = `${pl(m)} m`; if (document.activeElement !== suwak || !suwak.matches(':active')) suwak.value = m; suwak.style.setProperty('--p', `${(m / koniec) * 100}%`)
  $('#jedz').classList.toggle('gra', s.gra); $('#jedz').ariaLabel = s.gra ? 'Stop' : 'Drive'
  $('#predkosc').textContent = gora ? `${pl(s.gora.s * 100, s.gora.s < 0.1 ? 1 : 0)} m/100 px` : `${pl(s.predkosc * 3.6)} km/h`
}
function rozmiar() { R.setPixelRatio(Math.min(devicePixelRatio, 2)); R.setSize(innerWidth, innerHeight, false); K.rozmiar(innerWidth, innerHeight) }
addEventListener('resize', rozmiar); rozmiar()
let poprz = performance.now()
R.setAnimationLoop((t) => { const dt = Math.min(0.1, Math.max(0, (t - poprz) / 1000)); poprz = t; if (!materialy.otwarte && K.krok(dt)) klatka() })

// ---------- server state: changed scene, notes changed by an agent ----------
const guzik = $('#stan')
function rysujStan() {
  const swieze = stan.wersja !== wersja, nieaktualne = stan.nieaktualne && !budowa.zmieniaScene(stan)   // while a build makes the scene, do not suggest a refresh
  guzik.hidden = !(stan.trwa || stan.blad || nieaktualne || swieze); guzik.disabled = stan.trwa; guzik.classList.toggle('blad', !!stan.blad); guzik.title = stan.blad ?? ''
  guzik.textContent = stan.trwa ? 'Loading scene from Blender…' : stan.blad ? 'Export failed, retry' : swieze && !stan.nieaktualne ? 'Show new version' : 'Scene changed, refresh'
}
let odswiezam = false
async function odswiezScene() { odswiezam = true; stan = await api('odswiez', 'POST'); rysujStan() }
guzik.onclick = probuj(async () => { if (stan.wersja !== wersja && !stan.nieaktualne) return location.reload(); await odswiezScene() })
const MA = { materialy: !!stan.materialy, opis: !!stan.opis }, niezapisane = () => !!(kartka && (pole.value.trim() || dodane.length || zdjete.size)) || !!opis?.zmiany()
async function sprawdz() {
  try {
    const n = await api('stan'), zm = JSON.stringify(n.sesje) !== JSON.stringify(stan.sesje); stan = n; rysujStan(); opis?.sprawdz(n.opis); budowa.sprawdz(n)
    if (odswiezam && !n.trwa) { odswiezam = false; if (n.wersja !== wersja && !niezapisane()) return location.reload() }
    if ((!!n.materialy !== MA.materialy || !!n.opis !== MA.opis) && !n.budowa.trwa && !niezapisane()) return location.reload()   // the first scene or export just made them possible
    if (zm && !kartka) await wezUwagi()
  } catch {}
  setTimeout(sprawdz, stan.trwa ? 1000 : 4000)
}
await probuj(wezUwagi)(); rysujStan(); sprawdz(); lad.remove(); obraz.focus(); if (pamiec.materialy && stan.materialy) widok('materialy')
window.preview = { K, S, R, klatka }
