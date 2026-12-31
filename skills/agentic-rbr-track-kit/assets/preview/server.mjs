// 3D preview of a stage with notes. Run it with scripts/rbr_preview.py of the kit, or `npm start` in this folder.
// Options: PORT=5180, BLENDER=path, PROJEKT=another stage project, --open (opens the web browser).
// Reads the scene only from a copy, and by itself writes only <project>/notes/ (*.md and images/) and data/ in this folder.
// Three things change more, each only when the user clicks: Surfaces (grip paint file), Pacenotes (files in <project>/pacenotes) and Build (runs the tasks of tools/build.json).
// Comments and messages are in English; the names in the code are Polish, as in the project the tool comes from.
import { execFile } from 'node:child_process'
import { constants, createReadStream, existsSync, readFileSync, readdirSync, statSync } from 'node:fs'
import { copyFile, mkdir, rename, rm } from 'node:fs/promises'
import http from 'node:http'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { budowa } from './build.mjs'
import { ID_SESJI, magazyn, opisTrasy, typObrazu } from './notes.mjs'
import { opis } from './pacenotes.mjs'
import { trasa } from './stage.mjs'
import { materialy } from './surfaces.mjs'
import { mglyEksportu } from './weather.mjs'

const TU = path.dirname(fileURLToPath(import.meta.url)), PROJEKT = path.resolve(process.env.PROJEKT ?? path.join(TU, '../..'))
let TRASA
try { TRASA = trasa(PROJEKT) } catch (e) { console.error(e.message); process.exit(1) }
const SCENA = TRASA.scena, DANE = path.join(TU, 'data', TRASA.id)
const PORT = +(process.env.PORT ?? 5180), WIN = process.platform === 'win32'
function szukajBlendera() {   // same order as blender() in rbr_init.py
  const wPath = (process.env.PATH ?? '').split(path.delimiter).map((d) => path.join(d, WIN ? 'blender.exe' : 'blender')), win = 'C:/Program Files/Blender Foundation'
  const zainstalowane = WIN && existsSync(win) ? readdirSync(win).sort((a, b) => b.localeCompare(a, 'en', { numeric: true })).map((d) => path.join(win, d, 'blender.exe')) : []
  return [...wPath, '/Applications/Blender.app/Contents/MacOS/Blender', ...zainstalowane].find((f) => existsSync(f)) ?? 'blender'
}
const BLENDER = process.env.BLENDER || szukajBlendera()
const KIT = (() => { try { return JSON.parse(readFileSync(path.join(TU, 'kit.json'), 'utf8')) } catch { return null } })()   // written by rbr_preview.py: { python, scripts }
const bud = budowa(PROJEKT, KIT, { BLENDER })
const mat = materialy(PROJEKT, KIT), pilot = opis(PROJEKT, TRASA.nazwa)
const uwagi = magazyn(path.join(PROJEKT, 'notes'), TRASA.nazwa)
const KATALOGI = { '/data/': DANE, '/tekstury/': TRASA.tekstury, '/vendor/three/': path.join(TU, 'node_modules/three/build'), '/vendor/czcionki/': path.join(TU, 'node_modules/@fontsource-variable'), '/notes/images/': path.join(PROJEKT, 'notes/images'), '/': path.join(TU, 'public') }
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.png': 'image/png', '.jpg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp', '.bin': 'application/octet-stream', '.woff2': 'font/woff2', '.svg': 'image/svg+xml' }

let eksport = { trwa: false, blad: null }
const mtime = (p) => { try { return statSync(p).mtimeMs } catch { return null } }
const FORMAT = 2   // same as FORMAT in export.py
const mtimeDanych = () => { try { const z = JSON.parse(readFileSync(path.join(DANE, 'zrodlo.json'), 'utf8')); return z.format === FORMAT ? z.mtime : null } catch { return null } }

