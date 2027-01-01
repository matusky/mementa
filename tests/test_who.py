"""Who is this: what one calls the other, who a face may be, and the page that asks. Everybody here is made up; the two pictures only stand for a picture. No tool and no model is used."""
import contextlib, http.client, io, json, os, pathlib, sys, tempfile, threading, unittest
from unittest import mock
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_all import ROOT, command
from mementa import accounts, faces, live, serve, tools, who, write
from mementa.guess import Guess
from mementa.relations import Kin
quiet = lambda: contextlib.redirect_stdout(io.StringIO())
PARENTS = [l.split() for l in ('ada otto', 'ada vera', 'me ada', 'me karl', 'ruth otto', 'ruth vera', 'nils ruth', 'nils max', 'frida ruth', 'frida max', 'jan ruth', 'jan max', 'kid me', 'kid lea', 'half karl', 'half ina', 'stepkid sven', 'son greta')]
PARTNERS = [l.split() for l in ('ada karl', 'ruth max', 'otto vera', 'me lea', 'karl ina', 'ada sven')]
SEX = dict(ada='F', otto='M', vera='F', me='M', karl='M', ruth='F', nils='M', max='M', frida='F', jan='M', kid='F', lea='F', half='F', ina='F', stepkid='M', sven='M', greta='F', son='M', stranger='M')
KIN = Kin(PARENTS, PARTNERS, SEX, [('greta', 'cousin', 'ada')], {('me', 'otto'): 'Opa'}, {i: i.title() for i in SEX}, {i: i.title() + ' Example' for i in SEX})


class Relations(unittest.TestCase):
    def test_the_large_name(self):
        for x, name in dict(otto='Opa', ruth='Aunt Ruth', max='Uncle Max', nils='Nils', half='Half', kid='Kid', lea='Lea', greta='Greta', vera='Vera Example', stranger='Stranger Example').items(): self.assertEqual(KIN.call('me', x), name, x)

    def test_the_small_line(self):
        for x, line in dict(otto="your mother's father", max="Aunt Ruth's husband", nils="your cousin, Aunt Ruth's son", greta="your mother's cousin", son="your second cousin, Greta's son", stranger=None, me='you').items(): self.assertEqual(KIN.line('me', x), line, x)

    def test_step_and_two_marriages(self):
        self.assertEqual([KIN.word('me', x) for x in ('ina', 'sven', 'half', 'stepkid')], ['stepmother', 'stepfather', 'half-sister', 'stepbrother'])

    def test_a_missing_parent(self):      # one parent on record, and her husband: he may be the father, so nobody says "stepfather"; a sister is not called a half-sister
        k = Kin([('me', 'mum'), ('ann', 'mum')], [('mum', 'bob')], dict(mum='F', bob='M', ann='F'), full=dict(mum='Mum Example', bob='Bob Example', ann='Ann Example')); self.assertEqual((k.word('me', 'bob'), k.word('me', 'ann')), ("mother's husband", 'sister'))

    def test_only_i_know_that_word(self):
        self.assertEqual([x for x in SEX if KIN.asks('me', x)], ['ada', 'vera', 'karl', 'ina', 'sven'])

    def test_a_name_that_is_a_word_already(self):
        k = Kin([('me', 'mum'), ('mum', 'gran'), ('will', 'gran')], [], dict(will='M'), full=dict(will='Uncle Will'), first=dict(will='Uncle')); self.assertEqual(k.call('me', 'will'), 'Uncle Will')

    def test_from_the_other_side(self):
        self.assertEqual((KIN.word('kid', 'ruth'), KIN.word('ada', 'greta'), KIN.word('greta', 'ada')), ('great-aunt', 'first cousin', 'first cousin'))


class Guessing(unittest.TestCase):
    CHRISTMAS = dict(like={}, here=['ruth', 'max', 'nils', 'frida'], beside=['ruth', 'max', 'nils', 'frida'], year=1986)

    def test_the_third_child(self):
        r = Guess(KIN).rank(self.CHRISTMAS, list(SEX)); self.assertEqual(r[0][0], 'jan'); self.assertEqual(r[0][2], ['his parents and brothers and sisters are in this film']); self.assertGreater(r[0][1], r[1][1] + 1)

    def test_who_is_beside_the_face_is_not_the_face(self):
        r = Guess(KIN).rank(self.CHRISTMAS, list(SEX)); self.assertEqual({x for x, s, _ in r[-4:]}, {'ruth', 'max', 'nils', 'frida'}); self.assertEqual(len(r), len(SEX))

    def test_a_like_face_goes_before_the_family(self):
        self.assertEqual(Guess(KIN).rank(dict(self.CHRISTMAS, like=dict(kid=.8, half=.1)), list(SEX))[0][0], 'kid')

    def test_the_name_under_the_picture(self):
        c = dict(like={}, here=['half', 'ruth'], beside=['ruth'], photo=True); g = Guess(KIN); self.assertEqual({x for x, _, _ in g.rank(c, list(SEX))[-2:]}, {'ruth', 'half'}); r = g.rank(dict(c, named=['half']), list(SEX))[0]; self.assertEqual(r[0], 'half'); self.assertIn('is named for this photo', r[2][0])


