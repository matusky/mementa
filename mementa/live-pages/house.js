// The page "Where was this taken?": choose a folder, show two known sizes, look at the plan. where.py answers POST state, start, look, plan, name, again.
'use strict';
const main = document.getElementById('main'), badBox = document.getElementById('bad'), key = document.querySelector('meta[name=key]').content;
const NS = 'http://www.w3.org/2000/svg', SVG = new Set(['svg', 'g', 'path', 'circle', 'rect', 'line', 'text', 'title']);
let turn = 0;      // every new view has a number; an answer for an older one is dropped
function h(tag, at, ...kids) {      // words are always words, never HTML
  const e = SVG.has(tag) ? document.createElementNS(NS, tag) : document.createElement(tag);
  for (const [k, v] of Object.entries(at || {})) if (v != null && v !== false) typeof v === 'function' ? e.addEventListener(k, v) : e.setAttribute(k, v === true ? '' : v);
  e.append(...kids.flat(9).filter(x => x != null && x !== false && x !== '')); return e;
}
const show = (...l) => { bad(''); main.replaceChildren(...l.flat(9).filter(Boolean)); scrollTo(0, 0); };
const bad = t => { badBox.textContent = t; badBox.hidden = !t; };
const button = (t, click, at) => h('button', { type: 'button', click, ...at }, t);
const many = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;
const file = n => n.split('/').pop();
const M = 'January February March April May June July August September October November December'.split(' ');
const day = t => { const m = /^(\d{4})-(\d\d)-(\d\d)/.exec(t || ''); return m ? `${M[m[2] - 1]} ${+m[3]}, ${m[1]}` : ''; };
const feet = m => { const i = Math.round(m / .0254); return `${Math.floor(i / 12)}′${i % 12}″`; }, both = m => `${feet(m)} · ${m.toFixed(2)} m`;
const src = (id, n, small) => `img/${id}/${n}${small ? '-s' : ''}.jpg`;

async function ask(what, o = {}) {
  let r; try { r = await fetch(what, { method: 'POST', headers: { 'content-type': 'application/json', 'X-Mementa': key }, body: JSON.stringify(o) }); } catch { throw Error('Mementa doesn’t answer. Is it still running?'); }
  if (r.status === 403) { location.reload(); throw Error('One moment.'); }
  const a = await r.json().catch(() => ({})); if (!r.ok) throw Error(a.error || 'That did not work.'); return a;
}
const safely = f => async (...a) => { try { bad(''); return await f(...a); } catch (e) { bad(e.message); } };
const EARLY = () => h('small', { class: 'early' }, 'Early'), TRIED = 'This is an early extra. We have tried it only on made-up houses and on one Mac, not yet on a real house, on Windows, or on Linux.';
const title = t => { document.getElementById('where').textContent = t || ''; };

// ---- choose the house ----
async function front() {
  const now = ++turn, s = await ask('state'); if (now !== turn) return; title('');
  const says = { works: 'Working', failed: 'Stopped', stopped: 'Stopped', sizes: 'Waits for two sizes', plan: 'Plan' };
  show(h('h1', {}, 'Where was this taken? ', EARLY()),
    h('p', { class: 'lead' }, 'Mementa works out where in a house each photo was taken. You get a plan of the rooms, with a dot for each photo whose place passed the tests. The others stand on a list, with the reason. A dot can still be wrong.'),
    h('p', { class: 'early-word' }, TRIED + ' It cannot do stairs or films, it often misses a room with few photos, and it can put a wall behind big furniture a foot off.'),
    s.houses.length > 0 && h('nav', { class: 'houses', 'aria-label': 'Houses' }, s.houses.map(x => h('a', { href: '#' + x.id }, h('b', {}, x.name), h('span', {}, says[x.state.state])))),
    !s.ready ? h('div', { class: 'gap narrow' }, h('p', {}, `This needs a tool that isn’t on this computer yet, about ${s.mb} MB. Ask the AI that keeps your archive to add “where”, or type:`), h('p', {}, h('code', {}, 'python3 mementa.py tools get where --by "Your name"')), h('p', { class: 'soft' }, s.know))
      : [h('h2', {}, s.houses.length ? 'Another house' : 'Which folder shows the house?'),
        h('p', { class: 'soft narrow' }, 'One folder, one house, one floor. About 30 wide photos of each room are good, best from different days, and some through the open doors. The photos stay on this computer.'),
        s.folders.length ? h('nav', { class: 'houses', 'aria-label': 'Folders' }, s.folders.map(f => h('a', { href: '#', click: safely(async e => { e.preventDefault(); location.hash = (await ask('start', { folder: f.folder })).id; }) }, h('b', {}, f.folder), h('span', {}, many(f.photos, 'photo')))))
          : h('p', {}, s.houses.length ? 'No other folder in your archive has enough photos.' : 'No folder in your archive has enough photos yet. Put the photos of the house into one folder, then add the folder on the page “Add photos, films, and documents”.')]);
}

