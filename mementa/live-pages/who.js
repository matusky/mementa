// The page "Who is this?": a face, the likeliest three with their picture, everybody else, somebody new; and the people with their names.
// The program behind it answers POST state, answer, new, back, name, tie, say, iam (live.py). Every answer is kept at once.
// Only the person who added the pictures gets the page with the faces (live/who/). The page live/people/ is this file too, without a face that has no name.
'use strict'
const main = document.getElementById('main'), key = document.querySelector('meta[name=key]').content
let Z, P = new Map, now = 0, note = null, busy = false

const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e }
const add = (e, ...l) => { e.append(...l.filter(Boolean)); return e }
const button = (text, go, cls) => { const b = el('button', cls, text); b.type = 'button'; b.onclick = go; return b }
const file = src => typeof src === 'string' ? src : src[0]
function picture(src, alt = '') {      // a file, or [file, left, top, width, height]: that part of it
  const i = el('img'); i.src = file(src); i.alt = alt; if (typeof src === 'string') return i
  const [, x, y, w, h] = src; Object.assign(i.style, { width: 100 / w + '%', height: 100 / h + '%', left: -x / w * 100 + '%', top: -y / h * 100 + '%' }); return add(el('span', 'crop'), i)
}
const label = (text, field) => add(el('label', '', text), field)
const plural = (n, one, many = one + 's') => `${n} ${n === 1 ? one : many}`

async function ask(what, o = {}) {
  let me; try { me = localStorage.getItem('who-looks') } catch { }
  const r = await fetch(what, { method: 'POST', headers: { 'content-type': 'application/json', 'X-Who': key, 'X-Mementa': key }, body: JSON.stringify({ ...o, ...(me ? { me } : {}) }) })
  if (r.status === 403) { location.reload(); throw Error('One moment.') }
  const a = await r.json().catch(() => ({})); if (!r.ok) throw Error(a.error || 'Not saved. Please try again.'); return a
}
function take(o) {      // what is new since the last answer
  if (o.people) { Z.people = o.people; P = new Map(o.people.map(p => [p.id, p])) }
  if (o.cards) for (const c of Z.cards) if (o.cards[c.id]) Object.assign(c, o.cards[c.id])
  for (const k of ['answers', 'ask', 'added']) if (o[k]) Z[k] = o[k]
}
async function save(what, o, then) {
  if (busy) return; busy = true
  try { const a = await ask(what, o); take(a); busy = false; then(a) } catch (e) { const w = document.getElementById('wrong'); if (w) { w.textContent = e.message; w.scrollIntoView({ block: 'nearest' }) } }
  busy = false
}
const wrong = () => { const e = el('p', 'wrong'); e.id = 'wrong'; e.setAttribute('role', 'alert'); return e }
const clear = () => { main.textContent = ''; scrollTo(0, 0) }

// ---- one person: the small picture nearest to the year, the large name, the full name and the relation under it ----
function face(p, year) {
  const l = p.pics || []; if (!l.length) return el('span', 'letter', (p.call || '?').trim()[0].toUpperCase())
  return picture(l.reduce((a, b) => year && Math.abs((b[1] || 9999) - year) < Math.abs((a[1] || 9999) - year) ? b : a)[0])
}
const under = p => [p.full !== p.call && p.full, p.line || p.hint].filter(Boolean).join(', ')
function row(p, go, { year, why, cls = '' } = {}) {
  const b = button('', go, 'person ' + cls), t = add(el('span'), el('b', '', p.call), under(p) && el('small', '', under(p)), why?.length && el('small', 'why', why.join('; ')))
  return add(b, face(p, year), t)
}

