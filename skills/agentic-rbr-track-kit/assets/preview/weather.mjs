// Fog of the noon weathers in the exported TrackSettings*.ini. Noon only, because the light of the scene is baked. Read only.
import { readFileSync, readdirSync, statSync } from 'node:fs'
import path from 'node:path'

export function fogs(ini) {
  const result = {}
  for (const [, name, body] of ini.matchAll(/^\[\d+((?:o_)?n_[^\]\r\n]+)\][^\r\n]*\r?\n([^[]*)/gim)) {
    const v = Object.fromEntries([...body.matchAll(/^[ \t]*(\w+)[ \t]*=[ \t]*(-?[\d.]+(?:e[-+]?\d+)?)/gim)].map((m) => [m[1], +m[2]]))
    const w = { color: [v.FogRed, v.FogGreen, v.FogBlue], near: v.FogStart, far: v.FogEnd, sky: v.SkyboxSaturation }
    if ([...w.color, w.near, w.far, w.sky].every(Number.isFinite)) result[name.replace(/^(o_)?n_/i, '').replaceAll('_', ' ') + (/^o_/i.test(name) ? ' (overcast)' : '')] = w
  }
  return result
}

export function exportFogs(folder) {   // the newest export wins, trial or full
  let files = []
  try { files = readdirSync(folder, { recursive: true }).filter((f) => /^TrackSettings\d*\.ini$/i.test(path.basename(f))).map((f) => path.join(folder, f)) } catch (e) { if (e.code !== 'ENOENT') throw e }
  const newest = files.sort((a, b) => statSync(b).mtimeMs - statSync(a).mtimeMs)[0]
  return newest ? fogs(readFileSync(newest, 'latin1')) : {}
}