// ---- one house ----
async function house(id) {
  const now = ++turn, o = await ask('look', { house: id }); if (now !== turn) return; title(o.name);
  if (o.state.state === 'works') return working(id, o, now);
  if (o.state.state === 'plan') return plan(id, o);
  if (o.state.state === 'sizes') return known(id, o);
  show(h('h1', {}, o.name), h('p', { class: 'narrow' }, o.state.why || 'Mementa stopped before it was ready. It goes on where it was.'), h('div', { class: 'row' }, button('Go on', safely(async () => { await ask('start', { house: id }); await house(id); }), { class: 'main' }), h('a', { class: 'button', href: '#' }, 'All houses')));
}
function working(id, o, now) {
  const t = h('p', { role: 'status' }), p = h('progress');
  const say = s => { t.textContent = s.text + ' …'; s.of ? (p.max = s.of, p.value = s.done) : p.removeAttribute('value'); };
  show(h('h1', {}, o.name), h('div', { class: 'gap narrow' }, t, p, h('p', { class: 'soft' }, 'About ten minutes for a hundred photos. You can close this page; Mementa goes on.'))); say(o.state);
  const again = async () => { if (now !== turn) return; try { const x = await ask('look', { house: id }); if (now !== turn) return; if (x.state.state !== 'works') return house(id); bad(''); say(x.state); } catch (e) { bad(e.message); } setTimeout(again, 1500); };
  setTimeout(again, 1500);
}