// ---- the questions ----
const SEE = 9      // faces that stand there at once; the others come with "See all"
const openOnes = () => Z.cards.filter(c => !Z.answers[c.id]).length
const next = (from = now + 1) => { const n = Z.cards.length; for (let k = 0; k < n; k++) if (!Z.answers[Z.cards[(from + k) % n].id]) return (from + k) % n; return -1 }
const go = n => { if (n < 0) return overview(); now = n; question() }
/** after a name: first the groups that are like the one that just got it */
const after = p => { const n = p ? Z.cards.findIndex(c => !Z.answers[c.id] && c.ask === p) : -1; return n >= 0 ? n : next() }
const answer = (c, a, who) => save('answer', { g: c.id, a, who, ...(c.out?.size && a !== 'split' ? { out: [...c.out].map(n => c.at ? c.at[n] : n).join(',') } : {}) }, () => {
  const n = (c.n || c.faces.length) - (c.out?.size || 0), back = () => save('answer', { g: c.id, a: 'open' }, () => { note = null; now = Z.cards.indexOf(c); question() })
  if (a === 'split') return again('In smaller groups now.', c.id)
  note = { text: `${a === 'who' ? P.get(who).call : a === 'nobody' ? 'Not in the family' : 'Not sure'}: ${plural(n, 'face')}`, back }; go(after(who))
})
/** a group became several: the page needs the new ones */
async function again(text, g) { const Y = Z; try { Z = await ask('state'); take(Z); note = { text, back: () => save('answer', { g, a: 'open' }, () => again('', null)) }; if (!text) note = null; go(next(0) < 0 ? -1 : Z.cards.findIndex(c => !Z.answers[c.id])) } catch { Z = Y; location.reload() } }
function head(left, ...right) { const t = add(el('div', 'top'), el('span', 'soft', left), add(el('span'), ...right)); main.append(t) }
function told() { if (note) main.append(add(el('div', 'bar'), el('span', '', note.text), button('Take back', note.back, 'quiet'))) }

function question() {
  clear(); const c = Z.cards[now], a = Z.answers[c.id], yes = p => () => answer(c, 'who', p)
  const sure = !a && !c.other && c.ask && P.get(c.ask), many = Z.split && c.faces.length > 1 && !a, show = c.whole ? c.faces : c.faces.slice(0, SEE)
  head(`${openOnes()} open`, button('People', people), button('Stop here', overview)); told()
  const f = el('div', 'faces' + (c.faces.length > 4 ? ' many' : { 1: ' one', 3: ' three' }[c.faces.length] || '')); show.forEach((x, n) => f.append(many ? other(c, x, n) : picture(x, `Picture ${n + 1} of the same face`)))
  const more = c.faces.length > show.length && button(`See all ${c.faces.length}`, () => { c.whole = true; question() }, 'quiet')
  main.append(el('h1', '', sure ? `Is this ${sure.call}?` : 'Who is this?'), f, add(el('p', 'soft tip'), el('span', '', c.line + (many ? ' · Tap a face that is somebody else' : '')), more))
  if (sure) {      // the program thinks so; nothing is written before somebody says yes
    main.append(add(el('div', 'end'), wrong(), el('p', 'soft', [under(sure), 'The face looks like theirs. Only you can say.'].filter(Boolean).join('. ')), button(`Yes, ${sure.call}`, yes(sure.id), 'go'), button('No, somebody else', () => { c.other = true; question() }), add(el('div', 'pair'), button('Not sure', () => answer(c, 'unknown')), button('Not one person', () => answer(c, 'split')))))
    return
  }
  const l = el('div', 'list'); (c.other ? c.top.filter(t => t[0] !== c.ask) : c.top).forEach(([i, why], n) => l.append(row(P.get(i), yes(i), { year: c.year, why, cls: (n === 0 && c.strong ? 'best ' : '') + (a?.[1] === i ? 'said' : '') })))
  if (a?.[0] === 'who' && !c.top.some(t => t[0] === a[1]) && P.has(a[1])) l.prepend(row(P.get(a[1]), yes(a[1]), { year: c.year, why: ['your answer'], cls: 'said' }))
  main.append(l); const e = el('div', 'end')
  add(e, wrong(), button(c.top.length ? 'Somebody else' : 'Choose who it is', () => choose(c), c.top.length ? '' : 'go'), add(el('div', many && c.faces.length > 2 ? 'pair three' : 'pair'), many && c.faces.length > 2 && button('Not one person', () => answer(c, 'split')), button('Not sure', () => answer(c, 'unknown'), a?.[0] === 'unknown' ? 'go' : ''), button('Skip', () => { note = null; go(next()) })))
  main.append(e); const n = next(); if (n >= 0) for (const x of Z.cards[n].faces.slice(0, SEE)) new Image().src = file(x)
}

