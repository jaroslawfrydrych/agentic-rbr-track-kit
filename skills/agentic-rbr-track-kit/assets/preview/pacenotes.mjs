// Pacenotes: reads and writes pacenotes/*.ini of the project (layout of the RallySimFans editor) and reads the call names of codriver packs.
// Packs: pacenotes/codrivers/<name>/{config,language} = text files only, copied by each user from their own game. No pack = the built-in calls of the game.
// Saving always makes a new file; scripts/rbr_pacenotes.py puts the newest one into the export. Start, splits, finish and end of stage come from the line, never from the panel.
import { existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs'
import path from 'node:path'

export const EVENTS = [21, 22, 23, 24]   // start, finish, split, end of stage: set by the driveline of the scene
// Numbers built into RBR (PacenoteId in the Blender add-on): key in strings.ini of a pack, and the name without a pack.
const BUILT_IN = Object.entries({ HAIRPINLEFT: 'Hairpin left', '90_LEFT': '90 left', KLEFT: 'K left', MEDIUMLEFT: 'Medium left', FASTLEFT: 'Fast left', EASYLEFT: 'Easy left', EASYRIGHT: 'Easy right', FASTRIGHT: 'Fast right', MEDIUMRIGHT: 'Medium right', KRIGHT: 'K right', '90_RIGHT': '90 right', HAIRPINRIGHT: 'Hairpin right',
  TWISTY: 'Twisty', DISTANCE_CALL: 'Distance call', NARROWS: 'Narrows', WIDEOUT: 'Wide out', OVERCREST: 'Over crest', FORD: 'Ford', CARE: 'Care', BUMP: 'Bump', JUMP: 'Jump', START: 'Start', FINISH: 'Finish', SPLIT: 'Split', END_OF_TRACK: 'End of stage', FLATRIGHT: 'Flat right', FLATLEFT: 'Flat left', BRIDGE: 'Bridge', GOSTRAIGHT: 'Go straight',
  KEEPRIGHT: 'Keep right', KEEPLEFT: 'Keep left', KEEPMIDDLE: 'Keep middle', CAUTION: 'Caution' })
// Links have no id in the pack files: the Pacenote plugin has their numbers in its code.
const LINKS_BY_ID = { 4082: ['ONTO', 'Onto'], 4083: ['INTO', 'Into'], 4084: ['AND', 'And'] }
// The position in BUILT_IN is the number of the call.

const readLines = (p) => readFileSync(p, 'utf8').replace(/^\uFEFF/, '').split(/\r?\n/).map((l) => l.trim()).filter((l) => l && l[0] !== ';')
const readPairs = (p) => Object.fromEntries(existsSync(p) ? readLines(p).filter((l) => l.includes('=')).map((l) => [l.slice(0, l.indexOf('=')).trim(), l.slice(l.indexOf('=') + 1).trim()]) : [])
function readSections(p, kind) {
  const w = []; let s = null
  for (const l of existsSync(p) ? readLines(p) : []) {
    const g = l.match(/^\[(\w+)::([^\]]+)\]/)
    if (l[0] === '[') { s = g?.[1] === kind ? { iniKey: g[2] } : null; if (s) w.push(s) } else if (s && l.includes('=')) s[l.slice(0, l.indexOf('=')).trim()] = l.slice(l.indexOf('=') + 1).split(';')[0].trim()
  }
  return w
}

export function loadDictionary(dir) {   // null = only the built-in calls
  const cfg = path.join(dir ?? '', 'config/packages'), lang = path.join(dir ?? '', 'language/packages'), common = dir ? readPairs(path.join(lang, 'strings.ini')) : {}, calls = new Map()
  if (dir) for (const pack of ['Descriptive.ini', 'Extended.ini']) for (const k of readSections(path.join(cfg, pack), 'CATEGORY')) {
    if (!k.file) continue
    const file = k.file.replaceAll('\\', '/'), names = readPairs(path.join(lang, path.dirname(file), 'strings.ini'))
    for (const n of readSections(path.join(cfg, file), 'PACENOTE')) {
      const id = Number(n.id); if (!n.id || !Number.isInteger(id) || id < 0 || n.iniKey === 'LINE_CHANGE' || calls.has(id) || EVENTS.includes(id)) continue   // no id: a modifier, it sits in the flag; LINE_CHANGE only breaks a row in the editor of the game
      calls.set(id, { id, name: names[n.iniKey] ?? common[n.iniKey] ?? n.iniKey, category: common[k.iniKey] ?? k.iniKey })
    }
  }
  if (dir && !calls.size) throw new Error('no calls found in config/packages')
  const linkNames = dir ? readPairs(path.join(lang, 'links/strings.ini')) : {}
  for (const [id, [key, name]] of Object.entries(LINKS_BY_ID)) if (!calls.has(+id)) calls.set(+id, { id: +id, name: linkNames[key] ?? name, category: common.LINKS ?? 'Links' })
  BUILT_IN.forEach(([key, name], id) => { if (!calls.has(id)) calls.set(id, { id, name: common[key] ?? name, category: EVENTS.includes(id) ? null : 'Basic' }) })
  return [...calls.values()]
}

