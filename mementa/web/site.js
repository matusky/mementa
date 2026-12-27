// The pages of the archive. Everything comes from data.js in this folder; nothing is asked from outside.
'use strict';
const F = window.FAMILY, $ = document.getElementById.bind(document), P = F.people, I = F.items;
const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
// h('p', {class: 'x'}, 'words', node...): words are always words, never HTML
function h(tag, at, ...kids) {
  const svg = /^(svg|path|g)$/.test(tag), e = svg ? document.createElementNS('http://www.w3.org/2000/svg', tag) : document.createElement(tag);
  for (const [k, v] of Object.entries(at || {})) if (v != null && v !== false) k.startsWith('on') ? e.addEventListener(k.slice(2), v) : e.setAttribute(k, v === true ? '' : v);
  for (const k of kids.flat(9)) if (k != null && k !== false && k !== '') e.append(k);
  return e;
}
const M = 'January February March April May June July August September October November December'.split(' ');
const iso = d => { const m = /^(\d{4})(?:-(\d\d))?(?:-(\d\d))?$/.exec(d); return m ? [m[3] && +m[3], m[2] && M[m[2] - 1], m[1]].filter(Boolean).join(' ') : d; };
const say = d => !d ? '' : d.split(' ').map(iso).join(' ');
const year = d => (/\d{4}/.exec(d || '') || [''])[0];
const brief = d => !d ? 'No year' : /^\d{4} to \d{4}$/.test(d) ? d.replace(' to ', '–') : (d.startsWith('about') ? 'about ' : '') + year(d);
const clock = s => Math.floor(s / 60) + ':' + String(Math.floor(s % 60)).padStart(2, '0');
const list = Object.entries(I).map(([id, x]) => ({ id, ...x })), items = Object.fromEntries(list.map(x => [x.id, x]));
const name = x => x.title || (x.file ? x.file.split('/').pop() : { photo: 'Photo', film: 'Film', letter: 'Letter', recording: 'Recording' }[x.kind]);
const LIVE = 'live' in document.documentElement.dataset;      // true while mementa.py serve runs: then the pages can do things too
const copyOf = x => x.made && has(items, x.made.from || '') ? items[x.made.from] : null, told = x => (x.marks || []).some(m => m[1]) && !(x.marks || []).some(m => m[2]);
const isPicture = x => (x.kind === 'photo' || x.kind === 'film') && !copyOf(x) && !told(x), byYear = (a, b) => (year(a.date) || 9999) - (year(b.date) || 9999) || !/^\d{4}(-|$)/.test(a.date) - !/^\d{4}(-|$)/.test(b.date),
  pictures = list.filter(isPicture).sort(byYear), papers = list.filter(x => !isPicture(x) && !copyOf(x));
const picks = id => { const o = {}; for (const x of P[id].facts) if (!x.other) { const k = x.kind; if (!o[k] || x.picked) o[k] = x; } return o; };
const years = id => { const o = picks(id), b = year(o.birth && o.birth.date), d = year(o.death && o.death.date); return P[id].living === 'no' ? (b || '?') + ' to ' + (d || '?') : b ? 'born ' + b : ''; };
const kin = (id, kind) => [...new Set(P[id].facts.filter(f => f.kind === kind).map(f => f.other))];
const byBirth = l => [...l].sort((a, b) => (year((picks(a).birth || {}).date) || 9999) - (year((picks(b).birth || {}).date) || 9999));
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
let timers = [];

