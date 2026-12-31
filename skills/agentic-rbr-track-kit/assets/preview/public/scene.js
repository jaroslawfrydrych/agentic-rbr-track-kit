// Loads the data written by export.py and builds the three.js scene. Axes as in Blender: X, Y, Z up, metres.
import * as THREE from 'three'
THREE.Object3D.DEFAULT_UP.set(0, 0, 1)

export const WARSTWY = [
  ['Stage', [['linia', 'Driveline', '#e8622c'], ['opis', 'Pacenotes', '#212a3a'], ['trasa', 'Tyres, signs, equipment'], ['tasmy', 'Tapes'], ['kibice', 'Spectators'], ['kamery', 'Replay cameras', '#6ff3ff']]],
  ['Surroundings', [['teren', 'Terrain and surfaces'], ['linie', 'Painted lines'], ['budynki', 'Buildings'], ['zielen', 'Trees and bushes'], ['otoczenie', 'Fences, lamps, stairs'], ['tlo', 'Distant background']]],
  ['Collisions', [['kol_stale', 'Hard: walls, posts, fences', '#d8352a'], ['kol_ruchome', 'Movable: tyres, signs', '#e79a12'], ['kol_miekkie', 'Soft: bushes, people', '#2f9e5b'], ['kol_strefy', 'Shortcut zones', '#0f9fb5'], ['kol_niewidoczne', 'Invisible surface', '#2f6fe0'], ['brake_wall', 'Brake wall', '#b02a8f']]],
  ['Performance', [['clipping', 'Clipping walls', '#7a3fd0']]],
]
export const NAZWY = Object.fromEntries(WARSTWY.flatMap(([, w]) => w.map(([id, n]) => [id, n])))
const KOLORY = Object.fromEntries(WARSTWY.flatMap(([, w]) => w.map(([id, , k]) => [id, k])))

// Fog as in RBR: linear from FogStart to FogEnd, shared by all materials. Off = starts behind the horizon.
const MG = { mgK: { value: new THREE.Color() }, mgZ: { value: new THREE.Vector2(1e9, 2e9) } }
const MGLA = 'uniform vec3 mgK; uniform vec2 mgZ; varying vec3 vO; vec3 mgla(vec3 c) { return mix(mgK, c, clamp((mgZ.y - length(vO)) / (mgZ.y - mgZ.x), 0., 1.)); } '
const VS = `attribute vec2 uv2; attribute vec4 kolor; varying vec2 vUv, vUv2; varying vec4 vK; varying vec3 vO;
void main() { vO = position - cameraPosition; vUv = uv; vUv2 = uv2; vK = kolor; gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.); }`
// Colours are computed directly, as in the game: texture times vertex colour (it holds the baked light); its alpha mixes texture 1 with texture 2.
const FS = `${MGLA}uniform sampler2D t1, t2; varying vec2 vUv, vUv2; varying vec4 vK;
void main() { vec4 a = texture2D(t1, vUv); float al = 1.;
#ifdef DWIE
vec4 b = texture2D(t2, vUv2); a.rgb = mix(a.rgb, b.rgb, vK.a * b.a);
#endif
#ifdef ALFA
al = a.a * vK.a; al = clamp((al - .35) / max(fwidth(al), 1e-4) + .5, 0., 1.); if (al < .02) discard;
#endif
a.rgb = mgla(a.rgb * vK.rgb);
#ifdef POD
a.rgb = mix(a.rgb, vec3(1., .82, .1), .65);
#endif
gl_FragColor = vec4(a.rgb, al); }`
const VS_BRYLA = 'varying vec3 vP, vO; void main() { vP = position; vO = position - cameraPosition; gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.); }'
const FS_BRYLA = MGLA + 'uniform vec3 barwa; uniform float kryc; varying vec3 vP; void main() { vec3 n = normalize(cross(dFdx(vP), dFdy(vP))); gl_FragColor = vec4(mgla(barwa * (.62 + .38 * abs(dot(n, normalize(vec3(.4, .25, .88)))))), kryc); }'
export const barwa = (hex) => new THREE.Color().setHex(parseInt(hex.slice(1), 16), THREE.LinearSRGBColorSpace)   // no conversion: the shader writes final sRGB
const bryla = (hex, kryc) => new THREE.ShaderMaterial({ vertexShader: VS_BRYLA, fragmentShader: FS_BRYLA, uniforms: { ...MG, barwa: { value: barwa(hex) }, kryc: { value: kryc } }, side: THREE.DoubleSide, transparent: kryc < 1, depthWrite: kryc === 1 })

