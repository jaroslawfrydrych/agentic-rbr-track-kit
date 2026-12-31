import assert from 'node:assert/strict'
import { existsSync, mkdirSync, mkdtempSync, readFileSync, statSync, utimesSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import test from 'node:test'
import { surfaces, toView, normalize } from './surfaces.mjs'

const P = (row, k, n) => [0, 0, 1, 1, row, k, n]
test('sorts cells and refuses bad ones', () => {
  assert.deepEqual(normalize({ b: [P(2, 1, 'X'), P(1, 9, 'X'), P(2, 1, 'Y')], a: [] }), { b: [P(1, 9, 'X'), P(2, 1, 'Y')] })
  for (const m of [null, [], { '../x': [P(0, 0, 'X')] }, { a: [P(16, 0, 'X')] }, { a: [P(0, 0.5, 'X')] }, { a: [P(0, 0, 'x"')] }, { a: [[0, 0, 1, 1, 0, 0]] }]) assert.throws(() => normalize(m), { status: 400 })
})

test('saving: new maps, a foreign change is found, a failed script brings the file back', async () => {
  const dir = mkdtempSync(path.join(tmpdir(), 'mat-')), w = (p) => path.join(dir, p), file = w('sources/route/grip_paint.json')
  mkdirSync(w('kit')); mkdirSync(w('model')); writeFileSync(w('model/grip.json'), '{}'); const gripJs = (n) => `data({"palette": {"X": "red"}, "textures": [{"name": "a", "fallback": "X", "maps": [], "t": ${n}}]})`; writeFileSync(w('model/grip.js'), gripJs(0))
  // Stand-in for Python (node runs it, so it works on Windows too): refuses the material BAD, otherwise writes both files like rbr_grip.py.
  writeFileSync(w('kit/rbr_grip.py'), `const f = require('fs'), t = f.readFileSync('sources/route/grip_paint.json', 'utf8'); if (t.includes('BAD')) { console.error('unknown surface'); process.exit(1) } f.writeFileSync('model/grip.json', '{}'); f.writeFileSync('model/grip.js', ${JSON.stringify(gripJs(1))})`)
  const m = surfaces(dir, { python: process.execPath, scripts: w('kit') }), A = { a: [P(1, 2, 'X')] }
  await assert.rejects(m.save({ paint: { a: [P(0, 0, 'BAD')] }, before: {} }), /unknown surface/); assert.equal(existsSync(file), false)
  const o = await m.save({ paint: A, before: {} }); assert.deepEqual(o.paint, A); assert.equal(o.data.tex[0].t, 1)
  utimesSync(file, 1000, 1000)
  await m.save({ paint: A, before: A }); assert.equal(statSync(file).mtimeMs, 1e6)   // no change, no write
  await assert.rejects(m.save({ paint: { a: [P(0, 0, 'BAD')] }, before: A }), { status: 422 })
  assert.deepEqual(JSON.parse(readFileSync(file, 'utf8')), A); assert.equal(statSync(file).mtimeMs, 1e6)
  await assert.rejects(m.save({ paint: {}, before: {} }), { status: 409 })
  assert.deepEqual((await m.save({ paint: {}, before: A })).paint, {}); assert.equal(readFileSync(file, 'utf8'), '{\n}\n')
  writeFileSync(w('model/grip.json'), '{"a": [[0, 0, 1, 1]]}'); assert.equal(m.has(), false); await assert.rejects(m.save({ paint: A, before: {} }), { status: 404 })
  assert.equal(readFileSync(w('model/grip.json'), 'utf8'), '{"a": [[0, 0, 1, 1]]}'); assert.equal(readFileSync(file, 'utf8'), '{\n}\n')   // the file of another tool stays as it was
})

test('the data of rbr_grip.py becomes letters', () => {
  const g = (n) => Array.from({ length: 16 }, () => Array(16).fill(n)), newRows = g('X'); newRows[0][1] = 'Y'
  const d = toView({ palette: { X: 'red', Y: 'blue' }, textures: [{ name: 'a', fallback: 'Y', t: 1, maps: [{ box: [0, 0, 1, 1], new: newRows, normal: g('X'), worn: g('Y') }] }] })
  assert.equal(d.tex[0].reg[0][4][0], `AB${'A'.repeat(254)}`); assert.deepEqual(d.tex[0].fallback, ['B', 'B', 'B']); assert.equal(d.tex[0].reg[0][4][2], 'B'.repeat(256))
})
