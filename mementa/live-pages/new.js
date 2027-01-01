// The page "New photos": what this person added, before anybody else sees it. First the marked ones, then the faces, then all of them and one button.
// The program behind it answers POST state, say, show, back (waits.py). Every tap is kept at once, so one can stop and come back.
'use strict'
const main = document.getElementById('main'), key = document.querySelector('meta[name=key]').content
let Z, step = '', now = null, note = '', busy = false, timer, later = new Set

const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e }
const add = (e, ...l) => { e.append(...l.filter(Boolean)); return e }
const button = (text, go, cls) => { const b = el('button', cls, text); b.type = 'button'; b.onclick = go; return b }
const plural = (n, one, many = one + 's') => `${n} ${n === 1 ? one : many}`
const WHY = { paper: 'It may show a paper, a card, or a screen.', care: 'It may show a hospital or a bathroom.', sexual: 'A program marked it as maybe sexual. It can be wrong.', hidden: 'It was hidden in iCloud.', unread: 'The program could not read it. Please look yourself.' }

async function ask(what, o = {}) {
  const r = await fetch(what, { method: 'POST', headers: { 'content-type': 'application/json', 'X-Mementa': key }, body: JSON.stringify(o) })
  if (r.status === 403) { location.reload(); throw Error('One moment.') }
  const a = await r.json().catch(() => ({})); if (!r.ok) throw Error(a.error || 'Not saved. Please try again.'); return a
}
async function save(what, o, then) {
  if (busy) return; busy = true; main.inert = true
  let bad = ''; try { Z = await ask(what, o) } catch (e) { bad = e.message }
  busy = false; main.inert = false
  if (bad) { const w = document.getElementById('wrong'); if (w) { w.textContent = bad; w.scrollIntoView({ block: 'nearest' }) } } else then()
}
const wrong = () => { const e = el('p', 'wrong'); e.id = 'wrong'; e.setAttribute('role', 'alert'); return e }
const clear = () => { main.textContent = ''; scrollTo(0, 0) }
const head = (...l) => add(main, add(el('div', 'top'), ...l))
const told = () => { if (note) { const e = add(el('div', 'bar'), el('span', '', note)); e.setAttribute('role', 'status'); main.append(e); note = '' } }
const archive = () => button('Archive', () => { location.href = '../../index.html' })
const marked = () => Z.files.filter(f => f.marks.length && !f.choice)
const closed = f => f.choice === 'private' || f.choice !== 'family' && (f.marks.length > 0 || !f.looked)      // the large button leaves it as it is

function big(f) {
  if (!f.pic) return el('p', 'soft', 'This file is not in its place now.')
  const e = el(f.kind === 'film' ? 'video' : 'img', 'big'); e.src = 'whole/' + f.id
  if (f.kind === 'film') { e.controls = true; e.preload = 'metadata'; e.poster = 'small/' + f.id; e.setAttribute('aria-label', f.name) } else e.alt = f.name
  e.onerror = () => e.replaceWith(el('p', 'soft', `${f.name} cannot be shown here.`)); return e
}
/** -> "Keep private" and "Everybody can see it". The second one changes nothing for the others before the large button */
const two = (f, then) => add(el('div', 'pair say'), ...[['private', 'Keep private'], ['family', 'Everybody can see it']].map(([c, t]) => {
  const b = button(t, () => save('say', { item: f.id, choice: c }, then)); b.setAttribute('aria-pressed', f.choice === c); return b
}))

// ---- 1. what a program marked ----
function marks() {
  const l = marked().filter(f => !later.has(f.id)), f = l[0]; if (!f) { step = Z.faces || Z.looking ? 'faces' : 'all'; return draw() }
  clear(); head(archive(), button('Later', () => { step = 'all'; draw() })); told()
  add(main, el('h1', '', 'Who may see this one?'), el('p', 'soft', `${plural(marked().length, 'marked file')} left. Until you say so, ${Z.me ? 'only you see them' : 'they are not on the pages'}.`), big(f), ...f.marks.map(m => el('p', '', WHY[m] || 'A program marked it.')),
    wrong(), add(el('div', 'end'), two(f, draw), button('Not now', () => { later.add(f.id); draw() }, 'quiet')))
}

// ---- 2. the faces: a page of its own ----
function faces() {
  clear(); head(archive(), button('Back', () => { step = ''; draw() })); told()
  add(main, el('h1', '', Z.faces ? 'Who is in your new photos?' : 'The faces are being looked for.'),
    el('p', '', Z.faces ? `${plural(Z.faces, 'group')} of faces ${Z.faces === 1 ? 'waits' : 'wait'} for a name. Only you are asked.` : 'A program on this computer is at work. You can go on and name them later.'),
    add(el('div', 'end'), Z.faces > 0 && button('Name the faces', () => { location.href = '../who/' }, 'go'), button(Z.faces ? 'Later' : 'Go on', () => { step = 'all'; draw() })))
}