async function pobierz(url, postep) {
  const r = await fetch(url)
  if (!r.ok) throw new Error(`${url}: ${r.status}`)
  const ile = +r.headers.get('content-length'), buf = new Uint8Array(ile); let n = 0
  for (const c = r.body.getReader(); ;) { const { done, value } = await c.read(); if (done) break; buf.set(value, n); n += value.length; postep(n / ile) }
  return buf.buffer
}

export async function wczytaj(anizotropia, postep, odrysuj) {
  const [dane, geo] = await Promise.all([fetch('/data/scena.json').then((r) => r.json()), pobierz('/data/geo.bin', postep)])
  const scena = new THREE.Scene(), loader = new THREE.TextureLoader(), tekstury = {}, siatki = {}, zakresy = new Map(), pudla = new Map()
  const tekstura = (n) => tekstury[n] ??= (() => {
    const t = loader.load(`/data/tekstury/${encodeURIComponent(n)}.png`, odrysuj)
    t.wrapS = THREE.RepeatWrapping; t.wrapT = dane.tekstury[n].clamp ? THREE.ClampToEdgeWrapping : THREE.RepeatWrapping; t.anisotropy = anizotropia
    return t
  })()
  // Downscaled texture alpha: a click on an empty part of a tree or a wire fence goes through, and the average forgives thin rods.
  const alfy = {}, alfa = (n) => alfy[n] ??= (() => {
    const im = tekstura(n).image; if (!im?.width) return null
    const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d', { willReadFrequently: true })
    x.imageSmoothingQuality = 'high'; x.drawImage(im, 0, 0, 128, 128); return x.getImageData(0, 0, 128, 128).data
  })()
  // The brake wall floor (triangles with an area seen from above) lies level with the ground and would show through in patches. It never reaches the game: .col stores only x and y.
  const podloga = (p, v) => Math.abs((p[v + 3] - p[v]) * (p[v + 7] - p[v + 1]) - (p[v + 4] - p[v + 1]) * (p[v + 6] - p[v])) > 1e-3
  const grupy = dane.grupy.map((g) => {
    const bg = new THREE.BufferGeometry(), poz = new Float32Array(geo, g.od, g.n * 3); let o = g.od + g.n * 12, mat
    const atr = (n, T, k, norm) => { bg.setAttribute(n, new THREE.BufferAttribute(new T(geo, o, g.n * k), k, norm)); o += g.n * k * T.BYTES_PER_ELEMENT }
    bg.setAttribute('position', new THREE.BufferAttribute(poz, 3))
    if (g.t1) {
      atr('uv', Float32Array, 2); if (g.t2) atr('uv2', Float32Array, 2); atr('kolor', Uint8Array, 4, true)
      const alfa = dane.tekstury[g.t1].alfa
      mat = new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: FS, uniforms: { ...MG, t1: { value: tekstura(g.t1) }, t2: { value: g.t2 ? tekstura(g.t2) : null } }, defines: { ...(g.t2 && { DWIE: 1 }), ...(alfa && { ALFA: 1 }) }, side: THREE.DoubleSide, alphaToCoverage: alfa })
      if (g.warstwa === 'linie') Object.assign(mat, { polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2 })
    } else mat = g.warstwa.startsWith('kol_') || g.warstwa === 'brake_wall' || g.warstwa === 'clipping' ? bryla(KOLORY[g.warstwa], 0.45) : bryla(g.warstwa === 'tasmy' ? '#e2432f' : KOLORY[g.warstwa] ?? '#8a8f96', 1)
    const m = new THREE.Mesh(bg, mat); m.frustumCulled = false; m.matrixAutoUpdate = false; if (mat.transparent) m.renderOrder = 5
    scena.add(m); (siatki[g.warstwa] ??= []).push(m)
    if (g.warstwa === 'brake_wall') {
      const nr = []; for (let v = 0; v < g.n; v += 3) if (!podloga(poz, v * 3)) nr.push(v, v + 1, v + 2)
      m.userData = { calosc: bg, sciany: new THREE.BufferGeometry().setAttribute('position', bg.attributes.position).setIndex(nr) }
    }
    // Object ranges with boxes: fast mouse hits and highlighting.
    const box = new Float32Array(g.ob.length * 6), od = new Uint32Array(g.ob.length + 1)
    for (let i = 0, v = 0; i < g.ob.length; i++) {
      const b = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity]; od[i] = v
      for (const kon = v + g.ile[i]; v < kon; v++) for (let k = 0; k < 3; k++) { const q = poz[v * 3 + k]; if (q < b[k]) b[k] = q; if (q > b[k + 3]) b[k + 3] = q }
      box.set(b, i * 6); od[i + 1] = v
      if (!zakresy.has(g.ob[i])) zakresy.set(g.ob[i], [])
      zakresy.get(g.ob[i]).push([bg, od[i], g.ile[i], mat])
      if (g.warstwa === 'zielen') { const c = pudla.get(g.ob[i]) ?? [...b]; pudla.set(g.ob[i], c.map((q, k) => (k < 3 ? Math.min : Math.max)(q, b[k]))) }
    }
    return { m, poz, box, od, ob: g.ob, uv: bg.attributes.uv?.array, alfa: g.t1 && dane.tekstury[g.t1].alfa ? g.t1 : null, zawijaj: g.t1 && !dane.tekstury[g.t1].clamp }
  })

  const L = linia(dane.linia), wst = wstega(L)
  scena.add(wst); siatki.linia = [wst]
  if (dane.kamery?.length) {   // frames of the replay cameras
    const k = new THREE.LineSegments(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(dane.kamery, 3)), new THREE.LineBasicMaterial({ color: '#6ff3ff' }))
    k.frustumCulled = false; scena.add(k); (siatki.kamery ??= []).push(k)
  }

  // Trees are vertical planes, invisible from above: there they get a symbol at the trunk.
  const drzewa = [...pudla].filter(([, b]) => b[3] - b[0] < 22 && b[4] - b[1] < 22 && b[5] - b[2] > 3).map(([ob, b]) => ({ ob, p: [(b[0] + b[3]) / 2, (b[1] + b[4]) / 2, b[2]] }))
  const symbole = new THREE.Points(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(drzewa.flatMap((d) => d.p), 3)), new THREE.ShaderMaterial({ uniforms: { px: { value: 6 } }, depthTest: false, depthWrite: false, transparent: true,
    vertexShader: 'uniform float px; void main() { gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.); gl_PointSize = px; }',
    fragmentShader: 'uniform float px; void main() { float r = length(gl_PointCoord - .5) * px, R = px * .5; if (r > R) discard; gl_FragColor = vec4(mix(vec3(.45, .68, .36), vec3(.12, .2, .1), smoothstep(R - 2.2, R - 1.2, r)), smoothstep(0., 1., R - r)); }' }))
  symbole.frustumCulled = false; symbole.renderOrder = 3; scena.add(symbole)
  // Brake wall from above: the whole patch on top. In Fly and Drive: walls only.
  function skala(gora, s, dpr) { siatki.brake_wall?.forEach((m) => { m.material.depthTest = !gora; m.geometry = gora ? m.userData.calosc : m.userData.sciany }); wst.material.uniforms.szer.value = gora ? Math.max(0.15, 1.6 * s) : 0.12; symbole.visible = gora && siatki.zielen?.[0].visible; symbole.material.uniforms.px.value = Math.max(s > 0.5 ? 3 : 7, 1.2 / s) * dpr }
  const drzewoObok = (x, y, zasieg) => symbole.visible ? drzewa.reduce((n, d) => { const q = Math.hypot(d.p[0] - x, d.p[1] - y); return q < n.q ? { q, d } : n }, { q: zasieg }).d : null

  const matPod = Object.assign(bryla('#ffd21f', 0.6), { polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4 })
  const zolty = (mat) => { const { DWIE, ALFA } = mat.defines; return new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: FS, uniforms: mat.uniforms, defines: { POD: 1, ...(DWIE && { DWIE }), ...(ALFA && { ALFA }) }, side: THREE.DoubleSide, alphaToCoverage: !!ALFA, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4 }) }
  let pod = []
  function podswietl(ob) {
    for (const m of pod) { scena.remove(m); m.geometry.dispose(); if (m.material !== matPod) m.material.dispose() }
    pod = ob == null || dane.obiekty[ob][1] === 'teren' ? [] : zakresy.get(ob).map(([bg, od, ile, mat]) => {
      const g = new THREE.BufferGeometry(); for (const [n, a] of Object.entries(bg.attributes)) g.setAttribute(n, new THREE.BufferAttribute(a.array.subarray(od * a.itemSize, (od + ile) * a.itemSize), a.itemSize, a.normalized))
      const m = new THREE.Mesh(g, mat.defines && 'uv' in bg.attributes ? zolty(mat) : matPod); m.frustumCulled = false; m.renderOrder = 6; scena.add(m); return m
    })
    odrysuj()
  }

  // Nearest triangle on the ray: object boxes first, then Moller-Trumbore.
  function traf(o, d) {
    let best = Infinity, kto = null
    for (const g of grupy) {
      if (!g.m.visible) continue
      const { box, od, poz } = g
      for (let i = 0; i < g.ob.length; i++) {
        let t0 = 0, t1 = best
        for (let k = 0; k < 3; k++) { const a = (box[i * 6 + k] - 1e-3 - o[k]) / d[k], b = (box[i * 6 + k + 3] + 1e-3 - o[k]) / d[k]; t0 = Math.max(t0, Math.min(a, b)); t1 = Math.min(t1, Math.max(a, b)) }
        if (!(t0 <= t1)) continue
        for (let v = od[i] * 3, kon = od[i + 1] * 3; v < kon; v += 9) {
          if (g.m.geometry === g.m.userData.sciany && podloga(poz, v)) continue
          const ax = poz[v], ay = poz[v + 1], az = poz[v + 2], e1 = poz[v + 3] - ax, e2 = poz[v + 4] - ay, e3 = poz[v + 5] - az, f1 = poz[v + 6] - ax, f2 = poz[v + 7] - ay, f3 = poz[v + 8] - az
          const p1 = d[1] * f3 - d[2] * f2, p2 = d[2] * f1 - d[0] * f3, p3 = d[0] * f2 - d[1] * f1, det = e1 * p1 + e2 * p2 + e3 * p3
          if (Math.abs(det) < 1e-12) continue
          const s1 = o[0] - ax, s2 = o[1] - ay, s3 = o[2] - az, u = (s1 * p1 + s2 * p2 + s3 * p3) / det
          if (u < 0 || u > 1) continue
          const q1 = s2 * e3 - s3 * e2, q2 = s3 * e1 - s1 * e3, q3 = s1 * e2 - s2 * e1, w = (d[0] * q1 + d[1] * q2 + d[2] * q3) / det
          if (w < 0 || u + w > 1) continue
          const t = (f1 * q1 + f2 * q2 + f3 * q3) / det
          if (t <= 0.05 || t >= best) continue
          const A = g.alfa && alfa(g.alfa)
          if (A) {
            const i0 = v / 3 * 2, uv = g.uv, c = 1 - u - w, U = uv[i0] * c + uv[i0 + 2] * u + uv[i0 + 4] * w, V = uv[i0 + 1] * c + uv[i0 + 3] * u + uv[i0 + 5] * w
            const kx = Math.floor((U - Math.floor(U)) * 128) & 127, ky = 127 - (Math.floor((g.zawijaj ? V - Math.floor(V) : Math.max(0, Math.min(0.999, V))) * 128) & 127)
            if (A[(ky * 128 + kx) * 4 + 3] < 50) continue
          }
          best = t; kto = g.ob[i]
        }
      }
    }
    if (kto == null) return null
    return opis(kto, d.map((q, k) => o[k] + q * best))
  }
  const opis = (ob, p) => { const [nazwa, warstwa, fizyka] = dane.obiekty[ob]; return { ob, nazwa, warstwa, fizyka, p } }

  return { dane, scena, L, jest: (w) => !!siatki[w], traf, podswietl, mgla: (w) => { if (w) MG.mgK.value.copy(w.kolor); MG.mgZ.value.set(...(w ? [w.od, w.do] : [1e9, 2e9])) }, pokazWarstwe: (id, tak) => { for (const m of siatki[id] ?? []) m.visible = tak; odrysuj() }, skala, drzewoObok: (x, y, z) => { const d = drzewoObok(x, y, z); return d && opis(d.ob, d.p) } }
}

