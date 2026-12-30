// Painting grip by hand: writes sources/route/grip_paint.json and runs rbr_grip.py. Bad content brings the old file back.
import { execFile } from 'node:child_process'
import { existsSync, mkdirSync, readFileSync, renameSync, rmSync, statSync, utimesSync, writeFileSync } from 'node:fs'
import path from 'node:path'

const zle = (m, kod = 400) => Object.assign(new Error(m), { kod })

// {texture: [[x0, y0, x1, y1, row, column, material], ...]} in a fixed order, no repeats (the last one wins), no empty textures
export function uporzadkuj(m) {
  if (!m || typeof m !== 'object' || Array.isArray(m)) throw zle('Invalid paint data')
  const wy = []
  for (const [x, pola] of Object.entries(m).sort(([a], [b]) => (a < b ? -1 : 1))) {
    if (!/^[\w.-]+$/.test(x) || !Array.isArray(pola)) throw zle('Invalid texture')
    const jest = new Map()
    for (const p of pola) {
      const ok = Array.isArray(p) && p.length === 7 && p.slice(0, 4).every((q) => Number.isFinite(q) && q >= 0 && q <= 1) && p.slice(4, 6).every((q) => Number.isInteger(q) && q >= 0 && q < 16) && /^[A-Z_]+$/.test(p[6])
      if (!ok) throw zle(`Invalid cell in texture ${x}`)
      jest.set(p.slice(0, 6).join(), p)
    }
    if (jest.size) wy.push([x, [...jest.values()].sort((a, b) => { for (let i = 0; i < 6; i++) if (a[i] !== b[i]) return a[i] - b[i]; return 0 })])
  }
  return Object.fromEntries(wy)
}
const naTekst = (m) => `{${Object.entries(m).map(([x, pola]) => `\n "${x}": [\n  ${pola.map((p) => JSON.stringify(p)).join(',\n  ')}\n ]`).join(',')}\n}\n`

// The page of rbr_grip.py (model/grip.js) in the shape the Surfaces view reads: every cell of a region is one letter, row 0 at the bottom.
export function naWidok(d, uzyta = () => true) {
  const mat = Object.entries(d.palette), nr = new Map(mat.map(([n], i) => [n, String.fromCharCode(65 + i)])), AGES = ['new', 'normal', 'worn']
  const brudniej = (n) => (n.startsWith('TARMAC_FINE_CLEAN_') ? n.replace('_CLEAN_', '_SPRINKLED_') : n)   // same rule as aged() in rbr_grip.py
  for (const t of d.textures) { const n = brudniej(t.fallback); if (!nr.has(n)) { nr.set(n, String.fromCharCode(65 + mat.length)); mat.push([n, '#808080']) } }
  return {
    mat: mat.map(([n, kolor]) => [n, kolor, n, '']),
    tek: d.textures.map((t) => ({ x: t.name, t: t.t, uzyta: uzyta(t.name), opis: t.maps.length > 1 ? `${t.maps.length} strips` : '', zapas: AGES.map(() => nr.get(t.fallback)),
      reg: t.maps.map((r) => [...r.box, AGES.map((a) => r[a].flat().map((n) => nr.get(n)).join(''))]) })),
  }
}

export function materialy(projekt, kit, uzyta) {
  const PLIK = path.join(projekt, 'sources/route/grip_paint.json'), GRIP = path.join(projekt, 'model/grip.json'), DANE = path.join(projekt, 'model/grip.js')
  const czas = (p) => (existsSync(p) ? statSync(p).mtimeMs : 0)
  const licz = () => new Promise((ok, nie) => execFile(kit.python, [path.join(kit.scripts, 'rbr_grip.py')], { cwd: projekt, timeout: 120000, env: { ...process.env, RBR_STAGE: path.join(projekt, 'stage.json') } }, (e, _, err) => (e ? nie(zle(`rbr_grip.py: ${err.trim().split('\n').at(-1) || e.message}`, 422)) : ok())))
  const malowanie = () => (existsSync(PLIK) ? uporzadkuj(JSON.parse(readFileSync(PLIK, 'utf8'))) : {})
  const dane = () => JSON.parse(readFileSync(DANE, 'utf8').trim().replace(/^data\(|\)$/g, ''))
  const wynik = () => ({ dane: naWidok(dane(), uzyta), malowanie: malowanie() })

  const jest = () => !!kit && existsSync(GRIP)

  async function czytaj() {
    if (!jest()) throw zle('This project has no grip maps yet (model/grip.json): run a full rebuild or rbr_grip.py', 404)
    if (czas(PLIK) > czas(GRIP) || czas(DANE) < czas(GRIP) || !dane().palette) await licz()   // painted outside the app, or written by an older kit
    return wynik()
  }
  async function zapisz({ malowanie: nowe, bylo }) {
    const stare = malowanie(), n = uporzadkuj(nowe), t = naTekst(n)
    if (naTekst(uporzadkuj(bylo)) !== naTekst(stare)) throw zle('The paint file has changed on disk. Loading its version.', 409)
    if (t === naTekst(stare)) return czytaj()
    const kopia = existsSync(PLIK) ? { t: readFileSync(PLIK), s: statSync(PLIK) } : null
    mkdirSync(path.dirname(PLIK), { recursive: true }); writeFileSync(`${PLIK}.tmp`, t); renameSync(`${PLIK}.tmp`, PLIK)
    try { await licz() } catch (e) {   // rbr_grip.py checks everything before it writes, so the maps are the old ones: the file goes back too, with its old date
      if (kopia) { writeFileSync(PLIK, kopia.t); utimesSync(PLIK, kopia.s.atime, kopia.s.mtime) } else rmSync(PLIK)
      throw e
    }
    return wynik()
  }
  let kolejka = Promise.resolve()   // one run at a time
  const poKolei = (f) => (...a) => (kolejka = kolejka.catch(() => {}).then(() => f(...a)))
  return { jest, czytaj: poKolei(czytaj), zapisz: poKolei(zapisz) }
}
