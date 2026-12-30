// Surfaces view: a board of 16 x 16 grip cells on a texture. Row 0 is the bottom of the picture (small V), column 0 the left side (small U).
const enMaterial = (id) => { const [a, ...r] = id.toLowerCase().split('_'); return a[0].toUpperCase() + a.slice(1) + (r.length ? ` ${r.join(', ')}` : '') }   // TARMAC_FINE_CLEAN_DRY -> Tarmac fine, clean, dry

const $ = (q, e = document) => e.querySelector(q)

export function widokMaterialy({ el, api, komunikat, pamiec, zapamietaj }) {
  const W = $('#materialy'), ob = $('#plansza img'), pl = $('#plansza canvas'), c = pl.getContext('2d'), ST = $('#zapis')
  let D = null, tek = null, warstwy = [], poziom = 0, zuzycie = 0, pedzel = pamiec.pedzel ?? 'TARMAC_FINE_CLEAN_DRY', rozmiar = 1, otwarte = false
  let M = new Map(), S = new Map(), historia = [], kur = null, maluje = false, zapisuje = false, blad = null, zegar

  const klucz = (x, r, i, j) => [x, r[0], r[1], r[2], r[3], i, j].join()
  const doMapy = (m) => new Map(Object.entries(m).flatMap(([x, pola]) => pola.map((p) => [[x, ...p.slice(0, 6)].join(), p[6]])))
  const doPliku = (m) => { const o = {}; for (const [k, n] of m) { const [x, ...q] = k.split(','); (o[x] ??= []).push([...q.map(Number), n]) } return o }
  const mat = (n) => D.mat.find((q) => q[0] === n) ?? [n, '#808080', enMaterial(n), ''], zLitery = (l) => D.mat[l.charCodeAt(0) - 65][0]
  const obok = (a, b) => a[2] <= b[0] || b[2] <= a[0] || a[3] <= b[1] || b[3] <= a[1]
  const ile = (x) => { let n = 0; for (const k of M.keys()) if (k.startsWith(`${x},`)) n++; return n }

  // Regions, the largest first; those that do not overlap make one board. No map: the whole texture has its one grip.
  function wybierz(x) {
    tek = D.tek.find((t) => t.x === x) ?? D.tek[0]; warstwy = []
    const reg = tek.reg.length ? tek.reg : [[0, 0, 1, 1, tek.zapas.map((l) => l.repeat(256))]]
    for (const r of reg) { const w = warstwy.find((q) => q[0][2] - q[0][0] === r[2] - r[0] && q[0][3] - q[0][1] === r[3] - r[1] && q.every((p) => obok(p, r))); w ? w.push(r) : warstwy.push([r]) }
    poziom = Math.min(poziom, warstwy.length - 1)
  }
  const siatka = () => { const r = warstwy[poziom][0]; return { nu: Math.round(16 / (r[2] - r[0])), nv: Math.round(16 / (r[3] - r[1])) } }
  function pole(i, j) {   // i = row from the bottom, j = column, counted over the whole texture
    const { nu, nv } = siatka(), u = (j + 0.5) / nu, v = (i + 0.5) / nv, r = warstwy[poziom].find((q) => u > q[0] && u < q[2] && v > q[1] && v < q[3]); if (!r) return null
    const a = i - Math.round(r[1] * nv), b = j - Math.round(r[0] * nu), k = klucz(tek.x, r, a, b), m = M.get(k), s = S.get(k)
    return { k, a, b, reczne: m != null, n: m === s || (!m && !s) ? zLitery(r[4][zuzycie][a * 16 + b]) : m ?? null }   // null: erased, waits for the new maps
  }

  // ---------- board ----------
  function rysuj() {
    if (!tek || !otwarte) return
    const { nu, nv } = siatka(), g = Math.min(devicePixelRatio, 2), sz = pl.clientWidth, wy = pl.clientHeight; if (!sz) return
    pl.width = sz * g; pl.height = wy * g; c.setTransform(g, 0, 0, g, 0, 0)
    const X = (j) => Math.round((j / nu) * sz), Y = (i) => Math.round((1 - i / nv) * wy), krycie = $('#krycie').value / 100
    const kropki = []
    for (let i = 0; i < nv; i++) for (let j = 0; j < nu; j++) {
      const p = pole(i, j); if (!p) continue
      const x = X(j), y = Y(i + 1), a = X(j + 1) - x, b = Y(i) - y
      if (p.n) { c.globalAlpha = krycie; c.fillStyle = mat(p.n)[1]; c.fillRect(x, y, a, b) }
      if (p.reczne) kropki.push([x + a / 2, y + b / 2, Math.max(1.6, Math.min(4, Math.min(a, b) / 6))])
    }
    c.globalAlpha = 1; c.lineWidth = 1
    for (const [n, skok, kolor] of [[nu, 1, '#0002'], [nu, 16, '#000a']]) { c.strokeStyle = kolor; c.beginPath(); for (let j = skok; j < n; j += skok) { c.moveTo(X(j) + 0.5, 0); c.lineTo(X(j) + 0.5, wy) } for (let i = skok; i < nv; i += skok) { c.moveTo(0, Y(i) + 0.5); c.lineTo(sz, Y(i) + 0.5) } c.stroke() }
    for (const [x, y, r] of kropki) { c.beginPath(); c.arc(x, y, r, 0, 7); c.fillStyle = '#ffd21f'; c.fill(); c.lineWidth = 1.2; c.strokeStyle = '#212a3a'; c.stroke() }
    if (kur) { const [i0, j0, i1, j1] = zasieg(); c.lineWidth = 4; c.strokeStyle = '#212a3a'; c.strokeRect(X(j0), Y(i1), X(j1) - X(j0), Y(i0) - Y(i1)); c.lineWidth = 2; c.strokeStyle = 'white'; c.strokeRect(X(j0), Y(i1), X(j1) - X(j0), Y(i0) - Y(i1)) }
    const p = kur && pole(...kur)
    $('#podkursorem').replaceChildren(...(!p ? ['Hover a cell to see its material.'] : p.n ? [probka(mat(p.n)[1]), mat(p.n)[2] + (p.reczne ? ' (painted by hand)' : '')] : ['Will return to the computed one']))
  }
  const zasieg = () => { const { nu, nv } = siatka(), w = (rozmiar - 1) >> 1, i = Math.max(0, kur[0] - w), j = Math.max(0, kur[1] - w); return [i, j, Math.min(nv, i + rozmiar), Math.min(nu, j + rozmiar)] }
  const zMyszy = (e) => { const r = pl.getBoundingClientRect(), { nu, nv } = siatka(), og = (q, n) => Math.max(0, Math.min(n - 1, Math.floor(q * n))); return [og(1 - (e.clientY - r.top) / r.height, nv), og((e.clientX - r.left) / r.width, nu)] }
  function maluj() { const [i0, j0, i1, j1] = zasieg(); for (let i = i0; i < i1; i++) for (let j = j0; j < j1; j++) { const p = pole(i, j); if (p) pedzel ? M.set(p.k, pedzel) : M.delete(p.k) } }
  function odcinek(a, b) { const n = Math.max(Math.abs(a[0] - b[0]), Math.abs(a[1] - b[1]), 1); for (let q = 1; q <= n; q++) { kur = [0, 1].map((k) => Math.round(a[k] + ((b[k] - a[k]) * q) / n)); maluj() } }   // a fast mouse leaves no gaps
  const rowne = (a, b) => a.size === b.size && [...a].every(([k, n]) => b.get(k) === n)
  const koniecRuchu = (przed) => { if (!rowne(przed, M)) { historia.push(przed); if (historia.length > 100) historia.shift(); zapisz() } wszystko() }
  function zmien(f) { const przed = new Map(M); f(); koniecRuchu(przed) }

  let przed = null
  pl.onpointerdown = (e) => {
    if (e.button) return; kur = zMyszy(e)
    if (e.altKey) { const p = pole(...kur); if (p?.n) wezPedzel(p.n); return }
    pl.setPointerCapture(e.pointerId); przed = new Map(M); maluje = true; maluj(); rysuj()
  }
  pl.onpointermove = (e) => { const k = zMyszy(e); if (kur && k.join() === kur.join()) return; if (maluje) odcinek(kur, k); kur = k; rysuj() }
  pl.onpointerup = pl.onpointercancel = () => { if (maluje) { maluje = false; koniecRuchu(przed) } }
  pl.onpointerleave = () => { if (!maluje) { kur = null; rysuj() } }
  pl.onkeydown = (e) => {
    const d = { ArrowUp: [1, 0], ArrowDown: [-1, 0], ArrowRight: [0, 1], ArrowLeft: [0, -1] }[e.key], { nu, nv } = siatka()
    if (d) { kur = kur ? [Math.max(0, Math.min(nv - 1, kur[0] + d[0])), Math.max(0, Math.min(nu - 1, kur[1] + d[1]))] : [nv - 1, 0]; rysuj() } else if ((e.key === ' ' || e.key === 'Enter') && kur) zmien(maluj); else return
    e.preventDefault()
  }
  const cofnij = () => { if (maluje || !historia.length) return; M = historia.pop(); zapisz(); wszystko() }

  // ---------- saving: one at a time, after every stroke ----------
  function przyjmij(o) { const jest = tek?.x ?? pamiec.tekstura; D = { ...o.dane, mat: o.dane.mat.map(([n, kolor, , opis]) => [n, kolor, enMaterial(n), opis]) }; S = doMapy(o.malowanie); wybierz(jest) }
  function zapisz() { clearTimeout(zegar); zegar = setTimeout(wyslij, 500); stanZapisu() }
  async function wyslij() {
    if (zapisuje || maluje) return zapisuje ? undefined : zapisz()
    if (rowne(M, S)) { blad = null; return stanZapisu() }
    zapisuje = true; blad = null; stanZapisu(); const wyslane = new Map(M)
    try { przyjmij(await api('materialy', 'PUT', { malowanie: doPliku(wyslane), bylo: doPliku(S) })) } catch (e) {
      blad = e instanceof TypeError ? 'No connection to the server. Start rbr_preview.py again.' : e.message
      if (e.kod === 409) try { przyjmij(await api('materialy')); M = new Map(S); historia = []; komunikat(blad); blad = null } catch {}
    }
    zapisuje = false; wszystko(); if (!blad && !rowne(M, S)) wyslij()
  }
  function stanZapisu() {
    const czeka = !rowne(M, S); ST.classList.toggle('blad', !!blad)
    $('span', ST).textContent = blad ? `Not saved. ${blad}` : zapisuje || czeka ? 'Saving and recalculating…' : M.size ? `Saved, hand-painted cells: ${M.size}` : 'No manual changes'
    $('button', ST).hidden = !blad; $('#cofnij').disabled = !historia.length; $('#wyczysc').disabled = !tek || !ile(tek.x)
  }
  $('button', ST).onclick = wyslij
  addEventListener('beforeunload', (e) => { if (D && !rowne(M, S)) e.preventDefault() })

  // ---------- list, palette, settings ----------
  const probka = (kolor) => { const i = el('i'); i.style.background = kolor; return i }
  function wezPedzel(n) { pedzel = n; zapamietaj({ pedzel: n }); rysujPalete() }
  function rysujPalete() {
    $('#paleta').replaceChildren(...[['', 'none', 'Eraser', 'Restores the material computed from the texture image.'], ...D.mat].map(([n, kolor, nazwa, opis]) => {
      const b = el('button', { title: [n, opis].filter(Boolean).join('\n'), onclick: () => wezPedzel(n) }, probka(kolor), nazwa); b.setAttribute('aria-pressed', pedzel === n); if (!n) b.className = 'gumka'; return b
    }))
    $('#opis-pedzla').textContent = pedzel || 'Restores the material computed from the texture image.'
  }
  function rysujListe() {
    const L = $('#tekstury'), grupy = [['On the track, with a grid', (t) => t.uzyta && t.reg.length], ['On the track, single material', (t) => t.uzyta && !t.reg.length], ['Not used in the scene', (t) => !t.uzyta]], y = L.scrollTop
    L.replaceChildren(...grupy.flatMap(([tytul, f]) => { const T = D.tek.filter(f); return T.length ? [el('h2', { textContent: tytul }), ...T.map((t) => {
      const n = ile(t.x), im = el('img', { src: `/data/tekstury/${t.x}.png`, alt: '', loading: 'lazy', onerror: () => { im.onerror = null; im.src = `/tekstury/${t.x}.png` } })
      const b = el('button', { onclick: () => { kur = null; poziom = 9; wybierz(t.x); zapamietaj({ tekstura: t.x }); wszystko() } }, im, el('span', {}, el('b', { textContent: t.x }), el('small', { textContent: t.opis })), ...(n ? [el('b', { className: 'nr', textContent: n, title: 'Hand-painted cells' })] : []))
      b.toggleAttribute('aria-current', t.x === tek.x); return b
    })] : [] })); L.scrollTop = y
  }
  const wybor = (q, opcje, jest, f) => $(q).replaceChildren(...opcje.map(([n, w]) => { const b = el('button', { textContent: n, onclick: () => { f(w); wszystko() } }); b.setAttribute('aria-pressed', w === jest); return b }))
  function wszystko() {
    if (!D || !otwarte) return
    const src = `/tekstury/${tek.x}.png?${tek.t}`; if (ob.getAttribute('src') !== src) { ob.src = src; ob.alt = `Texture ${tek.x}` }
    $('#mat-nazwa').textContent = tek.x; $('#mat-opis').textContent = tek.opis
    $('#poziomy').hidden = $('#poziomy-opis').hidden = warstwy.length < 2
    wybor('#poziomy', warstwy.map((w, i) => [w.length > 1 ? `Regions (${w.length})` : 'Whole texture', i]), poziom, (w) => { poziom = w; kur = null })
    wybor('#zuzycie', [['New', 0], ['Medium', 1], ['High', 2]], zuzycie, (w) => (zuzycie = w))
    wybor('#rozmiar', [['1', 1], ['2', 2], ['4', 4], ['8', 8]], rozmiar, (w) => (rozmiar = w))
    $('#zapas').textContent = mat(zLitery(tek.zapas[zuzycie]))[2].toLowerCase()
    rysujListe(); rysujPalete(); stanZapisu(); rysuj()
  }
  $('#krycie').oninput = rysuj; $('#cofnij').onclick = cofnij
  $('#wyczysc').onclick = () => zmien(() => { for (const k of [...M.keys()]) if (k.startsWith(`${tek.x},`)) M.delete(k) })
  new ResizeObserver(rysuj).observe(pl)
  ob.onload = () => { $('#plansza').style.setProperty('--ksztalt', ob.naturalWidth / ob.naturalHeight); rysuj() }

  return {
    get otwarte() { return otwarte },
    async otworz() {
      otwarte = true; W.hidden = false
      if (!zapisuje && rowne(M, S)) { try { const o = await api('materialy'); if (!zapisuje && rowne(M, S)) { const nowe = doMapy(o.malowanie); if (!rowne(nowe, S)) historia = []; const pierwszy = !D; if (pierwszy) poziom = 9; przyjmij(o); M = new Map(S) } } catch (e) { if (!D) { otwarte = false; W.hidden = true } throw e } }
      wszystko()
    },
    zamknij() { otwarte = false; W.hidden = true },
    klawisz(e) { if ((e.metaKey || e.ctrlKey) && !e.shiftKey && e.code === 'KeyZ') { e.preventDefault(); cofnij() } }
  }
}