function linia({ p, m, start, meta, stop }) {
  const n = m.length, clamp = (i) => Math.max(0, Math.min(n - 1, i))
  const kier = (i) => { const a = clamp(i - 1) * 3, b = clamp(i + 1) * 3, x = p[b] - p[a], y = p[b + 1] - p[a + 1], z = p[b + 2] - p[a + 2], l = Math.hypot(x, y) || 1; return [x / l, y / l, z / l] }
  const wMetrze = (q) => { let a = 0, b = n - 1; while (b - a > 1) { const s = (a + b) >> 1; m[s] <= q ? a = s : b = s } const t = Math.max(0, Math.min(1, (q - m[a]) / (m[b] - m[a] || 1))); return { i: a, p: [0, 1, 2].map((k) => p[a * 3 + k] * (1 - t) + p[b * 3 + k] * t) } }
  // All passes next to a place (laps can overlap): every locally nearest point up to 3 m farther than the nearest one.
  function przejazdy(x, y) {
    const d = new Float64Array(n); let min = Infinity
    for (let i = 0; i < n; i++) { d[i] = Math.hypot(p[i * 3] - x, p[i * 3 + 1] - y); if (d[i] < min) min = d[i] }
    const w = []
    for (let i = 0; i < n; i++) if (d[i] <= min + 3) { const o = w.at(-1); if (o != null && m[i] - m[o.kon] < 100) { o.kon = i; if (d[i] < d[o.i]) o.i = i } else w.push({ i, kon: i }) }
    return w.map(({ i }) => { const [tx, ty] = kier(i), dx = x - p[i * 3], dy = y - p[i * 3 + 1]; return { m: m[i], bok: Math.sign(dx * ty - dy * tx || 1) * d[i], i } })
  }
  return { p, m, n, start, meta: m[meta], stop: m[stop], kier, wMetrze, przejazdy, najblizszy: (x, y, ost = 0) => przejazdy(x, y).reduce((a, b) => (Math.abs(b.m - ost) < Math.abs(a.m - ost) ? b : a)) }
}

