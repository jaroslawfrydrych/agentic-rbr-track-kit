// Loads the data written by export.py and builds the three.js scene. Axes as in Blender: X, Y, Z up, metres.
import * as THREE from 'three'
THREE.Object3D.DEFAULT_UP.set(0, 0, 1)

export const LAYERS = [
  ['Stage', [['driveline', 'Driveline', '#e8622c'], ['pacenotes', 'Pacenotes', '#212a3a'], ['props', 'Tyres, signs, equipment'], ['tapes', 'Tapes'], ['spectators', 'Spectators'], ['cameras', 'Replay cameras', '#6ff3ff']]],
  ['Surroundings', [['terrain', 'Terrain and surfaces'], ['lines', 'Painted lines'], ['buildings', 'Buildings'], ['plants', 'Trees and bushes'], ['surroundings', 'Fences, lamps, stairs'], ['backdrop', 'Distant background']]],
  ['Collisions', [['col_static', 'Hard: walls, posts, fences', '#d8352a'], ['col_movable', 'Movable: tyres, signs', '#e79a12'], ['col_soft', 'Soft: bushes, people', '#2f9e5b'], ['col_zones', 'Shortcut zones', '#0f9fb5'], ['col_invisible', 'Invisible surface', '#2f6fe0'], ['brake_wall', 'Brake wall', '#b02a8f']]],
  ['Performance', [['clipping', 'Clipping walls', '#7a3fd0']]],
]
export const NAMES = Object.fromEntries(LAYERS.flatMap(([, w]) => w.map(([id, n]) => [id, n])))
const COLORS = Object.fromEntries(LAYERS.flatMap(([, w]) => w.map(([id, , k]) => [id, k])))

// Fog as in RBR: linear from FogStart to FogEnd, shared by all materials. Off = starts behind the horizon.
const FOG = { fogColor: { value: new THREE.Color() }, fogRange: { value: new THREE.Vector2(1e9, 2e9) } }
const FOG_GLSL = 'uniform vec3 fogColor; uniform vec2 fogRange; varying vec3 vO; vec3 fog(vec3 c) { return mix(fogColor, c, clamp((fogRange.y - length(vO)) / (fogRange.y - fogRange.x), 0., 1.)); } '
const VS = `attribute vec2 uv2; attribute vec4 tint; varying vec2 vUv, vUv2; varying vec4 vK; varying vec3 vO;
void main() { vO = position - cameraPosition; vUv = uv; vUv2 = uv2; vK = tint; gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.); }`
// Colours are computed directly, as in the game: texture times vertex colour (it holds the baked light); its alpha mixes texture 1 with texture 2.
const FS = `${FOG_GLSL}uniform sampler2D t1, t2; varying vec2 vUv, vUv2; varying vec4 vK;
void main() { vec4 a = texture2D(t1, vUv); float al = 1.;
#ifdef TWO
vec4 b = texture2D(t2, vUv2); a.rgb = mix(a.rgb, b.rgb, vK.a * b.a);
#endif
#ifdef ALPHA
al = a.a * vK.a; al = clamp((al - .35) / max(fwidth(al), 1e-4) + .5, 0., 1.); if (al < .02) discard;
#endif
a.rgb = fog(a.rgb * vK.rgb);
#ifdef HIGHLIGHT
a.rgb = mix(a.rgb, vec3(1., .82, .1), .65);
#endif
gl_FragColor = vec4(a.rgb, al); }`
const VS_SOLID = 'varying vec3 vP, vO; void main() { vP = position; vO = position - cameraPosition; gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.); }'
const FS_SOLID = FOG_GLSL + 'uniform vec3 rawColor; uniform float opacity; varying vec3 vP; void main() { vec3 n = normalize(cross(dFdx(vP), dFdy(vP))); gl_FragColor = vec4(fog(rawColor * (.62 + .38 * abs(dot(n, normalize(vec3(.4, .25, .88)))))), opacity); }'
export const rawColor = (hex) => new THREE.Color().setHex(parseInt(hex.slice(1), 16), THREE.LinearSRGBColorSpace)   // no conversion: the shader writes final sRGB
const solid = (hex, opacity) => new THREE.ShaderMaterial({ vertexShader: VS_SOLID, fragmentShader: FS_SOLID, uniforms: { ...FOG, rawColor: { value: rawColor(hex) }, opacity: { value: opacity } }, side: THREE.DoubleSide, transparent: opacity < 1, depthWrite: opacity === 1 })