function other(c, x, n) {      // where the program can take a face out of the group (Mementa)
  c.out ||= new Set(); const b = add(button('', () => { if (c.out.has(n)) c.out.delete(n); else if (c.out.size < c.faces.length - 1) c.out.add(n); const o = c.out.has(n); b.className = o ? 'out' : ''; b.setAttribute('aria-pressed', o) }), picture(x, `Picture ${n + 1}: press if it is somebody else`)); b.className = c.out.has(n) ? 'out' : ''; b.setAttribute('aria-pressed', c.out.has(n)); return b
}
function choose(c, find = '') {
  clear(); const pick = p => () => answer(c, 'who', p.id), all = [...c.top.map(t => t[0]), ...c.rest.map(n => Z.people[n].id)]
  head('', button('Back', question)); const s = el('div', 'strip'); c.faces.slice(0, 5).forEach(x => s.append(picture(x)))
  const box = el('input'), out = el('div', 'list'); box.type = 'search'; box.placeholder = 'Find a name'; box.value = find; box.setAttribute('aria-label', 'Find a name'); box.autocomplete = 'off'
  main.append(el('h1', '', 'Who is it?'), s, wrong(), box, out)
  let later = false
  const show = () => {
    out.textContent = ''; const w = fold(box.value).split(/\s+/).filter(Boolean), fits = p => { const t = ' ' + fold([p.call, p.full, p.line, p.hint, ...(p.also || [])].join(' ')); return w.every(x => t.includes(' ' + x)) }
    const why = new Map(c.top), one = i => row(P.get(i), pick(P.get(i)), { year: c.year, why: why.get(i) })
    if (w.length) { const l = Z.people.filter(fits); l.sort((a, b) => (all.indexOf(a.id) + 1 || 999) - (all.indexOf(b.id) + 1 || 999)); add(out, ...l.map(p => add(one(p.id)))); if (!l.length) out.append(el('p', 'soft', 'Nobody has this name yet.')); return }
    add(out, c.top.length && el('h2', '', 'Most likely'), ...c.top.map(t => one(t[0])), c.top.length && el('h2', '', 'Everybody else'), ...c.rest.map(n => one(Z.people[n].id)))
    const in_ = new Set(all), rest = Z.people.filter(p => !in_.has(p.id))
    if (rest.length) out.append(later ? el('h2', '', `Not alive${c.year ? ' in ' + c.year : ''}, or seen beside this face`) : button(`${rest.length} more: not alive${c.year ? ' in ' + c.year : ''}, or seen beside this face`, () => { later = true; show() }, 'quiet')); if (later) add(out, ...rest.map(p => one(p.id)))
  }
  box.oninput = show; show()
  main.append(add(el('div', 'foot'), add(el('div', 'pair'), button('Someone new', () => someone(c, box.value), 'go'), button('Not in the family', () => answer(c, 'nobody')))))
}
const fold = s => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()

