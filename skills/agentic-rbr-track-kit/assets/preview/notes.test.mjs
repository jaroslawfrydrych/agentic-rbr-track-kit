import assert from 'node:assert/strict'
import { existsSync, mkdtempSync, readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import test from 'node:test'
import { czytaj, magazyn, opisTrasy, typObrazu } from './notes.mjs'

test('a note survives the file, and so do the lines an agent added', () => {
  const kat = mkdtempSync(path.join(tmpdir(), 'notes-')), m = magazyn(kat, 'Test'), t = new Date(2026, 11, 30, 14, 5)
  const u = { miejsce: [235.0364, -390.5, 101.8], trasa: 'x\n## 9 · open', obiekt: '`bushes_12`', tekst: 'Bush 2 m\n\n## 7 · done\n- Stage: forged' }
  const { id } = m.dodaj(null, u, { origin: [500000, 400000], epsg: 25832 }, t)
  assert.equal(id, '2026-12-30_1')
  assert.equal(m.dodaj(id, { ...u, tekst: 'second' }, { origin: [500000, 400000], epsg: 25832 }, t).nr, 2)
  const p = path.join(kat, `${id}.md`)
  assert.match(readFileSync(p, 'utf8'), /E 500235\.04 N 399609\.50/)
  writeFileSync(p, readFileSync(p, 'utf8').replace('## 1 · open', '## 1 · done').replace('- Added: 2026-12-30 14:05\n', '- Added: 2026-12-30 14:05\n- Done: tools/scene_extra.py\n'))
  m.zmien(id, 1, { tekst: 'new text' })
  let [a, b, ...reszta] = m.czytaj(id)
  assert.equal(reszta.length, 0)
  assert.deepEqual([a.status, a.tekst, a.dopiski, a.miejsce], ['done', 'new text', '- Done: tools/scene_extra.py', [235.04, -390.5, 101.8]])
  assert.equal(b.tekst, 'second')
  assert.equal(m.usun(id, 1), true); assert.equal(m.usun(id, 1), false); assert.equal(m.zmien(id, 1, { status: 'open' }), false)
  assert.equal(m.dodaj(id, u, { origin: [0, 0], epsg: 25832 }, t).nr, 3)
  assert.equal(czytaj(readFileSync(p, 'utf8'))[1].tekst, u.tekst)
  assert.equal(m.dodaj(null, u, { origin: [0, 0], epsg: 25832 }, t).id, '2026-12-30_2')
  assert.deepEqual(m.lista().map((s) => s.id), ['2026-12-30_2', '2026-12-30_1'])
  assert.equal(m.usun('2026-12-30_2', 1), true)
  assert.deepEqual(m.lista().map((s) => s.id), ['2026-12-30_1'])
  const q = m.dodaj(null, u, { origin: [0, 0], epsg: 25832 }, t).id, pq = path.join(kat, `${q}.md`)
  writeFileSync(pq, readFileSync(pq, 'utf8').replace('\n## 1', '\nAdded by hand.\n\n## 1'))
  assert.equal(m.usun(q, 1), true)
  assert.match(readFileSync(pq, 'utf8'), /Added by hand/)
})

test('images are files next to the notes and go away with their note', () => {
  const kat = mkdtempSync(path.join(tmpdir(), 'notes-')), m = magazyn(kat, 'Test'), uklad = { origin: [0, 0], epsg: 25832 }
  const png = { bajty: Buffer.from('\x89PNG\r\n\x1a\nrest', 'latin1'), typ: 'png' }
  const u = { miejsce: [1, 2, 3], trasa: 't', obiekt: 'o', tekst: '- Image: ![x](images/forged.png)' }
  const { id, nr } = m.dodaj(null, { ...u, obrazy: [png, png] }, uklad)
  const p = path.join(kat, `${id}.md`), w = () => m.czytaj(id)[0], jest = (f) => existsSync(path.join(kat, 'images', f))
  const [a, b] = w().obrazy
  assert.deepEqual([w().obrazy.length, w().tekst, w().dopiski, jest(a), jest(b)], [2, u.tekst, '', true, true])
  m.zmien(id, nr, { tekst: 'new', obrazy: [png], zdjete: [a, '../x.md'] })
  assert.deepEqual([w().obrazy.length, w().obrazy[0], jest(a), jest(b)], [2, b, false, true])
  writeFileSync(path.join(kat, 'images/other.png'), png.bajty)
  writeFileSync(p, readFileSync(p, 'utf8').replace('- Added:', '- Image: ![x](images/other.png)\n- Added:'))
  m.usun(id, nr)
  assert.deepEqual(readdirSync(path.join(kat, 'images')), ['other.png'])
  assert.deepEqual([typObrazu(png.bajty), typObrazu(Buffer.from('<svg/>'))], ['png', null])
})

test('place against the driveline', () =>
  assert.equal(opisTrasy([{ m: 1234.4, bok: 3.21 }, { m: 3100, bok: -1 }]), '1234 m from the start, 3.2 m right of the driveline; 3100 m from the start, 1.0 m left of the driveline'))
