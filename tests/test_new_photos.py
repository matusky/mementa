"""New photos wait for the one who added them. Everybody here is made up. The programs that mark a photo are stand-ins: what they would say is written down here, and no picture shows what a mark is about."""
import contextlib, html, io, json, re, pathlib, sqlite3, sys, time, unittest, urllib.parse, zipfile
from unittest import mock
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_all import command
from test_more import OTHER, PHOTO, Archive
from test_faces_page import JSON, LEFT, RIGHT, Person, quiet
from mementa import accounts, faces, held, interview, live, marks, public, questions, repair, serve, site, tools, waits, write
from mementa.imports.folder import digest as folder_digest
from mementa.imports.takeout import label
from mementa.store import Stop, Store
import threading


class New(Archive):
    """an old photo that everybody sees; then Rosa adds two photos, Sam one, and Ben nothing"""
    def setUp(self):
        super().setUp(); self.old = self.put('photos/old.jpg', PHOTO.read_bytes() + b'old'); self.kate = self.person('Kate Example')
        with quiet(): command.build(self.s, self.a)
        few = mock.patch.object(accounts, 'TURNS', 1000); few.start(); self.addCleanup(few.stop); accounts.wrong.clear()
        self.acc = {n: accounts.make(self.s, n.title(), None, n + ' word') for n in ('rosa', 'sam', 'ben')}
        self.begin(); self.out, self.rosa, self.sam, self.ben = Person(self), Person(self).enter('rosa'), Person(self).enter('sam'), Person(self).enter('ben'); self.all = dict(out=self.out, rosa=self.rosa, sam=self.sam, ben=self.ben)
    def begin(self):
        self.w = live.Work(self.a, self.read_with, say=lambda *_: 0); self.w.data = self.data()
        s = serve.Server(('127.0.0.1', 0), live.handler(self.w)); threading.Thread(target=s.serve_forever, daemon=True).start(); self.addCleanup(s.server_close); self.addCleanup(s.shutdown); self.port = s.server_port; self.site = f'http://127.0.0.1:{self.port}'
    def read_with(self, s, a):
        with quiet(): command.add(s, a)
    def data(self): return json.loads(pathlib.Path(self.a, 'site/data.js').read_text('utf-8')[len('window.FAMILY='):].rstrip().rstrip(';'))
    def send(self, p, name, b, folder='from Rosa'): st, r = p.go('POST', '/live/add?' + urllib.parse.urlencode(dict(name=name, folder=folder)), b, **{'X-Mementa': self.w.key, 'Origin': self.site}); self.assertEqual(st, 200, r); return json.loads(r)
    def bring(self, p, *names, of=None):
        for n in names: self.send(p, n + '.jpg', OTHER.read_bytes() + n.encode())
        r = p.post('added')[1]; self.rest(); return r, [self.s.one('SELECT id FROM item WHERE path LIKE ?', f'%/{n}.jpg')[0] for n in names]
    def rest(self):
        for _ in range(400):      # the programs look at new files by themselves, in the background
            if not self.w.seeking: return
            time.sleep(.05)
        self.fail('the background work does not end')
    def files(self, p): return [f['id'] for f in p.post('new/state')[1]['files']]
    def sees(self, i): return self.s.one('SELECT sees FROM item WHERE id=?', i)[0]
    def words(self, f, *a):
        with contextlib.redirect_stdout(io.StringIO()) as o: f(*a)
        return o.getvalue()
    def check(self, *what, says=None, here=True):
        """the programs have a yes. says: {the end of a file name: its marks, or None when it cannot be read}"""
        with quiet(): [command.allow(self.s, k, 'yes', 'Rosa') for k in what]
        def helper(name, script, job, line=None):
            self.assertEqual(script, 'marks.py'); out = []
            for j in job['items']:
                m = next((v for k, v in (says or {}).items() if j['path'].endswith(k)), []); out.append(dict(id=j['id'], error='cannot be read') if m is None else dict(id=j['id'], marks=m))
            return out
        ready = lambda n: here and n in what
        for o, n, v in ((marks, 'ready', ready), (tools, 'ready', ready), (tools, 'helper', helper), (marks, 'scenes', lambda: False)): q = mock.patch.object(o, n, v); q.start(); self.addCleanup(q.stop)
    def look(self): marks.find(self.s, say=lambda *_: 0)

    # ---- who gets what ----
    def test_only_the_one_who_added_them_hears_of_them(self):
        r, (a, b) = self.bring(self.rosa, 'the red gate', 'the red gate 2'); self.assertEqual(r, dict(new=2, waits=True)); self.assertFalse(self.w.dirty.is_set(), 'even new pages would be a sign')
        r, (c,) = self.bring(self.sam, 'the blue gate'); self.assertEqual(r, dict(new=1, waits=True)); own = dict(out=[], rosa=[a, b], sam=[c], ben=[]); wrong, asked = [], 0
        def want(name, what, got, right):
            nonlocal asked; asked += 1
            if got != right: wrong.append((name, what, got, right))
        for n, p in self.all.items():
            want(n, 'state', sorted(self.files(p)), sorted(own[n])); front = p.go('GET', '/')[1].decode(); line = {0: None, 1: ['1 new photo waits for you.', 'Only you see it.', 'Look at it'], 2: ['2 new photos wait for you.', 'Only you see them.', 'Look through them']}[len(own[n])]; m = re.search(r'data-first="([^"]*)"', front); want(n, 'front', m and json.loads(html.unescape(m[1])), line and [*line, 'live/new/']); want(n, 'front, any sign', bool(re.search(r'data-first|live/new/|new photo|Look through|Only you', front)), bool(own[n])); want(n, 'after the sign-in', p.post('in/state')[1].get('new'), line); want(n, 'data.js', bool(re.search(rb'new photo|live/new|for you\.', p.go('GET', '/data.js')[1])), False); want(n, 'who', p.go('GET', '/live/who/')[0], 200 if own[n] else 404)
            s = p.post('state')[1]; want(n, 'start', s['waits'].get('new'), line); want(n, 'hidden', s['waits']['held'], 0); want(n, 'hidden page', p.post('held')[1]['count'], 0)
            for i in (a, b, c, self.old):
                for size in ('small', 'whole'):
                    for m in ('GET', 'HEAD'): want(n, f'{size} {i}', p.go(m, f'/live/new/{size}/{i}')[0], 200 if i in own[n] else 404)
                    want(n, f'held {size} {i}', p.go('GET', f'/live/held/{size}/{i}')[0], 404); want(n, 'from elsewhere', p.go('GET', f'/live/new/{size}/{i}', Sec_Fetch_Site='cross-site')[0], 403); want(n, 'a link elsewhere', p.go('GET', f'/live/new/{size}/{i}', Sec_Fetch_Site='cross-site', Sec_Fetch_Mode='navigate', Sec_Fetch_Dest='document')[0], 403)
                if i not in own[n]:
                    for o in (dict(item=i, choice='family'), dict(item=i, choice=None)): want(n, f'say {i}', p.post('new/say', o)[0], 400)
                    p.post('new/show', dict(items=[i])); want(n, f'show {i}', self.sees(i), 'family' if i == self.old else 'held')
                if i != self.old:
                    want(n, f'release {i}', p.post('held_release', dict(ids=[i], by='Ben'))[0], 400)
                    for path, o in (('where', dict(date='1999')), ('tag', dict(what='person', name='Kate Example')), ('animal', {}), ('repair', dict(steps=dict(color=True))), ('tap/photo', {}), ('tap/save', dict(do='right', mark='x'))): want(n, f'{path} {i}', p.post(path, dict(item=i, by='Ben', **o))[0], 400)
                    for path in (f'/m/{i}.jpg', f'/m/{i}-s.jpg', f'/originals/{i}', f'/cache/{i}-s.jpg'): want(n, path, p.go('GET', path)[0], 404)
                for path in ('spot', 'inside', 'tell'): want(n, f'{path} {i}', i in json.dumps(p.post(path, dict(item=i, about='item', value=i))[1].get('x' if path != 'tell' else 'pictures')), i == self.old)
            for path in ('new/state', 'new/say', 'new/show', 'new/back'):
                want(n, path + ' key', p.post(path, X_Mementa='x')[0], 403); want(n, 'OPTIONS ' + path, p.go('OPTIONS', '/live/' + path, Origin='http://evil.example')[0], 501)
                for h in (dict(Origin='http://evil.example'), dict(Origin='null'), dict(Origin=''), dict(Origin=self.site + '0'), dict(Content_Type='text/plain'), dict(Content_Type=JSON + '; charset=utf-8'), dict(Sec_Fetch_Site='cross-site')): want(n, f'{path} {h}', p.post(path, dict(items=own[n]), **h)[0], 400)
            for path in ('state', 'held', 'questions', 'ideas', 'right', 'lookers', 'people/state'):
                t = json.dumps(p.post(path)[1]); want(n, 'word in ' + path, [x for x in (a, b, c, 'the red gate', 'the blue gate') if x in t], [])
        self.assertEqual(wrong, []); self.assertGreater(asked, 500); self.assertEqual([self.sees(i) for i in (a, b, c)], ['held'] * 3)

    def test_the_words_of_the_line(self):
        front = lambda p: 'data-first' in p.go('GET', '/')[1].decode(); says = lambda p: p.post('state')[1]['waits'].get('new'); self.assertFalse(front(self.out)); self.bring(self.out, 'one')
        self.assertEqual(says(self.out), ['1 new photo waits here.', 'Look through it first. Then the family sees it.', 'Look at it']); self.assertTrue(front(self.out)); _, (b,) = self.bring(self.rosa, 'two')      # without a sign-in: whoever is at the computer
        self.assertEqual(says(self.rosa), ['2 new photos wait here.', 'Look through them first. Then the family sees them.', 'Look through them'], 'the first one is not only hers'); self.assertEqual(says(self.out)[0], '1 new photo waits here.')
        self.rosa.post('new/show', dict(items=self.files(self.rosa))); self.assertIsNone(says(self.rosa)); self.assertFalse(front(self.rosa)); self.assertFalse(front(self.out))
        r = lambda *k: [dict(kind=x, account_id='a') for x in k]
        for k, t in ((('film',), '1 new film waits for you.'), (('film', 'film'), '2 new films wait for you.'), (('photo', 'photo', 'film'), '3 new photos and films wait for you.')):
            with mock.patch.object(waits, 'rows', return_value=r(*k)): self.assertEqual(waits.line(None, 'a')[0], t)

    def test_no_sign_in_the_pages_the_commands_or_a_copy(self):
        was = questions.ask(self.s); _, (a, b) = self.bring(self.rosa, 'the red gate', 'the red gate 2'); self.assertEqual(questions.ask(self.s), was, 'not one question more, and no other number'); new = self.named(a)
        for make in (lambda: command.build(self.s, self.a), lambda: command.host(self.s, self.a, self.a + '-web', 'Rosa')):
            with quiet(): make()
        self.addCleanup(__import__('shutil').rmtree, self.a + '-web', True)
        for d in (self.a + '/site', self.a + '-web'):
            l = [f for f in pathlib.Path(d).rglob('*') if f.is_file()]; self.assertTrue(l)
            for f in l: self.assertFalse(a in f.name or b in f.name, f); t = f.read_bytes(); self.assertFalse(any(x in t for x in (a.encode(), b'the red gate', b'Nova Example')), f)
        said = self.words(command.status, self.s) + self.words(command.find, self.s, 'gate') + self.words(command.find, self.s, 'nova') + repr(questions.ask(self.s)) + interview.paper(self.s, None) + repr(interview.ask(self.s)); self.assertNotIn('gate', said); self.assertNotIn('Nova', said); self.assertNotIn('New photos wait', said); self.assertIn('1 people', said); self.assertIn('1 photo:', said)
        for f in (lambda: write.run(self.s, dict(said_by='Ben', records=[dict(do='item', item=a, title='x')])), lambda: write.run(self.s, dict(said_by='Ben', records=[dict(do='in', item='photos/Rosa/from Rosa/the red gate.jpg', person='Kate Example')])), lambda: write.run(self.s, dict(said_by='Ben', records=[dict(do='item', folder='photos/Rosa/from Rosa', date='1999')])),
                  lambda: write.run(self.s, dict(said_by='Ben', records=[dict(do='release', id=a)])), lambda: write.run(self.s, dict(said_by='Ben', records=[dict(do='release', id=new)])), lambda: write.run(self.s, dict(said_by='Ben', records=[dict(do='living', person='Nova Example', value='no')])),
                  lambda: public.show(self.s, a), lambda: public.answer(self.s, a, True, 'Ben'), lambda: public.answer(self.s, a, False, 'Ben'), lambda: public.answer(self.s, new, False, 'Ben'), lambda: repair.source(self.s, a)):
            with self.assertRaises(Stop): f()
        self.assertEqual(self.sees(a), 'held'); write.run(self.s, dict(said_by='Ben', records=[dict(do='person', name='Nova Example')]))      # he is not told that there is one

    def named(self, *items):
        """Rosa names a group of faces on these photos: somebody new"""
        with quiet(): command.allow(self.s, 'faces', 'yes', 'Rosa')
        with self.s.change('groups') as ch: [label(ch, questions.FACES, 'group 1', i, json.dumps(LEFT)) for i in items]
        c = self.rosa.post('who/state')[1]['cards']; self.assertEqual([x['n'] for x in c], [len(items)]); self.group = c[0]['id']; st, r = self.rosa.post('who/new', dict(name='Nova Example', g=self.group)); self.assertEqual(st, 200, r); return r['id']

    def test_a_new_name_waits_with_its_photo(self):
        _, (a, b) = self.bring(self.rosa, 'one', 'two'); i = self.named(a, b); there = lambda p: i in json.dumps(p.post('state')[1]['people'] + p.post('people/state')[1]['people']); sees = lambda: self.s.one('SELECT sees FROM person WHERE id=?', i)[0]
        self.assertEqual(sees(), 'held'); self.assertFalse(there(self.ben)); self.assertIn(i, json.dumps(self.rosa.post('who/state')[1]['people'])); self.assertEqual(self.rosa.post('who/state')[1]['home'], '../new/')
        pics = self.rosa.post('who/state')[1]; self.assertIn('../new/whole/' + a, json.dumps(pics)); self.assertEqual(self.sam.post('held')[1]['rest'], [])
        self.assertEqual(self.rosa.post('new/say', dict(item=a, choice='private'))[0], 200); d = self.rosa.post('new/show', dict(items=[a, b]))[1]; self.assertEqual(d['did'], dict(shown=1, kept=1, left=0)); self.assertEqual([self.sees(a), self.sees(b), sees()], ['held', 'family', 'family']); self.assertTrue(there(self.ben))
        self.assertEqual(self.rosa.post('new/back')[0], 200); self.assertEqual([self.sees(a), self.sees(b), sees()], ['held', 'held', 'held']); self.assertFalse(there(self.ben)); self.assertEqual(len(self.files(self.rosa)), 2); self.assertEqual(self.rosa.post('new/back')[0], 400)
        self.assertEqual(self.rosa.post('who/back', dict(person=i))[0], 200); self.assertIsNone(self.s.one('SELECT 1 FROM person WHERE id=?', i)); self.assertEqual(self.s.all('SELECT 1 FROM waits_person'), [])

    def test_a_name_on_a_waiting_photo_helps_nobody_else(self):
        _, (a,) = self.bring(self.rosa, 'one'); new = self.named(a); also = set().union(*waits.own(self.s.db, self.acc['rosa']))
        self.assertEqual(faces.people(self.s), {}); self.assertEqual(list(faces.people(self.s, also)), [a])
        with self.s.change('the new name on an old photo') as ch: ch.add('item_person', item_id=self.old, person_id=new, role='in', sure='told', said_by='Rosa', box=json.dumps(RIGHT))
        self.assertEqual(faces.people(self.s), {}, 'a name that waits is nobody else\'s guess, also on a photo that everybody sees'); self.assertEqual(set(faces.people(self.s, also)), {a, self.old})
        with self.s.change('as it was') as ch: ch.take_out('item_person', self.s.one('SELECT id FROM item_person WHERE item_id=?', self.old)[0])
        with mock.patch.object(tools, 'need'), mock.patch.object(tools, 'helper', return_value=[]) as h: pathlib.Path(faces.keep(self.s)).mkdir(parents=True, exist_ok=True); faces.find(self.s, lambda *_: 0)
        self.assertEqual([(x['id'], x['known'], x['of']) for x in h.call_args[0][2]['items']], [(a, [], self.acc['rosa'])])
        with self.s.change('private') as ch: ch.set('waits', self.s.one('SELECT id FROM waits')[0], choice='private')
        with mock.patch.object(tools, 'need'), mock.patch.object(tools, 'helper', return_value=[]) as h: faces.find(self.s, lambda *_: 0)
        self.assertEqual(h.call_args[0][2]['items'], [], 'nobody is asked about a photo that stays private')

    # ---- the button and the marks ----
    def test_every_new_photo_waits_also_without_a_mark(self):
        self.check('papers', 'sexual', says={'letter.jpg': ['paper'], 'broken.jpg': None, 'odd.jpg': ['sexual']}); _, (a, b, c, d) = self.bring(self.rosa, 'fine', 'letter', 'broken', 'odd'); self.look()
        s = self.rosa.post('new/state')[1]; self.assertEqual({f['id']: f['marks'] for f in s['files']}, {a: [], b: ['paper'], c: ['unread'], d: ['sexual']}); self.assertEqual([self.sees(i) for i in (a, b, c, d)], ['held'] * 4, 'a program opens nothing')
        r = self.rosa.post('new/show', dict(items=[a, b, c, d]))[1]; self.assertEqual(r['did'], dict(shown=1, kept=0, left=3)); self.assertEqual([self.sees(i) for i in (a, b, c, d)], ['family', 'held', 'held', 'held'])
        self.rosa.post('new/say', dict(item=b, choice='family')); self.assertEqual(self.sees(b), 'held', 'an answer alone opens nothing'); self.rosa.post('new/say', dict(item=c, choice='private')); r = self.rosa.post('new/show', dict(items=[b, c]))[1]; self.assertEqual(r['did'], dict(shown=1, kept=1, left=1)); self.assertEqual(self.files(self.rosa), [d])

    def test_what_kept_private_means(self):
        _, (a,) = self.bring(self.rosa, 'one'); self.rosa.post('new/say', dict(item=a, choice='private')); self.rosa.post('new/show', dict(items=[a])); self.assertEqual(self.files(self.rosa), []); self.assertEqual(self.rosa.post('held')[1]['count'], 1); self.assertEqual(self.rosa.go('GET', f'/live/held/whole/{a}')[0], 200)
        for p in (self.out, self.sam, self.ben): self.assertEqual(p.post('held')[1]['count'], 0); self.assertEqual(p.go('GET', f'/live/held/whole/{a}')[0], 404); self.assertEqual(p.post('held_release', dict(ids=[a], by='Ben'))[0], 400)
        st, r = self.rosa.post('held_release', dict(ids=[a], by='Rosa')); self.assertEqual((st, self.sees(a)), (200, 'family')); self.assertEqual(self.s.all('SELECT 1 FROM waits'), []); self.assertEqual([c['change'] for c in self.rosa.post('held')[1]['lately']], [r['change']])
        self.assertEqual(self.rosa.post('held_undo', dict(change=r['change']))[0], 200); self.assertEqual(self.ben.post('held')[1]['count'], 0); self.assertEqual(self.rosa.post('held')[1]['count'], 1)

    def test_a_mark_that_came_after_the_page(self):
        self.check('papers', says={'letter.jpg': ['paper']}); _, (a, b) = self.bring(self.rosa, 'fine', 'letter'); self.rosa.post('new/state')
        r = self.rosa.post('new/show', dict(items=[a]))[1]
        with self.s.change('not looked at') as ch: [ch.set('waits', x['id'], looked='', marks='[]') for x in self.s.all('SELECT id FROM waits')]
        r = self.rosa.post('new/show', dict(items=[a, b]))[1]; self.assertEqual(r['did']['shown'], 0, 'nobody looked at it yet'); self.look(); r = self.rosa.post('new/show', dict(items=[a, b]))[1]; self.assertEqual(self.sees(b), 'held')
        _, (c,) = self.bring(self.rosa, 'later'); self.look(); self.rosa.post('new/show', dict(items=[a, b])); self.assertEqual(self.sees(c), 'held', 'it was not on the page')
        for bad in (None, 'x', [1], {}): self.assertEqual(self.rosa.post('new/show', dict(items=bad))[0], 400)

    def test_a_check_with_a_yes_and_without_its_program(self):
        self.check('sexual', here=False); _, (a, b) = self.bring(self.rosa, 'one', 'two'); self.look(); s = self.rosa.post('new/state')[1]; self.assertEqual((s['here'], s['busy']), (False, False)); r = self.rosa.post('new/show', dict(items=[a, b]))[1]; self.assertEqual(r['did']['shown'], 0)
        self.rosa.post('new/say', dict(item=a, choice='family')); self.rosa.post('new/show', dict(items=[a, b])); self.assertEqual([self.sees(a), self.sees(b)], ['family', 'held'])
        with quiet(): command.allow(self.s, 'sexual', 'no', 'Rosa')
        self.rosa.post('new/show', dict(items=[b])); self.assertEqual(self.sees(b), 'family', 'without a check the button is enough')

    def test_a_program_that_stops_with_an_error_opens_nothing(self):
        self.check('papers'); _, (a,) = self.bring(self.rosa, 'one')
        with self.s.change('again') as ch: ch.set('waits', self.s.one('SELECT id FROM waits')[0], looked='', marks='[]')
        with mock.patch.object(tools, 'helper', side_effect=Stop('error')), self.assertRaises(Stop): self.look()
        self.assertEqual(self.rosa.post('new/show', dict(items=[a]))[1]['did']['shown'], 0)
        with mock.patch.object(tools, 'helper', return_value=[]): self.look()
        self.assertEqual(self.rosa.post('new/state')[1]['files'][0]['marks'], ['unread'])

    def test_taking_the_yes_back(self):
        self.check('papers', 'sexual', says={'a.jpg': ['paper'], 'b.jpg': ['sexual']}); _, (a, b, c) = self.bring(self.rosa, 'a', 'b', 'c'); self.look()
        with quiet(): command.allow(self.s, 'sexual', 'no', 'Rosa')
        self.assertEqual([(r['marks'], r['looked'], r['choice']) for r in (self.s.one('SELECT * FROM waits WHERE item_id=?', i) for i in (a, b, c))], [('["paper"]', 'papers', None), ('[]', 'papers', 'private'), ('[]', 'papers', None)])
        self.assertFalse([1 for r in self.s.all("SELECT before, after FROM change_row WHERE tbl='waits'") for x in r if x and '"sexual' in x.replace('\\', '') or x and 'sexual"' in x.replace('\\', '')], 'also out of the history'); self.assertEqual(self.sees(b), 'held')

    # ---- the same photo twice, a closed program, no accounts, an older archive ----
    def told(self, p, folder='mine', **files):
        """everything that the pages say to somebody who adds these files. Without the ids, which are new each time"""
        r = [self.send(p, n.replace('_', '.'), b, folder) for n, b in files.items()]; d = p.post('added')[1]; self.rest(); s = p.post('new/state')[1]; w = p.post('state')[1]
        return r, d, [{k: v for k, v in f.items() if k != 'id'} for f in s['files']], s['says'], w['waits'], w['mine'], p.go('GET', '/live/who/')[0], self.sizes(p, s['files'])
    def sizes(self, p, l): return [p.go('GET', f'/live/new/whole/{f["id"]}')[0] for f in l]
    def box(self, **files):
        z = io.BytesIO()
        with zipfile.ZipFile(z, 'w') as f: [f.writestr('box/' + n.replace('_', '.'), b) for n, b in files.items()]
        return z.getvalue()

    def test_the_same_photo_says_no_more_than_a_new_one(self):
        one, film, other, film2 = OTHER.read_bytes() + b'one', b'\0\0\0\x18ftypmp42 one', OTHER.read_bytes() + b'two', b'\0\0\0\x18ftypmp42 two'
        self.told(self.rosa, a_jpg=one, f_mp4=film); self.told(self.rosa, box_zip=self.box(z_jpg=one + b'z', y_mp4=film + b'y')); kept = self.files(self.rosa)[0]; self.rosa.post('new/say', dict(item=kept, choice='private')); self.rosa.post('new/show', dict(items=[kept])); rosa = self.rosa.post('new/state')[1]
        def at(step):
            n = iter(range(10 ** 6)); return mock.patch('mementa.imports.folder.time', mock.Mock(time=lambda: 1_800_000_000 + step * next(n)))      # all in one second, or each in another one: the order may not hang on it
        def told(p, **files):
            with at(0 if p is self.sam else 7): r = self.told(p, **files)
            own = [tuple(x) for x in self.s.all("SELECT coalesce(replace(i.date, 'about ', ''), '9999'), i.path, i.id FROM item i JOIN waits w ON w.item_id=i.id WHERE w.account_id=? AND w.done=0", self.acc['sam' if p is self.sam else 'ben'])]
            self.assertEqual(self.files(p), [i for *_, i in sorted(own)], 'the day of the photo, then the path of their own file'); return r
        plain = lambda x: json.loads(json.dumps(x).replace('Sam', 'X').replace('Ben', 'X').replace('sam', 'x').replace('ben', 'x'))      # Sam adds what Rosa has, under the same names. Ben adds what nobody has
        self.assertEqual(plain(told(self.sam, a_jpg=one, f_mp4=film)), plain(told(self.ben, a_jpg=other, f_mp4=film2)))
        self.assertEqual(plain(told(self.sam, box_zip=self.box(z_jpg=one + b'z', y_mp4=film + b'y'))), plain(told(self.ben, box_zip=self.box(z_jpg=other + b'z', y_mp4=film2 + b'y'))))
        note = json.dumps({'title': 'a.jpg', 'photoTakenTime': {'timestamp': '553132800'}}).encode(); google = lambda b: self.box(**{'Takeout/Google Photos/T/a_jpg': b, 'Takeout/Google Photos/T/a_jpg_supplemental-metadata_json': note}); apple = lambda b, hidden: self.box(**{'IMG 1_jpg': b, 'Photo Details_csv': f'imgName,hidden,originalCreationDate\nIMG 1.jpg,{hidden},\n'.encode()})
        n = 'takeout-20270101T101010Z-1-001_zip'; self.told(self.rosa, **{n: google(one + b'g')}); self.told(self.rosa, i_zip=apple(one + b'i', 'yes')); self.assertIn('hidden', json.dumps([f['marks'] for f in self.rosa.post('new/state')[1]['files']])); rosa = self.rosa.post('new/state')[1]
        self.assertEqual(plain(told(self.sam, **{n: google(one + b'g')})), plain(told(self.ben, **{n: google(other + b'g')}))); self.assertEqual(plain(told(self.sam, i_zip=apple(one + b'i', 'no'))), plain(told(self.ben, i_zip=apple(other + b'i', 'no')))); self.assertNotIn('hidden', json.dumps([f['marks'] for f in self.sam.post('new/state')[1]['files']]), 'the list of one says nothing about the pictures of another')
        d = pathlib.Path(self.a, 'originals/photos/iCloud 7'); d.mkdir(); (d / 'IMG 1.jpg').write_bytes(other + b'by command'); self.s.adds = lambda p: self.acc['ben']
        with quiet(): command.add(self.s, self.a)
        self.s.adds = None; self.assertNotIn('hidden', json.dumps([f['marks'] for f in self.ben.post('new/state')[1]['files']]))
        self.assertEqual(len(self.files(self.sam)), 6); self.assertEqual(self.rosa.post('new/state')[1], rosa, 'and nothing changes for her'); self.assertEqual(self.told(self.out, a_jpg=one)[1], dict(new=1, waits=True), 'nobody signed in')
        for p in (self.sam, self.rosa): self.assertTrue(self.send(p, 'again.jpg', one)['twice'], 'their own one is there already')
        self.assertTrue(self.send(self.ben, 'x.jpg', PHOTO.read_bytes() + b'old')['twice'], 'one that everybody sees, too')
        from mementa import check
        self.assertEqual(check.archive(self.a, whole=True), []); n = self.s.one('SELECT count(*) FROM item')[0]
        with quiet(): command.add(self.s, self.a)
        self.assertEqual((self.s.one('SELECT count(*) FROM item')[0], self.s.one('SELECT count(*) FROM item WHERE missing=1')[0]), (n, 0), 'reading the folders again makes none more and loses none')

    def test_what_one_keeps_private_stays_so_when_another_shows_the_same(self):
        b = OTHER.read_bytes() + b'same'; self.send(self.rosa, 'her secret name.jpg', b); self.rosa.post('added'); self.send(self.sam, 'his name.jpg', b); self.sam.post('added'); self.rest(); (a,), (c,) = self.files(self.rosa), self.files(self.sam); self.assertNotEqual(a, c)
        with self.s.change('what she knows') as ch: ch.set('item', a, title='Her words', date='1999-01-02')
        self.rosa.post('new/say', dict(item=a, choice='private')); self.assertIsNone(self.sam.post('new/state')[1]['files'][0]['choice']); self.rosa.post('new/show', dict(items=[a])); self.assertEqual(self.rosa.post('held')[1]['days'][0]['files'][0]['twin'], False)
        self.assertEqual(self.sam.post('new/show', dict(items=[c]))[1]['did'], dict(shown=1, kept=0, left=0)); self.assertEqual([self.sees(a), self.sees(c)], ['held', 'family'])
        with quiet(): command.build(self.s, self.a)
        t = (pathlib.Path(self.a) / 'site/data.js').read_text('utf-8'); self.assertIn('his name', t); self.assertNotIn('secret', t); self.assertNotIn('Her words', t); self.assertNotIn('1999-01-02', t); self.assertNotIn(a, t)
        f = self.rosa.post('held')[1]; self.assertEqual([(x['id'], x['twin']) for g in f['days'] for x in g['files']], [(a, True)], 'she reads that the family sees the other one'); self.assertEqual(self.rosa.post('held_release', dict(ids=[a], by='Rosa'))[0], 400)
        for p in (self.sam, self.ben, self.out): self.assertEqual(p.post('held')[1]['days'], []); self.assertNotIn(a, json.dumps(p.post('state')[1]))

    def test_when_both_show_it_the_family_has_it_once(self):
        b = OTHER.read_bytes() + b'same'; self.send(self.sam, 'his.jpg', b); self.sam.post('added'); self.send(self.rosa, 'hers.jpg', b); self.rosa.post('added'); self.rest(); (c,), (a,) = self.files(self.sam), self.files(self.rosa); nova = self.named(a)
        with self.s.change('what she knows') as ch: ch.set('item', a, title='The gate')
        before = [[tuple(r) for r in self.s.all(f'SELECT * FROM {t} ORDER BY id')] for t in ('item', 'item_person', 'waits', 'waits_person', 'added', 'item_label')]
        self.sam.post('new/show', dict(items=[c])); self.assertEqual(self.s.one('SELECT sees FROM person WHERE id=?', nova)[0], 'held', 'her name still waits'); shown = [tuple(r) for r in self.s.all('SELECT * FROM item WHERE id<>? ORDER BY id', a)]
        self.assertEqual(self.rosa.post('new/show', dict(items=[a]))[1]['did'], dict(shown=1, kept=0, left=0)); self.assertIsNone(self.s.one('SELECT 1 FROM item WHERE id=?', a)); self.assertEqual(tuple(self.s.one('SELECT sees, title, path FROM item WHERE id=?', c)), ('family', 'The gate', 'photos/Sam/from Rosa/his.jpg'))
        self.assertEqual([tuple(r) for r in self.s.all('SELECT item_id, person_id FROM item_person WHERE person_id=?', nova)], [(c, nova)]); self.assertEqual(self.s.one('SELECT sees FROM person WHERE id=?', nova)[0], 'family')
        with quiet(): command.add(self.s, self.a)
        self.assertEqual(len([x for x in self.s.all('SELECT path FROM item') if 'hers' in x[0]]), 0); self.assertEqual(self.rosa.post('new/back')[0], 200); self.assertEqual(self.files(self.rosa), [a]); self.assertEqual([tuple(r) for r in self.s.all('SELECT * FROM item WHERE id<>? ORDER BY id', a)], shown); self.assertEqual([tuple(r) for r in self.s.all('SELECT * FROM item_person ORDER BY id')], before[1])

    def test_a_house_is_made_only_of_what_the_family_sees(self):
        from mementa import where
        d = pathlib.Path(self.a, 'originals/photos'); self.check(); b = lambda n: OTHER.read_bytes() + b'room %d' % n
        for n in range(where.LEAST): self.send(self.rosa, f'room {n}.jpg', b(n), 'The cabin')
        self.rosa.post('added'); self.rest(); l = self.files(self.rosa); self.assertEqual(len(l), where.LEAST); f = str(next(d.rglob('room 0.jpg')).parent.relative_to(d)); jobs = []
        def helper(name, script, job, line=None):
            out = pathlib.Path(job['out']); jobs.append(job)
            if script == 'where_marks.py': self.names = [where.site.os.path.basename(p) for p, _ in job['photos']]; (out / 'img').mkdir(exist_ok=True); (out / 'img' / (folder_digest(job['photos'][0][0])[:12] + '.jpg')).write_bytes(b'x'); return [dict(photos=len(job['photos']))]
            (out / 'solved.json').write_text('{}'); (out / 'look.json').write_text(json.dumps(dict(photos=[dict(name=folder_digest(p)[:12], file=n) for p, n in jobs[-3 if script == 'where_plan.py' and len(jobs) > 2 else 0].get('photos', [])]))); return [dict(placed=9, sure=8, of=12)]
        with mock.patch.object(tools, 'ready', return_value=True), mock.patch.object(tools, 'helper', helper):
            for n, p in self.all.items():
                s = p.post('house/state'); self.assertEqual(s[0], 200); self.assertNotIn('cabin', json.dumps(s[1]), n); self.assertEqual(p.post('house/start', dict(folder=f))[0], 400, n)
            self.assertEqual((jobs, where.houses(self.a)), ([], [])); self.rosa.post('new/show', dict(items=l)); self.assertIn('cabin', json.dumps(self.ben.post('house/state')[1])); k = self.ben.post('house/start', dict(folder=f))[1]['id']
            look = lambda: self.ben.post('house/look', dict(house=k))[1]
            for _ in range(200):
                if look()['state']['state'] != 'works': break
                time.sleep(.02)
            img = next(pathlib.Path(where.home(self.a), k, 'img').iterdir()).name; self.assertEqual((look()['state']['state'], self.ben.go('GET', f'/live/house/img/{k}/{img}')[0]), ('sizes', 200)); self.assertEqual(self.rosa.post('new/back')[0], 200)      # she takes them back: the house is shut too
            o = look(); self.assertEqual(o['state']['state'], 'stopped'); self.assertNotIn('look', o); self.assertEqual(self.ben.go('GET', f'/live/house/img/{k}/{img}')[0], 404)

    def test_what_she_released_is_hers_to_take_back(self):
        _, (a,) = self.bring(self.rosa, 'one'); self.rosa.post('new/say', dict(item=a, choice='private')); self.rosa.post('new/show', dict(items=[a])); st, r = self.rosa.post('held_release', dict(ids=[a], by='Rosa')); self.assertEqual(st, 200)
        for p in (self.sam, self.ben, self.out): self.assertEqual(p.post('held')[1]['lately'], []); self.assertEqual(p.post('held_undo', dict(change=r['change']))[0], 400)
        self.assertEqual(self.sees(a), 'family'); self.assertEqual(len(self.rosa.post('held')[1]['lately']), 1); self.assertEqual(self.rosa.post('held_undo', dict(change=r['change']))[0], 200); self.assertEqual(self.sees(a), 'held'); self.assertEqual(self.ben.post('held')[1]['count'], 0)
        _, (b,) = self.bring(self.out, 'two'); self.out.post('new/say', dict(item=b, choice='private')); self.out.post('new/show', dict(items=[b])); self.out.post('held_release', dict(ids=[b], by='Ben')); self.assertEqual(len(self.out.post('held')[1]['lately']), 1, 'without a sign-in: whoever is at the computer')

    def test_a_name_that_waits_is_in_no_error_and_no_count(self):
        _, (a, b) = self.bring(self.rosa, 'one', 'two'); i = self.named(a, b); st, r = self.ben.post('tag', dict(item=self.old, what='person', name='Nova Example', by='Ben')); self.assertEqual((st, r), (200, {})); self.assertNotIn(i, json.dumps(r)); self.assertEqual(len(self.s.all("SELECT 1 FROM person WHERE name='Nova Example'")), 2)
        t = self.words(command.account, self.s, None, None); self.assertIn('Rosa: added 0 files', t); self.assertIn('Sam: added 0 files', t); self.rosa.post('new/show', dict(items=[a, b])); self.assertIn('Rosa: added 2 files', self.words(command.account, self.s, None, None))

    def test_an_account_that_is_shut_while_photos_wait(self):
        _, (a, b) = self.bring(self.rosa, 'one', 'two'); self.named(a, b); made = self.s.one("SELECT id FROM change WHERE why='an account for Rosa'")[0]
        with self.assertRaises(Stop): self.s.undo(made)      # the account cannot go while something is hers
        c = accounts.link(self.s, 'Rosa'); self.assertEqual(self.files(self.rosa), [], 'signed out at once')
        for p in self.all.values():
            self.assertEqual(self.files(p), []); self.assertNotIn('data-first', p.go('GET', '/')[1].decode()); self.assertEqual(p.go('GET', f'/live/new/whole/{a}')[0], 404); self.assertEqual(p.post('held')[1]['count'], 0); p.post('new/show', dict(items=[a, b])); self.assertEqual(p.post('held_release', dict(ids=[a], by='Ben'))[0], 400)
        with quiet(): command.build(self.s, self.a); command.allow(self.s, 'faces', 'no', 'Rosa')
        self.assertEqual([self.sees(a), self.sees(b)], ['held', 'held']); p = Person(self); self.assertEqual(p.post('in/enter', dict(code=c, word='a new word'))[0], 200); self.assertEqual(sorted(self.files(p)), sorted([a, b]), 'with the new passcode they are hers again')

    def test_a_film_waits_like_a_photo(self):
        f = b'\0\0\0\x18ftypmp42 a made-up film'; self.check('papers', says={'f.mp4': ['paper']}); self.send(self.rosa, 'f.mp4', f); self.assertEqual(self.rosa.post('added')[1], dict(new=1, waits=True)); self.rest(); i, = self.files(self.rosa); self.look()
        self.assertEqual(self.rosa.post('state')[1]['waits']['new'][0], '1 new film waits for you.'); self.assertEqual(self.rosa.go('GET', f'/live/new/whole/{i}'), (200, f)); self.assertEqual(self.rosa.post('new/state')[1]['files'][0]['marks'], ['paper'])
        for p in (self.sam, self.ben, self.out):
            self.assertEqual(self.files(p), []); self.assertEqual(p.go('GET', f'/live/new/whole/{i}')[0], 404); self.assertEqual(p.go('GET', f'/live/held/whole/{i}')[0], 404); self.assertNotIn('f.mp4', json.dumps([p.post(x)[1] for x in ('state', 'held', 'questions', 'ideas', 'right')]))
        self.assertEqual(self.rosa.post('new/show', dict(items=[i]))[1]['did'], dict(shown=0, kept=0, left=1, change=None), 'a mark keeps it back'); self.rosa.post('new/say', dict(item=i, choice='private')); self.rosa.post('new/show', dict(items=[i])); self.assertEqual((self.sees(i), self.rosa.post('held')[1]['says'], self.ben.post('held')[1]['count']), ('held', '1 film', 0))
        self.assertEqual(self.rosa.post('held_release', dict(ids=[i], by='Rosa'))[0], 200); self.assertEqual(self.sees(i), 'family')

    def test_the_command_add_of_a_folder_that_somebody_else_has(self):
        b = OTHER.read_bytes() + b'same'; self.send(self.rosa, 'a.jpg', b); self.rosa.post('added'); self.rest(); src = pathlib.Path(self.a + '-src'); src.mkdir(); (src / 'a.jpg').write_bytes(b); self.addCleanup(__import__('shutil').rmtree, src, True); accounts.vouch(self.s, 'Sam')
        for n in (1, 0):
            with mock.patch.object(sys, 'argv', ['mementa.py', '-a', self.a, 'add', '--from', str(src), '--by', 'Sam']): t = self.words(command.main)
            self.assertIn(f'{n} files copied, {1 - n} were here', t)
        self.assertEqual((len(self.files(self.sam)), len(self.files(self.rosa)), self.files(self.out)), (1, 1, []))

    def test_a_file_that_came_before_the_program_was_closed(self):
        self.send(self.rosa, 'late.jpg', OTHER.read_bytes() + b'late'); self.begin(); self.out, ben = Person(self), Person(self).enter('ben'); self.assertEqual(ben.post('added')[1], dict(new=0, waits=False)); self.assertEqual([self.files(ben), self.files(self.out)], [[], []]); self.assertEqual(len(self.files(Person(self).enter('rosa'))), 1)

    def test_without_accounts(self):
        r, (a, b) = self.bring(self.out, 'one', 'two'); self.assertEqual(r, dict(new=2, waits=True)); self.assertEqual(sorted(self.files(self.out)), sorted([a, b])); self.assertIn('live/new/', self.out.go('GET', '/')[1].decode()); self.assertIn('New photos wait', self.words(command.status, self.s)); self.assertEqual(self.out.go('GET', f'/live/new/small/{a}')[0], 200)
        self.out.post('new/say', dict(item=a, choice='private')); self.assertEqual(self.out.post('new/show', dict(items=[a, b]))[1]['did'], dict(shown=1, kept=1, left=0)); self.assertEqual([self.sees(a), self.sees(b)], ['held', 'family'])
        _, (c,) = self.bring(self.out, 'three')
        with quiet(), mock.patch.object(accounts, 'trusted', return_value=self.acc['rosa']): command.account(self.s, 'Rosa', 'all')
        self.assertEqual([self.files(self.out), self.files(self.ben), self.files(self.rosa)], [[], [], [c]])

    def test_the_command_add(self):
        f = pathlib.Path(self.a, 'originals/photos/box'); f.mkdir(); (f / 'n1.jpg').write_bytes(OTHER.read_bytes() + b'n1'); (pathlib.Path(self.a, 'originals/letters') / 'a.txt').write_text('Dear all')
        accounts.vouch(self.s, 'Rosa')
        with mock.patch.object(sys, 'argv', ['mementa.py', '-a', self.a, 'add', '--by', 'Rosa', '--scan']): t = self.words(command.main)
        self.assertIn('1 photo wait', t); self.assertIn('sign in as Rosa', t)
        i = self.s.one("SELECT id, sees, date_from FROM item WHERE path='photos/box/n1.jpg'"); self.assertEqual(tuple(i)[1:], ('held', 'scan')); self.assertEqual(self.files(self.rosa), [i['id']]); self.assertEqual(self.files(self.out), []); self.assertEqual(self.s.one("SELECT sees FROM item WHERE kind='letter'")[0], 'family', 'a letter does not wait')

    def test_nothing_old_waits_after_an_upgrade(self):
        hid = self.put('photos/hid.jpg', PHOTO.read_bytes() + b'hid'); write.run(self.s, dict(said_by='Rosa', records=[dict(do='hold', id=hid)])); was = site.collect(self.s.db, 'family'); rows = [tuple(r) for r in self.s.all('SELECT * FROM item ORDER BY id')]; self.s.db.close()
        db = sqlite3.connect(self.a + '/archive.sqlite', isolation_level=None); db.executescript('DROP TABLE waits_person; DROP TABLE waits; PRAGMA user_version=6'); db.close(); self.s = Store(self.a + '/archive.sqlite')
        self.assertEqual(self.s.one('PRAGMA user_version')[0], 7); self.assertEqual(self.s.all('SELECT 1 FROM waits'), []); self.assertEqual([tuple(r) for r in self.s.all('SELECT * FROM item ORDER BY id')], rows); self.assertEqual(site.collect(self.s.db, 'family'), was); self.assertEqual(list(held.shut(self.s.db)), [hid])
        with quiet(): command.add(self.s, self.a)
        self.assertEqual(self.s.all('SELECT 1 FROM waits'), [])


if __name__ == '__main__': unittest.main()
