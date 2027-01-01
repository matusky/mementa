// The pages of the archive. Everything comes from data.js in this folder; nothing is asked from outside.
'use strict';
const F = window.FAMILY, $ = document.getElementById.bind(document), P = F.people, I = F.items, T = F.things || {};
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
const kin = (id, kind) => [...new Set(P[id].facts.filter(f => f.kind === kind && !f.out).map(f => f.other))];
const byBirth = l => [...l].sort((a, b) => (year((picks(a).birth || {}).date) || 9999) - (year((picks(b).birth || {}).date) || 9999));
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
let timers = [];

// ---- who is looking ----
/** S: the family through the eyes of one person, from see/<person>.js. people: [how near, side, what they call them, how they are related]; items, stories, places: [how much, how near, why]. null: the family as it is */
let S = null, all = false;      // all: also those who are not on your side
let guest = false;
const far = () => S ? S.far : 1, keep = { get: k => { try { return localStorage.getItem('mementa ' + F.title + ' ' + k); } catch { return null; } }, set: (k, v) => { try { v == null ? localStorage.removeItem('mementa ' + F.title + ' ' + k) : localStorage.setItem('mementa ' + F.title + ' ' + k, v); } catch { } } };
const nm = id => S && S.people[id] ? S.people[id][2] : P[id].name, line = id => S && S.people[id] && S.people[id][3] || '';
const near = id => S ? S.people[id][0] : 0, on = id => !S || all || near(id) < far();
const nobody = x => !(x.who || []).length, shown = x => !S || all || !S.items[x.id] || S.items[x.id][1] < far() || nobody(x), why = (t, id) => S && S[t][id] && S[t][id][2];
const much = (t, l, key) => S ? [...l].sort((a, b) => S[t][key(b)][0] - S[t][key(a)][0]) : l;
const FREE = !F.public && !F.host;      // at home the keeper may look through every pair of eyes; a visitor of a web host comes with their own link
const script = src => new Promise((yes, no) => { const e = h('script', { src }); e.onload = () => { e.remove(); yes(); }; e.onerror = () => { e.remove(); no(); }; document.head.append(e); });
async function see(id) {
  if (id && has(P, id)) try {
    await script('see/' + id + '.js'); S = window.SEE; for (const i of S.order) { const w = keep.get('word ' + id + ' ' + i); if (w) S.people[i][2] = w; }
    keep.set('me', id); return;
  } catch { }
  S = null; keep.set('me', null);
}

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
  const b = look.box, H = Math.min(1, x.r * 1.25, Math.max(b[3], b[2] * x.r * 1.15) * (look.room || 2.1)), W = H * .8 / x.r, X = Math.max(0, Math.min(1 - W, b[0] + b[2] / 2 - W / 2)), Y = Math.max(0, Math.min(1 - H, b[1] + b[3] / 2 - H * (look.room ? .5 : .47)));
  i.style.cssText = `width:${100 / W}%;height:${100 / H}%;left:${-X / W * 100}%;top:${-Y / H * 100}%`;
  return h('span', { class: 'cut' }, i);
}
const letter = id => h('span', { class: 'no', 'aria-hidden': 'true' }, nm(id)[0]);
const round = id => { const l = best(id); return l && h('span', { class: 'round' }, img(l, true, true)); };
const called = (id, l) => (l && l.maybe ? 'Maybe ' : '') + nm(id);
/** a face that changes through the years. e.show(n) shows one of them. */
function changing(id, e, lazy, L = looks(id), first = best(id), word = called) {
  const i = h('i'), tip = h('span', { class: 'tip' }); let at = Math.max(0, L.indexOf(first));
  const words = () => { const l = L[at]; i.textContent = l.x.date ? brief(l.x.date) : ''; tip.textContent = word(id, l); e.setAttribute('aria-label', word(id, l) + (l.x.date ? ', ' + say(l.x.date) : '')); if (e.told) e.told(at, l); };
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
const face = id => h('a', { class: 'face', href: '#/person/' + id, 'aria-label': nm(id) }, best(id) ? img(best(id), true, true) : letter(id), h('span', { class: 'tip' }, called(id, best(id))));
const people = l => h('div', { class: 'people' }, l.map(w => { const id = w.id || w; return h('a', { href: '#/person/' + id }, round(id), (w.sure === 'maybe' ? 'maybe ' : '') + nm(id)); }));

// ---- pictures as links ----
const play = () => h('span', { class: 'play', 'aria-hidden': 'true' });
const ratio = x => !x.s ? 1.25 : Math.max(.6, Math.min(2, x.r || 1.33));
const about = x => [name(x), say(x.date)].filter(Boolean).join(', ');
function tile(x, because) {
  const at = { href: '#/item/' + x.id, style: '--r:' + ratio(x), 'data-fly': 'i:' + x.id };
  if (!x.s) return h('a', { class: 'tile text', ...at }, h('b', {}, about(x)), x.words && [...x.words].sort((a, b) => b[1].length - a[1].length)[0][1].slice(0, 150) + '…');
  return h('a', { class: 'tile', 'aria-label': about(x), ...at }, h('img', { src: 'm/' + x.s, alt: '', loading: 'lazy' }), x.kind === 'film' && play(), because && h('span', { class: 'why' }, because), h('span', { class: 'tip' }, about(x)));
}
/** pictures in even rows, with the number of each year. Long lists come in parts, when the end of the page is near. */
function rows(l, numbers, reasons) {
  let last = null, n = 0; const out = h('div', { class: 'rows' + (reasons ? ' said' : '') });
  const more = () => {
    for (const end = Math.min(l.length, n + 120); n < end; n++) {
      const x = l[n], y = brief(x.date), t = tile(x, reasons && (reasons === true ? why('items', x.id) : reasons(x))); if (!numbers || y === last) { out.append(t); continue; }
      last = y; const r = y.length > 4 ? .8 : .95; out.append(h('div', { class: 'pair', style: '--r:' + (r + ratio(x)) }, h('div', { class: 'num' + (y.length > 4 ? ' long' : ''), style: '--r:' + r }, y), t));
    }
    if (n < l.length) end.observe(out.lastChild);
  };
  const end = new IntersectionObserver(e => { if (e.some(q => q.isIntersecting)) { end.disconnect(); more(); } }, { rootMargin: '1200px' });
  more(); return out;
}
const part = (t, ...kids) => h('section', {}, t && h('h2', {}, t), kids);
const paras = t => t.split(/\n\s*\n/).map(p => h('p', {}, p));
const stories = l => h('div', { class: 'cards' }, l.map(s => { const x = s.items.map(i => items[i]).find(x => x.s); return h('a', { class: 'card', href: '#/story/' + s.id }, x && h('span', { class: 'pic' }, h('img', { src: 'm/' + x.s, alt: '', loading: 'lazy' })), h('b', {}, s.title), why('stories', s.id) && h('span', { class: 'because' }, why('stories', s.id)), h('span', { class: 'say' }, s.text.split(/(?<=[.?!])\s/)[0])); }));
const web = (u, t) => /^https?:/.test(u || '') ? h('a', { class: 'link', href: u, rel: 'noreferrer' }, t) : t;
const by = f => ['Source: ', f.item ? h('a', { class: 'link', href: '#/item/' + f.item }, f.source) : web(f.link, f.source), f.source === f.by ? '.' : '. Said by ' + f.by + '.'];
// ---- things and pets: a page like a person's, and never in the tree ----
const onThing = id => !S || all || !S.things || !S.things[id] || S.things[id][1] < far();
const tagOf = (id, x) => (x.things || []).find(w => w.id === id);
const inIt = id => list.filter(x => (x.things || []).some(w => w.id === id && w.sure !== 'maybe'));
function thingPic(id) {
  const x = items[T[id].portrait];
  if (x?.s && tagOf(id, x)?.sure !== 'maybe') return x;
  return inIt(id).filter(x => x.s && isPicture(x)).sort(byYear)[0];
}
function thingYears(t, pics) {
  const dates = k => [...new Set(t.facts.filter(f => f.kind === k && f.date && f.sure !== 'maybe').map(f => f.date))];
  const pet = t.kind === 'pet', a = dates(pet ? 'birth' : 'made'), b = dates(pet ? 'death' : 'gone');
  const ends = [a.length === 1 && (pet ? 'Born ' : 'Made ') + say(a[0]), b.length === 1 && (pet ? 'Died ' : 'Gone ') + say(b[0])].filter(Boolean);
  if (ends.length) return ends.join(' · ');
  const years = [...new Set(pics.map(x => x.date && brief(x.date)).filter(Boolean))];
  return years.length > 1 ? 'In pictures from ' + years[0] + ' to ' + years[years.length - 1] : '';
}
/** Keep the whole scene in view. Remember the picture when someone opens a story and comes back. */
const lastPicture = new Map();
function album(id, pics, first) {
  const link = h('a', { class: 'scene', onclick: e => { if (dragged) e.preventDefault(); else trail = pics.map(x => x.id); } });
  const caption = h('figcaption', { 'aria-live': 'polite', 'aria-atomic': 'true' });
  const prev = h('button', { 'aria-label': 'Previous picture', onclick: () => show(at - 1) }, '←');
  const next = h('button', { 'aria-label': 'Next picture', onclick: () => show(at + 1) }, '→');
  const range = h('input', { type: 'range', min: 0, max: pics.length - 1, step: 1, 'aria-label': 'Through the years', oninput: e => show(+e.target.value) });
  const number = h('output'), controls = h('div', { class: 'browse' }, prev, range, number, next);
  let at, start, down, dragged = false;
  function show(n) {
    if (n === at || n < 0 || n >= pics.length) return;
    at = n; const x = pics[n], when = say(x.date), film = x.kind === 'film';
    lastPicture.set(id, x.id);
    link.href = '#/item/' + x.id;
    link.replaceChildren(h('img', { src: 'm/' + (x.kind === 'photo' && (x.l || x.m) || x.s), alt: about(x) }));
    if (film) link.append(play());
    prev.disabled = n === 0; next.disabled = n === pics.length - 1;
    number.textContent = (n + 1) + ' of ' + pics.length;
    range.value = n; range.setAttribute('aria-valuetext', [when, number.textContent].filter(Boolean).join(', '));
    const withThem = (x.who || []).filter(w => w.role === 'in' && has(P, w.id));
    const text = [x.title, x.place].filter(Boolean).join(' · ');
    caption.replaceChildren(...[when && h('b', {}, when), text && h('span', {}, text), withThem.length > 0 && people(withThem)].filter(Boolean));
  }
  const moved = (a, b) => {
    const dx = b.clientX - a.clientX, dy = b.clientY - a.clientY;
    if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.6) show(at + (dx < 0 ? 1 : -1));
  };
  link.addEventListener('touchstart', e => { start = e.touches.length === 1 ? e.touches[0] : null; }, { passive: true });
  link.addEventListener('touchend', e => {
    if (!start) return;
    moved(start, e.changedTouches[0]); start = null;
  });
  // The same with a mouse. A drag is no press on the picture: the click that comes right after it opens nothing.
  link.addEventListener('dragstart', e => e.preventDefault());
  link.addEventListener('pointerdown', e => { down = e.pointerType === 'mouse' && e.button === 0 ? e : null; });
  link.addEventListener('pointermove', e => {
    if (!down || dragged) return;
    if (!(e.buttons & 1)) { down = null; return; }      // let go outside of the picture
    if (Math.hypot(e.clientX - down.clientX, e.clientY - down.clientY) > 6) { dragged = true; link.setPointerCapture(e.pointerId); }
  });
  const letGo = e => {
    if (dragged && e.type === 'pointerup') moved(down, e);
    down = null; if (dragged) setTimeout(() => { dragged = false; });
  };
  link.addEventListener('pointerup', letGo); link.addEventListener('pointercancel', letGo);
  const saved = pics.findIndex(x => x.id === lastPicture.get(id));
  show(saved >= 0 ? saved : Math.max(0, pics.indexOf(first)));
  const figure = h('figure', { class: 'album' + (pics.length > 1 ? ' sequence' : '') }, link, pics.length > 1 && controls, caption);
  figure.step = d => show(at + d); return figure;
}
/** the small square picture of a thing: the part with it stays in sight */
const thingImg = (id, x) => { const b = ((x.things || []).find(w => w.id === id) || {}).box; return h('img', { src: 'm/' + x.s, alt: '', loading: 'lazy', style: b && `object-position:${Math.round(Math.max(0, Math.min(1, (b[0] + b[2] / 2 - .5) * 1.8 + .5)) * 100)}% ${Math.round(Math.max(0, Math.min(1, (b[1] + b[3] / 2 - .5) * 1.8 + .5)) * 100)}%` }); };
const things = l => h('div', { class: 'people' }, l.map(w => { const id = w.id || w, x = thingPic(id); return h('a', { href: '#/thing/' + id }, x && h('span', { class: 'round' }, thingImg(id, x)), (w.sure === 'maybe' ? 'maybe ' : '') + T[id].name); }));
const thingTiles = l => h('div', { class: 'kids spots' }, l.map(id => { const x = thingPic(id); return h('a', { href: '#/thing/' + id }, h('span', { class: 'pic' }, x ? thingImg(id, x) : h('span', { class: 'no', 'aria-hidden': 'true' }, T[id].name.replace(/^the /i, '').slice(0, 1).toUpperCase())), h('b', {}, T[id].name), h('small', {}, why('things', id) || T[id].what)); }));
/** a face that one can move through the years */
function grown(id, L, first, word) {
  const e = h('a', { class: 'face grow' }), out = h('output'), r = L.length > 1 && h('input', { type: 'range', min: 0, max: L.length - 1, step: 1, 'aria-label': 'Year', oninput: () => e.show(+r.value) });
  e.told = (n, l) => { e.href = '#/item/' + l.x.id; out.textContent = l.x.date ? brief(l.x.date) : 'No year'; out.className = out.textContent.length > 5 ? 'long' : ''; if (r) { r.value = n; r.setAttribute('aria-valuetext', out.textContent); } };
  changing(id, e, false, L, first, word); return h('div', {}, e, h('div', { class: 'run' }, out, r));
}
const theirs = id => Object.keys(T).filter(t => T[t].facts.some(f => f.person === id && f.sure !== 'maybe'));
const papersList = l => h('div', { class: 'lines' }, l.map(x => h('div', { class: x.s && 'seen' }, x.s && h('a', { class: 'small', href: '#/item/' + x.id, tabindex: -1, 'aria-hidden': 'true' }, h('img', { src: 'm/' + x.s, alt: '', loading: 'lazy' })), h('a', { href: '#/item/' + x.id }, h('b', {}, name(x))), h('span', { class: 'from' }, [say(x.date), x.place].filter(Boolean).join(', ')))));