// ---- two known sizes: one to measure with, one to check it ----
const UNIT = { inches: .0254, feet: .3048, cm: .01, meters: 1 };
function known(id, o) {
  const L = o.look, P = Object.fromEntries(L.photos.map(p => [p.name, p])), Z = [], old = o.disagree || []; let unit = 'inches';
  const begin = () => { const n = Z.length;
    const name = h('input', { type: 'text', required: true, maxlength: 60, placeholder: n ? 'Kitchen counter, height' : 'Front door, width', id: 'n', value: old[n] ? old[n].name : null }), size = h('input', { type: 'number', step: 'any', min: 0, required: true, inputmode: 'decimal', id: 's', value: old[n] ? +(old[n].metres / UNIT[unit]).toFixed(2) : null }), u = h('select', { 'aria-label': 'Unit' }, Object.keys(UNIT).map(k => h('option', { selected: k === unit }, k)));
    show(h('h1', {}, n ? 'A second size, to check' : 'Show one size you know'),
      h('p', { class: 'narrow' }, n ? 'Now something else, best in another room. Mementa does not use this one for measuring. It compares: do the plan and your number agree?' : `Mementa has a first place for ${L.sure} of ${L.of} photos. It tests them when it knows the size. Photos alone can’t tell a real house from a dollhouse. Something in them has to have a size you know: a door, a counter, a piano.`),
      old.length > 0 && h('p', { class: 'warn' }, `${old.map(z => `“${z.name}”`).join(' and ')} did not fit. Mark ${old.length > 1 ? 'them' : 'it'} again. Another object does not settle it.`),
      h('form', { class: 'size', submit: e => { e.preventDefault(); const m = size.value * UNIT[u.value]; if (!(m >= .05 && m <= 30)) return bad('A size is between 2 inches and 100 feet.'); unit = u.value; shoot({ name: name.value.trim(), metres: +m.toFixed(5), a: {}, b: {} }); } },
        h('label', { for: 'n' }, h('b', {}, 'What is it?'), name), h('div', {}, h('label', { for: 's' }, h('b', {}, 'How long, wide, or high?')), h('div', { class: 'row' }, size, u)),
        h('div', { class: 'row' }, h('button', { class: 'main' }, 'Next'), n > 0 && button('Start again', () => { Z.length = 0; begin(); }, { class: 'plain' }))));
    name.focus({ preventScroll: true });
  };
  const shoot = z => { const first = Object.keys(z.a)[0], near = first ? P[first].near : [], l = first ? [...near.map(n => P[n]).filter(Boolean), ...L.photos.filter(p => p.name !== first && !near.includes(p.name))] : L.photos;
    show(h('h1', {}, first ? 'The same thing, from another spot' : 'Choose a photo'),
      h('p', { class: 'narrow' }, first ? `Choose a second photo with both ends of “${z.name}”, taken from somewhere else. The likeliest come first.` : `You have to see both ends of “${z.name}” in it.`),
      first && still(first, z), h('div', { class: 'shots' }, l.map(p => button([h('img', { src: src(id, p.name, true), alt: '', loading: 'lazy' }), file(p.file)], () => marks(z, p, first)))), button('Back', begin, { class: 'plain' }));
  };
  const dot = (v, n, p) => h('i', { class: 'mark', 'data-n': n, style: `left:${v[0] / p.w * 100}%;top:${v[1] / p.h * 100}%` });
  const still = (n, z) => { const p = P[n]; return h('div', { class: 'shot small', style: `--r:${p.w / p.h}` }, h('img', { src: src(id, n), alt: 'The first photo with your marks' }), dot(z.a[n], 1, p), dot(z.b[n], 2, p)); };
  const marks = (z, p, first) => {
    const at = []; let on = -1; const loupe = h('div', { class: 'loupe', hidden: true }), box = h('div', { class: 'shot', style: `--r:${p.w / p.h}` }, h('img', { src: src(id, p.name), alt: file(p.file) }), loupe), go = button('Next', safely(async () => {
      z.a[p.name] = at[0]; z.b[p.name] = at[1]; if (!first) return shoot(z); Z.push(z); if (Z.length < 2) return begin();
      show(h('h1', {}, 'Drawing the plan …')); try { await ask('plan', { house: id, sizes: Z }); await house(id); } catch (e) { await house(id).catch(() => { }); bad(e.message); }
    }), { class: 'main', disabled: true }), hint = h('p', { role: 'status' });
    const tell = () => { hint.textContent = at.length === 0 ? (first ? 'Press the end that you marked 1.' : 'Press one end.') : at.length === 1 ? (first ? 'Now the end that you marked 2.' : 'Now the other end.') : 'Drag a mark to move it, or use the arrow keys.'; go.disabled = at.length < 2; };
    const put = (k, x, y) => { at[k] = [Math.min(p.w, Math.max(0, x)), Math.min(p.h, Math.max(0, y))].map(v => +v.toFixed(1)); let m = box.querySelector(`[data-n="${k + 1}"]`);
      if (!m) box.append(m = button('', () => { }, { class: 'mark', 'data-n': k + 1, 'aria-label': 'Mark ' + (k + 1), keydown: e => { const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key]; if (d) { e.preventDefault(); put(k, at[k][0] + d[0], at[k][1] + d[1]); near(k); } }, blur: () => { loupe.hidden = true; } }));
      m.style.left = at[k][0] / p.w * 100 + '%'; m.style.top = at[k][1] / p.h * 100 + '%'; tell(); };
    const near = k => { loupe.hidden = false; const [x, y] = at[k], s = loupe.clientWidth, f = 1.4; Object.assign(loupe.style, { backgroundImage: `url("${src(id, p.name)}")`, backgroundSize: `${p.w * f}px ${p.h * f}px`, backgroundPosition: `${s / 2 - x * f}px ${s / 2 - y * f}px`, left: x < p.w / 2 ? 'auto' : '8px', right: x < p.w / 2 ? '8px' : 'auto' }); };
    const spot = e => { const r = box.getBoundingClientRect(); return [(e.clientX - r.left) / r.width * p.w, (e.clientY - r.top) / r.height * p.h]; };
    box.addEventListener('pointerdown', e => { e.preventDefault(); const q = spot(e), k = at.map(v => Math.hypot(v[0] - q[0], v[1] - q[1])), r = 24 / box.clientWidth * p.w; on = k.findIndex(d => d < r); if (on < 0) on = at.length < 2 ? at.length : k[0] < k[1] ? 0 : 1; box.setPointerCapture(e.pointerId); put(on, ...q); near(on); });
    box.addEventListener('pointermove', e => { if (on >= 0) { put(on, ...spot(e)); near(on); } });
    for (const t of ['pointerup', 'pointercancel']) box.addEventListener(t, () => { if (on >= 0) box.querySelector(`[data-n="${on + 1}"]`).focus({ preventScroll: true }); on = -1; loupe.hidden = true; });
    show(h('h1', {}, z.name), hint, h('div', { class: 'marking' + (first ? ' two-up' : '') }, box, first && still(first, z)), h('div', { class: 'row' }, go, button('Another photo', () => shoot(z), { class: 'plain' }))); tell();
  };
  begin();
}

