// Add photos, talk about them, an interview, who is this, is this right, repair. Everything goes to the computer in the house and nowhere else.
'use strict';
const KEY = document.documentElement.dataset.key, DOOR = document.documentElement.dataset.door, $ = document.getElementById.bind(document), M = DOOR ? '' : '../';
function h(tag, at, ...kids) {      // words are always words, never HTML
  const svg = /^(svg|path|g)$/.test(tag), e = svg ? document.createElementNS('http://www.w3.org/2000/svg', tag) : document.createElement(tag);
  for (const [k, v] of Object.entries(at || {})) if (v != null && v !== false) k.startsWith('on') ? e.addEventListener(k.slice(2), v) : e.setAttribute(k, v === true ? '' : v);
  for (const k of kids.flat(9)) if (k != null && k !== false && k !== '') e.append(k);
  return e;
}
const put = (e, ...l) => e.replaceChildren(...l.flat(9).filter(x => x != null && x !== false && x !== ''));
const show = (...l) => { $('main').replaceChildren(...l.flat(9).filter(Boolean)); };
const clock = s => Math.floor(s / 60) + ':' + String(Math.floor(s % 60)).padStart(2, '0'), many = (n, w) => n + ' ' + w + (n === 1 ? '' : 's'), sleep = t => new Promise(r => setTimeout(r, t));
let badTimer; function bad(t) { $('bad').textContent = t; $('bad').hidden = !t; clearTimeout(badTimer); if (t) badTimer = setTimeout(() => bad(''), 9000); }
const head = { 'X-Mementa': DOOR ? 'door' : KEY };
async function ask(name, o = {}) {
  let r; try { r = await fetch(name, { method: 'POST', headers: { ...head, 'Content-Type': 'application/json' }, body: JSON.stringify(o) }); } catch { throw Error(DOOR ? 'The computer does not answer. Is its page still open?' : 'Mementa does not run any more. Start it again: mementa.py serve'); }
  const j = await r.json().catch(() => ({})); if (!r.ok) throw Error(j.error || 'This did not work.'); return j;
}
const safely = f => async (...a) => { try { bad(''); return await f(...a); } catch (e) { bad(e.message); } };
let S = {}, leave = [];      // leave: what has to stop when the page changes
const by = { get: () => sessionStorage.getItem('by') || '', person: () => sessionStorage.getItem('person') || null, set(n, id) { sessionStorage.setItem('by', n); id ? sessionStorage.setItem('person', id) : sessionStorage.removeItem('person'); } };
const top_ = t => $('top').replaceChildren(DOOR ? h('a', {}, 'Family archive') : h('a', { href: '../index.html' }, S.title || 'Family archive'), h('span', { id: 'where' }, t || ''));

/** who is here? asked once. next() goes on */
function who(title, next) {
  const l = (S.people || []).filter(p => p.living !== 'no'), t = h('input', { type: 'text', autocomplete: 'name', maxlength: 60, 'aria-label': 'Your name', placeholder: 'Your name' });
  const go = (n, id) => { if (!n.trim()) return t.focus(); by.set(n.trim(), id); next(); };
  show(h('div', { class: 'gap narrow' }, h('h1', {}, title), l.length > 0 && l.length < 30 && h('div', { class: 'row' }, l.map(p => h('button', { onclick: () => go(p.name, p.id) }, p.name))),
    h('form', { class: 'gap', onsubmit: e => { e.preventDefault(); const p = (S.people || []).find(p => p.name === t.value.trim()); go(t.value, p && p.id); } }, t, h('button', { class: 'main' }, 'Go on'))));
  if (!l.length) t.focus();
}

// ---- recording ----
const KINDS = ['audio/webm;codecs=opus', 'audio/mp4', 'audio/webm', 'audio/ogg;codecs=opus'];
const canRecord = () => !!(window.isSecureContext && navigator.mediaDevices && window.MediaRecorder);
class Talk {
  constructor(what) { this.what = what; this.q = []; this.n = 0; this.t = 0; this.from = 0; }
  get time() { return this.t + (this.from ? (performance.now() - this.from) / 1000 : 0); }
  get on() { return !!this.from; }
  async begin(marks = []) {
    try { this.stream = this.stream || await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: true } }); } catch { throw Error('The browser may not use the microphone yet. Allow it at the top of the window, then press again.'); }
    const mime = KINDS.find(k => MediaRecorder.isTypeSupported(k)) || ''; this.r = new MediaRecorder(this.stream, { ...(mime && { mimeType: mime }), audioBitsPerSecond: 96000 });
    this.rec = (await ask('rec_begin', { what: this.what, by: by.get(), person: by.person(), mime: this.r.mimeType || mime })).rec;
    this.r.ondataavailable = e => { if (e.data.size) { this.q.push(e.data); this.send(); } }; this.ended = new Promise(r => { this.r.onstop = r; });
    this.r.start(4000); this.from = performance.now(); this.hearing(); for (const m of marks) await this.mark(m);
  }
  hearing() {      // the red dot grows with the voice, so that everybody sees that it hears
    try { const c = this.c = new AudioContext(), a = c.createAnalyser(), b = new Uint8Array(a.fftSize = 512); c.createMediaStreamSource(this.stream).connect(a); const f = () => { if (!this.c) return; a.getByteTimeDomainData(b); let m = 0; for (const v of b) m = Math.max(m, Math.abs(v - 128)); document.documentElement.style.setProperty('--loud', this.on ? Math.min(1, m / 50).toFixed(2) : 0); requestAnimationFrame(f); }; f(); } catch { /* it records without the dot */ }
  }
  async send() {      // one piece after the other; a piece that does not get through is sent again
    if (this.busy) return this.busy; this.busy = (async () => {
      while (this.q.length) {
        let r; try { r = await fetch(`rec_more?rec=${this.rec}&n=${this.n}`, { method: 'POST', headers: head, body: this.q[0] }); } catch { bad('The recording waits for the computer. Please leave this page open.'); await sleep(1500); continue; }
        if (!r.ok) { const j = await r.json().catch(() => ({})); throw Error(j.error || 'The recording could not be kept.'); } this.n++; this.q.shift();
      }
    })(); try { await this.busy; } finally { this.busy = null; }
  }
  mark(m) { return ask('rec_mark', { rec: this.rec, t: this.time, ...m }); }
  pause() { if (!this.on) return; this.t = this.time; this.from = 0; this.r.pause(); }
  go() { if (this.on) return; this.r.resume(); this.from = performance.now(); }
  async end() {
    if (!this.r) return {}; this.t = this.time; this.from = 0; this.r.stop(); await this.ended; await this.send(); this.quiet(); const rec = this.rec; this.r = null; this.n = 0; const seconds = this.t; this.t = 0;
    return ask('rec_end', { rec, seconds });
  }
  quiet(all) { if (this.c) this.c.close(); this.c = null; document.documentElement.style.setProperty('--loud', 0); if (all && this.stream) { this.stream.getTracks().forEach(t => t.stop()); this.stream = null; } }
}
/** a phone may not use its microphone on a page of the home network. Its own camera can, and gives us the film with the voice. */
async function sendRecording(file, photo) {
  const { rec } = await ask('rec_begin', { what: 'told', by: by.get(), mime: file.type || 'video/mp4' }); await ask('rec_mark', { rec, t: 0, photo });
  for (let n = 0, at = 0; at < file.size; n++, at += 4e6) { const r = await fetch(`rec_more?rec=${rec}&n=${n}`, { method: 'POST', headers: head, body: file.slice(at, at + 4e6) }); if (!r.ok) throw Error('The recording did not get through. Please try again.'); }
  return ask('rec_end', { rec });
}

/** new photos wait for the one who is here: the line, and the way to them */
const waiting = ([t, soft, go]) => h('div', { class: 'first' }, h('p', {}, h('b', {}, t), ' ', soft), h('a', { class: 'button main', href: 'new/' }, go));