let trail = [];      // the row somebody came along: the arrows go on in it
addEventListener('click', e => { const a = e.target.closest && e.target.closest('.rows a[href^="#/item/"]'); if (a) trail = [...a.closest('.rows').querySelectorAll('a[href^="#/item/"]')].map(q => q.hash.slice(7)); });

// ---- the family through one person's eyes ----
const cap = t => t[0].toUpperCase() + t.slice(1), DOUBT = ['birth', 'death'];
const tales = () => much('stories', F.stories, s => s.id).filter(s => !S || all || S.stories[s.id][1] < far());
const versions = (id, kind) => { const l = P[id].facts.filter(f => f.kind === kind && f.date); return new Set(l.map(f => f.date)).size > 1 ? l.sort((a, b) => (b.picked || 0) - (a.picked || 0)) : []; };
/** a fact that is known in two ways: the picked one, and with one touch the other */
function disputed(l, row) {
  const all = l.map(row), e = h('div', { class: 'disputed' }), show = n => { e.replaceChildren(all[n], h('p', { class: 'soft' }, l[n].picked ? 'The family shows this one.' : l.some(f => f.picked) ? 'This is the other version. It stays, with the person who said it.' : 'Nobody has picked one yet.'), h('button', { class: 'two', onclick: () => { show((n + 1) % all.length); e.querySelector('button').focus(); if (!still) e.firstChild.animate([{ opacity: 0, transform: 'translateY(8px)' }, { opacity: 1, transform: 'none' }], 350); } }, n + 1 < all.length ? 'Show the other version' : 'Back to the first one')); };
  show(0); return e;
}
const person = (id, big) => { const l = best(id); return h('a', { class: 'who' + (big ? ' big' : ''), href: '#/person/' + id, 'data-fly': 'p:' + id, 'aria-label': nm(id) + (line(id) ? ', ' + line(id) : '') }, h('span', { class: 'in' }, l ? img(l, false, !big) : letter(id)), h('b', {}, nm(id)), h('small', {}, line(id) || years(id))); };
/** the groups come from see/<person>.js, so the one list in looking.py decides them */
const wall = () => S.rings.map(([a, b, t]) => { const l = S.order.filter(id => near(id) >= a && near(id) <= b && on(id)); return l.length > 0 && h('section', { class: 'ring r' + a }, h('h2', {}, t), h('div', { class: 'wall' }, l.map(id => person(id, id === S.me)))); });
function mine() {
  const l = much('items', pictures.filter(x => x.s && shown(x)), x => x.id), away = S.order.filter(id => near(id) === far()).length, spots = much('places', Object.keys(F.places), n => n).filter(on2), s = tales();
  function on2(n) { return all || S.places[n][1] < far(); }
  return [h('h1', { class: 'gone' }, F.title), wall(),
    !all && away > 0 && h('p', { class: 'rest' }, `${away} more ${away > 1 ? 'people are' : 'person is'} in this archive, not on your side. `, h('button', { class: 'link', onclick: () => turn(() => { all = true; }) }, 'Show everyone')),
    l.length > 0 && part('Pictures', rows(l.slice(0, 14), false, true), h('p', { class: 'on' }, h('a', { class: 'more', href: '#/pictures' }, `All ${l.length} through the years`))),
    spots.length > 0 && part('Places', h('div', { class: 'kids spots' }, spots.slice(0, 6).map(n => { const x = much('items', list.filter(x => x.place === n && x.s && shown(x)), x => x.id)[0]; return h('a', { href: '#/places', 'data-fly': 's:' + n }, x ? h('span', { class: 'pic' }, h('img', { src: 'm/' + x.s, alt: '' })) : h('span', { class: 'pic' }), h('b', {}, n), h('small', {}, why('places', n))); }))),
    s.length > 0 && part('Stories', stories(s.slice(0, 3)))];
}
/** "You are: Nora", and the switch between your side and everyone */
function bar() {
  const e = $('bar'), page = location.hash; if (F.public) return;
  e.hidden = page.startsWith('#/new') || guest && !S;
  e.replaceChildren(...[S ? h('a', { class: 'iam', href: '#/me', 'aria-label': 'You are: ' + P[S.me].name + '. Change' }, round(S.me) || h('span', { class: 'round' }), h('span', {}, h('small', {}, 'You are: '), h('b', {}, P[S.me].name.split(' ')[0]))) : h('a', { class: 'iam', href: FREE ? '#/me' : '#/new' }, h('b', {}, 'Which one are you?')),
    S && S.order.some(id => near(id) === far()) && h('div', { class: 'switch', role: 'group', 'aria-label': 'Whom to show' }, [['My family', false], ['Everyone', true]].map(([t, v]) => h('button', { 'aria-pressed': String(all === v), onclick: () => all !== v && turn(() => { all = v; }) }, t)))].filter(Boolean));
  const strip = $('strip'); strip.hidden = !(F.sample === 'two-sides') || /^#\/(item|story|thing\/|person|me|new|find)/.test(page);
  if (!strip.firstChild && !strip.hidden) strip.append(...byBirth(F.ask.filter(best)).map(id => h('button', { 'data-id': id, onclick: () => S && S.me === id || turn(() => see(id)) }, round(id), h('span', {}, P[id].name.split(' ')[0]))));
  for (const b of strip.children) { const me = !!S && b.dataset.id === S.me; b.setAttribute('aria-pressed', String(me)); if (me && strip.dataset.me !== b.dataset.id) { strip.dataset.me = b.dataset.id; strip.scrollTo({ left: b.offsetLeft - strip.clientWidth / 2 + 30, behavior: still ? 'auto' : 'smooth' }); } }
}
/** the change that you can watch: every face, picture and place goes from where it was to where it is now */
let turning = 0;
async function turn(change, to) {
  const mark = ++turning, before = new Map(), H = innerHeight;
  for (const e of document.querySelectorAll('main [data-fly]')) { const b = e.getBoundingClientRect(); if (b.width && !before.has(e.dataset.fly)) before.set(e.dataset.fly, { e, b, t: (e.querySelector('b') || {}).textContent }); }
  await change(); if (mark !== turning) return;
  if (to != null && location.hash !== to) { history.pushState(null, '', to); go(); } else go(true);
  if (still) return;
  const here = new Set(), ease = 'cubic-bezier(.3,.75,.15,1)'; let n = 0;
  const moves = [...document.querySelectorAll('main [data-fly]')].map(e => [e, e.getBoundingClientRect()]);
  for (const [e, b] of moves) {
    const o = before.get(e.dataset.fly); if (!b.width || here.has(e.dataset.fly)) continue; here.add(e.dataset.fly);
    const inView = r => r.bottom > -60 && r.top < H + 60; if (!inView(b) && !(o && inView(o.b))) continue;
    if (!o) { e.animate([{ opacity: 0, scale: .82 }, { opacity: 1, scale: 1 }], { duration: 500, delay: 300, easing: ease, fill: 'backwards' }); continue; }
    const pic = q => q.querySelector('.cut,img'), a = pic(e), c = pic(o.e), src = q => (q.matches('img') ? q : q.querySelector('img')).getAttribute('src');
    if (a && c && a.className === c.className && src(a) === src(c)) a.replaceWith(c);      // the same picture goes along, so that nothing blinks
    const top = Math.max(-b.height - 80, Math.min(H + 80, o.b.top)), dx = o.b.left - b.left, dy = top - b.top; e.style.transformOrigin = '0 0'; e.style.zIndex = 3;
    e.animate([{ translate: `${dx}px ${dy}px`, scale: o.b.width / b.width }, { translate: '0 0', scale: 1 }], { duration: 850, delay: Math.min(n++, 24) * 14, easing: ease, fill: 'backwards' }).finished.then(() => { e.style.zIndex = ''; }, () => { });
    const l = e.querySelector('b'); if (l && o.t && o.t !== l.textContent) { l.dataset.was = o.t; l.classList.add('turned'); setTimeout(() => { l.classList.remove('turned'); delete l.dataset.was; }, 1700); }
  }
  for (const [k, { e, b }] of before) if (!here.has(k) && b.bottom > 0 && b.top < H) {      // those who are not on this side go
    const g = h('div', { class: 'gone-by', 'aria-hidden': 'true', style: `left:${b.left}px;top:${b.top}px;width:${b.width}px;height:${b.height}px` }); g.append(e); e.removeAttribute('data-fly'); document.body.append(g);
    g.animate([{ opacity: 1, scale: 1 }, { opacity: 0, scale: .8 }], { duration: 420, easing: 'ease-out', fill: 'forwards' }).finished.then(() => g.remove(), () => g.remove());
  }
}
/** "Which one are you?" first: somebody who is new here, and whom the keeper has not said yes to yet */
function which(first) {
  const from = first && F.sample ? F.door : null, ids = (from ? from.likely : F.ask || []).filter(id => has(P, id)), sorted = first ? ids : S ? S.order.filter(id => ids.includes(id)) : byBirth(ids);
  const pick = (id, big) => { const e = person(id, false), l = best(id); e.querySelector('b').textContent = P[id].name; e.querySelector('small').textContent = years(id); e.href = '#/'; e.addEventListener('click', q => { q.preventDefault(); first ? say(id) : turn(() => see(id), '#/'); }); return e; };
  const box = h('div'), send = t => [h('p', { class: 'letter' }, t), h('button', { class: 'press', onclick: e => { const b = e.currentTarget; navigator.clipboard ? navigator.clipboard.writeText(t).then(() => { b.textContent = 'Copied'; }) : getSelection().selectAllChildren(b.previousSibling); } }, 'Copy it')];
  const until = 'Until then you see the family as it is, with full names.';
  function say(id) {
    box.replaceChildren(h('h1', {}, 'You are ' + P[id].name + '.'), h('div', { class: 'one' }, person(id)), h('p', { class: 'lead' }, 'The person who keeps this archive says yes to that. Then your own people come first, by the names you use. ' + until),
      ...(F.sample ? [h('p', { class: 'able' }, h('button', { class: 'press', onclick: () => turn(() => see(id), '#/') }, 'Be the keeper: say yes')), h('p', { class: 'soft' }, 'Only the sample lets you do both.')] : send(`This is ${P[id].name}. I am looking at our family archive. Please say yes that it is me.`)),
      h('p', { class: 'able' }, h('button', { class: 'link', onclick: start_ }, 'That is not me'), h('a', { class: 'link', href: '#/' , onclick: () => { S = null; } }, 'See the family as it is'))); scrollTo(0, 0);
  }
  function other() {
    const name = h('input', { id: 'w-name', autocomplete: 'name' }), word = h('select', { 'aria-label': 'How you are related' }, 'daughter,son,wife,husband,partner,sister,brother,cousin,niece,nephew,granddaughter,grandson,friend'.split(',').map(w => h('option', {}, w))), of = h('select', { 'aria-label': 'To whom' }, byBirth(Object.keys(P)).map(id => h('option', { value: id }, P[id].name))), out = h('div');
    box.replaceChildren(h('h1', {}, 'How do you belong here?'), h('div', { class: 'form' }, h('label', { for: 'w-name' }, 'Your name'), name, h('p', {}, 'I am the ', word, ' of ', of, '.')), h('p', { class: 'able' }, h('button', { class: 'press', onclick: () => { if (!name.value.trim()) return name.focus(); out.replaceChildren(h('p', { class: 'lead' }, 'Send this to the person who keeps the archive. They put you into the tree and say yes. ' + until), ...send(`My name is ${name.value.trim()}. I am the ${word.value} of ${P[of.value].name}. Please put me into the family tree.`)); } }, 'Go on'), h('button', { class: 'link', onclick: start_ }, 'Back')), out); scrollTo(0, 0); name.focus();
  }
  function start_() {
    const top = from ? from.likely.slice(0, 3) : [], own = !first && !FREE && S;      // own: they came with their own link
    box.replaceChildren(...[h('h1', {}, own ? 'You are ' + P[S.me].name + '.' : 'Which one are you?'), own && h('div', { class: 'one' }, person(S.me)), from && h('p', { class: 'lead' }, 'You came in as ', h('b', {}, from.address), '.'), top.length > 0 && h('div', { class: 'wall likely' }, top.map(id => pick(id))), top.length > 0 && h('h2', {}, 'Or one of these'), !own && h('div', { class: 'wall' }, sorted.filter(id => !top.includes(id)).map(id => pick(id))),
      own ? h('p', { class: 'able' }, h('button', { class: 'link', onclick: () => { keep.set('link', null); turn(() => see(null), '#/'); } }, 'That is not me')) : h('p', { class: 'able' }, h('button', { class: 'press', onclick: other }, 'I am not here'), !first && S && h('button', { class: 'link', onclick: () => turn(() => see(null), '#/') }, 'Nobody: show the family as it is'), !first && F.sample === 'two-sides' && h('a', { class: 'link', href: '#/new' }, 'See what a new visitor sees')),
      !first && S && S.asks.length > 0 && part('What do you call them?', h('div', { class: 'form' }, S.asks.map(id => h('p', {}, h('label', {}, h('span', {}, `${P[id].name}, ${line(id)}`), h('input', { value: keep.get('word ' + S.me + ' ' + id) || '', onchange: e => { const w = e.target.value.trim(); keep.set('word ' + S.me + ' ' + id, w || null); S.people[id][2] = w || P[id].name; } })))), h('p', { class: 'soft' }, 'This device remembers it. The person who keeps the archive can write it down for good.')))].filter(Boolean));
  }
  start_(); return [box];
}

