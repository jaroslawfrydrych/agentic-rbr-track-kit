// Notes from the preview: one markdown file per session. The file is the only source of truth, an agent may edit it by hand.
import { mkdirSync, readFileSync, readdirSync, renameSync, rmSync, statSync, writeFileSync } from 'node:fs'
import path from 'node:path'

const NAGLOWEK = /^## (\d+) · (open|done)[ \t]*$/
export const ID_SESJI = /^\d{4}-\d{2}-\d{2}_\d+$/
const linia = (s) => String(s ?? '').replace(/\s+/g, ' ').trim()
const cytat = (t) => String(t).replace(/\r/g, '').trim().split('\n').map((l) => `> ${l}`.trimEnd())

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
      dopiski: linie.slice(1).filter((l) => l.trim() && !l.startsWith('>') && !/^- (Place|Stage|Object|Added): /.test(l)).join('\n'),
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

export function zmien(md, nr, { status, tekst }) {
  const plik = rozbij(md), b = plik.bloki.find((q) => q.nr === nr)
  if (!b) return null
  if (status) b.linie[0] = `## ${nr} · ${status}`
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
      zapisz(id, w.md)
      return { id, nr: w.nr }
    },
    zmien(id, nr, co) { const md = zmien(readFileSync(plik(id), 'utf8'), nr, co); if (md == null) return false; zapisz(id, md); return true },
    // A session without notes goes away with its file, unless somebody added text to the intro.
    usun(id, nr) {
      const md = usun(readFileSync(plik(id), 'utf8'), nr)
      if (md == null) return false
      if (md === wstep(id)) rmSync(plik(id)); else zapisz(id, md)
      return true
    },
  }
}