async function odswiez() {
  if (eksport.trwa) return
  eksport = { trwa: true, blad: null }
  const tmp = path.join(DANE, 'nowe'), kopia = path.join(DANE, 'kopia.blend')
  try {
    await mkdir(tmp, { recursive: true })
    const m = mtime(SCENA)
    if (m == null) throw new Blad(404, 'No model/stage.blend yet: build the scene in the Build panel or with rbr_scene.py')
    await copyFile(SCENA, kopia, constants.COPYFILE_FICLONE)
    await new Promise((ok, zle) => execFile(BLENDER, ['-b', kopia, '--python-exit-code', '1', '-P', path.join(TU, 'export.py'), '--', tmp, path.join(DANE, 'tekstury'), String(m), JSON.stringify(TRASA)],
      { maxBuffer: 1 << 26 }, (e, out, err) => (e ? zle(new Error(`${out}\n${err}`.trim().split('\n').filter((l) => /Error|error/.test(l) && !l.startsWith('Error: script failed')).at(-1) ?? e.message)) : ok())))
    for (const f of ['geo.bin', 'scena.json', 'zrodlo.json']) await rename(path.join(tmp, f), path.join(DANE, f))
    eksport = { trwa: false, blad: null }
  } catch (e) { eksport = { trwa: false, blad: e.message }; console.error('Scene export:', e.message) }
  finally { await rm(kopia, { force: true }); await rm(tmp, { recursive: true, force: true }) }
}

const stan = () => { const d = mtimeDanych(), s = mtime(SCENA); return { ...eksport, trasa: TRASA.id, wersja: d, gotowe: d != null && existsSync(path.join(DANE, 'geo.bin')), nieaktualne: d != null && s != null && s !== d, sesje: uwagi.lista(), materialy: mat.jest(), opis: pilot.wersja(), budowa: { trwa: bud.trwa() } } }

