"""Years and days: where each date stands, the same day in other years, today's line on the front, and that nobody learns of a year or a day that is not for them. The family is the made-up one in example/two-sides; keys.js asks the real site.js."""
import contextlib, io, json, pathlib, re, shutil, sys, tempfile, unittest, unittest.mock
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_all import ROOT, command
from test_search import node as js
from mementa import looking, site, write
SITE_JS = ROOT / 'mementa/web/site.js'


def pages(folder, me, *asked, today='-'): return json.loads(js('pages', str(folder), me or '-', today, *asked))
def keys(got, what): return {l.split('/')[-1] for p in got.values() for l in p['links'] if l.startswith(f'#/{what}/')}


@unittest.skipUnless(shutil.which('node'), 'NOT TESTED: years and days. That needs node, and it is not on this computer.')
class Years(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(); cls.addClassCleanup(t.cleanup); cls.t = t.name; a = t.name + '/archive'; cls.site = a + '/site'
        with contextlib.redirect_stdout(io.StringIO()):
            s = command.new(a, 'Two sides'); cls.addClassCleanup(s.db.close)
            for f in ('photos', 'letters'): shutil.copytree(ROOT / 'example/two-sides' / f, f'{a}/originals/{f}', dirs_exist_ok=True)
            command.add(s, a)
            for f in sorted((ROOT / 'example/two-sides/said').iterdir()): write.run(s, json.loads(f.read_text('utf-8')))
            item = lambda title: s.one('SELECT id FROM item WHERE title=?', title)[0]
            told = lambda text, date, *people: {'do': 'story', 'title': text, 'text': text + '.', 'date': date, 'people': list(people), 'items': []}
            write.run(s, {'said_by': 'Nora Bell', 'records': [
                {'do': 'item', 'item': item('Pete fishing'), 'date': '1931 to 1938'}, {'do': 'item', 'item': item('Theo'), 'date': 'about 2003-05-06'},
                {'do': 'item', 'item': item('The blanket'), 'date': '1803-03-09', 'title': 'A zebra'}, told('The walrus', '1805-07-08', 'Nora Bell'), told('The xylophone', '1974-04-15', 'Nora Bell'),
                told('A cold one', 'winter 1955'), told('Long ago', 'the 1850s'), told('Nobody knows when', None), told('Before the war', 'before 1940'), told('An odd day', '1957-02-30'), told('Two years', '1959/1961'),
                {'do': 'person', 'name': 'Quentin Bell', 'living': 'no'}, {'do': 'fact', 'person': 'Quentin Bell', 'kind': 'birth', 'date': '1807-05-06'},
                {'do': 'pet', 'as': '@rex', 'name': 'Rufus', 'what': 'a brown dog'}, {'do': 'thing fact', 'thing': '@rex', 'kind': 'birth', 'date': '1951-02-03'}]})
            cls.id = {r['name']: r['id'] for r in s.all('SELECT * FROM person')}; story = lambda t: s.one('SELECT id FROM story WHERE title=?', t)[0]
            cls.held = {item('A zebra'): 'A zebra', story('The walrus'): 'The walrus', story('The xylophone'): 'The xylophone', cls.id['Quentin Bell']: 'Quentin'}
            write.run(s, {'said_by': 'Nora Bell', 'records': [{'do': 'hold', 'id': i} for i in cls.held]})
            site.build(s.db, a, cls.site); site.build(s.db, a, t.name + '/public', 'public')
            cls.data = looking.settle(site.collect(s.db, 'family')[0]); cls.kin = site.eyes(s.db, cls.data)[0]

    def at(self, page, me=None, **k): return pages(self.site, me and self.id[me], page, **k)[page]

    def test_where_each_date_stands(self):
        got = pages(self.site, None, '*'); w = lambda k: got['#/years/' + k]['words']
        self.assertIn('4 July', got['#/day/1973-07-04']['title']); self.assertIn('The block party', ' '.join(got['#/day/1973-07-04']['names']))
        self.assertIn('Spring', w('1968')); self.assertIn('June goes down the river', w('1968')); self.assertLess(w('1968').index('Spring'), w('1968').index('November'))
        self.assertIn('Winter A cold one', w('1955')); self.assertIn('Long ago', w('1850s')); self.assertIn('Nobody knows when', w('none')); self.assertIn('Before the war', w('1930s')); self.assertIn('An odd day', w('1957')); self.assertIn('Two years', w('1950s'))
        self.assertIn('1931 to 1938', w('1930s')); self.assertIn('Rufus was born', got['#/day/1951-02-03']['words']); self.assertIn('Joe Marsh and Carol Marsh married', got['#/day/1961-06-10']['words'].replace('Carol Marsh and Joe Marsh', 'Joe Marsh and Carol Marsh'))
        self.assertEqual(got['#/day/1961-06-10']['words'].count('married'), 1)      # one wedding, though both have it on record
        for k in ('1957-02-30', '2003-05-06', '1955-12-01'): self.assertNotIn(k, keys(got, 'day'))      # what is not known to the day never stands on one
        self.assertIn('about', w('2003')); self.assertIn('about 1931', got['#/years']['words']); self.assertNotIn('1910-', ' '.join(keys(got, 'day')))

    def test_the_same_day_and_today(self):
        got = self.at('#/day/2008-01-03'); self.assertIn('3 January in other years', got['words']); self.assertIn('#/day/1916-01-03', got['links'])
        front = self.at('#/', today='01-03'); self.assertIn('On this day in 1916: Ida Marsh was born', front['words']); self.assertIn('#/day/01-03', front['links'])
        self.assertIn('In 2008: Ida, ninety-two', front['words']); self.assertIn('#/day/01-03', self.at('#/day')['links']); self.assertIn('#/day/01-04', self.at('#/day/01-03')['links'])
        self.assertIn('#/day/1964-02-29', self.at('#/', today='02-29')['links'])      # one year only: the line opens the day
        self.assertNotIn('On this day', self.at('#/', today='01-19')['words'])
        self.assertIn('You and Ben married', self.at('#/day/2012-12-31', 'Nora Bell')['words'])

    def test_before_and_after_are_days_with_something(self):
        got = pages(self.site, None, '*'); line = sorted(k for k in keys(got, 'day') if len(k) == 10)
        for a, b in zip(line, line[1:]): self.assertIn('#/day/' + b, got['#/day/' + a]['links']); self.assertIn('#/day/' + a, got['#/day/' + b]['links'])

    # ---- who may see what ----
    def allowed(self, me):
        """the years and the days that this reader may know, counted in another way than the pages do it: from the copy that a lock would hand out, and the pictures with nobody in them"""
        d = self.data if me is None else looking.only(self.data, looking.view(self.data, me, self.kin))
        dates = [x.get('date') for x in (*d['items'].values(), *d['stories'])] + [x.get('date') for x in self.data['items'].values() if not x.get('who')] + [s['date'] for s in self.data['stories'] if not s['people'] and not s['items']] * (me is None)
        for t in (*d['people'].values(), *d['things'].values()): dates += [f.get('date') for f in t['facts'] if not (f['kind'] == 'birth' and f.get('date') == '1910' and t['name'] == 'Walt Marsh')]
        dates = [x for x in dates if x]; begun = {f['date'][:4] for p in d['people'].values() for f in p['facts'] if re.fullmatch(r'\d{4} to \d{4}', f.get('date') or '')}
        return {m[1] for x in dates if (m := re.fullmatch(r'(?:about |spring |summer |fall |winter )?(\d{4})(-\d\d){0,2}', x))} | begun | ({'1957'} if me is None else set()), {x for x in dates if re.fullmatch(r'\d{4}-\d\d-\d\d', x) and x != '1957-02-30'}

    def leaks(self, folder, me):
        """everything on the pages of years and days that this reader may not know"""
        got = pages(folder, me, '*'); text = ' '.join(p['words'] + ' ' + ' '.join(p['names']) + ' ' + ' '.join(p['links']) for p in got.values()); y, d = self.allowed(me)
        out = {n for i, n in self.held.items() if n in text or i in text} | {k for k in keys(got, 'years') if re.fullmatch(r'\d{4}', k) and k not in y} | {k for k in keys(got, 'day') if len(k) == 10 and k not in d}
        if me: see = looking.view(self.data, me, self.kin); out |= {self.data['people'][i]['name'] for i, p in see['people'].items() if p[0] == looking.OTHER and '#/person/' + i in text} | {i for i, x in see['items'].items() if x[1] == looking.OTHER and self.data['items'][i].get('who') and '#/item/' + i in text}
        return out, got, (y, d)

    def test_nobody_learns_of_what_is_hidden(self):
        for me in (None, 'Nora Bell', 'Kate Lowell', 'Miles Bell', 'Cal Dorsey'):
            with self.subTest(me=me):
                out, got, (y, d) = self.leaks(self.site, me and self.id[me]); self.assertEqual(out, set())
                self.assertEqual({k for k in keys(got, 'years') if re.fullmatch(r'\d{4}', k)}, y); self.assertEqual({k for k in keys(got, 'day') if len(k) == 10}, d)      # and nothing is lost
        for k in ('1803', '1803-03-09', '1805', '1807', '1974-04-15', '1804'):      # a hidden one and an empty one read the same
            page = f"#/{'day' if '-' in k else 'years'}/{k}"; self.assertRegex(self.at(page)['words'], r'^Nothing here from [\w ]+ All the years$')
        self.assertNotIn('1800s', self.at('#/years')['words']); self.assertNotIn('On this day', self.at('#/', today='03-09')['words'])

    def test_no_count_tells_of_what_is_hidden(self):
        """14 July 1974 has three pictures, and one of them is held"""
        self.assertIn('2 pictures', next(n for n in self.at('#/years/1974')['names'] if n.startswith('14 July 1974')))

    def test_a_leak_put_in_on_purpose_is_found(self):
        broken = pathlib.Path(self.t, 'broken'); shutil.copytree(self.site, broken, symlinks=True); f = broken / 'data.js'; text = f.read_text('utf-8')
        d = json.loads(text[len('window.FAMILY='):].strip().rstrip(';')); d['stories'].append(dict(id='x', title='The walrus', text='x.', date='1805-07-08', by='x', people=[], items=[], things=[]))
        f.write_text('window.FAMILY=' + json.dumps(d) + ';', 'utf-8'); self.assertEqual(self.leaks(broken, None)[0], {'The walrus', '1805', '1805-07-08'})
        kate = self.id['Kate Lowell']; right = SITE_JS.read_text('utf-8')
        for was, now, found in ((' if (shown(x)) put(', ' put(', '1999'), ('S.order.filter(on) : byBirth(Object.keys(P))) {\n    const o', 'S.order : byBirth(Object.keys(P))) {\n    const o', 'Miles Bell')):      # the page forgets to ask who may see it
            self.assertEqual(right.count(was), 1, was); wrong = pathlib.Path(self.t, 'site.js'); wrong.write_text(right.replace(was, now), 'utf-8')
            with self.subTest(now=now), unittest.mock.patch('test_search.SITE_JS', wrong): self.assertIn(found, self.leaks(self.site, kate)[0])

    def test_a_public_copy_with_nothing_in_it(self):
        self.assertEqual(pages(self.t + '/public', None, '#/years')['#/years']['words'], 'Years Nothing is here yet.')

    def test_the_keys(self): self.assertEqual(js('years').strip(), 'pressed: years')


if __name__ == '__main__':
    unittest.main()
