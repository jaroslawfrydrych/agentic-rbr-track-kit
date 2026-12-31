// Runs the build tasks of the project (tools/build.json) from the Build panel, one at a time, with scripts/rbr_build.py of the kit. Logs: model/build_logs/<task>/.
// The runner works in its own process group and writes to a file: Ctrl+C of the server does not break it, and Stop ends that group only.
import { execFile, spawn } from 'node:child_process'
import { closeSync, existsSync, mkdirSync, openSync, readdirSync, readFileSync, realpathSync, rmSync, statSync } from 'node:fs'
import path from 'node:path'
import { promisify } from 'node:util'

const VERSION = /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/, WIN = process.platform === 'win32', RECIPE = 'tools/build.json'
const fail = (m, status) => Object.assign(new Error(m), { status })
const read = (p) => { try { return readFileSync(p, 'utf8') } catch { return '' } }
const exec = promisify(execFile)

// A build outside the preview (terminal, agent). Real commands only, not shells that have the script name in their text. Scripts that build nothing do not lock.
export const commandOf = (c) => (/^\S*\/?(z|ba|da)?sh /.test(c) || /--(watch|self-test|list|init)\b/.test(c) ? null
  : c.match(/^(?:\S*|\/.*\/)(?:python[\d.]*|blender)(?:\.exe)? (?:.*[\s\/\\])?(rbr_(?:build|classes|mesh|textures|grip|surface|scatter|backdrop|line|collision_objects|scene|shadows|export|pacenotes|weather|zip|tyre_marks|cameras|conditions|characters)\.py)(?: |$)/i)?.[1] ?? null)
const processDir = (pid) => { try { return realpathSync(`/proc/${pid}/cwd`) } catch { return exec('lsof', ['-w', '-a', '-d', 'cwd', '-p', pid, '-Fn']).then((r) => r.stdout, () => '').then((t) => t.match(/^n(.*)$/m)?.[1]) } }
function foreignWin(project) {   // Windows has no ps: rbr_build.py leaves its process number; single scripts started by hand are not seen
  const pid = +read(path.join(project, 'model/build_logs/running.pid')); if (!pid) return null
  try { process.kill(pid, 0); return 'rbr_build.py' } catch (e) { return e.code === 'EPERM' ? 'rbr_build.py' : null }   // signal 0 only asks whether the process exists
}
export async function foreign(project) {
  if (WIN) return foreignWin(project)
  const ps = await exec('ps', ['-axww', '-o', 'pid=,command='], { maxBuffer: 1 << 25 }).then((r) => r.stdout, () => ''), dir = realpathSync(project)
  for (const l of ps.split('\n')) {
    const [, pid, c] = l.match(/^\s*(\d+) (.*)$/) ?? [], what = c && commandOf(c); if (!what) continue
    const cwd = await processDir(pid)
    if (cwd === dir || cwd?.startsWith(dir + path.sep)) return what
  }
  return null
}

