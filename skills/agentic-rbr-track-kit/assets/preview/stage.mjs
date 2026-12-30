// Where things are in a stage project made with this kit. The project is recognised by its stage.json.
import { existsSync, readFileSync } from 'node:fs'
import path from 'node:path'

export function trasa(projekt) {
  const p = (x) => path.join(projekt, x)
  if (!existsSync(p('stage.json'))) throw new Error(`No stage.json in ${projekt}: run rbr_init.py first, or point PROJEKT at a stage project`)
  const s = JSON.parse(readFileSync(p('stage.json'), 'utf8'))
  if (typeof s.name !== 'string' || !Array.isArray(s.origin) || s.origin.length !== 2 || !s.origin.every(Number.isFinite) || !Number.isInteger(s.epsg)) throw new Error('stage.json: name, origin [E, N] and epsg must be filled in')
  const id = s.name.normalize('NFD').replace(/[^\w]+/g, '_').toLowerCase().replace(/^_+|_+$/g, '') || 'stage'
  return { id, nazwa: s.name, origin: s.origin, epsg: s.epsg, scena: p('model/stage.blend'), tekstury: p('model/textures'), linia: p('model/line.npz'), eksport: p('model/export') }
}
