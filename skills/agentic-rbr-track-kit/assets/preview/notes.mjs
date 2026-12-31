// Notes from the preview: one markdown file per session. The file is the only source of truth, an agent may edit it by hand.
import { mkdirSync, readFileSync, readdirSync, renameSync, rmSync, statSync, writeFileSync } from 'node:fs'
import path from 'node:path'

const HEADING = /^## (\d+) · (open|done)[ \t]*$/
export const SESSION_ID = /^\d{4}-\d{2}-\d{2}_\d+$/
const oneLine = (s) => String(s ?? '').replace(/\s+/g, ' ').trim()
const quote = (t) => String(t).replace(/\r/g, '').trim().split('\n').map((l) => `> ${l}`.trimEnd())

// Attached images: files in <notes>/images, one markdown line each in the block of the note.
const IMAGE = /^- Image: !\[[^\]]*\]\(images\/([\w.-]+)\)[ \t]*$/
const imageLine = (f) => `- Image: ![screenshot](images/${f})`
const SIGNATURES = { png: /^\x89PNG\r\n\x1a\n/, jpg: /^\xff\xd8\xff/, gif: /^GIF8[79]a/, webp: /^RIFF[\s\S]{4}WEBP/ }
// The type comes from the first bytes, never from the name or the type that the browser sent.
export const imageType = (bytes) => { const s = bytes.subarray(0, 12).toString('latin1'); return Object.keys(SIGNATURES).find((t) => SIGNATURES[t].test(s)) ?? null }

// File = intro + blocks; a block keeps its raw lines, so what an agent adds survives a save from the app.
export function parse(md) {
  const intro = [], blocks = []
  for (const l of md.replace(/\r\n/g, '\n').split('\n')) {
    const m = l.match(HEADING)
    if (m) blocks.push({ no: +m[1], status: m[2], lines: [l] })
    else (blocks.at(-1)?.lines ?? intro).push(l)
  }
  return { intro, blocks }
}
export const join = ({ intro, blocks }) => [...intro, ...blocks.flatMap((b) => b.lines)].join('\n').trimEnd() + '\n'

export function read(md) {
  return parse(md).blocks.map(({ no, status, lines }) => {
    const field = (n) => lines.find((l) => l.startsWith(`- ${n}: `))?.slice(n.length + 4) ?? ''
    const xyz = field('Place').match(/X (-?[\d.]+), Y (-?[\d.]+), Z (-?[\d.]+)/)
    return {
      no, status, place: xyz ? xyz.slice(1).map(Number) : null, track: field('Stage'), object: field('Object'), addedOn: field('Added'),
      images: lines.flatMap((l) => l.match(IMAGE)?.[1] ?? []),
      followups: lines.slice(1).filter((l) => l.trim() && !l.startsWith('>') && !/^- (Place|Stage|Object|Added): /.test(l) && !IMAGE.test(l)).join('\n'),
      text: lines.filter((l) => l.startsWith('>')).map((l) => l.replace(/^> ?/, '')).join('\n'),
    }
  })
}

export function add(md, { place, track, object, text }, { origin, epsg }, now) {
  const file = parse(md), no = Math.max(0, ...file.blocks.map((b) => b.no)) + 1
  const [x, y, z] = place
  const lines = [`## ${no} · open`,
    `- Place: X ${x.toFixed(2)}, Y ${y.toFixed(2)}, Z ${z.toFixed(2)} (Blender) · EPSG:${epsg} E ${(origin[0] + x).toFixed(2)} N ${(origin[1] + y).toFixed(2)}`,
    `- Stage: ${oneLine(track)}`, `- Object: ${oneLine(object)}`, `- Added: ${now}`, '', ...quote(text)]
  return { no, md: `${join(file).trimEnd()}\n\n${lines.join('\n')}\n` }
}

export function change(md, no, { status, text, added = [], removed = [] }) {
  const file = parse(md), b = file.blocks.find((q) => q.no === no)
  if (!b) return null
  if (status) b.lines[0] = `## ${no} · ${status}`
  if (removed.length) b.lines = b.lines.filter((l) => !removed.includes(l.match(IMAGE)?.[1]))
  if (added.length) {   // after the last image, or after the list of the note
    const i = b.lines.findLastIndex((l) => IMAGE.test(l) || l.startsWith('- Added: '))
    b.lines.splice(i < 0 ? 1 : i + 1, 0, ...added.map(imageLine))
  }
  if (text != null) {
    const i = b.lines.findIndex((l) => l.startsWith('>'))
    b.lines = b.lines.filter((l) => !l.startsWith('>'))
    b.lines.splice(i < 0 ? b.lines.length : i, 0, ...quote(text))
  }
  return join(file)
}