async function download(url, progress) {
  const r = await fetch(url)
  if (!r.ok) throw new Error(`${url}: ${r.status}`)
  const count = +r.headers.get('content-length'), buf = new Uint8Array(count); let n = 0
  for (const c = r.body.getReader(); ;) { const { done, value } = await c.read(); if (done) break; buf.set(value, n); n += value.length; progress(n / count) }
  return buf.buffer
}

export async function load(anisotropy, progress, redraw) {
  const [data, geo] = await Promise.all([fetch('/data/scene.json').then((r) => r.json()), download('/data/geo.bin', progress)])
  const scene = new THREE.Scene(), loader = new THREE.TextureLoader(), textures = {}, meshes = {}, ranges = new Map(), boxes = new Map()
  const texture = (n) => textures[n] ??= (() => {
    const t = loader.load(`/data/textures/${encodeURIComponent(n)}.png`, redraw)
    t.wrapS = THREE.RepeatWrapping; t.wrapT = data.textures[n].clamp ? THREE.ClampToEdgeWrapping : THREE.RepeatWrapping; t.anisotropy = anisotropy
    return t
  })()
  // Downscaled texture alpha: a click on an empty part of a tree or a wire fence goes through, and the average forgives thin rods.
  const alphas = {}, alpha = (n) => alphas[n] ??= (() => {
    const im = texture(n).image; if (!im?.width) return null
    const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d', { willReadFrequently: true })
    x.imageSmoothingQuality = 'high'; x.drawImage(im, 0, 0, 128, 128); return x.getImageData(0, 0, 128, 128).data
  })()
  // The brake wall floor (triangles with an area seen from above) lies level with the ground and would show through in patches. It never reaches the game: .col stores only x and y.
  const isFloor = (p, v) => Math.abs((p[v + 3] - p[v]) * (p[v + 7] - p[v + 1]) - (p[v + 4] - p[v + 1]) * (p[v + 6] - p[v])) > 1e-3
  const groups = data.groups.map((g) => {
    const bg = new THREE.BufferGeometry(), pos = new Float32Array(geo, g.offset, g.n * 3); let o = g.offset + g.n * 12, mat
    const attr = (n, T, k, norm) => { bg.setAttribute(n, new THREE.BufferAttribute(new T(geo, o, g.n * k), k, norm)); o += g.n * k * T.BYTES_PER_ELEMENT }
    bg.setAttribute('position', new THREE.BufferAttribute(pos, 3))
    if (g.t1) {
      attr('uv', Float32Array, 2); if (g.t2) attr('uv2', Float32Array, 2); attr('tint', Uint8Array, 4, true)
      const alpha = data.textures[g.t1].alpha
      mat = new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: FS, uniforms: { ...FOG, t1: { value: texture(g.t1) }, t2: { value: g.t2 ? texture(g.t2) : null } }, defines: { ...(g.t2 && { TWO: 1 }), ...(alpha && { ALPHA: 1 }) }, side: data.textures[g.t1].one_sided ? THREE.FrontSide : THREE.DoubleSide, alphaToCoverage: alpha })
      if (g.layer === 'lines') Object.assign(mat, { polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2 })
    } else mat = g.layer.startsWith('col_') || g.layer === 'brake_wall' || g.layer === 'clipping' ? solid(COLORS[g.layer], 0.45) : solid(g.layer === 'tapes' ? '#e2432f' : COLORS[g.layer] ?? '#8a8f96', 1)
    const m = new THREE.Mesh(bg, mat); m.frustumCulled = false; m.matrixAutoUpdate = false; if (mat.transparent) m.renderOrder = 5
    scene.add(m); (meshes[g.layer] ??= []).push(m)
    if (g.layer === 'brake_wall') {
      const index = []; for (let v = 0; v < g.n; v += 3) if (!isFloor(pos, v * 3)) index.push(v, v + 1, v + 2)
      m.userData = { whole: bg, walls: new THREE.BufferGeometry().setAttribute('position', bg.attributes.position).setIndex(index) }
    }
    // Object ranges with boxes: fast mouse hits and highlighting.
    const box = new Float32Array(g.ob.length * 6), offset = new Uint32Array(g.ob.length + 1)
    for (let i = 0, v = 0; i < g.ob.length; i++) {
      const b = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity]; offset[i] = v
      for (const end = v + g.count[i]; v < end; v++) for (let k = 0; k < 3; k++) { const q = pos[v * 3 + k]; if (q < b[k]) b[k] = q; if (q > b[k + 3]) b[k + 3] = q }
      box.set(b, i * 6); offset[i + 1] = v
      if (!ranges.has(g.ob[i])) ranges.set(g.ob[i], [])
      ranges.get(g.ob[i]).push([bg, offset[i], g.count[i], mat])
      if (g.layer === 'plants') { const c = boxes.get(g.ob[i]) ?? [...b]; boxes.set(g.ob[i], c.map((q, k) => (k < 3 ? Math.min : Math.max)(q, b[k]))) }
    }
    return { m, pos, box, offset, ob: g.ob, uv: bg.attributes.uv?.array, alpha: g.t1 && data.textures[g.t1].alpha ? g.t1 : null, wraps: g.t1 && !data.textures[g.t1].clamp }
  })

  const L = driveline(data.driveline), ribbon = buildRibbon(L)
  scene.add(ribbon); meshes.driveline = [ribbon]
  if (data.cameras?.length) {   // frames of the replay cameras
    const k = new THREE.LineSegments(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(data.cameras, 3)), new THREE.LineBasicMaterial({ color: '#6ff3ff' }))
    k.frustumCulled = false; scene.add(k); (meshes.cameras ??= []).push(k)
  }

  // Trees are vertical planes, invisible from above: there they get a symbol at the trunk.
  const trees = [...boxes].filter(([, b]) => b[3] - b[0] < 22 && b[4] - b[1] < 22 && b[5] - b[2] > 3).map(([ob, b]) => ({ ob, p: [(b[0] + b[3]) / 2, (b[1] + b[4]) / 2, b[2]] }))
  const symbols = new THREE.Points(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(trees.flatMap((d) => d.p), 3)), new THREE.ShaderMaterial({ uniforms: { px: { value: 6 } }, depthTest: false, depthWrite: false, transparent: true,
    vertexShader: 'uniform float px; void main() { gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.); gl_PointSize = px; }',
    fragmentShader: 'uniform float px; void main() { float r = length(gl_PointCoord - .5) * px, R = px * .5; if (r > R) discard; gl_FragColor = vec4(mix(vec3(.45, .68, .36), vec3(.12, .2, .1), smoothstep(R - 2.2, R - 1.2, r)), smoothstep(0., 1., R - r)); }' }))
  symbols.frustumCulled = false; symbols.renderOrder = 3; scene.add(symbols)
  // Brake wall from above: the whole patch on top. In Fly and Drive: walls only.
  function setScale(top, s, dpr) { meshes.brake_wall?.forEach((m) => { m.material.depthTest = !top; m.geometry = top ? m.userData.whole : m.userData.walls }); ribbon.material.uniforms.width.value = top ? Math.max(0.15, 1.6 * s) : 0.12; symbols.visible = top && meshes.plants?.[0].visible; symbols.material.uniforms.px.value = Math.max(s > 0.5 ? 3 : 7, 1.2 / s) * dpr }
  const treeNear = (x, y, range) => symbols.visible ? trees.reduce((n, d) => { const q = Math.hypot(d.p[0] - x, d.p[1] - y); return q < n.q ? { q, d } : n }, { q: range }).d : null

  const matHighlight = Object.assign(solid('#ffd21f', 0.6), { polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4 })
  const yellow = (mat) => { const { TWO, ALPHA } = mat.defines; return new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: FS, uniforms: mat.uniforms, defines: { HIGHLIGHT: 1, ...(TWO && { TWO }), ...(ALPHA && { ALPHA }) }, side: mat.side, alphaToCoverage: !!ALPHA, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4 }) }
  let highlighted = []
  function highlight(ob) {
    for (const m of highlighted) { scene.remove(m); m.geometry.dispose(); if (m.material !== matHighlight) m.material.dispose() }
    highlighted = ob == null || data.objects[ob][1] === 'terrain' ? [] : ranges.get(ob).map(([bg, offset, count, mat]) => {
      const g = new THREE.BufferGeometry(); for (const [n, a] of Object.entries(bg.attributes)) g.setAttribute(n, new THREE.BufferAttribute(a.array.subarray(offset * a.itemSize, (offset + count) * a.itemSize), a.itemSize, a.normalized))
      const m = new THREE.Mesh(g, mat.defines && 'uv' in bg.attributes ? yellow(mat) : matHighlight); m.frustumCulled = false; m.renderOrder = 6; scene.add(m); return m
    })
    redraw()
  }

  // Nearest triangle on the ray: object boxes first, then Moller-Trumbore.
  function pick(o, d) {
    let best = Infinity, hit = null
    for (const g of groups) {
      if (!g.m.visible) continue
      const { box, offset, pos } = g
      for (let i = 0; i < g.ob.length; i++) {
        let t0 = 0, t1 = best
        for (let k = 0; k < 3; k++) { const a = (box[i * 6 + k] - 1e-3 - o[k]) / d[k], b = (box[i * 6 + k + 3] + 1e-3 - o[k]) / d[k]; t0 = Math.max(t0, Math.min(a, b)); t1 = Math.min(t1, Math.max(a, b)) }
        if (!(t0 <= t1)) continue
        for (let v = offset[i] * 3, end = offset[i + 1] * 3; v < end; v += 9) {
          if (g.m.geometry === g.m.userData.walls && isFloor(pos, v)) continue
          const ax = pos[v], ay = pos[v + 1], az = pos[v + 2], e1 = pos[v + 3] - ax, e2 = pos[v + 4] - ay, e3 = pos[v + 5] - az, f1 = pos[v + 6] - ax, f2 = pos[v + 7] - ay, f3 = pos[v + 8] - az
          const p1 = d[1] * f3 - d[2] * f2, p2 = d[2] * f1 - d[0] * f3, p3 = d[0] * f2 - d[1] * f1, det = e1 * p1 + e2 * p2 + e3 * p3
          if (Math.abs(det) < 1e-12) continue
          const s1 = o[0] - ax, s2 = o[1] - ay, s3 = o[2] - az, u = (s1 * p1 + s2 * p2 + s3 * p3) / det
          if (u < 0 || u > 1) continue
          const q1 = s2 * e3 - s3 * e2, q2 = s3 * e1 - s1 * e3, q3 = s1 * e2 - s2 * e1, w = (d[0] * q1 + d[1] * q2 + d[2] * q3) / det
          if (w < 0 || u + w > 1) continue
          const t = (f1 * q1 + f2 * q2 + f3 * q3) / det
          if (t <= 0.05 || t >= best) continue
          const A = g.alpha && alpha(g.alpha)
          if (A) {
            const i0 = v / 3 * 2, uv = g.uv, c = 1 - u - w, U = uv[i0] * c + uv[i0 + 2] * u + uv[i0 + 4] * w, V = uv[i0 + 1] * c + uv[i0 + 3] * u + uv[i0 + 5] * w
            const kx = Math.floor((U - Math.floor(U)) * 128) & 127, ky = 127 - (Math.floor((g.wraps ? V - Math.floor(V) : Math.max(0, Math.min(0.999, V))) * 128) & 127)
            if (A[(ky * 128 + kx) * 4 + 3] < 50) continue
          }
          best = t; hit = g.ob[i]
        }
      }
    }
    if (hit == null) return null
    return describe(hit, d.map((q, k) => o[k] + q * best))
  }
  const describe = (ob, p) => { const [name, layer, physics] = data.objects[ob]; return { ob, name, layer, physics, p } }

  return { data, scene, L, has: (w) => !!meshes[w], pick, highlight, fog: (w) => { if (w) FOG.fogColor.value.copy(w.color); FOG.fogRange.value.set(...(w ? [w.near, w.far] : [1e9, 2e9])) }, showLayer: (id, on) => { for (const m of meshes[id] ?? []) m.visible = on; redraw() }, setScale, treeNear: (x, y, z) => { const d = treeNear(x, y, z); return d && describe(d.ob, d.p) } }
}

