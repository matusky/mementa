// The page "Which pet is this?": similar pictures, and the pets, the likeliest first. One press names it and brings the next.
// pets.py answers POST state, answer, back, done, look, mark. It holds everything; so Back works after a reload too.
'use strict'
const main = document.getElementById('main'), key = document.querySelector('meta[name=key]').content
let Z = {}, many = null, typing = false, leave = new Set(), busy = false, me      // many: {pets: Map(id, name), off: Set(sight + ' ' + pet)} while there is more than one pet

function el(tag, at = {}, ...kids) {      // words are always words, never HTML
  const e = document.createElement(tag)
  for (const [k, v] of Object.entries(at)) if (v != null && v !== false) typeof v === 'function' ? e[k] = v : e.setAttribute(k, v === true ? '' : v)
  e.append(...kids.flat().filter(k => k != null && k !== false && k !== '')); return e
}
const button = (text, onclick, at = {}) => el('button', { type: 'button', onclick, ...at }, text)
const file = src => typeof src === 'string' ? src : src[0]
function picture(src, alt = '') {      // a file, or [file, left, top, width, height]: that part of it
  if (typeof src === 'string') return el('img', { src, alt, loading: alt.startsWith('Picture ') ? 'eager' : 'lazy' })
  const [f, x, y, w, h] = src, i = el('img', { src: f, alt }); Object.assign(i.style, { width: 100 / w + '%', height: 100 / h + '%', left: -x / w * 100 + '%', top: -y / h * 100 + '%' }); return el('span', { class: 'crop' }, i)
}
const M = 'January February March April May June July August September October November December'.split(' ')
const day = d => (d || '').split(' ').map(x => { const m = /^(\d{4})(?:-(\d\d))?(?:-(\d\d))?$/.exec(x); return m ? [m[2] && M[m[2] - 1], m[3] && +m[3] + ',', m[1]].filter(Boolean).join(' ') : x }).join(' ')
const count = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`
const show = (...l) => { main.replaceChildren(...l.flat().filter(Boolean)); scrollTo(0, 0) }

async function ask(what, o = {}) {
  try { me ||= localStorage.getItem('who-looks') } catch { }
  let r; try { r = await fetch(what, { method: 'POST', headers: { 'content-type': 'application/json', 'X-Mementa': key }, body: JSON.stringify({ ...o, ...(me ? { me } : {}) }) }) } catch { throw Error('Couldn’t reach Mementa. Reload to check what was saved.') }
  if (r.status === 403) { location.reload(); throw Error('One moment.') }
  const a = await r.json().catch(() => ({})); if (!r.ok) throw Error(a.error || 'Not saved. Please try again.'); return a
}
async function safely(f) {
  if (busy) return; busy = true; main.inert = true
  try { await f() } catch (e) { let w = document.getElementById('wrong'); if (!w) main.append(w = el('p', { class: 'wrong', id: 'wrong', role: 'alert' })); w.replaceChildren(e.message, button('Reload', () => get('state'), { class: 'quiet' })); w.scrollIntoView({ block: 'nearest' }) }
  busy = false; main.inert = false
}
async function load(what, o) {
  Z = await ask(what, o); many = null; typing = false; leave.clear(); await draw()
}
const get = (what, o) => safely(() => load(what, o))
const answer = o => safely(async () => {
  const c = Z.card
  const images = [...main.querySelectorAll('.pics img')]
  if (o.a !== 'open' && images.some((img, i) => !leave.has(c.pics[i].id) && (!img.complete || !img.naturalWidth))) throw Error('A picture hasn’t loaded. Try again or set it aside.')
  await load('answer', { g: c.id, version: c.version, shown: c.pics.map(p => p.id), leave: o.a === 'open' ? [] : [...leave], ...o })
})
const wrong = () => el('div', { class: 'wrong', id: 'wrong', role: 'alert' })
const top_ = right => el('div', { class: 'top' }, Z.back ? button('‹ Back · Undo last', () => get('back', { last: Z.last }), { class: 'quiet', 'aria-label': 'Back — undo last answer' }) : el('a', { href: '../../index.html' }, 'Archive'), right)
function draw() {
  if (!Z.me) return whoami()
  const c = Z.card; if (!c) return ending()
  const was = new Set(Object.values(c.each).flat()), names = [...c.names, ...[...many?.pets || []].filter(([i]) => i.startsWith('new:')).map(([id, name]) => ({ id, name }))]
  const chosen = c.pics.filter(p => !leave.has(p.id)), n = chosen.length
  const pick = p => () => {
    if (!many) return answer({ a: 'pet', pets: [p.id] })
    many.pets.has(p.id) ? many.pets.delete(p.id) : many.pets.set(p.id, p.name); draw_()
  }
  const under = p => many && many.pets.size > 0 && c.pics.length > 1 && el('div', { class: 'tick' }, [...many.pets].map(([i, name]) => {
    const k = p.id + ' ' + i, on = !many.off.has(k)
    return button(name, () => { on ? many.off.add(k) : many.off.delete(k); draw_() }, { 'aria-pressed': String(on) })
  }))
  const tile = (p, i) => {
    const label = 'Picture ' + (i + 1), img = picture(p.src, label), on = !leave.has(p.id)
    const inside = [img, !c.date && p.date && el('small', {}, day(p.date))]
    return el('div', {}, c.pics.length === 1 || many ? inside : button(inside, () => {
      on ? leave.add(p.id) : leave.delete(p.id); draw_()
    }, { class: 'choose', 'aria-label': label + (p.date ? ', ' + day(p.date) : ''), 'aria-pressed': String(on) }),
    on && under(p), !on && el('small', {}, 'Ask later'), c.answer && !many && el('small', {}, names.filter(q => c.each[p.id].includes(q.id)).map(q => q.name).join(', ')))
  }
  const pics = el('div', { class: 'pics' + ({ 1: ' one', 2: ' two', 4: ' two' }[c.pics.length] || '') }, c.pics.map(tile))
  const line = [c.film && 'From “' + c.film + '”', day(c.date), c.pics.length > 1 && count(c.pics.length, c.film ? 'frame' : 'picture')].filter(Boolean).join(' · ')
  const form = typing && el('form', { onsubmit: e => {
    e.preventDefault(); const v = e.target.elements.n.value.trim(); if (!v) return
    if (!many) return answer({ a: 'pet', pets: ['new:' + v] })
    many.pets.set('new:' + v, v); typing = false; draw_()
  } }, el('input', { name: 'n', placeholder: 'Name', autocomplete: 'off', autocapitalize: 'words', maxlength: 40, 'aria-label': 'Name of the pet' }), el('button', {}, many ? 'Add' : 'Save'))
  const plain = (t, a) => button(t, () => answer({ a }), { 'aria-pressed': String(c.answer === a), disabled: !n })
  const each = many && Object.fromEntries(chosen.map(p => [p.id, [...many.pets.keys()].filter(i => !many.off.has(p.id + ' ' + i))]))
  const more = () => {
    many = { pets: new Map(c.names.filter(p => was.has(p.id)).map(p => [p.id, p.name])), off: new Set() }
    for (const p of c.pics) for (const i of many.pets.keys()) if (!c.each[p.id].includes(i)) many.off.add(p.id + ' ' + i)
    typing = false; draw_()
  }
  show(top_(button('Stop here', overview, { class: 'quiet' })),
    el('p', { class: 'soft', role: 'status' }, c.answer ? 'Change a saved answer' : count(Z.left, 'question') + ' left' + (Z.pictures > Z.left ? ' · ' + count(Z.pictures, 'picture') : '')),
    el('h1', {}, many ? 'Which pets are these?' : c.pics.length > 1 ? 'Is this the same pet?' : 'Which pet is this?'),
    line && el('p', { class: 'soft' }, line),
    !many && c.pics.length > 1 && el('p', {}, 'Tap any picture that doesn’t belong. We’ll ask about it later.'), pics,
    many ? el('p', { class: 'soft' }, !many.pets.size ? 'Choose the pets you see.' : c.pics.length > 1 ? 'Under each picture, keep only the names that fit. Leave it blank to answer later.' : '')
      : c.pics.length > 1 && el('p', {}, n ? 'One answer for ' + count(n, 'picture') : 'Tap a picture to include it.'),
    !c.answer && !many && names.some(p => p.why) && el('p', { class: 'soft' }, 'The order is a guess.'),
    el('div', { class: 'names' }, names.map(p => button([p.name, p.why && el('small', {}, p.why)], pick(p), { disabled: !n, 'aria-pressed': String(many ? many.pets.has(p.id) : was.has(p.id)) })),
      button('New name', () => { typing = !typing; draw_(); main.querySelector('input')?.focus() }, { disabled: !n, 'aria-expanded': String(typing) })), form,
    many ? [button('Save names', () => answer({ a: 'pet', each }), { class: 'go', disabled: !Object.values(each).some(l => l.length) }), button('Only one pet', () => { many = null; draw_() }, { class: 'quiet' })]
      : [el('div', { class: 'rest' }, plain('Not our pet', 'not ours'), plain('Not an animal', 'no animal'), plain('Not sure', 'not sure')),
        button('More than one pet', more, { class: 'quiet', disabled: !n })],
    c.answer && el('div', { class: 'top' }, button('Remove this answer', () => answer({ a: 'open' }), { class: 'quiet' }), button('Keep it', () => get('state'), { class: 'quiet' })),
    wrong(), el('p', { class: 'soft' }, 'Each answer is saved as you go.'))
  for (const x of Z.soon || []) new Image().src = file(x)
}
function draw_() { const y = scrollY; draw(); scrollTo(0, y) }

// ---- the end, and everything that was said ----
const looking = () => el('p', { class: 'soft' }, Z.program ? ['For new pictures, run ', el('code', {}, 'python3 mementa.py pets find'), '.'] : Z.can ? 'This Mac can look for cats and dogs. Ask your assistant to set it up. Your photos stay here.' : 'You can pick pictures of pets yourself.')
const overview = () => safely(async () => { Z = await ask('state'); await ending() })
const openPet = id => e => {
  e.preventDefault(); const a = e.currentTarget
  safely(async () => {
    for (let n = 0; n < 20; n++) {
      if ((await ask('../state', { thing: id })).ready) { location.href = a.href; return }
      await new Promise(resolve => setTimeout(resolve, 400))
    }
    throw Error('The page isn’t ready yet. Try again in a moment.')
  })
}
async function ending() {
  const d = await ask('done'), left = Z.left, some = d.answers.length || Z.marked
  show(top_(Z.back && el('a', { href: '../../index.html' }, 'Archive')), el('h1', {}, left ? `${count(left, 'question')} left` : d.answers.length ? 'All done.' : 'No pictures to name right now.'), some && el('p', { class: 'soft' }, 'Every answer is saved. You can stop at any time.'),
    left > 0 && button('Go on', () => get('state'), { class: 'go' }), looking(), button('Choose pictures with pets', () => mark(0)),
    d.pets.length > 0 && [el('h2', {}, 'Your pets'), el('p', {}, d.pets.flatMap((p, n) => [n ? ', ' : '', el('a', { href: '../../index.html#/thing/' + p.id, onclick: openPet(p.id) }, p.name), ` (${count(p.n, 'picture')})`]))],
    d.answers.length > 0 && [el('h2', {}, 'Your answers'), el('p', { class: 'soft' }, 'Tap an answer to change it.'), el('div', { class: 'grid' }, d.answers.map(a => button([picture(a.src), a.answer === 'not ours' ? 'Not our pet' : a.answer === 'no animal' ? 'Not an animal' : a.answer === 'not sure' ? 'Not sure' : a.say], () => get('state', { g: a.id }), { title: 'Said by ' + a.by })))], wrong())
}

// ---- without the program, and for what it did not see: press every picture with an animal in it ----
const mark = from => safely(() => browse(from))
async function browse(from) {
  const d = await ask('look', { from }), on = new Set
  const save = stop => () => safely(async () => {      // for a button: nothing is sent before the press
    if (on.size) Z = await ask('mark', { items: [...on] })
    if (stop) return ending()
    if (!d.left) return load('state')
    await browse(from + d.pictures.length - on.size)
  })
  const next = button('', save(false), { class: 'go' })
  const words = () => { next.textContent = d.left ? on.size ? 'Save and show more' : 'Show more' : on.size ? 'Name the pets' : 'Done' }; words()
  show(el('div', { class: 'top' }, button('Save and stop', save(true), { class: 'quiet' }), el('span', { class: 'soft' }, d.left ? `${d.left} more` : '')), el('h1', {}, d.pictures.length ? 'Which pictures show a pet?' : 'No more pictures.'), el('p', { class: 'soft' }, d.pictures.length ? 'Tap each one. You can add names later.' : ''),
    el('div', { class: 'grid' }, d.pictures.map(p => { const b = button([picture(p.src, p.title || 'A picture'), day(p.date) || 'No date'], () => { on.has(p.id) ? on.delete(p.id) : on.add(p.id); b.setAttribute('aria-pressed', String(on.has(p.id))); words() }, { 'aria-pressed': 'false' }); return b })), el('div', { class: 'foot' }, wrong(), next))
}

// ---- who says it ----
function whoami() {
  const go = i => { me = i; try { localStorage.setItem('who-looks', i) } catch { } get('state') }
  show(el('h1', {}, 'Who is naming them?'), el('p', { class: 'soft' }, 'Each answer keeps the name of the person who gave it.'), el('div', { class: 'list' }, (Z.people || []).map(p => button(p.name, () => go(p.id)))), el('form', { onsubmit: e => { e.preventDefault(); const v = e.target.elements.n.value.trim(); if (v) go('name:' + v) } }, el('input', { name: 'n', placeholder: 'Your name', autocomplete: 'name', maxlength: 60, 'aria-label': 'Your name' }), el('button', {}, 'Go on')), wrong())
}
get('state')
