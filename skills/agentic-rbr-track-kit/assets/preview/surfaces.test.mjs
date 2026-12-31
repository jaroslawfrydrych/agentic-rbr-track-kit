import assert from 'node:assert/strict'
import { existsSync, mkdirSync, mkdtempSync, readFileSync, statSync, utimesSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import test from 'node:test'
import { materialy, naWidok, uporzadkuj } from './surfaces.mjs'

const P = (rz, k, n) => [0, 0, 1, 1, rz, k, n]
test('sorts cells and refuses bad ones', () => {
  assert.deepEqual(uporzadkuj({ b: [P(2, 1, 'X'), P(1, 9, 'X'), P(2, 1, 'Y')], a: [] }), { b: [P(1, 9, 'X'), P(2, 1, 'Y')] })
  for (const m of [null, [], { '../x': [P(0, 0, 'X')] }, { a: [P(16, 0, 'X')] }, { a: [P(0, 0.5, 'X')] }, { a: [P(0, 0, 'x"')] }, { a: [[0, 0, 1, 1, 0, 0]] }]) assert.throws(() => uporzadkuj(m), { kod: 400 })
})

test('saving: new maps, a foreign change is found, a failed script brings the file back', async () => {
  const kat = mkdtempSync(path.join(tmpdir(), 'mat-')), w = (p) => path.join(kat, p), plik = w('sources/route/grip_paint.json')
  mkdirSync(w('kit')); mkdirSync(w('model')); writeFileSync(w('model/grip.json'), '{}'); const dane = (n) => `data({"palette": {"X": "red"}, "textures": [{"name": "a", "fallback": "X", "maps": [], "t": ${n}}]})`; writeFileSync(w('model/grip.js'), dane(0))
  // Stand-in for Python (node runs it, so it works on Windows too): refuses the material BAD, otherwise writes both files like rbr_grip.py.
  writeFileSync(w('kit/rbr_grip.py'), `const f = require('fs'), t = f.readFileSync('sources/route/grip_paint.json', 'utf8'); if (t.includes('BAD')) { console.error('unknown surface'); process.exit(1) } f.writeFileSync('model/grip.json', t); f.writeFileSync('model/grip.js', ${JSON.stringify(dane(1))})`)
  const m = materialy(kat, { python: process.execPath, scripts: w('kit') }), A = { a: [P(1, 2, 'X')] }
  await assert.rejects(m.zapisz({ malowanie: { a: [P(0, 0, 'BAD')] }, bylo: {} }), /unknown surface/); assert.equal(existsSync(plik), false)
  const o = await m.zapisz({ malowanie: A, bylo: {} }); assert.deepEqual(o.malowanie, A); assert.equal(o.dane.tek[0].t, 1)
  utimesSync(plik, 1000, 1000)
  await m.zapisz({ malowanie: A, bylo: A }); assert.equal(statSync(plik).mtimeMs, 1e6)   // no change, no write
  await assert.rejects(m.zapisz({ malowanie: { a: [P(0, 0, 'BAD')] }, bylo: A }), { kod: 422 })
  assert.deepEqual(JSON.parse(readFileSync(plik, 'utf8')), A); assert.equal(statSync(plik).mtimeMs, 1e6)
  await assert.rejects(m.zapisz({ malowanie: {}, bylo: {} }), { kod: 409 })
  assert.deepEqual((await m.zapisz({ malowanie: {}, bylo: A })).malowanie, {}); assert.equal(readFileSync(plik, 'utf8'), '{\n}\n')
})

test('the data of rbr_grip.py becomes letters', () => {
  const g = (n) => Array.from({ length: 16 }, () => Array(16).fill(n)), new_ = g('X'); new_[0][1] = 'Y'
  const d = naWidok({ palette: { X: 'red', Y: 'blue' }, textures: [{ name: 'a', fallback: 'Y', t: 1, maps: [{ box: [0, 0, 1, 1], new: new_, normal: g('X'), worn: g('Y') }] }] })
  assert.equal(d.tek[0].reg[0][4][0], `AB${'A'.repeat(254)}`); assert.deepEqual(d.tek[0].zapas, ['B', 'B', 'B']); assert.equal(d.tek[0].reg[0][4][2], 'B'.repeat(256))
})
