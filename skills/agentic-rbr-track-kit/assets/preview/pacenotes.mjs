// Pacenotes: reads and writes pacenotes/*.ini of the project (layout of the RallySimFans editor) and reads the call names of codriver packs.
// Packs: pacenotes/codrivers/<name>/{config,language} = text files only, copied by each user from their own game. No pack = the built-in calls of the game.
// Saving always makes a new file; scripts/rbr_pacenotes.py puts the newest one into the export. Start, splits, finish and end of stage come from the line, never from the panel.
import { existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs'
import path from 'node:path'

export const ZDARZENIA = [21, 22, 23, 24]   // start, finish, split, end of stage: set by the driveline of the scene
// Numbers built into RBR (PacenoteId in the Blender add-on): key in strings.ini of a pack, and the name without a pack.
const WBUDOWANE = Object.entries({ HAIRPINLEFT: 'Hairpin left', '90_LEFT': '90 left', KLEFT: 'K left', MEDIUMLEFT: 'Medium left', FASTLEFT: 'Fast left', EASYLEFT: 'Easy left', EASYRIGHT: 'Easy right', FASTRIGHT: 'Fast right', MEDIUMRIGHT: 'Medium right', KRIGHT: 'K right', '90_RIGHT': '90 right', HAIRPINRIGHT: 'Hairpin right',
  TWISTY: 'Twisty', DISTANCE_CALL: 'Distance call', NARROWS: 'Narrows', WIDEOUT: 'Wide out', OVERCREST: 'Over crest', FORD: 'Ford', CARE: 'Care', BUMP: 'Bump', JUMP: 'Jump', START: 'Start', FINISH: 'Finish', SPLIT: 'Split', END_OF_TRACK: 'End of stage', FLATRIGHT: 'Flat right', FLATLEFT: 'Flat left', BRIDGE: 'Bridge', GOSTRAIGHT: 'Go straight',
  KEEPRIGHT: 'Keep right', KEEPLEFT: 'Keep left', KEEPMIDDLE: 'Keep middle', CAUTION: 'Caution' })
// Links have no id in the pack files: the Pacenote plugin has their numbers in its code.
const LACZNIKI = { 4082: ['ONTO', 'Onto'], 4083: ['INTO', 'Into'], 4084: ['AND', 'And'] }
// The position in WBUDOWANE is the number of the call.

const linie = (p) => readFileSync(p, 'utf8').replace(/^\uFEFF/, '').split(/\r?\n/).map((l) => l.trim()).filter((l) => l && l[0] !== ';')
const pary = (p) => Object.fromEntries(existsSync(p) ? linie(p).filter((l) => l.includes('=')).map((l) => [l.slice(0, l.indexOf('=')).trim(), l.slice(l.indexOf('=') + 1).trim()]) : [])
function sekcje(p, rodzaj) {
  const w = []; let s = null
  for (const l of existsSync(p) ? linie(p) : []) {
    const g = l.match(/^\[(\w+)::([^\]]+)\]/)
    if (l[0] === '[') { s = g?.[1] === rodzaj ? { klucz: g[2] } : null; if (s) w.push(s) } else if (s && l.includes('=')) s[l.slice(0, l.indexOf('=')).trim()] = l.slice(l.indexOf('=') + 1).split(';')[0].trim()
  }
  return w
}

export function slownik(kat) {   // null = only the built-in calls
  const cfg = path.join(kat ?? '', 'config/packages'), jez = path.join(kat ?? '', 'language/packages'), ogolne = kat ? pary(path.join(jez, 'strings.ini')) : {}, mapa = new Map()
  if (kat) for (const pakiet of ['Descriptive.ini', 'Extended.ini']) for (const k of sekcje(path.join(cfg, pakiet), 'CATEGORY')) {
    if (!k.file) continue
    const plik = k.file.replaceAll('\\', '/'), nazwy = pary(path.join(jez, path.dirname(plik), 'strings.ini'))
    for (const n of sekcje(path.join(cfg, plik), 'PACENOTE')) {
      const id = Number(n.id); if (!n.id || !Number.isInteger(id) || id < 0 || n.klucz === 'LINE_CHANGE' || mapa.has(id) || ZDARZENIA.includes(id)) continue   // no id: a modifier, it sits in the flag; LINE_CHANGE only breaks a row in the editor of the game
      mapa.set(id, { id, nazwa: nazwy[n.klucz] ?? ogolne[n.klucz] ?? n.klucz, kat: ogolne[k.klucz] ?? k.klucz })
    }
  }
  if (kat && !mapa.size) throw new Error('no calls found in config/packages')
  const lacza = kat ? pary(path.join(jez, 'links/strings.ini')) : {}
  for (const [id, [klucz, nazwa]] of Object.entries(LACZNIKI)) if (!mapa.has(+id)) mapa.set(+id, { id: +id, nazwa: lacza[klucz] ?? nazwa, kat: ogolne.LINKS ?? 'Links' })
  WBUDOWANE.forEach(([klucz, nazwa], id) => { if (!mapa.has(id)) mapa.set(id, { id, nazwa: ogolne[klucz] ?? nazwa, kat: ZDARZENIA.includes(id) ? null : 'Basic' }) })
  return [...mapa.values()]
}

