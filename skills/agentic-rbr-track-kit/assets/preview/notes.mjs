// Notes from the preview: one markdown file per session. The file is the only source of truth, an agent may edit it by hand.
import { mkdirSync, readFileSync, readdirSync, renameSync, rmSync, statSync, writeFileSync } from 'node:fs'
import path from 'node:path'

const NAGLOWEK = /^## (\d+) · (open|done)[ \t]*$/
export const ID_SESJI = /^\d{4}-\d{2}-\d{2}_\d+$/
const linia = (s) => String(s ?? '').replace(/\s+/g, ' ').trim()
const cytat = (t) => String(t).replace(/\r/g, '').trim().split('\n').map((l) => `> ${l}`.trimEnd())

// Attached images: files in <notes>/images, one markdown line each in the block of the note.
const OBRAZ = /^- Image: !\[[^\]]*\]\(images\/([\w.-]+)\)[ \t]*$/
const wierszObrazu = (f) => `- Image: ![screenshot](images/${f})`
const SYGNATURY = { png: /^\x89PNG\r\n\x1a\n/, jpg: /^\xff\xd8\xff/, gif: /^GIF8[79]a/, webp: /^RIFF[\s\S]{4}WEBP/ }
// The type comes from the first bytes, never from the name or the type that the browser sent.
export const typObrazu = (bajty) => { const s = bajty.subarray(0, 12).toString('latin1'); return Object.keys(SYGNATURY).find((t) => SYGNATURY[t].test(s)) ?? null }

// File = intro + blocks; a block keeps its raw lines, so what an agent adds survives a save from the app.
export function rozbij(md) {
  const wstep = [], bloki = []
  for (const l of md.replace(/\r\n/g, '\n').split('\n')) {
    const m = l.match(NAGLOWEK)
    if (m) bloki.push({ nr: +m[1], status: m[2], linie: [l] })
    else (bloki.at(-1)?.linie ?? wstep).push(l)
  }
  return { wstep, bloki }
}
export const zloz = ({ wstep, bloki }) => [...wstep, ...bloki.flatMap((b) => b.linie)].join('\n').trimEnd() + '\n'

export function czytaj(md) {
  return rozbij(md).bloki.map(({ nr, status, linie }) => {
    const pole = (n) => linie.find((l) => l.startsWith(`- ${n}: `))?.slice(n.length + 4) ?? ''
    const xyz = pole('Place').match(/X (-?[\d.]+), Y (-?[\d.]+), Z (-?[\d.]+)/)
    return {
      nr, status, miejsce: xyz ? xyz.slice(1).map(Number) : null, trasa: pole('Stage'), obiekt: pole('Object'), dodano: pole('Added'),
      obrazy: linie.flatMap((l) => l.match(OBRAZ)?.[1] ?? []),
      dopiski: linie.slice(1).filter((l) => l.trim() && !l.startsWith('>') && !/^- (Place|Stage|Object|Added): /.test(l) && !OBRAZ.test(l)).join('\n'),
      tekst: linie.filter((l) => l.startsWith('>')).map((l) => l.replace(/^> ?/, '')).join('\n'),
    }
  })
}

export function dodaj(md, { miejsce, trasa, obiekt, tekst }, { origin, epsg }, teraz) {
  const plik = rozbij(md), nr = Math.max(0, ...plik.bloki.map((b) => b.nr)) + 1
  const [x, y, z] = miejsce
  const linie = [`## ${nr} · open`,
    `- Place: X ${x.toFixed(2)}, Y ${y.toFixed(2)}, Z ${z.toFixed(2)} (Blender) · EPSG:${epsg} E ${(origin[0] + x).toFixed(2)} N ${(origin[1] + y).toFixed(2)}`,
    `- Stage: ${linia(trasa)}`, `- Object: ${linia(obiekt)}`, `- Added: ${teraz}`, '', ...cytat(tekst)]
  return { nr, md: `${zloz(plik).trimEnd()}\n\n${linie.join('\n')}\n` }
}

export function zmien(md, nr, { status, tekst, dodane = [], zdjete = [] }) {
  const plik = rozbij(md), b = plik.bloki.find((q) => q.nr === nr)
  if (!b) return null
  if (status) b.linie[0] = `## ${nr} · ${status}`
  if (zdjete.length) b.linie = b.linie.filter((l) => !zdjete.includes(l.match(OBRAZ)?.[1]))
  if (dodane.length) {   // after the last image, or after the list of the note
    const i = b.linie.findLastIndex((l) => OBRAZ.test(l) || l.startsWith('- Added: '))
    b.linie.splice(i < 0 ? 1 : i + 1, 0, ...dodane.map(wierszObrazu))
  }
  if (tekst != null) {
    const i = b.linie.findIndex((l) => l.startsWith('>'))
    b.linie = b.linie.filter((l) => !l.startsWith('>'))
    b.linie.splice(i < 0 ? b.linie.length : i, 0, ...cytat(tekst))
  }
  return zloz(plik)
}