class Blad extends Error { constructor(kod, m) { super(m); this.kod = kod } }
const json = (res, kod, dane) => { res.writeHead(kod, { 'Content-Type': MIME['.json'], 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' }); res.end(JSON.stringify(dane)) }

async function cialo(req, limit = 1e5) {
  if (!/^application\/json\b/.test(req.headers['content-type'] ?? '')) throw new Blad(415, 'Expected JSON')
  let s = '', n = 0
  req.setEncoding('utf8')
  for await (const c of req) { n += c.length; if (n > limit) throw new Blad(413, 'Content too long'); s += c }
  try { const o = JSON.parse(s || '{}'); if (o && typeof o === 'object') return o } catch {}
  throw new Blad(400, 'Invalid JSON')
}
const tekst = (t) => { if (typeof t !== 'string' || !t.trim()) throw new Blad(400, 'Empty note'); return t }
// New images of a note arrive as base64 strings in the JSON of the request.
const LIMIT_UWAGI = 6e7
function obrazki(a = []) {
  if (!Array.isArray(a) || a.length > 10) throw new Blad(400, 'At most 10 images at once')
  return a.map((s) => {
    const bajty = Buffer.from(typeof s === 'string' ? s : '', 'base64'), typ = typObrazu(bajty)
    if (!typ) throw new Blad(415, 'Only PNG, JPEG, GIF or WebP images')
    return { bajty, typ }
  })
}
const liczby = (a, n) => Array.isArray(a) && a.length === n && a.every(Number.isFinite)

async function api(req, res, url) {
  const [, , co, id, , nrT] = url.pathname.split('/'), m = req.method
  if (co === 'stan' && m === 'GET') return json(res, 200, stan())
  if (co === 'mgly' && m === 'GET') return json(res, 200, mglyEksportu(TRASA.eksport))
  if (co === 'odswiez' && m === 'POST') { await cialo(req); odswiez(); return json(res, 202, stan()) }
  if (co === 'materialy' && m === 'GET') return json(res, 200, await mat.czytaj())
  if (co === 'materialy' && m === 'PUT') return json(res, 200, await mat.zapisz(await cialo(req, 5e6)))
  if (co === 'opis' && m === 'GET') return json(res, 200, pilot.czytaj(url.searchParams.get('plik')))
  if (co === 'opis' && m === 'PUT') return json(res, 200, pilot.zapisz(await cialo(req, 1e6)))
  if (co === 'piloci' && m === 'GET') return json(res, 200, pilot.slowniki())
  if (co === 'budowa') {
    if (m === 'GET') return json(res, 200, await bud.stan())
    if (m === 'POST') { const b = await cialo(req); await bud.uruchom(b.zadanie, b.wersja); return json(res, 202, await bud.stan()) }
    if (m === 'DELETE') { await cialo(req); bud.zatrzymaj(); return json(res, 202, await bud.stan()) }
  }
  if (co === 'uwagi' && m === 'POST') {
    const b = await cialo(req, LIMIT_UWAGI)
    if (b.sesja != null && !(ID_SESJI.test(b.sesja) && uwagi.lista().some((s) => s.id === b.sesja))) throw new Blad(404, 'No such session')
    if (!liczby(b.miejsce, 3) || !Array.isArray(b.przejazdy) || !b.przejazdy.every((p) => liczby([p?.m, p?.bok], 2))) throw new Blad(400, 'Invalid location')
    return json(res, 201, uwagi.dodaj(b.sesja ?? null, { miejsce: b.miejsce, trasa: opisTrasy(b.przejazdy), obiekt: String(b.obiekt ?? '').slice(0, 300), tekst: tekst(b.tekst), obrazy: obrazki(b.obrazy) }, TRASA))
  }
  if (co === 'sesje' && ID_SESJI.test(id ?? '') && uwagi.lista().some((s) => s.id === id)) {
    if (m === 'GET') return json(res, 200, uwagi.czytaj(id))
    if (m === 'PATCH' || m === 'DELETE') {
      const b = await cialo(req, m === 'PATCH' ? LIMIT_UWAGI : undefined), nr = +nrT
      if (m === 'PATCH' && b.status != null && !['open', 'done'].includes(b.status)) throw new Blad(400, 'Invalid status')
      const ok = m === 'DELETE' ? uwagi.usun(id, nr) : uwagi.zmien(id, nr, { status: b.status, tekst: b.tekst == null ? null : tekst(b.tekst), obrazy: obrazki(b.obrazy), zdjete: Array.isArray(b.zdjete) ? b.zdjete : [] })
      if (!ok) throw new Blad(404, 'No such note')
      return json(res, 200, uwagi.lista().some((s) => s.id === id) ? uwagi.czytaj(id) : [])
    }
  }
  throw new Blad(404, 'Not found')
}

function plik(req, res, url) {
  const p = decodeURIComponent(url.pathname), k = Object.keys(KATALOGI).find((q) => p.startsWith(q)), baza = KATALOGI[k]
  const f = path.resolve(baza, p === '/' ? 'index.html' : p.slice(k.length)), s = f.startsWith(baza + path.sep) && MIME[path.extname(f)] && existsSync(f) && statSync(f)
  if (!s || !s.isFile()) throw new Blad(404, 'Not found')
  const etag = `"${s.mtimeMs}-${s.size}"`, h = { 'Content-Type': MIME[path.extname(f)], 'X-Content-Type-Options': 'nosniff', 'Cache-Control': 'no-cache', ETag: etag }
  if (req.headers['if-none-match'] === etag) { res.writeHead(304, h); return res.end() }
  res.writeHead(200, { ...h, 'Content-Length': s.size })
  createReadStream(f).on('error', () => res.destroy()).pipe(res)
}

http.createServer(async (req, res) => {
  try {
    // This computer only: a foreign Host means a web page that pretends to be localhost.
    if (![`localhost:${PORT}`, `127.0.0.1:${PORT}`].includes(req.headers.host)) throw new Blad(403, 'Localhost only')
    const url = new URL(req.url, 'http://localhost')
    if (url.pathname.startsWith('/api/')) return await api(req, res, url)
    if (req.method !== 'GET') throw new Blad(405, 'GET only')
    plik(req, res, url)
  } catch (e) { if (!e.kod) console.error(e); if (!res.headersSent) json(res, e.kod ?? (e instanceof URIError ? 400 : 500), { blad: e.kod ? e.message : 'Server error' }); else res.destroy() }
}).on('error', (e) => { console.error(e.code === 'EADDRINUSE' ? `Port ${PORT} is in use: the preview is already running, or start it on another port (rbr_preview.py --port 5181)` : e.message); process.exit(1) })
  .listen(PORT, '127.0.0.1', () => {
    const adres = `http://localhost:${PORT}`
    console.log(`Preview: ${adres}`)
    if (!stan().gotowe) { console.log('First run: preparing scene data (about 15 seconds)…'); odswiez() }
    if (process.argv.includes('--open')) execFile(...(WIN ? ['cmd', ['/c', 'start', '', adres]] : [process.platform === 'darwin' ? 'open' : 'xdg-open', [adres]]), () => {})
  })
