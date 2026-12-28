// node press.js <pets.js> <way>      Runs the real pets.js in a small stand-in for a browser, and presses the buttons of "Choose pictures with pets". test_pets.py starts it.
'use strict'
const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm')

class Element {      // only what pets.js uses
  constructor(tag) { this.tag = tag; this.at = {}; this.kids = []; this.style = {} }
  setAttribute(k, v) { this.at[k] = String(v) }      // also onclick: the rules of the page (serve.RULES) run no handler that is an attribute
  append(...l) { this.kids.push(...l.map(k => k instanceof Element ? k : String(k))) }
  replaceChildren(...l) { this.kids = []; this.append(...l) }
  get textContent() { return this.kids.map(k => k instanceof Element ? k.textContent : k).join('') }
  set textContent(t) { this.kids = t ? [String(t)] : [] }
  all(tag) { return this.kids.filter(k => k instanceof Element).flatMap(k => [...(!tag || k.tag === tag ? [k] : []), ...k.all(tag)]) }
  scrollIntoView() { }
}

/** the page, and a Mementa behind it that holds n pictures and shows three at once */
async function open(n) {
  const main = new Element('main'), asked = [], marked = new Set(), files = Array.from({ length: n }, (_, i) => 'p' + (i + 1))
  const state = () => ({
    me: 'Rosa', left: marked.size, pictures: marked.size, back: false, marked: marked.size > 0, program: false, can: false,
    card: marked.size ? { id: 'q', version: 1, what: 'animal', date: null, film: null, answer: null, pics: [{ id: 's', src: 's.jpg', date: null }], each: { s: [] }, names: [] } : null,
  })
  const says = {
    state, done: () => ({ answers: [], pets: [] }), mark: o => { o.items.forEach(i => marked.add(i)); return state() },
    look: o => { const l = files.filter(i => !marked.has(i)); return { pictures: l.slice(o.from, o.from + 3).map(i => ({ id: i, src: i + '.jpg', title: i, date: null })), left: Math.max(0, l.length - o.from - 3) } },
  }
  const page = {
    main, asked,
    sent: () => asked.filter(([what]) => what === 'mark').map(([, o]) => o.items),
    from: () => asked.filter(([what]) => what === 'look').map(([, o]) => o.from),
    title: () => main.all('h1').map(e => e.textContent).join(),
    shown: () => main.all('img').map(e => e.at.alt),
    async calm() {      // every answer is there at once, so one turn is enough
      await new Promise(done => setImmediate(done))
      assert.equal(main.all().filter(e => e.at.id === 'wrong').map(e => e.textContent).join(), '', 'The page says that something is wrong')
      assert.equal(main.inert, false, 'The page is still locked')
    },
    async press(what, times = 1) {      // the words of a button, or the name of the picture in it
      const l = main.all('button').filter(b => b.textContent === what || b.all('img').some(i => i.at.alt === what))
      assert.equal(l.length, 1, `There is one button “${what}”`); assert.equal(typeof l[0].onclick, 'function', `The button “${what}” does nothing`)
      for (let i = 0; i < times; i++) l[0].onclick({ currentTarget: l[0], preventDefault() { } })
      await page.calm(); return l[0]
    },
  }
  const window = {
    document: { getElementById: id => id === 'main' ? main : main.all().find(e => e.at.id === id) || null, querySelector: () => ({ content: 'key' }), createElement: tag => new Element(tag) },
    fetch: async (what, { body }) => { const o = JSON.parse(body); asked.push([what, o]); const a = says[what](o); return { ok: true, status: 200, json: async () => a } },
    localStorage: { getItem: () => null, setItem() { } }, location: {}, scrollY: 0, scrollTo() { }, setTimeout, Image: class { },
  }
  vm.runInNewContext(fs.readFileSync(process.argv[2], 'utf8'), window, { filename: 'pets.js' }); await page.calm()
  await page.press('Choose pictures with pets')
  assert.equal(page.title(), 'Which pictures show a pet?'); assert.deepEqual(page.sent(), [], 'Nothing is sent before a press'); assert.deepEqual(page.from(), [0])
  return page
}

const ways = {
  async stop() {
    const p = await open(8)
    for (const i of ['p1', 'p2']) assert.equal((await p.press(i)).at['aria-pressed'], 'true')
    assert.deepEqual(p.sent(), [], 'Choosing alone sends nothing')
    await p.press('Save and stop', 2)      // a double click is one press
    assert.deepEqual(p.sent(), [['p1', 'p2']]); assert.equal(p.title(), '2 questions left'); assert.deepEqual(p.from(), [0])
  },
  async more() {
    const p = await open(8)
    await p.press('Show more'); assert.deepEqual(p.sent(), []); assert.deepEqual(p.shown(), ['p4', 'p5', 'p6'])
    await p.press('p4'); await p.press('Save and show more')      // p4 has left the list, so the next ones start one earlier
    assert.deepEqual(p.sent(), [['p4']]); assert.deepEqual(p.from(), [0, 3, 5]); assert.deepEqual(p.shown(), ['p7', 'p8'])
    await p.press('Done'); assert.deepEqual(p.sent(), [['p4']]); assert.equal(p.title(), 'Which pet is this?')
  },
  async name() {
    const p = await open(2)
    await p.press('p2'); await p.press('Name the pets'); assert.deepEqual(p.sent(), [['p2']]); assert.equal(p.title(), 'Which pet is this?')
  },
  async done() {
    const p = await open(2)
    await p.press('Done'); assert.deepEqual(p.sent(), []); assert.equal(p.asked.filter(([what]) => what === 'state').length, 2); assert.equal(p.title(), 'No pictures to name right now.')
  },
}
ways[process.argv[3]]().then(() => console.log('pressed: ' + process.argv[3]), e => { console.error(e); process.exitCode = 1 })
