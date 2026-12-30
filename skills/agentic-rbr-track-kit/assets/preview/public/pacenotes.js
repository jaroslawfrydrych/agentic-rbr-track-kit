// Codriver notes panel. The codriver changes only the names of the calls; the file changes the calls. The build always takes the newest saved file. Metres on screen run along the line from the start; the ini holds the distance of the game, so both are converted between start and finish.
const ZDARZENIA = [21, 22, 23, 24]
const prosty = (t) => t.toLowerCase().replaceAll('ł', 'l').normalize('NFD').replace(/\p{M}/gu, '')

export function panelOpisu({ el, api, probuj, komunikat, pl, L, K, znacznik, otworz, zdejmij, pamiec, zapamietaj }) {
  const P = document.querySelector('#opis'), $ = (q) => P.querySelector(q), lista = $('ol'), pilot = $('.pilot'), plik = $('.plik'), szukaj = $('.szukaj input')
  let dane, slowniki = {}, slow = new Map(), wpisy = [], cofka = [], zapisane = '', wybrany = null, wybor = null, wiersze = [], biezacy = -1, zapisuje = false
  const start = () => dane.wpisy.find((w) => w.t === 21).d, skala = () => L.meta / (dane.wpisy.find((w) => w.t === 22).d - start())
  const naMetr = (d) => (d - start()) * skala(), naIni = (m) => Math.round((m / skala() + start()) * 100) / 100
  const nazwa = (w) => slow.get(w.t)?.nazwa ?? `Unknown command ${w.t}`, zmiany = () => !!dane && JSON.stringify(wpisy) !== zapisane

  function przyjmij(d) { dane = d; plik.replaceChildren(...d.pliki.map((f) => el('option', { value: f, textContent: f === d.najnowszy && !d.doZapisu ? `${f} (used by the build)` : f }))); plik.value = d.plik; wpisy = d.wpisy; zapisane = JSON.stringify(wpisy); cofka = []; wybrany = wybor = null; rysuj() }
  function mow(p) { pilot.value = p; slow = new Map(slowniki[p].map((s) => [s.id, s])) }
  function zmien(nowe, w = null) { cofka.push(wpisy); wpisy = nowe.map((x, i) => [x, i]).sort(([a, i], [b, j]) => a.d - b.d || i - j).map(([x]) => x); wybrany = w; wybor = null; rysuj() }
  const podmien = (w, co) => { const n = { ...w, ...co }; zmien(wpisy.map((x) => (x === w ? n : x)), n) }
  function przesun(w, d) { d = Math.round(d * 100) / 100; if (!Number.isFinite(d) || d === w.d) return rysuj(); if (d < start() || d > wpisy.find((x) => x.t === 24).d) { komunikat('This place is outside the stage.'); return rysuj() } podmien(w, { d }); K.doMetra(naMetr(d), false) }

  function edycja(w) {
    const p = el('input', { type: 'number', step: 'any', value: naMetr(w.d).toFixed(1), ariaLabel: 'Metres from start', onchange: () => przesun(w, naIni(+p.value)) })
    return el('div', { className: 'edycja' }, el('button', { className: 'cichy', textContent: '−', ariaLabel: 'One metre earlier', onclick: () => przesun(w, w.d - 1) }), p, el('button', { className: 'cichy', textContent: '+', ariaLabel: 'One metre later', onclick: () => przesun(w, w.d + 1) }),
      el('button', { className: 'cichy', textContent: 'Change', onclick: () => wybieraj({ w }) }), el('button', { className: 'cichy', textContent: 'Delete', onclick: () => zmien(wpisy.filter((x) => x !== w)) }))
  }
  function rysuj() {
    $('.szukaj').hidden = !wybor; $('header').hidden = !!wybor
    if (wybor) return rysujWybor()
    const y = lista.scrollTop; wiersze = wpisy.map((w) => {
      const zd = ZDARZENIA.includes(w.t), li = el('li', { className: zd ? 'zdarzenie' : '' }, el('button', { onclick: () => { wybrany = wybrany === w ? null : w; rysuj(); K.doMetra(naMetr(w.d), false) } }, el('span', { textContent: pl(naMetr(w.d)) }), el('b', { textContent: nazwa(w) }), el('small', { textContent: [slow.get(w.t)?.kat, w.f && 'with modifier'].filter(Boolean).join(', ') })))
      if (w === wybrany) { li.classList.add('wybrany'); if (!zd) li.append(edycja(w)) }
      return li
    })
    lista.className = ''; lista.replaceChildren(...wiersze); lista.scrollTop = y; biezacy = -1
    const zm = zmiany(), inny = dane.plik !== dane.najnowszy, nowe = dane.doZapisu || inny; plik.disabled = zm || zapisuje; plik.title = zm ? 'Save or undo your changes first' : nowe ? 'Distances are fitted to the current start and finish' : ''; $('.zapisz').textContent = nowe ? 'Use in build' : 'Save notes'
    $('[role=status]').textContent = zapisuje ? 'Saving…' : zm ? 'Unsaved changes' : `${wpisy.filter((w) => !ZDARZENIA.includes(w.t)).length} commands${nowe ? ', not saved for the build' : ''}`; $('.zapisz').disabled = !(zm || nowe) || zapisuje; $('.cofnij').disabled = !cofka.length || zapisuje; P.classList.toggle('zmieniony', zm)
    zdejmij()
    for (let i = 0; i < wpisy.length;) {   // calls a few metres apart are read in one go, so they share a label
      const gr = [wpisy[i++]]; while (i < wpisy.length && wpisy[i].d - gr[0].d < 8) gr.push(wpisy[i++])
      const m = naMetr(gr[0].d), p = L.wMetrze(m).p, w = gr.find((x) => !ZDARZENIA.includes(x.t)); if (!w) continue
      znacznik([p[0], p[1], p[2] + 0.05], el('button', { className: `komenda${gr.includes(wybrany) ? ' wybrany' : ''}`, textContent: gr.filter((x) => !ZDARZENIA.includes(x.t)).map(nazwa).join(' · '), onclick: () => { wybrany = w; wybor = null; rysuj(); if (P.hidden) otworz(); pokaz(wpisy.indexOf(w)) } }), { opis: m, dal: 230, x: 0, y: -100 }).e.style.zIndex = -i   // a nearer call above a farther one
    }
    K.odrysuj()
  }
  const pokaz = (i) => { const e = wiersze[i]; if (!e || wybor) return; const a = e.offsetTop - lista.offsetTop, b = a + e.offsetHeight; if (a < lista.scrollTop + 40 || b > lista.scrollTop + lista.clientHeight - 40) lista.scrollTop = a - lista.clientHeight / 2 }

  function wybieraj(co) { wybor = co; szukaj.value = ''; rysuj(); lista.scrollTop = 0; szukaj.focus() }
  function rysujWybor() {
    const slowa = prosty(szukaj.value).split(/\s+/).filter(Boolean), ile = new Map(); for (const w of wpisy) ile.set(w.t, (ile.get(w.t) ?? 0) + 1)
    const pasuje = (s) => { const t = prosty(`${s.nazwa} ${s.kat}`); return slowa.every((x) => t.includes(x)) }, wszystkie = [...slow.values()].filter((s) => s.kat && pasuje(s)), grupy = new Map()
    const uzyte = wszystkie.filter((s) => ile.has(s.id)).sort((a, b) => ile.get(b.id) - ile.get(a.id)); if (uzyte.length) grupy.set('Used in these notes', uzyte)
    for (const s of wszystkie) if (!ile.has(s.id)) grupy.set(s.kat, [...(grupy.get(s.kat) ?? []), s])
    lista.className = 'wyniki'
    lista.replaceChildren(...(grupy.size ? [...grupy].flatMap(([k, l]) => [el('h2', { textContent: k }), ...l.map((s) => el('li', {}, el('button', { textContent: s.nazwa, title: `${s.kat}, number ${s.id}`, onclick: () => wez(s) })))]) : [el('p', { textContent: 'The codriver has no such command.' })]))
  }
  function wez(s) {
    if (wybor.w) return podmien(wybor.w, { t: s.id, f: s.id === wybor.w.t ? wybor.w.f : 0 })   // the meaning of the flag depends on the call, so it does not move to another one
    const w = { t: s.id, d: naIni(wybor.m), f: 0 }; zmien([...wpisy, w], w); pokaz(wpisy.indexOf(w))
  }
  szukaj.oninput = () => { if (wybor) rysujWybor() }; $('.szukaj button').onclick = () => { wybor = null; rysuj() }
  P.addEventListener('keydown', (e) => { if (e.key === 'Escape' && wybor) { e.stopPropagation(); e.preventDefault(); wybor = null; rysuj() } else if (e.key === 'Enter' && e.target === szukaj) lista.querySelector('button')?.click() })
  $('.dodaj').onclick = () => { if (K.s.gra) K.graj(); wybieraj({ m: Math.max(0, Math.min(K.metr(), naMetr(wpisy.find((w) => w.t === 24).d))) }) }
  $('.cofnij').onclick = () => { wpisy = cofka.pop(); wybrany = wybor = null; rysuj() }
  $('.zapisz').onclick = probuj(async () => {
    zapisuje = true; P.inert = true
    try { przyjmij(await api('opis', 'PUT', { baza: dane.najnowszy, z: dane.plik, wpisy })); komunikat(`Saved ${dane.plik}. The next build will use this file.`) } finally { zapisuje = false; P.inert = false; rysuj() }
  })
  addEventListener('beforeunload', (e) => { if (zmiany()) e.preventDefault() })
  const wczytaj = probuj(async (p) => { try { przyjmij(await api(p ? `opis?plik=${encodeURIComponent(p)}` : 'opis')) } catch (e) { if (dane) plik.value = dane.plik; throw e } })
  plik.onchange = () => wczytaj(plik.value)
  pilot.onchange = () => { mow(pilot.value); zapamietaj({ pilot: pilot.value }); rysuj() }
  probuj(async () => {
    slowniki = await api('piloci'); const p = Object.keys(slowniki)
    pilot.replaceChildren(...p.map((n) => el('option', { textContent: n }))); mow([pamiec.pilot, p[0]].find((n) => p.includes(n))); await wczytaj()
  })()

  return {
    zmiany,
    sprawdz(nowy) { if (dane && nowy && nowy !== dane.wersja && !zmiany() && !zapisuje) wczytaj(dane.plik === dane.najnowszy ? null : dane.plik) },
    klatka(m) {
      if (!dane || wybor || P.hidden) return
      const i = wpisy.findLastIndex((w) => naMetr(w.d) <= m + 0.6); if (i === biezacy) return
      wiersze[biezacy]?.classList.remove('teraz'); wiersze[i]?.classList.add('teraz'); biezacy = i; pokaz(i)
    },
  }
}
