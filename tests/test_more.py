"""Adding, talking, proposing, repairing, the phone's door. The people and the words here are made up. No tool, no model and no internet is used."""
import contextlib, http.client, io, json, os, pathlib, stat, sys, tempfile, threading, time, unittest, zipfile
from unittest import mock
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_all import ROOT, command, run
from mementa import bring, check, door, faces, film, interview, live, propose, public, qr, questions, repair, serve, site, store as store_, tools, words, write
from mementa.imports import folder, icloud
from mementa.store import Stop, Store

PHOTO = ROOT / 'example/photos/prints/1874 08396.jpg'
OTHER = ROOT / 'example/photos/prints/1928 3a46870.jpg'
quiet = lambda: contextlib.redirect_stdout(io.StringIO())


class Archive(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.t, self.a = t.name, t.name + '/archive'
        env = mock.patch.dict(os.environ, MEMENTA_TOOLS=t.name + '/no-tools'); env.start(); self.addCleanup(env.stop)
        with quiet(): self.s = command.new(self.a, 'The Examples')
        self.addCleanup(lambda: self.s.db.close())

    def put(self, path, b):
        p = pathlib.Path(self.a, 'originals', path); p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b); self.read(); return self.id(path)
    def read(self):
        with quiet(): command.add(self.s, self.a)
    def id(self, path): return self.s.one('SELECT id FROM item WHERE path=?', path)[0]
    def say(self, *r, by='Rosa'): return write.run(self.s, dict(said_by=by, records=list(r)))
    def person(self, name): self.say({'do': 'person', 'name': name}); return self.s.one('SELECT id FROM person WHERE name=?', name)[0]
    def talk(self, *lines):
        i = self.put('recordings/tape.mp3', b'ID3 made up sound'); words._put(self.s, i, list(lines), 'Whisper'); return i


