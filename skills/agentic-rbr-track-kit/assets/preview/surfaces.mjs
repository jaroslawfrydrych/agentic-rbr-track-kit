// Painting grip by hand: writes sources/route/grip_paint.json and runs rbr_grip.py. Bad content brings the old file back.
import { execFile } from 'node:child_process'
import { existsSync, mkdirSync, readFileSync, renameSync, rmSync, statSync, utimesSync, writeFileSync } from 'node:fs'
import path from 'node:path'

const bad = (m, status = 400) => Object.assign(new Error(m), { status })

// {texture: [[x0, y0, x1, y1, row, column, material], ...]} in a fixed order, no repeats (the last one wins), no empty textures
export function normalize(m) {
  if (!m || typeof m !== 'object' || Array.isArray(m)) throw bad('Invalid paint data')
  const out = []
  for (const [x, cells] of Object.entries(m).sort(([a], [b]) => (a < b ? -1 : 1))) {
    if (!/^[\w.-]+$/.test(x) || !Array.isArray(cells)) throw bad('Invalid texture')
    const seen = new Map()
    for (const p of cells) {
      const ok = Array.isArray(p) && p.length === 7 && p.slice(0, 4).every((q) => Number.isFinite(q) && q >= 0 && q <= 1) && p.slice(4, 6).every((q) => Number.isInteger(q) && q >= 0 && q < 16) && /^[A-Z_]+$/.test(p[6])
      if (!ok) throw bad(`Invalid cell in texture ${x}`)
      seen.set(p.slice(0, 6).join(), p)
    }
    if (seen.size) out.push([x, [...seen.values()].sort((a, b) => { for (let i = 0; i < 6; i++) if (a[i] !== b[i]) return a[i] - b[i]; return 0 })])
  }
  return Object.fromEntries(out)
}
const toText = (m) => `{${Object.entries(m).map(([x, cells]) => `\n "${x}": [\n  ${cells.map((p) => JSON.stringify(p)).join(',\n  ')}\n ]`).join(',')}\n}\n`

// The page of rbr_grip.py (model/grip.js) in the shape the Surfaces view reads: every cell of a region is one letter, row 0 at the bottom.
export function toView(d, used = () => true) {
  const mat = Object.entries(d.palette), letter = new Map(mat.map(([n], i) => [n, String.fromCharCode(65 + i)])), AGES = ['new', 'normal', 'worn']
  return {
    mat: mat.map(([n, color]) => [n, color, n, d.about?.[n] ?? '']),
    tex: d.textures.map((t) => ({ x: t.name, t: t.t, used: t.used ?? used(t.name), about: t.about || (t.maps.length > 1 && t.maps.every((r) => r.box[2] - r.box[0] === 1) ? `${t.maps.length} strips` : ''), fallback: (t.fallbacks ?? AGES.map(() => t.fallback)).map((n) => letter.get(n)),
      reg: t.maps.map((r) => [...r.box, AGES.map((a) => r[a].flat().map((n) => letter.get(n)).join(''))]) })),
  }
}

export function surfaces(project, kit, used) {
  const PAINT = path.join(project, 'sources/route/grip_paint.json'), GRIP = path.join(project, 'model/grip.json'), DATA = path.join(project, 'model/grip.js')
  const mtime = (p) => (existsSync(p) ? statSync(p).mtimeMs : 0)
  const runGrip = () => new Promise((ok, reject) => execFile(kit.python, [path.join(kit.scripts, 'rbr_grip.py')], { cwd: project, timeout: 120000, env: { ...process.env, RBR_STAGE: path.join(project, 'stage.json') } }, (e, _, err) => (e ? reject(bad(`rbr_grip.py: ${err.trim().split('\n').at(-1) || e.message}`, 422)) : ok())))
  const paint = () => (existsSync(PAINT) ? normalize(JSON.parse(readFileSync(PAINT, 'utf8'))) : {})
  const data = () => JSON.parse(readFileSync(DATA, 'utf8').trim().replace(/^data\(|\)$/g, ''))
  const result = () => ({ data: toView(data(), used), paint: paint() })

  const has = () => {   // a grip.json of another tool has other regions: rbr_grip.py must not write over it
    try { return !!kit && Object.values(JSON.parse(readFileSync(GRIP, 'utf8'))).flat().every((r) => r?.box) } catch { return false }
  }

  const need = () => { if (!has()) throw bad('This project has no grip maps of rbr_grip.py (model/grip.json): run a full rebuild or rbr_grip.py', 404) }
  async function read() {
    need()
    if (mtime(PAINT) > mtime(GRIP) || mtime(DATA) < mtime(GRIP) || !data().palette) await runGrip()   // painted outside the app, or written by an older kit
    return result()
  }
  async function save({ paint: next, before }) {
    need()
    const old = paint(), n = normalize(next), t = toText(n)
    if (toText(normalize(before)) !== toText(old)) throw bad('The paint file has changed on disk. Loading its version.', 409)
    if (t === toText(old)) return read()
    const backup = existsSync(PAINT) ? { t: readFileSync(PAINT), s: statSync(PAINT) } : null
    mkdirSync(path.dirname(PAINT), { recursive: true }); writeFileSync(`${PAINT}.tmp`, t); renameSync(`${PAINT}.tmp`, PAINT)
    try { await runGrip() } catch (e) {   // rbr_grip.py checks everything before it writes, so the maps are the old ones: the file goes back too, with its old date
      if (backup) { writeFileSync(PAINT, backup.t); utimesSync(PAINT, backup.s.atime, backup.s.mtime) } else rmSync(PAINT)
      throw e
    }
    return result()
  }
  let queue = Promise.resolve()   // one run at a time
  const inOrder = (f) => (...a) => (queue = queue.catch(() => {}).then(() => f(...a)))
  return { has, read: inOrder(read), save: inOrder(save) }
}