function driveline({ p, m, start, finish, stop }) {
  const n = m.length, clamp = (i) => Math.max(0, Math.min(n - 1, i))
  const dir = (i) => { const a = clamp(i - 1) * 3, b = clamp(i + 1) * 3, x = p[b] - p[a], y = p[b + 1] - p[a + 1], z = p[b + 2] - p[a + 2], l = Math.hypot(x, y) || 1; return [x / l, y / l, z / l] }
  const atMetre = (q) => { let a = 0, b = n - 1; while (b - a > 1) { const s = (a + b) >> 1; m[s] <= q ? a = s : b = s } const t = Math.max(0, Math.min(1, (q - m[a]) / (m[b] - m[a] || 1))); return { i: a, p: [0, 1, 2].map((k) => p[a * 3 + k] * (1 - t) + p[b * 3 + k] * t) } }
  // All passes next to a place (laps can overlap): every locally nearest point up to 3 m farther than the nearest one.
  function passes(x, y) {
    const d = new Float64Array(n); let min = Infinity
    for (let i = 0; i < n; i++) { d[i] = Math.hypot(p[i * 3] - x, p[i * 3 + 1] - y); if (d[i] < min) min = d[i] }
    const w = []
    for (let i = 0; i < n; i++) if (d[i] <= min + 3) { const o = w.at(-1); if (o != null && m[i] - m[o.end] < 100) { o.end = i; if (d[i] < d[o.i]) o.i = i } else w.push({ i, end: i }) }
    return w.map(({ i }) => { const [tx, ty] = dir(i), dx = x - p[i * 3], dy = y - p[i * 3 + 1]; return { m: m[i], side: Math.sign(dx * ty - dy * tx || 1) * d[i], i } })
  }
  return { p, m, n, start, finish: m[finish], stop: m[stop], dir, atMetre, passes, nearest: (x, y, last = 0) => passes(x, y).reduce((a, b) => (Math.abs(b.m - last) < Math.abs(a.m - last) ? b : a)) }
}

