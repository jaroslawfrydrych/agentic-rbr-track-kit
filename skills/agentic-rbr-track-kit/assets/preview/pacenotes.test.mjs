import assert from 'node:assert/strict'
import { mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, utimesSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import test from 'node:test'
import { BEZ_PAKIETU, EKSPORT, czytajDls, czytajIni, opis, piszIni, slownik } from './pacenotes.mjs'

const w = (t, d, f = 0) => ({ t, d, f }), GLOWA = '; made for this test\r\n\r\n', ZD = [w(21, 10), w(23, 300), w(22, 610), w(24, 710)]
const NOTY = [ZD[0], w(4, 50), w(1, 50), w(5, 200, 33), ZD[1], w(9, 400), ZD[2], ZD[3]]
function dls(l) {   // only the parts of a .dls that hold the notes
  const b = Buffer.alloc(200 + 12 * l.length); b.writeUInt32LE(32, 16); b.writeUInt32LE(l.length, 32 + 36); b.writeUInt32LE(200, 32 + 68)
  l.forEach((x, i) => { b.writeUInt32LE(x.t, 200 + 12 * i); b.writeUInt32LE(x.f, 204 + 12 * i); b.writeFloatLE(x.d, 208 + 12 * i) }); return b
}
function projekt(co) {
  const kat = mkdtempSync(path.join(tmpdir(), 'pacenotes-')), p = (x) => path.join(kat, x), daj = (x, t, s) => { mkdirSync(path.dirname(p(x)), { recursive: true }); writeFileSync(p(x), t); if (s) utimesSync(p(x), s, s) }
  try { co({ kat, p, daj, o: opis(kat, 'My: Stage') }) } finally { rmSync(kat, { recursive: true }) }
}
const potem = (s) => new Date(2099, 0, 2, 3, 4, s)

test('ini and .dls: an unchanged file is written byte for byte, a cut one is refused', () => {
  const t = piszIni(GLOWA, NOTY); assert.ok(t.includes('count = 8\r\n\r\n[P0]\r\ntype = 21\r\ndistance = 10.00\r\nflag = 0\r\n\r\n[P1]'))
  const { glowa, wpisy } = czytajIni(t); assert.deepEqual(wpisy, NOTY); assert.equal(piszIni(glowa, wpisy), t)
  assert.throws(() => czytajIni(t.slice(0, -30)), /count = 8/); assert.deepEqual(czytajDls(dls(NOTY)), NOTY)
})

test('first notes come from the export, then from the newest file', () => projekt(({ o, p, daj }) => {
  assert.equal(o.wersja(), null); assert.throws(() => o.czytaj(), /No pacenotes yet/)
  daj('model/export/trial/x/track-9999_O.dls', dls(ZD), 1000)
  const a = o.czytaj(); assert.equal(a.plik, EKSPORT); assert.equal(a.doZapisu, true); assert.deepEqual(a.wpisy, ZD)
  const b = o.zapisz({ baza: EKSPORT, wpisy: [...a.wpisy, w(4, 50)] }, potem(1)); assert.equal(b.plik, 'My Stage 20990102_030401.ini'); assert.equal(b.doZapisu, false); assert.deepEqual(b.wpisy, [ZD[0], w(4, 50), ...ZD.slice(1)])
  assert.ok(readFileSync(p(`pacenotes/${b.plik}`), 'utf8').startsWith('; Pacenotes of My Stage'))
}))

test('saving makes a new file and guards events, numbers, modifiers and versions', () => projekt(({ o, p, daj }) => {
  daj('pacenotes/a.ini', piszIni(GLOWA, NOTY), 1000)
  const zla = (l, r) => assert.throws(() => o.zapisz({ baza: 'a.ini', wpisy: l }, potem(1)), r), x = o.czytaj().wpisy
  zla(x.filter((y) => y.t !== 22), /finish/); zla([...x, w(99999, 60)], /Invalid/); zla([...x, w(4, 9000)], /outside/); zla([...x, w(4, 60, 7)], /modifiers/); zla([...x, null], /Invalid/)
  assert.equal(readdirSync(p('pacenotes')).length, 1)
  const r = o.zapisz({ baza: 'a.ini', wpisy: [...x, w(3, 50)] }, potem(1)); assert.deepEqual(r.wpisy.filter((y) => y.d === 50), [w(4, 50), w(1, 50), w(3, 50)])
  assert.throws(() => o.zapisz({ baza: 'a.ini', wpisy: x }, potem(2)), /newer/); assert.throws(() => o.zapisz({ baza: r.plik, wpisy: x }, potem(1)), /moment ago/)
  assert.equal(readFileSync(p('pacenotes/a.ini'), 'utf8'), piszIni(GLOWA, NOTY))
}))

test('after a change of the line, and for older files, the calls are fitted between start and finish', () => projekt(({ o, daj }) => {
  daj('pacenotes/a.ini', piszIni(GLOWA, NOTY), 1000); daj('model/export/x/track-1_O.dls', dls([w(21, 11), w(23, 301), w(22, 609), w(24, 900)]), 2000)
  assert.equal(o.czytaj().doZapisu, false)   // within 3 m
  const v = o.wersja(), zd = [w(21, 20), w(23, 600), w(22, 1220), w(24, 1300)]; daj('model/export/x/track-1_O.dls', dls(zd), 3000); assert.notEqual(o.wersja(), v)
  const a = o.czytaj(); assert.equal(a.doZapisu, true); assert.deepEqual(a.wpisy.map((y) => y.d), [20, 100, 100, 400, 600, 800, 1220, 1300])
  const b = o.zapisz({ baza: 'a.ini', wpisy: a.wpisy }, potem(1)); assert.equal(b.doZapisu, false); assert.deepEqual(o.czytaj('a.ini').wpisy, b.wpisy); assert.throws(() => o.czytaj('../stage.json'), /No such/)
}))

test('codriver packs: names from the pack, a broken pack is skipped, built-in calls are always there', () => projekt(({ o, p, daj }) => {
  assert.deepEqual(Object.keys(o.slowniki()), [BEZ_PAKIETU]); const s = new Map(slownik(null).map((x) => [x.id, x.nazwa])); assert.deepEqual([0, 1, 4, 11, 21, 24, 32, 4083].map((i) => s.get(i)), ['Hairpin left', '90 left', 'Fast left', 'Hairpin right', 'Start', 'End of stage', 'Caution', 'Into'])
  const k = 'pacenotes/codrivers/Pack/'
  daj(`${k}config/packages/Descriptive.ini`, '[CATEGORY::CORNERS]\nfile = corners\\corners.ini\n'); daj(`${k}config/packages/corners/corners.ini`, '[PACENOTE::FASTLEFT]\nid = 4 ; five\n[PACENOTE::LONG]\n[PACENOTE::ODD]\nid = 171\n')
  daj(`${k}language/packages/strings.ini`, 'CORNERS = Bends\nODD = Odd\nFASTLEFT = general\n'); daj(`${k}language/packages/corners/strings.ini`, 'FASTLEFT = 5 left\n'); mkdirSync(p('pacenotes/codrivers/Empty'))
  const bl = console.error; console.error = () => {}; const d = o.slowniki(); console.error = bl
  assert.deepEqual(Object.keys(d), ['Pack', BEZ_PAKIETU]); const n = (id) => d.Pack.find((x) => x.id === id); assert.deepEqual(n(4), { id: 4, nazwa: '5 left', kat: 'Bends' }); assert.equal(n(171).nazwa, 'Odd'); assert.equal(n(1).nazwa, '90 left')
}))
