import assert from 'node:assert/strict'
import test from 'node:test'
import { mgly } from './weather.mjs'

const wpis = (n, s = 0) => `[${n}]\r\nSunDir=1 2 3\r\nFogRed=0.5\r\nFogGreen=.6\r\nFogBlue=0.7\r\nFogStart=${s}\r\nFogEnd=900\r\nSkyboxSaturation=0.5\r\n\r\n`
test('only complete noon weathers', () => {
  const w = mgly(wpis('99m_crisp_clear') + wpis('99n_crisp_clear', -20) + wpis('99o_n_norain_heavycloud') + '[99n_hazy_partcloud]\r\nFogRed=1\r\n')
  assert.deepEqual(Object.keys(w), ['crisp clear', 'norain heavycloud (overcast)'])
  assert.deepEqual(w['crisp clear'], { kolor: [0.5, 0.6, 0.7], od: -20, do: 900, niebo: 0.5 })
})