class Page(unittest.TestCase):
    """Ada and her sister Ruth, Ruth's husband Max and their three children; a photo of 1986 with a face that nobody has named"""
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.a = t.name + '/archive'
        env = mock.patch.dict(os.environ, MEMENTA_TOOLS=t.name + '/no-tools'); env.start(); self.addCleanup(env.stop)
        with quiet(): self.s = command.new(self.a, 'The Examples')
        self.addCleanup(lambda: self.s.db.close()); d = pathlib.Path(self.a, 'originals/photos'); d.mkdir(parents=True, exist_ok=True)
        for n, f in dict(a='1874 08396.jpg', b='1928 3a46870.jpg').items(): (d / (n + '.jpg')).write_bytes((ROOT / 'example/photos/prints' / f).read_bytes())
        person = lambda n: {'do': 'person', 'as': '@' + n, 'name': n.title() + ' Example', 'living': 'yes'}
        names = ('me', 'ada', 'otto', 'vera', 'ruth', 'max', 'nils', 'frida', 'jan', 'young'); born = dict(me=1978, ruth=1952, jan=1980, young=2001)
        with quiet():
            command.add(self.s, self.a)
            write.run(self.s, dict(said_by='Rosa', records=[person(n) for n in names] + [dict(do='sex', person='@' + n, value=SEX.get(n, 'M')) for n in names] + [dict(do='fact', person='@' + c, kind='parent', other='@' + p) for c, p in PARENTS if c in names and p in names] + [dict(do='fact', person='@ruth', kind='partner', other='@max')]
                + [dict(do='fact', person='@' + n, kind='birth', date=str(y)) for n, y in born.items()] + [dict(do='item', item='photos/a.jpg', date='1986-12-25', title='Christmas')] + [{'do': 'in', 'item': 'photos/a.jpg', 'person': '@' + n, 'box': [.1 * k, .1, .08, .1]} for k, n in enumerate(('ruth', 'max', 'nils', 'frida'))]))
            write.faces(self.s, dict(program='P', faces=[dict(item='photos/a.jpg', group='1', box=[.6, .1, .1, .1]), dict(item='photos/b.jpg', group='1', box=[.3, .1, .2, .2]), dict(item='photos/b.jpg', group='2', box=[.7, .1, .1, .1])]))
            command.build(self.s, self.a)
        self.id = {r['name'].split()[0].lower(): r['id'] for r in self.s.all('SELECT * FROM person')}
        self.w = live.Work(self.a, lambda *_: 0, say=lambda *_: 0); self.w.data = json.loads(pathlib.Path(self.a, 'site/data.js').read_text('utf-8')[len('window.FAMILY='):].rstrip().rstrip(';'))
        s = serve.Server(('127.0.0.1', 0), live.handler(self.w)); threading.Thread(target=s.serve_forever, daemon=True).start(); self.addCleanup(s.server_close); self.addCleanup(s.shutdown); self.port = s.server_port
        i = accounts.make(self.s, 'Me Example', self.id['me'], 'six letters'); accounts.give(self.s, i, [r[0] for r in self.s.all('SELECT id FROM item')]); self.cookie = f"mementa-{self.port}={self.w.sign_in(dict(id=i, word='six letters'))[1]}"      # she added both photos

    def ask(self, method, path, body=None, **h):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=20); c.request(method, path, body, h); r = c.getresponse(); b = r.read(); c.close(); return r.status, b
    def post(self, name, /, me='me', key=None, **o):
        st, b = self.ask('POST', f"/live/{'who' if me == 'me' else 'people'}/{name}", json.dumps(dict(o, me=self.id.get(me, me))).encode(), **{'X-Mementa': key or self.w.key, 'Origin': f'http://127.0.0.1:{self.port}', 'Content-Type': 'application/json', 'Cookie': self.cookie}); return st, json.loads(b or b'{}')
    def group(self, n=2): return self.s.one('SELECT l.id FROM label l JOIN item_label x ON x.label_id=l.id WHERE l.person_id IS NULL GROUP BY l.id HAVING count(*)=?', n)[0]
    def people(self, r): return {p['id']: p for p in r['people']}

    def test_the_page_and_its_key(self):
        for p in ('', 'who.js', 'who.css'): self.assertEqual(self.ask('GET', '/live/who/' + p, Cookie=self.cookie)[0], 200, p)
        self.assertIn(self.w.key.encode(), self.ask('GET', '/live/who/', Cookie=self.cookie)[1]); self.assertEqual(self.post('state', key='x')[0], 403); self.assertEqual(self.post('look')[0], 400); self.assertEqual(self.post('take_back')[0], 400)

    def test_a_key_of_other_letters_gets_an_answer(self):
        self.assertEqual(self.post('state', key='\xe9')[0], 403)

    def test_two_of_one_name(self):
        self.post('new', name='Otto E. Example, the second'); self.post('name', person=self.id['otto'], call='', full='Otto E. Example'); r = self.people(self.post('state', me='name:A Friend')[1])
        self.assertTrue(r[self.id['otto']]['hint'].endswith("'s father"), r[self.id['otto']])

    def test_first_it_asks_who_looks(self):
        self.assertTrue(self.post('state', me='')[1]['whoami']); self.assertFalse(self.post('state')[1]['whoami']); r = self.post('state', me='name:A Friend')[1]; self.assertFalse(r['whoami']); self.assertEqual(self.people(r)[self.id['ruth']]['call'], 'Ruth Example'); self.assertEqual(self.post('answer', me='', g=self.group(), a='unknown')[0], 400)

    def test_christmas(self):
        r = self.post('state')[1]; c = next(c for c in r['cards'] if c['id'] == self.group()); self.assertEqual(c['top'][0], [self.id['jan'], ['his parents and brothers and sisters are in this photo']]); self.assertTrue(c['strong'])
        self.assertEqual({c['top'][n][0] for n in range(len(c['top']))} & {self.id[n] for n in ('ruth', 'max', 'nils', 'frida', 'young')}, set())
        offered = {t[0] for t in c['top']} | {r['people'][n]['id'] for n in c['rest']}; self.assertEqual(offered, {self.id[n] for n in ('me', 'ada', 'otto', 'vera', 'jan')})      # not yet born, or seen beside the face: the page shows them last, under a button
        p = self.people(r); self.assertEqual((p[self.id['ruth']]['call'], p[self.id['ruth']]['line']), ('Aunt Ruth', "your mother's sister")); self.assertEqual(len(p[self.id['ruth']]['pics'][0][0]), 5); self.assertEqual(p[self.id['jan']]['pics'], [])
        self.assertEqual(self.s.one('SELECT count(*) FROM item_person')[0], 4)      # looking names nobody

    def test_an_answer_and_back(self):
        g = self.group(); st, r = self.post('answer', g=g, a='who', who=self.id['jan']); self.assertEqual((st, r['answers'][g]), (200, ['who', self.id['jan']])); self.assertEqual(self.s.one('SELECT count(*) FROM item_person WHERE person_id=? AND said_by=?', self.id['jan'], 'Me Example')[0], 2)
        r = self.post('answer', g=g, a='who', who=self.id['ada'])[1]; self.assertEqual(r['answers'][g][1], self.id['ada']); self.assertEqual(self.s.one('SELECT count(*) FROM item_person WHERE person_id=?', self.id['jan'])[0], 0)
        r = self.post('answer', g=g, a='open')[1]; self.assertEqual(r['answers'], {}); self.assertEqual(len(faces.waiting(self.s)), 2); self.post('answer', g=g, a='unknown'); self.assertEqual(len(faces.waiting(self.s)), 1)
        self.assertEqual(self.post('answer', g='no', a='unknown')[0], 400); self.assertEqual(self.post('answer', g=self.group(1), a='who')[0], 400)

    def test_a_face_that_is_somebody_else(self):
        g = self.group(); self.post('answer', g=g, a='who', who=self.id['jan'], out='1'); self.assertEqual([r['path'] for r in self.s.all('SELECT i.path FROM item_person x JOIN item i ON i.id=x.item_id WHERE x.person_id=?', self.id['jan'])], ['photos/a.jpg'])

    def test_somebody_new(self):
        g = self.group(); st, r = self.post('new', name='Greta Example', word='cousin', of=self.id['ada'], g=g); i = r['id']; self.assertEqual(st, 200); self.assertEqual(self.people(r)[i]['line'], "your mother's cousin"); self.assertEqual(r['answers'][g], ['who', i]); self.assertIn(i, r['added'])
        self.assertEqual([tuple(x) for x in self.s.all('SELECT person_id, word, other_id FROM told_kin')], [(i, 'cousin', self.id['ada'])]); self.assertEqual(self.s.one('SELECT count(*) FROM person')[0], 11); self.assertFalse(self.s.all('SELECT 1 FROM fact WHERE person_id=?', i))
        self.assertEqual(self.post('new', name='greta example')[0], 400); self.assertEqual(self.post('new', name='X', word='cousin')[0], 400); self.assertEqual(self.post('new', name=' ')[0], 400)
        st, r = self.post('back', person=i); self.assertEqual(st, 200); self.assertNotIn(i, self.people(r)); self.assertEqual(r['answers'], {}); self.assertEqual(self.s.one('SELECT count(*) FROM person')[0], 10); self.assertEqual(self.post('back', person=self.id['ada'])[0], 400)

    def test_only_a_name(self):
        r = self.post('new', name='Somebody')[1]; self.assertIsNone(self.people(r)[r['id']]['line'])

    def test_a_child_goes_into_the_tree(self):
        r = self.post('new', name='Mia Example', word='daughter', of=self.id['me'])[1]; self.assertEqual(self.people(r)[r['id']]['line'], 'your daughter'); self.assertEqual(self.s.one("SELECT other_id FROM fact WHERE person_id=? AND kind='parent'", r['id'])[0], self.id['me']); self.assertEqual(self.post('new', name='Third', word='father', of=self.id['jan'])[0], 400)

    def test_names(self):
        r = self.post('name', person=self.id['otto'], call='Opa', full='Otto E. Example')[1]; p = self.people(r)[self.id['otto']]; self.assertEqual((p['call'], p['full'], p['line']), ('Opa', 'Otto E. Example', "your mother's father"))
        self.assertEqual(self.people(self.post('state', me='nils')[1])[self.id['otto']]['call'], 'Otto E. Example')      # the word belongs to one person only
        self.assertEqual(self.people(self.post('name', person=self.id['otto'], call='', full='Otto E. Example')[1])[self.id['otto']]['call'], 'Otto E. Example')

    def test_a_short_question(self):
        q = {x['id']: x['text'] for x in self.post('state')[1]['ask']}; k = 'call-' + self.id['vera']; self.assertIn("What do you call Vera Example, your mother's mother?", q[k]); r = self.post('say', q=k, text='Oma')[1]; self.assertEqual(self.people(r)[self.id['vera']]['call'], 'Oma'); self.assertNotIn(k, [x['id'] for x in r['ask']])

    def test_two_who_are_there_already(self):
        self.post('new', name='Bo Example'); b = self.s.one("SELECT id FROM person WHERE name='Bo Example'")[0]; self.assertEqual(self.people(self.post('tie', person=b, word='friend', of=self.id['me'])[1])[b]['line'], 'your friend'); self.assertEqual(self.post('tie', person=b, word='cousin', of=b)[0], 400)

    def test_nobody_held_is_shown(self):
        write.run(self.s, dict(said_by='Rosa', records=[dict(do='hold', id=self.id['jan'])])); self.assertNotIn(self.id['jan'], json.dumps(self.post('state')[1]))

    def test_how_alike_is_kept(self):
        command.allow(self.s, 'faces', 'yes', 'Rosa'); i, j = (self.s.one('SELECT id FROM item WHERE path=?', f'photos/{n}.jpg')[0] for n in 'ab')
        with mock.patch.object(tools, 'need'), mock.patch.object(tools, 'helper', return_value=[dict(faces=[dict(item=j, box=[.5, .5, .1, .1])], like=[], alike={self.id['otto']: .9, self.id['jan']: .1})]): os.makedirs(faces.keep(self.s)); faces.find(self.s, lambda *_: 0)
        g = next(q for q in faces.waiting(self.s) if q['alike']); c = next(c for c in self.post('state')[1]['cards'] if c['id'] == g['label']); self.assertEqual(c['top'][0][0], self.id['otto']); self.assertEqual(c['top'][0][1][0], 'the face looks alike')


if __name__ == '__main__':
    unittest.main()