const V = {
  // ---- the start ----
  async ''() {
    top_(); const w = S.waits || {}, a = (to, t, s) => h('a', { href: '#' + to }, h('b', {}, t), h('span', { class: 'soft' }, s));
    show(h('h1', {}, 'What would you like to do?'), h('div', { class: 'doors' }, w.new && h('a', { href: 'new/' }, h('b', {}, 'New photos'), h('span', { class: 'soft' }, w.new.slice(0, 2).join(' '))), a('add', 'Add photos, films, and documents', 'From this computer, a phone, a scanner, Google or iCloud.'), a('tell', 'Tell me about this one', 'Look at one picture after the other and say what you know.'),
      a('interview', 'An interview', 'One good question at a time, recorded here.'), S.mine && h('a', { href: 'who/' }, h('b', {}, 'Who is this?'), h('span', { class: 'soft' }, w.faces ? many(w.faces, 'question') + ' about faces in photos that you added. Only you see them.' : S.looking ? 'The faces in your photos are being looked for.' : 'No face in your photos waits for a name.')), a('pets', 'Which pet is this?', w.pets ? many(w.pets, 'question') + ' left.' : 'The cats and dogs in your pictures, one after the other.'), a('worth', 'What else is worth a page?', 'Find things that turn up in several pictures or stories.'), a('right', 'Is this right?', w.right ? many(w.right, 'thing') + ' that somebody said, waiting for your yes.' : 'What people said, before it counts as known.'), a('lookers', 'Who may look', 'An email address, and which person of the family that is.'), a('held', 'Hidden photos', w.held ? many(w.held, 'file') + ' that nobody sees.' : 'Photos and films that nobody sees.'), h('a', { href: 'people/' }, h('b', {}, 'People and names'), h('span', { class: 'soft' }, 'Everybody in the tree, and what you call them.')), a('in', S.me ? `Signed in: ${S.me}` : 'Sign in', S.me ? 'The photos you add now are yours to name.' : 'Then you are asked who is in the photos that you add.')));
  },

  // ---- add photos ----
  add() {
    top_('Add'); let scan = false, paper = false, busy = false; const say = h('div', { role: 'status', class: 'gap' }), result = { new: 0, twice: 0, no: [], paths: [], zips: [] };
    const send = (f, folder) => new Promise((ok, no) => { const x = new XMLHttpRequest(); x.open('POST', `add?name=${encodeURIComponent(f.name)}&folder=${encodeURIComponent(folder)}${paper ? '&paper=1' : ''}`); for (const k in head) x.setRequestHeader(k, head[k]); x.upload.onprogress = e => send.part(e.loaded); x.onload = () => { let j = {}; try { j = JSON.parse(x.responseText); } catch { /* below */ } x.status === 200 ? ok(j) : no(Error(j.error || 'This did not work.')); }; x.onerror = () => no(Error('LOST')); x.send(f); });
    async function take(l) {
      l = l.filter(([f]) => !/^(\.|Thumbs\.db|desktop\.ini)/.test(f.name)); if (!l.length || busy) return; busy = true; const all = l.reduce((s, [f]) => s + f.size, 0) || 1; let done = 0; const bar = h('progress', { max: 1, value: 0 }), t = h('p'); put(say, t, bar);
      Object.assign(result, { new: 0, twice: 0, no: [], paths: [], zips: [] });
      for (let i = 0; i < l.length; i++) {
        const [f, folder] = l[i]; t.textContent = `${i + 1} of ${l.length}: ${f.name}`; send.part = n => { bar.value = (done + n) / all; };
        try { const r = await send(f, folder); if (/\.zip$/i.test(f.name)) result.zips.push(r.path); else if (r.twice) result.twice++; else { result.new++; result.paths.push(r.path); } } catch (e) { if (e.message === 'LOST') { put(say, h('p', {}, DOOR ? 'The connection to the computer is gone. Open a new code there and choose the same pictures again: those that arrived are left out.' : 'Mementa does not run any more. Start it again and choose the same pictures: those that arrived are left out.')); busy = false; return; } result.no.push(e.message); }
        done += f.size;
      }
      t.textContent = 'Reading them ...'; let r = {}; try { if (result.new || result.zips.length) r = await ask('added', { paths: result.paths, scan, by: by.get() }); if (r.waits && !DOOR) S = await ask('state'); } catch (e) { result.no.push(e.message); }
      const n = result.zips.length ? r.new : result.new; busy = false;
      put(say, h('h2', {}, n ? many(n, 'file') + ' added.' : 'Nothing new.'), result.twice > 0 && h('p', {}, many(result.twice, 'file') + (result.twice === 1 ? ' was' : ' were') + ' here already. Nothing is kept twice.'), result.no.length > 0 && h('p', {}, [...new Set(result.no)].slice(0, 6).join(' ')), r.waits && (DOOR ? h('p', {}, 'The family does not see new photos and films yet. Look through them on the computer first: “New photos”.') : waiting(S.waits.new || ['The family does not see them yet.', 'Look through them first.', 'Look through them'])), n > 0 && !DOOR && h('div', { class: 'row' }, h('a', { class: r.waits ? 'button' : 'button main', href: '../index.html#/pictures' }, 'See the archive')), DOOR && h('p', { class: 'soft' }, 'You can choose more.')); say.scrollIntoView({ block: 'nearest' });
    }
    const plain = l => [...l].map(f => [f, (f.webkitRelativePath || '').split('/').slice(0, -1).join('/')]), pick = at => { const i = h('input', { type: 'file', multiple: true, hidden: true, ...at, onchange: () => { take(plain(i.files)); i.value = ''; } }); return i; };
    const files = pick(DOOR ? { accept: 'image/*,video/*' } : {}), folder = pick({ webkitdirectory: true });
    const walk = async (e, at, out) => { if (e.isFile) out.push([await new Promise((ok, no) => e.file(ok, no)), at]); else { const r = e.createReader(); for (let l; (l = await new Promise((ok, no) => r.readEntries(ok, no))).length;) for (const c of l) await walk(c, (at ? at + '/' : '') + e.name, out); } return out; };
    const old = h('label', { class: 'line' }, h('input', { type: 'checkbox', onchange: e => { scan = e.target.checked; } }), h('span', {}, 'These are scans, or photos of old prints. ', h('span', { class: 'soft' }, 'Then the day of the camera does not count, and Mementa asks for the real one.'))), papers = h('label', { class: 'line' }, h('input', { type: 'checkbox', onchange: e => { paper = e.target.checked; } }), h('span', {}, 'These are pictures of letters or other documents. ', h('span', { class: 'soft' }, 'Then they go to the documents, not among the photos.')));
    if (DOOR) return show(h('div', { class: 'gap narrow' }, h('h1', {}, 'Add photos from this phone'), h('p', {}, 'They go to the computer in the house and nowhere else.'), files, h('button', { class: 'main', style: 'width:100%;min-height:84px;font-size:24px', onclick: () => files.click() }, 'Choose photos'), old, papers, say));
    const drop = h('div', { class: 'drop' }, h('strong', {}, 'Drop files or a folder here'), h('p', { class: 'soft' }, 'Photos, films, recordings, PDF and Word files, and a family tree (.ged). Your files are copied, never moved or changed.'), h('div', { class: 'row', style: 'justify-content:center' }, h('button', { class: 'main', onclick: () => files.click() }, 'Choose files'), h('button', { onclick: () => folder.click() }, 'Choose a folder')), files, folder);
    for (const k of ['dragover', 'dragenter']) drop.addEventListener(k, e => { e.preventDefault(); drop.classList.add('over'); }); drop.addEventListener('dragleave', () => drop.classList.remove('over'));
    drop.addEventListener('drop', safely(async e => { e.preventDefault(); drop.classList.remove('over'); const l = [...e.dataTransfer.items].map(i => i.webkitGetAsEntry && i.webkitGetAsEntry()).filter(Boolean), out = []; if (!l.length) return take(plain(e.dataTransfer.files)); for (const x of l) await walk(x, '', out); take(out); }));
    const out = (u, t) => h('a', { href: u, target: '_blank', rel: 'noreferrer' }, t);
    show(h('h1', {}, 'Add photos, films, and documents'), h('p', { class: 'soft', style: 'margin-bottom:18px' }, S.me ? `Signed in: ${S.me}. Only you see new photos and films until you show them to the family.` : ['New photos and films wait on this computer until somebody has looked through them. Should only you see them, and name the faces? Then ', h('a', { href: '#in' }, 'sign in'), ' before you add them.']), h('div', { class: 'two' }, h('div', { class: 'gap' }, drop, old, papers, say), h('div', { class: 'gap' }, phone('add'), h('div', { class: 'lines' },
      h('div', {}, h('b', {}, 'From Google Photos'), h('p', { class: 'soft' }, 'Order a copy at ', out('https://takeout.google.com', 'takeout.google.com'), '. Drop the .zip files here as they come. Days, places and names come along.')),
      h('div', {}, h('b', {}, 'From iCloud'), h('p', { class: 'soft' }, 'Ask for a copy of iCloud Photos at ', out('https://privacy.apple.com', 'privacy.apple.com'), '. Drop the .zip files here.')),
      h('div', {}, h('b', {}, 'From a scanner'), h('p', { class: 'soft' }, 'Let it save into one folder and drop that folder here, as often as you like. Only what is new is taken.'))))));
  },

  // ---- tell me about this one ----
  async tell(about, value) {
    if (!by.get()) return who('Who is telling?', () => V.tell(about, value)); top_(by.get());
    if (!about && !DOOR) {
      const b = (t, a, v) => h('button', { onclick: () => { location.hash = `tell/${a}${v ? '/' + v : ''}`; } }, t), P = (S.people || []);
      return show(h('div', { class: 'gap' }, h('h1', {}, 'Which pictures?'), h('div', { class: 'row' }, b('Those nobody has told about', 'new')), S.years.length > 0 && [h('h2', {}, 'One year'), h('div', { class: 'row' }, S.years.map(y => b(y, 'year', y)))], P.length > 0 && [h('h2', {}, 'One person'), h('div', { class: 'row' }, P.slice(0, 60).map(p => b(p.name, 'person', p.id)))], phone('tell'), h('p', { class: 'soft' }, 'Not ', by.get(), '? ', h('button', { class: 'plain', onclick: () => { by.set(''); V.tell(); } }, 'Somebody else tells'))));
    }
    const { pictures: l } = await ask('tell', { about, value }), talk = new Talk('told'); let n = 0, kept = 0; leave.push(async () => { if (talk.r) await talk.end().catch(() => 0); talk.quiet(true); });
    const step = () => {
      const x = l[n]; if (!x) { top_(by.get()); talk.quiet(true); return show(h('div', { class: 'gap narrow' }, h('h1', {}, l.length ? 'Thank you.' : 'No picture is left here.'), kept > 0 && h('p', {}, many(kept, 'picture') + (kept === 1 ? ' has' : ' have') + ' your voice now.'), !DOOR && h('a', { class: 'button main', href: '#tell' }, 'Choose others'))); }
      $('where').textContent = `${by.get()}, ${n + 1} of ${l.length}`;
      const time = h('output', { class: 'time' }), done = h('p', { role: 'status', class: 'soft' }), next = h('button', { class: 'big', onclick: () => { n++; step(); } }, 'Next picture');
      const b = h('button', { class: 'rec' }, 'Talk'), film = h('input', { type: 'file', accept: 'video/*,audio/*', capture: 'user', hidden: true });
      b.onclick = safely(async () => {
        if (!canRecord()) return film.click(); b.disabled = true;
        try { if (!talk.r) { await talk.begin([{ photo: x.id }]); b.classList.add('on'); b.firstChild.data = 'Done'; next.hidden = true; } else { b.firstChild.data = 'Keeping it ...'; const r = await talk.end(); b.classList.remove('on'); if (r.item) kept++; n++; step(); } } finally { b.disabled = false; }
      });
      film.onchange = safely(async () => { const f = film.files[0]; if (!f) return; b.disabled = true; b.firstChild.data = 'Keeping it ...'; try { await sendRecording(f, x.id); kept++; n++; step(); } catch (e) { b.disabled = false; b.firstChild.data = 'Talk'; throw e; } });
      show(h('div', { class: 'talk tell' }, h('div', { class: 'see' }, h('img', { src: M + 'm/' + (x.l || x.m || x.s), alt: x.title || 'A picture of the family' })), h('h1', {}, 'Who is this, and what was going on?'), !canRecord() && h('p', { class: 'soft' }, 'Your camera opens. Film yourself or the picture while you talk, then choose “Use”.'), h('div', { class: 'bar' }, b, next, time), done, film));
      clearInterval(step.t); step.t = setInterval(() => { time.textContent = talk.on ? clock(talk.time) : ''; }, 300);
    }; leave.push(() => clearInterval(step.t)); step();
  },

  // ---- what is in this: a person, a thing or a pet ----
  async inside(id) {
    if (!by.get()) return who('Who knows what this is?', () => V.inside(id)); top_('What’s in this?'); const { x, there, known } = await ask('inside', { item: id }); if (!x) return show(h('h1', {}, 'This is not here.'));
    const KIND = [['person', 'A person'], ['thing', 'A thing'], ['pet', 'A pet']], t = h('input', { type: 'text', list: 'names', maxlength: 60, autocomplete: 'off', placeholder: 'Rosa, the red car, Rex' }), row = h('div', { class: 'row' });
    const send = o => safely(async () => { await ask('tag', { item: id, by: by.get(), ...o }); await V.inside(id); });
    const say = () => { const n = t.value.trim(), l = known.filter(k => k.name.toLowerCase() === n.toLowerCase()); put(row, !n ? [] : l.length ? l.map(k => h('button', { type: 'button', class: 'main', onclick: send({ what: k.what, id: k.id }) }, `Add ${k.name}`)) : [h('span', { class: 'soft' }, `${n} is new here. What is it?`), KIND.map(([k, w]) => h('button', { type: 'button', onclick: send({ what: k, name: n }) }, w))]); };
    t.oninput = say;
    const animal = h('button', { type: 'button', class: 'plain', onclick: safely(async () => { await ask('animal', { item: id, by: by.get() }); animal.replaceWith(h('span', { class: 'soft', role: 'status' }, 'It waits on the page “Which pet is this?”.')); }) }, 'A pet, but I do not know which');
    show(h('div', { class: 'two when' }, h('form', { class: 'gap', onsubmit: e => { e.preventDefault(); const b = row.querySelectorAll('button'); if (b.length === 1) b[0].click(); } }, h('h1', {}, 'What’s in this?'), there.map(w => h('p', { class: 'row' }, h('b', {}, (w.sure === 'maybe' ? 'Maybe ' : '') + w.name), h('button', { type: 'button', class: 'plain', 'aria-label': `${w.name} is not in it`, onclick: send({ out: w.id }) }, 'Not in it'))), h('label', {}, h('b', {}, 'A person, a thing or a pet'), t), h('datalist', { id: 'names' }, known.map(k => h('option', { value: k.name }))), row, (x.kind === 'photo' || x.kind === 'film') && h('p', {}, animal), h('p', {}, h('a', { href: '../index.html#/item/' + id }, 'Done'))), x.s && h('img', { class: 'this', src: M + 'm/' + (x.m && x.kind === 'photo' ? x.m : x.s), alt: x.title || 'The picture in question' })));
    t.focus();
  },

  // ---- which pet is this: a page of its own, pets.html ----
  pets() { if (by.get()) localStorage.setItem('who-looks', by.person() || 'name:' + by.get()); location.replace('pets/'); },

  // ---- what else is worth a page: it proposes, a person presses ----
  async worth(state, drafts) {
    if (!by.get()) return who('Who is choosing?', safely(() => V.worth()));
    top_('Worth a page?');
    const { ideas: L, said } = state?.ideas ? state : await ask('ideas');
    if (!(drafts instanceof Map)) drafts = new Map();
    let busy = false;
    const send = (what, o) => safely(async () => {
      if (busy) return;
      const y = scrollY, root = $('main'), page = location.hash;
      busy = true; root.inert = true;
      try {
        const result = await ask(what, { by: by.get(), ...o });
        if (page !== location.hash) return;
        drafts.delete(o.word); await V.worth(result, drafts); scrollTo(0, y);
      } finally { busy = false; root.inert = false; }
    });
    const open = id => safely(async e => {
      e.preventDefault(); const a = e.currentTarget;
      for (let i = 0; i < 20 && a.isConnected; i++) {
        if ((await ask('state', { thing: id })).ready) { if (a.isConnected) location.href = a.href; return; }
        await sleep(400);
      }
      if (a.isConnected) bad('The page isn’t ready yet. Try again in a moment.');
    });
    const one = x => {
      const d = drafts.get(x.word) || { on: new Set(), tales: new Set(), name: 'The ' + x.word };
      drafts.set(x.word, d);
      const { on, tales } = d;
      const files = new Set([...x.pictures, ...x.papers].map(p => p.id));
      for (const i of on) if (!files.has(i)) on.delete(i);
      for (const i of tales) if (!x.stories.some(p => p.id === i)) tales.delete(i);
      const t = h('input', { type: 'text', maxlength: 60, autocomplete: 'off', value: d.name, 'aria-label': 'Name of the page', oninput: e => { d.name = e.target.value; } });
      const make = h('button', { class: 'main' }), count = () => {
        const n = on.size + tales.size;
        make.disabled = !n; make.textContent = n ? 'Make a page (' + n + ')' : 'Make a page';
      };
      const tile = p => {
        const b = h('button', { type: 'button', 'aria-pressed': String(on.has(p.id)), onclick: () => {
          on.has(p.id) ? on.delete(p.id) : on.add(p.id); b.setAttribute('aria-pressed', String(on.has(p.id))); count();
        } }, h('img', { src: M + 'm/' + p.s, alt: p.title || p.date || 'Picture', loading: 'lazy' }), h('span', {}, p.why));
        return b;
      };
      const line = (set, p, text) => h('label', { class: 'line' }, h('input', { type: 'checkbox', checked: set.has(p.id), onchange: e => { e.target.checked ? set.add(p.id) : set.delete(p.id); count(); } }), h('span', {}, text, p.why && p.why !== text && h('small', { class: 'soft' }, p.why)));
      const dates = x.years && [...new Set(x.years)].join('–');
      count();
      return h('section', { class: 'idea' }, h('h2', {}, x.word[0].toUpperCase() + x.word.slice(1)),
        h('p', { class: 'soft' }, [x.n + ' possible matches', dates].filter(Boolean).join(' · ')),
        x.pictures.length > 0 && h('div', { class: 'thumbs' }, x.pictures.map(tile)),
        x.papers.map(p => line(on, p, p.title)), x.stories.map(p => line(tales, p, 'Story — ' + p.title)),
        h('form', { class: 'row', onsubmit: e => { e.preventDefault(); if (!make.disabled) send('worth', { word: x.word, answer: 'page', name: t.value, items: [...on], stories: [...tales] })(); } },
          t, make, h('button', { type: 'button', onclick: send('worth', { word: x.word, answer: 'no' }) }, 'No')));
    };
    show(h('div', { class: 'gap' }, h('h1', {}, 'What else is worth a page?'),
      h('p', { class: 'narrow' }, L.length ? 'These are guesses. Pick only the pictures and stories that belong together. Give the page a name.' : 'No more suggestions for now.'), L.map(one),
      said.length > 0 && h('div', { class: 'lines narrow' }, h('h2', {}, 'Your answers'), said.map(a => h('div', {},
        h('p', {}, h('b', {}, a.word[0].toUpperCase() + a.word.slice(1)), ' · ', a.answer === 'page' ? h('a', { href: '../index.html#/thing/' + a.thing, onclick: open(a.thing) }, a.name) : 'No page', h('span', { class: 'soft' }, ' · ' + a.by)),
        h('button', { class: 'plain', onclick: send('unworth', { word: a.word, id: a.id }) }, 'Take it back'))))));
  },

  // ---- when and where: the day of a picture, and its spot on the map ----
  async where(id) {
    if (!by.get()) return who('Who knows when and where?', () => V.where(id)); top_('When and where'); const { x, at, places: P } = await ask('spot', { item: id }); if (!x) return show(h('h1', {}, 'This is not here.'));
    if (!window.LAND) await new Promise((ok, no) => document.head.append(h('script', { src: '../map.js', onload: ok, onerror: () => no(Error('The map is not here.')) })));
    const my = la => -Math.log(Math.tan(Math.PI / 4 + la * Math.PI / 360)) * 180 / Math.PI, back = y => (Math.atan(Math.exp(-y * Math.PI / 180)) * 360 / Math.PI) - 90, key = n => Object.keys(P).find(k => k.toLowerCase() === n.trim().toLowerCase()), all = Object.values(P);
    const when = h('input', { type: 'text', maxlength: 60, value: x.date || '', placeholder: '1964, July 1964, about 1964' }), where = h('input', { type: 'text', list: 'places', maxlength: 60, value: x.place || '', placeholder: 'The lake, Dayton, Grandma’s house', oninput: () => { const k = key(where.value); if (k) { spot = null; aim(P[k]); } put_(); } });
    let spot = null, s = 60, cx, cy, d = null; const g = h('g', {}, h('path', { d: window.LAND, class: 'land', 'vector-effect': 'non-scaling-stroke' })), svg = h('svg', { role: 'img', 'aria-label': 'Map. Press the spot.' }, g), pin = h('span', { class: 'pin' }), dots = Object.entries(P).map(([n, p]) => [p, h('span', { class: 'dot' }, n)]), say = h('p', { class: 'soft', role: 'status' });
    const box = h('div', { class: 'map' }, svg, dots.map(q => q[1]), pin, h('div', { class: 'zoom' }, h('button', { 'aria-label': 'Nearer', onclick: () => { s = Math.max(.2, s / 2); put_(); } }, '+'), h('button', { 'aria-label': 'Farther', onclick: () => { s = Math.min(360, s * 2); put_(); } }, '−')));
    const aim = (p, w) => { cx = p[1]; cy = my(p[0]); if (w) s = w; }, now = () => spot || P[key(where.value)];
    function put_() { const W = box.clientWidth, H = box.clientHeight, k = W / s, set = (e, p) => { e.style.transform = `translate(${W / 2 + (p[1] - cx) * k}px,${H / 2 + (my(p[0]) - cy) * k}px)`; }; if (!W) return; g.setAttribute('transform', `translate(${W / 2 - cx * k} ${H / 2 - cy * k}) scale(${k})`); for (const [p, e] of dots) set(e, p); const p = now(); pin.hidden = !p; if (p) set(pin, p); say.textContent = spot ? 'The pin is where you pressed.' : p ? 'This place is on the map already. Press another spot to move it.' : 'Press the map where it was. The nearest town is enough.'; }
    if (P[key(where.value)]) aim(P[key(where.value)], 24); else if (at) { spot = where.value ? null : at; aim(at, 12); } else if (all.length) aim(all[0], 60); else aim([25, 0], 360);
    svg.addEventListener('pointerdown', e => { d = [e.clientX, e.clientY, 0]; svg.setPointerCapture(e.pointerId); }); svg.addEventListener('pointercancel', () => { d = null; });
    svg.addEventListener('pointermove', e => { if (!d) return; const k = box.clientWidth / s, a = e.clientX - d[0], b = e.clientY - d[1]; if (!d[2] && Math.hypot(a, b) < 6) return; cx -= a / k; cy -= b / k; d = [e.clientX, e.clientY, 1]; put_(); });
    svg.addEventListener('pointerup', e => { if (d && !d[2]) { const r = box.getBoundingClientRect(), k = r.width / s; spot = [back(cy + (e.clientY - r.top - r.height / 2) / k), cx + (e.clientX - r.left - r.width / 2) / k]; put_(); } d = null; });
    const keep = safely(async e => { e.preventDefault(); await ask('where', { item: id, by: by.get(), date: when.value.trim() === (x.date || '') ? '' : when.value.trim(), place: where.value.trim(), at: spot }); show(h('div', { class: 'gap narrow' }, h('h1', {}, 'Written down.'), h('p', {}, `It says that ${by.get()} said so.`), h('div', { class: 'row' }, h('a', { class: 'button main', href: '../index.html#/item/' + id }, 'Back to it'), h('a', { class: 'button', href: '../index.html#/places' }, 'See the map')))); });
    show(h('div', { class: 'two when' }, h('form', { class: 'gap', onsubmit: keep }, h('h1', {}, 'When and where was this?'), x.s && h('img', { class: 'this', src: M + 'm/' + x.s, alt: x.title || 'The picture in question' }), h('label', {}, h('b', {}, 'When'), when), h('label', {}, h('b', {}, 'Where'), where), h('datalist', { id: 'places' }, Object.keys(P).map(n => h('option', { value: n }))), h('button', { class: 'main' }, 'Keep it')), h('div', { class: 'gap' }, box, say)));
    const o = new ResizeObserver(put_); o.observe(box); leave.push(() => o.disconnect());
  },

  // ---- an interview ----
  async interview() {
    if (!by.get()) return who('Who tells today?', () => V.interview()); top_('A talk with ' + by.get());
    const { questions: Q } = await ask('questions', { person: by.person() }), talk = new Talk('interview'); let n = 0; leave.push(async () => { if (talk.r) await talk.end().catch(() => 0); talk.quiet(true); });
    const box = h('div', { class: 'ask screen' }), time = h('output', { class: 'time' }), b = h('button', { class: 'rec' }, 'Record'), end = h('button', { class: 'plain', hidden: true }, 'Finish'), back = h('button', { class: 'plain' }, 'Before'), next = h('button', { class: 'big' }, 'Next question');
    const draw = () => { const q = Q[n], x = q.photo; $('where').textContent = `${by.get()}, ${n + 1} of ${Q.length}`; box.className = 'ask screen' + (x ? ' with' : ''); put(box, ...[x && h('div', { class: 'see' }, h('img', { src: M + 'm/' + (x.l || x.m || x.s), alt: x.title || 'The picture in question' })), h('div', {}, h('h1', {}, q.q), h('ul', { class: 'more', style: 'margin-top:22px' }, q.more.map(m => h('li', {}, m))))].filter(Boolean)); back.disabled = !n; next.disabled = n === Q.length - 1; };
    const mark = () => talk.r && talk.mark({ q: Q[n].q, photo: Q[n].photo && Q[n].photo.id });
    const go = d => safely(async () => { n = Math.max(0, Math.min(Q.length - 1, n + d)); draw(); await mark(); }); next.onclick = go(1); back.onclick = go(-1);
    b.onclick = safely(async () => {
      b.disabled = true; try {
        if (!talk.r) { if (!canRecord()) throw Error('This browser cannot record. Try Chrome, Edge, Firefox or Safari on this computer.'); await talk.begin(); await mark(); } else talk.on ? talk.pause() : talk.go();
        b.className = 'rec ' + (talk.on ? 'on' : 'wait'); b.firstChild.data = talk.on ? 'Pause' : 'Go on'; end.hidden = false;
      } finally { b.disabled = false; }
    });
    end.onclick = safely(async () => { end.disabled = true; const length = talk.time, r = await talk.end(); talk.quiet(true); after(r, length); });
    show(h('div', { class: 'talk' }, box, h('div', { class: 'bar screen' }, b, next, back, end, time), h('p', { class: 'soft screen' }, 'The whole recording is kept on this computer. Pause as often as you like. ', h('button', { class: 'plain', onclick: () => print() }, 'Print the questions')), h('div', { class: 'print' }, h('h1', {}, 'Questions for ' + by.get()), h('ol', {}, Q.map((q, i) => h('li', {}, h('b', {}, `${i + 1}. ${q.q}`), q.photo && h('small', {}, 'Take the picture along: ' + (q.photo.title || q.photo.date || 'see the archive')), h('small', {}, q.more.join('  ')))))))); draw();
    const t = setInterval(() => { time.textContent = talk.r ? clock(talk.time) : ''; }, 300); leave.push(() => clearInterval(t));
    async function after(r, length) {
      if (!r.item) return show(h('h1', {}, 'Nothing was recorded.')); const say = h('div', { class: 'gap', role: 'status' });
      show(h('div', { class: 'gap narrow' }, h('h1', {}, 'Thank you.'), h('p', {}, `Your recording is kept, whole and unchanged (${clock(length)}).`), say, h('div', { class: 'row' }, h('a', { class: 'button main', href: '../index.html#/item/' + r.item }, 'Listen to it in the archive'), h('a', { class: 'button', href: '#tell' }, 'Look at pictures together'))));
      if (!r.words) return put(say, h('p', { class: 'soft' }, `The words can be written down on this computer too. That needs the tool “speech” (${S.tools.speech.mb} MB). Ask your AI for it, or type: `, h('code', {}, `python3 mementa.py tools get speech --by "${by.get()}"`)));
      put(say, h('p', { class: 'soft' }, 'The words are being written down on this computer. You can close this page.')); let gone = false; leave.push(() => { gone = true; });
      while (!gone) { await sleep(2000); const j = await ask('job', { item: r.item }).catch(() => ({})); if (j.state === 'works') continue; put(say, h('p', {}, j.state === 'done' ? `${many(j.lines, 'line')} are written down, each with its second. A program heard them, so look at the names.` : j.why || ''), j.right > 0 && h('p', {}, h('a', { href: '#right' }, many(j.right, 'thing') + ' that you may want to confirm'))); return; }
    }
  },

  // ---- signing in: who added the photos is asked about the faces in them, and nobody else ----
  async in(code) {
    const I = await ask('in/state'), word = (n, t) => h('input', { type: 'password', maxlength: 200, autocomplete: n, 'aria-label': t, placeholder: t }), done = safely(async o => { const r = await ask('in/enter', o); history.replaceState(null, '', '#in'); S = await ask('state'); location.hash === '#in' ? V.in() : 0; return r; }), least = `At least ${I.least} letters or numbers.`, lasts = 'You stay signed in until you press “Sign out” or Mementa stops. Closing the window is not enough. On a computer that others use too, sign out when you are done.'; top_(I.me || 'Sign in');
    if (code) { const w = word('new-password', 'A new passcode'); return show(h('form', { class: 'gap narrow', onsubmit: e => { e.preventDefault(); done({ code, word: w.value }); } }, h('h1', {}, 'Choose a passcode'), h('p', { class: 'soft' }, least + ' Then only you are asked who is in the photos that you added.'), w, h('button', { class: 'main' }, 'Keep it'))); }
    if (I.me) return show(h('div', { class: 'gap narrow' }, h('h1', {}, `You are signed in as ${I.me}.`), I.new && waiting(I.new), h('p', {}, 'Photos that you add now are yours to name. Nobody else on these pages sees the faces that have no name yet.'), h('div', { class: 'row' }, I.mine ? h('a', { class: I.new ? 'button' : 'button main', href: 'who/' }, 'Who is this?') : h('a', { class: I.new ? 'button' : 'button main', href: '#add' }, 'Add photos'), h('a', { class: 'button', href: '../index.html' }, 'See the archive'), h('button', { onclick: safely(async () => { await ask('in/out'); S = await ask('state'); await V.in(); }) }, 'Sign out')), h('p', { class: 'soft' }, lasts), h('p', { class: 'soft' }, 'A passcode keeps your questions on these pages to you. It does not lock the files: whoever can open the folder of the archive on this computer can read what is in it.')));
    let pick = null; const w = word('current-password', 'Your passcode'), n = h('input', { type: 'text', list: 'free', maxlength: 60, autocomplete: 'name', 'aria-label': 'Your name', placeholder: 'Your name' }), nw = word('new-password', 'Choose a passcode'), l = h('div', { class: 'row' }, I.accounts.map(p => h('button', { type: 'button', class: 'pick', 'aria-pressed': 'false', onclick: e => { pick = p.id; for (const b of l.children) b.setAttribute('aria-pressed', String(b === e.currentTarget)); w.focus(); } }, p.name)));
    if (I.accounts.length === 1) { pick = I.accounts[0].id; l.firstChild.setAttribute('aria-pressed', 'true'); }
    const fresh = h('form', { class: 'gap', onsubmit: e => { e.preventDefault(); const p = I.people.filter(p => p.name.toLowerCase() === n.value.trim().toLowerCase()); done({ new: true, name: n.value, word: nw.value, ...(p.length === 1 ? { person: p[0].id } : {}) }); } }, n, h('datalist', { id: 'free' }, I.people.map(p => h('option', { value: p.name }))), nw, h('p', { class: 'soft' }, least), h('button', { class: I.accounts.length ? null : 'main' }, 'Go on'));
    show(h('div', { class: 'gap narrow' }, h('h1', {}, 'Who are you?'), h('p', { class: 'soft' }, 'The person who adds a photo is asked who is in it. Nobody else sees those questions.'), h('p', { class: 'soft' }, lasts), I.accounts.length > 0 && h('form', { class: 'gap', onsubmit: e => { e.preventDefault(); pick ? done({ id: pick, word: w.value }) : bad('Press your name first.'); } }, l, w, h('button', { class: 'main' }, 'Sign in')), I.accounts.length > 0 && h('h2', {}, 'New here?'), fresh, h('p', { class: 'soft' }, 'Forgot the passcode, or your name is taken? The person who keeps the archive makes a link for a new one: ', h('code', {}, 'python3 mementa.py account "Your name"'))));
  },

  // ---- is this right ----
  async right() {
    if (!by.get()) return who('Who is checking?', () => V.right()); top_('Is this right?'); const { waiting: W } = await ask('right'); let n = 0;
    const step = () => {
      const p = W[n]; if (!p) return show(h('h1', {}, W.length ? 'All done.' : 'Nothing is waiting.'), h('p', { class: 'soft' }, 'After an interview, what somebody seems to have said waits here until a person says yes.')); $('where').textContent = `${n + 1} of ${W.length}`;
      const x = p.x || {}, film = x.kind === 'film', m = x.m && h(film ? 'video' : 'audio', { src: M + 'm/' + x.m + (p.t0 != null ? '#t=' + Math.max(0, p.t0 - 1) : ''), controls: true, preload: 'metadata', playsinline: true, style: film ? 'max-height:44svh' : null }), one = p.one && ['date', 'place'].map(k => [k, h('input', { type: 'text', value: p.one[k] || '', 'aria-label': k })]);
      const send = yes => safely(async () => { await ask('answer', { id: p.id, yes, by: by.get(), ...(one ? Object.fromEntries(one.map(([k, i]) => [k, i.value.trim()])) : {}) }); n++; step(); });
      show(h('div', { class: 'gap' }, h('p', { class: 'soft' }, film ? '' : `${p.said_by} said${p.t0 != null ? ' at ' + clock(p.t0) : ''}:`), h('p', { class: 'said' }, film ? p.quote : `“${p.quote}”`), m, h('div', {}, h('h2', {}, 'So this would be written down:'), p.says.map(s => h('p', {}, s))), one && h('div', { class: 'row', style: 'max-width:640px;align-items:end' }, one.map(([k, i]) => h('label', { style: 'flex:1 1 200px' }, h('span', { class: 'soft' }, k === 'date' ? 'When' : 'Where'), i))),
        h('div', { class: 'row' }, h('button', { class: 'main', onclick: send(true) }, 'That is right'), h('button', { onclick: send(false) }, 'Not right'), h('button', { class: 'plain', onclick: () => { n++; step(); } }, 'Later'))));
    }; step();
  },

  // ---- who may look: one address, one person ----
  async lookers() {
    if (!by.get()) return who('Who keeps this archive?', () => V.lookers()); top_('Who may look'); const { lookers: L, born } = await ask('lookers'), P = S.people.filter(p => p.living !== 'no'), name = p => p.name + (born[p.id] ? ', born ' + born[p.id] : '');
    /** who is it? Buttons for the likely ones, a field for all, and two for those outside the tree. get(): what to send, or null */
    const pick = (likely, now) => {
      let v = now && now.who !== 'waits' ? now.person ? { person: now.person } : { is: now.who, says: now.says || '' } : null; const row = h('div', { class: 'row' }), more = h('div'), t = h('input', { type: 'text', list: 'tree', maxlength: 90, autocomplete: 'off', placeholder: 'Or type a name in the tree', 'aria-label': 'A name in the tree', oninput: () => { const l = P.filter(p => name(p) === t.value || p.name === t.value.trim()); v = l.length === 1 ? { person: l[0].id } : null; draw(); } });
      const draw = () => {
        const ids = [...new Set([...likely, ...(v && v.person ? [v.person] : [])])], b = (words, on, f) => h('button', { type: 'button', class: 'pick', 'aria-pressed': String(!!on), onclick: f }, words);
        put(row, ids.map(i => P.find(p => p.id === i)).filter(Boolean).map(p => b(name(p), v && v.person === p.id, () => { v = { person: p.id }; t.value = ''; draw(); })), ['not in the tree', 'guest'].map(k => b(k === 'guest' ? 'A guest' : 'Not in the tree', v && v.is === k, () => { v = { is: k, says: v && v.says || '' }; t.value = ''; draw(); more.querySelector('input').focus(); })));
        put(more, v && v.is && h('input', { type: 'text', maxlength: 80, value: v.says, placeholder: v.is === 'guest' ? 'Their name, if you like' : 'Their name', 'aria-label': 'Their name', oninput: e => { v.says = e.target.value; } }));
      };
      draw(); return { box: [row, t, more], likely(l) { likely = l; draw(); }, get: () => v, stop() { bad('Say who that is first.'); t.focus(); } };
    };
    const send = o => ask('looker', { by: by.get(), ...o }).then(() => V.lookers()), address = h('input', { type: 'text', inputmode: 'email', autocapitalize: 'none', autocomplete: 'off', spellcheck: 'false', maxlength: 254, placeholder: 'name@example.org', 'aria-label': 'Their email address' }), first = pick([]); let wait, turn = 0;
    address.oninput = () => { clearTimeout(wait); const n = ++turn; wait = setTimeout(async () => { const l = address.value.includes('@') ? (await ask('guess', { address: address.value }).catch(() => ({ likely: [] }))).likely : []; if (n === turn) first.likely(l); }, 250); };
    const line = x => {
      const e = h('div'), is = x.name || x.says || (x.who === 'guest' ? 'A guest' : x.address), shut = () => put(e, h('p', {}, h('b', {}, x.who === 'waits' ? 'Waits for your yes' : is), x.held ? ' (not shown to anybody now, so this address opens nothing)' : '', h('br'), h('span', { class: 'soft' }, x.address, x.who === 'person' || x.who === 'waits' ? '' : x.who === 'guest' ? x.says ? ', a guest' : '' : ', not in the tree', x.who === 'waits' && x.says ? '. They say: ' + x.says : '')), h('div', { class: 'row small' }, h('button', { onclick: open }, x.who === 'waits' ? 'Say who that is' : 'Change'), h('button', { onclick: off }, 'Take off'), x.who !== 'waits' && h('button', { onclick: safely(async q => { const b = q.currentTarget; await navigator.clipboard.writeText('index.html#/i/' + x.key); b.textContent = 'Copied'; }) }, 'Copy the end of their link')));
      const open = () => { const p = pick(x.likely || [], x); put(e, h('form', { class: 'gap', onsubmit: safely(async q => { q.preventDefault(); p.get() ? await send({ how: 'change', address: x.address, ...p.get() }) : p.stop(); }) }, h('p', {}, h('b', {}, x.address)), p.box, h('div', { class: 'row' }, h('button', { class: 'main' }, 'Keep this'), h('button', { type: 'button', class: 'plain', onclick: shut }, 'Leave it')))); };
      const off = () => { put(e, h('p', {}, h('b', {}, `Take ${x.address} off this list?`)), h('div', { class: 'row' }, h('button', { class: 'main', onclick: safely(() => send({ how: 'off', address: x.address })) }, 'Take off'), h('button', { class: 'plain', onclick: shut }, 'Leave it'))); e.querySelector('button').focus(); };
      shut(); return e;
    };
    show(h('div', { class: 'two' }, h('form', { class: 'gap', onsubmit: safely(async q => { q.preventDefault(); if (!address.value.trim()) return address.focus(); first.get() ? await send({ how: 'new', address: address.value, ...first.get() }) : first.stop(); }) }, h('h1', {}, 'Who may look'), address, h('datalist', { id: 'tree' }, P.map(p => h('option', { value: name(p) }))), first.box, h('button', { class: 'main' }, 'Add'),
        h('p', { class: 'soft' }, 'This list says who somebody is. The site itself opens by its own lock: put the address there too, then make the copy for the web host again.')),
      h('div', {}, h('h2', {}, L.length ? many(L.length, 'address').replace('addresss', 'addresses') : 'Nobody yet'), h('div', { class: 'lines' }, L.map(line)))));
  },

  // ---- held back: what nobody sees, by day, and the way to open it again ----
  async held() {
    if (!by.get()) return who('Who keeps this archive?', () => V.held()); top_('Hidden photos'); const head = h('p', { class: 'held-count' }), days = h('div'), rest = h('div'), ago = h('div'), at = new Map(); let D = await ask('held');
    const pic = (x, one) => {
      const words = h('span', { class: 'no-pic' }, x.gone ? 'The file is not here now' : { photo: 'Photo', film: 'Film', letter: 'Document', recording: 'Recording' }[x.kind]), to = `held/whole/${x.id}`;
      const twin = x.twin && 'Somebody else added the same file, and the family sees that one. Yours, with its name and words, stays private until you show it.'; const see = x.gone ? words : h('a', { href: to, target: '_blank', rel: 'noreferrer', 'aria-label': 'Open ' + x.name }, !x.pic ? words : h('img', { src: `held/small/${x.id}`, alt: '', loading: 'lazy', onerror: e => e.target.replaceWith(words) }));
      return h('li', {}, see, h('span', { class: 'name' }, x.name), twin && h('span', { class: 'soft' }, twin), (x.kind === 'film' || x.copy) && h('span', { class: 'soft' }, x.kind === 'film' ? 'Film' : 'A repaired copy. It opens with its original.'), one && !x.copy && h('button', { 'aria-label': 'Show only ' + x.name + ' to everyone', onclick: one }, 'Show only this one'));
    };
    /** one day, or the words. note: what was just released here */
    const draw = (key, e, title, says, l, each, all) => {
      const o = at.get(key), text = JSON.stringify([says, l, o.note]); if (o.was === text) return; o.was = text; const mine = l.filter(x => !x.copy);
      const send = ids => safely(async q => { q.currentTarget.disabled = true; try { o.note = await ask('held_release', { ids, by: by.get() }); } catch (e) { await fresh(); throw e; } await fresh(); const u = e.querySelector('.released button'); if (u) u.focus({ preventScroll: true }); if (e.getBoundingClientRect().top < 0) e.scrollIntoView(); });
      const back = safely(async q => { q.currentTarget.disabled = true; const n = o.note; try { await ask('held_undo', { change: n.change }); } finally { o.note = null; await fresh(); } const b = e.querySelector('button'); if (b) b.focus({ preventScroll: true }); });
      put(e, h('h2', {}, title), o.note && h('p', { class: 'released', role: 'status' }, 'Everyone can see: ', o.note.what, '. ', h('button', { onclick: back }, 'Undo')),
        l.length > 0 && [says && h('p', { class: 'soft' }, says, '.', l.some(x => !x.twin) && [' Who may see ', l.length === 1 ? 'it' : 'them', ': nobody.']), each(l, mine.length > 1 ? x => send([x.id]) : () => null), mine.length > 0 && h('button', { onclick: send(mine.map(x => x.id)) }, mine.length === 1 ? 'Show to everyone' : 'Show all ' + mine.length + ' to everyone')]);
    };
    const section = (key, box) => { if (!at.has(key)) at.set(key, { e: h('section', { class: 'day' }), note: null, box }); return at.get(key).e; };
    const thumbs = (l, one) => { const u = h('ul', { class: 'thumbs' }, l.slice(0, 24).map(x => pic(x, one(x)))); return [u, l.length > 24 && h('button', { class: 'plain', onclick: e => { e.target.remove(); u.append(...l.slice(24).map(x => pic(x, one(x)))); } }, 'Show all ' + l.length)]; };
    const lines = (l, one) => h('ul', { class: 'lines' }, l.map(x => h('li', {}, h('b', {}, x.name), h('br'), h('span', { class: 'soft' }, x.what), one(x) && h('div', { class: 'row small' }, h('button', { 'aria-label': 'Show only ' + x.name + ' to everyone', onclick: one(x) }, 'Show only this one')))));
    async function fresh(first) {
      if (!first) D = await ask('held'); const now = D.days.map(g => ({ ...g, id: g.key + ' ' + g.day })), ids = new Set(now.map(g => g.id));
      for (const [id, o] of at) if (o.g && !ids.has(id)) o.note ? now.push({ ...o.g, says: '', files: [] }) : (o.e.remove(), at.delete(id));      // the last one of a day went out: the day stays while its Undo does
      now.sort((a, b) => a.key < b.key ? 1 : a.key > b.key ? -1 : a.day < b.day ? -1 : 1);
      now.forEach((g, n) => { const e = section(g.id); at.get(g.id).g = g; if (days.children[n] !== e) days.insertBefore(e, days.children[n] || null); draw(g.id, e, g.day, g.says, g.files, thumbs); });
      const e = section('rest'), r = at.get('rest'); if (D.rest.length || r.note) { rest.append(e); draw('rest', e, 'Hidden words', '', D.rest, lines); } else e.remove();
      const noted = new Set([...at.values()].map(o => o.note && o.note.change)), l = D.lately.filter(c => !noted.has(c.change));
      put(head, D.count ? `${D.says[0].toUpperCase() + D.says.slice(1)}. Nobody sees ${D.count === 1 ? 'it' : 'them'} on the pages, and no new copy for a web host gets ${D.count === 1 ? 'it' : 'them'}.` : 'Nothing is hidden here. New photos can still wait for the person who added them, on their own page “New photos”.');
      put(ago, l.length > 0 && h('section', { class: 'day' }, h('h2', {}, 'Shown to everyone in the last days'), h('ul', { class: 'lines' }, l.map(c => h('li', {}, c.why.replace(' released ', ' showed '), h('div', { class: 'row small' }, h('button', { onclick: safely(async q => { q.currentTarget.disabled = true; try { await ask('held_undo', { change: c.change }); } finally { await fresh(); } }) }, 'Hide again')))))));
    }
    await fresh(true); show(h('div', { class: 'held' }, h('h1', {}, 'Hidden photos'), head, h('p', { class: 'soft narrow' }, 'This page is only on this computer. When you show something, everybody who opens your site can see it. If your site is already on the web, that copy doesn’t change until you make it again and upload it. So it can still have a photo that you hid later.'), days, rest, ago));
  },

  // ---- repair ----
  async repair(id) {
    if (!by.get()) return who('Who is asking for it?', () => V.repair(id)); top_('A repaired copy'); const x = (await ask('tell', { about: 'item', value: id })).pictures[0]; if (!x) return show(h('h1', {}, 'This picture is not here.'));
    const src = M + 'm/' + (x.m || x.s), on = { color: false, dust: false, edges: false, sharp: false }, T = S.tools; let turn = 0, trial = null, marks = null, painted = false;
    const line = (k, t, s, tool) => { const here = T[tool].here; return h('label', { class: 'line' + (here ? '' : ' off') }, h('input', { type: 'checkbox', disabled: !here, onchange: e => { on[k] = e.target.checked; if (k === 'scratches') brush(on[k]); } }), h('span', {}, t, h('small', {}, here ? s : `Not on this computer yet: the tool “${tool}”, ${T[tool].mb} MB. Ask your AI for it.`))); };
    const frame = h('div', { class: 'compare', style: '--r:' + (x.r || 1.33) + ';--at:100%' }, h('img', { src, alt: 'The original' })), say = h('p', { role: 'status', class: 'soft' }), go = h('button', { class: 'main' }, 'Make a copy to look at'), after = h('div', { class: 'row' });
    function brush(yes) { marks = null; painted = false; look(); if (!yes) return; marks = h('canvas', { width: 1024, height: Math.round(1024 / (x.r || 1.33)), style: 'opacity:.55' }); frame.append(marks); const c = marks.getContext('2d'); c.strokeStyle = '#ff3b30'; c.lineCap = c.lineJoin = 'round'; c.lineWidth = 16; say.textContent = 'Paint over the scratches and stains. Or leave it: then the program looks for thin ones by itself.'; }
    const at = e => { const r = frame.getBoundingClientRect(); return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height]; }; let down = false;
    frame.onpointerdown = e => { down = true; frame.setPointerCapture(e.pointerId); if (marks) { const c = marks.getContext('2d'), [a, b] = at(e); c.beginPath(); c.moveTo(a * marks.width, b * marks.height); } else move(e); }; frame.onpointerup = frame.onpointercancel = () => { down = false; };
    const move = e => { const [a, b] = at(e); if (marks) { const c = marks.getContext('2d'); c.lineTo(a * marks.width, b * marks.height); c.stroke(); painted = true; } else if (trial) frame.style.setProperty('--at', Math.max(0, Math.min(1, a)) * 100 + '%'); }; frame.onpointermove = e => { if (down) move(e); };
    function look() { frame.replaceChildren(h('img', { src, alt: 'The original' }), ...(trial ? [h('img', { class: 'new', src: `trial/${trial.trial}.jpg`, alt: 'The repaired copy' }), h('i', { class: 'cut' }), h('span', { class: 'l' }, 'As it is'), h('span', { class: 'r' }, 'Repaired')] : [])); frame.style.setProperty('--r', trial && !(on.edges || turn) || !trial ? x.r || 1.33 : trial.size[0] / trial.size[1]); if (trial) frame.style.setProperty('--at', on.edges || turn ? '0%' : '50%'); }
    const mask = () => { const c = h('canvas', { width: marks.width, height: marks.height }), g = c.getContext('2d'); g.drawImage(marks, 0, 0); g.globalCompositeOperation = 'source-in'; g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.globalCompositeOperation = 'destination-over'; g.fillStyle = '#000'; g.fillRect(0, 0, c.width, c.height); return c.toDataURL('image/png'); };
    go.onclick = safely(async () => {
      const steps = { ...on, ...(turn && { turn }), ...(on.scratches && painted && { mask: mask() }) }; if (!Object.values(steps).some(Boolean)) return bad('Choose at least one step.'); go.disabled = true; say.textContent = on.portraits || on.paint || on.scratches ? 'Working. This can take a minute or two.' : 'Working ...'; if (trial) ask('drop', { trial: trial.trial }); trial = null; put(after, );
      try { trial = await ask('repair', { item: id, steps }); marks = null; look(); if (frame.getBoundingClientRect().top < 0) frame.scrollIntoView({ block: 'center' }); say.textContent = trial.did.join(', ').replace(/^./, c => c.toUpperCase()) + '.' + (trial.faces ? ' These faces were drawn by a program. They may not look like the person.' : '') + (trial.color ? ' The colors are a guess.' : '');
        put(after, h('button', { class: 'main', onclick: safely(async () => { const r = await ask('keep', { trial: trial.trial, by: by.get() }); trial = null; await sleep(2500); location.href = '../index.html#/item/' + r.item; }) }, 'Keep it beside the original'), h('button', { onclick: () => { ask('drop', { trial: trial.trial }); trial = null; put(after, ); say.textContent = ''; look(); } }, 'Throw it away')); } catch (e) { say.textContent = ''; throw e; } finally { go.disabled = false; }
    });
    show(h('div', { class: 'two' }, h('div', { class: 'gap' }, frame, say, after), h('div', { class: 'gap steps' }, h('h1', { style: 'font-size:clamp(30px,3.2vw,46px)' }, 'A repaired copy'), h('p', { class: 'soft' }, 'The original stays as it is. The copy stands beside it and says what was done.'), h('div', {}, line('edges', 'Cut off the edge', 'The scanner’s border goes, and the print stands straight.', 'repair'), line('color', 'Faded color and light', 'Brings back what the years took.', 'repair'), line('dust', 'Dust and small scratches', 'Specks and thin lines, away from faces.', 'repair'), line('sharp', 'A little sharper', 'Gently.', 'repair'),
      line('scratches', 'Larger scratches and stains', 'You paint over them. What is filled in is invented.', 'scratches'), line('portraits', 'Clearer faces', 'A program draws them again. They may not look like the person.', 'portraits'), line('paint', 'Color for black and white', 'Every color is a guess.', 'color')), h('div', { class: 'row' }, h('button', { onclick: () => { turn = (turn + 90) % 360; frame.firstChild.style.rotate = turn + 'deg'; } }, 'Turn'), go))));
  },
};
/** the code for a phone or tablet in the house */
function phone(what) {
  const box = h('div', { class: 'gap' }), tell = what === 'tell'; let t = null; const stop = () => { clearInterval(t); t = null; };
  const shut = () => { put(box, h('h2', {}, tell ? 'On a tablet in the house' : 'From a phone'), h('p', { class: 'soft' }, tell ? 'Hand a tablet to somebody on the sofa. It shows these pictures and nothing else of the archive.' : 'A code on this screen lets one phone in your home network send pictures here.'), h('button', { onclick: open }, 'Show the code')); };
  const open = safely(async () => {
    const d = await ask('door_open', { what, about: 'new' }), said = h('p', { role: 'status' }), n = d.size;
    put(box, h('h2', {}, tell ? 'On a tablet in the house' : 'From a phone'), h('svg', { class: 'code', viewBox: `-3 -3 ${n + 6} ${n + 6}`, role: 'img', 'aria-label': 'The code for the phone', 'shape-rendering': 'crispEdges' }, h('path', { d: d.code })), h('p', {}, 'Point its camera at the code. It has to be in the same Wi-Fi.'), said, h('p', { class: 'soft' }, 'It works for one device, and only while this page is open. Use it in your own home network, not in a café: the way is not encrypted. Your computer may ask whether Python may accept connections; for this it must.'), h('p', { class: 'address soft' }, d.url), h('button', { onclick: () => { stop(); ask('door_close'); shut(); } }, 'Shut it'));
    stop(); let was = 0; t = setInterval(async () => { const a = await ask('door_alive').catch(() => ({})); if (!a.open) { stop(); shut(); return; } said.textContent = a.used ? `A device is here. ${a.count > 0 ? (tell ? many(a.count, 'recording') : many(a.count, 'file')) + ' so far.' : ''}` : ''; if (a.count !== was) was = a.count; }, 4000);
  });
  leave.push(() => { if (t) { stop(); ask('door_close').catch(() => 0); } }); shut(); return box;
}
addEventListener('pagehide', () => leave.forEach(f => f()));
async function go() {
  leave.forEach(f => f()); leave = []; bad(''); const [v, a, b] = location.hash.replace(/^#\/?/, '').split('/').map(decodeURIComponent);
  try { if (DOOR) { await ask('hello'); return DOOR === 'add' ? (top_(), V.add()) : V.tell('run'); } S = await ask('state'); document.title = S.title; await (Object.hasOwn(V, v || '') ? V[v || ''] : V[''])(a, b); scrollTo(0, 0); } catch (e) { top_(); show(h('h1', {}, 'This did not work.'), h('p', {}, e.message)); }
}
addEventListener('hashchange', go); go();
