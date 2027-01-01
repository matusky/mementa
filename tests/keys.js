// node keys.js <site.js> <way>      Runs the real site.js in a small stand-in for a browser, and presses the arrow keys on the page of a pet and on the pages of its pictures. test_pets.py starts it.
// node keys.js <site.js> search                              the same for the keys of the search
// node keys.js <site.js> find <site> <person or -> <words>...  what the search of a built site finds for this person, as JSON. test_search.py starts both.
// node keys.js <site.js> years                               the same for the years and the days
// node keys.js <site.js> pages <site> <person or -> <month-day of today or -> <page>...  what stands on these pages for this person, as JSON: { page: { title, words, links } }; * is every page of years and days that one can reach by pressing. test_years.py starts both.
'use strict'
const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm')

class Element {      // only what these pages use
  constructor(tag) { this.tag = tag; this.attrs = {}; this.kids = []; this.on = {}; this.style = { setProperty() { } }; this.dataset = {}; this.parentNode = null }
  setAttribute(k, v) { this.attrs[k] = String(v) }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null }
  get href() { return this.attrs.href } set href(v) { this.attrs.href = v }
  get hash() { return this.attrs.href || '' }
  get id() { return this.attrs.id || '' }
  get children() { return this.kids.filter(k => k instanceof Element) }
  get firstChild() { return this.kids[0] || null }
  get textContent() { return this.kids.map(k => k instanceof Element ? k.textContent : k).join('') }
  set textContent(t) { this.replaceChildren(...t ? [t] : []) }
  append(...l) { for (const k of l) if (k instanceof Element) { if (k.parentNode) k.parentNode.kids = k.parentNode.kids.filter(q => q !== k); k.parentNode = this; this.kids.push(k) } else this.kids.push(String(k)) }
  replaceChildren(...l) { for (const k of this.children) k.parentNode = null; this.kids = []; this.append(...l) }
  up() { return this.parentNode ? [this.parentNode, ...this.parentNode.up()] : [] }
  is(one) {      // a tag, classes, and [name] or [name^="start"]
    const [, tag, classes, more] = /^([a-z0-9]*)((?:\.[\w-]+)*)((?:\[[^\]]+\])*)$/.exec(one), mine = (this.attrs.class || '').split(' ')
    return (!tag || tag === this.tag) && classes.split('.').filter(Boolean).every(c => mine.includes(c)) && [...more.matchAll(/\[([\w-]+)(?:\^?="([^"]*)")?\]/g)].every(([, k, v]) => k in this.attrs && this.attrs[k].startsWith(v || ''))
  }
  matches(what) { return what.split(',').some(w => { const l = w.trim().split(/\s+/), last = l.pop(); return this.is(last) && l.every(q => this.up().some(e => e.is(q))) }) }
  closest(what) { return [this, ...this.up()].find(e => e.matches(what)) || null }
  querySelectorAll(what) { return this.children.flatMap(k => [...(k.matches(what) ? [k] : []), ...k.querySelectorAll(what)]) }
  querySelector(what) { return this.querySelectorAll(what)[0] || null }
  remove() { if (this.parentNode) this.parentNode.kids = this.parentNode.kids.filter(q => q !== this); this.parentNode = null }
  addEventListener(what, f) { (this.on[what] ||= []).push(f) }
  setPointerCapture() { }
  hasAttribute(k) { return k in this.attrs }
  removeAttribute(k) { delete this.attrs[k] }
  getBoundingClientRect() { return { top: 0, left: 0, width: 0, height: 0 } }
  scrollIntoView() { looked = this }
  scrollTo() { }
  get canFocus() { return !this.disabled && (this.matches('a[href],button,input,summary,video,audio') || 'tabindex' in this.attrs) }
  focus() { if (this.canFocus) focused = this }
}
let focused = null, looked = null, TODAY = null

const year = n => 1911 + 2 * n, what = n => n < 6 ? 'Drawing ' + (n + 1) : 'The film'
const FAMILY = {
  title: 'A test', people: {}, places: {}, stories: [], ask: [], asked: [], open: [],
  things: { rex: { name: 'Rex', kind: 'pet', what: 'a drawn dog', facts: [{ kind: 'birth', date: '1910', source: 'Rosa', by: 'Rosa' }] } },
  items: Object.fromEntries(Array.from({ length: 7 }, (_, n) => ['i' + (n + 1), { kind: n < 6 ? 'photo' : 'film', title: what(n), date: String(year(n)), s: n + '.jpg', m: n < 6 ? n + '.jpg' : n + '.mp4', r: 1.5, things: [{ id: 'rex' }] }])),
}

