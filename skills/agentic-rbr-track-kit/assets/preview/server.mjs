// 3D preview of a stage with notes. Run it with scripts/rbr_preview.py of the kit, or `npm start` in this folder.
// Options: PORT=5180, BLENDER=path, PROJECT=another stage project, --open (opens the web browser).
// Reads the scene only from a copy, and by itself writes only <project>/notes/ (*.md and images/) and data/ in this folder.
// Three things change more, each only when the user clicks: Surfaces (grip paint file), Pacenotes (files in <project>/pacenotes) and Build (runs the tasks of tools/build.json).
import { execFile } from 'node:child_process'
import { constants, createReadStream, existsSync, readFileSync, readdirSync, statSync } from 'node:fs'
import { copyFile, mkdir, rename, rm } from 'node:fs/promises'
import http from 'node:http'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { build } from './build.mjs'
import { SESSION_ID, noteStore, describeTrack, imageType } from './notes.mjs'
import { pacenotes } from './pacenotes.mjs'
import { stage } from './stage.mjs'
import { surfaces } from './surfaces.mjs'
import { exportFogs } from './weather.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url)), PROJECT = path.resolve(process.env.PROJECT ?? path.join(HERE, '../..'))
let STAGE
try { STAGE = stage(PROJECT) } catch (e) { console.error(e.message); process.exit(1) }
const SCENE = STAGE.scene, DATA = path.join(HERE, 'data', STAGE.id)
const PORT = +(process.env.PORT ?? 5180), WIN = process.platform === 'win32'
function findBlender() {   // same order as blender() in rbr_init.py
  const wPath = (process.env.PATH ?? '').split(path.delimiter).map((d) => path.join(d, WIN ? 'blender.exe' : 'blender')), win = 'C:/Program Files/Blender Foundation'
  const installed = WIN && existsSync(win) ? readdirSync(win).sort((a, b) => b.localeCompare(a, 'en', { numeric: true })).map((d) => path.join(win, d, 'blender.exe')) : []
  return [...wPath, '/Applications/Blender.app/Contents/MacOS/Blender', ...installed].find((f) => existsSync(f)) ?? 'blender'
}
const BLENDER = process.env.BLENDER || findBlender()
const KIT = (() => { try { return JSON.parse(readFileSync(path.join(HERE, 'kit.json'), 'utf8')) } catch { return null } })()   // written by rbr_preview.py: { python, scripts }
const builds = build(PROJECT, KIT, { BLENDER })
const mat = surfaces(PROJECT, KIT), codriver = pacenotes(PROJECT, STAGE.name)
const notes = noteStore(path.join(PROJECT, 'notes'), STAGE.name)
const DIRS = { '/data/': DATA, '/textures/': STAGE.textures, '/vendor/three/': path.join(HERE, 'node_modules/three/build'), '/vendor/fonts/': path.join(HERE, 'node_modules/@fontsource-variable'), '/notes/images/': path.join(PROJECT, 'notes/images'), '/': path.join(HERE, 'public') }
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.png': 'image/png', '.jpg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp', '.bin': 'application/octet-stream', '.woff2': 'font/woff2', '.svg': 'image/svg+xml' }

let exporting = { running: false, error: null }
const mtime = (p) => { try { return statSync(p).mtimeMs } catch { return null } }
const FORMAT = 4   // same as FORMAT in export.py
const dataMtime = () => { try { const z = JSON.parse(readFileSync(path.join(DATA, 'source.json'), 'utf8')); return z.format === FORMAT ? z.mtime : null } catch { return null } }