// ---- [Greta] is the [cousin] of [Mom] ----
function relation(name, start = {}) {
  const w = el('select'), o = el('select'), who = el('b', '', name() || 'This person'); w.append(new Option('how? (may stay open)', '')); Z.words.forEach(x => w.append(new Option(x, x))); w.value = start.word || ''
  o.append(new Option('whom?', '')); Z.people.filter(p => p.tree && p.id !== start.not).forEach(p => o.append(new Option(p.me ? 'me' : !p.hint && (p.call === p.full || !p.line) ? p.call : `${p.call} (${p.line || p.hint})`, p.id)))
  w.setAttribute('aria-label', 'is the'); o.setAttribute('aria-label', 'of')
  const e = add(el('div', 'said-line'), add(el('span'), who, ' is the'), w, el('span', '', 'of'), o)
  return { e, name: () => { who.textContent = name() || 'This person' }, get: () => ({ word: w.value, of: o.value }), whole: () => !w.value === !o.value }
}
function someone(c, start = '') {
  clear(); head('', button('Back', () => c ? choose(c) : people())); const n = el('input'), k = el('input'); n.value = start; n.autocomplete = k.autocomplete = 'off'; n.autocapitalize = k.autocapitalize = 'words'
  const r = relation(() => n.value.trim()); n.oninput = r.name
  const keep = () => {
    const w = document.getElementById('wrong'); if (!n.value.trim()) { w.textContent = 'A name is needed.'; return n.focus() } if (!r.whole()) { w.textContent = 'Choose both: how, and of whom. Or leave both open.'; return }
    save('new', { name: n.value, call: k.value, ...r.get(), ...(c ? { g: c.id } : {}) }, a => {
      const p = P.get(a.id); note = { text: `${p.call} is in the tree now${c ? ', and named here' : ''}.`, back: () => save('back', { person: a.id }, () => { note = null; c ? (now = Z.cards.indexOf(c), question()) : people() }) }
      c ? go(next()) : people()
    })
  }
  main.append(el('h1', '', 'Someone new'), label('Name', n), label('What you call them, if that is another word', k), r.e, el('p', 'soft', 'Only the name is needed. Nobody in between is made up: what you leave open stays open.'), wrong(),
    add(el('div', 'end'), button(c ? 'Add, and name this face' : 'Add', keep, 'go'))); n.focus()
}

const home = () => Z.home && button(Z.new ? 'New photos' : 'Archive', () => { location.href = Z.home })
function overview() {
  if (!Z.mine) return people()
  clear(); const left = openOnes(), done = Z.cards.length - left; head('', home(), button('People', people)); told()
  if (!Z.cards.length) return add(main, el('h1', '', Z.looking ? 'The faces are being looked for.' : 'No face is waiting for a name.'), el('p', '', Z.looking ? 'A program on this computer is at work. Open this page again in a few minutes.' : 'After you add new photos, their faces wait here. Nobody else is asked about them.'))
  main.append(el('h1', '', left ? `${plural(done, 'face')} done, ${left} open` : 'That is all. Thank you.'), el('p', '', left ? 'You can stop at any time. Every answer is kept.' : ''))
  if (left) main.append(button('Go on', () => go(next(0)), 'go'))
  if (Z.more) main.append(el('p', 'soft', `${plural(Z.more, 'more face')} without a name wait for a later round, most of them seen once.`))
  if (done) { main.append(el('h2', '', 'Your answers'), el('p', 'soft', 'Tap one to change it.')); const g = el('div', 'grid'); Z.cards.forEach((c, n) => { const a = Z.answers[c.id]; if (a) g.append(add(button('', () => go(n)), picture(c.faces[0]), el('span', '', a[0] === 'who' ? P.get(a[1])?.call || '?' : a[0] === 'nobody' ? 'Not in the family' : a[0] === 'split' ? 'Not one person' : 'Not sure'))) }); main.append(g) }
}

