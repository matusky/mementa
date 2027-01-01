// Naming faces on an open picture. Only the person who added the picture gets this file (live.py), after site.js, whose words it uses: items, P, h, nm, trail, go.
// Under the picture stands "Name the faces". With it on, each face has a box: a name, a name with a question mark (only the program thinks so), or a yellow "Who?".
// A tap on a face opens the list; a tap beside the boxes adds a face that was missed. One tap saves, and Undo takes it back.
'use strict';
(() => {
  const KEY = document.currentScript.dataset.key, ON = 'name faces', KEPT = 'faces last'; let on = keep.get(ON) === '1', A = null, mine = new Set(), who = new Map(), recent = []; try { recent = JSON.parse(keep.get(KEPT) || '[]'); } catch { }
  const fold = s => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase(), button = (t, c, f) => h('button', { type: 'button', class: c, onclick: f }, t), clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  async function ask(what, o = {}) {
    let r; try { r = await fetch('live/tap/' + what, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Mementa': KEY }, body: JSON.stringify(o) }); } catch { throw Error('Mementa does not run any more. Start it again, then load this page again.'); }
    const a = await r.json().catch(() => ({})); if (!r.ok) throw Error(r.status === 403 ? 'Please load this page again.' : a.error || 'This was not saved. Please try again.'); return a;
  }
  const called = id => who.get(id)?.call || (has(P, id) ? nm(id) : '?');

  /** under the picture that is open now */
  function mount() {
    const id = /^#\/item\/([^/]+)$/.exec(location.hash)?.[1], main = $('main'), stage = main.querySelector('.stage'), whole = main.querySelector('.whole'), pic = whole && whole.querySelector('img'), x = id && items[decodeURIComponent(id)];
    if (main.querySelector('.tap')) return; if (!x || !pic || !mine.has(x.id)) return main.classList.remove('naming');
    const text = h('p', { class: 'tap-say' }), hint = h('p', { class: 'soft tap-hint' }, 'A face has no box? Tap it on the photo to add it.'), note = h('p', { class: 'soft tap-note', role: 'status' }), ok = button('The names are right', 'tap-ok', () => yes()), back = button('Undo', 'tap-undo', () => send('undo')), turn = button('', 'tap-turn', () => { on = !on; keep.set(ON, on ? 1 : null); note.textContent = ''; if (!on) line(); draw(); });
    const bar = h('section', { class: 'tap', 'aria-label': 'Names on this photo' }, text, hint, h('div', { class: 'tap-do' }, ok, back, turn), note), layer = h('div', { class: 'tap-faces' }); let now = null, busy = false; stage.after(bar); whole.append(layer);
    const nextOne = () => { const l = trail, n = l.indexOf(x.id); for (let k = 1; k < l.length; k++) { const i = l[(n + k) % l.length]; if (mine.has(i)) return i; } return null; };
    const draw = () => {
      main.classList.toggle('naming', on && !!now); turn.textContent = on ? 'Done' : 'Name the faces'; turn.setAttribute('aria-pressed', String(on)); if (!now) { ok.hidden = back.hidden = hint.hidden = turn.hidden = true; return; }
      const L = now.faces, open = L.filter(f => !f.how).length, maybe = L.filter(f => f.how === 'guess' || f.how === 'maybe').length, named = L.filter(f => f.who), count = (n, one, more) => n === 1 ? one : `${n} ${more}`; turn.hidden = false;
      text.textContent = !on ? open + maybe ? count(open + maybe, 'One face has no name yet.', 'faces have no name yet.') : '' : !L.length ? 'No face was found here. Tap a face to add it.' : open ? count(open, 'One face has', 'faces have') + ' no name yet. Tap a face to name it.' : maybe ? 'A name with a question mark is a guess. Tap a face to change it.' : named.length ? 'Every face has a name. Tap a face to change one.' : 'Nobody from the family is in this photo.';
      hint.hidden = !on || !L.length; ok.hidden = !on || !maybe && !nextOne(); ok.textContent = maybe ? 'The names are right' : 'Next photo'; back.hidden = !on || !now.back; layer.replaceChildren(...on ? L.map(sign) : []);
    };
    /** a box with the name under it */
    function sign(f) {
      const [l, t, w, b] = f.box, guess = f.how === 'guess' || f.how === 'maybe', word = f.how === 'none' ? 'Not family' : f.who ? called(f.who) + (guess ? '?' : '') : 'Who?', e = h('button', { type: 'button', class: 'tap-face' + (f.how ? guess ? ' is-maybe' : f.how === 'none' ? ' is-none' : '' : ' is-who') + (t + b > .93 ? ' is-low' : '') + (l + w / 2 < .15 ? ' is-left' : l + w / 2 > .85 ? ' is-right' : ''), 'aria-label': word, style: `left:${(l + w / 2) * 100}%;top:${(t + b / 2) * 100}%;width:max(${w * 100}%,40px);height:max(${b * 100}%,40px)`, onclick: () => choose(f) }, h('span', {}, word)); return e;
    }
    pic.addEventListener('click', e => {      // beside the boxes: a face that was missed, as large as the others here
      if (!on || !now) return; const r = pic.getBoundingClientRect(), W = pic.naturalWidth, H = pic.naturalHeight, size = now.faces.map(f => Math.max(f.box[2] * W, f.box[3] * H)).sort((a, b) => a - b), z = size.length ? size[size.length >> 1] : Math.min(W, H) * .14, w = Math.min(1, z / W), t = Math.min(1, z / H);
      choose({ box: [clamp((e.clientX - r.left) / r.width - w / 2, 0, 1 - w), clamp((e.clientY - r.top) / r.height - t / 2, 0, 1 - t), w, t].map(v => Math.floor(v * 1e4) / 1e4), how: '', fresh: true });
    });
    function take(a) { now = a; if (a.new) { who.set(a.new.id, a.new); if (!has(P, a.new.id)) P[a.new.id] = { name: a.new.full, living: 'unknown', facts: [] }; if (S) S.people[a.new.id] = [Math.max(0, S.far - 1), 0, a.new.call, '']; } for (const i of [...(x.who || []), ...a.who].map(w => w.id)) delete seen[i]; x.who = a.who; }
    /** -> '' when it is saved, else the words that say what went wrong */
    async function send(what, o = {}) {
      if (busy) return 'One moment.'; busy = true; bar.toggleAttribute('data-busy', true); let wrong = ''; try { const a = await ask(what, { item: x.id, mark: now.mark, ...o }); take(a); wrong = a.wrong || ''; if (what === 'undo') await family(); } catch (e) { wrong = e.message; }
      busy = false; bar.toggleAttribute('data-busy', false); if (!bar.isConnected) return wrong; draw(); line(); note.textContent = wrong || (what === 'undo' ? 'Taken back.' : 'Saved.'); return wrong;
    }
    async function yes() { if (now.faces.some(f => f.how === 'guess' || f.how === 'maybe') && await send('save', { do: 'right' })) return; const n = nextOne(); if (n) location.replace('#/item/' + n); }
    /** the names under the photo, as the page writes them */
    function line() { const l = (x.who || []).filter(w => w.role === 'in' && has(P, w.id)), about = main.querySelector('.about'), old = about.querySelector('[data-tap-names]') || [...about.children].find(e => e.tagName === 'DIV' && e.firstElementChild?.matches('.people,ul')); const e = h('div', { 'data-tap-names': '' }, l.length > 0 && people(l)); old ? old.replaceWith(e) : about.querySelector('.able')?.before(e); }

    // ---- the list: any name on top, then who is likely, then the family, the nearest first ----
    function choose(f) {
      if (busy) return; const d = h('dialog', { class: 'tap-list', 'aria-labelledby': 'tap-h' }), guess = f.how === 'guess' || f.how === 'maybe', field = h('input', { type: 'text', maxlength: 60, placeholder: 'Type any name', 'aria-label': 'Type any name', autocomplete: 'off', autocapitalize: 'words', spellcheck: 'false', enterkeyhint: 'done' }), add = h('button', { class: 'tap-add' }, 'Add'), out = h('div', { class: 'tap-rows' }), bad = h('p', { class: 'tap-bad', role: 'alert' });
      const W = pic.naturalWidth, H = pic.naturalHeight, [l, t, w, b] = f.box, s = 84 / (Math.max(w * W, b * H) * 1.5), cut = h('div', { class: 'tap-cut', style: `background-image:url("${pic.currentSrc || pic.src}");background-size:${W * s}px ${H * s}px;background-position:${42 - (l + w / 2) * W * s}px ${42 - (t + b / 2) * H * s}px` });
      const here = new Set(now.faces.filter(g => g !== f && g.who && g.how !== 'guess').map(g => g.who)), loose = (x.who || []).filter(w => w.role === 'in' && !w.box && w.id !== f.who).map(w => w.id), first = new Map([...(guess ? [[f.who, 'looks like this face']] : []), ...(f.like || []).map(i => [i, 'looks like this face']), ...loose.map(i => [i, 'named for this photo'])]);
      const all = [...new Set([...first.keys(), ...recent, ...who.keys()])].filter(i => who.has(i)).map(i => who.get(i)), press = async o => { if (out.hasAttribute('data-busy')) return; bad.textContent = ''; out.toggleAttribute('data-busy', true); const wrong = await send('save', { box: f.box, ...o }); out.toggleAttribute('data-busy', false); if (wrong) { bad.textContent = wrong; return; } const i = o.person || now.new?.id; if (i) { recent = [i, ...recent.filter(q => q !== i)].slice(0, 6); keep.set(KEPT, JSON.stringify(recent)); } d.close(); };
      const row = p => h('button', { type: 'button', onclick: () => press({ do: 'name', person: p.id }) }, p.pic ? round(p.pic) : h('span', { class: 'tap-round' }, (p.call || '?')[0].toUpperCase()), h('span', {}, h('b', {}, p.call), (first.get(p.id) || here.has(p.id) || p.line || p.full !== p.call) && h('small', {}, first.get(p.id) || (here.has(p.id) ? 'on this photo already' : [p.full !== p.call && p.full, p.line].filter(Boolean).join(', '))))), last = (t, o) => button(t, 'tap-off', () => press(o));
      const list = () => { const q = fold(field.value).trim(), hit = p => !q || [p.call, p.full, ...(p.also || [])].some(s => (' ' + fold(s)).includes(' ' + q)); out.replaceChildren(...all.filter(p => p.id !== f.who || guess).filter(hit).map(row), ...(q ? [] : [f.who && last(guess ? `Not ${called(f.who)}` : `Take the name ${called(f.who)} off`, { do: 'off' }), !f.fresh && f.how !== 'none' && last('Not family', { do: 'none' }), f.add && last('This is no face', { do: 'gone' })].filter(Boolean))); add.disabled = !q; };
      field.addEventListener('input', list); const form = h('form', { onsubmit: e => { e.preventDefault(); const n = field.value.trim().replace(/\s+/g, ' '); if (!n) return; const p = all.filter(p => [p.call, p.full, ...(p.also || [])].some(s => fold(s) === fold(n))); press({ do: 'name', ...(p.length === 1 ? { person: p[0].id } : { name: n }) }); } }, field, add);
      d.append(h('div', { class: 'tap-head' }, cut, h('h2', { id: 'tap-h', tabindex: -1 }, f.who ? guess ? `Is this ${called(f.who)}?` : `Not ${called(f.who)}?` : 'Who is this?'), button('Close', 'tap-close', () => d.close())), form, bad, out); list(); d.addEventListener('keydown', e => e.stopPropagation()); d.addEventListener('close', () => d.remove()); d.addEventListener('click', e => { if (e.target === d) d.close(); }); gone = () => d.remove(); document.body.append(d); d.showModal(); d.querySelector('h2').focus({ preventScroll: true });
    }
    draw(); ask('photo', { item: x.id }).then(a => { take(a); if (bar.isConnected) draw(); }, e => { note.textContent = e.message; });
  }
  let gone = () => { };
  function round(src) { if (typeof src === 'string') return h('img', { class: 'tap-round', src: src.replace('../../', ''), alt: '' }); const [f, l, t, w, b] = src; return h('span', { class: 'tap-round' }, h('img', { src: f.replace('../../', ''), alt: '', style: `width:${100 / w}%;height:${100 / b}%;left:${-l / w * 100}%;top:${-t / b * 100}%` })); }
  const family = () => ask('state').then(a => { mine = new Set(a.mine); who = new Map(a.people.map(p => [p.id, p])); recent = recent.filter(i => who.has(i)); });
  family().then(() => { mount(); new MutationObserver(() => mount()).observe($('main'), { childList: true }); addEventListener('hashchange', () => { gone(); if (!/^#\/item\//.test(location.hash)) $('main').classList.remove('naming'); }); }, () => { });
})();