const round2 = (d) => Math.round(d * 100) / 100
export function parseIni(t) {   // same rules as read_ini() in rbr_pacenotes.py
  t = t.replace(/^\uFEFF/, '')
  const count = t.match(/^count = (\d+)\s*$/m)?.[1], entries = [...t.matchAll(/^type = (\d+)\s+distance = ([\d.]+)\s+flag = (-?\d+)\s*$/gm)].map((m) => ({ t: +m[1], d: round2(+m[2]), f: +m[3] }))
  if (!t.includes('[PACENOTES]') || +count !== entries.length || !entries.every((w) => Number.isFinite(w.d))) throw new Error(`the file says count = ${count ?? '?'}, but has ${entries.length} complete notes`)
  return { head: t.slice(0, t.indexOf('[PACENOTES]')), entries }
}
export const formatIni = (head, entries) => `${head}[PACENOTES]\r\ncount = ${entries.length}\r\n\r\n` + entries.map((w, i) => `[P${i}]\r\ntype = ${w.t}\r\ndistance = ${w.d.toFixed(2)}\r\nflag = ${w.f}\r\n`).join('\r\n')
export function parseDls(b) {   // table() in rbr_pacenotes.py
  const t = b.readUInt32LE(16), n = b.readUInt32LE(t + 36), p = b.readUInt32LE(t + 68)
  return Array.from({ length: n }, (_, i) => ({ t: b.readUInt32LE(p + 12 * i), d: round2(b.readFloatLE(p + 12 * i + 8)), f: b.readUInt32LE(p + 12 * i + 4) }))
}

export const EXPORT = 'Notes of the last export'
export const NO_PACK = 'Built-in calls'
const fail = (m, status = 400) => { throw Object.assign(new Error(m), { status }) }
const eventsOf = (l) => l.filter((w) => EVENTS.includes(w.t)), distanceOf = (l, t) => l.find((w) => w.t === t)?.d
const isComplete = (l) => [21, 22, 24].every((t) => Number.isFinite(distanceOf(l, t)))
const agree = (a, b) => a.length === b.length && a.every((w, i) => w.t === b[i].t && (w.t === 24 || Math.abs(w.d - b[i].d) <= 3))   // same limit as insert() in rbr_pacenotes.py