// ---- faces ----
/** the pictures of one person's face, the oldest first: { x: the picture, box, px, maybe } */
const seen = {};
function looks(id) {
  if (seen[id]) return seen[id];
  const all = pictures.filter(x => x.kind === 'photo' && x.s).flatMap(x => {
    const w = (x.who || []).find(w => w.id === id && w.role === 'in'); if (!w) return [];
    const l = { x, maybe: w.sure === 'maybe' };
    if (w.box && x.r) return [{ ...l, box: w.box, px: w.px || 1 }];
    return x.who.length === 1 || P[id].portrait === x.id ? [{ ...l, px: 0 }] : [];
  });
  const cut = all.filter(l => l.px), clear = cut.filter(l => l.px >= 140); return seen[id] = clear.length ? clear : cut.length ? cut : all;      // a very small face is no portrait
}
const best = id => { const l = looks(id); return l.find(q => q.x.id === P[id].portrait) || [...l].sort((a, b) => b.px - a.px)[0]; };
/** the picture of a look: the whole picture in a frame that shows only the face. No cut picture is ever made. */
function img(look, lazy, small) {
  const x = look.x, i = h('img', { src: 'm/' + (small || !look.px ? x.s : x.l || x.m || x.s), alt: '', loading: lazy ? 'lazy' : null, decoding: 'async' });
  if (!look.box) return i;
  const b = look.box, H = Math.min(1, x.r * 1.25, Math.max(b[3], b[2] * x.r * 1.15) * 2.1), W = H * .8 / x.r, X = Math.max(0, Math.min(1 - W, b[0] + b[2] / 2 - W / 2)), Y = Math.max(0, Math.min(1 - H, b[1] + b[3] / 2 - H * .47));
  i.style.cssText = `width:${100 / W}%;height:${100 / H}%;left:${-X / W * 100}%;top:${-Y / H * 100}%`;
  return h('span', { class: 'cut' }, i);
}
const letter = id => h('span', { class: 'no', 'aria-hidden': 'true' }, P[id].name[0]);
const round = id => { const l = best(id); return l && h('span', { class: 'round' }, img(l, true, true)); };
const called = (id, l) => (l && l.maybe ? 'Maybe ' : '') + P[id].name;
/** a face that changes through the years. e.show(n) shows one of them. */
function changing(id, e, lazy) {
  const L = looks(id), i = h('i'), tip = h('span', { class: 'tip' }); let at = Math.max(0, L.indexOf(best(id)));
  const words = () => { const l = L[at]; i.textContent = l.x.date ? brief(l.x.date) : ''; tip.textContent = called(id, l); e.setAttribute('aria-label', called(id, l) + (l.x.date ? ', ' + say(l.x.date) : '')); if (e.told) e.told(at, l); };
  e.show = n => {
    if (n === at) return; at = n; const now = img(L[n]), old = [...e.children].filter(c => c !== i && c !== tip), pic = now.querySelector('img') || now;
    now.classList.add('come'); i.before(now);
    const go = () => { if (at === n) words(); requestAnimationFrame(() => now.classList.remove('come')); setTimeout(() => old.forEach(o => o.remove()), 1100); };
    pic.decode ? pic.decode().then(go, go) : go();
  };
  e.next = () => { if (L.length > 1 && !e.matches(':hover,:focus-visible')) e.show((at + 1) % L.length); };
  Object.defineProperty(e, 'at', { get: () => at });
  if (L.length) { e.append(img(L[at], lazy), i, tip); words(); } else e.append(letter(id));
  return e;
}
const face = id => h('a', { class: 'face', href: '#/person/' + id, 'aria-label': P[id].name }, best(id) ? img(best(id), true, true) : letter(id), h('span', { class: 'tip' }, called(id, best(id))));
const people = l => h('div', { class: 'people' }, l.map(w => { const id = w.id || w; return h('a', { href: '#/person/' + id }, round(id), (w.sure === 'maybe' ? 'maybe ' : '') + P[id].name); }));

// ---- pictures as links ----
const play = () => h('span', { class: 'play', 'aria-hidden': 'true' });
const ratio = x => !x.s ? 1.25 : Math.max(.6, Math.min(2, x.r || 1.33));
const about = x => [name(x), say(x.date)].filter(Boolean).join(', ');
function tile(x) {
  const at = { href: '#/item/' + x.id, style: '--r:' + ratio(x) };
  if (!x.s) return h('a', { class: 'tile text', ...at }, h('b', {}, about(x)), x.words && [...x.words].sort((a, b) => b[1].length - a[1].length)[0][1].slice(0, 150) + '…');
  return h('a', { class: 'tile', 'aria-label': about(x), ...at }, h('img', { src: 'm/' + x.s, alt: '', loading: 'lazy' }), x.kind === 'film' && play(), h('span', { class: 'tip' }, about(x)));
}
/** pictures in even rows, with the number of each year. Long lists come in parts, when the end of the page is near. */
function rows(l, numbers) {
  let last = null, n = 0; const out = h('div', { class: 'rows' });
  const more = () => {
    for (const end = Math.min(l.length, n + 120); n < end; n++) {
      const x = l[n], y = brief(x.date), t = tile(x); if (!numbers || y === last) { out.append(t); continue; }
      last = y; const r = y.length > 4 ? .8 : .95; out.append(h('div', { class: 'pair', style: '--r:' + (r + ratio(x)) }, h('div', { class: 'num' + (y.length > 4 ? ' long' : ''), style: '--r:' + r }, y), t));
    }
    if (n < l.length) end.observe(out.lastChild);
  };
  const end = new IntersectionObserver(e => { if (e.some(q => q.isIntersecting)) { end.disconnect(); more(); } }, { rootMargin: '1200px' });
  more(); return out;
}
const part = (t, ...kids) => h('section', {}, t && h('h2', {}, t), kids);
const paras = t => t.split(/\n\s*\n/).map(p => h('p', {}, p));
const stories = l => h('div', { class: 'cards' }, l.map(s => { const x = s.items.map(i => items[i]).find(x => x.s); return h('a', { class: 'card', href: '#/story/' + s.id }, x && h('span', { class: 'pic' }, h('img', { src: 'm/' + x.s, alt: '', loading: 'lazy' })), h('b', {}, s.title), h('span', { class: 'say' }, s.text.split(/(?<=[.?!])\s/)[0])); }));
const web = (u, t) => /^https?:/.test(u || '') ? h('a', { class: 'link', href: u, rel: 'noreferrer' }, t) : t;
const by = f => ['Source: ', f.item ? h('a', { class: 'link', href: '#/item/' + f.item }, f.source) : web(f.link, f.source), f.source === f.by ? '.' : '. Said by ' + f.by + '.'];
const papersList = l => h('div', { class: 'lines' }, l.map(x => h('div', { class: x.s && 'seen' }, x.s && h('a', { class: 'small', href: '#/item/' + x.id, tabindex: -1, 'aria-hidden': 'true' }, h('img', { src: 'm/' + x.s, alt: '', loading: 'lazy' })), h('a', { href: '#/item/' + x.id }, h('b', {}, name(x))), h('span', { class: 'from' }, [say(x.date), x.place].filter(Boolean).join(', ')))));

