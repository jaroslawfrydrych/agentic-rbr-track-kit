// Runs the build tasks of the project (tools/build.json) from the Build panel, one at a time, with scripts/rbr_build.py of the kit. Logs: model/build_logs/<task>/.
// The runner works in its own process group and writes to a file: Ctrl+C of the server does not break it, and Stop ends that group only.
import { execFile, spawn } from 'node:child_process'
import { closeSync, existsSync, mkdirSync, openSync, readdirSync, readFileSync, realpathSync, rmSync, statSync } from 'node:fs'
import path from 'node:path'
import { promisify } from 'node:util'

const WERSJA = /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/, WIN = process.platform === 'win32', PRZEPIS = 'tools/build.json'
const zle = (m, kod) => Object.assign(new Error(m), { kod })
const czytaj = (p) => { try { return readFileSync(p, 'utf8') } catch { return '' } }
const wykonaj = promisify(execFile)

// A build outside the preview (terminal, agent). Real commands only, not shells that have the script name in their text. Scripts that build nothing do not lock.
export const polecenie = (c) => (/^\S*\/?(z|ba|da)?sh /.test(c) || /--(watch|self-test|list|init)\b/.test(c) ? null
  : c.match(/^(?:\S*|\/.*\/)(?:python[\d.]*|blender)(?:\.exe)? (?:.*[\s\/\\])?(rbr_(?:build|classes|mesh|textures|grip|surface|scatter|backdrop|line|collision_objects|scene|shadows|export|pacenotes|weather|zip|tyre_marks|cameras|conditions|characters)\.py)(?: |$)/i)?.[1] ?? null)
const katalogProcesu = (pid) => { try { return realpathSync(`/proc/${pid}/cwd`) } catch { return wykonaj('lsof', ['-w', '-a', '-d', 'cwd', '-p', pid, '-Fn']).then((r) => r.stdout, () => '').then((t) => t.match(/^n(.*)$/m)?.[1]) } }
function obcaWin(projekt) {   // Windows has no ps: rbr_build.py leaves its process number; single scripts started by hand are not seen
  const pid = +czytaj(path.join(projekt, 'model/build_logs/running.pid')); if (!pid) return null
  try { process.kill(pid, 0); return 'rbr_build.py' } catch (e) { return e.code === 'EPERM' ? 'rbr_build.py' : null }   // signal 0 only asks whether the process exists
}
export async function obca(projekt) {
  if (WIN) return obcaWin(projekt)
  const ps = await wykonaj('ps', ['-axww', '-o', 'pid=,command='], { maxBuffer: 1 << 25 }).then((r) => r.stdout, () => ''), kat = realpathSync(projekt)
  for (const l of ps.split('\n')) {
    const [, pid, c] = l.match(/^\s*(\d+) (.*)$/) ?? [], co = c && polecenie(c); if (!co) continue
    const cwd = await katalogProcesu(pid)
    if (cwd === kat || cwd?.startsWith(kat + path.sep)) return co
  }
  return null
}

