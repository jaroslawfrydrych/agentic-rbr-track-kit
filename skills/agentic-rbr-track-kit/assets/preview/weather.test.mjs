import assert from 'node:assert/strict'
import test from 'node:test'
import { fogs } from './weather.mjs'

const entry = (n, s = 0) => `[${n}]\r\nSunDir=1 2 3\r\nFogRed=0.5\r\nFogGreen=.6\r\nFogBlue=0.7\r\nFogStart=${s}\r\nFogEnd=900\r\nSkyboxSaturation=0.5\r\n\r\n`
test('only complete noon weathers', () => {
  const w = fogs(entry('99m_crisp_clear') + entry('99n_crisp_clear', -20) + entry('99o_n_norain_heavycloud') + '[99n_hazy_partcloud]\r\nFogRed=1\r\n')
  assert.deepEqual(Object.keys(w), ['crisp clear', 'norain heavycloud (overcast)'])
  assert.deepEqual(w['crisp clear'], { color: [0.5, 0.6, 0.7], near: -20, far: 900, sky: 0.5 })
})