async function refresh() {
  if (exporting.running) return
  exporting = { running: true, error: null }
  const tmp = path.join(DATA, 'next'), copy = path.join(DATA, 'copy.blend')
  try {
    await mkdir(tmp, { recursive: true })
    const m = mtime(SCENE)
    if (m == null) throw new ApiError(404, 'No model/stage.blend yet: build the scene in the Build panel or with rbr_scene.py')
    await copyFile(SCENE, copy, constants.COPYFILE_FICLONE)
    await new Promise((ok, reject) => execFile(BLENDER, ['-b', copy, '--python-exit-code', '1', '-P', path.join(HERE, 'export.py'), '--', tmp, path.join(DATA, 'textures'), String(m), JSON.stringify(STAGE)],
      { maxBuffer: 1 << 26 }, (e, out, err) => (e ? reject(new Error(`${out}\n${err}`.trim().split('\n').filter((l) => /Error|error/.test(l) && !l.startsWith('Error: script failed')).at(-1) ?? e.message)) : ok())))
    for (const f of ['geo.bin', 'scene.json', 'source.json']) await rename(path.join(tmp, f), path.join(DATA, f))
    exporting = { running: false, error: null }
  } catch (e) { exporting = { running: false, error: e.message }; console.error('Scene export:', e.message) }
  finally { await rm(copy, { force: true }); await rm(tmp, { recursive: true, force: true }) }
}

const state = () => { const d = dataMtime(), s = mtime(SCENE); return { ...exporting, stage: STAGE.id, version: d, ready: d != null && existsSync(path.join(DATA, 'geo.bin')), stale: d != null && s != null && s !== d, sessions: notes.list(), surfaces: mat.has(), pacenotes: codriver.version(), build: { running: builds.running() } } }

