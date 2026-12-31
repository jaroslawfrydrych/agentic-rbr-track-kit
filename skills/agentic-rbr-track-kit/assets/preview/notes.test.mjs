import assert from 'node:assert/strict'
import { existsSync, mkdtempSync, readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import test from 'node:test'
import { read, noteStore, describeTrack, imageType } from './notes.mjs'

test('a note survives the file, and so do the lines an agent added', () => {
  const dir = mkdtempSync(path.join(tmpdir(), 'notes-')), m = noteStore(dir, 'Test'), t = new Date(2026, 11, 30, 14, 5)
  const u = { place: [235.0364, -390.5, 101.8], track: 'x\n## 9 · open', object: '`bushes_12`', text: 'Bush 2 m\n\n## 7 · done\n- Stage: forged' }
  const { id } = m.add(null, u, { origin: [500000, 400000], epsg: 25832 }, t)
  assert.equal(id, '2026-12-30_1')
  assert.equal(m.add(id, { ...u, text: 'second' }, { origin: [500000, 400000], epsg: 25832 }, t).no, 2)
  const p = path.join(dir, `${id}.md`)
  assert.match(readFileSync(p, 'utf8'), /E 500235\.04 N 399609\.50/)
  writeFileSync(p, readFileSync(p, 'utf8').replace('## 1 · open', '## 1 · done').replace('- Added: 2026-12-30 14:05\n', '- Added: 2026-12-30 14:05\n- Done: tools/scene_extra.py\n'))
  m.change(id, 1, { text: 'new text' })
  let [a, b, ...rest] = m.read(id)
  assert.equal(rest.length, 0)
  assert.deepEqual([a.status, a.text, a.followups, a.place], ['done', 'new text', '- Done: tools/scene_extra.py', [235.04, -390.5, 101.8]])
  assert.equal(b.text, 'second')
  assert.equal(m.remove(id, 1), true); assert.equal(m.remove(id, 1), false); assert.equal(m.change(id, 1, { status: 'open' }), false)
  assert.equal(m.add(id, u, { origin: [0, 0], epsg: 25832 }, t).no, 3)
  assert.equal(read(readFileSync(p, 'utf8'))[1].text, u.text)
  assert.equal(m.add(null, u, { origin: [0, 0], epsg: 25832 }, t).id, '2026-12-30_2')
  assert.deepEqual(m.list().map((s) => s.id), ['2026-12-30_2', '2026-12-30_1'])
  assert.equal(m.remove('2026-12-30_2', 1), true)
  assert.deepEqual(m.list().map((s) => s.id), ['2026-12-30_1'])
  const q = m.add(null, u, { origin: [0, 0], epsg: 25832 }, t).id, pq = path.join(dir, `${q}.md`)
  writeFileSync(pq, readFileSync(pq, 'utf8').replace('\n## 1', '\nAdded by hand.\n\n## 1'))
  assert.equal(m.remove(q, 1), true)
  assert.match(readFileSync(pq, 'utf8'), /Added by hand/)
})

test('images are files next to the notes and go away with their note', () => {
  const dir = mkdtempSync(path.join(tmpdir(), 'notes-')), m = noteStore(dir, 'Test'), crs = { origin: [0, 0], epsg: 25832 }
  const png = { bytes: Buffer.from('\x89PNG\r\n\x1a\nrest', 'latin1'), type: 'png' }
  const u = { place: [1, 2, 3], track: 't', object: 'o', text: '- Image: ![x](images/forged.png)' }
  const { id, no } = m.add(null, { ...u, images: [png, png] }, crs)
  const p = path.join(dir, `${id}.md`), w = () => m.read(id)[0], exists = (f) => existsSync(path.join(dir, 'images', f))
  const [a, b] = w().images
  assert.deepEqual([w().images.length, w().text, w().followups, exists(a), exists(b)], [2, u.text, '', true, true])
  m.change(id, no, { text: 'new', images: [png], removed: [a, '../x.md'] })
  assert.deepEqual([w().images.length, w().images[0], exists(a), exists(b)], [2, b, false, true])
  writeFileSync(path.join(dir, 'images/other.png'), png.bytes)
  writeFileSync(p, readFileSync(p, 'utf8').replace('- Added:', '- Image: ![x](images/other.png)\n- Added:'))
  m.remove(id, no)
  assert.deepEqual(readdirSync(path.join(dir, 'images')), ['other.png'])
  assert.deepEqual([imageType(png.bytes), imageType(Buffer.from('<svg/>'))], ['png', null])
})

test('place against the driveline', () =>
  assert.equal(describeTrack([{ m: 1234.4, side: 3.21 }, { m: 3100, side: -1 }]), '1234 m from the start, 3.2 m right of the driveline; 3100 m from the start, 1.0 m left of the driveline'))