class Adding(Archive):
    def send(self, name, b, sub='', size=None): return bring.receive(self.s, io.BytesIO(b), len(b) if size is None else size, name, sub)

    def test_a_file_is_kept_whole_and_once(self):
        b = PHOTO.read_bytes(); path, twice = self.send('one.jpg', b, 'Summer 1987'); self.assertEqual((path, twice), ('photos/Summer 1987/one.jpg', False))
        self.assertEqual(pathlib.Path(self.a, 'originals', path).read_bytes(), b); self.read(); self.assertEqual(self.send('again.jpg', b), (path, True))

    def test_two_files_with_one_name(self):
        self.send('a.jpg', PHOTO.read_bytes(), 'x'); self.assertEqual(self.send('a.jpg', OTHER.read_bytes(), 'x')[0], 'photos/x/a 2.jpg')

    def test_a_name_cannot_leave_the_archive(self):
        for n, sub in (('../../evil.jpg', '../..'), ('..\\..\\evil.jpg', '..\\x'), ('/etc/evil.jpg', '/etc')):
            path, _ = self.send(n, os.urandom(50), sub); full = os.path.realpath(f'{self.a}/originals/{path}'); self.assertTrue(full.startswith(os.path.realpath(self.a) + '/originals/photos/'), full)

    def test_half_a_file_is_no_file(self):
        with self.assertRaises(Stop): self.send('a.jpg', b'half', size=100)
        self.assertEqual(os.listdir(self.a + '/cache/coming'), []); self.assertFalse(os.path.exists(self.a + '/originals/photos/a.jpg'))

    def test_a_picture_of_a_document_goes_to_the_documents(self):
        path, _ = bring.receive(self.s, io.BytesIO(PHOTO.read_bytes()), PHOTO.stat().st_size, 'deed.jpg', 'papers', True); self.assertEqual(path, 'letters/papers/deed.jpg'); self.read()
        self.assertEqual(self.s.one('SELECT kind FROM item WHERE path=?', path)[0], 'letter'); self.assertEqual(bring.receive(self.s, io.BytesIO(b'x'), 1, 'film.mp4', '', True)[0].split('/')[0], 'films')

    def word(self, body):
        b = io.BytesIO()
        with zipfile.ZipFile(b, 'w') as z: z.writestr('word/document.xml', body)
        return b.getvalue()

    def test_a_word_file(self):
        w = self.word('<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Dear </w:t></w:r><w:r><w:t>Max,</w:t><w:tab/><w:t>come home.</w:t></w:r></w:p><w:p/><w:p><w:r><w:t>Rosa</w:t></w:r></w:p></w:body></w:document>')
        path, _ = self.send('letter.docx', w); self.assertTrue(path.startswith('letters/')); self.read(); i = self.id(path); self.assertEqual([r[0] for r in self.s.all('SELECT text FROM passage WHERE item_id=? ORDER BY n', i)], ['Dear Max, come home.', 'Rosa'])
        with quiet(): self.assertEqual(site.build(self.s.db, self.a, self.a + '/site')['items'][i]['m'], i + '.docx')
        self.assertEqual(pathlib.Path(self.a, 'site/m', i + '.docx').read_bytes(), w); self.say({'do': 'item', 'item': i, 'title': 'A letter'}); public.answer(self.s, i, True, 'Rosa')
        with quiet(): d = site.build(self.s.db, self.a, self.t + '/open', 'public')      # the file itself, with what Word hides in it, never goes out
        self.assertNotIn('m', d['items'][i]); self.assertEqual(d['items'][i]['words'][0][1], 'Dear Max, come home.'); self.assertEqual(os.listdir(self.t + '/open/m'), [])

    def test_a_damaged_word_file_is_kept_without_words(self):
        for n, b in (('a.docx', b'no zip'), ('b.docx', self.word('<w:p')), ('c.docx', self.word('<!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>'))):
            i = self.put('letters/' + n, b); self.assertFalse(self.s.one('SELECT 1 FROM passage WHERE item_id=?', i), n)

    def test_a_program_has_no_place(self):
        with self.assertRaises(Stop): self.send('tool.exe', b'MZ')

    def zip(self, files, links=()):
        b = io.BytesIO()
        with zipfile.ZipFile(b, 'w') as z:
            for n, x in files.items(): z.writestr(n, x)
            for n in links: i = zipfile.ZipInfo(n); i.external_attr = (stat.S_IFLNK | 0o777) << 16; z.writestr(i, '/etc/passwd')
        return b.getvalue()

    def test_a_zip_with_bad_paths(self):
        self.send('x.zip', self.zip({'../../out.jpg': b'1', 'a/b.jpg': b'2', 'run.sh': b'3'}, ['link.jpg']))
        there = [p for p in pathlib.Path(self.t).rglob('*') if p.suffix in ('.jpg', '.sh')]
        self.assertEqual(sorted(p.name for p in there), ['b.jpg', 'out.jpg']); self.assertTrue(all(str(p).startswith(self.a + '/originals/photos/') for p in there))
        self.assertEqual([p for p in os.listdir(self.t) if p != 'archive'], [])

    def test_an_export_of_google(self):
        js = json.dumps({'title': 'a.jpg', 'photoTakenTime': {'timestamp': '553132800'}}); self.send('takeout-1.zip', self.zip({'Takeout/Google Photos/Trip/a.jpg': PHOTO.read_bytes(), 'Takeout/Google Photos/Trip/a.jpg.supplemental-metadata.json': js}))
        self.read(); self.assertTrue(self.s.one("SELECT date FROM item WHERE path LIKE 'takeout/%a.jpg'")[0].startswith('1987-07'))

    def test_an_export_of_icloud(self):
        self.send('iCloud Photos.zip', self.zip({'Photos/IMG_1.JPG': PHOTO.read_bytes(), 'Photos/IMG_2.JPG': OTHER.read_bytes(), 'Photos/Photo Details.csv': 'imgName,fileChecksum,favorite,hidden,deleted,originalCreationDate,viewCount,importDate\nIMG_1.JPG,x,no,no,no,"Saturday June 3,2023 4:32 PM GMT",1,x\nIMG_2.JPG,x,no,yes,no,"Sunday June 4,2023 4:32 PM GMT",1,x\n'}))
        self.read(); r = {os.path.basename(x['path']): x for x in self.s.all('SELECT * FROM item')}; self.assertEqual(r['IMG_1.JPG']['date'], '2023-06-03'); self.assertEqual((r['IMG_1.JPG']['sees'], r['IMG_2.JPG']['sees']), ('family', 'held'))
        self.assertEqual(icloud.day('Monday January 12,1998 1:00 AM GMT'), '1998-01-12')

    def kept(self):
        o = pathlib.Path(self.a, 'originals'); return {p.relative_to(o).as_posix(): p.read_bytes() for p in o.rglob('*') if p.is_file()}

    def test_an_original_is_never_written_over(self):
        one, two = PHOTO.read_bytes(), OTHER.read_bytes(); same_size = one[:-1] + bytes([one[-1] ^ 1])
        for first, second in ((one, two), (one, same_size)):
            self.send('a.zip', self.zip({'Photos/a.jpg': first})); before = self.kept(); self.send('b.zip', self.zip({'Photos/a.jpg': second})); after = self.kept()
            self.assertEqual({k: after.get(k) for k in before}, before); self.assertIn(second, after.values())
        n = len(self.kept()); self.send('b.zip', self.zip({'Photos/a.jpg': two})); self.assertEqual(len(self.kept()), n)
        self.send('c.zip', self.zip({'x/b?.jpg': one, 'x/b*.jpg': two})); self.assertEqual({v for k, v in self.kept().items() if '/x/' in k}, {one, two})

    def test_two_exports_of_google_keep_their_own_notes(self):
        z = lambda pic, t: self.zip({'Takeout/Google Photos/Trip/a.jpg': pic, 'Takeout/Google Photos/Trip/a.jpg.supplemental-metadata.json': json.dumps({'title': 'a.jpg', 'photoTakenTime': {'timestamp': t}})})
        self.send('takeout-1.zip', z(PHOTO.read_bytes(), '553132800')); self.send('takeout-2.zip', z(OTHER.read_bytes(), '1000000000')); self.read()
        r = {x['sha256']: x['date'] for x in self.s.all("SELECT * FROM item WHERE path LIKE 'takeout/%'")}; self.assertEqual(r[bring.digest(PHOTO)][:4], '1987'); self.assertEqual(r[bring.digest(OTHER)][:4], '2001')

    def test_a_folder_of_google_with_the_same_names(self):
        for k, pic, t in (('p', PHOTO, '553132800'), ('q', OTHER, '1000000000')):
            d = pathlib.Path(self.t, k, 'Takeout'); d.mkdir(parents=True); (d / 'a.jpg').write_bytes(pic.read_bytes()); (d / 'a.jpg.json').write_text(json.dumps({'title': 'a.jpg', 'photoTakenTime': {'timestamp': t}})); bring.folder(self.s, str(d), lambda x: None)
        self.read(); self.assertEqual(sorted(x['date'][:4] for x in self.s.all('SELECT date FROM item')), ['1987', '2001'])

    def test_names_that_are_the_same_for_the_disk(self):
        one, two = PHOTO.read_bytes(), OTHER.read_bytes()
        self.send('u.zip', self.zip({'x/caf\u00e9.jpg': one, 'x/cafe\u0301.jpg': two, 'x/STRASSE.jpg': one, 'x/stra\u00dfe.jpg': two, 'x/A.jpg': one, 'x/a.jpg': two})); n = self.kept(); self.assertEqual(len(n), 6)
        self.send('u.zip', self.zip({'x/caf\u00e9.jpg': one, 'x/cafe\u0301.jpg': two, 'x/A.jpg': one, 'x/a.jpg': two})); self.assertEqual(self.kept(), n)

    def test_many_at_the_same_time(self):
        pics = [PHOTO.read_bytes() + bytes([n]) for n in range(24)]; go = threading.Barrier(24)
        def one(n):
            s = Store(self.a + '/archive.sqlite'); go.wait(); z = self.zip({'Takeout/Google Photos/T/a.jpg': pics[n]}) if n % 2 else pics[n]
            bring.receive(s, io.BytesIO(z), len(z), 'takeout-x.zip' if n % 2 else 'a.jpg')
        t = [threading.Thread(target=one, args=(n,)) for n in range(24)]; [x.start() for x in t]; [x.join() for x in t]
        self.assertEqual(len(self.kept()), 24); self.assertEqual(set(self.kept().values()), set(pics))

    def test_the_parts_of_two_exports_do_not_mix(self):
        g = 'Takeout/Google Photos/T/'; js = lambda n, t: json.dumps({'title': n, 'photoTakenTime': {'timestamp': t}}); A, B = PHOTO.read_bytes(), OTHER.read_bytes()
        for who, pic, t in (('20260101T000000Z', A, '553132800'), ('20260202T000000Z', B, '1000000000')):
            self.send(f'takeout-{who}-1-001.zip', self.zip({g + 'a.jpg': pic})); self.send(f'takeout-{who}-1-002.zip', self.zip({g + 'a.jpg.json': js('a.jpg', t)}))
        self.read(); r = {x['sha256']: x['date'][:4] for x in self.s.all('SELECT * FROM item')}; self.assertEqual((r[bring.digest(PHOTO)], r[bring.digest(OTHER)]), ('1987', '2001'))

    def test_hidden_at_apple_stays_hidden_in_every_part(self):
        line = lambda n: f'imgName,fileChecksum,favorite,hidden,deleted,originalCreationDate\n{n},x,no,yes,no,"Saturday June 3,2023 4:32 PM GMT"\n'
        self.send('p1.zip', self.zip({'Photos/1.JPG': PHOTO.read_bytes(), 'Photos/Photo Details.csv': line('1.JPG')})); self.send('p2.zip', self.zip({'Photos/2.JPG': OTHER.read_bytes(), 'Photos/Photo Details.csv': line('2.JPG')}))
        self.read(); self.assertEqual({x['sees'] for x in self.s.all("SELECT * FROM item")}, {'held'})

    def test_hidden_at_apple_wins_when_names_were_changed(self):
        line = lambda *n: 'imgName,fileChecksum,favorite,hidden,deleted,originalCreationDate\n' + ''.join(f'{x},x,no,yes,no,"Saturday June 3,2023 4:32 PM GMT"\n' for x in n)
        one, two = PHOTO.read_bytes(), OTHER.read_bytes()
        self.send('a.zip', self.zip({'Photos/1.JPG': one})); self.send('b1.zip', self.zip({'Photos/1.JPG': two})); self.send('b2.zip', self.zip({'Photos/Photo Details.csv': line('1.JPG')}))
        self.send('c.zip', self.zip({'P/c:d.jpg': one + b'1', 'P/caf\u00e9.jpg': one + b'2', 'P/E.jpg': one + b'3', 'P/e.jpg': one + b'4', 'P/Photo Details.csv': line('c:d.jpg', 'cafe\u0301.jpg', 'e.jpg')}))
        self.send('d.zip', self.zip({'P/open.jpg': one + b'5'})); self.read()
        self.assertEqual([os.path.basename(x['path']) for x in self.s.all("SELECT * FROM item WHERE sees='family'")], ['open.jpg'])

    def test_a_film_hidden_at_apple_from_a_folder(self):
        d = pathlib.Path(self.t, 'ic', 'Photos'); d.mkdir(parents=True); (d / 'v.MOV').write_bytes(b'film'); (d / '1.JPG').write_bytes(PHOTO.read_bytes())
        (d / 'Photo Details.csv').write_text('imgName,fileChecksum,favorite,hidden,deleted,originalCreationDate\nv.MOV,x,no,yes,no,"Saturday June 3,2023 4:32 PM GMT"\n'); bring.folder(self.s, str(d.parent), lambda x: None); self.read()
        self.assertEqual({os.path.basename(x['path']): x['sees'] for x in self.s.all('SELECT * FROM item')}, {'v.MOV': 'held', '1.JPG': 'family'})

    def test_a_scanner_again_and_again(self):
        d = pathlib.Path(self.t, 'scans'); d.mkdir(); (d / '1.jpg').write_bytes(PHOTO.read_bytes()); said = []
        bring.folder(self.s, str(d), said.append); self.read(); (d / '2.jpg').write_bytes(OTHER.read_bytes()); bring.folder(self.s, str(d), said.append); self.read()
        self.assertTrue(said[0].startswith('1 files copied, 0 were')); self.assertTrue(said[1].startswith('1 files copied, 1 were')); self.assertEqual(len(list(d.iterdir())), 2)
        for bad in (self.a, self.t, self.a + '/originals'):
            with self.assertRaises(Stop): bring.folder(self.s, bad)

    def test_new_scan_and_from_on_the_command_line(self):
        d = pathlib.Path(self.t, 'box'); d.mkdir(); (d / '1.jpg').write_bytes(PHOTO.read_bytes())
        self.assertFalse(run('-a', self.a, 'add', '--from', d, '--scan')[0]); self.assertEqual(self.s.one('SELECT date_from FROM item')[0], 'scan'); self.assertFalse(run('-a', self.t + '/second', 'new', '--title', 'x')[0])


