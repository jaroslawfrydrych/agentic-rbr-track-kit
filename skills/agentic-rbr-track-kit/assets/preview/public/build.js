// Build panel: buttons of the build tasks, state and log. The server runs them (build.mjs), the list comes from tools/build.json of the project.
const REFRESH = { id: 'refresh', name: 'Refresh preview', about: 'Shows the current Blender scene here. About 15 s.', group: 'view' }
// The group titles say what replaces what: without them the list looked like steps to click one after another.
const GROUPS = [['scene', 'Scene changed? Pick one'], ['game', 'Files for the game: pick one, then Zip'], ['view', 'This view']]
const RESULT = { ok: 'done', checks: 'finished, some checks failed', error: 'failed', stop: 'stopped, files may be half built' }

export function buildPanel({ el, api, attempt, toast, refresh }) {
  const P = document.querySelector('#build'), button = document.querySelector('[data-panel=build]')
  const overwrites = (id) => !!s?.tasks.find((z) => z.id === id)?.overwrites
  let s = null, was = null, reading = false, loadingScene = false
  const duration = (ms) => (ms < 6e4 ? `${Math.max(0, Math.round(ms / 1000))} s` : `${Math.round(ms / 6e4)} min`)

  // The second click confirms, as when deleting a note.
  function askTwice(b, question, f) {
    const label = b.textContent; let t
    const reset = () => { clearTimeout(t); b.classList.remove('sure'); b.textContent = label }
    b.onblur = reset
    b.onclick = () => { if (question && !b.classList.contains('sure')) { b.classList.add('sure'); b.textContent = question; t = setTimeout(reset, 5000); return } reset(); f() }
  }

  const info = el('p', { className: 'info', role: 'status', textContent: 'Checking…' }), list = el('div'); let rows = {}, known = ''
  function row({ id, name, about, overwrites, version: hasVersion }) {
    const word = id === 'refresh' ? 'Refresh' : 'Run', b = el('button', { className: 'quiet', textContent: word, ariaLabel: `${word}: ${name}` }), p = el('p', { textContent: about })
    const version = hasVersion && el('input', { type: 'text', placeholder: '0.19.0', ariaLabel: `${name}: version`, autocomplete: 'off', spellcheck: false, size: 7, onkeydown: (e) => { if (e.key === 'Enter') b.click() } })
    askTwice(b, overwrites && 'Overwrites model/. Sure?', attempt(async () => {
      if (id === 'refresh') return refresh()
      try { draw(await api('build', 'POST', { task: id, ...(version && { version: version.value.trim() }) })) } catch (e) { readState(); throw e }
    }))
    return { w: el('li', {}, el('div', {}, el('strong', { textContent: name }), p), ...(version ? [version] : []), b), b, p, about, hasVersion }
  }
  function tasks(z) {   // rows are made anew only when the recipe changes, so a typed version stays
    const key = JSON.stringify(z); if (key === known) return
    known = key; const w = [...z, REFRESH].map((x) => [x, row(x)]); rows = Object.fromEntries(w.map(([x, y]) => [x.id, y]))
    list.replaceChildren(...GROUPS.map(([g, name]) => [name, w.filter(([x]) => x.group === g)]).filter(([, x]) => x.length).map(([name, x]) => el('div', { className: 'group' }, el('h3', { textContent: name }), el('ul', { className: 'tasks' }, ...x.map(([, y]) => y.w)))))
  }
  const title = el('strong'), stop = el('button', { className: 'quiet', textContent: 'Stop' }), notes = el('ul'), step = el('p', { className: 'step' }), log = el('pre', { tabIndex: 0, ariaLabel: 'Build log' }), where = el('code')
  askTwice(stop, 'Stop the build?', attempt(async () => draw(await api('build', 'DELETE'))))
  const result = el('section', { hidden: true }, el('header', {}, title, stop), notes, step, log, where)
  P.append(info, result, list); tasks([])

  function draw(n) {
    s = n; const { now, last, foreign } = s, z = now ?? last
    tasks(s.tasks)
    info.textContent = s.missing ?? (foreign ? `${foreign} is running outside the preview. Builds are locked until it ends.` : ''); info.hidden = !info.textContent
    for (const [id, w] of Object.entries(rows)) {
      w.b.disabled = id === 'refresh' ? loadingScene || !!now && overwrites(now.id) : !!(now || foreign)
      if (w.hasVersion) w.p.textContent = `${w.about}${s.latest ? ` Latest: ${s.latest}.` : ''}`
    }
    button.classList.toggle('running', !!now)
    result.hidden = !z; if (!z) return
    result.dataset.result = z.result ?? 'running'; stop.hidden = !now
    title.textContent = `${z.name}: ${now ? 'running' : RESULT[z.result]}, ${duration((z.end ?? Date.now()) - z.start)}`
    notes.replaceChildren(...(z.notes ?? []).map((t) => el('li', { textContent: t }))); step.textContent = z.step; step.hidden = !z.step
    const atBottom = log.scrollHeight - log.scrollTop - log.clientHeight < 20
    if (log.textContent !== z.log) { log.textContent = z.log; if (atBottom) log.scrollTop = log.scrollHeight }
    log.hidden = !z.log; where.textContent = z.folder
  }
  async function readState() { if (reading) return; reading = true; try { draw(await api('build')) } catch { info.hidden = false; info.textContent = 'No connection to the server. Start rbr_preview.py again.' } finally { reading = false } }
  setInterval(() => { if (!P.hidden && !document.hidden) readState() }, 2000)
  readState()
  return {
    readState,
    // Called on every state read, also when the panel is closed.
    async check(state) {
      loadingScene = state.running; const running = state.build.running?.id ?? null, id = was; was = running; button.classList.toggle('running', !!running)
      if (id && !running) { await readState(); const o = s?.last; if (o?.id === id) toast(`${o.name}: ${RESULT[o.result]}`) }
    },
    changesScene: (state) => !!state.build?.running?.overwrites,
  }
}