// ---- the plan ----
// a place for the name of a room where it covers the fewest dots, as near the middle as possible
const free = (r, dots) => { const mx = (r.x0 + r.x1) / 2, mz = (r.z0 + r.z1) / 2; let best = [mx, mz], least = Infinity;
  for (let i = -6; i <= 6; i++) for (let k = -1; k <= 1; k++) { const x = mx + k * (r.x1 - r.x0) * .12, z = mz + i / 6 * (r.z1 - r.z0) * .38, n = dots.filter(d => Math.abs(d.x - x) < .75 && Math.abs(d.z - z + .08) < .24).length + Math.hypot(x - mx, z - mz) / 9; if (n < least) [best, least] = [[x, z], n]; }
  return best; };
const WHY = { one: ['Only one answer', 'It may be right. But no photo from another day confirms it, so it gets no dot.'], date: ['No date in the file', 'Mementa can’t tell which other photos are from another day, so nothing confirms the place.'], far: ['Two answers that do not agree', 'Mementa works each place out twice, the second time with only the photos of other days.'], twin: ['This room looks the same from both ends', 'Or it looks like another room. The photos fit there as well, or the room shows two different things at one place. Mementa can’t tell which end is which.'], hangs: ['Known only through such a room', 'These photos hang on the rest of the house only through a room that Mementa could not tell from its rival.'], other: ['Other photos show other things there', 'The place fits some marks, but this photo does not show most of what the others have seen there. Often it is the same kind of furniture in another house.'], room: ['No room around it', 'Mementa could draw no room there, so it could not test the place.'], few: ['Too few photos to test the room', 'Not enough of this room was photographed twice on one day.'],
  bare: ['Nothing to test it by', 'The other photos of this room show too little of the same walls and things from the same side. The place may be right, but nothing confirms it.'],
  against: ['Other photos speak against it', 'It fits a few photos, but not the rest of the house. Often this is a whole room that is seen through only one door.'], alone: ['Too little to go by', 'A face, food, a plain wall, another house: nothing in it that the other photos show too.'], high: ['Not possible', 'The answer was under the floor or above the ceiling.'] };