class Saying(Archive):
    def test_words_that_nobody_said_are_refused(self):
        i = self.talk((1.0, 'I was born in Bern in 1931.')); r = [{'do': 'fact', 'person': self.person('Max Example'), 'kind': 'birth', 'date': '1931', 'place': 'Bern'}]
        with self.assertRaises(Stop): propose.add(self.s, dict(said_by='Max', item=i, proposals=[dict(quote='I was born in Paris', records=r)]))
        with self.assertRaises(Stop): propose.add(self.s, dict(said_by='Max', item=i, proposals=[dict(quote='born in Bern', records=[{'do': 'hold', 'id': i}])]))
        self.assertEqual(propose.waiting(self.s), [])

    def test_a_proposal_waits_for_a_person(self):
        m = self.person('Max Example'); i = self.talk((1.0, 'I was born in Bern in 1931.')); l = propose.find([(1.0, 'I was born in Bern in 1931.')], m, {}); self.assertEqual(propose.add(self.s, dict(said_by='Max', item=i, proposals=l)), 1); self.assertEqual(propose.add(self.s, dict(said_by='Max', item=i, proposals=l)), 0)
        self.assertEqual(self.s.one('SELECT count(*) FROM fact')[0], 0); p, = propose.waiting(self.s)
        with self.assertRaises(Stop): propose.answer(self.s, p['id'], True, '')
        propose.answer(self.s, p['id'], True, 'Rosa', '1932', 'Bern'); f = self.s.one("SELECT f.*, s.title t, s.item_id FROM fact f JOIN source s ON s.id=f.source_id WHERE f.kind='birth'")
        self.assertEqual((f['date'], f['place'], f['said_by'], f['item_id']), ('1932', 'Bern', 'Max', i)); self.assertIn('checked by Rosa', f['t']); self.assertEqual(propose.waiting(self.s), [])
        with self.assertRaises(Stop): propose.answer(self.s, p['id'], True, 'Rosa')

    def test_a_no_writes_nothing(self):
        m = self.person('Max Example'); i = self.talk((1.0, 'we moved to Basel in 1950')); propose.add(self.s, dict(said_by='Max', item=i, proposals=propose.find([(1.0, 'we moved to Basel in 1950')], m, {}))); before = self.s.one('SELECT count(*) FROM fact')[0]
        propose.answer(self.s, propose.waiting(self.s)[0]['id'], False, 'Rosa'); self.assertEqual(self.s.one('SELECT count(*) FROM fact')[0], before)

    def test_only_plain_sentences_are_found(self):
        f = lambda t: [(p['records'][0]['person'], p['records'][0]['kind'], p['records'][0]['date'], p['records'][0].get('place')) for p in propose.find([(0, t)], 'me', {'Ada Example': 'ada'})]
        self.assertEqual(f('Well, I was born on March 4, 1931, in Bern.'), [('me', 'birth', '1931-03-04', 'Bern')]); self.assertEqual(f('Ada Example died in 1980'), [('ada', 'death', '1980', None)])
        for t in ('He was born in 1931', 'I was born in a barn', 'They said I was there in 1931'): self.assertEqual(f(t), [], t)

    def test_a_date_as_americans_write_it(self):
        m = self.person('Max Example'); i = self.put('photos/a.jpg', PHOTO.read_bytes())
        self.say({'do': 'fact', 'person': m, 'kind': 'birth', 'date': 'March 4, 1931'}, {'do': 'item', 'item': i, 'date': 'Mar 4 1964'}, {'do': 'story', 'title': 'The boat', 'text': 'It leaked.', 'date': 'July 1964'})
        self.assertEqual([self.s.one(f'SELECT date FROM {t}')[0] for t in ('fact', 'item', 'story')], ['1931-03-04', '1964-03-04', '1964-07'])

    def test_a_date_that_cannot_be_read_stays_as_written(self):
        self.say({'do': 'fact', 'person': self.person('Max Example'), 'kind': 'birth', 'date': 'the Easter after March 4, 1931'}); self.assertEqual(self.s.one('SELECT date FROM fact')[0], 'the Easter after March 4, 1931')

    def test_a_date_put_right_by_hand(self):
        i = self.talk((1.0, 'I was born in Bern in 1931.')); propose.add(self.s, dict(said_by='Max', item=i, proposals=propose.find([(1.0, 'I was born in Bern in 1931.')], self.person('Max Example'), {})))
        propose.answer(self.s, propose.waiting(self.s)[0]['id'], True, 'Rosa', 'March 4, 1931', 'Bern'); self.assertEqual(self.s.one("SELECT date FROM fact WHERE kind='birth'")[0], '1931-03-04')

    def test_the_date_in_the_corner(self):
        d = lambda t: {k: str(v) for k, v in words.stamps(t).items()}
        self.assertEqual(d('DEC 24 1989'), {'mdy': '1989-12-24', 'dmy': '1989-12-24'}); self.assertEqual(d('24.12.89'), {'dmy': '1989-12-24'}); self.assertEqual(d('3/ 4/92'), {'mdy': '1992-03-04', 'dmy': '1992-04-03'})
        for t in ('PM 3:41', '12:30:15', 'PLAY', 'FEB 31 1990'): self.assertEqual(d(t), {}, t)

    def test_heard_words_do_not_push_out_checked_ones(self):
        i = self.talk((0.0, 'heard')); self.say({'do': 'words', 'item': i, 'words': [[0, 'as Rosa read it']], 'by': 'Rosa', 'checked': True}); self.assertEqual(words.wanted(self.s, 'all', ('recording',), again=True), [])


