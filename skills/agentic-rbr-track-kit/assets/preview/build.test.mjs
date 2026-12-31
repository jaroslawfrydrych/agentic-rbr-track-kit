// node --test. Runs the real scripts/rbr_build.py of the kit with small steps; needs python3 (PYTHON=path for another one).
import { spawnSync } from 'node:child_process'
import assert from 'node:assert/strict'
import { existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'
import { build, foreign, commandOf } from './build.mjs'

const INSTALLED = new URL('kit.json', import.meta.url)   // in a project the scripts are not next to the preview
const KIT = existsSync(INSTALLED) ? JSON.parse(readFileSync(INSTALLED, 'utf8')) : { python: process.env.PYTHON ?? 'python3', scripts: process.env.KIT_SCRIPTS ?? path.join(path.dirname(fileURLToPath(import.meta.url)), '../../scripts') }
const waitFor = async (f) => { for (let i = 0; i < 200; i++) { const w = await f(); if (w) return w; await new Promise((r) => setTimeout(r, 50)) } assert.fail('time is up') }

test('recognises real build commands only', () => {
  assert.equal(commandOf('python3 /a b/scripts/rbr_mesh.py'), 'rbr_mesh.py')
  assert.equal(commandOf('/a b/.venv/bin/python /a b/scripts/rbr_build.py full'), 'rbr_build.py')
  assert.equal(commandOf('/Applications/Blender.app/Contents/MacOS/Blender -b --python-exit-code 1 --python /k/rbr_scene.py'), 'rbr_scene.py')
  for (const c of ['/bin/zsh -c python3 rbr_mesh.py', 'less scripts/rbr_mesh.py', 'python3 /k/rbr_preview.py . --open', 'python3 /k/rbr_check_mesh.py', 'python3 /k/rbr_grip.py --watch', '/x/Blender -b k.blend -P /p/tools/preview/export.py']) assert.equal(commandOf(c), null, c)
})

function makeProject(tasks) {
  const dir = mkdtempSync(path.join(tmpdir(), 'bu ild-')), w = (p) => path.join(dir, p)   // a space in the path
  mkdirSync(w('tools')); mkdirSync(w('model/export'), { recursive: true })
  writeFileSync(w('stage.json'), JSON.stringify({ name: 'T', epsg: 2180, origin: [1, 2], bounds: [-10, -10, 10, 10] }))
  for (const v of ['0.9.0', '0.18.0']) writeFileSync(w(`model/export/T_v${v}.zip`), '')
  if (tasks) writeFileSync(w('tools/build.json'), JSON.stringify(tasks))
  return { dir, w, script: (n, t) => writeFileSync(w(`tools/${n}.py`), t) }
}

test('one at a time, stops the whole group, respects a build outside', async () => {
  const { dir, w, script } = makeProject({ full: { label: 'All', group: 'scene', changes_scene: true, steps: ['python tools/slow.py'] }, bad: { steps: ['python tools/check_a.py', 'python tools/bad.py', 'python tools/zip.py x'] }, checks: { steps: ['python tools/check_a.py', 'python tools/zip.py x'] }, zip: { steps: ['python tools/zip.py {version}'] } })
  script('check_a', 'raise SystemExit("two walls")'); script('bad', 'raise SystemExit("no luck")'); script('zip', 'import sys; print("version", sys.argv[1])')
  script('slow', `import subprocess,sys\nprint("started",flush=True)\nsubprocess.run([sys.executable,"-c","import time;time.sleep(2);open(${JSON.stringify(w('survived').replaceAll('\\', '/')).replaceAll('"', "'")},'w')"])`)
  let who = 'rbr_mesh.py'; const b = build(dir, KIT, {}, async () => who), finished = (id) => waitFor(async () => { const s = await b.state(); return !s.now && s.last?.id === id && s.last })
  const s0 = await b.state(); assert.deepEqual(s0.tasks.map((z) => [z.id, z.name, z.group, z.overwrites, z.version]), [['full', 'All', 'scene', true, false], ['bad', 'bad', 'game', false, false], ['checks', 'checks', 'game', false, false], ['zip', 'zip', 'game', false, true]])
  assert.equal(s0.foreign, 'rbr_mesh.py'); assert.equal(s0.latest, '0.18.0')
  await assert.rejects(b.run('bad'), { status: 409 }); assert.equal(existsSync(w('model/build_logs')), false); who = null
  await assert.rejects(b.run('nothing'), { status: 404 }); await assert.rejects(b.run('../x'), { status: 404 })
  for (const v of [undefined, '1', '01.0.0', '1.0.0; rm', ['1.0.0']]) await assert.rejects(b.run('zip', v), { status: 400 })
  await assert.rejects(b.run('zip', '0.18.0'), { status: 409 })
  const [p, d] = await Promise.allSettled([b.run('bad'), b.run('bad')]); assert.equal(p.status, 'fulfilled'); assert.equal(d.reason.status, 409)
  let z = await finished('bad'); assert.equal(z.result, 'error'); assert.deepEqual(z.notes, ['bad: no luck', 'check_a: two walls'])
  await b.run('checks'); z = await finished('checks'); assert.equal(z.result, 'checks'); assert.deepEqual(z.notes, ['check_a: two walls'])
  await b.run('full'); assert.deepEqual(b.running(), { id: 'full', overwrites: true }); await waitFor(async () => (await b.state()).now.step.includes('started')); await assert.rejects(b.run('bad'), { status: 409 })
  b.stop(); await waitFor(() => !b.running()); assert.equal((await b.state()).last.result, 'stop'); assert.throws(() => b.stop(), { status: 409 })
  await new Promise((r) => setTimeout(r, 2200)); assert.equal(existsSync(w('survived')), false)
  await b.run('zip', '0.19.0'); z = await finished('zip'); assert.equal(z.result, 'ok'); assert.match(z.log, /1\/1 zip: 0/)
})

test('says why there is nothing to build', async () => {
  const without = makeProject(), broken = makeProject({ x: {} })
  assert.match((await build(without.dir, KIT, {}, async () => null).state()).missing, /--init/)
  assert.match((await build(broken.dir, KIT, {}, async () => null).state()).missing, /is wrong/)
  assert.match((await build(broken.dir, null, {}, async () => null).state()).missing, /rbr_preview\.py/)
})

test('sees a build in this project, not in another one', { skip: process.platform === 'win32' }, async () => {
  const a = makeProject({ full: { steps: ['python tools/slow.py'] } }), c = makeProject(); a.script('slow', 'import time; time.sleep(30)')
  const b = build(a.dir, KIT, {}, async () => null); await b.run('full')
  try { await waitFor(async () => (await foreign(a.dir)) === 'rbr_build.py'); assert.equal(await foreign(c.dir), null) } finally { b.stop() }
})

test('Windows: sees the process number left by rbr_build.py, ignores a dead one', { skip: process.platform !== 'win32' }, async () => {
  const dir = mkdtempSync(path.join(tmpdir(), 'pid-')), file = path.join(dir, 'model/build_logs/running.pid'); mkdirSync(path.dirname(file), { recursive: true })
  assert.equal(await foreign(dir), null); writeFileSync(file, String(process.pid)); assert.equal(await foreign(dir), 'rbr_build.py')
  const p = spawnSync(process.execPath, ['-e', '']); writeFileSync(file, String(p.pid)); assert.equal(await foreign(dir), null)
})