/** the page of the pet, on the third of its seven pictures, with nothing in focus */
async function open() { const p = await load(FAMILY, '#/thing/rex'); assert.equal(p.title(), 'Rex'); await p.set(3); return p }

/** any page of any family. site: the folder with see/<person>.js, me: who looks */
async function load(FAMILY, hash, site, me) {
  const body = new Element('body'), ids = {}, on = {}, turn = () => new Promise(done => setTimeout(done, 5))
  for (const [id, tag] of [['top', 'header'], ['bar', 'div'], ['strip', 'div'], ['main', 'main'], ['foot', 'footer']]) { ids[id] = new Element(tag); ids[id].attrs.id = id; body.append(ids[id]) }
  ids.main.attrs.tabindex = '-1'
  const tell = (what, e) => (on[what] || []).forEach(f => f(e))
  const past = [], to = v => { hash = v; setTimeout(() => tell('hashchange', {})) }
  const location = { get hash() { return hash }, set hash(v) { if (v !== hash) { past.push(hash); to(v) } }, replace(v) { if (v !== hash) to(v) } }
  // what a browser says has the focus: never something that is gone, or a button that is switched off
  const active = () => focused && focused.canFocus && focused.up().includes(body) ? focused : body
  const window = {
    FAMILY, location, scrollY: 0, innerHeight: 900, innerWidth: 1000, scrollTo() { }, setTimeout, requestAnimationFrame: f => setTimeout(f), clearInterval() { }, setInterval: () => 0, history: { replaceState() { }, pushState(_, __, v) { past.push(hash); hash = v }, back() { if (past.length) to(past.pop()) } },
    matchMedia: q => ({ matches: q.includes('reduced-motion') }), localStorage: { getItem: k => me && k.endsWith(' me') ? me : null, setItem() { }, removeItem() { } },
    IntersectionObserver: class { observe() { } disconnect() { } }, ResizeObserver: class { observe() { } },
    addEventListener: (what, f) => { (on[what] ||= []).push(f) },
    document: {
      body, head: new Element('head'), documentElement: new Element('html'), getElementById: id => ids[id] || body.querySelector(`[id="${id}"]`), get activeElement() { return active() },
      createElement: tag => new Element(tag), createElementNS: (_, tag) => new Element(tag), querySelector: w => body.querySelector(w), querySelectorAll: w => body.querySelectorAll(w),
    },
  }
  window.window = window
  if (TODAY) window.Date = class extends Date { constructor(...a) { a.length ? super(...a) : super(2032, TODAY.slice(0, 2) - 1, +TODAY.slice(3)) } }      // for the page it is this day, in a year that has a 29 February
  window.document.head.append = e => {      // a script of the site: it runs, or it is not there
    let there = true; try { vm.runInContext(fs.readFileSync(site + '/' + e.attrs.src, 'utf8'), window) } catch { there = false }
    setTimeout(there ? e.onload : e.onerror)
  }
  /** an event goes from its element up to the window; false when somebody stopped what the browser would do */
  const send = (what, target, more) => {
    let free = true; const e = { type: what, target, preventDefault() { free = false }, ...more }
    for (const q of [target, ...target.up()]) { e.currentTarget = q; (q.on[what] || []).forEach(f => f(e)) }
    tell(what, e); return free
  }
  Element.prototype.click = function () { if (send('click', this, {}) && this.tag === 'a') location.hash = this.href }
  const mouse = (what, target, x, buttons) => send(what, target, { pointerType: 'mouse', pointerId: 1, button: 0, buttons, clientX: x, clientY: 100 })
  const page = {
    main: ids.main, active,
    /** a press with the mouse, or a drag by so many pixels: the focus comes with the press, before the click */
    async press(target, by = 0) {
      assert.ok(target && !target.disabled, 'There is something to press')
      mouse('pointerdown', target, 500, 1); focused = [target, ...target.up()].find(e => e.canFocus) || null
      if (by) mouse('pointermove', target, 500 + by, 1)
      mouse('pointerup', target, 500 + by, 0)
      if (send('click', target, {}) && target.tag === 'a') location.hash = target.href
      await turn()
    },
    /** any key; false when the page kept it for itself */
    async tap(key) { const free = send('keydown', active(), { key }); await turn(); return free },
    async type(words) { const e = page.find('.ask-for input'); e.value = words; send('input', e, {}); await turn() },
    links: () => ids.main.querySelectorAll('a').map(a => a.href),
    go: async v => { location.hash = v; await turn() },
    back: async () => { window.history.back(); await turn() },
    said: () => page.main.querySelectorAll('p').find(e => e.attrs.role === 'status').textContent,
    async key(name) { send('keydown', active(), { key: 'Arrow' + name }); await turn() },
    button: name => { const l = ids.main.querySelectorAll('button').filter(b => b.attrs['aria-label'] === name); assert.equal(l.length, 1, `There is one button “${name}”`); return l[0] },
    find: what => { const e = ids.main.querySelector(what); assert.ok(e, 'There is ' + what); return e },
    at: () => +page.find('output').textContent.split(' ')[0],
    title: () => page.find('h1').textContent,
    async set(n) { const r = page.find('input'); r.value = String(n - 1); send('input', r, {}); focused = null; await turn(); assert.equal(page.at(), n) },
  }
  vm.runInNewContext(fs.readFileSync(process.argv[2], 'utf8'), window, { filename: 'site.js' })
  for (let n = 0; n < 200 && !ids.main.kids.length; n++) await turn()
  return page
}

