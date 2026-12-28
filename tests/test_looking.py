"""Who is looking: closeness, sides, names, reasons, and what a copy for one side may hold. The family is the made-up one in example/two-sides."""
import contextlib, io, json, os, pathlib, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_all import ROOT, command
from mementa import check, looking, site, write
from mementa.store import Stop
quiet = lambda: contextlib.redirect_stdout(io.StringIO())


class Looking(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = tempfile.TemporaryDirectory(); cls.addClassCleanup(cls.t.cleanup); cls.a = cls.t.name + '/archive'
        import shutil
        with quiet():
            cls.s = command.new(cls.a, 'Two sides')
            for f in ('photos', 'letters'): shutil.copytree(ROOT / 'example/two-sides' / f, f'{cls.a}/originals/{f}', dirs_exist_ok=True)
            command.add(cls.s, cls.a)
            for f in sorted((ROOT / 'example/two-sides/said').iterdir()): write.run(cls.s, json.loads(f.read_text('utf-8')))
        cls.addClassCleanup(cls.s.db.close)

    def setUp(self):
        self.d = looking.settle(site.collect(self.s.db, 'family')[0]); self.id = {p['name']: i for i, p in self.d['people'].items()}; self.k, _ = site.eyes(self.s.db, self.d)
    def see(self, name): return looking.view(self.d, self.id[name], self.k)
    def of(self, name, x): return self.see(name)['people'][self.id[x]]
    def item(self, title): return next(i for i, x in self.d['items'].items() if x.get('title') == title)

    def test_one_man_has_many_names(self):
        self.assertEqual([self.of(n, 'Joe Marsh')[2] for n in ('Joe Marsh', 'Anna Marsh', 'Nora Bell', 'Ivy Adler', 'Cal Dorsey', 'June Dorsey', 'Miles Bell')], ['Joe', 'Dad', 'Grandpa Joe', 'Great-Grandpa Joe', 'Uncle Joe', 'Joe', 'Joe Marsh'])

    def test_the_order(self):
        s = self.see('Nora Bell'); n = [s['people'][i][0] for i in s['order']]; self.assertEqual(n, sorted(n)); self.assertEqual(s['order'][0], self.id['Nora Bell'])
        for x, near in (('Anna Marsh', 1), ('Renee Bell', 1), ('Theo Bell', 2), ('Miles Bell', 2), ('Ben Adler', 3), ('Ivy Adler', 3), ('Joe Marsh', 4), ('Dan Marsh', 5), ('Kate Lowell', 6), ('Walt Marsh', 7)): self.assertEqual(s['people'][self.id[x]][0], near, x)

    def test_a_child_of_both_sides_sees_both(self):
        self.assertFalse([1 for p in self.see('Nora Bell')['people'].values() if p[0] == looking.OTHER])

    def test_the_other_side(self):
        for me, no in (('Miles Bell', 'Joe Marsh'), ('Miles Bell', 'Anna Marsh'), ('Kate Lowell', 'Samuel Bell'), ('Joe Marsh', 'Etta Bell'), ('Anna Marsh', 'Renee Bell')): self.assertEqual(self.of(me, no)[0], looking.OTHER, (me, no))

    def test_a_marriage_that_ended(self):
        self.assertEqual(self.of('Anna Marsh', 'Marcus Bell')[0], 7); self.assertEqual(self.of('Anna Marsh', 'Marcus Bell')[3], "Nora's father")

    def test_the_side_has_a_parent(self):
        self.assertEqual(self.of('Nora Bell', 'Joe Marsh')[1], self.id['Anna Marsh']); self.assertEqual(self.of('Nora Bell', 'Samuel Bell')[1], self.id['Marcus Bell'])

    def test_why(self):
        i = self.item('Anna and her doll on the train')
        self.assertEqual([self.see(n)['items'][i][2] for n in ('Nora Bell', 'Joe Marsh', 'Anna Marsh', 'Theo Bell', 'Miles Bell')], ['Your mother is in it', 'Your daughter Anna is in it', 'You are in it', 'Your mother is in it', None])
        l = self.item('June to her mother'); self.assertEqual(self.see('Cal Dorsey')['items'][l][2], 'Your mother wrote it'); self.assertEqual(self.see('Joe Marsh')['places']['Bayou Sorrel'][2], 'Your sister June lived here')

    def test_nobody_named_is_on_no_side(self):
        self.assertEqual(self.see('Nora Bell')['items'][self.item('The cabin')], [0, looking.OTHER, None])

    def test_the_copy_for_one_side(self):
        me = self.id['Miles Bell']; out = self.t.name + '/for-miles'
        with quiet(): d = site.build(self.s.db, self.a, out, host=True, me=me)
        text = ' '.join(p.read_text('utf-8') for p in pathlib.Path(out).rglob('*.js') if p.name not in ('site.js', 'map.js'))
        for n in ('Joe Marsh', 'Kate Lowell', 'Arthur Teller', self.id['Joe Marsh'], self.id['Anna Marsh'], self.item('Six on the red couch')): self.assertNotIn(n, text)
        self.assertEqual({f.split('-')[0].split('.')[0] for f in os.listdir(out + '/m')}, set(d['items'])); self.assertEqual(sorted(os.listdir(out + '/see')), sorted(['me.js', me + '.js'])); self.assertEqual(check.pages(self.a, out), [])

    def test_links_only_for_those_with_a_yes(self):
        out = self.t.name + '/host'
        with quiet(): site.build(self.s.db, self.a, out, host=True)
        keys = {r['key']: r['yes_by'] for r in self.s.all('SELECT * FROM visitor')}; there = {f[2:-3] for f in os.listdir(out + '/see') if f.startswith('k-')}
        self.assertEqual(there, {k for k, y in keys.items() if y}); self.assertNotIn(next(iter(there)), pathlib.Path(out, 'data.js').read_text('utf-8')); self.assertNotIn('example.org', pathlib.Path(out, 'data.js').read_text('utf-8'))

    def test_a_public_copy_knows_no_visitors(self):
        out = self.t.name + '/public'
        with quiet(): site.build(self.s.db, self.a, out, 'public')
        self.assertFalse(os.path.exists(out + '/see'))

    def test_likely(self):
        self.assertEqual(looking.likely(self.d, 'theo.bell@example.org')[0], self.id['Theo Bell']); self.assertEqual(looking.likely(self.d, 'klowell@example.org')[0], self.id['Kate Lowell'])
        self.assertNotIn(self.id['Walt Marsh'], looking.likely(self.d, 'walt@example.org'))

    def test_two_fathers_and_one_picked(self):
        with self.assertRaises(ZeroDivisionError), self.s.change('try') as ch:      # everything in here is taken back
            w = write.Writer(self.s, ch, 'June Dorsey', 'June told it')
            w.do({'do': 'fact', 'person': 'Will Marsh', 'kind': 'parent', 'other': 'Beth Lowell'}); w.do({'do': 'fact', 'person': 'Will Marsh', 'kind': 'parent', 'other': 'Mike Marsh'})
            f = self.s.one("SELECT id FROM fact WHERE kind='parent' AND person_id=? AND other_id=?", self.id['Will Marsh'], self.id['Dan Marsh'])[0]; w.do({'do': 'pick', 'fact': f})
            d = looking.settle(site.collect(self.s.db, 'family')[0]); self.assertEqual(set(looking.kin(d).parents(self.id['Will Marsh'])), {self.id['Dan Marsh'], self.id['Beth Lowell']})
            1 / 0

    def test_a_guest_is_nobody_in_the_tree(self):
        with self.assertRaises(ZeroDivisionError), self.s.change('try') as ch:
            w = write.Writer(self.s, ch, 'Rosa', 'Rosa told it'); w.do({'do': 'visitor', 'address': 'Lin@Example.org ', 'is': 'guest', 'says': 'Lin'}); r = self.s.one("SELECT * FROM visitor WHERE address='lin@example.org'")
            self.assertEqual((r['who'], r['person_id'], r['yes_by'], r['says']), ('guest', None, 'Rosa', 'Lin'))
            
            with self.assertRaises(Stop): w.do({'do': 'visitor', 'address': 'lin@example.org', 'person': 'Theo Bell'})      # never without a word
            w.do({'do': 'visitor', 'address': 'lin@example.org', 'person': 'Theo Bell', 'change': True}); r = self.s.one("SELECT * FROM visitor WHERE address='lin@example.org'"); self.assertEqual((r['who'], r['person_id'], r['says']), ('person', self.id['Theo Bell'], None))
            w.do({'do': 'visitor', 'address': 'lin@example.org', 'off': True}); self.assertFalse(self.s.one("SELECT 1 FROM visitor WHERE address='lin@example.org'"))
            for bad in ('lin', 'a b@example.org', 'lin@example', '<x@example.org>', 'lin\0@example.org', 'l\u0130n@example.org', 'l\u0456n@example.org', '\u212aate@example.org', ['lin@example.org'], '.a@example.org', 'a.@example.org', 'a..b@example.org', 'b@-example.org', 'b@example-.org', 'b@example..org', 'a@1.2.3.4', 'a' * 65 + '@example.org', 'a@' + 'b' * 64 + '.example.org'):
                with self.assertRaises(Stop): w.do({'do': 'visitor', 'address': bad, 'is': 'guest'})
            for bad in ({'is': 'guest', 'says': ['a']}, {'is': 'guest', 'said_by': ['Rosa']}, {'is': 'guest', 'said_by': 'a' * 201}, {'is': 'not in the tree', 'says': 5}, {'is': 'guest', 'says': 'a' * 81}, {'off': 'no'}, {'off': 1}):
                with self.assertRaises(Stop): w.do({'do': 'visitor', 'address': 'new@example.org', **bad})
            w.do({'do': 'visitor', 'address': 'new@example.org', 'is': 'guest', 'says': 'Li\0n\u202e\u200b\u00ad Ho'}); self.assertEqual(self.s.one("SELECT says FROM visitor WHERE address='new@example.org'")[0], 'Li n  Ho')
            for good in ('a.b+c@mail.example.org', "o'neil@mail-two.example.org", 'a@example.org'): w.do({'do': 'visitor', 'address': good, 'is': 'guest'}); self.assertTrue(self.s.one('SELECT 1 FROM visitor WHERE address=?', good), good)
            w.do({'do': 'living', 'person': 'Theo Bell', 'value': 'no'})
            with self.assertRaises(Stop): w.do({'do': 'visitor', 'address': 'theo@example.org', 'person': 'Theo Bell'})      # who has died cannot look
            1 / 0

    def test_sure_needs_a_hint(self):
        self.assertEqual(looking.likely(self.d, 'theo.bell@example.org', sure=True)[0], self.id['Theo Bell']); self.assertEqual(looking.likely(self.d, 'xqz@example.org', sure=True), [])

    def test_the_keeper_says_yes(self):
        with self.assertRaises(Stop): command.visitor(self.s, 'x@example.org', 'Theo Bell', None)


if __name__ == '__main__':
    unittest.main()
