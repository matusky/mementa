"""Which pet is this, and what else is worth a page. The family is the sample; the animals are drawings that this file makes, and what the program would have seen in them is written here. No Vision is used."""
import array, base64, contextlib, http.client, io, json, os, pathlib, shutil, struct, subprocess, sys, threading, unittest, zlib
from unittest import mock
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_all
from test_all import ROOT, command
from mementa import check, live, pets, questions, serve, site, tools, worth, write
from mementa.store import Stop
quiet = lambda: contextlib.redirect_stdout(io.StringIO())


def drawing(path, n, w=240, h=160):
    """a PNG: a meadow, and an animal of a body, a head, two ears and four legs. n moves it, so that no two files are the same"""
    x0, coat = 40 + 9 * n, (90 + 11 * n % 120, 60, 30)
    inside = lambda x, y: ((x - x0 - 45) / 45) ** 2 + ((y - 90) / 22) ** 2 < 1 or (x - x0 - 95) ** 2 + (y - 68) ** 2 < 18 ** 2 or 44 < y < 60 and abs(x - x0 - 95) in range(8, 15) or 100 < y < 136 and (x - x0) in (*range(12, 19), *range(28, 35), *range(58, 65), *range(74, 81))
    rows = b''.join(b'\0' + b''.join(bytes(coat if inside(x, y) else (120, 160, 90) if y > 120 else (190, 210, 230)) for x in range(w)) for y in range(h))
    part = lambda t, b: struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b))
    pathlib.Path(path).write_bytes(b'\x89PNG\r\n\x1a\n' + part(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + part(b'IDAT', zlib.compress(rows)) + part(b'IEND', b''))


numbers = lambda *v: base64.b64encode(array.array('f', v).tobytes()).decode()
REX, BELLA, CAT = numbers(1, 0, 0), numbers(0, 1, 0), numbers(0, 0, 1)
dog = lambda v, what='dog', box=(.2, .2, .4, .6), **k: dict(what=what, p=.9, box=list(box), v=v, **k)


class Drawn(test_all.Family):
    for _n in [n for n in dir(test_all.Family) if n.startswith('test_')]: locals()[_n] = None      # only its family, not its tests
    del _n

    def setUp(self):
        super().setUp(); d = self.a + '/originals/photos/drawn'; os.makedirs(d)
        env = mock.patch.dict(os.environ, MEMENTA_TOOLS=self.t + '/no-tools'); env.start(); self.addCleanup(env.stop)
        for n in range(6): drawing(f'{d}/{n}.png', n)
        with quiet(): command.add(self.s, self.a)
        self.i = [self.item(f'drawn/{n}.png') for n in range(6)]
        self.w({'do': 'item', 'items': self.i[:4], 'date': '1920-06-05'}, {'do': 'item', 'item': self.i[4], 'date': '1920-06-06'}, {'do': 'item', 'item': self.i[5], 'date': '1911'})
        with quiet(): command.build(self.s, self.a)
        self.work = live.Work(self.a, lambda *_: 0, say=lambda *_: 0); self.work.data = json.loads(pathlib.Path(self.a, 'site/data.js').read_text('utf-8')[len('window.FAMILY='):].rstrip().rstrip(';'))
        self.p = self.work.pets

    def w(self, *r, by='Ines'): return write.run(self.s, {'said_by': by, 'records': list(r)})
    def thing(self, name): return (self.s.one('SELECT id FROM thing WHERE name=?', name) or [None])[0]
    def tags(self, name): return {r[0] for r in self.s.all('SELECT x.item_id FROM item_thing x JOIN thing t ON t.id=x.thing_id WHERE t.name=?', name)}
    def do(self, name, **o):
        if name == 'answer':
            c = self.p.state(dict(me='name:Rosa', g=o['g']))['card']
            if c: o.update(version=c['version'], shown=[x['id'] for x in c['pics']])
        return getattr(self.p, name)(dict(o, me='name:Rosa'))
    def see(self, **animals):
        """what the program would have seen: {n of the drawing: [animals]}"""
        got = {self.i[int(k[1:])]: dict(animals=l, words={}) for k, l in animals.items()}; os.makedirs(pets.keep(self.s), exist_ok=True)
        pathlib.Path(pets.keep(self.s), 'found.json').write_text(json.dumps(got), 'utf-8'); return pets.ask(self.s, self.s.all('SELECT * FROM item ORDER BY path'), got)
    def one_day(self): return self.see(_0=[dog(REX)], _1=[dog(REX)], _2=[dog(BELLA)], _3=[dog(REX), dog(BELLA, box=(.6, .2, .3, .5))], _4=[dog(numbers(.9, 0, .4))], _5=[dog(CAT, 'cat')])


class Groups(unittest.TestCase):
    def test_alike_and_not_alike(self):
        a, b = pets.numbers(REX), pets.numbers(BELLA); self.assertEqual(sorted(map(sorted, pets.groups([(1, a), (2, a), (3, b), (4, a)]))), [[0, 1, 3], [2]])

    def test_two_in_one_picture_are_two(self):
        a = pets.numbers(REX); g = pets.groups([(1, a), (1, a), (2, a)]); self.assertEqual(len(g), 2); self.assertFalse(any({0, 1} <= set(x) for x in g))

    def test_not_measured_stays_alone(self): self.assertEqual(len(pets.groups([(1, None), (2, None), (3, pets.numbers(REX))])), 3); self.assertEqual(pets.groups([]), [])

    def test_two_hundred_pictures_of_five_pets(self):
        v = [pets.numbers(numbers(*(int(k == n) for k in range(5)))) for n in range(5)]
        groups = pets.groups([(i, v[i % 5]) for i in range(200)], [None] * 200)
        self.assertEqual(groups, [list(range(i, 200, 5)) for i in range(5)])

    def test_similarity_is_not_transitive(self):
        v = [pets.numbers(numbers(1, y)) for y in (-.5, 0, .5)]
        self.assertEqual(len(pets.groups(list(enumerate(v)))), 2)

    def test_a_film_keeps_its_best_moments(self):
        with test_all.tempfile.TemporaryDirectory() as t:
            l = [dict(dog(REX), t=n * 6.0, still=f'x-{n}.jpg', r=1.5) for n in range(10)]; l[7]['p'] = .1
            for a in l: pathlib.Path(t, a['still']).write_bytes(b'x')
            stay = pets.best_moments(l, t); self.assertEqual(len(stay), pets.BEST); self.assertEqual(sorted(os.listdir(t)), sorted(a['still'] for a in stay)); self.assertNotIn('x-7.jpg', os.listdir(t))


class Page(Drawn):
    def test_the_drawings_are_pictures(self): self.assertEqual(test_all.picture.shape(f'{self.a}/originals/photos/drawn/0.png'), (240, 160))

    def test_one_question_for_an_animal_and_a_day(self):
        self.assertEqual(self.one_day(), 4); c = self.do('state')['card']; self.assertEqual((len(c['pics']), c['date'], c['what']), (3, '1920-06-05', 'dog')); self.assertTrue(all(len(p['src']) == 5 for p in c['pics']))
        for _, x, y, w, h in (p['src'] for p in c['pics']): self.assertTrue(0 <= x and x + w <= 1.001 and 0 <= y and y + h <= 1.001)
        self.assertFalse(self.s.one("SELECT 1 FROM item_thing x JOIN animal_in a ON a.item_id=x.item_id"))      # looking names nobody

    def test_one_press_names_it_and_brings_the_next(self):
        self.one_day(); a = self.do('state'); b = self.do('answer', g=a['card']['id'], a='pet', pets=[self.thing('Scipio')]); self.assertNotEqual(b['card']['id'], a['card']['id']); self.assertEqual((a['left'], b['left'], b['back']), (4, 3, True))
        self.assertLessEqual({self.i[0], self.i[1], self.i[3]}, self.tags('Scipio')); self.assertEqual({r[0] for r in self.s.all('SELECT said_by FROM item_thing WHERE item_id=?', self.i[0])}, {'Rosa'})

    def test_the_likeliest_first(self):
        self.w({'do': 'pet', 'name': 'Aaa'}, {'do': 'pet', 'name': 'Rex'}); self.one_day(); c = self.do('state')['card']; self.do('answer', g=c['id'], a='pet', pets=[self.thing('Rex')])
        four = self.s.one('SELECT animal_id FROM animal_in WHERE item_id=?', self.i[4])[0]; n = self.do('state', g=four)['card']['names']; self.assertEqual((n[0]['name'], n[0]['why']), ('Rex', 'looks alike')); self.assertEqual({x['name'] for x in n}, {'Aaa', 'Rex', 'Scipio'})

    def test_not_born_yet_stands_last_and_is_there(self):
        self.w({'do': 'pet', 'as': '@l', 'name': 'Late'}, {'do': 'thing fact', 'thing': '@l', 'kind': 'birth', 'date': '1930'}); self.one_day(); n = self.do('state')['card']['names']; self.assertEqual((n[-1]['name'], n[-1]['why']), ('Late', 'born 1930'))

    def test_back_also_after_a_reload(self):
        self.one_day(); before = self.dump(); a = self.do('state')['card']['id']
        b = self.do('answer', g=a, a='not ours')['card']['id']; self.do('answer', g=b, a='pet', pets=['new:Rex'])
        self.work.pets = self.p = pets.Pets(self.work)
        r = self.do('back', last=self.do('state')['last'])
        self.assertEqual((r['card']['id'], r['card']['answer'], r['left']), (b, None, 3))
        self.assertIsNone(self.thing('Rex'))
        r = self.do('back', last=r['last'])
        self.assertEqual((r['card']['id'], r['back']), (a, False)); self.assertEqual(self.dump(), before)
        with self.assertRaises(Stop): self.do('back', last=r['last'])

    def test_back_restores_the_previous_answer_and_the_split(self):
        self.one_day(); before = self.dump(); c = self.do('state')['card']; leave = c['pics'][1]['id']
        self.do('answer', g=c['id'], a='pet', pets=['new:Rex'], leave=[leave])
        first = self.dump()
        r = self.do('answer', g=c['id'], a='no animal')
        self.assertIsNone(self.thing('Rex'))
        r = self.do('back', last=r['last']); self.assertEqual(self.dump(), first)
        self.assertEqual(r['card']['answer'], 'pet')
        self.do('back', last=r['last']); self.assertEqual(self.dump(), before)

    def test_two_tabs_cannot_overwrite_or_take_back_the_wrong_answer(self):
        self.one_day(); c = self.do('state')['card']
        old = dict(g=c['id'], version=c['version'], shown=[p['id'] for p in c['pics']], me='name:Rosa')
        r = self.p.answer(dict(old, a='not sure'))
        with self.assertRaises(Stop): self.p.answer(dict(old, me='name:Ines', a='pet', pets=['new:Max']))
        self.assertIsNone(self.thing('Max'))
        q = self.do('answer', g=r['card']['id'], a='no animal')
        with self.assertRaises(Stop): self.do('back', last=r['last'])
        self.assertEqual(len(self.do('done')['answers']), 2)
        self.do('back', last=q['last'])
        with self.assertRaises(Stop): self.do('back', last=q['last'])
        self.assertEqual(self.do('done')['answers'][0]['say'], 'not sure')

    def test_two_servers_save_one_answer(self):
        from concurrent.futures import ThreadPoolExecutor
        c = self.do('mark', items=self.i[:1])['card']; ready = threading.Barrier(2)
        def save(name):
            w = live.Work(self.a, lambda *_: 0); w.data = self.work.data
            ready.wait(timeout=10)
            try:
                w.pets.answer(dict(me='name:' + name, g=c['id'], version=c['version'], shown=[c['pics'][0]['id']], a='pet', pets=['new:' + name]))
                return name
            except Stop:
                return None
        with ThreadPoolExecutor(2) as pool:
            saved = list(filter(None, pool.map(save, ['Max', 'Bella'])))
        self.assertEqual(len(saved), 1)
        self.assertEqual(self.do('done')['answers'][0]['say'], saved[0])
        self.assertEqual(self.s.one("SELECT count(*) FROM thing WHERE name IN ('Max','Bella')")[0], 1)

    def test_back_on_an_import_leaves_the_other_records_alone(self):
        c = self.do('mark', items=self.i[:1])['card']
        self.w({'do': 'which pet', 'animal': c['id'], 'answer': 'not ours'}, {'do': 'tag', 'thing': 'The bat', 'item': self.i[2]})
        r = self.do('back', last=self.do('state')['last'])
        self.assertEqual(r['left'], 1); self.assertIn(self.i[2], self.tags('The bat'))

    def test_a_missing_picture_does_not_send_back_past_its_answer(self):
        c = self.do('mark', items=self.i[:2])['card']
        r = self.do('answer', g=c['id'], a='not ours')
        self.do('answer', g=r['card']['id'], a='pet', pets=['new:Rex'])
        with self.s.change('picture missing') as ch: ch.set('item', self.i[1], missing=1)
        state = self.do('state'); self.assertIsNone(state['card']); self.assertTrue(state['back'])
        self.do('back', last=state['last']); self.assertIsNone(self.thing('Rex'))
        self.assertEqual([a['id'] for a in self.do('done')['answers']], [c['id']])
        self.assertNotIn(self.i[1], json.dumps(self.do('look')))

    def test_a_group_changes_while_it_is_on_the_screen(self):
        self.one_day(); c = self.do('state')['card']
        self.w({'do': 'hold', 'id': self.i[0]})
        with self.assertRaises(Stop):
            self.p.answer(dict(g=c['id'], version=c['version'], shown=[p['id'] for p in c['pics']], a='no animal', me='name:Rosa'))
        self.assertFalse(self.do('done')['answers'])

    def test_a_guess_waits_for_a_yes_and_back_restores_it(self):
        self.see(_0=[dog(REX)]); self.w({'do': 'tag', 'item': self.i[0], 'thing': 'Scipio', 'sure': 'maybe'})
        before = self.dump(); c = self.do('state')['card']
        self.assertEqual(pets.waiting(self.s), 1)
        r = self.do('answer', g=c['id'], a='pet', pets=[self.thing('Scipio')])
        self.assertEqual(tuple(self.s.one('SELECT sure, said_by FROM item_thing WHERE item_id=?', self.i[0])), ('told', 'Rosa'))
        self.do('back', last=r['last']); self.assertEqual(self.dump(), before)

    def test_a_rename_and_a_hand_tag_survive_back(self):
        self.one_day(); c = self.do('state')['card']
        r = self.do('answer', g=c['id'], a='pet', pets=['new:Rex'])
        self.w({'do': 'rename', 'thing': 'Rex', 'name': 'Max'}, {'do': 'tag', 'item': self.i[0], 'thing': 'Max'})
        self.assertEqual(self.do('done')['answers'][0]['say'], 'Max')
        q = self.do('back', last=r['last']); self.assertEqual(self.tags('Max'), {self.i[0]})
        self.assertEqual(len(q['card']['pics']), 2)
        self.do('answer', g=c['id'], a='pet', pets=['new:rex'])
        self.assertIsNone(self.thing('rex')); self.assertEqual(self.tags('Max'), {self.i[0], self.i[1], self.i[3]})

    def test_removing_one_tag_reopens_only_that_picture(self):
        self.one_day(); c = self.do('state')['card']
        self.do('answer', g=c['id'], a='pet', pets=['new:Rex'])
        self.w({'do': 'wrong', 'id': self.s.one('SELECT id FROM item_thing WHERE item_id=?', self.i[0])[0]})
        self.assertEqual(self.tags('Rex'), {self.i[1], self.i[3]})
        self.assertEqual(self.do('state')['left'], 4)
        r = self.do('back', last=self.do('state')['last'])
        self.assertFalse(r['back']); self.assertFalse(self.tags('Rex'))

    def test_very_close_pictures_across_dates_and_undated(self):
        self.w({'do': 'item', 'item': self.i[5], 'date': ''})
        self.assertEqual(self.see(_0=[dog(REX)], _4=[dog(REX)], _5=[dog(REX)]), 1)
        r = self.do('state'); self.assertEqual(r['pictures'], 3); self.assertIsNone(r['card']['date'])
        self.assertEqual(len({p['date'] for p in r['card']['pics']}), 3)

    def test_another_answer_takes_the_first_one_back(self):
        self.one_day(); c = self.do('state')['card']['id']; self.do('answer', g=c, a='pet', pets=['new:Rxe']); self.assertTrue(self.thing('Rxe'))
        self.do('answer', g=c, a='pet', pets=['new:Rex']); self.assertIsNone(self.thing('Rxe')); self.assertEqual(self.tags('Rex'), {self.i[0], self.i[1], self.i[3]})
        self.do('answer', g=c, a='open'); self.assertIsNone(self.thing('Rex')); self.assertEqual(self.do('state')['card']['id'], c); self.assertIsNone(self.do('state')['card']['answer'])

    def test_a_pet_with_a_story_stays(self):
        self.one_day(); c = self.do('state')['card']['id']; self.do('answer', g=c, a='pet', pets=['new:Rex']); self.w({'do': 'thing fact', 'thing': 'Rex', 'kind': 'note', 'text': 'x'}); self.do('answer', g=c, a='not sure'); self.assertTrue(self.thing('Rex')); self.assertEqual(self.tags('Rex'), set())

    def test_what_a_person_tagged_by_hand_stays(self):
        self.one_day(); c = self.do('state')['card']['id']; self.w({'do': 'tag', 'item': self.i[0], 'thing': 'Scipio'}); self.do('answer', g=c, a='pet', pets=[self.thing('Scipio')])
        self.w({'do': 'tag', 'item': self.i[1], 'thing': 'Scipio'}); self.do('answer', g=c, a='open'); self.assertLessEqual({self.i[0], self.i[1]}, self.tags('Scipio')); self.assertNotIn(self.i[3], self.tags('Scipio'))

    def test_two_sights_of_one_picture_share_the_name(self):
        self.see(_0=[dog(REX), dog(BELLA)]); a = self.do('state')['card']['id']; b = self.do('answer', g=a, a='pet', pets=[self.thing('Scipio')])['card']['id']; self.do('answer', g=b, a='pet', pets=[self.thing('Scipio')])
        self.do('answer', g=a, a='open'); self.assertIn(self.i[0], self.tags('Scipio')); self.do('answer', g=b, a='open'); self.assertNotIn(self.i[0], self.tags('Scipio'))

    def test_more_than_one(self):
        self.one_day(); c = self.do('state')['card']; x, y, z = (p['id'] for p in c['pics']); s = self.thing('Scipio'); self.do('answer', g=c['id'], a='pet', each={x: [s, 'new:Bella'], y: ['new:bella'], z: []})
        of = lambda i: self.s.one('SELECT item_id FROM animal_in WHERE id=?', i)[0]; self.assertEqual(self.tags('Bella'), {of(x), of(y)}); self.assertIn(of(x), self.tags('Scipio')); self.assertNotIn(of(z), self.tags('Bella'))
        self.assertTrue(self.s.one('SELECT a.alone FROM animal a JOIN animal_in i ON i.animal_id=a.id WHERE i.id=? AND a.answer IS NULL', z)[0]); self.assertIsNone(self.s.one('SELECT box FROM item_thing WHERE item_id=? AND thing_id=?', of(x), s)[0]); self.assertTrue(self.s.one('SELECT box FROM item_thing WHERE item_id=?', of(y))[0])

    def test_wrong_answers(self):
        self.one_day(); c = self.do('state')['card']['id']; before = self.dump()
        for o in (dict(g='x', a='not ours'), dict(g=c, a='who'), dict(g=c, a='pet', pets=[]), dict(g=c, a='pet', pets=['new: ']), dict(g=c, a='pet', pets=[self.thing('The Flyer')]), dict(g=c, a='pet', pets=['nobody'])):
            with self.assertRaises(Stop): self.do('answer', **o)
        for o in (dict(pets='Scipio'), dict(each={'x': []}), dict(each=[1])):
            with self.assertRaises(ValueError): self.do('answer', g=c, a='pet', **o)
        with self.assertRaises(Stop): self.p.answer(dict(g=c, a='not sure'))      # nobody said who they are
        self.assertEqual(self.dump(), before)

    def test_a_long_name_is_refused_and_not_cut(self):
        self.one_day(); c = self.do('state')['card']; before = self.dump()
        for o in (dict(pets=['new:' + 'x' * 41]), dict(each={c['pics'][0]['id']: ['new:Rex', 'new:' + 'x' * 41]})):
            with self.assertRaisesRegex(Stop, 'at most 40 letters'): self.do('answer', g=c['id'], a='pet', **o)
        self.assertEqual(self.dump(), before); self.do('answer', g=c['id'], a='pet', pets=['new:  ' + 'x' * 40 + ' ']); self.assertTrue(self.thing('x' * 40))

    def test_undo_and_take_out(self):
        self.one_day(); before = self.dump(); c = self.do('state')['card']['id']; self.do('answer', g=c, a='pet', pets=['new:Rex']); self.s.undo(self.s.one('SELECT max(id) FROM change')[0]); self.assertEqual(self.dump(), before)
        self.do('answer', g=c, a='pet', pets=[self.thing('Scipio')])
        for i in (0, 1, 3): self.w({'do': 'wrong', 'id': self.s.one('SELECT id FROM item_thing WHERE item_id=?', self.i[i])[0]})
        self.assertIsNone(self.s.one('SELECT answer FROM animal WHERE id=?', c)[0])

    def test_two_records_of_one_pet(self):
        self.one_day(); c = self.do('state')['card']['id']; self.w({'do': 'tag', 'item': self.i[0], 'thing': 'Scipio'}); self.do('answer', g=c, a='pet', pets=['new:Skip']); self.w({'do': 'same thing', 'keep': 'Scipio', 'gone': 'Skip'}); self.assertLessEqual({self.i[0], self.i[1], self.i[3]}, self.tags('Scipio'))
        self.do('answer', g=c, a='open'); self.assertIn(self.i[0], self.tags('Scipio')); self.assertNotIn(self.i[1], self.tags('Scipio'))

    def test_looking_again_keeps_the_answers(self):
        self.one_day(); c = self.do('state')['card']['id']; self.do('answer', g=c, a='no animal'); self.assertEqual(self.one_day(), 3); self.assertEqual(self.s.one('SELECT answer FROM animal WHERE id=?', c)[0], 'no animal'); self.assertEqual(self.s.one('SELECT count(*) FROM animal_in')[0], 7)

    def test_forget(self):
        self.one_day(); c = self.do('state')['card']['id']; self.do('answer', g=c, a='pet', pets=[self.thing('Scipio')]); pets.forget(self.s); self.assertFalse(os.path.exists(pets.keep(self.s))); self.assertEqual(self.s.one('SELECT count(*) FROM animal')[0], 1); self.assertIn(self.i[0], self.tags('Scipio')); self.assertTrue(self.do('done')['answers'])

    def test_by_hand_without_the_program(self):
        r = self.do('state'); self.assertIsNone(r['card']); self.assertFalse(r['program']); l = self.do('look')['pictures']; self.assertIn(self.i[0], [p['id'] for p in l]); self.assertNotIn(self.item('1921-02 00740.jpg'), [p['id'] for p in l])      # Scipio is named there
        r = self.do('mark', items=[self.i[0], self.i[1]]); self.assertEqual((r['left'], r['card']['what'], len(r['card']['pics'])), (2, 'animal', 1)); self.do('answer', g=r['card']['id'], a='pet', pets=['new:Rex']); self.assertEqual(self.tags('Rex'), {self.i[0]}); self.assertNotIn(self.i[0], [p['id'] for p in self.do('look')['pictures']])
        self.work.animal(dict(item=self.i[2], by='Rosa')); self.assertEqual(self.do('state')['left'], 2)
        with self.assertRaises(Stop): self.do('mark', items=['x'])

    def test_a_name_by_hand_is_an_answer(self):
        self.see(_0=[dog(REX)]); self.w({'do': 'tag', 'item': self.i[0], 'thing': 'Scipio'}); self.assertEqual(pets.waiting(self.s), 0)

    def test_a_held_picture_is_not_shown(self):
        self.one_day(); self.w({'do': 'hold', 'id': self.i[0]}); c = self.do('state')['card']; self.assertNotIn(self.i[0], json.dumps(self.do('state'))); self.do('answer', g=c['id'], a='pet', pets=[self.thing('Scipio')]); self.assertNotIn(self.i[0], self.tags('Scipio'))

    def test_nothing_of_it_is_on_the_pages(self):
        self.one_day(); c = self.do('state')['card']['id']; self.do('answer', g=c, a='pet', pets=['new:Rex']); d = json.dumps(site.collect(self.s.db, 'family')[0]); self.assertNotIn(c, d); self.assertNotIn('Rex', json.dumps(site.collect(self.s.db, 'public')[0])); self.assertNotIn('Rex', {r[0] for r in self.s.all('SELECT name FROM person')})
        with quiet(): command.build(self.s, self.a)
        self.assertEqual(check.archive(self.a) + check.pages(self.a, self.a + '/site'), []); self.assertTrue(any(w.get('px') for x in site.build(self.s.db, self.a, self.a + '/site', say=lambda *_: 0)['items'].values() for w in x.get('things', [])))

    def test_a_question_for_the_ai(self): self.one_day(); self.assertTrue(any(a == 'pet' and t.startswith('4 times') for _, a, t, _ in questions.ask(self.s)))

    def test_through_the_door_of_the_server(self):
        self.one_day(); s = serve.Server(('127.0.0.1', 0), live.handler(self.work)); threading.Thread(target=s.serve_forever, daemon=True).start(); self.addCleanup(s.server_close); self.addCleanup(s.shutdown)
        def ask(method, path, body=None, **h):
            c = http.client.HTTPConnection('127.0.0.1', s.server_port, timeout=20); c.request(method, path, body, h); r = c.getresponse(); b = r.read(); c.close(); return r.status, b
        for p in ('', 'pets.js', 'pets.css'): self.assertEqual(ask('GET', '/live/pets/' + p)[0], 200, p)
        stills = pathlib.Path(pets.keep(self.s), 'stills'); stills.mkdir(); i = self.i[0]; [(stills / f'{x}-1.jpg').write_bytes(b'x') for x in (i, '0123456789')]; self.assertEqual(ask('GET', f'/live/pets/still/{i}-1.jpg'), (200, b'x')); self.assertEqual(ask('GET', '/live/pets/still/0123456789-1.jpg')[0], 404, 'of a film that the family does not see')
        for p in ('still/b.jpg', 'still/../found.json', 'found.json'): self.assertEqual(ask('GET', '/live/pets/' + p)[0], 404, p)
        key = {'X-Mementa': self.work.key, 'Origin': f'http://127.0.0.1:{s.server_port}', 'Content-Type': 'application/json'}; self.assertEqual(ask('POST', '/live/pets/state', b'{}')[0], 403); st, b = ask('POST', '/live/pets/state', b'{}', **key); self.assertEqual(st, 200); self.assertIsNone(json.loads(b)['me']); self.assertIn('people', json.loads(b))
        for bad in ('card', 'rank', 'known'): self.assertEqual(ask('POST', '/live/pets/' + bad, b'{}', **key)[0], 400, bad)
        self.assertEqual(ask('POST', '/live/pets/look', b'{"from": "x"}', **key)[0], 400)


class Buttons(unittest.TestCase):
    def test_the_buttons_for_choosing_pictures(self):
        """press.js runs the real pets.js with a small page of its own, and presses the buttons"""
        node = shutil.which('node')
        if not node: self.skipTest('NOT TESTED: the buttons of "Choose pictures with pets". That needs node, and it is not on this computer.')
        for way in ('stop', 'more', 'name', 'done'):
            with self.subTest(way):
                r = subprocess.run([node, str(ROOT / 'tests/press.js'), str(ROOT / 'mementa/live-pages/pets.js'), way], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=60)
                self.assertEqual((r.returncode, r.stdout.strip()), (0, 'pressed: ' + way), r.stderr)

    def test_the_arrow_keys(self):
        """keys.js runs the real site.js the same way: the keys go on after a click, a drag and "Details and sources", on a pet's page and on its photos and film"""
        node = shutil.which('node')
        if not node: self.skipTest('NOT TESTED: the arrow keys. That needs node, and it is not on this computer.')
        for way in ('pet', 'pictures'):
            with self.subTest(way):
                r = subprocess.run([node, str(ROOT / 'tests/keys.js'), str(ROOT / 'mementa/web/site.js'), way], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=60)
                self.assertEqual((r.returncode, r.stdout.strip()), (0, 'pressed: ' + way), r.stderr)


class Finding(Drawn):
    def test_another_system_leaves_it_out(self):
        said = []
        with mock.patch.object(pets.sys, 'platform', 'linux'): pets.find(self.s, said.append)
        self.assertEqual(said, [tools.NO_ANIMALS])
        with mock.patch.object(tools.sys, 'platform', 'linux'), self.assertRaises(Stop): tools.get('animals', 'Rosa', lambda *_: 0)

    def test_a_program_that_answers(self):
        """a small script in the place of Vision: it says a dog for every drawing"""
        f = pathlib.Path(self.t, 'seer'); f.write_text(f"#!{sys.executable}\nimport json, sys\nfor l in sys.stdin:\n    i, kind, path = l.rstrip('\\n').split('\\t')\n    print(json.dumps(dict(id=i, animals=[{dog(REX)!r}] if 'drawn' in path else [], words=dict(car=.9))))\n", 'utf-8'); f.chmod(0o700)
        with mock.patch.object(tools, 'ready', return_value=True), mock.patch.object(tools, 'note', return_value=dict(vision=str(f))):
            pets.find(self.s, lambda *_: 0); self.assertEqual(pets.waiting(self.s), 1); self.assertEqual(self.s.one('SELECT max(n) FROM (SELECT count(*) n FROM animal_in GROUP BY animal_id)')[0], 6)
            f.write_text(f'#!{sys.executable}\nraise SystemExit(1)\n', 'utf-8'); pets.find(self.s, lambda *_: 0)      # nothing is new, so it is not started
        self.assertEqual(pets.waiting(self.s), 1)

    def test_the_helper_asks_nobody(self):
        t = (ROOT / 'helpers/animals.swift').read_text('utf-8')
        for word in ('URLSession', 'http', 'Network', 'CoreML', 'MLModel'): self.assertNotIn(word, t)


class Worth(Drawn):
    def items(self): return self.work.data['items']
    def ideas(self): return {x['word']: x for x in worth.ideas(self.s, self.a, self.items())}
    def boats(self): self.w({'do': 'item', 'item': self.i[0], 'title': 'The old boat'}, {'do': 'item', 'item': self.i[1], 'note': 'Two boats.'}, {'do': 'story', 'title': 'A day out', 'text': 'We took the boat.', 'date': '1925', 'items': [self.i[2]]})

    def test_the_sample(self):
        x = self.ideas()['house']; self.assertGreaterEqual(x['n'], worth.LEAST); self.assertIn('Seven Hawthorn Street', [t['title'] for t in x['stories']]); self.assertFalse(self.s.one("SELECT 1 FROM thing WHERE name LIKE '%house%'"))

    def test_by_the_words(self):
        self.assertNotIn('boat', self.ideas()); self.boats(); x = self.ideas()['boat']; self.assertEqual((x['n'], x['years'], x['count']), (3, [1920, 1925], [2, 0, 1])); self.assertEqual({p['id']: p['on'] for p in x['pictures']}, {self.i[0]: False, self.i[1]: False, self.i[2]: False})

    def test_a_word_inside_a_word_does_not_count(self):
        for t in ('A steamboat', 'The carpet', 'Housekeeping'): self.assertFalse(any(r.search(t) for r in worth.WORDS.values()), t)
        self.assertTrue(worth.WORDS['boat'].search('summer_boat-3'))

    def test_by_the_program(self):
        os.makedirs(pets.keep(self.s)); pathlib.Path(pets.keep(self.s), 'found.json').write_text(json.dumps({i: dict(animals=[], words=dict(tractor=.9 if n < 3 else .3)) for n, i in enumerate(self.i)}), 'utf-8'); self.assertEqual(self.ideas()['tractor']['n'], 3)

    def test_a_page_with_one_press_and_back(self):
        self.boats(); before = self.dump(); x = self.ideas()['boat']; self.work.worth(dict(by='Rosa', word='boat', answer='page', name='The Lina', items=[self.i[0]], stories=[x['stories'][0]['id']]))
        t = site.collect(self.s.db, 'family')[0]; i = self.thing('The Lina'); self.assertEqual(self.tags('The Lina'), {self.i[0]}); self.assertEqual([s['title'] for s in t['stories'] if i in s['things']], ['A day out']); self.assertNotIn('boat', self.ideas()); self.assertEqual(self.s.one('SELECT said_by FROM thing WHERE id=?', i)[0], 'Rosa')
        answer = worth.answers(self.s)[0]['id']
        r = self.work.unworth(dict(word='boat', id=answer)); self.assertIn('boat', [x['word'] for x in r['ideas']]); self.assertEqual(self.dump(), before)

    def test_no_and_back(self):
        self.boats(); r = self.work.worth(dict(by='Rosa', word='boat', answer='no')); self.assertNotIn('boat', [x['word'] for x in r['ideas']]); self.assertEqual(r['said'][0]['answer'], 'no'); answer = r['said'][0]['id']; self.work.unworth(dict(word='boat', id=answer)); self.assertIn('boat', self.ideas())
        with self.assertRaises(Stop): self.work.unworth(dict(word='boat', id=answer))

    def test_a_page_with_more_on_it_stays(self):
        self.boats(); self.work.worth(dict(by='Rosa', word='boat', answer='page', name='The Lina')); self.w({'do': 'thing fact', 'thing': 'The Lina', 'kind': 'made', 'date': '1910'})
        answer = worth.answers(self.s)[0]['id']
        with self.assertRaisesRegex(Stop, 'stays'): self.work.unworth(dict(word='boat', id=answer))
        self.assertTrue(self.thing('The Lina'))

    def test_old_take_back_cannot_remove_a_new_page(self):
        self.boats(); old = self.work.worth(dict(word='boat', answer='no', by='Rosa'))['said'][0]
        self.work.unworth(old)
        new = self.work.worth(dict(word='boat', answer='page', by='Ines', name='June', items=self.i[:1]))['said'][0]
        with self.assertRaises(Stop): self.work.unworth(old)
        self.assertEqual(self.tags('June'), {self.i[0]})
        self.w({'do': 'hold', 'id': new['thing']})
        self.assertNotIn('June', json.dumps(worth.answers(self.s)))

    def test_no_thumbnail_and_no_double_count_for_a_film_or_story(self):
        self.boats(); items = dict(self.items()); items.pop(self.i[0])
        x = next(x for x in worth.ideas(self.s, self.a, items) if x['word'] == 'boat')
        self.assertEqual(x['n'], 3); self.assertEqual([p['id'] for p in x['papers']], [self.i[0]])
        self.assertFalse(any(p['on'] for p in x['pictures']))

    def test_an_import_cannot_be_undone_with_one_suggestion(self):
        self.w({'do': 'worth', 'word': 'boat', 'answer': 'no'}, {'do': 'pet', 'name': 'Rex'})
        with self.assertRaises(Stop): self.work.unworth(worth.answers(self.s)[0])
        self.assertTrue(self.thing('Rex'))

    def test_wrong_presses(self):
        self.boats(); before = self.dump()
        for o in (dict(answer='page', name=''), dict(answer='page', name='the flyer'), dict(answer='page', name='x', items=[self.i[5]]), dict(answer='page', name='x', stories=['x']), dict(answer='no', word='submarine'), dict(answer='no', by='')):
            with self.assertRaises(Stop): self.work.worth(dict(dict(by='Rosa', word='boat'), **o))
        self.assertEqual(self.dump(), before)

    def test_what_has_its_page_is_not_proposed(self):
        self.boats(); self.w({'do': 'thing', 'as': '@b', 'name': 'The Lina', 'what': 'a wooden boat'}, {'do': 'tag', 'items': self.i[:2], 'thing': '@b'}); self.assertNotIn('boat', self.ideas())

    def test_held_is_not_counted(self): self.boats(); self.w({'do': 'hold', 'id': self.i[0]}); self.assertNotIn('boat', self.ideas())


if __name__ == '__main__': unittest.main()
