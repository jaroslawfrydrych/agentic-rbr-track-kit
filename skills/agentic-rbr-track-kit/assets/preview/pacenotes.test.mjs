import assert from 'node:assert/strict'
import { mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, utimesSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import test from 'node:test'
import { NO_PACK, EXPORT, parseDls, parseIni, pacenotes, formatIni, loadDictionary } from './pacenotes.mjs'

const w = (t, d, f = 0) => ({ t, d, f }), HEAD = '; made for this test\r\n\r\n', EVENT_NOTES = [w(21, 10), w(23, 300), w(22, 610), w(24, 710)]
const NOTES = [EVENT_NOTES[0], w(4, 50), w(1, 50), w(5, 200, 33), EVENT_NOTES[1], w(9, 400), EVENT_NOTES[2], EVENT_NOTES[3]]
function dls(l) {   // only the parts of a .dls that hold the notes
  const b = Buffer.alloc(200 + 12 * l.length); b.writeUInt32LE(32, 16); b.writeUInt32LE(l.length, 32 + 36); b.writeUInt32LE(200, 32 + 68)
  l.forEach((x, i) => { b.writeUInt32LE(x.t, 200 + 12 * i); b.writeUInt32LE(x.f, 204 + 12 * i); b.writeFloatLE(x.d, 208 + 12 * i) }); return b
}
function withProject(run) {
  const dir = mkdtempSync(path.join(tmpdir(), 'pacenotes-')), p = (x) => path.join(dir, x), put = (x, t, s) => { mkdirSync(path.dirname(p(x)), { recursive: true }); writeFileSync(p(x), t); if (s) utimesSync(p(x), s, s) }
  try { run({ dir, p, put, o: pacenotes(dir, 'My: Stage') }) } finally { rmSync(dir, { recursive: true }) }
}
const later = (s) => new Date(2099, 0, 2, 3, 4, s)

test('ini and .dls: an unchanged file is written byte for byte, a cut one is refused', () => {
  const t = formatIni(HEAD, NOTES); assert.ok(t.includes('count = 8\r\n\r\n[P0]\r\ntype = 21\r\ndistance = 10.00\r\nflag = 0\r\n\r\n[P1]'))
  const { head, entries } = parseIni(t); assert.deepEqual(entries, NOTES); assert.equal(formatIni(head, entries), t)
  assert.throws(() => parseIni(t.slice(0, -30)), /count = 8/); assert.deepEqual(parseDls(dls(NOTES)), NOTES)
})

test('first notes come from the export, then from the newest file', () => withProject(({ o, p, put }) => {
  assert.equal(o.version(), null); assert.throws(() => o.read(), /No pacenotes yet/)
  put('model/export/trial/x/track-9999_N.dls', dls(EVENT_NOTES), 1000)
  const a = o.read(); assert.equal(a.file, EXPORT); assert.equal(a.needsSave, true); assert.deepEqual(a.entries, EVENT_NOTES)
  const b = o.save({ base: EXPORT, entries: [...a.entries, w(4, 50)] }, later(1)); assert.equal(b.file, 'My Stage 20990102_030401.ini'); assert.equal(b.needsSave, false); assert.deepEqual(b.entries, [EVENT_NOTES[0], w(4, 50), ...EVENT_NOTES.slice(1)])
  assert.ok(readFileSync(p(`pacenotes/${b.file}`), 'utf8').startsWith('; Pacenotes of My Stage'))
}))

test('saving makes a new file and guards events, numbers, modifiers and versions', () => withProject(({ o, p, put }) => {
  put('pacenotes/a.ini', formatIni(HEAD, NOTES), 1000)
  const refuses = (l, r) => assert.throws(() => o.save({ base: 'a.ini', entries: l }, later(1)), r), x = o.read().entries
  refuses(x.filter((y) => y.t !== 22), /finish/); refuses([...x, w(99999, 60)], /Invalid/); refuses([...x, w(4, 9000)], /outside/); refuses([...x, w(4, 60, 7)], /modifiers/); refuses([...x, null], /Invalid/)
  assert.equal(readdirSync(p('pacenotes')).length, 1)
  const r = o.save({ base: 'a.ini', entries: [...x, w(3, 50)] }, later(1)); assert.deepEqual(r.entries.filter((y) => y.d === 50), [w(4, 50), w(1, 50), w(3, 50)])
  assert.throws(() => o.save({ base: 'a.ini', entries: x }, later(2)), /newer/); assert.throws(() => o.save({ base: r.file, entries: x }, later(1)), /moment ago/)
  assert.equal(readFileSync(p('pacenotes/a.ini'), 'utf8'), formatIni(HEAD, NOTES))
}))

test('after a change of the line, and for older files, the calls are fitted between start and finish', () => withProject(({ o, put }) => {
  put('pacenotes/a.ini', formatIni(HEAD, NOTES), 1000); put('model/export/x/track-1_O.dls', dls([w(21, 11), w(23, 301), w(22, 609), w(24, 900)]), 2000)
  assert.equal(o.read().needsSave, false)   // within 3 m
  const v = o.version(), events = [w(21, 20), w(23, 600), w(22, 1220), w(24, 1300)]; put('model/export/x/track-1_O.dls', dls(events), 3000); assert.notEqual(o.version(), v)
  const a = o.read(); assert.equal(a.needsSave, true); assert.deepEqual(a.entries.map((y) => y.d), [20, 100, 100, 400, 600, 800, 1220, 1300])
  const b = o.save({ base: 'a.ini', entries: a.entries }, later(1)); assert.equal(b.needsSave, false); assert.deepEqual(o.read('a.ini').entries, b.entries); assert.throws(() => o.read('../stage.json'), /No such/)
}))

test('codriver packs: names from the pack, a broken pack is skipped, built-in calls are always there', () => withProject(({ o, p, put }) => {
  assert.deepEqual(Object.keys(o.dictionaries()), [NO_PACK]); const s = new Map(loadDictionary(null).map((x) => [x.id, x.name])); assert.deepEqual([0, 1, 4, 11, 21, 24, 32, 4083].map((i) => s.get(i)), ['Hairpin left', '90 left', 'Fast left', 'Hairpin right', 'Start', 'End of stage', 'Caution', 'Into'])
  const k = 'pacenotes/codrivers/Pack/'
  put(`${k}config/packages/Descriptive.ini`, '[CATEGORY::CORNERS]\nfile = corners\\corners.ini\n'); put(`${k}config/packages/corners/corners.ini`, '[PACENOTE::FASTLEFT]\nid = 4 ; five\n[PACENOTE::LONG]\n[PACENOTE::ODD]\nid = 171\n')
  put(`${k}language/packages/strings.ini`, 'CORNERS = Bends\nODD = Odd\nFASTLEFT = general\n'); put(`${k}language/packages/corners/strings.ini`, 'FASTLEFT = 5 left\n'); mkdirSync(p('pacenotes/codrivers/Empty'))
  const bl = console.error; console.error = () => {}; const d = o.dictionaries(); console.error = bl
  assert.deepEqual(Object.keys(d), ['Pack', NO_PACK]); const n = (id) => d.Pack.find((x) => x.id === id); assert.deepEqual(n(4), { id: 4, name: '5 left', category: 'Bends' }); assert.equal(n(171).name, 'Odd'); assert.equal(n(1).name, '90 left')
}))
