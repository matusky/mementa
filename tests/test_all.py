"""python3 -m unittest discover -s tests      The family is the sample in example/. Each test has its own folder."""
import contextlib, http.client, http.server, io, json, os, pathlib, re, shutil, sqlite3, struct, sys, tempfile, threading, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.dont_write_bytecode = True
import mementa as command_package                                   # the folder mementa/
import importlib.util
spec = importlib.util.spec_from_file_location('mementa_command', ROOT / 'mementa.py'); command = importlib.util.module_from_spec(spec); spec.loader.exec_module(command)
from mementa import check, picture, public, questions, serve, site, write
from mementa.dates import tidy, year
from mementa.imports import folder, gedcom, takeout
from mementa.store import Stop, Store


def run(*a):
    """the command as a person types it -> (exit, what it said)"""
    out, old = io.StringIO(), sys.argv
    sys.argv = ['mementa.py', *map(str, a)]
    try:
        with contextlib.redirect_stdout(out):
            return bool(command.main()), out.getvalue()
    finally:
        sys.argv = old


def camera(src, out, date=b'2004:06:19 15:20:00', lat=(54, 29, 8), lon=(0, 37, 14), maker=b'Camera'):
    """a copy of a JPEG with what a phone writes into it: the maker, the day and the place (54.4856, -0.6206)"""
    head, photo, gps, texts = 8, 8 + 2 + 3 * 12 + 4, 8 + 2 + 3 * 12 + 4 + 2 + 12 + 4, 8 + 2 + 3 * 12 + 4 + 2 + 12 + 4 + 2 + 4 * 12 + 4
    e = lambda tag, typ, n, v: struct.pack('<HHI', tag, typ, n) + (v if isinstance(v, bytes) else struct.pack('<I', v)).ljust(4, b'\0')
    maker, date = maker + b'\0\0\0\0', date + b'\0'
    three = lambda v: b''.join(struct.pack('<II', x, 1) for x in v)
    t = b'II*\0' + struct.pack('<I', head)
    t += struct.pack('<H', 3) + e(0x010F, 2, len(maker), texts) + e(0x8769, 4, 1, photo) + e(0x8825, 4, 1, gps) + bytes(4)
    t += struct.pack('<H', 1) + e(0x9003, 2, len(date), texts + len(maker)) + bytes(4)
    t += struct.pack('<H', 4) + e(1, 2, 2, b'N\0') + e(2, 5, 3, texts + len(maker) + len(date)) + e(3, 2, 2, b'W\0') + e(4, 5, 3, texts + len(maker) + len(date) + 24) + bytes(4)
    t = b'Exif\0\0' + t + maker + date + three(lat) + three(lon)
    b = pathlib.Path(src).read_bytes()
    pathlib.Path(out).write_bytes(b[:2] + b'\xff\xe1' + struct.pack('>H', len(t) + 2) + t + b[2:])