function buildRibbon(L) {
  const pos = new Float32Array(L.n * 6), side = new Float32Array(L.n * 4), idx = []
  for (let i = 0; i < L.n; i++) {
    const [tx, ty] = L.dir(i), q = L.p.slice(i * 3, i * 3 + 3); q[2] += 0.12
    pos.set(q, i * 6); pos.set(q, i * 6 + 3); side.set([-ty, tx, ty, -tx], i * 4)
    if (i) idx.push(i * 2 - 2, i * 2 - 1, i * 2, i * 2, i * 2 - 1, i * 2 + 1)
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('side', new THREE.BufferAttribute(side, 2)); g.setIndex(idx)
  const m = new THREE.Mesh(g, new THREE.ShaderMaterial({ uniforms: { ...FOG, rawColor: { value: rawColor(COLORS.driveline) }, width: { value: 0.15 } }, side: THREE.DoubleSide,
    vertexShader: 'attribute vec2 side; uniform float width; varying vec3 vO; void main() { vO = position - cameraPosition; gl_Position = projectionMatrix * viewMatrix * vec4(position.xy + side * width, position.z, 1.); }', fragmentShader: FOG_GLSL + 'uniform vec3 rawColor; void main() { gl_FragColor = vec4(fog(rawColor), 1.); }' }))
  m.frustumCulled = false; m.renderOrder = 4; return m
}
