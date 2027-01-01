"""The page "Hidden photos": what it lists, the way out and back, and that no folder of pages knows of it. The people and the words here are made up."""
import json, os, pathlib, re, unittest
from unittest import mock
import test_more
from test_more import OTHER, PHOTO, command, quiet
from mementa import check, door, held, live, site
from mementa.dates import say
from mementa.store import Stop

FILM = test_more.ROOT / 'example/films/1909 Fort Myer.mp4'
SECRET = ('zebrafish', 'quokkaland', 'narwhal')      # the title, the place and the note of what is held back


class Held(test_more.Archive):
    serve, ask, post = test_more.Pages.serve, test_more.Pages.ask, test_more.Pages.post

    def setUp(self):
        super().setUp(); self.open = self.put('photos/a.jpg', PHOTO.read_bytes()); self.max = self.person('Max Example')
        self.say({'do': 'item', 'item': self.open, 'date': '1964-07-14', 'place': 'The lake'}, {'do': 'in', 'item': self.open, 'person': self.max}, {'do': 'story', 'title': 'The boat', 'text': 'It was red.', 'items': [self.open]})
    def secret(self):
        """a photo and a film with all that can hang on them, held back"""
        i, f = self.put('photos/zebrafish.jpg', OTHER.read_bytes()), self.put('films/narwhal.mp4', FILM.read_bytes())
        self.say({'do': 'place', 'name': 'Quokkaland', 'lat': 46.7, 'lon': 7.7}, {'do': 'item', 'item': i, 'title': 'The zebrafish', 'note': 'A narwhal', 'date': '1964-07-14', 'place': 'Quokkaland'}, {'do': 'item', 'item': f, 'date': '1971', 'title': 'Narwhal'}, {'do': 'in', 'item': i, 'person': self.max},
                 {'do': 'hold', 'id': i}, {'do': 'hold', 'id': f}); return i, f
    def page(self):
        with quiet(): command.build(self.s, self.a)
        self.w = live.Work(self.a, lambda s, a: None, say=lambda *_: 0); self.h = self.serve(live.handler(self.w))
    def folder(self, to, **k):
        """every file of a finished folder: its name and what is in it"""
        out = pathlib.Path(self.t, to); site.build(self.s.db, self.a, str(out), say=lambda *_: 0, **k); return {str(p.relative_to(out)): p.read_bytes() for p in out.rglob('*') if p.is_file()}
    def days(self): return [(g['day'], g['says'], [x['id'] for x in g['files']]) for g in held.see(self.s)['days']]

    def test_the_folder_of_the_family_is_the_same_with_and_without_held_photos(self):
        ways = [('site', {}), ('web', dict(host=True)), ('one', dict(host=True, me=self.max))]
        with mock.patch.object(site.time, 'strftime', return_value='2026-12-31'):
            before = {n: self.folder(n + '-1', **k) for n, k in ways}; ids = self.secret(); after = {n: self.folder(n + '-2', **k) for n, k in ways}
            for n, _ in ways:
                self.assertEqual(sorted(before[n]), sorted(after[n]), n)
                for f in before[n]: self.assertEqual(before[n][f], after[n][f], f'{n}: {f}')
                for f, b in after[n].items():
                    for w in (*SECRET, *ids): self.assertNotIn(w, f.lower()); self.assertNotIn(w.encode(), b.lower(), f)
            self.assertEqual(check.pages(self.a, self.t + '/web-2'), []); held.release(self.s, list(ids), 'Rosa'); now = self.folder('web-3', host=True)      # the test can see them when they are open
            for w in (*SECRET, *ids): self.assertIn(w.encode(), now['data.js'].lower())

    def test_no_folder_of_pages_has_a_word_of_the_page(self):
        self.secret(); self.page()
        for d in (site.WEB, self.a + '/site'):
            for p in pathlib.Path(d).rglob('*'):
                if p.suffix in ('.js', '.html', '.css', '.svg'): self.assertNotRegex(p.read_text('utf-8'), r'(?i)\bheld\b|data-more', p)
        st, b, _ = self.ask(self.h, 'GET', '/'); self.assertEqual(st, 200); self.assertIn(b'live/#held', b)      # only the page that this computer gives has the link
        more = re.search(r'data-more="([^"]*)"', b.decode())[1].replace('&quot;', '"'); self.assertEqual(json.loads(more), [['live/#held', 'Hidden photos'], ['live/people/', 'People and names'], ['live/#in', 'Sign in']])

    def test_by_day_the_newest_first(self):
        i, f = self.secret(); self.assertEqual(self.days(), [('1971', '1 film', [f]), ('14 July 1964', '1 photo', [i])]); d = held.see(self.s); self.assertEqual((d['count'], d['says']), (2, '1 photo and 1 film'))
        self.say({'do': 'hold', 'id': self.open}); self.assertEqual(self.days()[1][1], '2 photos'); self.say({'do': 'item', 'item': f, 'date': '1964-07'}); self.assertEqual([x[0] for x in self.days()], ['14 July 1964', 'July 1964'])
        with self.s.change('t') as ch: ch.set('item', f, date=None)
        self.assertEqual(self.days()[-1][0], 'No date')
        for d, w in (('1987-07-04', '4 July 1987'), ('about 1931', 'about 1931'), ('1985 to 1990', '1985 to 1990'), ('1987-13', '1987-13'), (None, '')): self.assertEqual(say(d), w)

    def test_it_lists_all_that_the_pages_leave_out_and_nothing_else(self):
        i, f = self.secret()
        with self.s.change('t') as ch:
            c = ch.add('item', kind='photo', path='repaired/x.jpg', sha256='x', bytes=1); ch.add('made', item_id=c, from_id=i, how='x', said_by='Rosa')
        d = held.see(self.s); self.assertEqual({x['id']: x['copy'] for g in d['days'] for x in g['files']}, {i: False, f: False, c: True})
        every = {r[0] for r in self.s.all('SELECT id FROM item')}; self.assertEqual(every - set(site.collect(self.s.db, 'family')[0]['items']), {i, f, c})
        self.assertRaises(Stop, held.release, self.s, [c], 'Rosa'); held.release(self.s, [i], 'Rosa'); self.assertEqual([x['id'] for g in held.see(self.s)['days'] for x in g['files']], [f])      # the copy opens with its original

    def test_people_and_stories_are_listed_too(self):
        s = self.s.one('SELECT id FROM story')[0]; self.say({'do': 'hold', 'id': s}, {'do': 'hold', 'id': self.max}); self.assertEqual([(x['what'], x['name']) for x in held.see(self.s)['rest']], [('A person', 'Max Example'), ('A story', 'The boat')])
        r = held.release(self.s, [s, self.max], 'Rosa'); self.assertEqual(r['what'], '2 other records'); self.assertEqual(held.see(self.s)['rest'], [])

    def test_release_and_undo_on_the_page(self):
        i, f = self.secret(); self.page(); self.assertEqual(self.post('held')[1]['count'], 2); self.assertEqual(self.post('state')[1]['waits']['held'], 2)
        st, r = self.post('held_release', dict(ids=[i], by='Rosa')); self.assertEqual((st, r['what']), (200, '1 photo, 14 July 1964')); self.assertTrue(self.w.dirty.is_set()); d = self.post('held')[1]; self.assertEqual((d['count'], d['lately']), (1, [dict(change=r['change'], why='Rosa released 1 photo, 14 July 1964')]))
        self.assertEqual(self.post('held_release', dict(ids=[i], by='Rosa'))[0], 400)      # it is open already
        self.assertEqual(self.post('held_undo', dict(change=r['change']))[0], 200); d = self.post('held')[1]; self.assertEqual((d['count'], d['lately']), (2, [])); self.assertEqual(self.post('held_undo', dict(change=r['change']))[0], 400)

    def test_what_cannot_be_released_or_undone(self):
        i, f = self.secret(); self.page()
        for k in (dict(ids=[i]), dict(ids=[i], by=''), dict(ids=i, by='Rosa'), dict(ids=[1], by='Rosa'), dict(ids=[], by='Rosa'), dict(ids=['nothing'], by='Rosa'), dict(ids=[i, 'nothing'], by='Rosa'), dict(ids=[self.open], by='Rosa')): self.assertEqual(self.post('held_release', k)[0], 400, k)
        self.assertEqual(self.post('held')[1]['count'], 2); other = self.s.one('SELECT max(id) FROM change')[0]
        for n in (other, str(other), True, None, 9999): self.assertEqual(self.post('held_undo', dict(change=n))[0], 400, n)      # no other change can be undone here
        self.assertEqual(self.post('held')[1]['count'], 2)

    def test_the_pictures_are_only_for_the_page_here(self):
        i, f = self.secret(); self.page(); get = lambda p, **h: self.ask(self.h, 'GET', '/live/held/' + p, **h); self.assertEqual(get('whole/' + i)[1], OTHER.read_bytes()); self.assertEqual(get('small/' + i)[0], 200)
        self.assertEqual(get('whole/' + i, Host='evil.example')[0], 403); self.assertEqual(get('whole/' + i, **{'Sec-Fetch-Site': 'cross-site'})[0], 403)
        for p in ('whole/' + self.open, 'whole/0123456789', 'whole/../' + i, 'other/' + i): self.assertEqual(get(p)[0], 404, p)
        self.assertEqual(self.ask(self.h, 'GET', f'/m/{i}.jpg')[0], 404)
        for n in ('held', 'held_release', 'held_undo'): self.assertEqual(self.post(n, **{'X-Mementa': 'x'})[0], 403); self.assertEqual(self.post(n, Host='evil.example')[0], 403); self.assertFalse([1 for l in door.MAY.values() if n in l])
        held.release(self.s, [i], 'Rosa'); self.assertEqual(get('whole/' + i)[0], 404)


if __name__ == '__main__':
    unittest.main()