class Family(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.a = os.path.join(t.name, 'archive'); self.t = t.name
        with contextlib.redirect_stdout(io.StringIO()):
            self.s = command.new(self.a, 'The Wrights')
            for f in command.FOLDERS:
                if (ROOT / 'example' / f).exists(): shutil.copytree(ROOT / 'example' / f, f'{self.a}/originals/{f}', dirs_exist_ok=True)
            command.add(self.s, self.a)
            for f in sorted((ROOT / 'example/said').iterdir()): write.run(self.s, json.loads(f.read_text('utf-8')))
        self.addCleanup(self.s.db.close)

    def id(self, name): return self.s.one('SELECT id FROM person WHERE name=?', name)[0]
    def item(self, path): return self.s.one('SELECT id FROM item WHERE path LIKE ?', '%' + path)[0]
    def phone(self, **k):
        """one picture of a phone more, with Helen in it"""
        camera(ROOT / 'example/photos/glass plates/1901-01 00463.jpg', self.a + '/originals/photos/IMG_0412.jpg', **k)
        folder.run(self.s, self.a + '/originals', lambda *_: 0)
        write.run(self.s, {'said_by': 'Ines', 'records': [{'do': 'in', 'item': 'photos/IMG_0412.jpg', 'person': 'Helen Wright'}]})
        return self.item('IMG_0412.jpg')
    def dump(self): return [tuple(r) for t in self.s.cols for r in self.s.all(f'SELECT * FROM {t} ORDER BY id')]

    def test_every_child_has_its_parents(self):
        for parents, want in ((('Milton Wright', 'Susan Catherine Koerner'), {'Reuchlin Wright', 'Lorin Wright', 'Wilbur Wright', 'Otis Wright', 'Ida Wright', 'Orville Wright', 'Katharine Wright'}),
                              (('Lorin Wright', 'Ivonette Stokes'), {"Milton Wright, Lorin's son", 'Ivonette Wright', 'Leontine Wright', 'Horace Wright'})):
            for a in parents:
                self.assertEqual({r[0] for r in self.s.all("SELECT p.name FROM fact f JOIN person p ON p.id=f.person_id WHERE f.kind='parent' AND f.other_id=?", self.id(a))}, want)

    def test_adding_again_changes_nothing(self):
        before = self.dump()
        with contextlib.redirect_stdout(io.StringIO()): command.add(self.s, self.a)
        self.assertEqual(before, self.dump())

    def test_undo_all_the_way_back(self):
        for n in range(self.s.one('SELECT max(id) FROM change')[0], 1, -1): self.s.undo(n)
        self.assertEqual([r for t in self.s.cols if t != 'setting' for r in self.s.all(f'SELECT * FROM {t}')], [])

    def test_no_write_past_the_store(self):
        db = sqlite3.connect(self.a + '/archive.sqlite'); self.addCleanup(db.close)
        with self.assertRaises(sqlite3.Error): db.execute("UPDATE person SET name='x'")
        with self.assertRaises(sqlite3.Error): self.s.db.execute("UPDATE person SET name='x'")

    def test_a_record_needs_who_said_it(self):
        with self.assertRaisesRegex(Stop, 'said_by'): write.run(self.s, {'records': [{'do': 'fact', 'person': 'Helen Wright', 'kind': 'work'}]})

    def test_all_or_nothing(self):
        before = self.dump()
        with self.assertRaises(Stop): write.run(self.s, {'said_by': 'Pia', 'records': [{'do': 'person', 'name': 'A New One'}, {'do': 'fact', 'person': 'Nobody', 'kind': 'birth'}]})
        self.assertEqual(before, self.dump())

    def test_a_name_of_google_joins_nobody(self):
        with self.s.change('t') as ch: takeout.label(ch, 'Google Photos', 'Lorin Wright', self.item('1900 00504.jpg'))
        self.assertIsNone(self.s.one("SELECT person_id FROM label WHERE text='Lorin Wright'")[0])
        self.assertTrue(any('"Lorin Wright"' in q for _, _, q, _ in questions.ask(self.s)))

    def test_two_dates_are_a_question_until_one_is_picked(self):
        write.run(self.s, {'said_by': 'Pia', 'records': [{'do': 'fact', 'person': 'Lorin Wright', 'kind': 'birth', 'date': '1863'}]})
        q = [x for x in questions.ask(self.s) if x[1] == 'two dates']
        self.assertEqual(len(q), 1); write.run(self.s, {'said_by': 'Ines', 'records': [{'do': 'pick', 'fact': q[0][3][0]}]})
        self.assertFalse([x for x in questions.ask(self.s) if x[1] == 'two dates'])

    def test_nobody_knows_is_not_asked_again(self):
        for _ in range(200):
            q = [x for x in questions.ask(self.s) if x[1] != 'asked']
            if not q: break
            write.run(self.s, {'said_by': 'Ines', 'records': [{'do': 'nobody knows', 'about': q[0][1], 'ids': q[0][3]}]})
        self.assertEqual(q, [])

    def test_about_a_year_stands_between_the_years(self):
        i = self.item('1899 00474.jpg')
        write.run(self.s, {'said_by': 'Ines', 'records': [{'do': 'item', 'item': i, 'date': 'about 1912'}]})
        d = [x.get('date') for x in site.collect(self.s.db, 'family')[0]['items'].values()]; n = d.index('about 1912')
        self.assertLess(d[n - 1], '1912'); self.assertGreater(d[n + 1], '1912')
        with self.assertRaises(Stop): write.run(self.s, {'said_by': 'Ines', 'records': [{'do': 'item', 'item': i, 'date': 'long ago'}]})

    def test_a_scan_loses_the_date_of_the_camera(self):
        i = self.phone(); write.run(self.s, {'said_by': 'Pia', 'records': [{'do': 'item', 'item': i, 'scan': True}]})
        r = self.s.one('SELECT date, date_from FROM item WHERE id=?', i); self.assertEqual((r[0], r[1]), (None, 'scan'))

    def test_the_second_of_two_equal_files(self):
        o = self.a + '/originals/photos/prints/'; shutil.copy(o + '1874 08396.jpg', o + '1874 copy.jpg'); folder.run(self.s, self.a + '/originals', lambda *_: 0)
        write.run(self.s, {'said_by': 'Pia', 'records': [{'do': 'item', 'item': 'photos/prints/1874 copy.jpg', 'title': 'Both'}]}); self.assertEqual(self.s.one('SELECT title FROM item WHERE path=?', 'photos/prints/1874 08396.jpg')[0], 'Both')

    def test_same_person_twice_and_back(self):
        before = self.dump()
        write.run(self.s, {'said_by': 'Pia', 'records': [{'do': 'person', 'as': '@h', 'name': 'Uncle Will'}, {'do': 'in', 'person': '@h', 'item': 'photos/glass plates/1910 00715.jpg'}]})
        write.run(self.s, {'said_by': 'Pia', 'records': [{'do': 'same', 'keep': 'Wilbur Wright', 'gone': 'Uncle Will'}]})
        self.assertTrue(self.s.one('SELECT 1 FROM item_person WHERE person_id=? AND item_id=?', self.id('Wilbur Wright'), self.item('1910 00715.jpg')))
        self.s.undo(self.s.one('SELECT max(id) FROM change')[0]); self.s.undo(self.s.one("SELECT max(id) FROM change WHERE undoes IS NULL AND undone_by IS NULL")[0])
        self.assertEqual(before, self.dump())

    def test_moved_file_keeps_its_words(self):
        o = self.a + '/originals/photos/'; i = self.item('prints/1874 08396.jpg'); os.rename(o + 'prints/1874 08396.jpg', o + 'orville.jpg')
        folder.run(self.s, self.a + '/originals', lambda *_: 0)
        r = self.s.one('SELECT * FROM item WHERE id=?', i); self.assertEqual((r['path'], r['title'], r['missing']), ('photos/orville.jpg', 'Orville, about three', 0))

    def test_two_files_change_places(self):
        o = self.a + '/originals/photos/prints/'; one, two = '1909 3a38619.jpg', '1909 3c14300.jpg'; a, b = self.item(one), self.item(two)
        os.rename(o + one, o + 'x'); os.rename(o + two, o + one); os.rename(o + 'x', o + two)
        folder.run(self.s, self.a + '/originals', lambda *_: 0)
        self.assertEqual([self.s.one('SELECT path FROM item WHERE id=?', i)[0] for i in (a, b)], ['photos/prints/' + two, 'photos/prints/' + one])

    def test_tree_with_new_numbers_is_refused(self):
        p = pathlib.Path(self.a + '/originals/tree/wright.ged'); t = p.read_text()
        p.write_text(re.sub(r'@I(\d+)@', lambda m: f'@I{int(m[1]) % 20 + 1}@', t))
        with self.assertRaisesRegex(Stop, 'other people'): gedcom.run(self.s, self.a + '/originals', lambda *_: 0)

    def test_camera_and_scanner(self):
        r = self.s.one('SELECT * FROM item WHERE id=?', self.phone()); self.assertEqual((r['date'], r['date_from']), ('2004-06-19', 'camera')); self.assertAlmostEqual(r['lat'], 54.4856, 3); self.assertAlmostEqual(r['lon'], -.6206, 3)
        camera(ROOT / 'example/photos/glass plates/1901-01 00463.jpg', self.t + '/scan.jpg', maker=b'EPSON'); self.assertIsNone(picture.about(self.t + '/scan.jpg')['date'])

    def test_private_pages(self):
        with contextlib.redirect_stdout(io.StringIO()): command.build(self.s, self.a)
        self.assertEqual(check.archive(self.a, True) + check.pages(self.a, self.a + '/site'), [])

    def test_held_is_nowhere(self):
        i = self.item('1901-01 00481.jpg'); write.run(self.s, {'said_by': 'Pia', 'records': [{'do': 'hold', 'id': i}, {'do': 'hold', 'id': self.id('Reuchlin Wright')}]})
        with contextlib.redirect_stdout(io.StringIO()): command.build(self.s, self.a)
        t = pathlib.Path(self.a + '/site/data.js').read_text('utf-8'); self.assertNotIn(i, t); self.assertNotIn(self.id('Reuchlin Wright'), t)
        self.assertEqual(check.pages(self.a, self.a + '/site'), [])

    def yes(self, *ids):
        for i in ids: public.answer(self.s, i, True, 'Ines')

    def copy(self): return run('-a', self.a, 'public', 'copy', self.t + '/out')

    def test_public_is_empty_by_itself(self):
        bad, said = self.copy(); self.assertFalse(bad, said); self.assertIn('0 people, 0 files, 0 stories', said)

    def test_a_picture_waits_for_everybody_in_it(self):
        i = self.item('prints/1909 3a38619.jpg'); self.yes(i, self.id('Orville Wright')); self.assertTrue(public.waits(self.s.db, 'item', i))
        bad, said = self.copy(); self.assertFalse(bad, said); self.assertIn('1 people, 0 files', said)

    def test_public_picture_says_nothing_hidden(self):
        i = self.phone(); self.yes(i, self.id('Helen Wright'))
        bad, said = self.copy(); self.assertFalse(bad, said); self.assertIn('1 files', said)
        for f in pathlib.Path(self.t + '/out/m').iterdir(): self.assertFalse(f.is_symlink()); self.assertEqual({k: v for k, v in picture.about(f).items() if k in ('date', 'lat')}, {'date': None, 'lat': None})
        t = pathlib.Path(self.t + '/out/data.js').read_text('utf-8'); self.assertNotIn('IMG_0412', t); self.assertNotIn('Ines', t)

    def test_a_name_inside_an_open_story_stops_the_copy(self):
        i = self.s.one("SELECT id FROM story WHERE title='Twelve seconds'")[0]
        with self.s.change('t') as ch: [ch.take_out('story_link', r[0]) for r in self.s.all('SELECT id FROM story_link WHERE story_id=?', i)]
        self.yes(i); bad, said = self.copy(); self.assertTrue(bad); self.assertIn('orville', said); self.assertFalse(os.path.exists(self.t + '/out'))

    def test_public_without_a_yes_is_found(self):
        with self.s.change('t') as ch: ch.set('person', self.id('Helen Wright'), sees='public')
        self.assertTrue(any('without a yes' in b for b in check.archive(self.a)))

    def test_a_changed_file_is_found(self):
        with open(self.a + '/originals/photos/prints/1874 08396.jpg', 'r+b') as f: f.seek(900); f.write(b'x')
        self.assertTrue(any('was changed' in b for b in check.archive(self.a, True)))

    def host(self, *more, to='/web'): return run('-a', self.a, 'host', self.t + to, *more)

    def test_the_copy_for_a_web_host_holds_real_files(self):
        i = self.phone(); bad, said = self.host('--by', 'Ines'); self.assertFalse(bad, said); self.assertIn('Lock the place first', said); w = pathlib.Path(self.t, 'web')
        self.assertFalse([f for f in w.rglob('*') if f.is_symlink()]); self.assertEqual((w / 'm' / (i + '.jpg')).read_bytes(), pathlib.Path(self.a, 'originals/photos/IMG_0412.jpg').read_bytes())
        d = json.loads((w / 'data.js').read_text('utf-8')[len('window.FAMILY='):].rstrip().rstrip(';')); self.assertRegex(d['host'], r'^\d{4}-\d\d-\d\d$'); self.assertFalse(d['public'])
        for x in d['items'].values():
            for k in ('m', 's', 'l'):
                if k in x: self.assertTrue((w / 'm' / x[k]).is_file(), x[k])
        for f in ('index.html', 'site.js', 'icon.svg', 'icon-32.png', 'icon-180.png', '_headers'): self.assertTrue((w / f).is_file(), f)
        self.assertEqual(self.s.one("SELECT said_by FROM setting WHERE id='web copy'")[0], 'Ines')
        with contextlib.redirect_stdout(io.StringIO()): command.build(self.s, self.a)
        self.assertNotIn('"host"', pathlib.Path(self.a, 'site/data.js').read_text('utf-8')[-400:])

    def test_the_copy_for_a_web_host_needs_a_name(self):
        with self.assertRaises(Stop): self.host()
        self.assertFalse(os.path.exists(self.t + '/web'))

    def test_what_is_held_is_not_in_the_copy_for_a_web_host(self):
        i = self.item('1901-01 00481.jpg'); write.run(self.s, {'said_by': 'Pia', 'records': [{'do': 'hold', 'id': i}]}); bad, said = self.host('--by', 'Ines'); self.assertFalse(bad, said)
        self.assertNotIn(i, pathlib.Path(self.t, 'web/data.js').read_text('utf-8')); self.assertFalse([n for n in os.listdir(self.t + '/web/m') if i in n])

    def test_the_copy_for_a_web_host_can_be_renewed(self):
        self.host('--by', 'Ines'); pathlib.Path(self.t, 'web/old.txt').write_text('x'); bad, said = self.host('--by', 'Ines'); self.assertFalse(bad, said); self.assertFalse(os.path.exists(self.t + '/web/old.txt'))

    def test_the_copy_for_a_web_host_takes_no_other_folder(self):
        self.copy(); os.makedirs(self.t + '/mine'); pathlib.Path(self.t, 'mine/a.txt').write_text('x'); before = pathlib.Path(self.t, 'out/data.js').read_bytes()
        for to in ('/out', '/mine', '/archive', '/archive/web', '/archive/site', ''):      # a copy for strangers, somebody's folder, the archive, and the folder around it
            with self.assertRaises(Stop, msg=to): self.host('--by', 'Ines', to=to)
        self.assertEqual(pathlib.Path(self.t, 'out/data.js').read_bytes(), before); self.assertEqual(pathlib.Path(self.t, 'mine/a.txt').read_text(), 'x'); self.assertTrue(os.path.exists(self.a + '/archive.sqlite'))

    def test_a_pointer_in_the_copy_for_a_web_host_is_found(self):
        self.host('--by', 'Ines'); os.symlink(self.a + '/archive.sqlite', self.t + '/web/m/x.jpg'); self.assertTrue(any('only a pointer' in b for b in check.pages(self.a, self.t + '/web')))

    def test_large_files_are_named(self):
        with open(self.a + '/originals/recordings/long talk.mp3', 'wb') as f: f.write(b'ID3'); f.truncate(26 * 1024 * 1024 + 1)
        with contextlib.redirect_stdout(io.StringIO()): command.add(self.s, self.a)
        _, said = self.host('--by', 'Ines'); self.assertIn('1 is larger than 25 MiB', said); self.assertIn('long talk.mp3', said)

    def test_the_mark_is_the_same_everywhere(self):
        d = re.search(r' d="(M[^"]+)"', (ROOT / 'mementa/web/icon.svg').read_text())[1]
        for f in ('mementa/web/site.js', 'mementa/live-pages/live.html', 'mementa/live-pages/house.html') + (('page/index.html', 'page/where.html', 'page/house/index.html') if (ROOT / 'page').exists() else ()): self.assertIn(d, (ROOT / f).read_text('utf-8'), f)

    def test_the_server(self):
        with contextlib.redirect_stdout(io.StringIO()): command.build(self.s, self.a)
        s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), serve.handler(self.a + '/site', self.a)); threading.Thread(target=s.serve_forever, daemon=True).start(); self.addCleanup(s.server_close); self.addCleanup(s.shutdown)
        def get(p, **h):
            c = http.client.HTTPConnection('127.0.0.1', s.server_port); c.request('GET', p, headers=h); r = c.getresponse(); b = r.read(); c.close(); return r.status, b
        self.assertEqual(get('/')[0], 200); self.assertEqual(get('/', Host='evil.example')[0], 403)
        for h in ('127.0.0.1:8890@evil.example', 'localhost:', '127.0.0.1.evil.example', 'localhost:1:2'): self.assertEqual(get('/', Host=h)[0], 403, h)
        self.assertEqual(get('/', Host='localhost:8890')[0], 200)
        for p in ('/../archive.sqlite', '/%2e%2e/archive.sqlite', '/m', '/.made-by-mementa'): self.assertEqual(get(p)[0], 404, p)
        f = next(n for n in os.listdir(self.a + '/site/m') if n.endswith('.mp4')); st, b = get('/m/' + f, Range='bytes=4-7'); self.assertEqual((st, b), (206, b'ftyp'))

    def test_backup(self):
        bad, said = run('-a', self.a, 'backup', self.t + '/b'); f = next(pathlib.Path(self.t + '/b').iterdir()); db = sqlite3.connect(f); self.addCleanup(db.close); self.assertEqual(db.execute('SELECT count(*) FROM person').fetchone()[0], 20)

    def test_every_picture_of_the_sample_names_its_owner(self):
        for r in self.s.all("SELECT * FROM item WHERE kind IN ('photo', 'film', 'letter')"):
            self.assertTrue(r['credit'], r['path']); self.assertRegex(r['link'], '^https://', r['path'])
        pages = (ROOT / 'LICENSES.md').read_text('utf-8')
        for r in self.s.all("SELECT * FROM item WHERE kind IN ('photo', 'film', 'letter')"): self.assertIn('`' + r['path'].split('/', 1)[1] + '`', pages, r['path']); self.assertIn(r['link'], pages)

    def test_a_source_of_the_tree_keeps_its_address(self):
        self.assertTrue(self.s.one("SELECT link FROM source WHERE title LIKE 'Timeline of Wilbur%'")[0].startswith('https://www.loc.gov/'))

    def test_every_family_link_and_story_of_the_sample_has_a_source(self):
        for r in self.s.all("SELECT s.link FROM fact f JOIN source s ON s.id=f.source_id WHERE f.kind IN ('parent', 'partner')"): self.assertTrue(r[0].startswith('https://www.loc.gov/'))
        self.assertEqual(self.s.one('SELECT count(*) FROM story WHERE source_id IS NULL')[0], 0)

    def test_faces_and_shapes_on_the_pages(self):
        with contextlib.redirect_stdout(io.StringIO()): command.build(self.s, self.a)
        I = site.collect(self.s.db, 'family')[0]['items']; t = json.loads((pathlib.Path(self.a) / 'site/data.js').read_text('utf-8')[len('window.FAMILY='):].rstrip().rstrip(';'))
        self.assertEqual(set(I), set(t['items'])); self.assertTrue(all(x['r'] > 0 for x in t['items'].values() if x['kind'] == 'photo'))
        for x in t['items'].values():
            for w in x.get('who') or []:
                if w.get('box'): self.assertGreater(w['px'], 0)
        self.assertFalse([n for n in os.listdir(self.a + '/site/m') if not re.fullmatch(r'\w+(-s|-l)?\.\w+', n)])      # no cut picture is saved

    def test_the_sample_shows_what_the_first_page_names(self):
        with contextlib.redirect_stdout(io.StringIO()): d = site.build(self.s.db, self.a, self.a + '/site')
        self.assertTrue(d['places']); self.assertTrue(d['stories']); kinds = [x['kind'] for x in d['items'].values()]; self.assertIn('film', kinds)
        t = d['items'][self.item('The telegram.jpg')]; self.assertEqual(t['kind'], 'letter'); self.assertIn('m', t); self.assertTrue(any('Success four flights' in w[1] for w in t['words'])); self.assertFalse(t.get('checked'))

    def test_the_camera_s_spot_reaches_the_map(self):
        i = self.phone(); x = site.collect(self.s.db, 'family')[0]['items'][i]; self.assertAlmostEqual(x['at'][0], 54.4856, 3); self.assertNotIn('place', x)
        for t, n in (('person', self.id('Helen Wright')), ('item', i)): public.answer(self.s, n, True, 'Ines')
        self.assertNotIn('at', site.collect(self.s.db, 'public')[0]['items'].get(i, {}))

    def test_dates_that_are_a_span(self):
        i = self.item('1899 00474.jpg'); write.run(self.s, {'said_by': 'Pia', 'records': [{'do': 'item', 'item': i, 'date': '1985 to 1990'}]})
        self.assertEqual(self.s.one('SELECT date FROM item WHERE id=?', i)[0], '1985 to 1990')


