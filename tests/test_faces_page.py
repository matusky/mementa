"""Naming faces: who signs in, who is asked, and the faces on an open photo. Everybody here is made up, and no face is in the pictures: what the program would find is written down here."""
import contextlib, http.client, io, json, pathlib, re, sys, unittest
from unittest import mock
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_all import ROOT, command
from test_more import OTHER, PHOTO, Archive
from mementa.store import Stop
from mementa import accounts, door, faces, live, questions, serve, site, tools, write
import threading
quiet = lambda: contextlib.redirect_stdout(io.StringIO())
LEFT, MIDDLE, RIGHT, FREE = [.1, .2, .1, .15], [.4, .2, .1, .15], [.7, .2, .1, .15], [.42, .7, .1, .15]
JSON = 'application/json'


class Person:
    """one browser"""
    def __init__(self, test): self.t, self.cookie = test, None
    def go(self, method, path, body=None, **h):
        c = http.client.HTTPConnection('127.0.0.1', self.t.port, timeout=20); h = {k.replace('_', '-'): v for k, v in h.items() if v is not None}; c.request(method, path, body, {**({'Cookie': self.cookie} if self.cookie else {}), **h}); r = c.getresponse(); b = r.read(); c.close()
        if r.getheader('Set-Cookie'): self.raw = r.getheader('Set-Cookie'); self.cookie = self.raw.split(';')[0]
        return r.status, b
    def post(self, name, o=None, body=None, **h):
        st, b = self.go('POST', '/live/' + name, json.dumps(o or {}).encode() if body is None else body, **{'X-Mementa': self.t.w.key, 'Origin': self.t.site, 'Content-Type': JSON, **{k.replace('_', '-'): v for k, v in h.items()}}); return st, json.loads(b) if b[:1] == b'{' else b
    def enter(self, name): st, r = self.post('in/enter', dict(id=self.t.acc[name], word=name + ' word')); self.t.assertEqual(st, 200, r); return self


