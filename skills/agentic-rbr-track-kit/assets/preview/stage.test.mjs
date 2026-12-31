import assert from 'node:assert/strict'
import { mkdtempSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import test from 'node:test'
import { stage } from './stage.mjs'

const make = (extra) => { const d = mkdtempSync(path.join(tmpdir(), 'stage-')); writeFileSync(path.join(d, 'stage.json'), JSON.stringify({ name: 'My Stage', origin: [1, 2], epsg: 2180, ...extra })); return stage(d) }

test('layers of the preview: optional, own names, wrong layer refused', () => {
  assert.deepEqual(make({}).layers, { objects: {}, collections: {} })
  assert.deepEqual(make({ preview: { objects: { 'tree_*': 'plants' } } }).layers, { objects: { 'tree_*': 'plants' }, collections: {} })
  assert.throws(() => make({ preview: { collections: { houses: 'house' } } }), /preview\.collections, houses: no layer "house"/)
})