class Small(unittest.TestCase):
    def test_dates(self):
        for a, b in {'14 FEB 1901': '1901-02-14', 'ABT 1927': 'about 1927', 'BET 1901 AND 1905': '1901 to 1905', 'NOV 1991': '1991-11', 'BEF 3 MAR 1950': 'before 1950-03-03', '@#DGREGORIAN@ 1 JAN 1900': '1900-01-01', '': ''}.items(): self.assertEqual(tidy(a), b)
        for a in ('March 4, 1931', 'March 4 1931', 'Mar 4, 1931', 'Mar. 4 1931', 'march 4th, 1931', '4 March 1931', '4 Mar 1931', '1931-03-04'): self.assertEqual(tidy(a), '1931-03-04', a)
        for a, b in {'Sept. 9, 1931': '1931-09-09', 'about March 4, 1931': 'about 1931-03-04', 'March, 1931': '1931-03', 'BET MAR 4 1931 AND APR 5 1932': '1931-03-04 to 1932-04-05'}.items(): self.assertEqual(tidy(a), b)
        for a in ('Easter 1931', 'February 31, 1931', 'March 4 or 5, 1931', '1901, 1905', 'long ago'): self.assertEqual(tidy(a), a)
        self.assertEqual(year('about 1927'), 1927)

    def test_google_file_names(self):
        d = 'takeout/x'
        for js, there, want in (('a.jpg.json', ['a.jpg'], ['a.jpg']), ('a.jpg.supplemental-metadata.json', ['a.jpg', 'a-edited.jpg'], ['a.jpg', 'a-edited.jpg']), ('a.jpg.supplemental-metadata(1).json', ['a.jpg', 'a(1).jpg'], ['a(1).jpg']), ('a.jpg(1).json', ['a.jpg', 'a(1).jpg'], ['a(1).jpg']), ('a.jpg.supplemen.json', ['a.jpg'], ['a.jpg']), ('b.jpg.json', ['a.jpg'], [])):
            self.assertEqual(takeout.partner(f'{d}/{js}', {d: there}), [f'{d}/{x}' for x in want], js)

    def test_clean_keeps_which_way_up(self):
        t = b'II*\0\x08\0\0\0\x01\0' + struct.pack('<HHIHH', 0x0112, 3, 1, 6, 0) + b'\0\0\0\0'; seg = lambda m, b: b'\xff' + bytes([m]) + struct.pack('>H', len(b) + 2) + b
        j = b'\xff\xd8' + seg(0xE1, b'Exif\0\0' + t) + seg(0xE1, b'http://ns.adobe.com/xap/1.0/\0secret') + seg(0xFE, b'secret') + seg(0xDB, b'table') + seg(0xDA, b'head') + b'pixels\xff\xd9secret behind'
        c = picture.clean(j); self.assertNotIn(b'secret', c); self.assertIn(b'table', c); self.assertTrue(c.endswith(b'pixels\xff\xd9'))
        with tempfile.TemporaryDirectory() as d: p = pathlib.Path(d, 'x.jpg'); p.write_bytes(c); self.assertEqual(picture.about(p)['turned'], 6)

    def test_words_with_seconds(self):
        self.assertEqual(folder.cues('WEBVTT\n\n00:01.500 --> 00:02.000\nHello\n\n1\n01:00:00,000 --> 01:00:01,000\n<i>you</i>\n'), [(1.5, 'Hello'), (3600.0, 'you')])

    def test_start_page_names_only_commands_that_exist(self):
        have = set(re.findall(r'mementa\.py (\w+)', command.__doc__)); page = (ROOT / 'START.md').read_text('utf-8')
        self.assertLessEqual(set(re.findall(r'mementa\.py (?:-a "<folder>" )?([a-z]+)', page)), have)

    def test_nothing_from_outside(self):
        import ast
        if sys.version_info < (3, 10): self.skipTest("this Python has no list of its own parts")
        std = set(sys.stdlib_module_names)
        for f in [ROOT / 'mementa.py', *(ROOT / 'mementa').rglob('*.py')]:
            for n in ast.walk(ast.parse(f.read_text('utf-8'))):
                names = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module] if isinstance(n, ast.ImportFrom) and n.level == 0 else []
                for m in names: self.assertIn(m.split('.')[0], std | {'mementa'}, f)


if __name__ == '__main__':
    unittest.main()