const ways = {
  async pet() {
    const p = await open(), wrong = [], NEXT = 'Next picture', BEFORE = 'Previous picture'
    const go = async (what, before, name, want) => { await p.set(3); await before(); await p.key(name); if (p.at() !== want) wrong.push(`${what}: ${p.at()}, not ${want}`) }
    const times = async (n, name) => { while (n--) await p.press(p.button(name)) }
    await go('nothing pressed, right', () => { }, 'Right', 4)
    await go('nothing pressed, left', () => { }, 'Left', 2)
    await go('after the right arrow, right', () => times(1, NEXT), 'Right', 5)
    await go('after the right arrow, left', () => times(1, NEXT), 'Left', 3)
    await go('after the left arrow, right', () => times(1, BEFORE), 'Right', 3)
    await go('after a drag, right', () => p.press(p.find('.scene'), -160), 'Right', 5)
    await go('at the last one, left', () => times(4, NEXT), 'Left', 6)
    await go('at the last one, right', () => times(4, NEXT), 'Right', 7)
    await go('at the first one, right', () => times(2, BEFORE), 'Right', 2)
    await go('after “Details and sources”, right', () => p.press(p.find('summary')), 'Right', 4)
    await go('with the slider in focus only the browser moves it', () => p.find('input').focus(), 'Right', 3)
    assert.deepEqual(wrong, [], 'The arrow keys on the page of a pet')
  },
  async pictures() {
    const p = await open()
    await p.press(p.find('.scene')); assert.equal(p.title(), 'Drawing 3')
    await p.key('Right'); assert.equal(p.title(), 'Drawing 4')
    await p.press(p.button('Next')); assert.equal(p.title(), 'Drawing 5'); await p.key('Left'); assert.equal(p.title(), 'Drawing 4')
    p.button('Next').focus(); await p.key('Right'); assert.equal(p.title(), 'Drawing 5', 'With the arrow in focus')
    await p.key('Right'); await p.key('Right'); assert.equal(p.title(), 'The film')
    p.find('video').focus(); await p.key('Left'); assert.equal(p.title(), 'The film', 'The keys belong to the player while it has the focus')
    await p.press(p.button('Before')); assert.equal(p.title(), 'Drawing 6'); await p.key('Right'); assert.equal(p.title(), 'The film')
  },
  async search() {
    const p = await open(), input = () => p.find('.ask-for input'), at = () => p.active().getAttribute('href')
    assert.equal(await p.tap('/'), false); assert.equal(p.title(), 'Search'); assert.equal(p.active(), input(), 'One can type at once')
    assert.equal(await p.tap('/'), true, 'In the field "/" is a letter')
    await p.type('drawing'); assert.equal(p.said(), '6 found'); assert.equal(p.active(), input(), 'The field keeps the focus while the answers change')
    await p.tap('ArrowDown'); assert.equal(at(), '#/item/i1'); await p.tap('ArrowDown'); assert.equal(at(), '#/item/i2'); await p.tap('ArrowRight'); assert.equal(at(), '#/item/i3')
    for (let n = 0; n < 9; n++) await p.tap('ArrowDown')
    assert.equal(at(), '#/item/i6', 'At the last one it stays'); for (let n = 0; n < 6; n++) await p.tap('ArrowUp')
    assert.equal(p.active(), input(), 'Up from the first one is the field')
    await p.type('5 drawing'); await p.tap('Enter'); assert.equal(p.title(), 'Drawing 5', 'Enter opens the best one')
    await p.back(); assert.equal(p.title(), 'Search'); assert.equal(input().value, '5 drawing', 'Back from there the words are still there'); assert.equal(at(), '#/item/i5')
    await p.tap('Escape'); assert.equal(p.title(), 'Rex', 'Escape goes back to the page before'); assert.equal(p.active().attrs['aria-label'], 'Search', 'and the focus to the button')
    await p.tap('/'); assert.equal(input().value, '', 'A new search starts empty')
  },
  async years() {
    const day = (id, date, kind = 'photo') => [id, { kind, title: 'Drawing ' + id, date, s: id + '.jpg', m: id + '.jpg', r: 1 }]
    const p = await load({ ...FAMILY, things: {}, items: Object.fromEntries([day('a', '1911-03-04'), day('b', '1911-03-09'), day('c', '1935'), day('d', '1935-03-04')]) }, '#/years')
    assert.deepEqual(p.links().slice(1, 3), ['#/years/1911', '#/years/1935'])
    await p.press(p.main.querySelectorAll('button').find(b => b.textContent === '1930s')); assert.equal(looked.attrs.id, 't-1930s', 'A decade is one press away'); assert.equal(p.active(), looked)
    await p.press(p.find('a[href="#/years/1911"]')); assert.equal(p.title(), '1911'); await p.press(p.find('a[href="#/day/1911-03-04"]')); assert.equal(p.title(), '4 March 1911')
    await p.key('Right'); assert.equal(p.title(), '9 March 1911', 'The arrow keys go to the next day with something'); await p.key('Right'); assert.equal(p.title(), '4 March 1935'); await p.key('Right'); assert.equal(p.title(), '4 March 1935', 'At the last one it stays')
    await p.key('Left'); await p.key('Left'); assert.equal(p.title(), '4 March 1911')
    await p.press(p.main.querySelectorAll('a').find(a => a.textContent.startsWith('1935'))); assert.equal(p.title(), '4 March 1935', 'The same day in another year')
    for (let n = 0; n < 6; n++) await p.back()
    assert.equal(p.title(), '1911', 'Back goes the same way'); assert.equal(p.active().href, '#/day/1911-03-04', 'and to the day that was open')
    await p.back(); assert.equal(p.title(), 'Years'); assert.equal(p.active().href, '#/years/1911')
    await p.go('#/item/a'); await p.press(p.find('.about a[href="#/day/1911-03-04"]')); assert.equal(p.title(), '4 March 1911', 'The date of a picture opens its day')
  },
  async pages() {
    const [site, me, today, ...asked] = process.argv.slice(4), out = {}; if (today !== '-') TODAY = today
    const p = await load(JSON.parse(fs.readFileSync(site + '/data.js', 'utf8').slice('window.FAMILY='.length).trim().replace(/;$/, '')), '#/', site, me === '-' ? null : me), words = e => e.kids.map(k => k instanceof Element ? words(k) : k).join(' ').replace(/\s+/g, ' ').trim()
    if (asked[0] === '*') asked.splice(0, 1, '#/', '#/years', '#/day', '#/pictures')
    for (const page of asked) { await p.go(page); if (process.argv.includes('*')) asked.push(...new Set(p.links().filter(l => /^#\/(years|day)\//.test(l) && !asked.includes(l)))); out[page] = { title: p.title(), words: words(p.main), links: p.links(), names: p.main.querySelectorAll('a').map(a => a.attrs['aria-label']).filter(Boolean) } }
    console.log(JSON.stringify(out))
  },
  async find() {
    const [site, me, ...asked] = process.argv.slice(4), out = {}
    const p = await load(JSON.parse(fs.readFileSync(site + '/data.js', 'utf8').slice('window.FAMILY='.length).trim().replace(/;$/, '')), '#/', site, me === '-' ? null : me)
    await p.tap('/')
    for (const words of asked) {
      await p.type(words); out[words] = { said: p.said() }
      for (const s of p.main.querySelectorAll('section')) out[words][s.querySelector('h2').textContent] = s.querySelectorAll('a').map(a => a.attrs['aria-label'] || a.querySelector('b').textContent)
    }
    console.log(JSON.stringify(out))
  },
}
ways[process.argv[3]]().then(() => !['find', 'pages'].includes(process.argv[3]) && console.log('pressed: ' + process.argv[3]), e => { console.error(e); process.exitCode = 1 })