export function pacenotes(project, stage) {
  const folder = path.join(project, 'pacenotes'), codriversDir = path.join(folder, 'codrivers'), exportsDir = path.join(project, 'model/export'), prefix = stage.replace(/[^\p{L}\p{N} _-]/gu, '').trim() || 'Stage'
  const listDir = (dir, options = {}) => (existsSync(dir) ? readdirSync(dir, options) : []), mtime = (p) => { try { return statSync(p).mtimeMs } catch { return 0 } }
  const newestFirst = (dir, names) => names.map((f) => [f, mtime(path.join(dir, f))]).sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? 1 : -1))
  const iniFiles = () => newestFirst(folder, listDir(folder).filter((f) => f.endsWith('.ini'))).map(([f]) => f)
  const newestDls = () => newestFirst(exportsDir, listDir(exportsDir, { recursive: true }).filter((f) => /^track-.*_[MNEO]\.dls$/.test(path.basename(f))))[0]
  const load = (file) => { try { return parseIni(readFileSync(path.join(folder, file), 'utf8')) } catch (e) { fail(`${file}: ${e.message}`, 422) } }
  const fromExport = () => { const e = newestDls(); if (!e) return null; try { const l = parseDls(readFileSync(path.join(exportsDir, e[0]))); return isComplete(l) ? l : null } catch { return null } }
  function dictionaries() {
    const w = {}
    for (const d of listDir(codriversDir, { withFileTypes: true })) if (d.isDirectory()) try { w[d.name] = loadDictionary(path.join(codriversDir, d.name)) } catch (e) { console.error(`Codriver pack ${d.name}: ${e.message}`) }
    return { ...w, [NO_PACK]: loadDictionary(null) }
  }
  const version = () => { const n = iniFiles()[0], e = newestDls(); return n || e ? `${n ?? ''}|${e?.join() ?? ''}` : null }   // changes when a file is saved or the stage is exported again
  // The events of the newest notes hold as long as the export agrees with them; after a change of the line those of the export do.
  function state() {
    const files = iniFiles(), exported = fromExport(), current = files[0] ? load(files[0]).entries : null, mine = current && isComplete(current) ? eventsOf(current) : null, exportEvents = exported && eventsOf(exported), ok = !!mine && (!exportEvents || agree(mine, exportEvents)), events = ok ? mine : exportEvents
    if (!files.length && !exported) fail('No pacenotes yet: export the stage once, or put an .ini into the pacenotes folder', 404)
    if (!events) fail(`${files[0]}: no start, finish or end of stage, and there is no export to take them from`, 422)
    return { files: [...files, ...(exported ? [EXPORT] : [])], newest: files[0] ?? EXPORT, needsSave: !ok, events, exported }
  }
  // Every version of the line has its own length, so the distances of a file are stretched between start and finish.
  function callsOf(l, events) {
    const a = distanceOf(l, 21), b = distanceOf(l, 22), start = distanceOf(events, 21), finish = distanceOf(events, 22), k = l.filter((w) => !EVENTS.includes(w.t))
    return !(b > a) || (a === start && b === finish) ? k : k.map((w) => ({ ...w, d: round2(start + (w.d - a) * (finish - start) / (b - a)) }))
  }
  function read(file = null, s = state()) {
    file ??= s.newest; if (!s.files.includes(file)) fail(`No such pacenotes file: ${file}`, 404)
    const l = file === EXPORT ? s.exported : load(file).entries
    return { file, newest: s.newest, files: s.files, version: version(), needsSave: s.needsSave, entries: file === s.newest && !s.needsSave ? l : [...s.events, ...callsOf(l, s.events)].sort((a, b) => a.d - b.d) }
  }
  function save({ base, from: source = base, entries }, now = new Date()) {
    const s = state()
    if (base !== s.newest) fail(`A newer pacenotes file appeared: ${s.newest}. Reload the page to load it; unsaved changes will be lost.`, 409)
    const known = [...read(null, s).entries, ...(source === base ? [] : read(source, s).entries)], knownTypes = new Set(known.map((w) => w.t)), knownFlags = new Set(known.map((w) => `${w.t}:${w.f}`)), knownDistances = new Set(known.map((w) => w.d))
    const callIds = new Set(Object.values(dictionaries()).flat().map((x) => x.id)), key = (l) => JSON.stringify(eventsOf(l).map((w) => [w.t, w.d, w.f])), first = distanceOf(s.events, 21), last = distanceOf(s.events, 24)
    if (!Array.isArray(entries) || entries.length > 5000) fail('Invalid pacenotes')
    const checked = entries.map((w) => {
      if (![w?.t, w?.d, w?.f].every(Number.isFinite) || !(callIds.has(w.t) || knownTypes.has(w.t))) fail('Invalid pacenote entry')
      const d = round2(w.d)
      if (!knownDistances.has(d) && (d < first || d > last)) fail(`Pacenote outside the stage: ${d} m`)
      if (w.f !== 0 && !knownFlags.has(`${w.t}:${w.f}`)) fail('Unknown pacenote modifiers')
      return { t: w.t, d, f: w.f }
    }).sort((a, b) => a.d - b.d)   // the sort is stable: calls at the same place keep their order
    if (key(checked) !== key(s.events)) fail('Start, splits, finish and end of stage cannot be changed here. If the stage was exported again meanwhile, reload the page.')
    const pad2 = (n) => String(n).padStart(2, '0'), name = `${prefix} ${now.getFullYear()}${pad2(now.getMonth() + 1)}${pad2(now.getDate())}_${pad2(now.getHours())}${pad2(now.getMinutes())}${pad2(now.getSeconds())}.ini`
    const head = s.newest === EXPORT ? `; Pacenotes of ${prefix}, saved by the 3D preview\r\n\r\n` : load(s.newest).head
    mkdirSync(folder, { recursive: true })
    try { writeFileSync(path.join(folder, name), formatIni(head, checked), { flag: 'wx' }) } catch (e) { if (e.code === 'EEXIST') fail('Saved a moment ago already. Try again in a second.', 409); throw e }
    return read()
  }
  return { version, dictionaries, read, save }
}