const V = {
  ''() {
    if (S) return mine();
    const all = byBirth(Object.keys(P)), front = all.filter(id => looks(id).length).slice(0, 40), films = pictures.filter(x => x.kind === 'film' && x.s), rest = c => front.length % c ? c - front.length % c : c;
    const T = front.map((id, n) => changing(id, h('a', { class: 'face', href: '#/person/' + id }), n > 5)); let k = 0;
    if (!still && T.length) timers.push(setInterval(() => { if (document.hidden) return; T[(k += 3) % T.length].next(); if (k % T.length === 0) k++; }, 1300));
    const can = LIVE && h('nav', { class: 'can', 'aria-label': 'What you can do' }, [['add', 'Add photos, films, and documents'], ['tell', 'Tell about a picture'], ['interview', 'Record an interview'], ['faces', 'Who is this?'], ['pets', 'Which pet is this?'], ['worth', 'What else is worth a page?'], ['right', 'Is this right?'], ['lookers', 'Who may look']].map(([k, t]) => h('a', { href: 'live/#' + k }, t)), JSON.parse(document.documentElement.dataset.more || '[]').map(([to, t]) => h('a', { href: to }, t)), document.documentElement.dataset.live === 'house' && h('a', { href: 'live/house/' }, 'Where was this taken? (early)'));
    return [h('h1', { class: T.length ? 'gone' : null }, F.title), can,
      T.length > 0 && h('div', { class: 'faces' }, T, h('a', { class: 'everyone', href: '#/people', style: `--c2:${rest(2)};--c3:${rest(3)};--c5:${rest(5)}` }, 'Everyone')),
      !T.length && all.length > 0 && part('', people(all)),
      F.stories.length > 0 && part('Stories', stories(F.stories.slice(0, 3)), F.stories.length > 3 && h('p', { style: 'margin-top:24px;font-weight:600' }, h('a', { class: 'more', href: '#/stories' }, `All ${F.stories.length} stories`))),
      films.length > 0 && part(films.length > 1 ? 'Films' : 'A film', rows(films)), pictures.length > 0 && part('Through the years', rows(pictures, true))];
  },
  pictures: y => [h('h1', {}, y ? (y.endsWith('s') ? 'The ' : '') + y : 'Through the years'), rows(pictures.filter(x => shown(x) && year(x.date).startsWith(y.replace(/0s$/, ''))), !/^\d{4}$/.test(y)), y && h('p', { class: 'on' }, h('a', { class: 'more', href: '#/pictures' }, 'All the years'))],
  stories: () => [h('h1', {}, 'Stories'), stories(tales())],
  letters: () => [h('h1', {}, 'Documents and sound'), papersList(papers.filter(shown))],
  me: () => which(false),
  new() { S = null; return which(true); },
  questions: () => [h('h1', {}, 'What we do not know yet'), h('ul', { class: 'ask' }, [...F.asked || [], ...F.open || []].map(q => h('li', {}, q)))],
  people() { if (S) return [h('h1', {}, all ? 'Everyone' : 'Your family'), wall()]; const every = byBirth(Object.keys(P)), w = every.filter(id => best(id)), no = every.filter(id => !best(id)); return [h('h1', {}, 'Everyone'), part('', h('div', { class: 'kids' }, w.map(id => h('div', {}, face(id), h('b', {}, called(id, best(id))), h('small', {}, years(id)))))), no.length > 0 && part('No picture yet', people(no))]; },
  story(id) {
    const s = F.stories.find(s => s.id === id); if (!s) return null;
    const l = s.items.map(i => items[i]), x = l.find(x => x.s && x.kind === 'photo') || l.find(x => x.s);
    return [h('div', { class: 'opening' }, x && h('a', { class: 'pic', href: '#/item/' + x.id, 'aria-label': about(x) }, h('img', { src: 'm/' + (x.kind === 'photo' && x.m || x.s), alt: '' })),
      h('div', {}, h('h1', {}, s.title), h('div', { class: 'words' }, paras(s.text)), h('p', { class: 'credit', style: 'margin:20px 0' }, s.source && s.source !== 'Told by ' + s.by && ['Source: ', web(s.link, s.source), '. '], `Told by ${s.by}.${s.written_by ? ' Written down by ' + s.written_by + '.' : ''}`), people(s.people), (s.things || []).length > 0 && things(s.things))), l.length > 1 && rows(l.filter(q => q !== x))];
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
    else if (x.m || x.s) { const i = h('img', { src: 'm/' + (x.m || x.s), alt: name(x) }); see = whole([i, who.filter(w => w.box).map(w => h('a', { class: 'spot-face', href: '#/person/' + w.id, 'aria-label': nm(w.id), style: ['left', 'top', 'width', 'height'].map((k, q) => `${k}:${w.box[q] * 100}%`).join(';') }, h('span', { class: 'tip' }, (w.sure === 'maybe' ? 'Maybe ' : '') + nm(w.id))))], x.r); i.onload = () => { if (!x.r) see.style.setProperty('--r', i.naturalWidth / i.naturalHeight); see.style.maxWidth = i.naturalWidth * 1.6 + 'px'; }; }
    else if (x.cannot) see = h('p', { class: 'soft' }, 'This computer has no program that can show this file. It is safe in the archive.');
    const tales = F.stories.filter(s => s.items.includes(id)), stage = see && h('div', { class: 'stage' }, see, step(-1, 'back', '←', 'Before'), step(1, 'next', '→', 'Next'));
    if (stage && x.kind === 'photo') { let a = null; stage.addEventListener('touchstart', e => { a = [e.touches[0].clientX, e.touches[0].clientY]; }, { passive: true }); stage.addEventListener('touchend', e => { const d = e.changedTouches[0].clientX - a[0]; if (Math.abs(d) > 56 && Math.abs(d) > 1.6 * Math.abs(e.changedTouches[0].clientY - a[1])) stepTo(d < 0 ? 1 : -1); }); }
    const voices = list.filter(q => (q.marks || []).some(k => k[1] === id)).map(q => { const k = q.marks.find(k => k[1] === id), a = q.m && h(q.kind === 'film' ? 'video' : 'audio', { src: 'm/' + q.m + (k[0] ? '#t=' + k[0] : ''), controls: true, preload: 'metadata', playsinline: true }), end = q.marks.map(k => k[0]).filter(t => t > k[0])[0] ?? 1e9; return h('div', { class: 'voice' }, h('b', {}, k[3]), h('span', { class: 'soft' }, ', ' + say(q.date)), a, (q.words || []).filter(w => w[0] == null || w[0] >= k[0] - 1 && w[0] < end).map(w => h('p', {}, w[1])), h('p', { class: 'from' }, h('a', { class: 'link', href: '#/item/' + q.id }, 'The whole recording'))); });
    const switcher = (of || copies.length > 0) && h('p', { class: 'which' }, h('a', { href: '#/item/' + (of || x).id, 'aria-current': of ? null : 'true' }, 'As it is'), (of ? list.filter(q => copyOf(q) === of) : copies).map((q, k, l) => h('a', { href: '#/item/' + q.id, 'aria-current': q.id === id ? 'true' : null }, 'Repaired copy' + (l.length > 1 ? ' ' + (k + 1) : ''))));
    const changed = x.made && h('p', { class: 'changed' }, h('b', {}, 'A copy that was changed. '), x.made.how, x.made.faces && ' A program drew the faces: they may not look like the person.', x.made.color && ' The colors are a guess.');
    const able = LIVE && !of && h('p', { class: 'able' }, x.kind === 'photo' && h('a', { href: 'live/#tell/item/' + id }, 'Tell about this one'), h('a', { href: 'live/#inside/' + id }, 'What’s in this?'), h('a', { href: 'live/#where/' + id }, 'Say when and where'), x.kind === 'photo' && h('a', { href: 'live/#repair/' + id }, 'Make a repaired copy'));
    const parts = (x.scenes || []).length > 1 && h('div', { class: 'scenes' }, x.scenes.map(([t, s]) => h('button', { onclick: () => jump(t), 'aria-label': 'Go to ' + clock(t) }, h('img', { src: 'm/' + s, alt: '', loading: 'lazy' }), h('i', {}, clock(t)))));
    return [stage, parts, h('div', { class: 'about', style: stage ? null : 'position:relative' }, h('h1', {}, name(x)), h('p', { class: 'soft' }, [say(x.date), x.place].filter(Boolean).join(', ') || 'When and where: not known.'), why('items', id) && h('p', { class: 'because' }, why('items', id) + '.'), switcher, changed, of && (of.who || []).length > 0 && people(of.who.filter(w => has(P, w.id))),
      ['in', 'wrote', 'speaks', 'named'].map(r => { const l = who.filter(w => w.role === r); return l.length > 0 && h('div', {}, role[r] && h('p', { class: 'soft', style: 'margin-bottom:6px' }, role[r]), people(l)); }),
      (x.things || []).length > 0 && things(x.things),
      (x.labels || []).length > 0 && h('p', {}, 'Not said yet who this is: ' + x.labels.join(', ')), x.note && h('p', {}, x.note), (x.marks || []).some(k => k[1]) && rows([...new Set(x.marks.map(k => k[1]).filter(k => k && has(items, k)))].map(k => items[k])), voices.length > 0 && h('div', { class: 'voices' }, h('h2', {}, 'Told about this picture'), voices), able,
      cues.length > 0 && h('div', { class: 'words' }, cues),
      tales.length > 0 && h('p', {}, tales.length > 1 ? 'In the stories ' : 'In the story ', tales.map((s, k) => [k > 0 && ', ', h('a', { class: 'link', href: '#/story/' + s.id }, s.title)])),
      h('p', { class: 'credit' }, x.credit && [x.credit, ' ', x.link && web(x.link, 'Its page'), x.link && '. '], who.length > 0 && 'Names from ' + [...new Set(who.map(w => w.by))].join(', ') + '. ', x.date && x.date_from && 'Date: ' + x.date_from + '. ', x.words_by && `Words: ${x.words_by}${x.checked || x.words_by === 'the file' || F.public ? '' : ', not checked by a person yet'}. `, x.file && 'File: ' + x.file))];
  },
  person(id) {
    if (!has(P, id)) return null;
    const p = P[id], mine = list.filter(x => (x.who || []).some(w => w.id === id)), pics = mine.filter(isPicture), other = mine.filter(x => !isPicture(x)), tales = F.stories.filter(s => s.people.includes(id)), word = { partner: 'With', birth: 'Born', death: 'Died', home: 'Home', work: 'Work', school: 'School', arrived: 'Arrived', left: 'Left', war: 'War', burial: 'Buried', note: 'Remembered' }, L = looks(id);
    const row = f => h('div', {}, h('b', {}, word[f.kind] || f.kind[0].toUpperCase() + f.kind.slice(1)), ' ', f.other && h('a', { class: 'link', href: '#/person/' + f.other }, nm(f.other)), f.other && ' ', [say(f.date), f.place].filter(Boolean).join(', '), f.text && [(f.date || f.place) ? '. ' : '', f.text], ' ', f.sure === 'maybe' && h('span', { class: 'maybe' }, 'maybe'), f.picked && h('span', { class: 'soft' }, '(the family picked this one)'), h('span', { class: 'from' }, by(f)));
    const grow = L.length > 0 && grown(id, L, best(id), called);
    const sib = byBirth(new Set(kin(id, 'parent').flatMap(q => kin(q, 'child')).filter(q => q !== id))), close = [['Parents', byBirth(kin(id, 'parent'))], ['With', kin(id, 'partner')], ['Brothers and sisters', sib], ['Children', byBirth(kin(id, 'child'))]].filter(q => q[1].length), facts = p.facts.filter(f => f.kind !== 'parent' && f.kind !== 'child' && !(DOUBT.includes(f.kind) && versions(id, f.kind).length > 1));
    return [h('div', { class: 'head' }, grow, h('div', {}, h('h1', {}, nm(id)), S && h('p', { class: 'real' }, nm(id) !== p.name && h('b', {}, p.name), line(id) && h('span', {}, line(id) === 'you' ? 'This is you' : cap(line(id)))), h('p', { class: 'soft', style: 'font-size:18px' }, [years(id), (p.also || []).length > 0 && 'also ' + p.also.join(', ')].filter(Boolean).join('; '), DOUBT.filter(k => versions(id, k).length > 1).map(k => h('button', { class: 'two', onclick: () => { const e = document.querySelector('.disputed'); e.scrollIntoView({ behavior: still ? 'auto' : 'smooth', block: 'center' }); } }, 'Two versions'))), close.length > 0 && h('dl', { class: 'kin' }, close.map(([t, l]) => [h('dt', {}, t), h('dd', {}, people(l))])), close.length > 0 && links(id))),
      tales.length > 0 && part('Stories', stories(tales)), pics.length > 0 && part('Through the years', rows(pics, true)),
      theirs(id).length > 0 && part('Things and pets', thingTiles(theirs(id))),
      p.facts.length > 0 && part('What we know, and from whom', h('div', { class: 'lines' }, DOUBT.filter(k => versions(id, k).length > 1).map(k => disputed(versions(id, k), row)), facts.map(row))),
      other.length > 0 && part('Documents and sound', papersList(other)), close.length > 0 && part('', h('p', { style: 'font-weight:600' }, h('a', { class: 'more', href: '#/tree/' + id }, 'The tree round ' + (S ? (id === S.me ? 'you' : nm(id)) : p.name.split(' ')[0]))))];
  },
  things() {
    const l = much('things', Object.keys(T).filter(onThing), id => id), of = k => l.filter(id => T[id].kind === k);
    return [h('h1', {}, of('pet').length && of('thing').length ? 'Things and pets' : of('pet').length ? 'Pets' : 'Things'), of('thing').length > 0 && part(of('pet').length && 'Things', thingTiles(of('thing'))), of('pet').length > 0 && part(of('thing').length && 'Pets', thingTiles(of('pet')))];
  },
  thing(id) {
    if (!has(T, id)) return null;
    const t = T[id], first = thingPic(id), mine = inIt(id), pics = mine.filter(x => isPicture(x) && x.s);
    if (first && !pics.includes(first)) pics.push(first);
    pics.sort(byYear);
    const other = mine.filter(x => !pics.includes(x)), guesses = list.filter(x => tagOf(id, x)?.sure === 'maybe');
    const files = new Set(mine.map(x => x.id));
    const storiesHere = F.stories.filter(s => (s.things || []).includes(id) || s.items.some(i => files.has(i)));
    const together = new Map();
    for (const x of pics) for (const w of x.who || []) {
      if (w.role === 'in' && w.sure !== 'maybe' && has(P, w.id)) together.set(w.id, (together.get(w.id) || 0) + 1);
    }
    const often = [...together.keys()].filter(p => together.get(p) > 1).sort((a, b) => together.get(b) - together.get(a));
    const owners = t.facts.filter(f => f.person && f.sure !== 'maybe'), note = t.facts.find(f => f.kind === 'note' && f.text && f.sure !== 'maybe');
    const word = { birth: 'Born', death: 'Died', made: 'Made', bought: 'Bought', home: 'Where', gone: 'Gone', note: 'Note' };
    const row = f => h('div', {}, f.sure === 'maybe' && h('span', { class: 'maybe' }, 'Maybe'), ' ', h('b', {}, f.person ? 'Belonged to' : word[f.kind] || cap(f.kind)), ' ',
      f.person && h('a', { class: 'link', href: '#/person/' + f.person }, nm(f.person)), ' ', [say(f.date), f.place].filter(Boolean).join(', '),
      f.text && [f.date || f.place ? '. ' : '', f.text], h('span', { class: 'from' }, by(f)));
    const head = h('div', { class: 'subject' }, h('h1', {}, t.name), t.what && h('p', {}, cap(t.what)),
      t.also?.length > 0 && h('p', { class: 'soft' }, 'Also called ' + t.also.join(', ')));
    const span = thingYears(t, pics);
    const details = h('div', { class: 'memory' }, span && h('p', { class: 'soft' }, span),
      owners.length > 0 && h('div', {}, h('p', { class: 'soft' }, t.kind === 'pet' ? 'Whose pet' : 'Belonged to'),
        owners.map(f => h('div', { class: 'owner' }, people([f.person]), h('span', { class: 'soft' }, say(f.date) || f.text)))),
      often.length > 0 && h('div', {}, h('p', { class: 'soft' }, 'Often together'), people(often)),
      note && h('div', { class: 'recalled' }, h('p', {}, note.text), h('span', { class: 'from' }, [say(note.date), note.by].filter(Boolean).join(' · '))));
    const tale = s => {
      const x = s.items.map(i => items[i]).find(x => x?.s && files.has(x.id));
      return h('a', { class: 'tale', href: '#/story/' + s.id }, x && x !== first && h('img', { src: 'm/' + x.s, loading: 'lazy', alt: '' }),
        h('div', {}, h('h2', {}, s.title), h('p', {}, s.text.split(/\n\s*\n/)[0]), h('span', { class: 'from' }, [say(s.date), 'Told by ' + s.by].filter(Boolean).join(' · '))));
    };
    return [h('div', { class: 'thing' + (pics.length ? ' illustrated' : '') }, head, pics.length > 0 && album(id, pics, first), details),
      storiesHere.length > 0 && h('section', { class: 'recollections', 'aria-label': 'Stories' }, storiesHere.map(tale)),
      other.length > 0 && part('More from the archive', papersList(other)),
      guesses.length > 0 && part('Possible matches', h('p', { class: 'soft' }, 'No one has confirmed these yet.'), papersList(guesses)),
      t.facts.length > 0 && h('details', { class: 'record' }, h('summary', {}, 'Details and sources'), h('div', { class: 'lines' }, t.facts.map(row)))];
  },
  tree(id) {
    // without a name: the person with the most people round them, two steps far
    const n = q => new Set([...kin(q, 'parent').flatMap(a => [a, ...kin(a, 'parent')]), ...kin(q, 'partner'), ...kin(q, 'child').flatMap(a => [a, ...kin(a, 'child')])]).size;
    if (!has(P, id) && S) id = S.me;
    if (!has(P, id)) id = Object.keys(P).sort((a, b) => n(b) - n(a))[0];
    return id ? [h('h1', {}, S ? (id === S.me ? 'The tree round you' : 'The tree round ' + nm(id)) : 'The tree'), tree(id), links(id, ...kin(id, 'parent'), ...kin(id, 'child'))] : [h('h1', {}, 'The tree'), h('p', { class: 'soft' }, 'Nobody is in it yet.')];
  },
  places(one) {
    if (one) return place(one);
    const my = la => -Math.log(Math.tan(Math.PI / 4 + la * Math.PI / 360)) * 180 / Math.PI, open = much('places', Object.keys(F.places), n => n).filter(n => !S || all || S.places[n][1] < far());
    const pts = [...open.map(n => ({ n, at: F.places[n], l: list.filter(x => x.place === n && shown(x)) })), ...unnamed()].map((p, k) => ({ ...p, id: 'p-' + k, x: p.at[1], y: my(p.at[0]) })); if (!S) pts.sort((a, b) => b.l.length - a.l.length);
    if (!pts.length) return [h('h1', {}, 'Places'), h('p', { class: 'soft' }, 'No place is on the map yet.')];
    const X = pts.map(p => p.x), Y = pts.map(p => p.y), x0 = Math.min(...X), x1 = Math.max(...X), y0 = Math.min(...Y), y1 = Math.max(...Y);
    let s = Math.min(350, Math.max(6, (x1 - x0) * 1.35, (y1 - y0) * 2.6)), cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, d = null;      // s: degrees from left to right
    const land = h('path', { d: window.LAND, fill: 'var(--land)', stroke: 'var(--border)', 'vector-effect': 'non-scaling-stroke' }), world = h('g', {}, land), svg = h('svg', { role: 'img', 'aria-label': 'Map' }, world);
    const spots = pts.map(p => { const x = p.l.find(x => x.s); return h('a', { class: 'spot', 'data-fly': 's:' + p.n, href: '#/places', onclick: e => { e.preventDefault(); $(p.id).scrollIntoView({ behavior: still ? 'auto' : 'smooth' }); } }, x ? h('img', { src: 'm/' + x.s, alt: '' }) : h('span', { class: 'dot' }), h('b', {}, p.n)); });
    const box = h('div', { class: 'map' }, svg, spots, h('div', { class: 'zoom' }, h('button', { 'aria-label': 'Nearer', onclick: () => zoom(.5) }, '+'), h('button', { 'aria-label': 'Farther', onclick: () => zoom(2) }, '−')));
    const put = () => { const W = box.clientWidth, H = box.clientHeight; if (!W) return; const k = W / s, on = []; world.setAttribute('transform', `translate(${W / 2 - cx * k} ${H / 2 - cy * k}) scale(${k})`); pts.forEach((p, n) => { const x = W / 2 + (p.x - cx) * k, y = H / 2 + (p.y - cy) * k, free = on.every(q => Math.abs(q[0] - x) > 84 || Math.abs(q[1] - y) > 104); spots[n].hidden = !free; spots[n].style.display = free ? '' : 'none'; if (free) { on.push([x, y]); spots[n].style.transform = `translate(${x}px,${y}px)`; } }); };
    const zoom = f => { s = Math.max(.1, Math.min(360, s * f)); if (f < 1 && s < 4) { cx = pts[0].x; cy = pts[0].y; } put(); };
    svg.addEventListener('pointerdown', e => { d = [e.clientX, e.clientY]; svg.setPointerCapture(e.pointerId); }); svg.addEventListener('pointerup', () => { d = null; }); svg.addEventListener('pointercancel', () => { d = null; });
    svg.addEventListener('pointermove', e => { if (!d) return; const k = box.clientWidth / s; cx -= (e.clientX - d[0]) / k; cy -= (e.clientY - d[1]) / k; d = [e.clientX, e.clientY]; put(); });
    box.put = put; new ResizeObserver(put).observe(box);
    return [h('h1', { class: 'gone' }, 'Places'), box, pts.map(p => h('section', { id: p.id }, h('h2', {}, p.n), why('places', p.n) && h('p', { class: 'because', style: 'margin:-8px 0 14px' }, why('places', p.n)), p.camera && h('p', { class: 'soft', style: 'margin-bottom:14px' }, 'The camera kept this spot. Nobody has given it a name yet.'), p.l.length ? rows(p.l) : h('p', { class: 'soft' }, 'Known from the tree; no picture yet.')))];
  },
};
/** one place, also one that is not on the map: its pictures, and who was there */
function place(n) {
  const l = list.filter(x => x.place === n && shown(x)), who = byBirth(Object.keys(P).filter(id => on(id) && P[id].facts.some(f => f.place === n)));
  return (l.length > 0 || who.length > 0 || has(F.places, n)) && [h('h1', {}, n), why('places', n) && h('p', { class: 'because', style: 'margin:-8px 0 14px' }, why('places', n)), who.length > 0 && h('div', { style: 'margin-bottom:28px' }, people(who)), l.length > 0 && rows(l), h('p', { class: 'on' }, h('a', { class: 'more', href: '#/places' }, 'All places'))];
}
/** pictures whose camera kept the spot, while nobody has named the place: those close together are one point on the map */
function unnamed() {
  const g = {}, km = (a, b) => Math.hypot(a[0] - b[0], (a[1] - b[1]) * Math.cos(a[0] * Math.PI / 180)) * 111;
  for (const x of list) if (x.at && !x.place && !copyOf(x) && shown(x)) (g[x.at.map(v => Math.round(v * 5)).join()] ||= []).push(x);
  return Object.values(g).map(l => { const n = Object.keys(F.places).map(n => [km(l[0].at, F.places[n]), n]).sort((a, b) => a[0] - b[0])[0]; return { n: n && n[0] < 30 ? 'Near ' + n[1] : 'No name yet', at: l[0].at, l, camera: true }; });
}