// kit: { python, scripts } from kit.json, written by rbr_preview.py
export function budowa(projekt, kit, srodowisko = {}, blokada = () => obca(projekt)) {
  let teraz = null, ostatnie = null, start = false
  const runner = kit && path.join(kit.scripts, 'rbr_build.py'), logi = path.join(projekt, 'model/build_logs')
  function przepis() {   // read each time: the project may add its own steps while the preview runs
    if (!runner || !existsSync(runner)) return { zadania: [], brak: 'The kit scripts were not found. Start the preview with rbr_preview.py once.' }
    if (!existsSync(path.join(projekt, PRZEPIS))) return { zadania: [], brak: `No ${PRZEPIS} in this project. Write it with rbr_build.py --init, then add the steps of your own scripts.` }
    try {
      return { zadania: Object.entries(JSON.parse(readFileSync(path.join(projekt, PRZEPIS), 'utf8'))).map(([id, z]) => {
        if (!/^[a-z0-9_-]+$/.test(id)) throw new Error(`task name ${id}`)
        return { id, nazwa: String(z.label ?? id), opis: String(z.about ?? ''), grupa: z.group === 'scene' ? 'scene' : 'game', zmienia: !!z.changes_scene, wersja: z.steps.some((s) => s.includes('{version}')) }
      }) }
    } catch (e) { return { zadania: [], brak: `${PRZEPIS} is wrong: ${e.message}` } }
  }
  function paczki() {
    const n = (v) => v.split('.').map(Number)
    try { return readdirSync(path.join(projekt, 'model/export')).map((f) => f.match(/_v(\d+\.\d+\.\d+)\.zip$/)?.[1]).filter(Boolean).sort((a, b) => { const x = n(a), y = n(b); return x[0] - y[0] || x[1] - y[1] || x[2] - y[2] }) } catch { return [] }
  }
  // Steps are silent most of the time, so the last line of the newest step log is shown too.
  function krok(kat) {
    try {
      const [f] = readdirSync(kat).filter((x) => x.endsWith('.txt')).map((x) => [x, statSync(path.join(kat, x)).mtimeMs]).sort((a, b) => b[1] - a[1] || b[0].localeCompare(a[0]))[0]
      return `${f}: ${czytaj(path.join(kat, f)).trimEnd().split('\n').at(-1).slice(0, 200)}`
    } catch { return '' }
  }
  function ocen(kod, kat) {
    let r = null; try { r = JSON.parse(czytaj(path.join(kat, 'result.json'))) } catch {}
    if (r?.result === 'ok' && kod === 0) return { wynik: 'ok', uwagi: [] }
    if (r?.result === 'checks' && kod === 3) return { wynik: 'testy', uwagi: r.notes }
    return { wynik: 'blad', uwagi: r?.notes?.length ? r.notes : [czytaj(path.join(kat, 'build.log')).trimEnd().split('\n').at(-1) || `exit code ${kod}`] }
  }
  const pokaz = (z) => z && { id: z.id, nazwa: z.nazwa, od: z.od, do: z.do, wynik: z.wynik, uwagi: z.uwagi, log: czytaj(path.join(z.kat, 'build.log')).slice(-6000), krok: z.do ? '' : krok(z.kat), katalog: path.relative(projekt, z.kat) }
  return {
    trwa: () => teraz && { id: teraz.id, zmienia: teraz.zmienia },
    async stan() { return { ...przepis(), teraz: pokaz(teraz), ostatnie: pokaz(ostatnie), obca: teraz ? null : await blokada(), paczka: paczki().at(-1) ?? null } },
    async uruchom(id, wersja) {
      const zad = przepis().zadania.find((z) => z.id === id)
      if (!zad) throw zle('No such task in this project', 404)
      if (zad.wersja && !(typeof wersja === 'string' && WERSJA.test(wersja))) throw zle('Enter a version like 0.19.0', 400)
      if (zad.wersja && paczki().includes(wersja)) throw zle(`Version ${wersja} already exists, use a higher number`, 409)
      if (teraz || start) throw zle('A build is already running', 409)
      start = true
      try {
        const kto = await blokada()
        if (kto) throw zle(`${kto} is already running outside the preview`, 409)
        const kat = path.join(logi, id); rmSync(kat, { recursive: true, force: true }); mkdirSync(kat, { recursive: true })
        const fd = openSync(path.join(kat, 'build.log'), 'w'), z = { ...zad, kat, od: Date.now() }
        const p = spawn(kit.python, [runner, id, '--logs', kat, ...(zad.wersja ? ['--version', wersja] : [])], { cwd: projekt, detached: !WIN, windowsHide: true, stdio: ['ignore', fd, fd], env: { ...process.env, ...srodowisko, RBR_STAGE: path.join(projekt, 'stage.json') } })
        closeSync(fd); teraz = z; z.p = p
        const koniec = (kod, blad) => {
          if (z.do) return
          Object.assign(z, { do: Date.now() }, z.stop ? { wynik: 'stop', uwagi: [] } : blad ? { wynik: 'blad', uwagi: [blad] } : ocen(kod, kat))
          teraz = null; ostatnie = z
        }
        p.on('error', (e) => koniec(null, e.message)); p.on('close', (kod, sygnal) => koniec(kod ?? sygnal))
      } finally { start = false }
    },
    zatrzymaj() {
      const pid = teraz?.p.pid; if (!pid) throw zle('Nothing is running', 409)
      teraz.stop = true
      if (WIN) execFile('taskkill', ['/T', '/F', '/PID', String(pid)], () => {})
      else try { process.kill(-pid) } catch (e) { if (e.code !== 'ESRCH') throw e }
    },
  }
}