const setne = (d) => Math.round(d * 100) / 100
export function czytajIni(t) {   // same rules as read_ini() in rbr_pacenotes.py
  t = t.replace(/^\uFEFF/, '')
  const ile = t.match(/^count = (\d+)\s*$/m)?.[1], wpisy = [...t.matchAll(/^type = (\d+)\s+distance = ([\d.]+)\s+flag = (-?\d+)\s*$/gm)].map((m) => ({ t: +m[1], d: setne(+m[2]), f: +m[3] }))
  if (!t.includes('[PACENOTES]') || +ile !== wpisy.length || !wpisy.every((w) => Number.isFinite(w.d))) throw new Error(`the file says count = ${ile ?? '?'}, but has ${wpisy.length} complete notes`)
  return { glowa: t.slice(0, t.indexOf('[PACENOTES]')), wpisy }
}
export const piszIni = (glowa, wpisy) => `${glowa}[PACENOTES]\r\ncount = ${wpisy.length}\r\n\r\n` + wpisy.map((w, i) => `[P${i}]\r\ntype = ${w.t}\r\ndistance = ${w.d.toFixed(2)}\r\nflag = ${w.f}\r\n`).join('\r\n')
export function czytajDls(b) {   // table() in rbr_pacenotes.py
  const t = b.readUInt32LE(16), n = b.readUInt32LE(t + 36), p = b.readUInt32LE(t + 68)
  return Array.from({ length: n }, (_, i) => ({ t: b.readUInt32LE(p + 12 * i), d: setne(b.readFloatLE(p + 12 * i + 8)), f: b.readUInt32LE(p + 12 * i + 4) }))
}

export const EKSPORT = 'Notes of the last export'
export const BEZ_PAKIETU = 'Built-in calls'
const zle = (m, kod = 400) => { throw Object.assign(new Error(m), { kod }) }
const zdarz = (l) => l.filter((w) => ZDARZENIA.includes(w.t)), gdzie = (l, t) => l.find((w) => w.t === t)?.d
const pelne = (l) => [21, 22, 24].every((t) => Number.isFinite(gdzie(l, t)))
const zgodne = (a, b) => a.length === b.length && a.every((w, i) => w.t === b[i].t && (w.t === 24 || Math.abs(w.d - b[i].d) <= 3))   // same limit as insert() in rbr_pacenotes.py

