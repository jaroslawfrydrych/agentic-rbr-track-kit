// Three ways to look: top (map), fly (free camera) and drive (camera on the driveline).
import * as THREE from 'three'
const wygladz = (a, b, dt, k = 9) => a + (b - a) * (1 - Math.exp(-dt * k)), kat = (a) => Math.atan2(Math.sin(a), Math.cos(a)), ogr = (x, a, b) => Math.max(a, Math.min(b, x))
const OBROT = 1.5, OKO = 1.35, mniejRuchu = matchMedia('(prefers-reduced-motion: reduce)')

export function ruch(L, zapis) {
  const persp = new THREE.PerspectiveCamera(62, 1, 0.2, 12000), orto = new THREE.OrthographicCamera(-1, 1, 1, -1, 1, 3000), klawisze = new Set()
  const s = { tryb: 'lot', predkosc: 20, gora: { x: 0, y: 0, s: 0 }, lot: { x: 0, y: 0, z: 0, yaw: 0, pitch: -0.2 }, jazda: { m: 0, odch: 0, pitch: -0.05, h: OKO }, gra: false }
  const v = { przod: 0, bok: 0, pion: 0, obrot: 0 }; let w = 1, h = 1, anim = null, ostatniM = 0, brudne = true
  const kier = (yaw, pitch) => [Math.cos(yaw) * Math.cos(pitch), Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch)]
  const wzdluz = (m) => { const { p } = L.wMetrze(m), a = L.wMetrze(m - 3).p, b = L.wMetrze(m + 5).p; return { p, yaw: Math.atan2(b[1] - a[1], b[0] - a[0]), pitch: Math.atan2(b[2] - a[2], Math.hypot(b[0] - a[0], b[1] - a[1])) } }

  function plyn(cel, dokad, czas = 0.55) {   // glide to a new pose; any move by the user stops it
    if (mniejRuchu.matches) { Object.assign(cel, dokad); brudne = true; return }
    const z = Object.fromEntries(Object.keys(dokad).map((k) => [k, cel[k]])); for (const k of ['yaw', 'odch']) if (k in dokad) dokad[k] = z[k] + kat(dokad[k] - z[k])
    anim = { cel, z, dokad, t: 0, czas }
  }
  const poza = () => { if (s.tryb === 'lot') return s.lot; const j = s.jazda, t = wzdluz(j.m); return { x: t.p[0], y: t.p[1], z: t.p[2] + j.h, yaw: t.yaw + j.odch, pitch: t.pitch + j.pitch } }
  const srodek = () => { if (s.tryb === 'gora') return [s.gora.x, s.gora.y]; const q = poza(); return [q.x, q.y] }
  const metr = () => (s.tryb === 'przejazd' ? s.jazda.m : (ostatniM = L.najblizszy(...srodek(), ostatniM).m))

  function widok(tryb) {
    if (tryb === s.tryb) return
    const [x, y] = srodek(), q = s.tryb === 'gora' ? null : { ...poza() }, m = metr()
    anim = null; s.gra = false; s.tryb = tryb; Object.assign(v, { przod: 0, bok: 0, pion: 0, obrot: 0 })
    if (tryb === 'gora') Object.assign(s.gora, s.gora.s ? { x, y } : calosc())
    if (tryb === 'przejazd') Object.assign(s.jazda, { m: ogr(m, 0, L.stop), odch: 0, pitch: -0.05, h: OKO })
    if (tryb === 'lot') { if (q) Object.assign(s.lot, q); else { const t = wzdluz(m), yaw = Math.hypot(t.p[0] - x, t.p[1] - y) < 20 ? t.yaw : s.lot.yaw, [a, b] = kier(yaw, 0); Object.assign(s.lot, { x: x - a * 32, y: y - b * 32, z: t.p[2] + 22, yaw, pitch: -0.6 }) } }
    ostatniM = m; brudne = true
  }
  function doMetra(m, plynnie = true) {
    m = ogr(m, 0, L.stop); ostatniM = m; const t = wzdluz(m); s.gra = false
    const [cel, d] = s.tryb === 'gora' ? [s.gora, { x: t.p[0], y: t.p[1] }] : s.tryb === 'przejazd' ? [s.jazda, { m }] : [s.lot, { x: t.p[0] - Math.cos(t.yaw) * 9, y: t.p[1] - Math.sin(t.yaw) * 9, z: t.p[2] + 3.5, yaw: t.yaw, pitch: -0.17 }]
    if (plynnie) plyn(cel, d); else { anim = null; Object.assign(cel, d); brudne = true }
  }
  function doPunktu(p, tryb = s.tryb) {
    if (s.tryb !== tryb) widok(tryb)
    if (tryb === 'gora') return plyn(s.gora, { x: p[0], y: p[1], s: Math.min(s.gora.s, 0.09) })
    const n = L.najblizszy(p[0], p[1], metr()); s.gra = false
    if (tryb === 'przejazd') { const m = ogr(n.m - 9, 0, L.stop), t = wzdluz(m); return plyn(s.jazda, { m, odch: kat(Math.atan2(p[1] - t.p[1], p[0] - t.p[0]) - t.yaw), pitch: -0.05 }) }
    // Look from the track side; if the place is on the track, from behind it along the drive.
    let a = L.p[n.i * 3] - p[0], b = L.p[n.i * 3 + 1] - p[1], l = Math.hypot(a, b)
    if (l < 3) { const [x, y] = L.kier(n.i); a = -x; b = -y; l = 1 }
    ostatniM = n.m; plyn(s.lot, { x: p[0] + (a / l) * 11, y: p[1] + (b / l) * 11, z: p[2] + 4, yaw: Math.atan2(-b, -a), pitch: -0.34 })
  }
  function doXY(x, y) { const n = L.najblizszy(x, y, metr()); if (Math.abs(n.bok) < 40 || s.tryb === 'przejazd') doMetra(n.m); else if (s.tryb === 'lot') plyn(s.lot, { x, y, z: L.p[n.i * 3 + 2] + 12 }) }
  const calosc = () => { const a = [0, 1].map((k) => { let x = Infinity, y = -Infinity; for (let i = k; i < L.p.length; i += 3) { x = Math.min(x, L.p[i]); y = Math.max(y, L.p[i]) } return [x, y] }); return { x: (a[0][0] + a[0][1]) / 2, y: (a[1][0] + a[1][1]) / 2, s: Math.max((a[0][1] - a[0][0]) / (w - 120), (a[1][1] - a[1][0]) / (h - 190)) } }
  const prosto = () => { if (s.tryb === 'gora') plyn(s.gora, calosc(), 0.4)
     if (s.tryb === 'przejazd') plyn(s.jazda, { odch: 0, pitch: -0.05, h: OKO }, 0.3); if (s.tryb === 'lot') plyn(s.lot, { yaw: wzdluz(metr()).yaw, pitch: -0.15 }, 0.3) }

  function krok(dt) {
    const k = (...n) => n.some((q) => klawisze.has(q)), os = (a, b) => (a ? 1 : 0) - (b ? 1 : 0), szybko = k('ShiftLeft', 'ShiftRight') ? 5 : 1
    let przod = os(k('ArrowUp', 'KeyW'), k('ArrowDown', 'KeyS')), bok = os(k('KeyD'), k('KeyA')), obrot = os(k('ArrowLeft'), k('ArrowRight')), pion = os(k('KeyE', 'PageUp'), k('KeyQ', 'PageDown'))
    if (przod || bok || obrot || pion) anim = null
    if (anim) { anim.t += dt / anim.czas; const e = 1 - (1 - Math.min(1, anim.t)) ** 3; for (const q in anim.dokad) anim.cel[q] = anim.z[q] + (anim.dokad[q] - anim.z[q]) * e; if (anim.t >= 1) anim = null; brudne = true }
    if (s.tryb === 'gora') { bok = os(k('ArrowRight', 'KeyD'), k('ArrowLeft', 'KeyA')); obrot = 0; pion = 0 }
    const jazda = s.tryb === 'przejazd'; if (jazda && s.gra && !przod) przod = 1
    const c = s.tryb === 'gora' ? 650 * s.gora.s * (szybko > 1 ? 3 : 1) : s.predkosc * szybko
    v.przod = wygladz(v.przod, przod * c, dt); v.bok = wygladz(v.bok, bok * c, dt); v.pion = wygladz(v.pion, pion * c * (jazda ? 0.15 : 0.5), dt); v.obrot = wygladz(v.obrot, obrot * OBROT, dt, 14)
    for (const q in v) if (Math.abs(v[q]) < 1e-3) v[q] = 0
    if (v.przod || v.bok || v.pion || v.obrot) {
      brudne = true
      if (s.tryb === 'gora') { s.gora.x += v.bok * dt; s.gora.y += v.przod * dt }
      else if (jazda) { const j = s.jazda; j.m = ogr(j.m + v.przod * dt, 0, L.stop); j.odch = kat(j.odch + v.obrot * dt); j.h = ogr(j.h + v.pion * dt, 0.5, 60); if (j.m >= L.stop) s.gra = false }
      else { const q = s.lot, a = Math.cos(q.yaw), b = Math.sin(q.yaw); q.x += (a * v.przod + b * v.bok) * dt; q.y += (b * v.przod - a * v.bok) * dt; q.z += v.pion * dt; q.yaw += v.obrot * dt }
    }
    if (!brudne) return false
    brudne = false
    if (s.tryb === 'gora') { const { x, y, s: m } = s.gora; Object.assign(orto, { left: -w * m / 2, right: w * m / 2, top: h * m / 2, bottom: -h * m / 2 }); orto.up.set(0, 1, 0); orto.position.set(x, y, 1500); orto.lookAt(x, y, 0); orto.updateProjectionMatrix(); orto.updateMatrixWorld() }
    else { const q = poza(), d = kier(q.yaw, ogr(q.pitch, -1.55, 1.55)); persp.position.set(q.x, q.y, q.z); persp.lookAt(q.x + d[0], q.y + d[1], q.z + d[2]); persp.updateMatrixWorld() }
    zapis(s); return true
  }

  return {
    s, klawisze, widok, doMetra, doPunktu, doXY, prosto, krok, metr, srodek, poza,
    kamera: () => (s.tryb === 'gora' ? orto : persp), odrysuj: () => { brudne = true },
    rozmiar(a, b) { w = a; h = b; persp.aspect = a / b; persp.updateProjectionMatrix(); brudne = true },
    graj() { if (s.tryb !== 'przejazd') widok('przejazd'); s.gra = !s.gra; if (s.gra && s.jazda.m >= L.stop) s.jazda.m = 0; brudne = true },
    predkosc(k) { if (s.tryb === 'gora') this.skaluj(k > 0 ? 0.7 : 1 / 0.7, w / 2, h / 2); else s.predkosc = ogr(s.predkosc * (k > 0 ? 1.4 : 1 / 1.4), 2, 120); brudne = true },
    skaluj(k, px, py) { anim = null; const g = s.gora, n = ogr(g.s * k, 0.01, 4); g.x += (px - w / 2) * (g.s - n); g.y -= (py - h / 2) * (g.s - n); g.s = n; brudne = true },
    ciagnij(dx, dy) {
      anim = null; brudne = true; const r = persp.fov * Math.PI / 180 / h
      if (s.tryb === 'gora') { s.gora.x -= dx * s.gora.s; s.gora.y += dy * s.gora.s }
      else { const q = s.tryb === 'lot' ? s.lot : s.jazda, k = s.tryb === 'lot' ? 'yaw' : 'odch'; q[k] += dx * r * 1.4; q.pitch = ogr(q.pitch + dy * r * 1.4, -1.5, 1.5) }
    },
    kolko(dy, px, py) {
      brudne = true
      if (s.tryb === 'gora') return this.skaluj(Math.exp(dy * 0.0022), px, py)
      anim = null; const d = -dy * 0.05
      if (s.tryb === 'przejazd') s.jazda.m = ogr(s.jazda.m + d, 0, L.stop)
      else { const e = kier(s.lot.yaw, s.lot.pitch); s.lot.x += e[0] * d; s.lot.y += e[1] * d; s.lot.z += e[2] * d }
    },
  }
}
