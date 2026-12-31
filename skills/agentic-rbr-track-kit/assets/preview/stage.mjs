// Where things are in a stage project made with this kit. The project is recognised by its stage.json.
import { existsSync, readFileSync } from 'node:fs'
import path from 'node:path'

const LAYERS = ['terrain', 'lines', 'tapes', 'surroundings', 'buildings', 'spectators', 'props', 'plants', 'backdrop', 'col_zones']

// Optional "preview": {"objects": {"tree_*": "plants"}, "collections": {"houses": "buildings"}}: layers for a scene with its own names. Objects win, first match counts.
function layers(raw = {}) {
  const out = { objects: raw.objects ?? {}, collections: raw.collections ?? {} }
  for (const [k, m] of Object.entries(out)) for (const [name, layer] of Object.entries(m)) if (!LAYERS.includes(layer)) throw new Error(`stage.json, preview.${k}, ${name}: no layer "${layer}" (use ${LAYERS.join(', ')})`)
  return out
}

export function stage(project) {
  const p = (x) => path.join(project, x)
  if (!existsSync(p('stage.json'))) throw new Error(`No stage.json in ${project}: run rbr_init.py first, or point PROJECT at a stage project`)
  const s = JSON.parse(readFileSync(p('stage.json'), 'utf8'))
  if (typeof s.name !== 'string' || !Array.isArray(s.origin) || s.origin.length !== 2 || !s.origin.every(Number.isFinite) || !Number.isInteger(s.epsg)) throw new Error('stage.json: name, origin [E, N] and epsg must be filled in')
  const id = s.name.normalize('NFD').replace(/[^\w]+/g, '_').toLowerCase().replace(/^_+|_+$/g, '') || 'stage'
  return { id, name: s.name, origin: s.origin, epsg: s.epsg, scene: p('model/stage.blend'), textures: p('model/textures'), driveline: p('model/line.npz'), exportDir: p('model/export'), layers: layers(s.preview) }
}