class Talking(Archive):
    def test_a_good_talk(self):
        m = self.person('Max Example'); i = self.put('photos/a.jpg', PHOTO.read_bytes()); self.say({'do': 'in', 'item': i, 'person': 'Max Example'}, {'do': 'item', 'item': i, 'date': '1964'})
        q = interview.ask(self.s, m); self.assertLessEqual(len(q), 18); self.assertEqual(q[0]['q'], interview.FIRST[0]); self.assertEqual(q[-1]['q'], interview.LAST[-1][0]); self.assertEqual(len({x['q'] for x in q}), len(q)); self.assertTrue(all(x['more'] for x in q))
        self.assertTrue(any(x['photo'] == i and 'This is you in 1964' in x['q'] for x in q)); self.assertIn('Take the picture along', interview.paper(self.s, m, 'Max'))

    def test_held_things_are_not_asked(self):
        i = self.put('photos/a.jpg', PHOTO.read_bytes()); m = self.person('Max Example'); self.say({'do': 'in', 'item': i, 'person': m}, {'do': 'hold', 'id': i}, {'do': 'hold', 'id': m}); t = json.dumps(interview.ask(self.s)); self.assertNotIn('Max', t); self.assertNotIn(i, t)


class Repairing(Archive):
    def copy(self, by='Rosa', faces=0):
        i = self.put('photos/a.jpg', PHOTO.read_bytes()); self.say({'do': 'item', 'item': i, 'title': 'At the lake', 'date': '1964'}); new = self.t + '/new.jpg'; pathlib.Path(new).write_bytes(OTHER.read_bytes())
        return i, repair.keep(self.s, repair.source(self.s, i)[0], new, dict(did=['dust and small scratches taken out'], faces=faces, color=0), by)

    def test_the_original_stays(self):
        i, c = self.copy(faces=1); self.assertEqual(pathlib.Path(self.a, 'originals/photos/a.jpg').read_bytes(), PHOTO.read_bytes()); m = self.s.one('SELECT * FROM made WHERE item_id=?', c); self.assertEqual((m['from_id'], m['faces'], m['said_by']), (i, 1, 'Rosa'))
        with quiet(): command.build(self.s, self.a)
        self.assertEqual(site.collect(self.s.db, 'family')[0]['items'][c]['made']['from'], i); self.assertEqual(check.archive(self.a, True) + check.pages(self.a, self.a + '/site'), []); self.read(); self.assertEqual(self.s.one('SELECT count(*) FROM item')[0], 2)

    def test_not_without_asking(self):
        with self.assertRaises(Stop): self.copy(by='')
        with self.assertRaises(Stop): repair.run(self.s, 'photos/a.jpg', {'dust': True}, None)
        with self.assertRaises(Stop): repair.make(self.s, 'photos/a.jpg', {'beauty': True}, self.t + '/x.jpg')

    def test_a_copy_asks_the_people_of_the_original(self):
        i, c = self.copy(); self.say({'do': 'in', 'item': i, 'person': self.person('Max Example')}); self.assertTrue(any('Max' in str(w) for w in public.waits(self.s.db, 'item', c)))

    def test_always_from_the_original(self):
        i, c = self.copy(); self.assertEqual(repair.source(self.s, c)[0]['id'], i)


