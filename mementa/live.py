"""What the pages can do while mementa.py serve runs: add photos, record, name faces, repair, confirm. Only this computer reaches it (serve.py);
a phone reaches a small part of it, through a door that a person opens (door.py)."""
import base64, contextlib, html, json, math, os, re, secrets, threading, time, traceback, urllib.parse
from . import accounts, bring, door, faces, held, interview, looking, marks, pets, propose, repair, serve, site, tools, tap, waits, where, who, words, worth, write
from .imports import folder
from .store import Stop, Store, read, same, short

PAGES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'live-pages')
MORE = [['live/#held', 'Hidden photos'], ['live/people/', 'People and names']]      # what the front page here offers, and the folder of pages does not know
WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'web')
SOUND = {'audio/webm': '.weba', 'audio/mp4': '.m4a', 'audio/x-m4a': '.m4a', 'audio/m4a': '.m4a', 'audio/aac': '.aac', 'audio/ogg': '.ogg', 'audio/mpeg': '.mp3', 'audio/wav': '.wav', 'audio/x-wav': '.wav', 'audio/3gpp': '.3gp',
         'video/mp4': '.mp4', 'video/quicktime': '.mov', 'video/webm': '.webm', 'video/3gpp': '.3gp'}


class Work:
    def __init__(self, a, add, sample=False, say=print):
        self.a, self._add, self.sample, self.say = a, add, sample, say
        self.lock, self.key, self.jobs, self.trials, self.door = threading.RLock(), secrets.token_urlsafe(16), {}, {}, None
        self.data, self.version, self.dirty, self.who = {}, 0, threading.Event(), who.Who(self)
        self.inside_, self.came, self.seeking, self.again, self.seekers, self.marking = {}, {}, False, False, set(), False      # who signed in: {word of the cookie: (account, its lock)}; who added a file that is not in the archive yet: {path: account or None}
        self.pets, self.house, self.own = pets.Pets(self), where.Where(self), {}
        os.makedirs(a + '/cache/rec', exist_ok=True)
        if os.path.exists(a + '/cache/came.json'):      # Mementa was ended between a file and the archive: it stays the file of the one who sent it
            with open(a + '/cache/came.json', encoding='utf-8') as f:
                self.came = json.load(f)

    @contextlib.contextmanager
    def store(self):
        with self.lock:
            s = Store(self.a + '/archive.sqlite')
            try:
                yield s
            finally:
                s.db.close()

    # ---- who signed in. Each person who added pictures has a page "Who is this?" of their own ----
    def signed(self, word):
        """-> the account, or None. A new link from the keeper ends what was open"""
        i, lock = self.inside_.get(word, (None, None)) if word else (None, None)
        if i:
            with self.store() as s:
                r = s.one('SELECT lock FROM account WHERE id=?', i)
            if not r or r['lock'] != lock:
                self.inside_.pop(word, None)
                return None
        return i

    def uploader(self, i):
        """has this account added a picture that is on the pages, or that waits for this account?"""
        if not i:
            return False
        with self.store() as s:
            return bool(accounts.asked(s, i))

    def whose(self, i, what):
        """the page of this account alone: what it said since Mementa was started"""
        with self.lock:
            return self.own.setdefault((what, i), dict(who=who.Who, tap=tap.Tap, new=waits.New)[what](self, i))

    def sign_state(self, o):
        with self.store() as s:
            l = [dict(id=r['id'], name=r['name']) for r in s.all('SELECT id, name FROM account WHERE lock IS NOT NULL ORDER BY name')]
            taken = {r[0] for r in s.all('SELECT person_id FROM account WHERE person_id IS NOT NULL')}
            me = o['acc'] and s.one('SELECT name FROM account WHERE id=?', o['acc'])[0]
            new = o['acc'] and waits.line(s.db, o['acc'])
            free = [dict(id=r['id'], name=r['name']) for r in s.all("SELECT id, name FROM person WHERE sees<>'held' AND living<>'no' ORDER BY name") if r['id'] not in taken]
        return dict(accounts=l, people=free, me=me, mine=self.uploader(o['acc']), least=accounts.LEAST, **(dict(new=new) if new else {}))

    def sign_in(self, o):
        """with a passcode, with the word of a link, or with a name that nobody has yet. -> (the answer, the word for the cookie)"""
        with self.store() as s:
            if o.get('code'):
                i = accounts.claim(s, o['code'], o.get('word'))
            elif o.get('new'):
                i = accounts.make(s, o.get('name'), o.get('person'), o.get('word'))
            else:
                i = accounts.enter(s, str(o.get('id')), o.get('word'))
            lock = s.one('SELECT lock FROM account WHERE id=?', i)[0]
        word = secrets.token_urlsafe(24)
        self.inside_[word] = (i, lock)
        return dict(mine=self.uploader(i)), word

    def sign_out(self, word):
        i = self.inside_.pop(word, (None,))[0]
        if self.door and self.door.acc == i:
            self.door_close({})
        return {}

    def sent(self, paths, acc):
        """who sent which file. It is written down at once: nobody else may get it, whatever happens to this program"""
        with self.lock:
            self.came.update(dict.fromkeys(paths, acc))
            self.keep_came()

    def keep_came(self):
        f = self.a + '/cache/came.json'
        with open(f + '.new', 'w', encoding='utf-8') as h:
            json.dump(self.came, h)
        os.replace(f + '.new', f)

    # ---- after new pictures came, the programs that have a yes look at them by themselves: first for what a person should look at first, then for faces. Only on this computer ----
    def looks_for(self, acc):
        return self.seeking and acc in self.seekers

    def seek(self, of=()):
        """of: the accounts that added something"""
        with self.store() as s:
            may = faces.allowed(s) and tools.ready('faces')
            if not may and not any(marks.ready(k) for k in marks.wanted(s)):
                return
        with self.lock:
            self.seekers |= set(of) if may else set()
            if self.seeking:
                self.again = True
                return
            self.seeking = self.marking = True

        def go():
            while True:
                s = Store(self.a + '/archive.sqlite')
                quiet = lambda *_: 0
                for what, run in (('The new photos were not looked at', lambda: marks.find(s, say=quiet)), ('The faces in the new pictures were not found', lambda: faces.find(s, say=quiet) if self.seekers else None)):
                    try:
                        run()
                    except Exception as e:
                        self.say(f'{what}: {e}' if isinstance(e, Stop) else what + '.')
                        if not isinstance(e, Stop):
                            traceback.print_exc()
                    self.marking = False
                s.db.close()
                with self.lock:
                    if not self.again:
                        self.seeking = False
                        self.seekers.clear()
                        return
                    self.again, self.marking = False, True
        threading.Thread(target=go, daemon=True).start()

    # ---- the pages are made again a moment after something changed ----
    def begin(self):
        with open(self.a + '/site/data.js', encoding='utf-8') as f:
            self.data = json.loads(f.read()[len('window.FAMILY='):].rstrip().rstrip(';'))
        self.rescue()
        threading.Thread(target=self._builder, daemon=True).start()
        with self.store() as s:
            left = any(marks.wanted(s) - set(r[0].split()) for r in s.all('SELECT looked FROM waits WHERE done=0'))
        if left:      # files that came with mementa.py add, or before the yes
            self.seek()

    def _builder(self):
        while True:
            self.dirty.wait()
            time.sleep(1.2)
            self.dirty.clear()
            try:
                db = read(self.a + '/archive.sqlite')
                self.data = site.build(db, self.a, self.a + '/site', say=lambda *_: 0, sample=self.sample)
                db.close()
                self.version += 1
            except Exception:
                traceback.print_exc()

    def on_pages(self, i):
        """-> (id, what the pages know) of a file. The same file from two people is there once, under the id of one of them (site.once)"""
        I = self.data.get('items', {})
        if i not in I and re.fullmatch(r'[\w-]+', str(i)):
            with contextlib.closing(read(self.a + '/archive.sqlite')) as db:
                i = site.shown(db).get(i)
        return i, I.get(i)

    def item(self, i):
        """what a page needs to show one picture"""
        i, x = self.on_pages(i)
        return x and {k: x[k] for k in ('title', 'date', 'place', 's', 'm', 'l', 'r', 'kind') if k in x} | dict(id=i, who=[self.data['people'][w['id']]['name'] for w in x.get('who', []) if w['role'] == 'in' and w['id'] in self.data['people']])

    def pictures(self, about='new', value=None):
        """the pictures to talk about: a year, a person, one picture, or those that nobody has told about"""
        I = self.data.get('items', {})
        l = [i for i, x in I.items() if x['kind'] == 'photo' and x.get('s') and 'made' not in x]
        if about == 'item':
            l = [value] if value in I else []
        elif about == 'year':
            l = [i for i in l if (m := re.search(r'\d{4}', I[i].get('date') or '')) and m[0] == str(value)]
        elif about == 'person':
            l = [i for i in l if any(w['id'] == value for w in I[i].get('who', []))]
        else:
            told = {m[1] for x in I.values() for m in x.get('marks', [])}
            l = [i for i in l if i not in told]
        return [self.item(i) for i in l[:200]]

    # ---- what a page may ask for. Each gets the words of the page and answers with words ----
    def state(self, o):
        # A newly named pet or thing may still be waiting for the next build.
        if 'thing' in o:
            return dict(ready=str(o['thing']) in self.data.get('things', {}))
        with self.store() as s:
            people = [dict(id=r['id'], name=r['name'], living=r['living']) for r in s.all("SELECT id, name, living FROM person WHERE sees<>'held' ORDER BY name")]
            acc = o.get('acc')
            mine, new = accounts.asked(s, acc), waits.line(s.db, acc)
            wait = dict(held=len(held.shut(s.db, acc)), **(dict(faces=len(faces.waiting(s, mine, set().union(*waits.own(s.db, acc))))) if mine else {}), **(dict(new=new) if new else {}), right=len(propose.waiting(s)), pets=pets.waiting(s))
            may = faces.allowed(s)
            me = o.get('acc') and s.one('SELECT name FROM account WHERE id=?', o['acc'])[0]
        years = sorted({m[0] for x in self.data.get('items', {}).values() if x['kind'] == 'photo' and (m := re.search(r'\d{4}', x.get('date') or ''))})
        return dict(title=self.data.get('title'), people=people, years=years, waits=wait, version=self.version, busy=self.dirty.is_set(), faces_allowed=may, me=me, mine=bool(mine), looking=bool(mine) and self.looks_for(acc),
                    tools={n: dict(here=tools.ready(n), does=t['does'], mb=t['mb'], know=t['know']) for n, t in tools.CATALOG.items()})

    def tell(self, o):
        return dict(pictures=self.pictures(o.get('about', 'new'), o.get('value')))

    def questions(self, o):
        with self.store() as s:
            q = interview.ask(s, o.get('person'))
        return dict(questions=[dict(x, photo=self.item(x['photo']) if x['photo'] else None) for x in q])

    def added(self, o):
        """after the last file: the archive reads its folders"""
        paths, acc = {p for p in o.get('paths', []) if isinstance(p, str)}, o.get('acc')
        with self.store() as s:
            there, last = {r[0] for r in s.all('SELECT id FROM item')}, s.one('SELECT coalesce(max(id), 0) FROM change')[0]
            mine = lambda: {r['item_id'] for r in waits.rows(s.db, acc)}
            had, sent = mine(), dict(self.came)
            s.adds, s.sent = sent.get, sent      # the program itself wrote down who sent which file
            self._add(s, self.a)
            s.adds, s.sent = None, {}
            fresh = {r['path']: r['id'] for r in s.all('SELECT id, path FROM item') if r['id'] not in there}
            wait, own = {r[0] for r in s.all(waits.ITEMS)}, {}
            for p in [p for p in sent if p in fresh]:
                if sent[p]:
                    own.setdefault(sent[p], []).append(fresh[p])
            for i, l in own.items():
                accounts.give(s, i, l)
            for p in sent:
                self.came.pop(p, None)
            self.keep_came()
            new = mine() - had | {i for p, i in fresh.items() if i not in wait and sent.get(p, acc) == acc}      # what somebody else sent in the same minute is not told here
            if o.get('scan'):
                l = [fresh[p] for p in paths if p in fresh and fresh[p] in new and s.one("SELECT 1 FROM item WHERE id=? AND kind='photo'", fresh[p])]
                if l:
                    write.run(s, dict(said_by=short(o.get('by')) or 'the family', records=[dict(do='item', items=l, scan=True)]), own=l)
            if s.one(f"SELECT 1 FROM change_row WHERE change_id>? AND tbl NOT IN ('waits', 'added', 'ref') AND row_id NOT IN ({waits.ITEMS})", last):
                self.dirty.set()      # something for the pages of everybody. What waits leaves no sign, not even new pages
            left = bool(waits.rows(s.db, acc, False))
        if fresh:
            self.seek(own)
        return dict(new=len(new), waits=left and bool(new & wait))

    # ---- when and where: a person writes the day of a picture, and presses the map ----
    def spot(self, o):
        x = self.data.get('items', {}).get(str(o.get('item')))
        return dict(x=self.item(o['item']) if x else None, at=x and x.get('at'), places=self.data.get('places', {}))

    def where(self, o):
        by, i, date, name = short(o.get('by')), str(o.get('item')), short(o.get('date')), short(o.get('place'))
        if not by:
            raise Stop('Say who you are first.')
        with self.store() as s:
            if not s.one("SELECT 1 FROM item WHERE id=? AND sees<>'held'", i):
                raise Stop('This is not here.')
            old = next((r['name'] for r in s.all('SELECT name FROM place') if r['name'].lower() == name.lower()), None)
            name, r = old or name, []
            if o.get('at') is not None:
                lat, lon = (float(v) for v in o['at'])
                if not name:
                    raise Stop('Give the place a name first.')
                if not (math.isfinite(lat) and math.isfinite(lon) and abs(lat) <= 85 and abs(lon) <= 180):
                    raise Stop('This spot is not on the map.')
                r.append(dict(do='place', name=name, lat=round(lat, 4), lon=round(lon, 4)))
            new = {k: v for k, v in (('date', date), ('place', name)) if v}
            if new:
                r.append(dict(do='item', item=i, **new))
            if not r:
                raise Stop('Write when or where first.')
            write.run(s, dict(said_by=by, records=r))
        self.dirty.set()
        return {}

    # ---- what is in this picture: a person, a thing or a pet ----
    def tags(self, s, i):
        """who and what somebody saw in it, once each, also from the other open records of the same file. rows: every record that says so"""
        out = {}
        for x in (i, *(r['id'] for r in same(s.db, i) if site.family('item', r))):
            for r in s.all("SELECT x.id, 'person' what, p.name, x.sure, p.id of FROM item_person x JOIN person p ON p.id=x.person_id WHERE x.item_id=?1 AND x.role='in' AND p.sees<>'held' UNION ALL SELECT x.id, t.kind, t.name, x.sure, t.id FROM item_thing x JOIN thing t ON t.id=x.thing_id WHERE x.item_id=?1 AND t.sees<>'held'", x):
                out.setdefault(r['of'], dict(id=r['id'], what=r['what'], name=r['name'], sure=r['sure'], rows=[]))['rows'].append(r['id'])
        return list(out.values())

    def inside(self, o):
        i = str(o.get('item'))
        with self.store() as s:
            return dict(x=self.item(i),
                        there=self.tags(s, i),
                        known=[dict(id=r['id'], what=r['what'], name=r['name']) for r in s.all("SELECT id, 'person' what, name FROM person WHERE sees<>'held' UNION ALL SELECT id, kind, name FROM thing WHERE sees<>'held' ORDER BY name")])

    def tag(self, o):
        by, i, what, name = short(o.get('by')), str(o.get('item')), o.get('what'), short(o.get('name'))
        if not by:
            raise Stop('Say who you are first.')
        with self.store() as s:
            if not s.one("SELECT 1 FROM item WHERE id=? AND sees<>'held'", i):
                raise Stop('This is not here.')
            if o.get('out'):
                l = next((x['rows'] for x in self.tags(s, i) if o['out'] in x['rows']), None)
                if not l:
                    raise Stop('This is not here.')
                r = [dict(do='wrong', id=x) for x in l]
            else:
                if what not in ('person', 'thing', 'pet'):
                    raise Stop('Say what it is: a person, a thing or a pet.')
                t, key = ('person', 'person') if what == 'person' else ('thing', 'thing')
                also = '' if t == 'person' else f" AND kind='{what}'"
                l = [o['id']] if o.get('id') else [r['id'] for r in s.all(f'SELECT id FROM {t} WHERE name=? COLLATE NOCASE{also} AND id NOT IN ({waits.PEOPLE})', name)] if name else []
                if len(l) > 1:
                    raise Stop(f'{len(l)} are called {name}. Choose one from the list.')
                if not l and not name:
                    raise Stop('Say a name.')
                r = [] if l else [{'do': what, 'as': '@new', 'name': name}]
                r.append({'do': 'in' if t == 'person' else 'tag', 'item': i, key: l[0] if l else '@new'})
            write.run(s, dict(said_by=by, records=r))
        self.dirty.set()
        return {}

    def animal(self, o):
        """there is a cat or a dog in it, and somebody else may know which one"""
        by, i = short(o.get('by')), str(o.get('item'))
        if not by:
            raise Stop('Say who you are first.')
        with self.store() as s:
            if not s.one("SELECT 1 FROM item WHERE id=? AND kind IN ('photo','film') AND missing=0 AND sees<>'held'", i):
                raise Stop('This is not here.')
            write.run(s, dict(said_by=by, records=[dict(do='animal', item=i)]))
        return {}

    # ---- what else is worth a page: a car, a boat, a piano ----
    def ideas(self, o):
        with self.store() as s:
            return dict(ideas=worth.ideas(s, self.a, self.data.get('items', {})), said=worth.answers(s), looked=os.path.exists(pets.keep(s) + '/found.json'))

    def worth(self, o):
        with self.store() as s:
            worth.say(s, self.a, self.data.get('items', {}), o)
        self.dirty.set()
        return self.ideas({})

    def unworth(self, o):
        with self.store() as s:
            worth.back(s, o.get('word'), o.get('id'))
        self.dirty.set()
        return self.ideas({})

    # ---- recording: every few seconds a piece comes, so that nothing is lost when a battery ends ----
    def rec_begin(self, o):
        mime = short(o.get('mime')).split(';')[0].lower()
        if mime not in SOUND or o.get('what') not in ('interview', 'told') or not short(o.get('by')):
            raise Stop('This recording cannot be kept: say who speaks.')
        bring.room(self.a, 0)
        i = secrets.token_hex(8)
        self._meta(i, dict(what=o['what'], by=short(o['by']), person=o.get('person'), ext=SOUND[mime], day=time.strftime('%Y-%m-%d'), marks=[], next=0))
        open(f'{self.a}/cache/rec/{i}.part', 'wb').close()
        return dict(rec=i)

    def _meta(self, i, new=None):
        if not re.fullmatch(r'[0-9a-f]{16}', str(i)):
            raise Stop('There is no such recording.')
        f = f'{self.a}/cache/rec/{i}.json'
        if new is None:
            try:
                with open(f, encoding='utf-8') as h:
                    return json.load(h)
            except FileNotFoundError:
                raise Stop('This recording is finished already.')
        with open(f + '.new', 'w', encoding='utf-8') as h:
            json.dump(new, h, ensure_ascii=False)
        os.replace(f + '.new', f)

    def rec_more(self, q, stream, size):
        with self.lock:
            m, n = self._meta(q.get('rec')), int(q.get('n') or 0)
            if n > m['next']:
                raise Stop('A piece is missing. Please send it again.')
            b = stream.read(size)
            if len(b) != size:
                raise Stop('A piece did not come through to its end.')
            if n == m['next']:      # an older one was here already: the answer got lost, not the sound
                with open(f"{self.a}/cache/rec/{q['rec']}.part", 'ab') as f:
                    f.write(b)
                self._meta(q['rec'], dict(m, next=n + 1))
        return dict(next=n + 1)

    def rec_mark(self, o):
        with self.lock:
            m = self._meta(o.get('rec'))
            m['marks'].append(dict(t=round(float(o.get('t') or 0), 1), q=short(o.get('q'), 300) or None, photo=o.get('photo')))
            self._meta(o['rec'], m)
        return {}

    def rec_end(self, o):
        with self.lock:
            i = self.finish(o.get('rec'), o.get('seconds'))
        if not i:
            return dict(item=None)
        self.dirty.set()
        if tools.ready('speech'):
            self.words(dict(item=i))
        return dict(item=i, words=tools.ready('speech'))

    def finish(self, rec, seconds=None):
        m, part = self._meta(rec), f'{self.a}/cache/rec/{rec}.part'
        if not os.path.getsize(part):      # the button was pressed twice, nothing was said
            os.remove(part)
            os.remove(f'{self.a}/cache/rec/{rec}.json')
            return None
        kind = folder.KINDS[m['ext']]
        where = f"{'films' if kind == 'film' else 'recordings'}/{'interviews' if m['what'] == 'interview' else 'told'}"
        os.makedirs(f'{self.a}/originals/{where}', exist_ok=True)
        base = f"{where}/{bring.safe(m['day'] + ' ' + m['by'])}"
        n = 1
        while True:      # an empty file holds the name, so that nothing else can take it. No waiting for a large .zip here
            path = f"{base}{'' if n == 1 else f' {n}'}{m['ext']}"
            full = f'{self.a}/originals/{path}'
            try:
                os.close(os.open(full, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
                break
            except FileExistsError:
                n += 1
        try:
            return self._keep(rec, m, part, kind, path, full, seconds)
        except BaseException:
            if os.path.exists(part) and os.path.exists(full) and not os.path.getsize(full):
                os.remove(full)
            raise

    def _keep(self, rec, m, part, kind, path, full, seconds):
        with self.store() as s:
            photo = next((s.one("SELECT id, title FROM item WHERE id=? AND sees<>'held'", k['photo']) for k in m['marks'] if k.get('photo')), None) if m['what'] == 'told' else None
            who = s.all("SELECT id FROM person WHERE (id=? OR name=?) AND id NOT IN (SELECT id FROM waits_person)", m.get('person'), m['by'])
            sha = folder.digest(part)
            with s.change(f"{m['by']} was recorded") as ch:
                i = ch.add('item', kind=kind, path=path, sha256=sha, bytes=os.path.getsize(part), date=m['day'], date_from='the recording', seconds=round(float(seconds), 1) if seconds else None,
                           title=f"{m['by']} about “{photo['title']}”" if photo and photo['title'] else f"{m['by']} about a picture" if photo else f"A talk with {m['by']}")
                for k in m['marks']:
                    ch.add('mark', item_id=i, t0=k['t'], question=k.get('q'), about_id=k['photo'] if k.get('photo') and s.one("SELECT 1 FROM item WHERE id=? AND sees<>'held'", k['photo']) else None, said_by=m['by'])
                if len(who) == 1:
                    ch.add('item_person', item_id=i, person_id=who[0]['id'], role='speaks', said_by=m['by'])
                os.replace(part, full)
        os.remove(f'{self.a}/cache/rec/{rec}.json')
        return i

    def rescue(self):
        """recordings that were cut off by a dead battery or a closed lid"""
        for f in sorted(os.listdir(self.a + '/cache/rec')):
            if f.endswith('.json'):
                try:
                    if self.finish(f[:-5]):
                        self.say('A recording that was cut off is kept: see "Documents and sound".')
                        self.dirty.set()
                except (Stop, OSError, KeyError):
                    traceback.print_exc()

    def words(self, o):
        """what was said, written down on this computer, in the background"""
        i = str(o.get('item'))
        if self.jobs.get(i, {}).get('state') == 'works':
            return self.jobs[i]
        tools.need('speech')
        self.jobs[i] = dict(state='works')

        def go():
            s = Store(self.a + '/archive.sqlite')
            try:
                words.hear(s, i, say=lambda *_: 0)
                lines = [(r['t0'], r['text']) for r in s.all('SELECT * FROM passage WHERE item_id=? ORDER BY n', i)]
                who = s.one("SELECT p.id, p.name FROM item_person x JOIN person p ON p.id=x.person_id WHERE x.item_id=? AND x.role='speaks'", i)
                names = {r['name']: r['id'] for r in s.all('SELECT id, name FROM person WHERE id NOT IN (SELECT id FROM waits_person)')}
                by = who['name'] if who else (s.one('SELECT said_by FROM mark WHERE item_id=?', i) or ['somebody'])[0]
                n = propose.add(s, dict(said_by=by, item=i, proposals=propose.find(lines, who and who['id'], names)))
                self.jobs[i] = dict(state='done', lines=len(lines), right=n)
                self.dirty.set()
            except Exception as e:
                self.jobs[i] = dict(state='failed', why=str(e) if isinstance(e, Stop) else 'The words could not be written down. The recording is safe.')
                if not isinstance(e, Stop):
                    traceback.print_exc()
            finally:
                s.db.close()
        threading.Thread(target=go, daemon=True).start()
        return self.jobs[i]

    def job(self, o):
        return self.jobs.get(str(o.get('item')), {})

    # ---- is this right ----
    def right(self, o):
        with self.store() as s:
            l = propose.waiting(s)
        return dict(waiting=[dict(p, x=self.item(p['item'])) for p in l])

    def answer(self, o):
        with self.store() as s:
            propose.answer(s, o.get('id'), bool(o.get('yes')), short(o.get('by')), o.get('date'), o.get('place'))
        self.dirty.set()
        return {}

    # ---- who may look: an address, and which person of the tree it is. The addresses go to this page only, never into the pages of the archive ----
    def lookers(self, o):
        with self.store() as s:
            v = [dict(r) for r in s.all("SELECT v.address, v.key, v.person_id AS person, v.who, v.says, v.yes_by, p.name, p.sees='held' AS held FROM visitor v LEFT JOIN person p ON p.id=v.person_id ORDER BY v.who<>'waits', p.name IS NULL, p.name, v.address")]
        d, own = self.data if self.data.get('people') else dict(people={}), {x['person'] for x in v}
        for x in v:
            if x['who'] == 'waits':
                x['likely'] = looking.likely(d, x['address'], own, sure=True)[:3]
        born = {i: looking.born(p) for i, p in d['people'].items() if any(f['kind'] == 'birth' and f.get('date') for f in p['facts'])}
        return dict(lookers=v, born=born)

    def guess(self, o):
        with self.store() as s:
            own, held = ({r[0] for r in s.all(q)} for q in ('SELECT person_id FROM visitor', "SELECT id FROM person WHERE sees='held'"))
        l = looking.likely(self.data, short(o.get('address'), 254), own, sure=True) if self.data.get('people') else []
        return dict(likely=[i for i in l if i not in held][:4])      # who was hidden since the last build is not offered

    def looker(self, o):
        """one address: new, changed, or taken off. A new one never writes over one that is there"""
        by, a, how = short(o.get('by')), o.get('address'), o.get('how')
        if not isinstance(a, str) or not a.isascii():
            raise Stop('This is no email address.')
        a = a.strip().lower()
        if not by:
            raise Stop('Say who you are first.')
        if how not in ('new', 'change', 'off'):
            raise Stop('This is not possible here.')
        with self.store() as s:
            there = s.one('SELECT 1 FROM visitor WHERE address=?', a)
            if how == 'new' and there:
                raise Stop('This address is on the list already. Change it there.')
            if how != 'new' and not there:
                raise Stop('This address is not on the list any more.')
            r = dict(do='visitor', address=a, **(dict(change=True) if how == 'change' else {}))
            if how == 'off':
                r['off'] = True
            elif o.get('person'):
                if not s.one("SELECT 1 FROM person WHERE id=? AND sees<>'held'", str(o['person'])):
                    raise Stop('This person is not in the tree.')
                if s.one("SELECT 1 FROM person p WHERE id=? AND (living='no' OR EXISTS(SELECT 1 FROM fact f WHERE f.person_id=p.id AND f.kind='death'))", str(o['person'])):
                    raise Stop('This person has died. Pick somebody who can look.')
                r['person'] = str(o['person'])
            elif o.get('is') in ('guest', 'not in the tree'):
                r |= {'is': o['is'], 'says': short(o.get('says'), 81)}
                if o['is'] != 'guest' and not r['says']:
                    raise Stop('Write their name.')
            else:
                raise Stop('Say who that is.')
            write.run(s, dict(said_by=by, records=[r]))
        self.dirty.set()
        return {}

    # ---- what is held back: for the page on this computer only, as above ----
    def held(self, o):
        with self.store() as s:
            return held.see(s, o.get('acc'))

    def held_release(self, o):
        with self.store() as s:
            r = held.release(s, o.get('ids'), short(o.get('by')), o.get('acc'))
        self.dirty.set()
        return r

    def held_undo(self, o):
        with self.store() as s:
            held.undo(s, o.get('change'), o.get('acc'))
        self.dirty.set()
        return {}

    # ---- repair ----
    def repair(self, o):
        steps = {k: v for k, v in (o.get('steps') or {}).items() if v}
        t = secrets.token_hex(8)
        os.makedirs(self.a + '/cache/trial', exist_ok=True)
        out = f'{self.a}/cache/trial/{t}.jpg'
        if steps.get('mask'):
            m = re.fullmatch(r'data:image/png;base64,([A-Za-z0-9+/=]+)', steps['mask'])
            if not m:
                raise Stop('The marks on the picture cannot be read.')
            steps['mask'] = f'{self.a}/cache/trial/{t}-mask.png'
            with open(steps['mask'], 'wb') as f:
                f.write(base64.b64decode(m[1]))
        db = Store(self.a + '/archive.sqlite')
        try:
            r, done = repair.make(db, o.get('item'), steps, out)
        finally:
            db.db.close()
            if steps.get('mask') and os.path.exists(steps['mask']):
                os.remove(steps['mask'])
        self.trials[t] = (dict(r), done, out)
        return dict(trial=t, did=done['did'], size=done['size'], faces=done['faces'], color=done['color'])

    def keep(self, o):
        r, done, out = self.trials.pop(o.get('trial'), (None, None, None))
        if not r:
            raise Stop('This copy is not here any more. Please make it again.')
        with self.store() as s:
            i = repair.keep(s, r, out, done, short(o.get('by')))
        self.dirty.set()
        return dict(item=i)

    def drop(self, o):
        t = self.trials.pop(o.get('trial'), None)
        if t and os.path.exists(t[2]):
            os.remove(t[2])
        return {}

    # ---- the door for a phone ----
    def door_open(self, o):
        self.door_close({})
        run = self.pictures(o.get('about', 'new'), o.get('value')) if o.get('what') == 'tell' else []
        self.door = door.Door(self, 'tell' if o.get('what') == 'tell' else 'add', run, acc=o.get('acc'))
        return self.door.says()

    def door_alive(self, o):
        return self.door.alive() if self.door else dict(open=False)

    def door_close(self, o):
        if self.door:
            self.door.close()
            self.door = None
        return dict(open=False)


OPEN = ('state', 'tell', 'questions', 'added', 'spot', 'where', 'inside', 'tag', 'animal', 'ideas', 'worth', 'unworth', 'rec_begin', 'rec_mark', 'rec_end', 'words', 'job', 'right', 'answer', 'lookers', 'guess', 'looker', 'held', 'held_release', 'held_undo', 'repair', 'keep', 'drop', 'door_open', 'door_alive', 'door_close')


class Asks:
    """what the handler of this computer and the one of the door have in common"""
    def words_out(self, code, o, more=()):
        b = json.dumps(o, ensure_ascii=False).encode()
        self.send_response(code)
        for k, v in (('Content-Type', 'application/json; charset=utf-8'), ('Content-Length', str(len(b))), ('Cache-Control', 'no-store'), *more):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(b)

    def ask(self, work, name, may, acc=None):
        """one question of a page. acc: the account that signed in; the page itself cannot say it"""
        size, q = self.headers.get('Content-Length') or '', dict(urllib.parse.parse_qsl(self.path.partition('?')[2]))
        try:
            if name not in may or not size.isdigit():
                raise Stop('This is not possible here.')
            if no := serve.not_ours(self.headers, file=name in ('add', 'rec_more')):
                raise Stop(no)
            size = int(size)
            if name == 'add':
                self.connection.settimeout(120)
                with work.lock:
                    s = Store(work.a + '/archive.sqlite')
                try:
                    path, twice = bring.receive(s, self.rfile, size, q.get('name', ''), q.get('folder', ''), q.get('paper') == '1', came := [], acc)
                    work.sent(came, acc)
                finally:
                    s.db.close()
                return self.words_out(200, dict(path=path, twice=twice))
            if name == 'rec_more':
                if size > 1 << 31:
                    raise Stop('This is too long.')
                return self.words_out(200, work.rec_more(q, self.rfile, size))
            if size > 20_000_000:
                raise Stop('This is too long.')
            o = json.loads(self.rfile.read(size) or b'{}')
            if not isinstance(o, dict):
                raise ValueError
            r = getattr(work, name)(dict(o, acc=acc))
            return self.words_out(200, *r) if isinstance(r, tuple) else self.words_out(200, r)
        except Stop as e:
            code, text = 400, str(e)
        except (ValueError, KeyError, TypeError):
            code, text = 400, 'The page sent something that Mementa does not understand.'
        except (ConnectionError, TimeoutError):
            self.close_connection = True
            return
        except Exception:
            traceback.print_exc()
            code, text = 500, 'Something went wrong here. The window in which Mementa runs says what.'
        self.close_connection = True      # the rest of a file may still be on its way
        self.words_out(code, dict(error=text))


class Sign:
    """signing in and out. The cookie holds a word that means nothing outside this program; it ends with the program"""
    def __init__(self, work, word, cookie):
        self.work, self.word, self.cookie = work, word, cookie

    def state(self, o):
        return self.work.sign_state(o)

    def enter(self, o):
        r, word = self.work.sign_in(o)
        if self.word:
            self.work.sign_out(self.word)
        return r, [('Set-Cookie', f'{self.cookie}={word}; HttpOnly; SameSite=Strict; Path=/')]

    def out(self, o):
        self.work.sign_out(self.word)
        return {}, [('Set-Cookie', f'{self.cookie}=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0')]


def handler(work):
    class H(Asks, serve.handler(work.a + '/site', work.a)):
        def here(self):
            return serve.own(self.headers.get('Host'))

        cookie = property(lambda self: f'mementa-{self.server.server_port}')      # every program on this computer shares its cookies: the number keeps two archives apart

        def word(self):
            m = re.search(rf'(?:^|; ){self.cookie}=([\w-]+)(?:;|$)', self.headers.get('Cookie') or '')
            return m and m[1]

        def front(self):
            """the first page with what this computer offers. Who added pictures gets more of it, and nobody else gets a word of that"""
            acc = work.signed(self.word())
            mine = work.uploader(acc)
            with work.store() as s:
                name, new = acc and s.one('SELECT name FROM account WHERE id=?', acc)[0], waits.line(s.db, acc)
            more = [*([['live/who/', 'Who is this?']] if mine else []), *MORE, ['live/#in', f'Signed in: {name}' if acc else 'Sign in']]
            wait = f' data-first="{html.escape(json.dumps([*new, "live/new/"], ensure_ascii=False))}"' if new else ''
            change = [('<html lang="en">', f'<html lang="en" data-live{"=house" if tools.ready("where") else ""} data-more="{html.escape(json.dumps(more, ensure_ascii=False))}"{wait}>')]      # the extra shows only where somebody asked for it
            if mine:
                change += [('<link rel="stylesheet" href="site.css">', '<link rel="stylesheet" href="site.css">\n<link rel="stylesheet" href="live/tap/tap.css">'), ('<script src="site.js"></script>', f'<script src="site.js"></script>\n<script src="live/tap/tap.js" data-key="{work.key}"></script>')]
            return self.page(work.a + '/site/index.html', *change)

        def page(self, path, *change):
            with open(path, encoding='utf-8') as f:
                t = f.read()
            for a, b in change:
                t = t.replace(a, b)
            b = t.encode()
            self.send_response(200)
            for k, v in (('Content-Type', 'text/html; charset=utf-8'), ('Content-Length', str(len(b))), ('Cache-Control', 'no-store'), ('Referrer-Policy', 'no-referrer'), ('Content-Security-Policy', serve.RULES)):
                self.send_header(k, v)
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(b)

        def do_GET(self):
            p = self.path.partition('?')[0]
            if not self.here() or serve.strange(self.headers):
                return self.no(403)
            if p in ('/', '/index.html'):      # the folder of pages knows nothing of data-more: a copy of it has no word of these pages
                return self.front()
            if p == '/live/':
                return self.page(PAGES + '/live.html', ('{KEY}', work.key), ('{DOOR}', ''))
            if p in ('/live/live.js', '/live/live.css'):
                return self.file(PAGES + p[5:])
            if p.startswith(('/live/who/', '/live/tap/')) and not work.uploader(work.signed(self.word())):
                return self.no(404)      # as for an address that never was
            if p in ('/live/tap/tap.js', '/live/tap/tap.css'):
                return self.file(PAGES + p[9:])
            m = re.fullmatch(r'/live/(who|people)/(who\.js|who\.css)?', p)
            if m:
                return self.file(f'{PAGES}/{m[2]}') if m[2] else self.page(PAGES + '/who.html', ('{KEY}', work.key), *([('Who is this?', 'People and names')] if m[1] == 'people' else []))
            if p == '/live/new/':
                return self.page(PAGES + '/new.html', ('{KEY}', work.key))
            if p in ('/live/new/new.js', '/live/new/who.css'):
                return self.file(PAGES + p[9:])
            m = re.fullmatch(r'/live/new/(small|whole)/([0-9a-f]{10})', p)
            if m:
                if self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin', 'none'):
                    return self.no(403)
                acc = work.signed(self.word())
                with work.store() as s:
                    f = waits.file(s, acc, m[2], m[1])
                return self.file(f) if f else self.no(404)
            if p == '/live/pets/':
                return self.page(PAGES + '/pets.html', ('{KEY}', work.key))
            if p in ('/live/pets/pets.js', '/live/pets/pets.css'):
                return self.file(PAGES + p[10:])
            m = re.fullmatch(r'/live/pets/still/([\w-]+\.jpg)', p)
            if m:
                f = f'{work.a}/cache/animals/stills/{m[1]}'
                return self.file(f) if os.path.isfile(f) and work.on_pages(m[1][:10])[1] else self.no(404)      # not of a film that waits again
            if p == '/live/house/':
                return self.page(PAGES + '/house.html', ('{KEY}', work.key))
            if p in ('/live/house/house.js', '/live/house/house.css'):
                return self.file(PAGES + p[11:])
            m = re.fullmatch(r'/live/house/img/([^/]+)/([^/]+)', p)
            if m:
                f = work.house.picture(m[1], m[2])
                return self.file(f) if f else self.no(404)
            m = re.fullmatch(r'/live/held/(small|whole)/([0-9a-f]{10})', p)
            if m:
                if self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin', 'none'):
                    return self.no(403)      # a page on the internet that asks for a picture here
                with work.store() as s:
                    r = held.shut(s.db, work.signed(self.word())).get(m[2])
                f = r and held.file(r, work.a, m[1])
                return self.file(f) if f else self.no(404)
            m = re.fullmatch(r'/live/trial/([0-9a-f]{16})\.jpg', p)
            if m:
                return self.file(work.trials[m[1]][2]) if m[1] in work.trials else self.no(404)
            super().do_GET()

        def do_POST(self):
            if not self.here() or not secrets.compare_digest((self.headers.get('X-Mementa') or '').encode(errors='replace'), work.key.encode()):
                self.close_connection = True
                return self.no(403)
            name, word = self.path.partition('?')[0].removeprefix('/live/'), self.word()
            acc = work.signed(word)
            if name in ('in/state', 'in/enter', 'in/out'):
                return self.ask(Sign(work, word, self.cookie), name[3:], ('state', 'enter', 'out'), acc)
            if name.startswith(('who/', 'tap/')) and work.uploader(acc):
                return self.ask(work.whose(acc, name[:3]), name[4:], who.MAY if name[:3] == 'who' else tap.MAY, acc)
            if name.startswith('new/'):
                return self.ask(work.whose(acc, 'new'), name[4:], waits.MAY, acc)
            self.ask(work.who, name[7:], who.NAMES) if name.startswith('people/') else self.ask(work.pets, name[5:], pets.MAY) if name.startswith('pets/') else self.ask(work.house, name[6:], where.MAY) if name.startswith('house/') else self.ask(work, name, (*OPEN, 'add', 'rec_more'), acc)
    return H


def run(a, port, add, sample=False):
    w = Work(a, add, sample)
    try:
        serve.run(handler(w), port, begun=w.begin)
    finally:
        w.door_close({})
