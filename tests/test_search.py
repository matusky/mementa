"""The search: what it finds, what it forgives, what it never shows, and its keys. The family is the made-up one in example/two-sides; keys.js asks the real site.js."""
import contextlib, io, json, pathlib, shutil, subprocess, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_all import ROOT, command
from mementa import site, write
SITE_JS = ROOT / 'mementa/web/site.js'


def node(*a):
    r = subprocess.run([shutil.which('node'), str(ROOT / 'tests/keys.js'), str(SITE_JS), *a], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=60)
    if r.returncode: raise AssertionError(r.stderr)
    return r.stdout


@unittest.skipUnless(shutil.which('node'), 'NOT TESTED: the search. That needs node, and it is not on this computer.')
class Search(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(); cls.addClassCleanup(t.cleanup); a = t.name + '/archive'; cls.site = a + '/site'
        with contextlib.redirect_stdout(io.StringIO()):
            s = command.new(a, 'Two sides'); cls.addClassCleanup(s.db.close)
            for f in ('photos', 'letters'): shutil.copytree(ROOT / 'example/two-sides' / f, f'{a}/originals/{f}', dirs_exist_ok=True)
            command.add(s, a)
            for f in sorted((ROOT / 'example/two-sides/said').iterdir()): write.run(s, json.loads(f.read_text('utf-8')))
            cls.id = {r['name']: r['id'] for r in s.all('SELECT * FROM person')}; item = lambda title: s.one('SELECT id FROM item WHERE title=?', title)[0]
            write.run(s, {'said_by': 'Nora Bell', 'records': [
                {'do': 'name', 'person': 'Carol Marsh', 'name': 'Zoë Teller'}, {'do': 'pet', 'as': '@rex', 'name': 'Rufus', 'what': 'a brown dog'}, {'do': 'tag', 'item': item('The cabin'), 'thing': '@rex'},
                {'do': 'item', 'item': item('The blanket'), 'note': 'A zebra looks on.', 'place': 'Zanzibar'}, {'do': 'story', 'title': 'The xylophone', 'text': 'It was a walrus.', 'people': ['Nora Bell'], 'items': []}]})
            story = s.one("SELECT id FROM story WHERE title='The xylophone'")[0]
            write.run(s, {'said_by': 'Nora Bell', 'records': [{'do': 'hold', 'id': i} for i in (item('The blanket'), story, cls.id['Curtis Bell'])]})
            site.build(s.db, a, cls.site)

    def find(self, me, *words): return json.loads(node('find', self.site, self.id[me] if me else '-', *words))

    def test_what_is_held_is_never_found(self):
        words = ('zebra', 'zanzibar', 'xylophone', 'walrus', 'curtis', 'uncle curtis', 'curtsi', 'zebar')
        for me in (None, 'Nora Bell', 'Kate Lowell'):
            for w, got in self.find(me, *words).items():
                with self.subTest(me=me, words=w): self.assertEqual(list(got), ['said']); self.assertIn('Nothing found', got['said'])

    def test_who_is_not_on_your_side_is_never_found(self):
        got = self.find('Kate Lowell', 'miles', 'renee', 'marcus', 'samuel', 'lorraine', 'bell', 'chicago')
        for w in ('miles', 'renee', 'samuel', 'lorraine'): self.assertEqual(got[w], {'said': f'Nothing found for “{w}” in your family.'})      # also no count of what is hidden
        self.assertEqual(list(got['marcus']), ['said', 'Stories'])      # a story of her side has his name in its words, and she can read it there; he himself is not found
        self.assertEqual(got['bell']['People'], ['Nora', 'Theo']); self.assertNotIn('Places', got['chicago'])
        self.assertEqual(self.find(None, 'miles')['miles']['People'], ['Miles Bell'])

    def test_people_by_every_name(self):
        got = self.find('Kate Lowell', 'zoe', 'TELLER zoë', 'grandma', 'uncle dan', 'mom', 'mother')
        for w in ('zoe', 'TELLER zoë', 'grandma'): self.assertEqual(got[w]['People'][0], 'Grandma Carol', w)
        self.assertEqual(got['uncle dan']['People'], ['Uncle Dan']); self.assertEqual(got['mom']['People'], ['Mom']); self.assertEqual(got['mother']['People'][0], 'Mom')

    def test_places_years_things_and_stories(self):
        got = self.find(None, 'rainbow', '1974', '1970s', 'rufus', 'brown dog', 'red robe')
        self.assertEqual(got['rainbow']['Places'], ['Rainbow Beach']); self.assertEqual(got['1974']['Years'], ['1974']); self.assertEqual(got['1970s']['Years'][0], 'The 1970s')
        for w in ('rufus', 'brown dog'): self.assertEqual(got[w]['Things and pets'], ['Rufus'])
        self.assertEqual(got['rufus']['Pictures'], ['The cabin, 2015']); self.assertEqual(got['red robe']['Stories'][0], 'The red robe')

    def test_order_parts_and_one_wrong_letter(self):
        got = self.find(None, 'beach samuel', 'samuel at the beach', 'nbow bea', 'philadelpia', 'philadelhpia', 'philladelphia', 'philadelfhia', 'phxladelxia', '1874', 'qqqqq')
        for w in ('beach samuel', 'samuel at the beach'): self.assertIn('Samuel and Andre fishing, 2006', got[w]['Pictures'], w)
        self.assertEqual(got['nbow bea']['Places'], ['Rainbow Beach'])
        for w in ('philadelpia', 'philadelhpia', 'philladelphia', 'philadelfhia'): self.assertEqual(got[w]['Places'], ['Philadelphia'], w); self.assertIn('Written almost like that', got[w]['said'])
        for w in ('phxladelxia', '1874', 'qqqqq'): self.assertEqual(got[w], {'said': f'Nothing found for “{w}”.'})      # two wrong letters are too many, and a year is never another year

    def test_the_keys(self): self.assertEqual(node('search').strip(), 'pressed: search')


if __name__ == '__main__':
    unittest.main()