export function remove(md, no) {
  const file = parse(md), n = file.blocks.length
  file.blocks = file.blocks.filter((b) => b.no !== no)
  return file.blocks.length === n ? null : join(file)
}

export const describeTrack = (passes) => passes.map(({ m, side }) =>
  `${Math.round(m)} m from the start, ${Math.abs(side) < 0.05 ? 'on the driveline' : `${Math.abs(side).toFixed(1)} m ${side > 0 ? 'right' : 'left'} of the driveline`}`).join('; ')

export const pad2 = (n) => String(n).padStart(2, '0')
export const day = (d) => `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`

export function noteStore(folder, name) {
  const file = (id) => path.join(folder, `${id}.md`)
  const save = (id, md) => { mkdirSync(folder, { recursive: true }); const t = `${file(id)}.tmp`; writeFileSync(t, md); renameSync(t, file(id)) }
  const list = () => {
    try { return readdirSync(folder).filter((f) => f.endsWith('.md') && SESSION_ID.test(f.slice(0, -3))).map((f) => f.slice(0, -3)) }
    catch (e) { if (e.code === 'ENOENT') return []; throw e }
  }
  const intro = (id) => `# Notes from the 3D preview: ${name}, ${id.slice(0, 10)}, session ${id.slice(11)}

X, Y, Z are Blender scene coordinates in metres. Right and left are as seen in the driving direction.
When a note is done, change \`open\` to \`done\` in its heading and add a line \`- Done: what and in which file\` under its list.
`
  const sortKey = (id) => id.slice(0, 11) + id.slice(11).padStart(6, '0')
  const images = path.join(folder, 'images')
  const saveImages = (id, no, data) => {
    if (!data.length) return []
    mkdirSync(images, { recursive: true })
    const now = Date.now().toString(36)   // a new name every time, so the browser never shows an old picture
    return data.map(({ bytes, type }, i) => { const f = `${id}_${no}_${now}-${i}.${type}`; writeFileSync(path.join(images, f), bytes, { flag: 'wx' }); return f })
  }
  // Only files that the app named for this note: a line that points elsewhere never deletes anything.
  const deleteImages = (id, no, files) => { for (const f of files) if (f.startsWith(`${id}_${no}_`)) rmSync(path.join(images, f), { force: true }) }
  const findNote = (md, no) => read(md).find((q) => q.no === no)
  return {
    list: () => list().sort((a, b) => sortKey(b).localeCompare(sortKey(a))).map((id) => {
      const u = read(readFileSync(file(id), 'utf8'))
      return { id, count: u.length, open: u.filter((q) => q.status === 'open').length, modified: statSync(file(id)).mtimeMs }
    }),
    read: (id) => read(readFileSync(file(id), 'utf8')),
    add(id, note, crs, now = new Date()) {
      let md
      if (id) md = readFileSync(file(id), 'utf8')
      else {
        const d = day(now), no = Math.max(0, ...list().filter((s) => s.startsWith(d)).map((s) => +s.slice(11))) + 1
        id = `${d}_${no}`
        md = intro(id)
      }
      const w = add(md, note, crs, `${day(now)} ${pad2(now.getHours())}:${pad2(now.getMinutes())}`)
      const added = saveImages(id, w.no, note.images ?? [])
      save(id, added.length ? change(w.md, w.no, { added }) : w.md)
      return { id, no: w.no }
    },
    change(id, no, { images: newImages = [], removed = [], ...changes }) {
      const md = readFileSync(file(id), 'utf8'), u = findNote(md, no)
      if (!u) return false
      const oldImages = u.images.filter((f) => removed.includes(f))
      save(id, change(md, no, { ...changes, added: saveImages(id, no, newImages), removed: oldImages }))
      deleteImages(id, no, oldImages)
      return true
    },
    // A session without notes goes away with its file, unless somebody added text to the intro.
    remove(id, no) {
      const before = readFileSync(file(id), 'utf8'), md = remove(before, no)
      if (md == null) return false
      if (md === intro(id)) rmSync(file(id)); else save(id, md)
      deleteImages(id, no, findNote(before, no).images)
      return true
    },
  }
}