class Faces(Archive):
    def test_a_yes_comes_first(self):
        with self.assertRaisesRegex(Stop, 'Ask first'): faces.find(self.s)

    def test_groups_wait_and_can_be_forgotten(self):
        i, j = self.put('photos/a.jpg', PHOTO.read_bytes()), self.put('photos/b.jpg', OTHER.read_bytes()); command.allow(self.s, 'faces', 'yes', 'Rosa')
        got = [dict(faces=[dict(item=i, box=[.1, .1, .2, .2]), dict(item=j, box=[.3, .1, .2, .2])], like=[])]
        with mock.patch.object(tools, 'need'), mock.patch.object(tools, 'helper', return_value=got): os.makedirs(faces.keep(self.s)); faces.find(self.s, lambda *_: 0); faces.find(self.s, lambda *_: 0)
        g, = faces.waiting(self.s); self.assertEqual(len(g['faces']), 2); self.assertEqual(faces.split(self.s, g['label'], {j}), 1); self.assertEqual(len(faces.waiting(self.s)[0]['faces']), 1); self.assertEqual(faces.alone(self.s)[0][0], j)
        self.assertEqual(self.s.one('SELECT count(*) FROM person')[0], 0); faces.forget(self.s); self.assertEqual(faces.waiting(self.s), []); self.assertFalse(os.path.exists(faces.keep(self.s)))


class Tools(Archive):
    def test_nothing_comes_without_a_yes(self):
        said = []
        with mock.patch.object(tools, 'fetch') as f, mock.patch.object(tools.subprocess, 'run') as r:
            for n in tools.CATALOG: tools.get(n, None, said.append)
        f.assert_not_called(); r.assert_not_called(); self.assertTrue(all('Nothing was loaded' in t for t in said))

    def test_a_wrong_file_is_thrown_away(self):
        def load(args, **k): pathlib.Path(args[args.index('-o') + 1]).write_bytes(b'something else'); return mock.Mock(returncode=0)
        to = self.t + '/m/x.onnx'
        with mock.patch.object(tools.shutil, 'which', return_value='curl'), mock.patch.object(tools.subprocess, 'run', load), self.assertRaisesRegex(Stop, 'thrown away'): tools.fetch('https://example.org/x.onnx', to, '0' * 64, 5)
        self.assertEqual(os.listdir(self.t + '/m'), [])

    def test_the_list(self):
        for n, t in tools.CATALOG.items():
            self.assertTrue(all(t[k] for k in ('does', 'license', 'know', 'needs', 'page', 'mb')), n)
            for _, url, sha, size in t['models']: self.assertTrue(url.startswith('https://')); self.assertRegex(sha, '^[0-9a-f]{64}$'); self.assertGreater(size, 0); self.assertNotRegex(url, '/(main|master|latest)/')
        self.assertIn('faces', tools.show()); self.assertIn('Python 3.9', tools.show())
        with self.assertRaisesRegex(Stop, 'tools get speech'): words.hear(self.s, 'all')