function plan(id, o) {
  const D = o.plan, R = D.rooms, name = k => o.rooms[k] || 'Room ' + (k + 1), sure = D.photos.filter(p => p.state === 'sure').length, about = D.photos.length - sure;
  const some = l => l.length ? l : [0, 4], xs = some([...R.flatMap(r => [r.x0, r.x1]), ...D.photos.map(p => p.x)]), zs = some([...R.flatMap(r => [r.z0, r.z1]), ...D.photos.map(p => p.z)]), edge = .75, x0 = Math.min(...xs) - edge, z0 = Math.min(...zs) - edge, W = Math.max(...xs) + edge - x0, H = Math.max(...zs) + edge - z0;
  const see = h('div', { class: 'see-it', 'aria-live': 'polite' }, h('p', { class: 'soft' }, 'Press a dot to see its photo.')), dots = [];
  const wall = (r, a, b, back) => h('line', { class: 'wall' + (back ? ' back' : ''), x1: a[0], y1: a[1], x2: b[0], y2: b[1] });
  const pick = (i, by) => { const p = D.photos[i]; dots.forEach((d, k) => d.classList.toggle('on', k === i));
    see.replaceChildren(h('img', { src: src(id, p.name), alt: file(p.file) }), h('p', {}, h('b', {}, [day(p.when), p.room != null && name(p.room)].filter(Boolean).join(', ') || 'No date')), h('p', { class: 'soft' }, file(p.file)), h('p', { class: 'soft' }, p.state === 'sure' ? `Tested: two answers ${Math.max(1, Math.round(p.apart[0] * 100))} cm apart, and nothing in the other photos of this room speaks against it. It can still be wrong.` : `About here: two answers, ${Math.round(p.apart[0] * 100)} cm and ${Math.round(p.apart[1])}° apart.`), h('div', { class: 'row' }, button('‹ Before', () => pick((i || D.photos.length) - 1)), button('Next ›', () => pick((i + 1) % D.photos.length))));
    if (by === 'dot' && innerWidth < 1000) see.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); };
  const svg = h('svg', { class: 'plan', viewBox: `${x0} ${z0} ${W} ${H}`, role: 'group', 'aria-label': 'Plan of the rooms, seen from above' },
    R.map(r => h('rect', { class: 'room', x: r.x0, y: r.z0, width: r.x1 - r.x0, height: r.z1 - r.z0 })), h('path', { class: 'dust', d: D.dust.map(([x, z]) => `M${x} ${z}h0`).join('') }),
    R.map(r => [['z0', [r.x0, r.z0], [r.x1, r.z0]], ['z1', [r.x0, r.z1], [r.x1, r.z1]], ['x0', [r.x0, r.z0], [r.x0, r.z1]], ['x1', [r.x1, r.z0], [r.x1, r.z1]]].map(([k, a, b]) => wall(r, a, b, r.back.includes(k)))),
    D.openings.flatMap(g => [g.at, g.at2].filter(v => v != null).map(v => h('line', { class: g.kind, ...(g.axis === 'x' ? { x1: v, x2: v, y1: g.u0, y2: g.u1 } : { y1: v, y2: v, x1: g.u0, x2: g.u1 }) }))),
    R.map(r => { const under = R.some(q => q !== r && Math.abs(q.z1 - r.z0) < .4 && q.x0 < r.x1 && q.x1 > r.x0), beside = R.some(q => q !== r && Math.abs(q.x1 - r.x0) < .4 && q.z0 < r.z1 && q.z1 > r.z0), x = beside ? r.x1 + .4 : r.x0 - .2, z = (r.z0 + r.z1) / 2;
      return [h('text', { class: 'length', x: (r.x0 + r.x1) / 2, y: under ? r.z1 + .42 : r.z0 - .2 }, both(r.x1 - r.x0)), h('text', { class: 'length', transform: `translate(${x} ${z}) rotate(-90)` }, both(r.z1 - r.z0))]; }),
    D.photos.map((p, i) => { const a = Math.atan2(p.to[1], p.to[0]), v = Math.min(p.view, 100) * Math.PI / 360, q = [a - v, a + v].map(t => `${(p.x + .5 * Math.cos(t)).toFixed(3)} ${(p.z + .5 * Math.sin(t)).toFixed(3)}`);
      return dots[i] = h('g', { class: 'cam' + (p.state === 'sure' ? '' : ' about'), tabindex: 0, role: 'button', 'aria-label': `Photo ${file(p.file)}`, click: () => pick(i, 'dot'), keydown: e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(i, 'dot'); } } }, h('path', { d: `M${p.x} ${p.z}L${q[0]}L${q[1]}Z` }), h('circle', { cx: p.x, cy: p.z, r: .085 }), h('circle', { class: 'touch', cx: p.x, cy: p.z, r: .2 })); }),
    R.map((r, k) => { const [x, y] = free(r, D.photos); return h('text', { class: 'called', x, y }, name(k)); }));
  svg.style.setProperty('--t', innerWidth < 1000 ? W * 15 / Math.min(innerWidth - 32, 900) : .27);
  const [g, c] = D.sizes, off = Math.abs(c.off) * 100, open = D.photos.filter(p => p.room == null).length, group = Object.keys(WHY).map(k => [k, D.rest.filter(p => p.why === k)]).filter(([, l]) => l.length);
  show(h('h1', {}, o.name, ' ', EARLY()),
    h('p', { class: 'lead' }, D.photos.length + R.length === 0 ? `There is no plan of this house yet. Mementa does not know where any of the ${many(D.rest.length, 'photo')} was taken.` : `${sure} of ${many(D.photos.length + D.rest.length, 'photo')} have a place that nothing speaks against.${about ? ` ${about} more ${about === 1 ? 'is' : 'are'} about right.` : ''} For ${D.rest.length}, Mementa does not know.`),
    open > 2 && h('p', { class: 'soft narrow' }, `${open} dots stand in no room. The photos do not show enough of the walls there to draw it. Photos that show those walls would help.`),
    D.twins > 0 && h('section', { class: 'alike' }, h('h2', {}, R.length ? 'Rooms that are not on the plan' : 'Why there is no plan'),
      h('p', { class: 'warn' }, `Mementa could not tell these rooms apart. A room can look the same from both ends, or like another room, and then a photo fits in two places. ${R.length ? 'So these rooms are not drawn, and their photos get no dot.' : 'That is why there is no plan and no dot.'}`),
      (D.alike || []).map((a, k) => h('section', {}, h('h3', {}, `Group ${k + 1}: ${many(a.photos, 'photo')}`), h('p', { class: 'narrow' }, `Mementa took these for one room. They can be two ends of it, or different rooms that look alike.${a.photos > a.show.length ? ` Here are ${a.show.length} of them.` : ''}`), h('div', { class: 'shots' }, a.show.map(n => h('figure', {}, h('img', { src: src(id, n, true), alt: '', loading: 'lazy' }), file((D.rest.find(p => p.name === n) || { file: '' }).file)))))),
      h('h3', {}, 'What can help'), h('ul', { class: 'narrow' }, h('li', {}, 'Photos through the open doors, from each room into the next.'), h('li', {}, 'Photos that show what is different: a picture on the wall, a lamp, a window and what is outside. Take in the wall and the floor around it.')),
      h('p', { class: 'soft narrow' }, 'Put them into the same folder. Then press “More photos came”. It may still not be enough.')),
    D.days < 2 && h('p', { class: 'warn' }, 'These photos are from one day, or their files have no dates. So the second answers are weaker proof than usual.'),
    !R.length && !D.twins && h('p', { class: 'warn' }, 'The photos do not show enough of any room to draw it and to test it. More wide photos of each room can help, best from different days.'),
    R.length + D.photos.length > 0 && h('div', { class: 'house' }, h('div', { class: 'gap' }, svg, h('p', { class: 'key' }, h('span', {}, h('i'), 'Tested'), about > 0 && h('span', {}, h('i', { class: 'o' }), 'About here'), R.some(r => r.back.length) && h('span', {}, 'Dotted wall: seen only from the next room'))), see),
    R.length > 0 && h('section', { class: 'names' }, h('h2', {}, 'Rooms'), R.map((r, k) => { const i = h('input', { type: 'text', maxlength: 40, value: o.rooms[k] || '', placeholder: 'What do you call it?', 'aria-label': 'Name of room ' + (k + 1) });
      return h('form', { submit: safely(async e => { e.preventDefault(); plan(id, await ask('name', { house: id, room: k, name: i.value })); }) }, h('label', {}, `${name(k)}: ${feet(r.x1 - r.x0)} × ${feet(r.z1 - r.z0)}`), i, h('button', {}, 'Save')); }),
      h('p', { class: 'soft narrow' }, 'Walls are usually right within an inch or two. Where furniture hides a wall, it can be a foot off. Doors and windows can be missing. Do not order furniture from this plan without a tape measure. This extra is early: we have not tried it on a real house yet.')),
    R.length > 0 && h('section', {}, h('h2', {}, 'Is the size right?'), h('p', { class: 'narrow' }, `“${g.name}”, ${both(g.known)}, set the size. The check: you said “${c.name}” is ${both(c.known)}. On the plan it is ${both(c.measured)}, ${off < .05 ? 'the same' : `${off.toFixed(1)}% ${c.off > 0 ? 'more' : 'less'}`}.`)),
    D.rest.length > 0 && h('section', { class: 'rest' }, h('h2', {}, `We do not know where these were taken (${D.rest.length})`), group.map(([k, l]) => h('section', {}, h('h3', {}, `${WHY[k][0]} (${l.length})`), h('p', { class: 'narrow' }, WHY[k][1]), h('div', { class: 'shots' }, l.map(p => h('figure', {}, h('img', { src: src(id, p.name, true), alt: '', loading: 'lazy' }), file(p.file))))))),
    D.bad.length > 0 && h('section', {}, h('h2', {}, 'Not used'), h('ul', {}, D.bad.map(([f, w]) => h('li', {}, `${file(f)}: ${w}`)))),
    h('div', { class: 'row' }, button('Mark the sizes again', safely(async () => { await ask('again', { house: id }); await house(id); })), button('More photos came', safely(async () => { await ask('start', { house: id }); await house(id); })), h('a', { class: 'button', href: '#' }, 'All houses')),
    R.length > 0 && h('p', { class: 'soft narrow' }, 'This plan shows your home and who stood where. It stays on this computer: Mementa puts it on no page of the archive, and in no copy for others.'));
}

const go = safely(() => { const id = decodeURIComponent(location.hash.slice(1)); return id ? house(id) : front(); });
addEventListener('hashchange', go); go();