// kit: { python, scripts } from kit.json, written by rbr_preview.py
export function build(project, kit, extraEnv = {}, blocker = () => foreign(project)) {
  let now = null, last = null, starting = false
  const runner = kit && path.join(kit.scripts, 'rbr_build.py'), logs = path.join(project, 'model/build_logs')
  function recipe() {   // read each time: the project may add its own steps while the preview runs
    if (!runner || !existsSync(runner)) return { tasks: [], missing: 'The kit scripts were not found. Start the preview with rbr_preview.py once.' }
    if (!existsSync(path.join(project, RECIPE))) return { tasks: [], missing: `No ${RECIPE} in this project. Write it with rbr_build.py --init, then add the steps of your own scripts.` }
    try {
      return { tasks: Object.entries(JSON.parse(readFileSync(path.join(project, RECIPE), 'utf8'))).map(([id, z]) => {
        if (!/^[a-z0-9_-]+$/.test(id)) throw new Error(`task name ${id}`)
        return { id, name: String(z.label ?? id), about: String(z.about ?? ''), group: z.group === 'scene' ? 'scene' : 'game', overwrites: !!z.changes_scene, version: z.steps.some((s) => s.includes('{version}')) }
      }) }
    } catch (e) { return { tasks: [], missing: `${RECIPE} is wrong: ${e.message}` } }
  }
  function packages() {
    const n = (v) => v.split('.').map(Number)
    try { return readdirSync(path.join(project, 'model/export')).map((f) => f.match(/_v(\d+\.\d+\.\d+)\.zip$/)?.[1]).filter(Boolean).sort((a, b) => { const x = n(a), y = n(b); return x[0] - y[0] || x[1] - y[1] || x[2] - y[2] }) } catch { return [] }
  }
  // Steps are silent most of the time, so the last line of the newest step log is shown too.
  function step(dir) {
    try {
      const [f] = readdirSync(dir).filter((x) => x.endsWith('.txt')).map((x) => [x, statSync(path.join(dir, x)).mtimeMs]).sort((a, b) => b[1] - a[1] || b[0].localeCompare(a[0]))[0]
      return `${f}: ${read(path.join(dir, f)).trimEnd().split('\n').at(-1).slice(0, 200)}`
    } catch { return '' }
  }
  function judge(exitCode, dir) {
    let r = null; try { r = JSON.parse(read(path.join(dir, 'result.json'))) } catch {}
    if (r?.result === 'ok' && exitCode === 0) return { result: 'ok', notes: [] }
    if (r?.result === 'checks' && exitCode === 3) return { result: 'checks', notes: r.notes }
    return { result: 'error', notes: r?.notes?.length ? r.notes : [read(path.join(dir, 'build.log')).trimEnd().split('\n').at(-1) || `exit code ${exitCode}`] }
  }
  const show = (z) => z && { id: z.id, name: z.name, start: z.start, end: z.end, result: z.result, notes: z.notes, log: read(path.join(z.dir, 'build.log')).slice(-6000), step: z.end ? '' : step(z.dir), folder: path.relative(project, z.dir) }
  return {
    running: () => now && { id: now.id, overwrites: now.overwrites },
    async state() { return { ...recipe(), now: show(now), last: show(last), foreign: now ? null : await blocker(), latest: packages().at(-1) ?? null } },
    async run(id, version) {
      const task = recipe().tasks.find((z) => z.id === id)
      if (!task) throw fail('No such task in this project', 404)
      if (task.version && !(typeof version === 'string' && VERSION.test(version))) throw fail('Enter a version like 0.19.0', 400)
      if (task.version && packages().includes(version)) throw fail(`Version ${version} already exists, use a higher number`, 409)
      if (now || starting) throw fail('A build is already running', 409)
      starting = true
      try {
        const who = await blocker()
        if (who) throw fail(`${who} is already running outside the preview`, 409)
        const dir = path.join(logs, id); rmSync(dir, { recursive: true, force: true }); mkdirSync(dir, { recursive: true })
        const fd = openSync(path.join(dir, 'build.log'), 'w'), z = { ...task, dir, start: Date.now() }
        const p = spawn(kit.python, [runner, id, '--logs', dir, ...(task.version ? ['--version', version] : [])], { cwd: project, detached: !WIN, windowsHide: true, stdio: ['ignore', fd, fd], env: { ...process.env, ...extraEnv, RBR_STAGE: path.join(project, 'stage.json') } })
        closeSync(fd); now = z; z.p = p
        const finish = (exitCode, error) => {
          if (z.end) return
          Object.assign(z, { end: Date.now() }, z.stop ? { result: 'stop', notes: [] } : error ? { result: 'error', notes: [error] } : judge(exitCode, dir))
          now = null; last = z
        }
        p.on('error', (e) => finish(null, e.message)); p.on('close', (exitCode, signal) => finish(exitCode ?? signal))
      } finally { starting = false }
    },
    stop() {
      const pid = now?.p.pid; if (!pid) throw fail('Nothing is running', 409)
      now.stop = true
      if (WIN) execFile('taskkill', ['/T', '/F', '/PID', String(pid)], () => {})
      else try { process.kill(-pid) } catch (e) { if (e.code !== 'ESRCH') throw e }
    },
  }
}