class Naming(Archive):
    """Rosa added three photos, Sam two, Ben none; of one photo nobody said who added it. On each of them stands Kate on the left; on those of Rosa there is somebody more"""
    def setUp(self):
        super().setUp(); self.i = {n: self.put(f'photos/{n}.jpg', b + n.encode()) for n, b in zip(('r1', 'r2', 'r3', 's1', 's2', 'x'), (PHOTO.read_bytes(), OTHER.read_bytes()) * 3)}
        self.kate, self.otto = self.person('Kate Example'), self.person('Otto Example')
        with quiet(): command.allow(self.s, 'faces', 'yes', 'Rosa'); command.build(self.s, self.a)
        few = mock.patch.object(accounts, 'TURNS', 1000); few.start(); self.addCleanup(few.stop); accounts.wrong.clear()
        self.acc = {n: accounts.make(self.s, n.title(), None, n + ' word') for n in ('rosa', 'sam', 'ben')}; accounts.give(self.s, self.acc['rosa'], [self.i[n] for n in ('r1', 'r2', 'r3')]); accounts.give(self.s, self.acc['sam'], [self.i['s1'], self.i['s2']]); self.find()
        self.w = live.Work(self.a, self.read_with, say=lambda *_: 0); self.w.data = json.loads(pathlib.Path(self.a, 'site/data.js').read_text('utf-8')[len('window.FAMILY='):].rstrip().rstrip(';'))
        s = serve.Server(('127.0.0.1', 0), live.handler(self.w)); threading.Thread(target=s.serve_forever, daemon=True).start(); self.addCleanup(s.server_close); self.addCleanup(s.shutdown); self.port = s.server_port; self.site = f'http://127.0.0.1:{self.port}'
        self.out, self.rosa, self.sam, self.ben = Person(self), Person(self).enter('rosa'), Person(self).enter('sam'), Person(self).enter('ben')
    def read_with(self, s, a):
        with quiet(): command.add(s, a)
    def find(self):
        f = lambda *l: [dict(item=self.i[n], box=b) for n, b in l]; g = lambda faces, parts=(): dict(faces=faces, like=[], alike={}, parts=list(parts))
        got = [g(f(('r1', LEFT), ('r2', LEFT), ('r3', LEFT))), g(f(('r1', RIGHT), ('r2', RIGHT), ('r3', RIGHT)), ([0, 1], [2])), g(f(('s1', LEFT), ('s2', LEFT))), dict(near=[[0, 2, .7]]), *(dict(there=self.i[n], boxes=[dict(box=LEFT, alike={})] + [dict(box=b, alike={}) for b in (MIDDLE, RIGHT) if n[0] == 'r']) for n in ('r1', 'r2', 'r3', 's1', 's2'))]
        with mock.patch.object(tools, 'need'), mock.patch.object(tools, 'helper', return_value=got) as h: pathlib.Path(faces.keep(self.s)).mkdir(parents=True, exist_ok=True); faces.find(self.s, lambda *_: 0)
        self.job = h.call_args[0][2]
    def cards(self, p): return p.post('who/state')[1]['cards']
    def photo(self, p, n): return p.post('tap/photo', dict(item=self.i[n]))[1]
    def save(self, p, n, **o): return p.post('tap/save', dict(dict(item=self.i[n], mark=self.photo(p, n).get('mark')), **o))
    def named(self, n): return {r['person_id']: json.loads(r['box']) for r in self.s.all('SELECT * FROM item_person WHERE item_id=?', self.i[n])}

    # ---- who gets what ----
    GET = ('live/who/', 'live/who/who.js', 'live/who/who.css', 'live/tap/tap.js', 'live/tap/tap.css')
    POST = ('who/state', 'who/answer', 'who/new', 'who/back', 'who/name', 'who/tie', 'who/say', 'who/iam', 'tap/state', 'tap/photo', 'tap/save', 'tap/undo')

    def test_each_account_at_every_address(self):
        who = dict(out=self.out, rosa=self.rosa, sam=self.sam, ben=self.ben); wrong, asked = [], 0
        def want(name, what, got, right):
            nonlocal asked; asked += 1
            if got != right: wrong.append((name, what, got, right))
        before = [tuple(r) for r in self.s.all('SELECT * FROM change')]
        for n, p in who.items():
            mine = n in ('rosa', 'sam')
            for path in self.GET:
                for m in ('GET', 'HEAD'): want(n, m + ' ' + path, p.go(m, '/' + path)[0], 200 if mine else 404)
                for m in ('PUT', 'DELETE', 'PATCH', 'OPTIONS'): want(n, m + ' ' + path, p.go(m, '/' + path, Origin=self.site)[0], 501)
            for path in self.POST:
                st, r = p.post(path)
                if not mine: want(n, path, (st, r), p.post('who/nothing'))
                elif path.endswith('/state'): want(n, path, st, 200)
                elif path == 'who/name' or path == 'tap/undo' or path == 'tap/photo': want(n, path, st, 400)
                want(n, path + ' no key', p.post(path, X_Mementa='x')[0], 403); want(n, path + ' host', p.post(path, Host='evil.example')[0], 403)
                want(n, 'OPTIONS ' + path, p.go('OPTIONS', '/live/' + path, Origin='http://evil.example', Access_Control_Request_Method='POST')[0], 501)
                for h in (dict(Origin='http://evil.example'), dict(Origin='null'), dict(Origin=''), dict(Origin=self.site + '0'), dict(Origin=self.site.replace('http', 'https')), dict(Content_Type='text/plain'), dict(Content_Type=JSON + '; charset=utf-8'), dict(Content_Type=''), dict(Sec_Fetch_Site='cross-site'), dict(Sec_Fetch_Site='same-site')): want(n, f'{path} {h}', p.post(path, **h)[0], 400)
            for other in ('r1', 's1', 'x'):
                right = 200 if (n, other[0]) in (('rosa', 'r'), ('sam', 's')) else 400
                for path in ('tap/photo', 'tap/undo', 'tap/save'): want(n, f'{path} {other}', p.post(path, dict(item=self.i[other], mark='old', do='name', person=self.kate, box=LEFT))[0], right if path != 'tap/undo' else 400)
            for path in ('live/', 'live/people/', 'live/people/who.js', 'live/people/who.css', ''): want(n, path, p.go('GET', '/' + path)[0], 200)
            want(n, 'people/state', p.post('people/state')[0], 200); want(n, 'people/answer', p.post('people/answer')[0], 400)
        self.assertEqual(wrong, [], f'{len(wrong)} of {asked}'); self.assertGreater(asked, 800); self.assertEqual([tuple(r) for r in self.s.all('SELECT * FROM change')], before)      # and nothing was written

    def test_nobody_else_gets_a_word_of_it(self):
        groups = [r[0] for r in self.s.all('SELECT id FROM label')]; words = ('live/who/', 'tap.js', 'tap.css', 'faces on this computer', *groups)
        for p in (self.out, self.ben):
            l = [p.go('GET', '/' + f)[1].decode() for f in ('', 'index.html', 'data.js', 'site.js', 'live/', 'live/people/')] + [json.dumps(p.post(n)[1]) for n in ('state', 'people/state', 'in/state')]
            for w in words: self.assertFalse([t for t in l if w in t], w)
            s = p.post('state')[1]; self.assertNotIn('faces', s['waits']); self.assertFalse(s['mine']); self.assertFalse(s['looking'])
        t = self.rosa.go('GET', '/')[1].decode(); self.assertIn('live/who/', t); self.assertIn('live/tap/tap.js', t); self.assertEqual(self.rosa.post('state')[1]['waits']['faces'], 2)
        other = json.dumps(self.cards(self.sam)) + json.dumps(self.sam.post('tap/state')[1]); self.assertFalse([n for n in ('r1', 'r2', 'r3', 'x') if self.i[n] in other])
        q = json.dumps(questions.ask(self.s), ensure_ascii=False); self.assertIn('2 groups of faces wait for Rosa', q); self.assertIn('1 group of faces waits for Sam', q); self.assertFalse([g for g in groups if g in q])
        for f in pathlib.Path(self.a, 'site').rglob('*.js'): self.assertFalse([g for g in groups if g in f.read_text('utf-8')], f)

    def test_the_program_is_told_whose_photo_it_is(self):
        self.assertEqual({x['id']: x['of'] for x in self.job['items']}, {self.i[n]: self.acc['rosa' if n[0] == 'r' else 'sam'] for n in ('r1', 'r2', 'r3', 's1', 's2')})      # and the photo of nobody is not measured

    # ---- signing in ----
    def test_the_cookie(self):
        self.assertRegex(self.rosa.raw, rf'^mementa-{self.port}=[\w-]{{20,}}; HttpOnly; SameSite=Strict; Path=/$'); p = Person(self); p.cookie = f'mementa-{self.port}=x'; self.assertEqual(p.go('GET', '/live/who/')[0], 404)
        was = self.rosa.cookie; self.rosa.post('in/out'); self.rosa.cookie = was; self.assertEqual(self.rosa.go('GET', '/live/who/')[0], 404)

    def test_a_passcode(self):
        e = lambda **o: self.out.post('in/enter', o); self.assertEqual(e(id=self.acc['rosa'], word='rosa')[0], 400); self.assertEqual(e(new=True, name='rosa', word='another one')[0], 400); self.assertEqual(e(new=True, name='Lin', word='short')[0], 400); self.assertEqual(e(new=True, name='<b>', word='long enough')[0], 400)
        for _ in range(5): e(id=self.acc['rosa'], word='wrong one')
        self.assertEqual(e(id=self.acc['rosa'], word='rosa word')[0], 400)      # after five wrong ones it waits
        self.assertNotIn('rosa word', ' '.join(str(tuple(r)) for r in self.s.all('SELECT * FROM account')))

    def test_a_link_works_once_and_ends_what_was_open(self):
        c = accounts.link(self.s, 'Rosa'); self.assertEqual(self.rosa.go('GET', '/live/who/')[0], 404); self.assertEqual(self.out.post('in/enter', dict(code=c, word='a new one'))[0], 200); self.assertEqual(self.out.go('GET', '/live/who/')[0], 200); self.assertEqual(Person(self).post('in/enter', dict(code=c, word='a new one'))[0], 400)

    def test_who_sent_a_file_is_known_by_the_server(self):
        k = dict(body=OTHER.read_bytes() + b'new', Content_Type='application/octet-stream'); st, r = self.ben.post('add?name=b1.jpg&folder=', **k); self.assertEqual(st, 200)
        self.assertEqual(self.sam.post('added', dict(paths=[r['path']], acc=self.acc['sam'], account=self.acc['sam']))[1], {'new': 0, 'waits': False}, 'it is not his, so he hears nothing of it'); i = self.s.one('SELECT id FROM item WHERE path=?', r['path'])[0]; self.assertEqual(self.s.one('SELECT account_id FROM added WHERE id=?', i)[0], self.acc['ben']); self.assertEqual(self.ben.go('GET', '/live/who/')[0], 200)
        self.assertEqual(self.ben.post('add?name=b2.jpg', **{**k, 'Origin': 'http://evil.example'})[0], 400)
        accounts.give(self.s, self.acc['sam'], [i]); self.assertEqual(self.s.one('SELECT account_id FROM added WHERE id=?', i)[0], self.acc['ben'])      # nobody takes a photo over

    def test_the_page_cannot_say_that_it_is_somebody_else(self):
        for k in ('acc', 'account'):
            for p, name in ((self.ben, 'Ben'), (self.out, None)): r = p.post('state', {k: self.acc['rosa']})[1]; self.assertEqual((r['me'], r['mine']), (name, False)); self.assertEqual(p.post('in/state', {k: self.acc['rosa']})[1]['me'], name)

    def test_photos_from_the_phone_belong_to_who_opened_the_door(self):
        with mock.patch.object(door, 'my_address', return_value='127.0.0.1'): u = self.ben.post('door_open', dict(what='add', acc=self.acc['sam']))[1]['url']
        port, path = re.fullmatch(r'http://127\.0\.0\.1:(\d+)(/[\w-]+/)', u).groups(); phone, head = Person(self), {'X-Mementa': 'door', 'Origin': f'http://127.0.0.1:{port}', 'Content-Type': JSON}
        def go(name, body=b'{}', **h):
            c = http.client.HTTPConnection('127.0.0.1', int(port), timeout=20); c.request('POST', path + name, body, {**head, **({'Cookie': phone.cookie} if phone.cookie else {}), **h}); r = c.getresponse(); b = r.read(); c.close(); phone.cookie = (r.getheader('Set-Cookie') or phone.cookie or '').split(';')[0]; return r.status, b
        self.assertEqual(go('hello')[0], 200); b = OTHER.read_bytes() + b'phone'; self.assertEqual(go('add?name=p.jpg', b, Origin='http://evil.example')[0], 400); st, r = go('add?name=p.jpg', b); self.assertEqual(st, 200, r); self.assertEqual(go('added', b'{}', **{'Content-Type': 'text/plain'})[0], 400); self.assertEqual(go('added')[0], 200)
        self.assertEqual([r[0] for r in self.s.all('SELECT a.name FROM added d JOIN account a ON a.id=d.account_id JOIN item i ON i.id=d.id WHERE i.path=?', json.loads(r)['path'])], ['Ben']); self.assertEqual([tuple(r) for r in self.s.all('SELECT i.sees, a.name FROM waits w JOIN item i ON i.id=w.item_id JOIN account a ON a.id=w.account_id')], [('held', 'Ben')]); self.ben.post('in/out'); self.assertRaises(OSError, go, 'hello')

    # ---- one name for a whole group ----
    def test_one_name_for_a_group_and_only_my_photos(self):
        g = next(c for c in self.cards(self.rosa) if c['n'] == 3); self.assertEqual(self.sam.post('who/answer', dict(g=g['id'], a='who', who=self.kate))[0], 400); self.assertFalse(self.s.all('SELECT 1 FROM item_person'))
        self.assertEqual(self.rosa.post('who/answer', dict(g=g['id'], a='who', who=self.kate))[0], 200); self.assertEqual({r[0] for r in self.s.all('SELECT item_id FROM item_person WHERE person_id=?', self.kate)}, {self.i[n] for n in ('r1', 'r2', 'r3')}); self.assertEqual(self.s.one('SELECT DISTINCT said_by FROM item_person')[0], 'Rosa')
        c, = self.cards(self.sam); self.assertEqual(c['ask'], self.kate); self.assertFalse(self.named('s1'))      # a guess is a question, and nothing is written
        self.assertEqual([(f.get('who'), f['how']) for f in self.photo(self.sam, 's1')['faces']], [(self.kate, 'guess')]); self.assertNotIn(self.i['s1'], json.dumps([x for x in site.collect(self.s.db, 'family')[0]['items'].values() if x.get('who')]))
        self.assertEqual(self.rosa.post('who/answer', dict(g=g['id'], a='open'))[0], 200); self.assertFalse(self.s.all('SELECT 1 FROM item_person')); self.assertIsNone(self.cards(self.sam)[0]['ask'])

    def test_faces_out_of_two_peoples_photos_in_one_group(self):
        with quiet(): write.faces(self.s, dict(program='P', faces=[dict(item=f'photos/{n}.jpg', group='1', box=FREE) for n in ('r1', 's1')]))
        g = self.s.one("SELECT id FROM label WHERE system='P'")[0]; c = next(c for c in self.cards(self.rosa) if c['id'] == g); self.assertEqual(c['n'], 1); self.assertEqual(self.rosa.post('who/answer', dict(g=g, a='who', who=self.otto))[0], 200); self.assertIn(self.otto, self.named('r1')); self.assertFalse(self.named('s1'))
        self.assertEqual(self.rosa.post('who/answer', dict(g=g, a='who', who=self.kate))[0], 200); self.assertEqual(list(self.named('r1')), [self.kate]); self.assertIn(g, [c['id'] for c in self.cards(self.sam)])

    def test_not_one_person_and_not_the_family(self):
        two = next(c for c in self.cards(self.rosa) if c['n'] == 3 and faces.kept(self.s, 'parts')[self.s.one('SELECT text FROM label WHERE id=?', c['id'])[0]]); self.assertEqual(self.rosa.post('who/answer', dict(g=two['id'], a='split'))[0], 200); self.assertEqual(sorted(len(g['faces']) for g in faces.waiting(self.s, accounts.mine(self.s, self.acc['rosa']))), [1, 2, 3])
        self.rosa.post('who/answer', dict(g=two['id'], a='open')); self.assertEqual(sorted(len(g['faces']) for g in faces.waiting(self.s, accounts.mine(self.s, self.acc['rosa']))), [3, 3])
        self.rosa.post('who/answer', dict(g=two['id'], a='nobody')); self.assertEqual([f['how'] for f in self.photo(self.rosa, 'r1')['faces']], ['', '', 'none']); self.find(); self.assertEqual(len(self.cards(self.rosa)), 2)      # also after the next search: one with an answer, one without
        st, r = self.rosa.post('who/new', dict(name='Zoe Example', g=two['id'])); self.assertEqual(st, 200); self.assertEqual(len(self.s.all('SELECT 1 FROM item_person WHERE person_id=?', r['id'])), 3); self.assertFalse(self.s.all('SELECT 1 FROM not_them'))

    def test_a_face_that_is_somebody_else(self):
        c = next(c for c in self.cards(self.rosa) if c['n'] == 3); self.assertEqual(self.rosa.post('who/answer', dict(g=c['id'], a='who', who=self.kate, out='0,1,2'))[0], 400); self.assertEqual(self.rosa.post('who/answer', dict(g=c['id'], a='who', who=self.kate, out=str(c['at'][1])))[0], 200)
        self.assertEqual(len(self.s.all('SELECT 1 FROM item_person')), 2); self.assertIn(1, [len(g['faces']) for g in faces.waiting(self.s, accounts.mine(self.s, self.acc['rosa']))])      # it is a question of its own now

    # ---- the faces on an open photo ----
    def test_naming_on_the_photo(self):
        a = self.photo(self.rosa, 'r1'); self.assertEqual([f['how'] for f in a['faces']], ['', '', '']); st, r = self.save(self.rosa, 'r1', do='name', person=self.kate, box=a['faces'][0]['box']); self.assertEqual((st, [f.get('who') for f in r['faces']]), (200, [self.kate, None, None])); self.assertEqual(self.named('r1'), {self.kate: LEFT})
        r = self.save(self.rosa, 'r1', do='name', person=self.kate, box=RIGHT)[1]; self.assertEqual(self.named('r1'), {self.kate: RIGHT}); self.assertEqual(r['faces'][0]['how'], '')      # nobody stands on two faces
        st, r = self.save(self.rosa, 'r1', do='name', name='Zoe Example', box=MIDDLE); self.assertEqual(st, 200); self.assertEqual(self.named('r1')[r['new']['id']], MIDDLE); self.assertEqual(self.save(self.rosa, 'r2', do='name', name='zoe example', box=MIDDLE)[1].get('new'), None)      # the same Zoe
        self.rosa.post('tap/undo', dict(item=self.i['r1'])); self.assertEqual(set(self.named('r1')), {self.kate}); self.assertEqual(len(self.named('r2')), 1)      # Zoe stays: she is on another photo

    def test_a_face_that_was_missed(self):
        r = self.save(self.rosa, 'r1', do='name', person=self.otto, box=FREE)[1]; f = next(f for f in r['faces'] if f.get('who') == self.otto); self.assertTrue(f['add']); self.assertEqual(len(r['faces']), 4); self.find(); self.assertEqual(len(self.photo(self.rosa, 'r1')['faces']), 4)
        r = self.save(self.rosa, 'r1', do='gone', box=FREE)[1]; self.assertEqual(len(r['faces']), 3); self.assertFalse(self.named('r1'))

    def test_a_name_taken_off_is_not_offered_again(self):
        self.save(self.rosa, 'r1', do='name', person=self.kate, box=LEFT); self.assertEqual(self.photo(self.rosa, 'r2')['faces'][0]['how'], 'guess'); r = self.save(self.rosa, 'r2', do='off', box=LEFT)[1]; self.assertEqual(r['faces'][0]['how'], ''); self.find(); self.assertEqual(self.photo(self.rosa, 'r2')['faces'][0]['how'], '')
        r = self.save(self.rosa, 'r3', do='right')[1]; self.assertEqual((r['faces'][0]['how'], self.named('r3')), ('yes', {self.kate: LEFT})); self.assertEqual(self.photo(self.rosa, 'r1')['faces'][0]['how'], 'yes')
        r = self.save(self.rosa, 'r1', do='none', box=LEFT)[1]; self.assertEqual(r['faces'][0]['how'], 'none'); self.assertFalse(self.named('r1'))

    def test_two_windows(self):
        old = self.photo(self.rosa, 'r1')['mark']; self.save(self.rosa, 'r1', do='name', person=self.kate, box=LEFT); st, r = self.rosa.post('tap/save', dict(item=self.i['r1'], mark=old, do='name', person=self.otto, box=LEFT)); self.assertEqual(st, 200); self.assertIn('somewhere else', r['wrong']); self.assertEqual(list(self.named('r1')), [self.kate])

    def test_what_the_page_may_not_send(self):
        ok = dict(do='name', person=self.kate, box=LEFT)
        for k in (dict(box=[0, 0, 2, 1]), dict(box=[-.1, 0, .1, .1]), dict(box=[.95, 0, .1, .1]), dict(box=[0, 0, 0, 0]), dict(box=['0', 0, .1, .1]), dict(box=[True, 0, .1, .1]), dict(box=None), dict(box=[.1, .1]), dict(person='nobody'), dict(person=None), dict(name='X'), dict(person=None, name='<i>x'), dict(person=None, name='42'), dict(person=None, name='a\x07b'), dict(do='other'), dict(do='none'), dict(person=[self.kate])): self.assertEqual(self.save(self.rosa, 'r1', **{**ok, **k})[0], 400, k)
        self.assertEqual(self.rosa.post('tap/save', body=b'{"item": "%s", "box": [NaN, 0, 0.1, 0.1]}' % self.i['r1'].encode())[0], 400); self.assertFalse(self.s.all('SELECT 1 FROM item_person'))
        self.say(dict(do='hold', id=self.kate)); self.assertEqual(self.save(self.rosa, 'r1', **ok)[0], 400); self.assertNotIn(self.kate, json.dumps(self.rosa.post('tap/state')[1]))

    def test_a_hidden_photo_asks_nothing(self):
        self.say(dict(do='hold', id=self.i['r1'])); self.assertEqual(self.rosa.post('tap/photo', dict(item=self.i['r1']))[0], 400); self.assertNotIn(self.i['r1'], json.dumps(self.rosa.post('who/state')[1])); self.assertEqual({c['n'] for c in self.cards(self.rosa)}, {2})

    def test_forget_throws_it_all_away(self):
        self.save(self.rosa, 'r1', do='name', person=self.kate, box=LEFT); faces.forget(self.s); self.assertFalse(pathlib.Path(faces.keep(self.s)).exists()); self.assertEqual(self.cards(self.rosa), []); self.assertEqual(self.photo(self.rosa, 'r1')['faces'][0]['who'], self.kate); self.assertEqual(self.photo(self.rosa, 'r2')['faces'], [])

    def test_the_search_starts_after_an_upload_only_with_a_yes(self):
        with mock.patch.object(tools, 'ready', return_value=True), mock.patch.object(faces, 'find') as f:
            def add(n): r = self.ben.post(f'add?name={n}.jpg&folder=', body=PHOTO.read_bytes() + n.encode())[1]; self.ben.post('added', dict(paths=[r['path']])); [t.join(5) for t in threading.enumerate() if 'go' in t.name]
            with quiet(): command.allow(self.s, 'faces', 'no', 'Rosa')
            add('n1'); f.assert_not_called()
            with quiet(): command.allow(self.s, 'faces', 'yes', 'Rosa')
            add('n2'); f.assert_called()

    # ---- what a fresh reader found ----
    def serve_once(self):
        """mementa.py serve, without the serving -> what it says"""
        out = io.StringIO()
        with mock.patch.object(live, 'run') as r, mock.patch.object(sys, 'argv', ['mementa.py', '-a', self.a, 'serve']), contextlib.redirect_stdout(out): command.main()
        r.assert_called_once(); return out.getvalue()

    def test_the_pages_of_an_older_version_are_made_again(self):
        d = pathlib.Path(self.a, 'site'); data = d / 'data.js'; old = data.read_text('utf-8').replace('"who":', '"labels":["group 3"],"who":') + '//group 3'; data.write_text(old, 'utf-8'); (d / '.version').unlink(missing_ok=True); self.serve_once(); self.assertNotIn('group 3', data.read_text('utf-8'))
        was = data.stat().st_mtime_ns; self.serve_once(); self.assertEqual(data.stat().st_mtime_ns, was)      # once is enough
        (d / '.version').write_text('another', 'utf-8'); self.serve_once(); self.assertNotEqual(data.stat().st_mtime_ns, was); self.assertEqual(self.out.go('GET', '/.version')[0], 404)

    def test_a_copy_of_an_older_version_is_told_about(self):
        with self.s.change('a copy, as the older version wrote it down') as ch: ch.add('setting', id='web copy', value='2026-12-30 10:00:00', said_by='Rosa')
        def status():
            with contextlib.redirect_stdout(io.StringIO()) as o: command.status(self.s)
            return o.getvalue()
        self.assertIn('Make it again', status())
        with quiet(): command.host(self.s, self.a, self.t + '/copy', 'Rosa')
        self.assertNotIn('Make it again', status())

    def left(self):
        """everything of the program that is still somewhere in the archive"""
        self.s.db.execute('PRAGMA wal_checkpoint'); l = [f'history: {r["tbl"]}' for r in self.s.all("SELECT * FROM change_row WHERE tbl IN ('item_label', 'label', 'not_them')")]
        l += [f'{t}' for t in ('label', 'item_label', 'not_them') if self.s.one(f'SELECT count(*) FROM {t}')[0]] + [f'file {f}' for f in ('.measured',) if pathlib.Path(faces.keep(self.s)).exists()]
        b = pathlib.Path(self.a, 'archive.sqlite').read_bytes(); return l + [f'in the file: {x}' for x in (json.dumps(MIDDLE), json.dumps(RIGHT)) if x.encode() in b]

    def test_a_yes_that_is_taken_back(self):
        g = next(c for c in self.cards(self.rosa) if c['n'] == 3); self.rosa.post('who/answer', dict(g=g['id'], a='who', who=self.kate)); self.save(self.rosa, 'r1', do='none', box=RIGHT); self.save(self.rosa, 'r1', do='name', person=self.otto, box=MIDDLE); self.save(self.rosa, 'r1', do='off', box=MIDDLE); self.assertTrue(self.left())
        number = self.s.one('SELECT max(id) FROM change')[0]
        with quiet(): command.allow(self.s, 'faces', 'no', 'Rosa')
        self.assertEqual(self.left(), []); self.assertFalse(faces.allowed(self.s)); self.assertEqual(faces.waiting(self.s), []); self.assertEqual(self.cards(self.rosa), []); self.assertEqual(self.rosa.post('state')[1]['waits']['faces'], 0); self.assertEqual(self.photo(self.rosa, 'r2')['faces'], [dict(box=LEFT, who=self.kate, how='yes', add=True)])
        for n in range(self.s.one('SELECT max(id) FROM change')[0], 0, -1):
            with contextlib.suppress(Stop), quiet(): self.s.undo(n)
        self.assertEqual(self.left(), []); self.assertFalse(faces.allowed(self.s)); self.assertGreater(number, 0)

    def test_forget_is_a_no_too(self):
        with quiet(), mock.patch.object(sys, 'argv', ['mementa.py', '-a', self.a, 'faces', 'forget']): command.main()
        self.assertFalse(faces.allowed(self.s)); self.assertEqual(self.left(), []); self.assertRaises(Stop, faces.find, self.s)

    def test_an_undone_yes_is_a_no(self):
        n = self.s.one("SELECT max(id) FROM change WHERE why LIKE '%said yes to faces%'")[0]
        with quiet(), mock.patch.object(sys, 'argv', ['mementa.py', '-a', self.a, 'undo', str(n)]): command.main()
        self.assertFalse(faces.allowed(self.s)); self.assertEqual(self.left(), [])

    def test_a_no_while_the_program_is_at_work(self):
        def work(*a, **k):
            faces.forget(self.s, 'Rosa') if 'by' in faces.forget.__code__.co_varnames else command.allow(self.s, 'faces', 'no', 'Rosa'); pathlib.Path(faces.keep(self.s)).mkdir(parents=True, exist_ok=True); pathlib.Path(faces.keep(self.s), 'x.npy').write_bytes(b'x'); return [dict(faces=[dict(item=self.i['r1'], box=LEFT)], like=[], alike={})]
        with mock.patch.object(tools, 'need'), mock.patch.object(tools, 'helper', work), quiet(): self.assertRaises(Stop, faces.find, self.s, lambda *_: 0)
        self.assertEqual(self.left(), [])

    def test_made_up_accounts_do_not_empty_the_limit(self):
        for _ in range(5): self.out.post('in/enter', dict(id=self.acc['rosa'], word='wrong one'))
        for n in range(1100):
            with contextlib.suppress(Stop): accounts.enter(self.s, f'made-up {n}', 'x')
        self.assertIn('wait a minute', self.out.post('in/enter', dict(id=self.acc['rosa'], word='rosa word'))[1].get('error', '')); self.assertEqual(list(accounts.wrong), [self.acc['rosa']])

    def test_a_name_that_somebody_took_gets_no_photos(self):
        p = Person(self); self.assertEqual(p.post('in/enter', dict(new=True, name='Grandma', word='not grandma'))[0], 200); (pathlib.Path(self.a, 'originals/photos/g.jpg')).write_bytes(PHOTO.read_bytes() + b'g')
        def do(*a):
            with contextlib.redirect_stdout(io.StringIO()) as o, mock.patch.object(sys, 'argv', ['mementa.py', '-a', self.a, *a]):
                try: command.main()
                except (Stop, SystemExit) as e: return f'stopped {e}' + o.getvalue()
            return o.getvalue()
        count = lambda: self.s.one("SELECT count(*) FROM added d JOIN account a ON a.id=d.account_id WHERE a.name='Grandma'")[0]
        for a in (('add', '--by', 'Grandma'), ('add', '--by', 'grandma'), ('account', 'Grandma', '--photos', 'all')): do(*a); self.assertEqual(count(), 0, a)
        self.assertEqual(p.go('GET', '/live/who/')[0], 404); self.assertIn('--yes', do('account')); do('account', 'Grandma', '--yes'); do('account', 'Grandma', '--photos', 'photos'); self.assertGreater(count(), 0)
        q = Person(self); q.post('in/enter', dict(new=True, name='Lin', word='not lin at all')); self.assertEqual(q.post('in/state')[1]['me'], 'Lin'); do('account', 'Lin'); self.assertEqual(q.post('in/state')[1]['me'], None)      # a link for the real one ends it

    def test_another_page_in_the_browser_reads_nothing(self):
        m = next(p.name for p in pathlib.Path(self.a, 'site/m').iterdir()); wrong = []
        for who in (self.out, self.rosa):
            for path in ('', 'index.html', 'data.js', 'site.js', 'site.css', 'm/' + m, 'live/', 'live/live.js', 'live/people/', 'live/who/', 'live/who/who.js', 'live/tap/tap.js', 'live/pets/', 'live/house/', 'nothing'):
                own_ = who.go('GET', '/' + path)[0]
                for s in ('cross-site', 'same-site', 'strange'):
                    for mode, dest in (('no-cors', 'script'), ('no-cors', 'image'), ('cors', 'empty'), ('navigate', 'iframe'), ('navigate', 'embed')):
                        for m_ in ('GET', 'HEAD'):
                            if who.go(m_, '/' + path, Sec_Fetch_Site=s, Sec_Fetch_Mode=mode, Sec_Fetch_Dest=dest) != (403, b''): wrong.append((path, s, mode, dest))
                    if who.go('GET', '/' + path, Sec_Fetch_Site=s, Sec_Fetch_Mode='navigate', Sec_Fetch_Dest='document')[0] != own_: wrong.append((path, 'a link'))      # a link opens the page
                for s in ('same-origin', 'none'):
                    if who.go('GET', '/' + path, Sec_Fetch_Site=s, Sec_Fetch_Mode='no-cors', Sec_Fetch_Dest='script')[0] != own_: wrong.append((path, s))
        self.assertEqual(wrong, [])

    def test_every_answer_is_for_these_pages_only(self):
        for path, h in (('', {}), ('data.js', {}), ('live/', {}), ('nothing', {}), ('data.js', dict(Sec_Fetch_Site='cross-site')), ('data.js', dict(Range='bytes=0-3'))):
            c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=20); c.request('GET', '/' + path, headers={k.replace('_', '-'): v for k, v in h.items()}); r = c.getresponse(); r.read(); c.close(); self.assertEqual(r.headers.get_all('Cross-Origin-Resource-Policy'), ['same-origin'], path)
        d = door.Door(self.w, 'add', [], ip='127.0.0.1'); self.addCleanup(d.close)
        for site_, mode, dest, want_ in (('none', 'navigate', 'document', 200), ('cross-site', 'navigate', 'document', 200), ('cross-site', 'no-cors', 'script', 403)):
            c = http.client.HTTPConnection('127.0.0.1', d.port, timeout=20); c.request('GET', f'/{d.secret}/', headers={'Sec-Fetch-Site': site_, 'Sec-Fetch-Mode': mode, 'Sec-Fetch-Dest': dest}); r = c.getresponse(); r.read(); c.close(); self.assertEqual((r.status, r.getheader('Cross-Origin-Resource-Policy')), (want_, 'same-origin'), site_ + dest)

    def test_the_words_are_true(self):
        read = lambda f: re.sub(r'\s+', ' ', (ROOT / f).read_text('utf-8')); never = 'The program never writes a name by itself'
        for f in ('README.md', 'docs/FACES.md') + (('page/index.html', 'page/where.html') if (ROOT / 'page').exists() else ()):
            t = read(f); self.assertIn(never, t, f); self.assertIn('also add a name to a photo', t, f)
            for w in ('only when that person', 'until that person says yes', 'nobody else is asked'): self.assertNotIn(w, t, f)
        for f in ('README.md', 'docs/FACES.md') + (('page/index.html',) if (ROOT / 'page').exists() else ()): self.assertIn('only with samples. ', read(f), f); self.assertIn('the order of the likely names, was also measured with the films and photos of one family', read(f), f)
        if (ROOT / 'page').exists(): t = read('page/where.html'); self.assertIn('how many groups of faces wait for whom', t); self.assertIn('taken from the internet for research', t)
        t = read('START.md'); self.assertIn('This includes children and guests.', t); self.assertIn('Never go back to an older Mementa', t); self.assertIn('make that copy again', t); self.assertIn('make the copy again', read('docs/HOST.md'))
        t = read('mementa/live-pages/live.js'); self.assertIn('You stay signed in until you press', t); self.assertIn("top_(I.me || 'Sign in')", t)

    def test_nothing_is_sent_anywhere(self):
        for f in ('live-pages/tap.js', 'live-pages/who.js', 'accounts.py', 'tap.py', 'faces.py'): self.assertNotRegex(re.sub(r'http://(127\.0\.0\.1|www\.w3\.org)', '', (ROOT / 'mementa' / f).read_text('utf-8')), r'https?://[a-z]', f)


if __name__ == '__main__':
    unittest.main()