export function usun(md, nr) {
  const plik = rozbij(md), n = plik.bloki.length
  plik.bloki = plik.bloki.filter((b) => b.nr !== nr)
  return plik.bloki.length === n ? null : zloz(plik)
}

export const opisTrasy = (przejazdy) => przejazdy.map(({ m, bok }) =>
  `${Math.round(m)} m from the start, ${Math.abs(bok) < 0.05 ? 'on the driveline' : `${Math.abs(bok).toFixed(1)} m ${bok > 0 ? 'right' : 'left'} of the driveline`}`).join('; ')

export const dwa = (n) => String(n).padStart(2, '0')
export const dzien = (d) => `${d.getFullYear()}-${dwa(d.getMonth() + 1)}-${dwa(d.getDate())}`

export function magazyn(katalog, nazwa) {
  const plik = (id) => path.join(katalog, `${id}.md`)
  const zapisz = (id, md) => { mkdirSync(katalog, { recursive: true }); const t = `${plik(id)}.tmp`; writeFileSync(t, md); renameSync(t, plik(id)) }
  const lista = () => {
    try { return readdirSync(katalog).filter((f) => f.endsWith('.md') && ID_SESJI.test(f.slice(0, -3))).map((f) => f.slice(0, -3)) }
    catch (e) { if (e.code === 'ENOENT') return []; throw e }
  }
  const wstep = (id) => `# Notes from the 3D preview: ${nazwa}, ${id.slice(0, 10)}, session ${id.slice(11)}

X, Y, Z are Blender scene coordinates in metres. Right and left are as seen in the driving direction.
When a note is done, change \`open\` to \`done\` in its heading and add a line \`- Done: what and in which file\` under its list.
`
  const klucz = (id) => id.slice(0, 11) + id.slice(11).padStart(6, '0')
  const obrazy = path.join(katalog, 'images')
  const zapiszObrazy = (id, nr, dane) => {
    if (!dane.length) return []
    mkdirSync(obrazy, { recursive: true })
    const teraz = Date.now().toString(36)   // a new name every time, so the browser never shows an old picture
    return dane.map(({ bajty, typ }, i) => { const f = `${id}_${nr}_${teraz}-${i}.${typ}`; writeFileSync(path.join(obrazy, f), bajty, { flag: 'wx' }); return f })
  }
  // Only files that the app named for this note: a line that points elsewhere never deletes anything.
  const skasujObrazy = (id, nr, pliki) => { for (const f of pliki) if (f.startsWith(`${id}_${nr}_`)) rmSync(path.join(obrazy, f), { force: true }) }
  const jedna = (md, nr) => czytaj(md).find((q) => q.nr === nr)
  return {
    lista: () => lista().sort((a, b) => klucz(b).localeCompare(klucz(a))).map((id) => {
      const u = czytaj(readFileSync(plik(id), 'utf8'))
      return { id, ile: u.length, otwarte: u.filter((q) => q.status === 'open').length, zmiana: statSync(plik(id)).mtimeMs }
    }),
    czytaj: (id) => czytaj(readFileSync(plik(id), 'utf8')),
    dodaj(id, uwaga, uklad, teraz = new Date()) {
      let md
      if (id) md = readFileSync(plik(id), 'utf8')
      else {
        const d = dzien(teraz), nr = Math.max(0, ...lista().filter((s) => s.startsWith(d)).map((s) => +s.slice(11))) + 1
        id = `${d}_${nr}`
        md = wstep(id)
      }
      const w = dodaj(md, uwaga, uklad, `${dzien(teraz)} ${dwa(teraz.getHours())}:${dwa(teraz.getMinutes())}`)
      const dodane = zapiszObrazy(id, w.nr, uwaga.obrazy ?? [])
      zapisz(id, dodane.length ? zmien(w.md, w.nr, { dodane }) : w.md)
      return { id, nr: w.nr }
    },
    zmien(id, nr, { obrazy: nowe = [], zdjete = [], ...co }) {
      const md = readFileSync(plik(id), 'utf8'), u = jedna(md, nr)
      if (!u) return false
      const stare = u.obrazy.filter((f) => zdjete.includes(f))
      zapisz(id, zmien(md, nr, { ...co, dodane: zapiszObrazy(id, nr, nowe), zdjete: stare }))
      skasujObrazy(id, nr, stare)
      return true
    },
    // A session without notes goes away with its file, unless somebody added text to the intro.
    usun(id, nr) {
      const przed = readFileSync(plik(id), 'utf8'), md = usun(przed, nr)
      if (md == null) return false
      if (md === wstep(id)) rmSync(plik(id)); else zapisz(id, md)
      skasujObrazy(id, nr, jedna(przed, nr).obrazy)
      return true
    },
  }
}