class ApiError extends Error { constructor(status, m) { super(m); this.status = status } }
const json = (res, status, data) => { res.writeHead(status, { 'Content-Type': MIME['.json'], 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' }); res.end(JSON.stringify(data)) }

async function body(req, limit = 1e5) {
  if (!/^application\/json\b/.test(req.headers['content-type'] ?? '')) throw new ApiError(415, 'Expected JSON')
  let s = '', n = 0
  req.setEncoding('utf8')
  for await (const c of req) { n += c.length; if (n > limit) throw new ApiError(413, 'Content too long'); s += c }
  try { const o = JSON.parse(s || '{}'); if (o && typeof o === 'object') return o } catch {}
  throw new ApiError(400, 'Invalid JSON')
}
const text = (t) => { if (typeof t !== 'string' || !t.trim()) throw new ApiError(400, 'Empty note'); return t }
// New images of a note arrive as base64 strings in the JSON of the request.
const NOTE_LIMIT = 6e7
function decodeImages(a = []) {
  if (!Array.isArray(a) || a.length > 10) throw new ApiError(400, 'At most 10 images at once')
  return a.map((s) => {
    const bytes = Buffer.from(typeof s === 'string' ? s : '', 'base64'), type = imageType(bytes)
    if (!type) throw new ApiError(415, 'Only PNG, JPEG, GIF or WebP images')
    return { bytes, type }
  })
}
const areNumbers = (a, n) => Array.isArray(a) && a.length === n && a.every(Number.isFinite)

async function api(req, res, url) {
  const [, , what, id, , noText] = url.pathname.split('/'), m = req.method
  if (what === 'state' && m === 'GET') return json(res, 200, state())
  if (what === 'fogs' && m === 'GET') return json(res, 200, exportFogs(STAGE.exportDir))
  if (what === 'refresh' && m === 'POST') { await body(req); refresh(); return json(res, 202, state()) }
  if (what === 'surfaces' && m === 'GET') return json(res, 200, await mat.read())
  if (what === 'surfaces' && m === 'PUT') return json(res, 200, await mat.save(await body(req, 5e6)))
  if (what === 'pacenotes' && m === 'GET') return json(res, 200, codriver.read(url.searchParams.get('file')))
  if (what === 'pacenotes' && m === 'PUT') return json(res, 200, codriver.save(await body(req, 1e6)))
  if (what === 'codrivers' && m === 'GET') return json(res, 200, codriver.dictionaries())
  if (what === 'build') {
    if (m === 'GET') return json(res, 200, await builds.state())
    if (m === 'POST') { const b = await body(req); await builds.run(b.task, b.version); return json(res, 202, await builds.state()) }
    if (m === 'DELETE') { await body(req); builds.stop(); return json(res, 202, await builds.state()) }
  }
  if (what === 'notes' && m === 'POST') {
    const b = await body(req, NOTE_LIMIT)
    if (b.session != null && !(SESSION_ID.test(b.session) && notes.list().some((s) => s.id === b.session))) throw new ApiError(404, 'No such session')
    if (!areNumbers(b.place, 3) || !Array.isArray(b.passes) || !b.passes.every((p) => areNumbers([p?.m, p?.side], 2))) throw new ApiError(400, 'Invalid location')
    return json(res, 201, notes.add(b.session ?? null, { place: b.place, track: describeTrack(b.passes), object: String(b.object ?? '').slice(0, 300), text: text(b.text), images: decodeImages(b.images) }, STAGE))
  }
  if (what === 'sessions' && SESSION_ID.test(id ?? '') && notes.list().some((s) => s.id === id)) {
    if (m === 'GET') return json(res, 200, notes.read(id))
    if (m === 'PATCH' || m === 'DELETE') {
      const b = await body(req, m === 'PATCH' ? NOTE_LIMIT : undefined), no = +noText
      if (m === 'PATCH' && b.status != null && !['open', 'done'].includes(b.status)) throw new ApiError(400, 'Invalid status')
      const ok = m === 'DELETE' ? notes.remove(id, no) : notes.change(id, no, { status: b.status, text: b.text == null ? null : text(b.text), images: decodeImages(b.images), removed: Array.isArray(b.removed) ? b.removed : [] })
      if (!ok) throw new ApiError(404, 'No such note')
      return json(res, 200, notes.list().some((s) => s.id === id) ? notes.read(id) : [])
    }
  }
  throw new ApiError(404, 'Not found')
}

function file(req, res, url) {
  const p = decodeURIComponent(url.pathname), k = Object.keys(DIRS).find((q) => p.startsWith(q)), base = DIRS[k]
  const f = path.resolve(base, p === '/' ? 'index.html' : p.slice(k.length)), s = f.startsWith(base + path.sep) && MIME[path.extname(f)] && existsSync(f) && statSync(f)
  if (!s || !s.isFile()) throw new ApiError(404, 'Not found')
  const etag = `"${s.mtimeMs}-${s.size}"`, h = { 'Content-Type': MIME[path.extname(f)], 'X-Content-Type-Options': 'nosniff', 'Cache-Control': 'no-cache', ETag: etag }
  if (req.headers['if-none-match'] === etag) { res.writeHead(304, h); return res.end() }
  res.writeHead(200, { ...h, 'Content-Length': s.size })
  createReadStream(f).on('error', () => res.destroy()).pipe(res)
}

http.createServer(async (req, res) => {
  try {
    // This computer only: a foreign Host means a web page that pretends to be localhost.
    if (![`localhost:${PORT}`, `127.0.0.1:${PORT}`].includes(req.headers.host)) throw new ApiError(403, 'Localhost only')
    const url = new URL(req.url, 'http://localhost')
    if (url.pathname.startsWith('/api/')) return await api(req, res, url)
    if (req.method !== 'GET') throw new ApiError(405, 'GET only')
    file(req, res, url)
  } catch (e) { if (!e.status) console.error(e); if (!res.headersSent) json(res, e.status ?? (e instanceof URIError ? 400 : 500), { error: e.status ? e.message : 'Server error' }); else res.destroy() }
}).on('error', (e) => { console.error(e.code === 'EADDRINUSE' ? `Port ${PORT} is in use: the preview is already running, or start it on another port (rbr_preview.py --port 5181)` : e.message); process.exit(1) })
  .listen(PORT, '127.0.0.1', () => {
    const address = `http://localhost:${PORT}`
    console.log(`Preview: ${address}`)
    if (!state().ready) { console.log('First run: preparing scene data (about 15 seconds)…'); refresh() }
    if (process.argv.includes('--open')) execFile(...(WIN ? ['cmd', ['/c', 'start', '', address]] : [process.platform === 'darwin' ? 'open' : 'xdg-open', [address]]), () => {})
  })