// ---- 3. all of them, and the button ----
function all() {
  const off = Z.files.filter(closed), n = Z.files.length - off.length, kept = Z.files.filter(f => f.choice === 'private').length, open = marked().length, wait = off.length - kept - open
  clear(); head(archive(), Z.faces > 0 && button('Name the faces', () => { location.href = '../who/' })); told()
  add(main, el('h1', '', 'Look through all of them'), el('p', '', `${Z.says}. Tap one to see it large or to keep it private.`),
    Z.checks.length > 0 && el('p', 'soft', 'The marks are only a help. They can miss some, so look yourself.'))
  const grid = el('div', 'batch')
  for (const f of Z.files) {
    const b = button('', () => { now = f.id; step = 'one'; draw() }), t = f.choice === 'private' ? 'Private' : f.choice === 'family' ? '' : f.marks.length ? 'Your answer?' : f.looked ? '' : 'Not read yet'
    b.setAttribute('aria-label', [f.name, f.kind === 'film' && 'film', t].filter(Boolean).join(', ')); if (t) b.className = 'shut'
    if (f.pic) { const i = el('img'); i.src = 'small/' + f.id; i.alt = ''; i.loading = 'lazy'; i.onerror = () => i.replaceWith(el('span', 'none', f.name)); b.append(i) } else b.append(el('span', 'none', f.name))
    add(b, f.kind === 'film' && el('i', 'film', 'Film'), t && el('i', '', t)); grid.append(b)
  }
  const say = [kept && `${kept} ${kept === 1 ? 'stays' : 'stay'} private.`, open && `${open} ${open === 1 ? 'waits' : 'wait'} for your answer.`, wait && (Z.busy ? `${wait} ${wait === 1 ? 'is' : 'are'} being looked at.` : `${wait} could not be looked at, so ${wait === 1 ? 'it stays' : 'they stay'} with you. Tap one to say who may see it.`)].filter(Boolean).join(' ')
  add(main, grid, add(el('div', 'foot'), wrong(), say && el('p', 'soft', say), !Z.here && el('p', 'soft', 'A check is allowed, but its program is not on this computer. Ask your AI for it, or say no to the check.'),
    open > 0 && button(`Answer ${plural(open, 'marked file')}`, () => { later.clear(); step = 'marks'; draw() }),
    n > 0 ? button(`Show ${n === Z.files.length ? n === 1 ? 'it' : 'them' : n} to the family`, () => save('show', { items: Z.files.map(f => f.id) }, done), 'go') : kept > 0 && !open && !wait && button('Done: keep them private', () => save('show', { items: Z.files.map(f => f.id) }, done), 'go')))
}
function one() {
  const f = Z.files.find(f => f.id === now), i = Z.files.indexOf(f); if (!f) { step = 'all'; return draw() }
  const to = k => () => { now = Z.files[i + k].id; draw() }
  clear(); head(button('All', () => { const y = f.id; step = 'all'; draw(); const b = main.querySelectorAll('.batch button')[i]; if (b) { b.scrollIntoView({ block: 'center' }); b.focus({ preventScroll: true }) } }), el('span', 'soft', `${i + 1} of ${Z.files.length}`)); told()
  add(main, big(f), ...f.marks.map(m => el('p', '', WHY[m] || 'A program marked it.')), wrong(), add(el('div', 'end'), two(f, () => draw()), add(el('div', 'pair'), i > 0 ? button('Back', to(-1)) : el('span'), i < Z.files.length - 1 && button('Next', to(1)))))
}
function done() {
  const d = Z.did; step = ''; clear(); head(archive()); 
  add(main, el('h1', '', d.shown ? `The family sees ${d.shown === 1 ? 'it' : 'them'} now.` : 'They stay private.'), el('p', '', [d.shown && `${plural(d.shown, 'file')} shown.`, d.kept && `${d.kept} ${d.kept === 1 ? 'is' : 'are'} private. ${Z.me ? 'Only you' : 'Whoever is at this computer'} can find ${d.kept === 1 ? 'it' : 'them'} on “Hidden photos”.`, d.left && `${d.left} still ${d.left === 1 ? 'waits' : 'wait'} here for you.`].filter(Boolean).join(' ')),
    d.shown > 0 && el('p', 'soft', 'Is your site on the web too? That copy does not change until you make it again and upload it.'), wrong(),
    add(el('div', 'end'), d.left > 0 && button('Go on with the rest', draw, 'go'), button('See the archive', () => { location.href = '../../index.html#/pictures' }, d.left ? '' : 'go'), button('Take it back', () => save('back', {}, () => { step = 'all'; note = Z.me ? 'Only you see them again.' : 'They are off the pages again.'; draw() }), 'quiet')))
}
function draw() {
  clearTimeout(timer)
  if (!Z.files.length) { clear(); head(archive()); told(); return add(main, el('h1', '', 'No new photos wait here.'), el('p', '', 'When you add photos or films, you see them here first. They come on the pages after you have looked.'), add(el('div', 'end'), button('Add photos', () => { location.href = '../#add' }, 'go'), Z.back && button('Take the last step back', () => save('back', {}, () => { step = 'all'; draw() }), 'quiet'))) }
  if (!step) { if (marked().some(f => !later.has(f.id))) step = 'marks'; else if (Z.faces || Z.looking && !Z.busy) step = 'faces'; else step = 'all' }
  if (Z.busy && (step === 'all' || step === 'marks' && !marked().length)) { clear(); head(archive()); add(main, el('h1', '', 'One moment.'), el('p', '', `A program on this computer looks at your ${Z.says}. It marks what you may want to see first.`), el('p', 'soft', 'You can close this page and come back. They are not on the pages yet.')) } else ({ marks, faces, all, one })[step]()
  if (Z.busy || step === 'faces' && Z.looking && !Z.faces) timer = setTimeout(async () => { try { const a = await ask('state'); Z = a; draw() } catch { timer = setTimeout(draw, 5000) } }, 2500)
}
ask('state').then(a => { Z = a; draw() }, e => { clear(); add(main, el('h1', '', 'This did not work.'), el('p', '', e.message)) })