// ---- the people ----
function people() {
  clear(); head('', Z.looks && button('Somebody else looks', whoami), Z.mine ? button(Z.cards.length ? 'Faces' : 'Back', () => go(Z.answers[Z.cards[now]?.id] ? next() : Z.cards.length ? now : -1)) : home()); told()
  main.append(el('h1', '', Z.mine ? 'People' : 'People and names')); const q = Z.ask.filter(x => !x.done)
  if (q.length) { main.append(el('h2', '', `${plural(q.length, 'short question')} about names`), wrong()); q.forEach(x => main.append(small(x))) }
  const box = el('input'), out = el('div', 'list'); box.type = 'search'; box.placeholder = 'Find a name'; box.setAttribute('aria-label', 'Find a name')
  const show = () => { out.textContent = ''; const w = fold(box.value).trim(); for (const p of Z.people) if (!w || fold([p.call, p.full, p.line, p.hint, ...(p.also || [])].join(' ')).includes(w)) out.append(row(p, () => person(p))) }
  box.oninput = show; show(); main.append(el('h2', '', 'Everybody'), el('p', 'soft', 'Tap somebody to correct a name.'), box, out, add(el('div', 'foot'), button('Add somebody', () => someone(null), 'go')))
}
function small(q) {
  const b = add(el('div', 'box'), el('p', '', q.text)), say = o => save('say', { q: q.id, ...o }, people)
  if (q.options) add(b, add(el('div', 'pair'), ...q.options.map(x => button(x, () => say({ text: x })))))
  else if (q.kind === 'who') { const s = el('select'); s.append(new Option('Choose', '')); Z.people.filter(p => p.tree).forEach(p => s.append(new Option(p.line || p.hint ? `${p.call} (${p.line || p.hint})` : p.call, p.id))); s.onchange = () => s.value && say({ who: s.value }); s.setAttribute('aria-label', q.text); add(b, s, button('Nobody of these', () => say({ who: '' }), 'quiet')) }
  else { const i = el('input'); i.setAttribute('aria-label', q.text); i.autocapitalize = 'words'; add(b, i, button('Keep', () => i.value.trim() && say({ text: i.value }))) }
  return b
}
function person(p) {
  clear(); head('', button('Back', people)); const c = el('input'), f = el('input'); c.value = p.call; f.value = p.full; c.autocapitalize = f.autocapitalize = 'words'
  const top = add(el('div', 'strip')); (p.pics || []).forEach(x => top.append(picture(x[0]))); const added = Z.added?.includes(p.id)
  main.append(el('h1', '', p.call), top, el('p', 'soft', p.line || (p.tree ? 'How you are related is not known yet.' : 'Not in the family tree.')), label(p.me ? 'Your name here' : 'What you call them', c), label('Full name', f), el('p', 'soft', 'Empty means: made from how you are related.'), wrong(),
    button('Keep', () => save('name', { person: p.id, call: c.value.trim(), full: f.value.trim() }, people), 'go'))
  if (p.tree && !p.line) { const r = relation(() => p.call, { not: p.id }); main.append(el('h2', '', 'How are you related?'), r.e, button('Keep this', () => { const o = r.get(); o.word && o.of ? save('tie', { person: p.id, ...o }, people) : document.getElementById('wrong').textContent = 'Choose both: how, and of whom.' })) }
  if (added) main.append(button('Take this person out again', () => save('back', { person: p.id }, () => { note = null; people() }), 'quiet'))
}

// ---- who looks: only where the program does not know it (Mementa) ----
function whoami() {
  clear(); if (!Z.whoami) head('', button('Back', people)); main.append(el('h1', '', 'Which one are you?'), el('p', 'soft', 'Then the names are the ones that you use: Aunt Rosa for you is Mom for somebody else.'), wrong())
  const l = el('div', 'list'); Z.people.filter(p => p.tree).forEach(p => l.append(row(p, () => looks(p.id)))); const n = el('input'); n.autocomplete = 'name'; n.autocapitalize = 'words'
  if (Z.mine) return main.append(l, button('I am not in this list', () => looks('name:' + Z.name)))
  main.append(l, el('h2', '', 'Not in this list?'), label('Your name', n), button('Go on', () => n.value.trim() ? looks('name:' + n.value.trim()) : n.focus()))
}
const looks = i => Z.mine && !i.startsWith('name:') ? save('iam', { person: i }, begin) : looked(i)
const looked = i => { try { localStorage.setItem('who-looks', i) } catch { } begin() }

async function begin() {
  try { Z = await ask('state'); take(Z); if (Z.whoami) return whoami(); const l = Z.cards.findIndex(c => c.id === Z.last); go(Z.cards.length ? next(l + 1) : -1) }
  catch (e) { clear(); main.append(el('p', '', 'The page did not load. Please sign in again, or open it again.')) }
}
begin()