export function opis(projekt, trasa) {
  const katalog = path.join(projekt, 'pacenotes'), piloty = path.join(katalog, 'codrivers'), eksporty = path.join(projekt, 'model/export'), przedrostek = trasa.replace(/[^\p{L}\p{N} _-]/gu, '').trim() || 'Stage'
  const lista = (kat, opcje = {}) => (existsSync(kat) ? readdirSync(kat, opcje) : []), czas = (p) => { try { return statSync(p).mtimeMs } catch { return 0 } }
  const najnowsze = (kat, nazwy) => nazwy.map((f) => [f, czas(path.join(kat, f))]).sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? 1 : -1))
  const ini = () => najnowsze(katalog, lista(katalog).filter((f) => f.endsWith('.ini'))).map(([f]) => f)
  const dls = () => najnowsze(eksporty, lista(eksporty, { recursive: true }).filter((f) => /^track-.*_[MNEO]\.dls$/.test(path.basename(f))))[0]
  const wez = (plik) => { try { return czytajIni(readFileSync(path.join(katalog, plik), 'utf8')) } catch (e) { zle(`${plik}: ${e.message}`, 422) } }
  const zEksportu = () => { const e = dls(); if (!e) return null; try { const l = czytajDls(readFileSync(path.join(eksporty, e[0]))); return pelne(l) ? l : null } catch { return null } }
  function slowniki() {
    const w = {}
    for (const d of lista(piloty, { withFileTypes: true })) if (d.isDirectory()) try { w[d.name] = slownik(path.join(piloty, d.name)) } catch (e) { console.error(`Codriver pack ${d.name}: ${e.message}`) }
    return { ...w, [BEZ_PAKIETU]: slownik(null) }
  }
  const wersja = () => { const n = ini()[0], e = dls(); return n || e ? `${n ?? ''}|${e?.join() ?? ''}` : null }   // changes when a file is saved or the stage is exported again
  // The events of the newest notes hold as long as the export agrees with them; after a change of the line those of the export do.
  function stan() {
    const pliki = ini(), eksp = zEksportu(), akt = pliki[0] ? wez(pliki[0]).wpisy : null, moje = akt && pelne(akt) ? zdarz(akt) : null, zE = eksp && zdarz(eksp), ok = !!moje && (!zE || zgodne(moje, zE)), zd = ok ? moje : zE
    if (!pliki.length && !eksp) zle('No pacenotes yet: export the stage once, or put an .ini into the pacenotes folder', 404)
    if (!zd) zle(`${pliki[0]}: no start, finish or end of stage, and there is no export to take them from`, 422)
    return { pliki: [...pliki, ...(eksp ? [EKSPORT] : [])], najnowszy: pliki[0] ?? EKSPORT, doZapisu: !ok, zd, eksp }
  }
  // Every version of the line has its own length, so the distances of a file are stretched between start and finish.
  function komendy(l, zd) {
    const a = gdzie(l, 21), b = gdzie(l, 22), start = gdzie(zd, 21), meta = gdzie(zd, 22), k = l.filter((w) => !ZDARZENIA.includes(w.t))
    return !(b > a) || (a === start && b === meta) ? k : k.map((w) => ({ ...w, d: setne(start + (w.d - a) * (meta - start) / (b - a)) }))
  }
  function czytaj(plik = null, s = stan()) {
    plik ??= s.najnowszy; if (!s.pliki.includes(plik)) zle(`No such pacenotes file: ${plik}`, 404)
    const l = plik === EKSPORT ? s.eksp : wez(plik).wpisy
    return { plik, najnowszy: s.najnowszy, pliki: s.pliki, wersja: wersja(), doZapisu: s.doZapisu, wpisy: plik === s.najnowszy && !s.doZapisu ? l : [...s.zd, ...komendy(l, s.zd)].sort((a, b) => a.d - b.d) }
  }
  function zapisz({ baza, z: zrodlo = baza, wpisy }, teraz = new Date()) {
    const s = stan()
    if (baza !== s.najnowszy) zle(`A newer pacenotes file appeared: ${s.najnowszy}. Reload the page to load it; unsaved changes will be lost.`, 409)
    const wzor = [...czytaj(null, s).wpisy, ...(zrodlo === baza ? [] : czytaj(zrodlo, s).wpisy)], byly = new Set(wzor.map((w) => w.t)), flagi = new Set(wzor.map((w) => `${w.t}:${w.f}`)), odl = new Set(wzor.map((w) => w.d))
    const znane = new Set(Object.values(slowniki()).flat().map((x) => x.id)), klucz = (l) => JSON.stringify(zdarz(l).map((w) => [w.t, w.d, w.f])), od = gdzie(s.zd, 21), po = gdzie(s.zd, 24)
    if (!Array.isArray(wpisy) || wpisy.length > 5000) zle('Invalid pacenotes')
    const nowe = wpisy.map((w) => {
      if (![w?.t, w?.d, w?.f].every(Number.isFinite) || !(znane.has(w.t) || byly.has(w.t))) zle('Invalid pacenote entry')
      const d = setne(w.d)
      if (!odl.has(d) && (d < od || d > po)) zle(`Pacenote outside the stage: ${d} m`)
      if (w.f !== 0 && !flagi.has(`${w.t}:${w.f}`)) zle('Unknown pacenote modifiers')
      return { t: w.t, d, f: w.f }
    }).sort((a, b) => a.d - b.d)   // the sort is stable: calls at the same place keep their order
    if (klucz(nowe) !== klucz(s.zd)) zle('Start, splits, finish and end of stage cannot be changed here. If the stage was exported again meanwhile, reload the page.')
    const z = (n) => String(n).padStart(2, '0'), nazwa = `${przedrostek} ${teraz.getFullYear()}${z(teraz.getMonth() + 1)}${z(teraz.getDate())}_${z(teraz.getHours())}${z(teraz.getMinutes())}${z(teraz.getSeconds())}.ini`
    const glowa = s.najnowszy === EKSPORT ? `; Pacenotes of ${przedrostek}, saved by the 3D preview\r\n\r\n` : wez(s.najnowszy).glowa
    mkdirSync(katalog, { recursive: true })
    try { writeFileSync(path.join(katalog, nazwa), piszIni(glowa, nowe), { flag: 'wx' }) } catch (e) { if (e.code === 'EEXIST') zle('Saved a moment ago already. Try again in a second.', 409); throw e }
    return czytaj()
  }
  return { wersja, slowniki, czytaj, zapisz }
}