class Pages(Archive):
    def setUp(self):
        super().setUp(); self.photo = self.put('photos/a.jpg', PHOTO.read_bytes()); self.max = self.person('Max Example')
        with quiet(): command.build(self.s, self.a)
        self.w = live.Work(self.a, lambda s, a: self.read_with(s), say=lambda *_: 0)
        self.w.data = json.loads(pathlib.Path(self.a, 'site/data.js').read_text('utf-8')[len('window.FAMILY='):].rstrip().rstrip(';'))
        self.h = self.serve(live.handler(self.w))
    def read_with(self, s):
        with quiet(): command.add(s, self.a)
    def serve(self, h):
        s = serve.Server(('127.0.0.1', 0), h); threading.Thread(target=s.serve_forever, daemon=True).start(); self.addCleanup(s.server_close); self.addCleanup(s.shutdown); return s.server_port
    def ask(self, port, method, path, body=None, **h):
        c = http.client.HTTPConnection('127.0.0.1', port, timeout=20); c.request(method, path, body, h); r = c.getresponse(); b = r.read(); c.close(); return r.status, b, dict(r.getheaders())
    def post(self, name, body=b'{}', **h):
        st, b, _ = self.ask(self.h, 'POST', '/live/' + name, body if isinstance(body, bytes) else json.dumps(body).encode(), **{'X-Mementa': self.w.key, 'Origin': f'http://127.0.0.1:{self.h}', 'Content-Type': 'application/json', **h}); return st, json.loads(b) if b[:1] == b'{' else b

    def test_only_the_page_itself_may_ask(self):
        self.assertEqual(self.post('state')[0], 200); self.assertEqual(self.post('state', **{'X-Mementa': 'x'})[0], 403); self.assertEqual(self.post('state', Host='evil.example')[0], 403); self.assertEqual(self.post('state', Host='127.0.0.1:8890@evil.example')[0], 403)
        self.assertEqual(self.post('_meta')[0], 400); self.assertEqual(self.post('store')[0], 400); self.assertEqual(self.post('state', b'[1]')[0], 400)

    def test_who_may_look(self):
        w = lambda **k: self.post('looker', dict(dict(by='Rosa', address='max.example@example.org', how='new'), **k))[0]; who = lambda: [(x['address'], x['who'], x['name']) for x in self.post('lookers')[1]['lookers']]
        self.assertEqual(self.post('guess', dict(address='max@example.org'))[1], {'likely': [self.max]}); self.assertEqual(self.post('guess', dict(address='zzz@example.org'))[1], {'likely': []})
        for k in (dict(), dict(person='nobody'), dict(person=self.max, by=''), dict(person=self.max, address='max'), dict(person=self.max, how='change'), dict(how='off'), dict(person=self.max, how='x'), {'is': 'king'}, {'is': 'not in the tree'}): self.assertEqual(w(**k), 400, k)
        self.assertEqual(w(person=self.max, address=['max.example@example.org']), 400); self.assertEqual(w(person=self.max, address='m\u0430x@example.org'), 400)
        gone = self.person('Old Example'); self.say({'do': 'living', 'person': gone, 'value': 'no'}); self.assertEqual(w(person=gone), 400)      # who has died cannot look
        self.assertEqual(who(), []); self.assertEqual(w(person=self.max), 200); self.assertEqual(who(), [('max.example@example.org', 'person', 'Max Example')])
        self.assertEqual(w(**{'is': 'guest'}), 400); self.assertEqual(w(address=' MAX.example@example.org', **{'is': 'guest'}), 400); self.assertEqual(who()[0][1], 'person')      # a new one never writes over one that is there
        self.assertEqual(w(how='change', **{'is': 'guest', 'says': 'Lin'}), 200); self.assertEqual(who()[0][1], 'guest'); self.assertEqual(w(how='off'), 200); self.assertEqual(who(), [])

    def test_text_is_text_and_a_hidden_person_is_named_as_hidden(self):
        add = lambda **k: self.post('looker', dict(dict(by='Rosa', address='kay@example.org', how='new'), **k))[0]
        self.assertEqual(add(**{'is': 'guest', 'says': ['x']}), 400); self.assertEqual(add(**{'is': 'guest', 'by': ['Rosa']}), 400); self.assertEqual(self.post('lookers')[1]['lookers'], [])
        p = self.max; self.assertEqual(add(person=p), 200); held = lambda: [bool(x['held']) for x in self.post('lookers')[1]['lookers']]; self.assertEqual(held(), [False])
        with contextlib.redirect_stdout(io.StringIO()): write.run(self.s, dict(said_by='Rosa', records=[dict(do='hold', id=p)]))
        self.assertEqual(held(), [True]); out = io.StringIO()
        with contextlib.redirect_stdout(out): command.visitor(self.s, None, None, None)
        self.assertIn('opens nothing', out.getvalue()); self.assertNotIn('#/i/', out.getvalue())
        self.assertEqual(self.post('looker', dict(by='Rosa', address='kay@example.org', how='off'))[0], 200); self.assertEqual(self.post('guess', dict(address='max@example.org'))[1], {'likely': []})
        self.assertEqual(add(**{'is': 'guest', 'says': 'a' * 81}), 400)

    def test_who_may_look_is_only_for_the_page_here(self):
        from mementa import door
        for n in ('lookers', 'guess', 'looker'):
            self.assertEqual(self.post(n, **{'X-Mementa': 'x'})[0], 403); self.assertEqual(self.post(n, Host='evil.example')[0], 403); self.assertFalse([1 for l in door.MAY.values() if n in l])
        self.assertEqual(self.post('looker', dict(by='Rosa', address='max@example.org', how='new', person=self.max))[0], 200)
        with quiet(): command.build(self.s, self.a)
        for f in pathlib.Path(self.a, 'site').rglob('*.js'): self.assertNotIn('max@example.org', f.read_text('utf-8'), f)

    def test_a_recording_in_pieces(self):
        _, r = self.post('rec_begin', dict(what='told', by='Max Example', mime='audio/webm;codecs=opus')); q = f"rec_more?rec={r['rec']}&n="
        self.assertEqual(self.post(q + '0', b'one ')[1], {'next': 1}); self.assertEqual(self.post(q + '0', b'one ')[1], {'next': 1}); self.assertEqual(self.post(q + '2', b'gap')[0], 400); self.assertEqual(self.post(q + '1', b'two')[0], 200)
        self.post('rec_mark', dict(rec=r['rec'], t=0, photo=self.photo)); _, e = self.post('rec_end', dict(rec=r['rec'], seconds=7)); i = self.s.one('SELECT * FROM item WHERE id=?', e['item'])
        self.assertEqual(pathlib.Path(self.a, 'originals', i['path']).read_bytes(), b'one two'); self.assertTrue(i['path'].startswith('recordings/told/')); self.assertTrue(self.s.one('SELECT 1 FROM mark WHERE item_id=? AND about_id=?', i['id'], self.photo)); self.assertTrue(self.s.one("SELECT 1 FROM item_person WHERE item_id=? AND person_id=? AND role='speaks'", i['id'], self.max))
        self.assertEqual(self.post('rec_end', dict(rec=r['rec']))[0], 400)

    def test_a_dead_battery_loses_nothing(self):
        _, r = self.post('rec_begin', dict(what='interview', by='Max Example', mime='audio/mp4')); self.post(f"rec_more?rec={r['rec']}&n=0", b'sound'); self.w.rescue(); self.assertTrue(self.s.one("SELECT 1 FROM item WHERE path LIKE 'recordings/interviews/%.m4a'")); self.assertEqual(os.listdir(self.a + '/cache/rec'), [])

    def test_a_talk_ends_while_a_zip_is_unpacked(self):
        held, free = threading.Event(), threading.Event()
        def zip_():
            with bring.ONE: held.set(); free.wait(20)
        t = threading.Thread(target=zip_); t.start(); held.wait(); at = time.time(); got = []
        for b in (b'first', b'second'):
            _, r = self.post('rec_begin', dict(what='interview', by='Ann Example', mime='audio/mp4')); self.post(f"rec_more?rec={r['rec']}&n=0", b)
            got.append(self.s.one('SELECT path FROM item WHERE id=?', self.post('rec_end', dict(rec=r['rec']))[1]['item'])[0])
        took = time.time() - at; free.set(); t.join()
        self.assertLess(took, 15); self.assertEqual([pathlib.Path(self.a, 'originals', p).read_bytes() for p in got], [b'first', b'second'])

    def test_an_empty_recording_is_none(self):
        _, r = self.post('rec_begin', dict(what='interview', by='Max', mime='audio/mp4')); self.assertEqual(self.post('rec_end', dict(rec=r['rec']))[1], {'item': None})

    def test_adding_on_the_page(self):
        st, r = self.post('add?name=b.jpg&folder=', OTHER.read_bytes()); self.assertEqual((st, r['twice']), (200, False)); self.assertEqual(self.post('added', dict(paths=[r['path']], scan=True, by='Rosa'))[1], {'new': 1, 'waits': True}); self.assertEqual(self.s.one('SELECT date_from FROM item WHERE path=?', r['path'])[0], 'scan')

    def test_a_place_from_one_press_on_the_map(self):
        w = lambda **k: self.post('where', dict(item=self.photo, by='Rosa', **k)); self.assertEqual(self.post('spot', dict(item=self.photo))[1]['x']['id'], self.photo)
        self.assertEqual(w(date='July 1964', place='The lake', at=[46.70001, 7.7])[0], 200); r = self.s.one('SELECT * FROM item WHERE id=?', self.photo); self.assertEqual((r['date'], r['place'], r['place_from']), ('1964-07', 'The lake', 'told by Rosa'))
        self.assertEqual([tuple(x) for x in self.s.all('SELECT name, lat, lon, said_by FROM place')], [('The lake', 46.7, 7.7, 'Rosa')]); self.assertEqual(site.collect(self.s.db, 'family')[0]['places'], {'The lake': [46.7, 7.7]})
        self.assertEqual(w(place='the LAKE')[0], 200); self.assertEqual(self.s.one('SELECT place FROM item WHERE id=?', self.photo)[0], 'The lake')      # one place, not two

    def test_a_place_that_cannot_be(self):
        for k in (dict(place='x', at=[99, 0]), dict(place='x', at=['nan', 0]), dict(at=[1, 1]), dict(), dict(date='long ago'), dict(place='x', at=[1])): self.assertEqual(self.post('where', dict(item=self.photo, by='Rosa', **k))[0], 400, k)
        self.assertEqual(self.post('where', dict(item=self.photo, place='x'))[0], 400); self.assertEqual(self.post('where', dict(item='nothing', by='Rosa', place='x'))[0], 400); self.assertFalse(self.s.all('SELECT * FROM place')); self.assertIsNone(self.s.one('SELECT place FROM item WHERE id=?', self.photo)[0])

    def test_a_document_on_the_page(self):
        st, r = self.post('add?name=deed.jpg&folder=&paper=1', OTHER.read_bytes()); self.assertEqual(st, 200); self.assertTrue(r['path'].startswith('letters/'))

    def door(self, what):
        d = door.Door(self.w, what, self.w.pictures('new') if what == 'tell' else [], ip='127.0.0.1'); self.addCleanup(d.close); return d
    def knock(self, d, name, body=b'{}', cookie=None, secret=None, method='POST'):
        return self.ask(d.port, method, f'/{secret or d.secret}/{name}', body if method == 'POST' else None, **{'X-Mementa': 'door', 'Origin': f'http://127.0.0.1:{d.port}', 'Content-Type': 'application/json', **({'Cookie': cookie} if cookie else {})})

    def test_the_door_lets_one_device_in(self):
        d = self.door('add'); self.assertEqual(self.knock(d, '', method='GET')[0], 200); self.assertEqual(self.knock(d, '', secret='wrong-secret-1234', method='GET')[0], 404); self.assertEqual(self.knock(d, 'add?name=b.jpg', b'x')[0], 403)
        st, _, h = self.knock(d, 'hello'); c = h['Set-Cookie'].split(';')[0]; self.assertEqual(st, 200); self.assertEqual(self.knock(d, 'hello')[0], 403); self.assertEqual(self.knock(d, 'hello', cookie=c)[0], 200)
        self.assertEqual(self.knock(d, 'add?name=b.jpg&folder=', OTHER.read_bytes(), c)[0], 200)
        for n in ('state', 'tell', 'where', 'spot', 'faces', 'answer', 'door_open', 'rec_begin'): self.assertEqual(self.knock(d, n, cookie=c)[0], 404, n)
        for p in ('data.js', 'index.html', 'm/' + self.w.data['items'][self.photo]['s'], '../archive.sqlite'): self.assertEqual(self.knock(d, p, cookie=c, method='GET')[0], 404, p)
        d.close(); self.assertRaises(OSError, self.knock, d, 'hello')

    def test_the_door_for_telling_shows_only_its_pictures(self):
        d = self.door('tell'); c = self.knock(d, 'hello')[2]['Set-Cookie'].split(';')[0]; m = 'm/' + self.w.data['items'][self.photo]['s']; self.assertEqual(self.knock(d, m, method='GET')[0], 404); self.assertEqual(self.knock(d, m, cookie=c, method='GET')[0], 200); self.assertEqual(self.knock(d, 'add?name=b.jpg', b'x', c)[0], 404)
        r = json.loads(self.knock(d, 'rec_begin', json.dumps(dict(what='interview', by='Max', mime='video/mp4')).encode(), c)[1])['rec']; self.assertEqual(self.knock(d, 'rec_mark', json.dumps(dict(rec=r, t=0, photo='another')).encode(), c)[0], 400)

    def test_the_door_shuts_when_the_page_is_gone(self):
        with mock.patch.object(door, 'QUIET', 0): d = self.door('add'); time.sleep(1.5)
        self.assertIsNone(d.server); self.assertEqual(d.alive(), dict(open=False, used=False, count=0))


