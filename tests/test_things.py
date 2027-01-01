"""Things and pets: records, pages, sides, the public copy, and "What's in this?"."""
import contextlib, io, json, pathlib, re, sqlite3, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_all
from test_all import ROOT, command
from mementa import check, live, looking, public, questions, site, write
from mementa.store import Stop, Store


class Things(test_all.Family):
    for _n in [n for n in dir(test_all.Family) if n.startswith('test_')]: locals()[_n] = None      # only its family, not its tests
    del _n

    def thing(self, name): return self.s.one('SELECT id FROM thing WHERE name=?', name)[0]
    def w(self, *r, by='Ines'): return write.run(self.s, {'said_by': by, 'records': list(r)})
    def d(self): return looking.settle(site.collect(self.s.db, 'family')[0])
    def boat(self, *more): self.w({'do': 'thing', 'as': '@b', 'name': 'The Lina', 'what': 'a boat'}, *more); return self.thing('The Lina')

    def test_the_sample(self):
        d = self.d(); T = {t['name']: t for t in d['things'].values()}
        self.assertEqual({n: t['kind'] for n, t in T.items()}, {'The Flyer': 'thing', 'The bat': 'thing', 'Scipio': 'pet'})
        self.assertEqual({d['people'][f['person']]['name'] for f in T['The Flyer']['facts'] if f.get('person')}, {'Orville Wright', 'Wilbur Wright'})
        self.assertEqual([w['id'] for w in d['items'][self.item('1921-02 00740.jpg')]['things']], [self.thing('Scipio')])
        self.assertTrue(all(f['source'] and f['by'] for t in T.values() for f in t['facts'])); self.assertNotIn('Scipio', {p['name'] for p in d['people'].values()})

    def test_a_pet_is_no_person(self):
        with self.assertRaises(Stop): self.w({'do': 'pet', 'as': '@r', 'name': 'Rex'}, {'do': 'fact', 'person': '@r', 'kind': 'birth', 'date': '1962'})
        with self.assertRaises(Stop): self.w({'do': 'in', 'item': 'photos/prints/1874 08396.jpg', 'person': 'Scipio'})
        self.assertFalse(self.s.one("SELECT 1 FROM thing WHERE name='Rex'"))
        with self.assertRaises(Stop): self.w({'do': 'pet', 'name': 'Scipio'})
        self.w({'do': 'pet', 'name': 'Scipio', 'another': True})
        with self.assertRaises(Stop): self.w({'do': 'tag', 'item': 'photos/prints/1874 08396.jpg', 'thing': 'Scipio'})      # two now

    def test_whose_needs_a_person(self):
        with self.assertRaises(Stop): self.w({'do': 'whose', 'thing': 'The Flyer'})
        with self.assertRaises(Stop): self.w({'do': 'thing fact', 'thing': 'The Flyer', 'kind': 'whose'})

    def test_tag_twice_is_one_and_back(self):
        t, i = self.thing('Scipio'), self.item('1874 08396.jpg'); n = lambda: self.s.one('SELECT count(*) FROM item_thing WHERE thing_id=?', t)[0]
        self.w({'do': 'tag', 'item': i, 'thing': 'Scipio', 'sure': 'maybe'}); self.w({'do': 'tag', 'item': i, 'thing': 'Scipio', 'sure': 'told'}); self.assertEqual(n(), 2)
        self.w({'do': 'wrong', 'id': self.s.one('SELECT id FROM item_thing WHERE item_id=? AND thing_id=?', i, t)[0]}); self.assertEqual(n(), 1)
        self.s.undo(self.s.one('SELECT max(id) FROM change')[0]); self.assertEqual(n(), 2)

    def test_same_thing(self):
        a = self.boat({'do': 'tag', 'item': 'photos/prints/1874 08396.jpg', 'thing': '@b'}, {'do': 'whose', 'thing': '@b', 'person': 'Lorin Wright'}); before = self.dump()
        self.w({'do': 'thing', 'as': '@c', 'name': 'Our boat'}, {'do': 'tag', 'item': 'photos/prints/1874 08396.jpg', 'thing': '@c'}, {'do': 'story', 'title': 'x', 'text': 'y', 'things': ['@c']}, {'do': 'same thing', 'keep': a, 'gone': '@c'})
        t = self.d()['things'][a]; self.assertEqual((t['also'], len(t['facts'])), (['Our boat'], 1)); self.assertEqual(self.s.one('SELECT count(*) FROM item_thing WHERE thing_id=?', a)[0], 1); self.assertEqual(self.s.one('SELECT count(*) FROM story_thing WHERE thing_id=?', a)[0], 1)
        with self.assertRaises(Stop): self.w({'do': 'same thing', 'keep': a, 'gone': 'Scipio'})
        self.s.undo(self.s.one('SELECT max(id) FROM change')[0]); self.assertEqual(self.dump(), before)

    def test_one_person_out_of_two_keeps_the_thing(self):
        self.w({'do': 'person', 'as': '@o', 'name': 'Orv'}, {'do': 'whose', 'thing': 'Scipio', 'person': '@o'}, {'do': 'same', 'keep': 'Orville Wright', 'gone': '@o'})
        self.assertEqual({r[0] for r in self.s.all("SELECT person_id FROM thing_fact WHERE thing_id=? AND kind='whose'", self.thing('Scipio'))}, {self.id('Orville Wright')})

    def test_a_story_goes_with_its_links(self):
        self.boat({'do': 'story', 'title': 'The storm', 'text': 'It rained.', 'things': ['@b']}); self.w({'do': 'wrong', 'id': self.s.one("SELECT id FROM story WHERE title='The storm'")[0]}); self.assertFalse(self.s.one('SELECT 1 FROM story_thing'))

    def test_held_is_nowhere(self):
        t = self.thing('Scipio'); self.w({'do': 'hold', 'id': t}); d, _ = site.collect(self.s.db, 'family'); self.assertNotIn(t, json.dumps(d))

    def test_no_owner_is_a_question(self):
        self.boat(); self.assertTrue(any(a == 'whose' and 'The Lina' in q for _, a, q, _ in questions.ask(self.s)))

    def test_whose_side(self):
        t = self.boat({'do': 'whose', 'thing': '@b', 'person': 'Lorin Wright'})
        d = self.d(); v = looking.view(d, self.id('Leontine Wright'), site.eyes(self.s.db, d)[0]); self.assertLess(v['things'][t][1], looking.OTHER); self.assertTrue(v['things'][t][2].endswith(' it'))
        self.assertIn(self.thing('Scipio'), looking.only(d, v)['things'])

    def test_a_guess_cannot_make_a_thing_yours(self):
        t = self.boat({'do': 'whose', 'thing': '@b', 'person': 'Lorin Wright', 'sure': 'maybe'},
                      {'do': 'tag', 'thing': '@b', 'item': 'photos/prints/1874 08396.jpg', 'sure': 'maybe'})
        d = self.d(); v = looking.view(d, self.id('Leontine Wright'), site.eyes(self.s.db, d)[0])
        self.assertEqual(v['things'][t][1], looking.OTHER)
        self.assertFalse(v['things'][t][2])
        self.assertEqual(d['things'][t]['facts'][0]['sure'], 'maybe')
        self.assertEqual(d['items'][self.item('1874 08396.jpg')]['things'][0]['sure'], 'maybe')
        self.assertNotIn(t, looking.only(d, v)['things'])

    def test_the_other_side_loses_the_thing(self):
        self.w({'do': 'person', 'as': '@z', 'name': 'Zeno Far'}, {'do': 'thing', 'as': '@c', 'name': 'The far car'}, {'do': 'whose', 'thing': '@c', 'person': '@z'}, {'do': 'tag', 'item': 'photos/prints/1874 08396.jpg', 'thing': '@c'}, {'do': 'whose', 'thing': 'Scipio', 'person': '@z'})
        d = self.d(); o = looking.only(d, looking.view(d, self.id('Leontine Wright'), site.eyes(self.s.db, d)[0])); self.assertNotIn(self.thing('The far car'), json.dumps(o)); self.assertNotIn(self.id('Zeno Far'), json.dumps(o)); self.assertIn(self.thing('Scipio'), o['things'])

    def test_public_needs_each_yes(self):
        t = self.thing('Scipio'); f = self.s.one("SELECT id FROM thing_fact WHERE thing_id=?", t)[0]
        self.assertFalse(site.collect(self.s.db, 'public')[0]['things']); public.answer(self.s, t, True, 'Ines'); self.assertEqual(site.collect(self.s.db, 'public')[0]['things'], {t: dict(kind='pet', name='Scipio', what='a St. Bernard', facts=[])})
        self.assertTrue(any('Orville' in x for x in public.answer(self.s, f, True, 'Ines'))); self.assertFalse(site.collect(self.s.db, 'public')[0]['things'][t]['facts']); self.assertFalse([b for b in check.archive(self.a) if 'thing' in b])
        with self.s.change('past the yes') as ch: ch.set('thing', self.thing('The bat'), sees='public')
        self.assertTrue([b for b in check.archive(self.a) if 'without a yes' in b])

    def test_find(self):
        o = io.StringIO()
        with contextlib.redirect_stdout(o): command.find(self.s, 'kitty hawk flyer')
        self.assertIn('The Flyer (thing', o.getvalue())

    def test_whats_in_this(self):
        w = live.Work(self.a, lambda *_: 0); w.data = self.d(); i = self.item('1874 08396.jpg'); tag = lambda **k: w.tag(dict(item=i, by='Rosa', **k))
        tag(what='pet', name='Rex'); tag(what='thing', name='the flyer'); tag(what='person', name='Milton Wright'); there = {x['name']: x for x in w.inside(dict(item=i))['there']}
        self.assertEqual({n: x['what'] for n, x in there.items() if n != 'Orville Wright'}, {'Rex': 'pet', 'The Flyer': 'thing', 'Milton Wright': 'person'}); self.assertEqual(self.s.one("SELECT said_by FROM thing WHERE name='Rex'")[0], 'Rosa')
        tag(out=there['Rex']['id']); self.assertNotIn('Rex', [x['name'] for x in w.inside(dict(item=i))['there']]); self.assertTrue(self.s.one("SELECT 1 FROM thing WHERE name='Rex'"))
        for bad in (dict(what='tree', name='x'), dict(what='pet'), dict(out='nothing'), dict(out=self.s.one('SELECT id FROM item_person WHERE item_id<>?', i)[0])):
            with self.assertRaises(Stop): tag(**bad)
        with self.assertRaises(Stop): w.tag(dict(item=i, what='pet', name='Rex'))

    def test_an_archive_of_version_three_opens(self):
        with tempfile.TemporaryDirectory() as t:
            db = sqlite3.connect(t + '/archive.sqlite')
            for n in ('', '-2', '-3'): db.executescript((ROOT / f'mementa/schema{n}.sql').read_text('utf-8'))
            db.execute('PRAGMA user_version=3'); db.commit(); db.close(); s = Store(t + '/archive.sqlite'); self.assertEqual((s.one('PRAGMA user_version')[0], s.one('SELECT count(*) FROM thing')[0]), (7, 0)); s.db.close()

    def test_an_archive_of_version_four_keeps_every_row(self):
        """the sample in an archive as version 4 made it, with its guards"""
        f = self.t + '/four.sqlite'; db = sqlite3.connect(f); self.addCleanup(db.close); tables = "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        for n in ('', '-2', '-3', '-4'): db.executescript((ROOT / f'mementa/schema{n}.sql').read_text('utf-8'))
        old = [r[0] for r in db.execute(tables)]; db.execute('ATTACH ? AS sample', (self.a + '/archive.sqlite',))
        for t in old: db.execute(f'INSERT INTO main.{t} SELECT * FROM sample.{t}')
        for r in self.s.all("SELECT tbl_name, sql FROM sqlite_master WHERE type='trigger'"):
            if r['tbl_name'] in old: db.execute(r['sql'])
        db.execute('PRAGMA main.user_version=4'); db.commit()
        rows = {t: db.execute(f'SELECT * FROM main.{t}').fetchall() for t in old}; db.close()
        for t in ('change_row', 'person', 'item', 'story', 'thing', 'thing_fact', 'item_thing'): self.assertTrue(rows[t], t)
        s = Store(f); self.addCleanup(s.db.close); self.assertEqual(s.one('PRAGMA user_version')[0], 7)
        for t in old: self.assertEqual([tuple(r) for r in s.all(f'SELECT * FROM {t}')], rows[t], t)
        new = set(re.findall(r'CREATE TABLE (\w+)', (ROOT / 'mementa/schema-5.sql').read_text('utf-8'))); self.assertEqual({r[0] for r in s.all(tables)}, {*old, *new, 'account', 'added', 'not_them', 'waits', 'waits_person'}); self.assertEqual(new, {'animal', 'animal_in', 'animal_pet', 'worth'})
        for t in new: self.assertEqual(s.one(f'SELECT count(*) FROM {t}')[0], 0, t)
        self.assertEqual([tuple(r) for r in s.all('PRAGMA integrity_check')], [('ok',)]); self.assertEqual(s.all('PRAGMA foreign_key_check'), [])


if __name__ == '__main__': unittest.main()