// ---- search ----
/** small letters without accents and signs, a space round each word: ' max ' is a whole word, ' max' the start of one */
const ODD = { ß: 'ss', æ: 'ae', œ: 'oe', ø: 'o', ł: 'l', đ: 'd' };
const plain = t => ' ' + (t || '').toLowerCase().normalize('NFD').replace(/[\p{M}'’]/gu, '').replace(/[ßæœøłđ]/g, c => ODD[c]).replace(/[^\p{L}\p{N}]+/gu, ' ').trim() + ' ';
const GROUPS = ['People', 'Places', 'Years', 'Things and pets', 'Stories', 'Pictures', 'Films', 'Documents and sound'], SMALL = new Set('a an and at by for from in of on or the to with'.split(' '));
/** "your mother's mother" is a grandmother, and people say grandma */
function role(id) {
  const t = line(id).split(',')[0].replace(/^your (?:mother|father)'s ((?:great-)*)(grand)?(?=(?:mother|father)$)/, (_, great, grand) => 'your ' + great + (grand ? 'great-' : '') + 'grand');
  return /^your (?!.*'s )/.test(t) ? t.slice(5) + ' ' + ({ mother: 'mom mum mama', father: 'dad papa', grandmother: 'grandma granny nana', grandfather: 'grandpa granddad' }[/[a-z]*$/.exec(t)[0]] || '') : '';
}
/** everything that this reader may see now, the nearest first, and nothing else: what is not in this list cannot be found or counted. It is made again each time the page opens */
function finder() {
  const l = [], add = (g, href, name, tags, text, show) => l.push({ g, href, name: plain(name), tags: plain(tags), text: plain(text), show });
  const hit = (pic, title, sub) => a => h('a', { class: 'hit', ...a }, h('span', { class: 'pic', 'aria-hidden': 'true' }, pic() || h('span', { class: 'no' }, title.replace(/^the /i, '')[0].toUpperCase())), h('span', {}, h('b', {}, title), h('small', {}, sub)));
  const small = x => x && x.s && h('img', { src: 'm/' + x.s, alt: '', loading: 'lazy' }), count = n => n + (n > 1 ? ' pictures' : ' picture'), when = x => [say(x.date), x.place].filter(Boolean).join(', ');
  const ids = S ? S.order.filter(on) : byBirth(Object.keys(P)), N = Object.fromEntries(ids.map(id => [id, [nm(id), P[id].name, ...P[id].also || [], role(id)].join(' ')])), names = l => (l || []).map(w => N[w.id || w] || '').join(' ');
  const pets = much('things', Object.keys(T).filter(onThing), id => id), TN = Object.fromEntries(pets.map(id => [id, [T[id].name, ...T[id].also || []].join(' ')])), tags = l => (l || []).map(w => w.sure !== 'maybe' && TN[w.id || w] || '').join(' ');
  const see = much('items', list.filter(x => !copyOf(x) && shown(x)), x => x.id), at = {}, years_ = {};
  for (const x of see) { if (x.place) (at[x.place] ||= []).push(x); const y = isPicture(x) && year(x.date); if (y) for (const k of [y.slice(0, 3) + '0s', y]) (years_[k] ||= []).push(x); }
  for (const id of ids) add(0, '#/person/' + id, N[id], years(id), '', hit(() => best(id) ? img(best(id), true, true) : null, nm(id), [nm(id) !== P[id].name && P[id].name, line(id) === 'you' ? 'this is you' : line(id), (P[id].also || []).length > 0 && 'also ' + P[id].also.join(', '), years(id)].filter(Boolean).join(', ')));
  const spots = new Set([...Object.keys(F.places), ...Object.keys(at), ...ids.flatMap(id => P[id].facts.map(f => f.place).filter(Boolean))]);
  for (const n of much('places', [...spots].filter(n => !S || all || S.places[n]?.[1] < far()), n => n)) { const p = at[n] || []; add(1, '#/places/' + encodeURIComponent(n), n, '', '', hit(() => small(p.find(x => x.s)), n, why('places', n) || p.length > 0 && count(p.length))); }
  for (const y of Object.keys(years_).sort((a, b) => a.slice(0, 3) - b.slice(0, 3) || b.length - a.length || a - b)) add(2, '#/pictures/' + y, y, '', '', hit(() => small(years_[y].find(x => x.s)), (y.length > 4 ? 'The ' : '') + y, count(years_[y].length)));
  for (const id of pets) add(3, '#/thing/' + id, TN[id], T[id].kind + ' ' + (T[id].what || ''), '', hit(() => thingPic(id) && thingImg(id, thingPic(id)), T[id].name, why('things', id) || T[id].what));
  for (const s of tales()) add(4, '#/story/' + s.id, s.title, [names(s.people), tags(s.things), say(s.date)].join(' '), s.text, (a, w) => hit(() => small(s.items.map(i => items[i]).find(x => x.s && shown(x))), s.title, w ? quote(s.text.split(/(?<=[.?!])\s+/), w) : say(s.date) || 'Told by ' + s.by)(a));
  for (const x of see) add(!isPicture(x) ? 7 : x.kind === 'film' ? 6 : 5, '#/item/' + x.id, name(x), [names(x.who), tags(x.things), when(x), x.kind].join(' '), [x.note, ...(x.words || []).map(w => w[1])].join(' '), x.kind === 'photo' && isPicture(x) ? x : (a, w) => hit(() => small(x), name(x), w ? quote([x.note || '', ...(x.words || []).map(w => w[1])], w) : when(x))(a));
  return l;
}
/** the words round the first place where one of w stands */
function quote(l, w) {
  const t = l.find(t => w.some(v => plain(t).includes(v))) || '', at = Math.max(0, Math.min(...w.map(v => plain(t).indexOf(v)).filter(n => n >= 0)) - 40), from = at && t.indexOf(' ', at) + 1;
  return '“' + (from ? '…' : '') + t.slice(from, from + 140).trim() + (t.length > from + 140 ? '…' : '') + '”';
}
/** how well one word fits: a whole word, the start of one, a part of one; in a name best, then in who, where and when, then in the text */
const fits = (t, w, whole, start, inside) => t.includes(w) ? t.includes(' ' + w) ? t.includes(' ' + w + ' ') ? whole : start : w.length > 2 || w > '~' ? inside : 0 : 0;
const points = (e, w) => { const n = fits(e.name, w, 6, 5, 3); return n > 3 ? n : Math.max(n, fits(e.tags, w, 4, 3, 2)) || fits(e.text, w, 2, 1.5, w.length > 3 ? 1 : 0); };
/** the start of v that is w but for one letter: another one, one too many, one missing, or two that changed places. '' when there is none */
const almost = (w, v) => { let i = 0; while (i < w.length && w[i] === v[i]) i++; const n = w.length, same = (a, b) => v.startsWith(w.slice(i + a), i + b); return v.slice(0, same(1, 1) || w[i] === v[i + 1] && w[i + 1] === v[i] && same(2, 2) ? n : same(1, 0) ? n - 1 : same(0, 1) ? n + 1 : 0); };
const vocabulary = all => all.words ||= [...new Set(all.map(e => e.name + e.tags + e.text).join('').split(/ +/))];
/** -> { l: what has every word, in any order, the best first; close: true when it is only written almost like that } */
function search(all, q) {
  const whole = plain(q).trimEnd(), said = whole.trim().split(' '), big = said.filter(w => !SMALL.has(w)), words = (big.length ? big : said).map(w => /^\d{3}0s$/.test(w) ? ' ' + w.slice(0, 3) : w);      // 1940s: every year that starts with 194
  const run = ways => { const l = []; for (const e of all) { let n = e.name.startsWith(whole) ? .5 : 0; const w = []; for (const way of ways) { let p = 0, by; for (const v of way) { const k = points(e, v); if (k > p) { p = k; by = v; } } if (!p) { n = 0; break; } n += p / ways.length; w.push(by); } if (n && w.length === ways.length) l.push({ e, n, text: w.filter(v => !e.name.includes(v) && !e.tags.includes(v)) }); } return l.sort((a, b) => b.n - a.n); };
  const l = whole.trim() ? run(words.map(w => [w])) : []; if (l.length || !words.some(w => w.length > 4)) return { l };
  return { l: run(words.map(w => w.length > 4 && !/\d/.test(w) ? [...new Set([w, ...vocabulary(all).map(v => almost(w, v)).filter(Boolean)])] : [w])), close: true };
}
let asked = '', wide = null, went = null, came = false, next = null;      // what was typed; the group that is open in full; the result somebody went to; whether there is a page to go back to; where the focus goes on the next page
const field = () => $('main').querySelector('.ask-for input'), finding = () => location.hash === '#/find';
function openSearch() {      // at once, not after a hashchange: a phone shows its keyboard only for the touch itself
  if (finding()) return field().focus();
  asked = ''; wide = went = null; came = true; next = field; history.pushState(null, '', '#/find'); delete where.find; go();
}
function closeSearch() { next = () => document.querySelector('.find'); if (came) history.back(); else location.hash = '#/'; }
V.find = () => {
  const all_ = finder(), told = h('p', { class: 'soft', role: 'status' }), out = h('div', { onclick: e => { const a = e.target.closest('a'); if (a) went = a.getAttribute('href'); } });
  const show = () => {
    const { l, close } = search(all_, asked), q = asked.trim(), groups = GROUPS.map((t, g) => [t, l.filter(r => r.e.g === g), g]).filter(g => g[1].length).sort((a, b) => b[1][0].n - a[1][0].n || a[2] - b[2]);
    told.textContent = !q ? 'People, places, years, things and pets, stories, pictures, films, and documents.' : !l.length ? `Nothing found for “${q}”${S && !all ? ' in your family' : ''}.` : close ? `Nothing found for “${q}”. Written almost like that: ${l.length.toLocaleString('en')}` : l.length.toLocaleString('en') + ' found';
    out.replaceChildren(...groups.map(([t, l, g]) => {
      const some = wide === g ? l : l.slice(0, g === 5 ? 8 : 6);
      return part(t, g === 5 ? rows(some.map(r => r.e.show), false, x => x.title || say(x.date)) : h('div', { class: 'hits' }, some.map(r => r.e.show({ href: r.e.href }, r.text.length && r.text))),
        some.length < l.length && h('p', { class: 'on' }, h('button', { class: 'more', onclick: () => { const n = some.length; wide = g; show(); [...out.querySelectorAll('section')][groups.findIndex(q => q[2] === g)].querySelectorAll('a')[n].focus(); } }, `All ${l.length.toLocaleString('en')}`)));
    }));
  };
  show(); timers.push(setTimeout(vocabulary, 200, all_)); if (went && !next) next = () => [...out.querySelectorAll('a')].find(a => a.getAttribute('href') === went);
  const input = h('input', { type: 'search', 'aria-label': 'Search', placeholder: 'A name, a place, a year', autocomplete: 'off', autocapitalize: 'off', spellcheck: 'false', enterkeyhint: 'search', oninput: e => { asked = e.target.value; wide = went = null; show(); } }); input.value = asked;
  return [h('h1', { class: 'gone' }, 'Search'), h('div', { class: 'ask-for', role: 'search' }, input, h('button', { 'aria-label': 'Close the search', onclick: closeSearch }, '×')), told, out];
};
/** "/" opens the search, the arrows go through what it found, Enter opens one, Escape closes it */
addEventListener('keydown', e => {
  if (e.metaKey || e.ctrlKey || e.altKey || e.isComposing) return;
  const typing = e.target.closest && e.target.closest('input,select,textarea');
  if (e.key === '/' && !typing) { e.preventDefault(); openSearch(); return; }
  if (!finding()) return;
  if (e.key === 'Escape') { e.preventDefault(); closeSearch(); return; }
  const l = [...$('main').querySelectorAll('.hit,.tile,.more')], n = l.indexOf(document.activeElement), d = { ArrowDown: 1, ArrowUp: -1, ...n >= 0 && { ArrowRight: 1, ArrowLeft: -1 } }[e.key];
  if (d) { e.preventDefault(); (n + d < 0 ? field() : l[Math.min(n + d, l.length - 1)] || field()).focus(); }
  if (e.key === 'Enter' && typing === field()) matchMedia('(pointer: coarse)').matches ? typing.blur() : l[0] && l[0].click();      // on a phone this key only puts the keyboard away
});

function stepTo(d) { const m = /^#\/item\/(.+)/.exec(location.hash), n = m ? trail.indexOf(m[1]) : -1; if (n >= 0) location.replace('#/item/' + trail[(n + d + trail.length) % trail.length]); }
/** the arrow keys: the next picture on the page of a picture, the years on the page of a thing. Whatever was pressed last may keep the focus; only a slider or a player uses these keys itself (see keydown below) */
function arrow(d) { if (location.hash.startsWith('#/thing/')) $('main').querySelector('.album')?.step(d); else stepTo(d); }
// grandparents, parents, the person with partners, brothers and sisters, children, grandchildren
function tree(id) {
  const up = byBirth(kin(id, 'parent')), upup = up.flatMap(q => byBirth(kin(q, 'parent'))), mates = kin(id, 'partner'), sib = byBirth(new Set(up.flatMap(q => kin(q, 'child')).filter(q => q !== id))), down = byBirth(kin(id, 'child')), kids = down.flatMap(q => byBirth(kin(q, 'child')));
  const el = new Map(), f = q => { const l = best(q), e = h('a', { class: 'face' + (q === id ? ' me' : ''), href: q === id ? '#/person/' + q : '#/tree/' + q, 'data-fly': el.has(q) ? null : 'p:' + q }, h('span', { class: 'in' }, l ? img(l, true, true) : letter(q)), h('b', {}, called(q, l && l.maybe ? null : l)), h('small', {}, S && line(q) ? line(q) : years(q))); if (!el.has(q)) el.set(q, e); return e; };
  const pairs = l => { const u = [...new Set(l)], out = []; while (u.length) { const a = u.shift(), b = u.findIndex(q => kin(a, 'partner').includes(q)); out.push(h('div', { class: 'couple' }, f(a), b >= 0 && f(u.splice(b, 1)[0]))); } return out; };
  const g = [pairs(upup), pairs(up), [...sib.map(q => h('div', { class: 'couple' }, f(q))), h('div', { class: 'couple' }, f(id), mates.map(f))], [...new Set(down)].map(q => h('div', { class: 'couple' }, f(q), kin(q, 'partner').filter(m => !el.has(m)).map(f))), [...new Set(kids)].map(q => h('div', { class: 'couple' }, f(q)))];
  const svg = h('svg', { 'aria-hidden': 'true' }), box = h('div', { class: 'tree' }, svg, g.filter(r => r.length).map(r => h('div', { class: 'gen' }, r)));
  const draw = () => { if (!box.isConnected) return; const o = box.getBoundingClientRect(), out = []; for (const [q, e] of el) { const par = kin(q, 'parent').filter(x => el.has(x)); if (!par.length) continue; const c = e.getBoundingClientRect(), a = el.get(par[0]).parentNode.getBoundingClientRect(); if (a.bottom > c.top || c.top - a.bottom > 150) continue;      // a row that went on below: no line through the faces
      const x = c.left + c.width / 2 - o.left, y = c.top - o.top - 8, X = a.left + a.width / 2 - o.left, Y = a.bottom - o.top + 6, m = Y + 22; out.push(h('path', { d: `M${X} ${Y}V${m}H${x}V${y}`, fill: 'none', stroke: 'var(--border)', 'stroke-width': 1.5 })); } svg.replaceChildren(...out); };
  box.put = draw; new ResizeObserver(draw).observe(box); return box;
}
/** where the family links of one person, or of the people of a tree, are known from */
function links(...ids) {
  const all = new Map(); for (const id of ids) for (const f of P[id].facts) if (['parent', 'child', 'partner'].includes(f.kind)) all.set(f.source + f.by, f);
  return all.size > 0 && h('p', { class: 'credit', style: 'margin-top:18px' }, 'Family links: ', [...all.values()].map((f, k) => [k > 0 && ' ', ...by(f).slice(1)]));
}
const there = l => l.filter(x => x[2]), NAV = there([['pictures', 'Years', pictures.length], ['tree', 'Tree', Object.keys(P).length], ['stories', 'Stories', F.stories.length], ['places', 'Places', Object.keys(F.places).length + unnamed().length], ['things', 'Things', Object.keys(T).length]]);
const MORE = there([['people', 'Everyone', Object.keys(P).length], ['letters', 'Documents and sound', papers.length], ['questions', 'What we do not know yet', (F.asked || []).length + (F.open || []).length]]);
const where = {};
let now = null;
function go(stay) {
  const key = location.hash.replace(/^#\/?/, ''), [v, id] = key.split('/'); if (now !== null) where[now] = scrollY; timers.forEach(clearInterval); timers = [];
  const page = has(V, v) ? V[v](decodeURIComponent(id || '')) : null, tab = { item: (items[id] || {}).words ? 'letters' : 'pictures', story: 'stories', thing: 'things' }[v] || v;
  $('main').replaceChildren(...[page || [h('h1', {}, 'This page is not here'), h('p', { class: 'soft' }, 'It may have been taken out, or it never was.')]].flat(9).filter(Boolean));
  $('top').replaceChildren(h('a', { class: 'home', href: '#/' }, F.title), h('nav', { 'aria-label': 'Pages' }, NAV.map(([k, t]) => h('a', { href: '#/' + k, class: k === tab ? 'on' : null, 'aria-current': k === v ? 'page' : null }, t))));
  const t = $('main').querySelector('h1'); document.title = v && t ? t.textContent + ' · ' + F.title : F.title;
  bar(); $(innerWidth < 700 && !$('bar').hidden ? 'bar' : 'top').append(h('button', { class: 'find', 'aria-label': 'Search', 'aria-keyshortcuts': '/', title: 'Search (press /)', onclick: openSearch }, h('svg', { viewBox: '0 0 24 24', 'aria-hidden': 'true' }, h('path', { d: 'M10.5 4a6.5 6.5 0 1 0 0 13a6.5 6.5 0 1 0 0-13zM15.3 15.3L21 21' })), h('span', {}, 'Search')));      // on a phone the first row is full
  document.querySelectorAll('.map,.tree').forEach(e => e.put()); if (stay !== true) scrollTo(0, where[key] || 0); if (now !== null) (next && next() || $('main')).focus({ preventScroll: true }); next = null; now = key;
}
$('foot').append(...MORE.map(([k, t]) => h('a', { href: '#/' + k }, t)), h('p', {}, F.sample === 'two-sides' ? 'A sample. The family is made up. The photographs show other people, who have nothing to do with these names and stories; each picture says who made it.' : F.sample ? 'A sample, made from public photographs of the Wright family of Dayton. Mementa has nothing to do with the family, the Library of Congress or the National Archives.' : F.public ? 'A copy for everybody. Each thing in it was opened by the family, one by one.' : F.host ? 'Private, for the family. This copy was made on ' + say(F.host) + '.' : 'Private. These pages are only on this computer.'),
  h('p', { class: 'made' }, h('svg', { viewBox: '0 0 32 32', 'aria-hidden': 'true' }, h('path', { 'fill-rule': 'evenodd', d: 'M0 30V9.83A9.05 9.05 0 0 1 9.05 0.78A9.05 9.05 0 0 1 18.08 9.41A9.05 9.05 0 0 1 32 17.03V30H27.14V24.67A4.19 4.19 0 0 0 18.76 24.67V30H13.24V17.47A4.19 4.19 0 0 0 4.86 17.47V30zM5.63 9.06a3.42 3.42 0 1 0 6.84 0a3.42 3.42 0 1 0 -6.84 0zM19.54 16.26a3.42 3.42 0 1 0 6.84 0a3.42 3.42 0 1 0 -6.84 0z' })), 'Made with Mementa'));
addEventListener('hashchange', () => { if (!link()) go(); });
/** a visitor's own link: index.html#/i/<key>. The key goes out of the address, so that nobody reads it off a screen */
function link() { const m = /^#\/i\/([\w-]+)$/.exec(location.hash); if (m) { history.replaceState(null, '', location.pathname + '#/'); start(m[1]); } return !!m; }
async function start(key) {
  if (!F.public) {
    window.ME = null;
    if (key) try { await script('see/k-' + key + '.js'); } catch { }
    else if (F.host) try { await script('see/me.js'); } catch { }      // a door that knows who signed in answers this one
    guest = window.ME ? !window.ME.id : !!keep.get('guest'); keep.set('guest', guest ? 1 : null);      // a guest: the family as it is, and no question who they are
    await see(window.ME ? window.ME.id : FREE || keep.get('link') ? keep.get('me') || (F.sample === 'two-sides' && !keep.get('been') ? F.first : null) : null);
    if (window.ME) keep.set('link', 1); keep.set('been', 1);
  }
  go();
}
if (!link()) start();
addEventListener('keydown', e => { if (e.metaKey || e.ctrlKey || e.altKey || e.target.closest && e.target.closest('video,audio,input')) return; if (e.key === 'ArrowRight') arrow(1); if (e.key === 'ArrowLeft') arrow(-1); });
