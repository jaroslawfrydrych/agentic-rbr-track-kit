// Fog of the noon weathers in the exported TrackSettings*.ini. Noon only, because the light of the scene is baked. Read only.
import { readFileSync, readdirSync, statSync } from 'node:fs'
import path from 'node:path'

export function mgly(ini) {
  const wynik = {}
  for (const [, nazwa, cialo] of ini.matchAll(/^\[\d+((?:o_)?n_[^\]\r\n]+)\][^\r\n]*\r?\n([^[]*)/gim)) {
    const v = Object.fromEntries([...cialo.matchAll(/^[ \t]*(\w+)[ \t]*=[ \t]*(-?[\d.]+(?:e[-+]?\d+)?)/gim)].map((m) => [m[1], +m[2]]))
    const w = { kolor: [v.FogRed, v.FogGreen, v.FogBlue], od: v.FogStart, do: v.FogEnd, niebo: v.SkyboxSaturation }
    if ([...w.kolor, w.od, w.do, w.niebo].every(Number.isFinite)) wynik[nazwa.replace(/^(o_)?n_/i, '').replaceAll('_', ' ') + (/^o_/i.test(nazwa) ? ' (overcast)' : '')] = w
  }
  return wynik
}

export function mglyEksportu(katalog) {   // the newest export wins, trial or full
  let pliki = []
  try { pliki = readdirSync(katalog, { recursive: true }).filter((f) => /^TrackSettings\d*\.ini$/i.test(path.basename(f))).map((f) => path.join(katalog, f)) } catch (e) { if (e.code !== 'ENOENT') throw e }
  const nowy = pliki.sort((a, b) => statSync(b).mtimeMs - statSync(a).mtimeMs)[0]
  return nowy ? mgly(readFileSync(nowy, 'latin1')) : {}
}
