// Build panel: buttons of the build tasks, state and log. The server runs them (build.mjs), the list comes from tools/build.json of the project.
const ODSWIEZ = { id: 'odswiez', nazwa: 'Refresh preview', opis: 'Shows the current Blender scene here. About 15 s.', grupa: 'view' }
// The group titles say what replaces what: without them the list looked like steps to click one after another.
const GRUPY = [['scene', 'Scene changed? Pick one'], ['game', 'Files for the game: pick one, then Zip'], ['view', 'This view']]
const WYNIK = { ok: 'done', testy: 'finished, some checks failed', blad: 'failed', stop: 'stopped, files may be half built' }

export function panelBudowy({ el, api, probuj, komunikat, odswiez }) {
  const P = document.querySelector('#budowa'), guzik = document.querySelector('[data-panel=budowa]')
  const zmienia = (id) => !!s?.zadania.find((z) => z.id === id)?.zmienia
  let s = null, bylo = null, czyta = false, wczytuje = false
  const czas = (ms) => (ms < 6e4 ? `${Math.max(0, Math.round(ms / 1000))} s` : `${Math.round(ms / 6e4)} min`)

  // The second click confirms, as when deleting a note.
  function pewnie(b, pytanie, f) {
    const napis = b.textContent; let t
    const cofnij = () => { clearTimeout(t); b.classList.remove('pewne'); b.textContent = napis }
    b.onblur = cofnij
    b.onclick = () => { if (pytanie && !b.classList.contains('pewne')) { b.classList.add('pewne'); b.textContent = pytanie; t = setTimeout(cofnij, 5000); return } cofnij(); f() }
  }

  const info = el('p', { className: 'info', role: 'status', textContent: 'Checking…' }), lista = el('div'); let wiersze = {}, znane = ''
  function wiersz({ id, nazwa, opis, zmienia, wersja: zWersja }) {
    const slowo = id === 'odswiez' ? 'Refresh' : 'Run', b = el('button', { className: 'cichy', textContent: slowo, ariaLabel: `${slowo}: ${nazwa}` }), p = el('p', { textContent: opis })
    const wersja = zWersja && el('input', { type: 'text', placeholder: '0.19.0', ariaLabel: `${nazwa}: version`, autocomplete: 'off', spellcheck: false, size: 7, onkeydown: (e) => { if (e.key === 'Enter') b.click() } })
    pewnie(b, zmienia && 'Overwrites model/. Sure?', probuj(async () => {
      if (id === 'odswiez') return odswiez()
      try { rysuj(await api('budowa', 'POST', { zadanie: id, ...(wersja && { wersja: wersja.value.trim() }) })) } catch (e) { odczyt(); throw e }
    }))
    return { w: el('li', {}, el('div', {}, el('strong', { textContent: nazwa }), p), ...(wersja ? [wersja] : []), b), b, p, opis, zWersja }
  }
  function zadania(z) {   // rows are made anew only when the recipe changes, so a typed version stays
    const klucz = JSON.stringify(z); if (klucz === znane) return
    znane = klucz; const w = [...z, ODSWIEZ].map((x) => [x, wiersz(x)]); wiersze = Object.fromEntries(w.map(([x, y]) => [x.id, y]))
    lista.replaceChildren(...GRUPY.map(([g, nazwa]) => [nazwa, w.filter(([x]) => x.grupa === g)]).filter(([, x]) => x.length).map(([nazwa, x]) => el('div', { className: 'grupa' }, el('h3', { textContent: nazwa }), el('ul', { className: 'zadania' }, ...x.map(([, y]) => y.w)))))
  }
  const tytul = el('strong'), stop = el('button', { className: 'cichy', textContent: 'Stop' }), uwagi = el('ul'), krok = el('p', { className: 'krok' }), log = el('pre', { tabIndex: 0, ariaLabel: 'Build log' }), gdzie = el('code')
  pewnie(stop, 'Stop the build?', probuj(async () => rysuj(await api('budowa', 'DELETE'))))
  const wynik = el('section', { hidden: true }, el('header', {}, tytul, stop), uwagi, krok, log, gdzie)
  P.append(info, wynik, lista); zadania([])

  function rysuj(n) {
    s = n; const { teraz, ostatnie, obca } = s, z = teraz ?? ostatnie
    zadania(s.zadania)
    info.textContent = s.brak ?? (obca ? `${obca} is running outside the preview. Builds are locked until it ends.` : ''); info.hidden = !info.textContent
    for (const [id, w] of Object.entries(wiersze)) {
      w.b.disabled = id === 'odswiez' ? wczytuje || !!teraz && zmienia(teraz.id) : !!(teraz || obca)
      if (w.zWersja) w.p.textContent = `${w.opis}${s.paczka ? ` Latest: ${s.paczka}.` : ''}`
    }
    guzik.classList.toggle('trwa', !!teraz)
    wynik.hidden = !z; if (!z) return
    wynik.dataset.wynik = z.wynik ?? 'trwa'; stop.hidden = !teraz
    tytul.textContent = `${z.nazwa}: ${teraz ? 'running' : WYNIK[z.wynik]}, ${czas((z.do ?? Date.now()) - z.od)}`
    uwagi.replaceChildren(...(z.uwagi ?? []).map((t) => el('li', { textContent: t }))); krok.textContent = z.krok; krok.hidden = !z.krok
    const dol = log.scrollHeight - log.scrollTop - log.clientHeight < 20
    if (log.textContent !== z.log) { log.textContent = z.log; if (dol) log.scrollTop = log.scrollHeight }
    log.hidden = !z.log; gdzie.textContent = z.katalog
  }
  async function odczyt() { if (czyta) return; czyta = true; try { rysuj(await api('budowa')) } catch { info.hidden = false; info.textContent = 'No connection to the server. Start rbr_preview.py again.' } finally { czyta = false } }
  setInterval(() => { if (!P.hidden && !document.hidden) odczyt() }, 2000)
  odczyt()
  return {
    odczyt,
    // Called on every state read, also when the panel is closed.
    async sprawdz(stan) {
      wczytuje = stan.trwa; const trwa = stan.budowa.trwa?.id ?? null, id = bylo; bylo = trwa; guzik.classList.toggle('trwa', !!trwa)
      if (id && !trwa) { await odczyt(); const o = s?.ostatnie; if (o?.id === id) komunikat(`${o.nazwa}: ${WYNIK[o.wynik]}`) }
    },
    zmieniaScene: (stan) => !!stan.budowa?.trwa?.zmienia,
  }
}
