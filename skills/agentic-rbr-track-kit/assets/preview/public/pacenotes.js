// Codriver notes panel. The codriver changes only the names of the calls; the file changes the calls. The build always takes the newest saved file. Metres on screen run along the line from the start; the ini holds the distance of the game, so both are converted between start and finish.
const EVENTS = [21, 22, 23, 24]
const fold = (t) => t.toLowerCase().replaceAll('ł', 'l').normalize('NFD').replace(/\p{M}/gu, '')

export function pacenotesPanel({ el, api, attempt, toast, num, L, K, marker, open, clearMarkers, memory, remember }) {
  const P = document.querySelector('#pacenotes'), $ = (q) => P.querySelector(q), list = $('ol'), codriver = $('.codriver'), file = $('.file'), search = $('.search input')
  let data, dictionaries = {}, calls = new Map(), entries = [], undoStack = [], savedText = '', selected = null, picking = null, rows = [], current = -1, saving = false
  const start = () => data.entries.find((w) => w.t === 21).d, scale = () => L.finish / (data.entries.find((w) => w.t === 22).d - start())
  const toStageMetre = (d) => (d - start()) * scale(), toIniDistance = (m) => Math.round((m / scale() + start()) * 100) / 100
  const name = (w) => calls.get(w.t)?.name ?? `Unknown command ${w.t}`, changes = () => !!data && JSON.stringify(entries) !== savedText

  function accept(d) { data = d; file.replaceChildren(...d.files.map((f) => el('option', { value: f, textContent: f === d.newest && !d.needsSave ? `${f} (used by the build)` : f }))); file.value = d.file; entries = d.entries; savedText = JSON.stringify(entries); undoStack = []; selected = picking = null; draw() }
  function setCodriver(p) { codriver.value = p; calls = new Map(dictionaries[p].map((s) => [s.id, s])) }
  function change(updated, w = null) { undoStack.push(entries); entries = updated.map((x, i) => [x, i]).sort(([a, i], [b, j]) => a.d - b.d || i - j).map(([x]) => x); selected = w; picking = null; draw() }
  const replaceEntry = (w, patch) => { const n = { ...w, ...patch }; change(entries.map((x) => (x === w ? n : x)), n) }
  function move(w, d) { d = Math.round(d * 100) / 100; if (!Number.isFinite(d) || d === w.d) return draw(); if (d < start() || d > entries.find((x) => x.t === 24).d) { toast('This place is outside the stage.'); return draw() } replaceEntry(w, { d }); K.toMetre(toStageMetre(d), false) }

  function edit(w) {
    const p = el('input', { type: 'number', step: 'any', value: toStageMetre(w.d).toFixed(1), ariaLabel: 'Metres from start', onchange: () => move(w, toIniDistance(+p.value)) })
    return el('div', { className: 'edit' }, el('button', { className: 'quiet', textContent: '−', ariaLabel: 'One metre earlier', onclick: () => move(w, w.d - 1) }), p, el('button', { className: 'quiet', textContent: '+', ariaLabel: 'One metre later', onclick: () => move(w, w.d + 1) }),
      el('button', { className: 'quiet', textContent: 'Change', onclick: () => pick({ w }) }), el('button', { className: 'quiet', textContent: 'Delete', onclick: () => change(entries.filter((x) => x !== w)) }))
  }
  function draw() {
    $('.search').hidden = !picking; $('header').hidden = !!picking
    if (picking) return drawPicker()
    const y = list.scrollTop; rows = entries.map((w) => {
      const isEvent = EVENTS.includes(w.t), li = el('li', { className: isEvent ? 'event' : '' }, el('button', { onclick: () => { selected = selected === w ? null : w; draw(); K.toMetre(toStageMetre(w.d), false) } }, el('span', { textContent: num(toStageMetre(w.d)) }), el('b', { textContent: name(w) }), el('small', { textContent: [calls.get(w.t)?.category, w.f && 'with modifier'].filter(Boolean).join(', ') })))
      if (w === selected) { li.classList.add('selected'); if (!isEvent) li.append(edit(w)) }
      return li
    })
    list.className = ''; list.replaceChildren(...rows); list.scrollTop = y; current = -1
    const dirty = changes(), other = data.file !== data.newest, updated = data.needsSave || other; file.disabled = dirty || saving; file.title = dirty ? 'Save or undo your changes first' : updated ? 'Distances are fitted to the current start and finish' : ''; $('.save').textContent = updated ? 'Use in build' : 'Save notes'
    $('[role=status]').textContent = saving ? 'Saving…' : dirty ? 'Unsaved changes' : `${entries.filter((w) => !EVENTS.includes(w.t)).length} commands${updated ? ', not saved for the build' : ''}`; $('.save').disabled = !(dirty || updated) || saving; $('.undo').disabled = !undoStack.length || saving; P.classList.toggle('changed', dirty)
    clearMarkers()
    for (let i = 0; i < entries.length;) {   // calls a few metres apart are read in one go, so they share a label
      const group = [entries[i++]]; while (i < entries.length && entries[i].d - group[0].d < 8) group.push(entries[i++])
      const m = toStageMetre(group[0].d), p = L.atMetre(m).p, w = group.find((x) => !EVENTS.includes(x.t)); if (!w) continue
      marker([p[0], p[1], p[2] + 0.05], el('button', { className: `call${group.includes(selected) ? ' selected' : ''}`, textContent: group.filter((x) => !EVENTS.includes(x.t)).map(name).join(' · '), onclick: () => { selected = w; picking = null; draw(); if (P.hidden) open(); show(entries.indexOf(w)) } }), { pacenotes: m, dist: 230, x: 0, y: -100 }).e.style.zIndex = -i   // a nearer call above a farther one
    }
    K.redraw()
  }
  const show = (i) => { const e = rows[i]; if (!e || picking) return; const a = e.offsetTop - list.offsetTop, b = a + e.offsetHeight; if (a < list.scrollTop + 40 || b > list.scrollTop + list.clientHeight - 40) list.scrollTop = a - list.clientHeight / 2 }

  function pick(patch) { picking = patch; search.value = ''; draw(); list.scrollTop = 0; search.focus() }
  function drawPicker() {
    const words = fold(search.value).split(/\s+/).filter(Boolean), count = new Map(); for (const w of entries) count.set(w.t, (count.get(w.t) ?? 0) + 1)
    const matches = (s) => { const t = fold(`${s.name} ${s.category}`); return words.every((x) => t.includes(x)) }, all = [...calls.values()].filter((s) => s.category && matches(s)), groups = new Map()
    const used = all.filter((s) => count.has(s.id)).sort((a, b) => count.get(b.id) - count.get(a.id)); if (used.length) groups.set('Used in these notes', used)
    for (const s of all) if (!count.has(s.id)) groups.set(s.category, [...(groups.get(s.category) ?? []), s])
    list.className = 'results'
    list.replaceChildren(...(groups.size ? [...groups].flatMap(([k, l]) => [el('h2', { textContent: k }), ...l.map((s) => el('li', {}, el('button', { textContent: s.name, title: `${s.category}, number ${s.id}`, onclick: () => take(s) })))]) : [el('p', { textContent: 'The codriver has no such command.' })]))
  }
  function take(s) {
    if (picking.w) return replaceEntry(picking.w, { t: s.id, f: s.id === picking.w.t ? picking.w.f : 0 })   // the meaning of the flag depends on the call, so it does not move to another one
    const w = { t: s.id, d: toIniDistance(picking.m), f: 0 }; change([...entries, w], w); show(entries.indexOf(w))
  }
  search.oninput = () => { if (picking) drawPicker() }; $('.search button').onclick = () => { picking = null; draw() }
  P.addEventListener('keydown', (e) => { if (e.key === 'Escape' && picking) { e.stopPropagation(); e.preventDefault(); picking = null; draw() } else if (e.key === 'Enter' && e.target === search) list.querySelector('button')?.click() })
  $('.add').onclick = () => { if (K.s.playing) K.play(); pick({ m: Math.max(0, Math.min(K.metre(), toStageMetre(entries.find((w) => w.t === 24).d))) }) }
  $('.undo').onclick = () => { entries = undoStack.pop(); selected = picking = null; draw() }
  $('.save').onclick = attempt(async () => {
    saving = true; P.inert = true
    try { accept(await api('pacenotes', 'PUT', { base: data.newest, from: data.file, entries })); toast(`Saved ${data.file}. The next build will use this file.`) } finally { saving = false; P.inert = false; draw() }
  })
  addEventListener('beforeunload', (e) => { if (changes()) e.preventDefault() })
  const load = attempt(async (p) => { try { accept(await api(p ? `pacenotes?file=${encodeURIComponent(p)}` : 'pacenotes')) } catch (e) { if (data) file.value = data.file; throw e } })
  file.onchange = () => load(file.value)
  codriver.onchange = () => { setCodriver(codriver.value); remember({ codriver: codriver.value }); draw() }
  attempt(async () => {
    dictionaries = await api('codrivers'); const p = Object.keys(dictionaries)
    codriver.replaceChildren(...p.map((n) => el('option', { textContent: n }))); setCodriver([memory.codriver, p[0]].find((n) => p.includes(n))); await load()
  })()

  return {
    changes,
    check(latest) { if (data && latest && latest !== data.version && !changes() && !saving) load(data.file === data.newest ? null : data.file) },
    frame(m) {
      if (!data || picking || P.hidden) return
      const i = entries.findLastIndex((w) => toStageMetre(w.d) <= m + 0.6); if (i === current) return
      rows[current]?.classList.remove('now'); rows[i]?.classList.add('now'); current = i; show(i)
    },
  }
}
