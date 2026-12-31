// Three ways to look: top (map), fly (free camera) and drive (camera on the driveline).
import * as THREE from 'three'
const ease = (a, b, dt, k = 9) => a + (b - a) * (1 - Math.exp(-dt * k)), wrapAngle = (a) => Math.atan2(Math.sin(a), Math.cos(a)), clamp = (x, a, b) => Math.max(a, Math.min(b, x))
const TURN_SPEED = 1.5, EYE = 1.35, reducedMotion = matchMedia('(prefers-reduced-motion: reduce)')

export function motion(L, onMove) {
  const persp = new THREE.PerspectiveCamera(62, 1, 0.2, 12000), orto = new THREE.OrthographicCamera(-1, 1, 1, -1, 1, 3000), keys = new Set()
  const s = { mode: 'fly', speed: 20, top: { x: 0, y: 0, s: 0 }, fly: { x: 0, y: 0, z: 0, yaw: 0, pitch: -0.2 }, drive: { m: 0, yawOffset: 0, pitch: -0.05, h: EYE }, playing: false }
  const v = { forward: 0, side: 0, lift: 0, spin: 0 }; let w = 1, h = 1, anim = null, lastM = 0, dirty = true
  const dir = (yaw, pitch) => [Math.cos(yaw) * Math.cos(pitch), Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch)]
  const along = (m) => { const { p } = L.atMetre(m), a = L.atMetre(m - 3).p, b = L.atMetre(m + 5).p; return { p, yaw: Math.atan2(b[1] - a[1], b[0] - a[0]), pitch: Math.atan2(b[2] - a[2], Math.hypot(b[0] - a[0], b[1] - a[1])) } }

  function glide(target, to, secs = 0.55) {   // glide to a new pose; any move by the user stops it
    if (reducedMotion.matches) { Object.assign(target, to); dirty = true; return }
    const z = Object.fromEntries(Object.keys(to).map((k) => [k, target[k]])); for (const k of ['yaw', 'yawOffset']) if (k in to) to[k] = z[k] + wrapAngle(to[k] - z[k])
    anim = { target, z, to, t: 0, secs }
  }
  const pose = () => { if (s.mode === 'fly') return s.fly; const j = s.drive, t = along(j.m); return { x: t.p[0], y: t.p[1], z: t.p[2] + j.h, yaw: t.yaw + j.yawOffset, pitch: t.pitch + j.pitch } }
  const center = () => { if (s.mode === 'top') return [s.top.x, s.top.y]; const q = pose(); return [q.x, q.y] }
  const metre = () => (s.mode === 'drive' ? s.drive.m : (lastM = L.nearest(...center(), lastM).m))

  function setView(mode) {
    if (mode === s.mode) return
    const [x, y] = center(), q = s.mode === 'top' ? null : { ...pose() }, m = metre()
    anim = null; s.playing = false; s.mode = mode; Object.assign(v, { forward: 0, side: 0, lift: 0, spin: 0 })
    if (mode === 'top') Object.assign(s.top, s.top.s ? { x, y } : fitAll())
    if (mode === 'drive') Object.assign(s.drive, { m: clamp(m, 0, L.stop), yawOffset: 0, pitch: -0.05, h: EYE })
    if (mode === 'fly') { if (q) Object.assign(s.fly, q); else { const t = along(m), yaw = Math.hypot(t.p[0] - x, t.p[1] - y) < 20 ? t.yaw : s.fly.yaw, [a, b] = dir(yaw, 0); Object.assign(s.fly, { x: x - a * 32, y: y - b * 32, z: t.p[2] + 22, yaw, pitch: -0.6 }) } }
    lastM = m; dirty = true
  }
  function toMetre(m, smooth = true) {
    m = clamp(m, 0, L.stop); lastM = m; const t = along(m); s.playing = false
    const [target, d] = s.mode === 'top' ? [s.top, { x: t.p[0], y: t.p[1] }] : s.mode === 'drive' ? [s.drive, { m }] : [s.fly, { x: t.p[0] - Math.cos(t.yaw) * 9, y: t.p[1] - Math.sin(t.yaw) * 9, z: t.p[2] + 3.5, yaw: t.yaw, pitch: -0.17 }]
    if (smooth) glide(target, d); else { anim = null; Object.assign(target, d); dirty = true }
  }
  function toPoint(p, mode = s.mode) {
    if (s.mode !== mode) setView(mode)
    if (mode === 'top') return glide(s.top, { x: p[0], y: p[1], s: Math.min(s.top.s, 0.09) })
    const n = L.nearest(p[0], p[1], metre()); s.playing = false
    if (mode === 'drive') { const m = clamp(n.m - 9, 0, L.stop), t = along(m); return glide(s.drive, { m, yawOffset: wrapAngle(Math.atan2(p[1] - t.p[1], p[0] - t.p[0]) - t.yaw), pitch: -0.05 }) }
    // Look from the track side; if the place is on the track, from behind it along the drive.
    let a = L.p[n.i * 3] - p[0], b = L.p[n.i * 3 + 1] - p[1], l = Math.hypot(a, b)
    if (l < 3) { const [x, y] = L.dir(n.i); a = -x; b = -y; l = 1 }
    lastM = n.m; glide(s.fly, { x: p[0] + (a / l) * 11, y: p[1] + (b / l) * 11, z: p[2] + 4, yaw: Math.atan2(-b, -a), pitch: -0.34 })
  }
  function toXY(x, y) { const n = L.nearest(x, y, metre()); if (Math.abs(n.side) < 40 || s.mode === 'drive') toMetre(n.m); else if (s.mode === 'fly') glide(s.fly, { x, y, z: L.p[n.i * 3 + 2] + 12 }) }
  const fitAll = () => { const a = [0, 1].map((k) => { let x = Infinity, y = -Infinity; for (let i = k; i < L.p.length; i += 3) { x = Math.min(x, L.p[i]); y = Math.max(y, L.p[i]) } return [x, y] }); return { x: (a[0][0] + a[0][1]) / 2, y: (a[1][0] + a[1][1]) / 2, s: Math.max((a[0][1] - a[0][0]) / (w - 120), (a[1][1] - a[1][0]) / (h - 190)) } }
  const straighten = () => { if (s.mode === 'top') glide(s.top, fitAll(), 0.4)
     if (s.mode === 'drive') glide(s.drive, { yawOffset: 0, pitch: -0.05, h: EYE }, 0.3); if (s.mode === 'fly') glide(s.fly, { yaw: along(metre()).yaw, pitch: -0.15 }, 0.3) }

  function step(dt) {
    const k = (...n) => n.some((q) => keys.has(q)), axis = (a, b) => (a ? 1 : 0) - (b ? 1 : 0), fast = k('ShiftLeft', 'ShiftRight') ? 5 : 1
    let forward = axis(k('ArrowUp', 'KeyW'), k('ArrowDown', 'KeyS')), side = axis(k('KeyD'), k('KeyA')), spin = axis(k('ArrowLeft'), k('ArrowRight')), lift = axis(k('KeyE', 'PageUp'), k('KeyQ', 'PageDown'))
    if (forward || side || spin || lift) anim = null
    if (anim) { anim.t += dt / anim.secs; const e = 1 - (1 - Math.min(1, anim.t)) ** 3; for (const q in anim.to) anim.target[q] = anim.z[q] + (anim.to[q] - anim.z[q]) * e; if (anim.t >= 1) anim = null; dirty = true }
    if (s.mode === 'top') { side = axis(k('ArrowRight', 'KeyD'), k('ArrowLeft', 'KeyA')); spin = 0; lift = 0 }
    const driving = s.mode === 'drive'; if (driving && s.playing && !forward) forward = 1
    const c = s.mode === 'top' ? 650 * s.top.s * (fast > 1 ? 3 : 1) : s.speed * fast
    v.forward = ease(v.forward, forward * c, dt); v.side = ease(v.side, side * c, dt); v.lift = ease(v.lift, lift * c * (driving ? 0.15 : 0.5), dt); v.spin = ease(v.spin, spin * TURN_SPEED, dt, 14)
    for (const q in v) if (Math.abs(v[q]) < 1e-3) v[q] = 0
    if (v.forward || v.side || v.lift || v.spin) {
      dirty = true
      if (s.mode === 'top') { s.top.x += v.side * dt; s.top.y += v.forward * dt }
      else if (driving) { const j = s.drive; j.m = clamp(j.m + v.forward * dt, 0, L.stop); j.yawOffset = wrapAngle(j.yawOffset + v.spin * dt); j.h = clamp(j.h + v.lift * dt, 0.5, 60); if (j.m >= L.stop) s.playing = false }
      else { const q = s.fly, a = Math.cos(q.yaw), b = Math.sin(q.yaw); q.x += (a * v.forward + b * v.side) * dt; q.y += (b * v.forward - a * v.side) * dt; q.z += v.lift * dt; q.yaw += v.spin * dt }
    }
    if (!dirty) return false
    dirty = false
    if (s.mode === 'top') { const { x, y, s: m } = s.top; Object.assign(orto, { left: -w * m / 2, right: w * m / 2, top: h * m / 2, bottom: -h * m / 2 }); orto.up.set(0, 1, 0); orto.position.set(x, y, 1500); orto.lookAt(x, y, 0); orto.updateProjectionMatrix(); orto.updateMatrixWorld() }
    else { const q = pose(), d = dir(q.yaw, clamp(q.pitch, -1.55, 1.55)); persp.position.set(q.x, q.y, q.z); persp.lookAt(q.x + d[0], q.y + d[1], q.z + d[2]); persp.updateMatrixWorld() }
    onMove(s); return true
  }

  return {
    s, keys, setView, toMetre, toPoint, toXY, straighten, step, metre, center, pose,
    camera: () => (s.mode === 'top' ? orto : persp), redraw: () => { dirty = true },
    resize(a, b) { w = a; h = b; persp.aspect = a / b; persp.updateProjectionMatrix(); dirty = true },
    play() { if (s.mode !== 'drive') setView('drive'); s.playing = !s.playing; if (s.playing && s.drive.m >= L.stop) s.drive.m = 0; dirty = true },
    speed(k) { if (s.mode === 'top') this.zoom(k > 0 ? 0.7 : 1 / 0.7, w / 2, h / 2); else s.speed = clamp(s.speed * (k > 0 ? 1.4 : 1 / 1.4), 2, 120); dirty = true },
    zoom(k, px, py) { anim = null; const g = s.top, n = clamp(g.s * k, 0.01, 4); g.x += (px - w / 2) * (g.s - n); g.y -= (py - h / 2) * (g.s - n); g.s = n; dirty = true },
    drag(dx, dy) {
      anim = null; dirty = true; const r = persp.fov * Math.PI / 180 / h
      if (s.mode === 'top') { s.top.x -= dx * s.top.s; s.top.y += dy * s.top.s }
      else { const q = s.mode === 'fly' ? s.fly : s.drive, k = s.mode === 'fly' ? 'yaw' : 'yawOffset'; q[k] += dx * r * 1.4; q.pitch = clamp(q.pitch + dy * r * 1.4, -1.5, 1.5) }
    },
    wheel(dy, px, py) {
      dirty = true
      if (s.mode === 'top') return this.zoom(Math.exp(dy * 0.0022), px, py)
      anim = null; const d = -dy * 0.05
      if (s.mode === 'drive') s.drive.m = clamp(s.drive.m + d, 0, L.stop)
      else { const e = dir(s.fly.yaw, s.fly.pitch); s.fly.x += e[0] * d; s.fly.y += e[1] * d; s.fly.z += e[2] * d }
    },
  }
}