class Small(unittest.TestCase):
    def test_the_code_repairs_itself(self):
        """the words of a code and their repair words divide without a rest"""
        d = [0x40, 0xd2, 0x75, 0x47, 0x76, 0x17, 0x32, 0x06, 0x27, 0x26, 0x96, 0xc6, 0xc6, 0x96, 0x70, 0xec]      # an example that is in many books, version 1-M
        self.assertEqual(qr.repair_words(d, 10), [0xbc, 0x2a, 0x90, 0x13, 0x6b, 0xaf, 0xef, 0xfd, 0x4b, 0xe0])

    def test_the_shape_of_the_code(self):
        for t, n in (('http://10.0.0.5:80/x/', 25), ('http://192.168.1.23:54321/AbCdEfGhIjKlMnOp/', 29)):
            m = qr.matrix(t); self.assertEqual((len(m), {len(r) for r in m}), (n, {n})); self.assertTrue(all(m[0][:7])); self.assertFalse(any(m[7][:8])); self.assertNotIn(None, [c for r in m for c in r])
        with self.assertRaises(ValueError): qr.matrix('x' * 200)

    def test_an_archive_of_the_first_version_opens(self):
        with tempfile.TemporaryDirectory() as t:
            import sqlite3
            db = sqlite3.connect(t + '/archive.sqlite'); db.executescript((ROOT / 'mementa/schema.sql').read_text('utf-8')); db.execute('PRAGMA user_version=1'); db.commit(); db.close()
            s = Store(t + '/archive.sqlite'); self.assertEqual((s.one('SELECT count(*) FROM mark')[0], s.one('SELECT count(*) FROM made')[0], s.one("PRAGMA user_version")[0]), (0, 0, 7)); s.db.close()

    def test_the_helpers_stay_off_the_internet(self):
        for f in (ROOT / 'helpers').glob('*.py'):
            if f.name != 'common.py': self.assertIn('from common import', f.read_text('utf-8'), f.name)
        self.assertIn('socket.socket.connect', (ROOT / 'helpers/common.py').read_text('utf-8'))

    def test_the_docs_name_only_commands_that_exist(self):
        import re
        have = set(re.findall(r'mementa\.py (\w+)', command.__doc__))
        for f in (ROOT / 'docs').glob('*.md'): self.assertLessEqual(set(re.findall(r'mementa\.py ([a-z]+)', f.read_text('utf-8'))), have, f.name)


if __name__ == '__main__':
    unittest.main()
