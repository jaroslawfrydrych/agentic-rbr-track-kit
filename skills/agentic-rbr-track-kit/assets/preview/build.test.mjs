// node --test. Runs the real scripts/rbr_build.py of the kit with small steps; needs python3 (PYTHON=path for another one).
import { spawnSync } from 'node:child_process'
import assert from 'node:assert/strict'
import { existsSync, mkdirSync, mkdtempSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'
import { budowa, obca, polecenie } from './build.mjs'

const KIT = { python: process.env.PYTHON ?? 'python3', scripts: process.env.KIT_SCRIPTS ?? path.join(path.dirname(fileURLToPath(import.meta.url)), '../../scripts') }
const czekaj = async (f) => { for (let i = 0; i < 200; i++) { const w = await f(); if (w) return w; await new Promise((r) => setTimeout(r, 50)) } assert.fail('time is up') }

test('recognises real build commands only', () => {
  assert.equal(polecenie('python3 /a b/scripts/rbr_mesh.py'), 'rbr_mesh.py')
  assert.equal(polecenie('/a b/.venv/bin/python /a b/scripts/rbr_build.py full'), 'rbr_build.py')
  assert.equal(polecenie('/Applications/Blender.app/Contents/MacOS/Blender -b --python-exit-code 1 --python /k/rbr_scene.py'), 'rbr_scene.py')
  for (const c of ['/bin/zsh -c python3 rbr_mesh.py', 'less scripts/rbr_mesh.py', 'python3 /k/rbr_preview.py . --open', 'python3 /k/rbr_check_mesh.py', 'python3 /k/rbr_grip.py --watch', '/x/Blender -b k.blend -P /p/tools/preview/export.py']) assert.equal(polecenie(c), null, c)
})

function projekt(zadania) {
  const kat = mkdtempSync(path.join(tmpdir(), 'bu ild-')), w = (p) => path.join(kat, p)   // a space in the path
  mkdirSync(w('tools')); mkdirSync(w('model/export'), { recursive: true })
  writeFileSync(w('stage.json'), JSON.stringify({ name: 'T', epsg: 2180, origin: [1, 2], bounds: [-10, -10, 10, 10] }))
  for (const v of ['0.9.0', '0.18.0']) writeFileSync(w(`model/export/T_v${v}.zip`), '')
  if (zadania) writeFileSync(w('tools/build.json'), JSON.stringify(zadania))
  return { kat, w, skrypt: (n, t) => writeFileSync(w(`tools/${n}.py`), t) }
}

test('one at a time, stops the whole group, respects a build outside', async () => {
  const { kat, w, skrypt } = projekt({ full: { label: 'All', group: 'scene', changes_scene: true, steps: ['python tools/slow.py'] }, bad: { steps: ['python tools/check_a.py', 'python tools/bad.py', 'python tools/zip.py x'] }, checks: { steps: ['python tools/check_a.py', 'python tools/zip.py x'] }, zip: { steps: ['python tools/zip.py {version}'] } })
  skrypt('check_a', 'raise SystemExit("two walls")'); skrypt('bad', 'raise SystemExit("no luck")'); skrypt('zip', 'import sys; print("version", sys.argv[1])')
  skrypt('slow', `import subprocess,sys\nprint("started",flush=True)\nsubprocess.run([sys.executable,"-c","import time;time.sleep(2);open(${JSON.stringify(w('survived').replaceAll('\\', '/')).replaceAll('"', "'")},'w')"])`)
  let kto = 'rbr_mesh.py'; const b = budowa(kat, KIT, {}, async () => kto), koniec = (id) => czekaj(async () => { const s = await b.stan(); return !s.teraz && s.ostatnie?.id === id && s.ostatnie })
  const s0 = await b.stan(); assert.deepEqual(s0.zadania.map((z) => [z.id, z.nazwa, z.grupa, z.zmienia, z.wersja]), [['full', 'All', 'scene', true, false], ['bad', 'bad', 'game', false, false], ['checks', 'checks', 'game', false, false], ['zip', 'zip', 'game', false, true]])
  assert.equal(s0.obca, 'rbr_mesh.py'); assert.equal(s0.paczka, '0.18.0')
  await assert.rejects(b.uruchom('bad'), { kod: 409 }); assert.equal(existsSync(w('model/build_logs')), false); kto = null
  await assert.rejects(b.uruchom('nothing'), { kod: 404 }); await assert.rejects(b.uruchom('../x'), { kod: 404 })
  for (const v of [undefined, '1', '01.0.0', '1.0.0; rm', ['1.0.0']]) await assert.rejects(b.uruchom('zip', v), { kod: 400 })
  await assert.rejects(b.uruchom('zip', '0.18.0'), { kod: 409 })
  const [p, d] = await Promise.allSettled([b.uruchom('bad'), b.uruchom('bad')]); assert.equal(p.status, 'fulfilled'); assert.equal(d.reason.kod, 409)
  let z = await koniec('bad'); assert.equal(z.wynik, 'blad'); assert.deepEqual(z.uwagi, ['bad: no luck', 'check_a: two walls'])
  await b.uruchom('checks'); z = await koniec('checks'); assert.equal(z.wynik, 'testy'); assert.deepEqual(z.uwagi, ['check_a: two walls'])
  await b.uruchom('full'); assert.deepEqual(b.trwa(), { id: 'full', zmienia: true }); await czekaj(async () => (await b.stan()).teraz.krok.includes('started')); await assert.rejects(b.uruchom('bad'), { kod: 409 })
  b.zatrzymaj(); await czekaj(() => !b.trwa()); assert.equal((await b.stan()).ostatnie.wynik, 'stop'); assert.throws(() => b.zatrzymaj(), { kod: 409 })
  await new Promise((r) => setTimeout(r, 2200)); assert.equal(existsSync(w('survived')), false)
  await b.uruchom('zip', '0.19.0'); z = await koniec('zip'); assert.equal(z.wynik, 'ok'); assert.match(z.log, /1\/1 zip: 0/)
})

test('says why there is nothing to build', async () => {
  const bez = projekt(), zly = projekt({ x: {} })
  assert.match((await budowa(bez.kat, KIT, {}, async () => null).stan()).brak, /--init/)
  assert.match((await budowa(zly.kat, KIT, {}, async () => null).stan()).brak, /is wrong/)
  assert.match((await budowa(zly.kat, null, {}, async () => null).stan()).brak, /rbr_preview\.py/)
})

test('sees a build in this project, not in another one', { skip: process.platform === 'win32' }, async () => {
  const a = projekt({ full: { steps: ['python tools/slow.py'] } }), c = projekt(); a.skrypt('slow', 'import time; time.sleep(30)')
  const b = budowa(a.kat, KIT, {}, async () => null); await b.uruchom('full')
  try { await czekaj(async () => (await obca(a.kat)) === 'rbr_build.py'); assert.equal(await obca(c.kat), null) } finally { b.zatrzymaj() }
})

test('Windows: sees the process number left by rbr_build.py, ignores a dead one', { skip: process.platform !== 'win32' }, async () => {
  const kat = mkdtempSync(path.join(tmpdir(), 'pid-')), plik = path.join(kat, 'model/build_logs/running.pid'); mkdirSync(path.dirname(plik), { recursive: true })
  assert.equal(await obca(kat), null); writeFileSync(plik, String(process.pid)); assert.equal(await obca(kat), 'rbr_build.py')
  const p = spawnSync(process.execPath, ['-e', '']); writeFileSync(plik, String(p.pid)); assert.equal(await obca(kat), null)
})