let trail = [];      // the row somebody came along: the arrows go on in it
addEventListener('click', e => { const a = e.target.closest && e.target.closest('.rows a[href^="#/item/"]'); if (a) trail = [...a.closest('.rows').querySelectorAll('a[href^="#/item/"]')].map(q => q.hash.slice(7)); });

const V = {
  ''() {
    const all = byBirth(Object.keys(P)), front = all.filter(id => looks(id).length).slice(0, 40), films = pictures.filter(x => x.kind === 'film' && x.s), rest = c => front.length % c ? c - front.length % c : c;
    const T = front.map((id, n) => changing(id, h('a', { class: 'face', href: '#/person/' + id }), n > 5)); let k = 0;
    if (!still && T.length) timers.push(setInterval(() => { if (document.hidden) return; T[(k += 3) % T.length].next(); if (k % T.length === 0) k++; }, 1300));
    const can = LIVE && h('nav', { class: 'can', 'aria-label': 'What you can do' }, [['add', 'Add photos, films, and documents'], ['tell', 'Tell about a picture'], ['interview', 'Record an interview'], ['faces', 'Who is this?'], ['right', 'Is this right?']].map(([k, t]) => h('a', { href: 'live/#' + k }, t)));
    return [h('h1', { class: T.length ? 'gone' : null }, F.title), can,
      T.length > 0 && h('div', { class: 'faces' }, T, h('a', { class: 'everyone', href: '#/people', style: `--c2:${rest(2)};--c3:${rest(3)};--c5:${rest(5)}` }, 'Everyone')),
      !T.length && all.length > 0 && part('', people(all)),
      F.stories.length > 0 && part('Stories', stories(F.stories.slice(0, 3)), F.stories.length > 3 && h('p', { style: 'margin-top:24px;font-weight:600' }, h('a', { class: 'more', href: '#/stories' }, `All ${F.stories.length} stories`))),
      films.length > 0 && part(films.length > 1 ? 'Films' : 'A film', rows(films)), pictures.length > 0 && part('Through the years', rows(pictures, true))];
  },
  pictures: () => [h('h1', {}, 'Through the years'), rows(pictures, true)],
  stories: () => [h('h1', {}, 'Stories'), stories(F.stories)],
  letters: () => [h('h1', {}, 'Documents and sound'), papersList(papers)],
  questions: () => [h('h1', {}, 'What we do not know yet'), h('ul', { class: 'ask' }, [...F.asked || [], ...F.open || []].map(q => h('li', {}, q)))],
  people() { const all = byBirth(Object.keys(P)), w = all.filter(id => best(id)), no = all.filter(id => !best(id)); return [h('h1', {}, 'Everyone'), part('', h('div', { class: 'kids' }, w.map(id => h('div', {}, face(id), h('b', {}, called(id, best(id))), h('small', {}, years(id)))))), no.length > 0 && part('No picture yet', people(no))]; },
  story(id) {
    const s = F.stories.find(s => s.id === id); if (!s) return null;
    const l = s.items.map(i => items[i]), x = l.find(x => x.s && x.kind === 'photo') || l.find(x => x.s);
    return [h('div', { class: 'opening' }, x && h('a', { class: 'pic', href: '#/item/' + x.id, 'aria-label': about(x) }, h('img', { src: 'm/' + (x.kind === 'photo' && x.m || x.s), alt: '' })),
      h('div', {}, h('h1', {}, s.title), h('div', { class: 'words' }, paras(s.text)), h('p', { class: 'credit', style: 'margin:20px 0' }, s.source && s.source !== 'Told by ' + s.by && ['Source: ', web(s.link, s.source), '. '], `Told by ${s.by}.${s.written_by ? ' Written down by ' + s.written_by + '.' : ''}`), people(s.people))), l.length > 1 && rows(l.filter(q => q !== x))];
  },
  item(id) {
    const x = items[id]; if (!x) return null;
    if (!trail.includes(id)) trail = list.filter(q => !copyOf(q)).map(q => q.id);
    const n = trail.indexOf(id), who = (x.who || []).filter(w => has(P, w.id)), role = { in: '', wrote: 'Written by', speaks: 'You hear', named: 'Spoken of' }, step = (d, c, t, l) => trail.length > 1 && h('button', { class: 'step ' + c, 'aria-label': l, onclick: () => stepTo(d) }, t);
    let see, m;
    const jump = t => { m.currentTime = t; m.play(); }, of = copyOf(x), copies = list.filter(q => copyOf(q) === x);
    const cues = [...(x.words || []).map(([t, w]) => [t, h('p', {}, t != null && h('button', { onclick: () => jump(t) }, clock(t)), w)]), ...(x.marks || []).filter(q => q[2]).map(([t, , q]) => [t - .01, h('p', { class: 'asked' }, h('button', { onclick: () => jump(t) }, clock(t)), q)])].sort((a, b) => (a[0] || 0) - (b[0] || 0)).map(c => c[1]), whole = (e, r) => h('div', { class: 'whole', style: '--r:' + (r || 1.33) }, e);
    if (x.kind === 'film' && x.m) see = whole(m = h('video', { src: 'm/' + x.m, poster: x.s && 'm/' + x.s, controls: true, playsinline: true, preload: 'metadata' }), x.r);
    else if (x.kind === 'recording' && x.m) see = h('div', { class: 'sound' }, m = h('audio', { src: 'm/' + x.m, controls: true, preload: 'metadata' }));
    else if (x.m && /\.(pdf|docx)$/.test(x.m)) see = h('p', {}, h('a', { class: 'link', href: 'm/' + x.m }, x.m.endsWith('.pdf') ? 'Open the document (PDF)' : 'Open the document (Word)'));
    else if (x.m || x.s) { const i = h('img', { src: 'm/' + (x.m || x.s), alt: name(x) }); see = whole([i, who.filter(w => w.box).map(w => h('a', { class: 'spot-face', href: '#/person/' + w.id, 'aria-label': P[w.id].name, style: ['left', 'top', 'width', 'height'].map((k, q) => `${k}:${w.box[q] * 100}%`).join(';') }, h('span', { class: 'tip' }, (w.sure === 'maybe' ? 'Maybe ' : '') + P[w.id].name)))], x.r); i.onload = () => { if (!x.r) see.style.setProperty('--r', i.naturalWidth / i.naturalHeight); see.style.maxWidth = i.naturalWidth * 1.6 + 'px'; }; }
    else if (x.cannot) see = h('p', { class: 'soft' }, 'This computer has no program that can show this file. It is safe in the archive.');
    const tales = F.stories.filter(s => s.items.includes(id)), stage = see && h('div', { class: 'stage' }, see, step(-1, 'back', '←', 'Before'), step(1, 'next', '→', 'Next'));
    if (stage && x.kind === 'photo') { let a = null; stage.addEventListener('touchstart', e => { a = [e.touches[0].clientX, e.touches[0].clientY]; }, { passive: true }); stage.addEventListener('touchend', e => { const d = e.changedTouches[0].clientX - a[0]; if (Math.abs(d) > 56 && Math.abs(d) > 1.6 * Math.abs(e.changedTouches[0].clientY - a[1])) stepTo(d < 0 ? 1 : -1); }); }
    const voices = list.filter(q => (q.marks || []).some(k => k[1] === id)).map(q => { const k = q.marks.find(k => k[1] === id), a = q.m && h(q.kind === 'film' ? 'video' : 'audio', { src: 'm/' + q.m + (k[0] ? '#t=' + k[0] : ''), controls: true, preload: 'metadata', playsinline: true }), end = q.marks.map(k => k[0]).filter(t => t > k[0])[0] ?? 1e9; return h('div', { class: 'voice' }, h('b', {}, k[3]), h('span', { class: 'soft' }, ', ' + say(q.date)), a, (q.words || []).filter(w => w[0] == null || w[0] >= k[0] - 1 && w[0] < end).map(w => h('p', {}, w[1])), h('p', { class: 'from' }, h('a', { class: 'link', href: '#/item/' + q.id }, 'The whole recording'))); });
    const switcher = (of || copies.length > 0) && h('p', { class: 'which' }, h('a', { href: '#/item/' + (of || x).id, 'aria-current': of ? null : 'true' }, 'As it is'), (of ? list.filter(q => copyOf(q) === of) : copies).map((q, k, l) => h('a', { href: '#/item/' + q.id, 'aria-current': q.id === id ? 'true' : null }, 'Repaired copy' + (l.length > 1 ? ' ' + (k + 1) : ''))));
    const changed = x.made && h('p', { class: 'changed' }, h('b', {}, 'A copy that was changed. '), x.made.how, x.made.faces && ' A program drew the faces: they may not look like the person.', x.made.color && ' The colors are a guess.');
    const able = LIVE && !of && h('p', { class: 'able' }, x.kind === 'photo' && h('a', { href: 'live/#tell/item/' + id }, 'Tell about this one'), h('a', { href: 'live/#where/' + id }, 'Say when and where'), x.kind === 'photo' && h('a', { href: 'live/#repair/' + id }, 'Make a repaired copy'));
    const parts = (x.scenes || []).length > 1 && h('div', { class: 'scenes' }, x.scenes.map(([t, s]) => h('button', { onclick: () => jump(t), 'aria-label': 'Go to ' + clock(t) }, h('img', { src: 'm/' + s, alt: '', loading: 'lazy' }), h('i', {}, clock(t)))));
    return [stage, parts, h('div', { class: 'about', style: stage ? null : 'position:relative' }, h('h1', {}, name(x)), h('p', { class: 'soft' }, [say(x.date), x.place].filter(Boolean).join(', ') || 'When and where: not known.'), switcher, changed, of && (of.who || []).length > 0 && people(of.who.filter(w => has(P, w.id))),
      ['in', 'wrote', 'speaks', 'named'].map(r => { const l = who.filter(w => w.role === r); return l.length > 0 && h('div', {}, role[r] && h('p', { class: 'soft', style: 'margin-bottom:6px' }, role[r]), people(l)); }),
      (x.labels || []).length > 0 && h('p', {}, 'Not said yet who this is: ' + x.labels.join(', ')), x.note && h('p', {}, x.note), (x.marks || []).some(k => k[1]) && rows([...new Set(x.marks.map(k => k[1]).filter(k => k && has(items, k)))].map(k => items[k])), voices.length > 0 && h('div', { class: 'voices' }, h('h2', {}, 'Told about this picture'), voices), able,
      cues.length > 0 && h('div', { class: 'words' }, cues),
      tales.length > 0 && h('p', {}, tales.length > 1 ? 'In the stories ' : 'In the story ', tales.map((s, k) => [k > 0 && ', ', h('a', { class: 'link', href: '#/story/' + s.id }, s.title)])),
      h('p', { class: 'credit' }, x.credit && [x.credit, ' ', x.link && web(x.link, 'Its page'), x.link && '. '], who.length > 0 && 'Names from ' + [...new Set(who.map(w => w.by))].join(', ') + '. ', x.date && x.date_from && 'Date: ' + x.date_from + '. ', x.words_by && `Words: ${x.words_by}${x.checked || x.words_by === 'the file' || F.public ? '' : ', not checked by a person yet'}. `, x.file && 'File: ' + x.file))];
  },
  person(id) {
    if (!has(P, id)) return null;
    const p = P[id], mine = list.filter(x => (x.who || []).some(w => w.id === id)), pics = mine.filter(isPicture), other = mine.filter(x => !isPicture(x)), tales = F.stories.filter(s => s.people.includes(id)), word = { partner: 'With', birth: 'Born', death: 'Died', home: 'Home', work: 'Work', school: 'School', arrived: 'Arrived', left: 'Left', war: 'War', burial: 'Buried', note: 'Remembered' }, L = looks(id);
    const row = f => h('div', {}, h('b', {}, word[f.kind] || f.kind[0].toUpperCase() + f.kind.slice(1)), ' ', f.other && h('a', { class: 'link', href: '#/person/' + f.other }, P[f.other].name), f.other && ' ', [say(f.date), f.place].filter(Boolean).join(', '), f.text && [(f.date || f.place) ? '. ' : '', f.text], ' ', f.sure === 'maybe' && h('span', { class: 'maybe' }, 'maybe'), f.picked && h('span', { class: 'soft' }, '(the family picked this one)'), h('span', { class: 'from' }, by(f)));
    let grow = null;
    if (L.length) {
      const e = h('a', { class: 'face grow' }), out = h('output'), r = L.length > 1 && h('input', { type: 'range', min: 0, max: L.length - 1, step: 1, 'aria-label': 'Year', oninput: () => e.show(+r.value) });
      e.told = (n, l) => { e.href = '#/item/' + l.x.id; out.textContent = l.x.date ? brief(l.x.date) : 'No year'; out.className = out.textContent.length > 5 ? 'long' : ''; if (r) { r.value = n; r.setAttribute('aria-valuetext', out.textContent); } };
      changing(id, e); grow = h('div', {}, e, h('div', { class: 'run' }, out, r));
    }
    const sib = byBirth(new Set(kin(id, 'parent').flatMap(q => kin(q, 'child')).filter(q => q !== id))), near = [['Parents', byBirth(kin(id, 'parent'))], ['With', kin(id, 'partner')], ['Brothers and sisters', sib], ['Children', byBirth(kin(id, 'child'))]].filter(q => q[1].length), facts = p.facts.filter(f => f.kind !== 'parent' && f.kind !== 'child');
    return [h('div', { class: 'head' }, grow, h('div', {}, h('h1', {}, p.name), h('p', { class: 'soft', style: 'font-size:18px' }, [years(id), (p.also || []).length > 0 && 'also ' + p.also.join(', ')].filter(Boolean).join('; ')), near.length > 0 && h('dl', { class: 'kin' }, near.map(([t, l]) => [h('dt', {}, t), h('dd', {}, people(l))])), near.length > 0 && links(id))),
      tales.length > 0 && part('Stories', stories(tales)), pics.length > 0 && part('Through the years', rows(pics, true)),
      facts.length > 0 && part('What we know, and from whom', h('div', { class: 'lines' }, facts.map(row))),
      other.length > 0 && part('Documents and sound', papersList(other)), near.length > 0 && part('', h('p', { style: 'font-weight:600' }, h('a', { class: 'more', href: '#/tree/' + id }, 'The tree round ' + p.name.split(' ')[0])))];
  },
  tree(id) {
    // without a name: the person with the most people round them, two steps far
    const n = q => new Set([...kin(q, 'parent').flatMap(a => [a, ...kin(a, 'parent')]), ...kin(q, 'partner'), ...kin(q, 'child').flatMap(a => [a, ...kin(a, 'child')])]).size;
    if (!has(P, id)) id = Object.keys(P).sort((a, b) => n(b) - n(a))[0];
    return id ? [h('h1', {}, 'The tree'), tree(id), links(id, ...kin(id, 'parent'), ...kin(id, 'child'))] : [h('h1', {}, 'The tree'), h('p', { class: 'soft' }, 'Nobody is in it yet.')];
  },
  places() {
    const my = la => -Math.log(Math.tan(Math.PI / 4 + la * Math.PI / 360)) * 180 / Math.PI, all = Object.keys(F.places);
    const pts = [...all.map(n => ({ n, at: F.places[n], l: list.filter(x => x.place === n) })), ...unnamed()].map((p, k) => ({ ...p, id: 'p-' + k, x: p.at[1], y: my(p.at[0]) })).sort((a, b) => b.l.length - a.l.length);
    if (!pts.length) return [h('h1', {}, 'Places'), h('p', { class: 'soft' }, 'No place is on the map yet.')];
    const X = pts.map(p => p.x), Y = pts.map(p => p.y), x0 = Math.min(...X), x1 = Math.max(...X), y0 = Math.min(...Y), y1 = Math.max(...Y);
    let s = Math.min(350, Math.max(6, (x1 - x0) * 1.35, (y1 - y0) * 2.6)), cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, d = null;      // s: degrees from left to right
    const land = h('path', { d: window.LAND, fill: 'var(--land)', stroke: 'var(--border)', 'vector-effect': 'non-scaling-stroke' }), world = h('g', {}, land), svg = h('svg', { role: 'img', 'aria-label': 'Map' }, world);
    const spots = pts.map(p => { const x = p.l.find(x => x.s); return h('a', { class: 'spot', href: '#/places', onclick: e => { e.preventDefault(); $(p.id).scrollIntoView({ behavior: still ? 'auto' : 'smooth' }); } }, x ? h('img', { src: 'm/' + x.s, alt: '' }) : h('span', { class: 'dot' }), h('b', {}, p.n)); });
    const box = h('div', { class: 'map' }, svg, spots, h('div', { class: 'zoom' }, h('button', { 'aria-label': 'Nearer', onclick: () => zoom(.5) }, '+'), h('button', { 'aria-label': 'Farther', onclick: () => zoom(2) }, '−')));
    const put = () => { const W = box.clientWidth, H = box.clientHeight; if (!W) return; const k = W / s, on = []; world.setAttribute('transform', `translate(${W / 2 - cx * k} ${H / 2 - cy * k}) scale(${k})`); pts.forEach((p, n) => { const x = W / 2 + (p.x - cx) * k, y = H / 2 + (p.y - cy) * k, free = on.every(q => Math.abs(q[0] - x) > 84 || Math.abs(q[1] - y) > 104); spots[n].hidden = !free; spots[n].style.display = free ? '' : 'none'; if (free) { on.push([x, y]); spots[n].style.transform = `translate(${x}px,${y}px)`; } }); };
    const zoom = f => { s = Math.max(.1, Math.min(360, s * f)); if (f < 1 && s < 4) { cx = pts[0].x; cy = pts[0].y; } put(); };
    svg.addEventListener('pointerdown', e => { d = [e.clientX, e.clientY]; svg.setPointerCapture(e.pointerId); }); svg.addEventListener('pointerup', () => { d = null; }); svg.addEventListener('pointercancel', () => { d = null; });
    svg.addEventListener('pointermove', e => { if (!d) return; const k = box.clientWidth / s; cx -= (e.clientX - d[0]) / k; cy -= (e.clientY - d[1]) / k; d = [e.clientX, e.clientY]; put(); });
    new ResizeObserver(put).observe(box);
    return [h('h1', { class: 'gone' }, 'Places'), box, pts.map(p => h('section', { id: p.id }, h('h2', {}, p.n), p.camera && h('p', { class: 'soft', style: 'margin-bottom:14px' }, 'The camera kept this spot. Nobody has given it a name yet.'), p.l.length ? rows(p.l) : h('p', { class: 'soft' }, 'Known from the tree; no picture yet.')))];
  },
};
/** pictures whose camera kept the spot, while nobody has named the place: those close together are one point on the map */
function unnamed() {
  const g = {}, km = (a, b) => Math.hypot(a[0] - b[0], (a[1] - b[1]) * Math.cos(a[0] * Math.PI / 180)) * 111;
  for (const x of list) if (x.at && !x.place && !copyOf(x)) (g[x.at.map(v => Math.round(v * 5)).join()] ||= []).push(x);
  return Object.values(g).map(l => { const n = Object.keys(F.places).map(n => [km(l[0].at, F.places[n]), n]).sort((a, b) => a[0] - b[0])[0]; return { n: n && n[0] < 30 ? 'Near ' + n[1] : 'No name yet', at: l[0].at, l, camera: true }; });
}
function stepTo(d) { const m = /^#\/item\/(.+)/.exec(location.hash), n = m ? trail.indexOf(m[1]) : -1; if (n >= 0) location.replace('#/item/' + trail[(n + d + trail.length) % trail.length]); }
// grandparents, parents, the person with partners, brothers and sisters, children, grandchildren
function tree(id) {
  const up = byBirth(kin(id, 'parent')), upup = up.flatMap(q => byBirth(kin(q, 'parent'))), mates = kin(id, 'partner'), sib = byBirth(new Set(up.flatMap(q => kin(q, 'child')).filter(q => q !== id))), down = byBirth(kin(id, 'child')), kids = down.flatMap(q => byBirth(kin(q, 'child')));
  const el = new Map(), f = q => { const l = best(q), e = h('a', { class: 'face' + (q === id ? ' me' : ''), href: q === id ? '#/person/' + q : '#/tree/' + q }, h('span', { class: 'in' }, l ? img(l, true, true) : letter(q)), h('b', {}, called(q, l && l.maybe ? null : l)), h('small', {}, years(q))); if (!el.has(q)) el.set(q, e); return e; };
  const pairs = l => { const u = [...new Set(l)], out = []; while (u.length) { const a = u.shift(), b = u.findIndex(q => kin(a, 'partner').includes(q)); out.push(h('div', { class: 'couple' }, f(a), b >= 0 && f(u.splice(b, 1)[0]))); } return out; };
  const g = [pairs(upup), pairs(up), [...sib.map(q => h('div', { class: 'couple' }, f(q))), h('div', { class: 'couple' }, f(id), mates.map(f))], [...new Set(down)].map(q => h('div', { class: 'couple' }, f(q), kin(q, 'partner').filter(m => !el.has(m)).map(f))), [...new Set(kids)].map(q => h('div', { class: 'couple' }, f(q)))];
  const svg = h('svg', { 'aria-hidden': 'true' }), box = h('div', { class: 'tree' }, svg, g.filter(r => r.length).map(r => h('div', { class: 'gen' }, r)));
  const draw = () => { if (!box.isConnected) return; const o = box.getBoundingClientRect(), out = []; for (const [q, e] of el) { const par = kin(q, 'parent').filter(x => el.has(x)); if (!par.length) continue; const c = e.getBoundingClientRect(), a = el.get(par[0]).parentNode.getBoundingClientRect(); if (a.bottom > c.top || c.top - a.bottom > 150) continue;      // a row that went on below: no line through the faces
      const x = c.left + c.width / 2 - o.left, y = c.top - o.top - 8, X = a.left + a.width / 2 - o.left, Y = a.bottom - o.top + 6, m = Y + 22; out.push(h('path', { d: `M${X} ${Y}V${m}H${x}V${y}`, fill: 'none', stroke: 'var(--border)', 'stroke-width': 1.5 })); } svg.replaceChildren(...out); };
  new ResizeObserver(draw).observe(box); return box;
}
/** where the family links of one person, or of the people of a tree, are known from */
function links(...ids) {
  const all = new Map(); for (const id of ids) for (const f of P[id].facts) if (['parent', 'child', 'partner'].includes(f.kind)) all.set(f.source + f.by, f);
  return all.size > 0 && h('p', { class: 'credit', style: 'margin-top:18px' }, 'Family links: ', [...all.values()].map((f, k) => [k > 0 && ' ', ...by(f).slice(1)]));
}
const there = l => l.filter(x => x[2]), NAV = there([['pictures', 'Years', pictures.length], ['tree', 'Tree', Object.keys(P).length], ['stories', 'Stories', F.stories.length], ['places', 'Places', Object.keys(F.places).length + unnamed().length]]);
const MORE = there([['people', 'Everyone', Object.keys(P).length], ['letters', 'Documents and sound', papers.length], ['questions', 'What we do not know yet', (F.asked || []).length + (F.open || []).length]]);
const where = {};
let now = null;
function go() {
  const key = location.hash.replace(/^#\/?/, ''), [v, id] = key.split('/'); if (now !== null) where[now] = scrollY; timers.forEach(clearInterval); timers = [];
  const page = has(V, v) ? V[v](decodeURIComponent(id || '')) : null, on = { item: (items[id] || {}).words ? 'letters' : 'pictures', story: 'stories' }[v] || v;
  $('main').replaceChildren(...[page || [h('h1', {}, 'This page is not here'), h('p', { class: 'soft' }, 'It may have been taken out, or it never was.')]].flat(9).filter(Boolean));
  $('top').replaceChildren(h('a', { class: 'home', href: '#/' }, F.title), h('nav', { 'aria-label': 'Pages' }, NAV.map(([k, t]) => h('a', { href: '#/' + k, class: k === on ? 'on' : null, 'aria-current': k === v ? 'page' : null }, t))));
  const t = $('main').querySelector('h1'); document.title = v && t ? t.textContent + ' · ' + F.title : F.title;
  scrollTo(0, where[key] || 0); if (now !== null) $('main').focus({ preventScroll: true }); now = key;
}
$('foot').append(...MORE.map(([k, t]) => h('a', { href: '#/' + k }, t)), h('p', {}, F.sample ? 'A sample, made from public photographs of the Wright family of Dayton. Mementa has nothing to do with the family, the Library of Congress or the National Archives.' : F.public ? 'A copy for everybody. Each thing in it was opened by the family, one by one.' : F.host ? 'Private, for the family. This copy was made on ' + say(F.host) + '.' : 'Private. These pages are only on this computer.'),
  h('p', { class: 'made' }, h('svg', { viewBox: '0 0 32 32', 'aria-hidden': 'true' }, h('path', { 'fill-rule': 'evenodd', d: 'M16 1a15 15 0 1 0 0 30a15 15 0 1 0 0-30zM12 9.7a2.3 2.3 0 1 0 0 4.6a2.3 2.3 0 1 0 0-4.6zM12 17.7a2.3 2.3 0 1 0 0 4.6a2.3 2.3 0 1 0 0-4.6zM20 9.7a2.3 2.3 0 1 0 0 4.6a2.3 2.3 0 1 0 0-4.6zM20 17.7a2.3 2.3 0 1 0 0 4.6a2.3 2.3 0 1 0 0-4.6z' })), 'Made with Mementa'));
addEventListener('hashchange', go); go();
addEventListener('keydown', e => { if (e.metaKey || e.ctrlKey || e.altKey || e.target.closest && e.target.closest('video,audio,input')) return; if (e.key === 'ArrowRight') stepTo(1); if (e.key === 'ArrowLeft') stepTo(-1); });