function wstega(L) {
  const poz = new Float32Array(L.n * 6), bok = new Float32Array(L.n * 4), idx = []
  for (let i = 0; i < L.n; i++) {
    const [tx, ty] = L.kier(i), q = L.p.slice(i * 3, i * 3 + 3); q[2] += 0.12
    poz.set(q, i * 6); poz.set(q, i * 6 + 3); bok.set([-ty, tx, ty, -tx], i * 4)
    if (i) idx.push(i * 2 - 2, i * 2 - 1, i * 2, i * 2, i * 2 - 1, i * 2 + 1)
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(poz, 3)); g.setAttribute('bok', new THREE.BufferAttribute(bok, 2)); g.setIndex(idx)
  const m = new THREE.Mesh(g, new THREE.ShaderMaterial({ uniforms: { ...MG, barwa: { value: barwa(KOLORY.linia) }, szer: { value: 0.15 } }, side: THREE.DoubleSide,
    vertexShader: 'attribute vec2 bok; uniform float szer; varying vec3 vO; void main() { vO = position - cameraPosition; gl_Position = projectionMatrix * viewMatrix * vec4(position.xy + bok * szer, position.z, 1.); }', fragmentShader: MGLA + 'uniform vec3 barwa; void main() { gl_FragColor = vec4(mgla(barwa), 1.); }' }))
  m.frustumCulled = false; m.renderOrder = 4; return m
}
