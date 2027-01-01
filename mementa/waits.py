"""New photos and films wait. Only the person who added them has them, on the page "New photos", until that person presses "Show them to the family".

Nothing is ever opened by a program. Programs here can put a mark on a photo, after a yes for each of them (marks.py). A mark keeps a photo back until the person decides about it; no mark means nothing.
A file that waits is 'held', so every page, search, question and copy leaves it out by the rule that is there already. This file adds: whose it is, and that it is not on the page "Hidden photos" either."""
import json, os, sqlite3
from . import accounts, held, marks, picture, site
from .store import SUM, Stop

ITEMS = 'SELECT item_id FROM waits'
PEOPLE = 'SELECT id FROM waits_person'
WHOSE = '(account_id IS NULL OR account_id=?)'      # who is not signed in has only those of nobody


def rows(db, acc, done=None):
    """in the order of the day of the photo and the path of this person's own file. Not of the second in which it came: two uploads in one second would stand otherwise than two in different ones"""
    return db.execute(f"SELECT w.*, i.kind, i.path, i.title, i.date, i.missing FROM waits w JOIN item i ON i.id=w.item_id WHERE {WHOSE.replace('account_id', 'w.account_id')} {'' if done is None else f'AND w.done={int(done)}'} ORDER BY replace(coalesce(i.date, '9999'), 'about ', ''), i.path", (acc,)).fetchall()


def others(db, acc):
    """the files that wait for somebody else, or are kept private by them: for this account they are not there"""
    mine = {r['item_id'] for r in rows(db, acc)}
    return {r[0] for r in db.execute(ITEMS)} - mine


def own(db, acc):
    """-> (files, people) that only this account has, for the pages that ask about faces. Only files that are written down as added by it"""
    if not acc:
        return set(), set()
    return ({r[0] for r in db.execute(accounts.WAITING + ' AND w.account_id=?', (acc,))},
            {r[0] for r in db.execute('SELECT id FROM waits_person WHERE account_id=?', (acc,))})


def line(db, acc):
    """what this person is told wherever they come in: [57 new photos wait for you., Only you see them., Look through them], or None when nothing waits. Nobody else gets a word of it"""
    l = rows(db, acc, False)
    if not l:
        return None
    n, kinds, mine = len(l), {r['kind'] for r in l}, all(r['account_id'] for r in l)      # what was added without a sign-in is there for whoever is at the computer
    what = ' and '.join(w + 's' * (n > 1) for k, w in (('photo', 'photo'), ('film', 'film')) if k in kinds) if kinds <= {'photo', 'film'} else 'file' + 's' * (n > 1)
    it = 'them' if n > 1 else 'it'
    return [f"{n} new {what} wait{'' if n > 1 else 's'} {'for you' if mine else 'here'}.", f'Only you see {it}.' if mine else f"Look through {it} first. Then the family sees {it}.", 'Look through them' if n > 1 else 'Look at it']


def claim(store, acc, items):
    """the keeper says who added those that nobody signed in for"""
    with store.change('whose new files these are') as ch:
        n = 0
        for i in items:
            r = store.one('SELECT id FROM waits WHERE item_id=? AND account_id IS NULL', i)
            if r:
                ch.set('waits', r[0], account_id=acc)
                n += 1
    return n


def settle(ch):
    """somebody who was new on a photo that waited is there for everybody as soon as one photo with them is"""
    for r in ch.db.execute("SELECT id FROM waits_person WHERE id IN (SELECT x.person_id FROM item_person x JOIN item i ON i.id=x.item_id WHERE i.sees<>'held')").fetchall():
        ch.take_out('waits_person', r[0])
        ch.set('person', r[0], sees='family')


def open_(r, need):
    """may the large button show this one? Only when the person said so for it, or when nothing speaks against it: no mark, and every program that should look at it did"""
    return r['choice'] == 'family' or r['choice'] is None and not json.loads(r['marks']) and need <= set(r['looked'].split())


def state(store, acc, busy=False):
    need, out = marks.wanted(store), []
    for r in rows(store.db, acc, False):
        m = json.loads(r['marks'])
        out.append(dict(id=r['item_id'], kind=r['kind'], date=r['date'], name=r['title'] or os.path.basename(r['path']), marks=m, looked=need <= set(r['looked'].split()), choice=r['choice'], pic=not r['missing']))
    s = held.count([dict(kind=x['kind']) for x in out])
    return dict(files=out, says=s, checks=[k for k in marks.CHECKS if k in need], scenes='papers' in need and marks.scenes(), here=all(marks.ready(k) for k in need), busy=busy and any(not x['looked'] for x in out))


def one(store, acc, item, done=False):
    r = next((r for r in rows(store.db, acc, done) if r['item_id'] == item), None)
    if not r:
        raise Stop('This is not here.')
    return r


def say(store, acc, by, item, choice):
    """one tap about one file"""
    if choice not in ('private', 'family', None):
        raise Stop('The page sent something that Mementa does not understand.')
    r = one(store, acc, item)
    with store.change(f'{by} looks through new files') as ch:
        for x in store.all(f'SELECT id FROM waits WHERE item_id=? AND {WHOSE}', item, acc):
            ch.set('waits', x[0], choice=choice)
    return r


def show(store, acc, by, items):
    """the large button. items: what the page showed. What came since then, or got a mark since then, stays. -> how many everybody sees now, how many stay private, how many still wait for a word"""
    if not isinstance(items, list) or not all(isinstance(i, str) for i in items):
        raise Stop('The page sent something that Mementa does not understand.')
    asked, need, n, kept = set(items), marks.wanted(store), 0, 0
    with store.change(f'{by} shows new files to the family') as ch:
        for r in rows(store.db, acc, False):
            if r['item_id'] not in asked:
                continue
            if open_(r, need):
                let_go(ch, r['item_id'])
                n += 1
            elif r['choice'] == 'private':
                ch.set('waits', r['id'], done=1)
                kept += 1
        settle(ch)
        number = ch.id if ch.seq else None
    return dict(shown=n, kept=kept, left=len(rows(store.db, acc, False)), change=number)


def let_go(ch, item):
    """from now on everybody has it. When the family has the same file already, from somebody else, it is there once: what was said about this one goes over to that one"""
    there = twin(ch.db, item)
    if there:
        return fold(ch, item, there)
    for x in ch.db.execute('SELECT id FROM waits WHERE item_id=?', (item,)).fetchall():
        ch.take_out('waits', x[0])
    ch.set('item', item, sees='family')


def twin(db, item):
    """the same file, added by somebody else, when everybody sees that one. Each of the two has a record of their own"""
    r = db.execute(f"SELECT id FROM item WHERE {SUM}=(SELECT {SUM} FROM item WHERE id=?1) AND id<>?1 AND sees<>'held' AND missing=0 ORDER BY rowid", (item,)).fetchone()
    return r and r[0]


SAID = (('title',), ('note',), ('date', 'date_from'), ('place', 'place_from', 'lat', 'lon'), ('credit',), ('link',))


def fold(ch, item, into):
    """one record into another of the same file. Nothing that is said there already is changed. The file on the disk stays"""
    a, b = ch.row('item', item), ch.row('item', into)
    for l in SAID:
        if all(b[k] is None for k in l if k not in ('date_from', 'place_from')):
            ch.set('item', into, **{k: a[k] for k in l if a[k] is not None})
    words = ch.db.execute('SELECT 1 FROM passage WHERE item_id=?', (into,)).fetchone()
    for t in ch.store.cols:
        for c in [f['from'] for f in ch.db.execute(f'PRAGMA foreign_key_list({t})') if f['table'] == 'item']:
            for r in ch.db.execute(f'SELECT * FROM {t} WHERE {c}=?', (item,)).fetchall():
                if t == 'item_person' and r['box']:
                    x = ch.db.execute('SELECT id FROM item_person WHERE item_id=? AND person_id=? AND role=? AND box IS NULL', (into, r['person_id'], r['role'])).fetchone()
                    if x:
                        ch.set(t, x[0], box=r['box'])
                try:      # a group of faces was of this record alone
                    if c == 'id' or t in ('waits', 'item_label') or t == 'passage' and words:
                        raise sqlite3.IntegrityError
                    ch.set(t, r['id'], **{c: into})
                except sqlite3.IntegrityError:      # it is said there already
                    ch.take_out(t, r['id'])
    ch.take_out('item', item)


def file(store, acc, item, size):
    """a picture or film for the page of the one who added it, or None"""
    r = store.one(f'SELECT i.* FROM item i JOIN waits w ON w.item_id=i.id WHERE i.id=? AND {WHOSE.replace("account_id", "w.account_id")}', item, acc)
    return r and given(store, r, size)


def given(store, r, size):
    f = held.file(r, store.folder, size)
    if f and size == 'whole' and r['kind'] == 'photo' and max(picture.shape(f) or (0,)) > 2400:      # a large one in the size of a screen
        l = f"{store.folder}/cache/{r['id']}-l.jpg"
        with held.making:
            return l if os.path.exists(l) or picture.smaller(f, l, 1800) else f
    return f


def shape(store, item):
    """width / height of the picture from which a face is shown, or None"""
    r = store.one("SELECT * FROM item WHERE id=? AND kind='photo'", item)
    f = r and given(store, r, 'whole')
    s = f and picture.shape(f)
    return s and s[0] / s[1]


MAY = ('state', 'say', 'show', 'back')


class New:
    """the page "New photos" of one person, or of whoever is at the computer when nobody signed in. live.py gives it the store"""
    def __init__(self, work, account=None):
        self.work, self.account, self.shown = work, account, []

    def by(self, s):
        return s.one('SELECT name FROM account WHERE id=?', self.account)[0] if self.account else 'Somebody at the computer'

    def all(self, s, **more):
        faces_ = accounts.asked(s, self.account)
        n = 0
        if faces_:
            from . import faces      # only here: it is needed by nothing else in this file
            files, people = own(s.db, self.account)
            n = sum(any(f['item'] in files for f in g['faces']) for g in faces.waiting(s, faces_, files | people))
        return dict(state(s, self.account, self.work.marking), faces=n, looking=self.work.looks_for(self.account), me=self.account and self.by(s), back=len(self.shown) > 0, **more)

    def state(self, o):
        with self.work.store() as s:
            return self.all(s)

    def say(self, o):
        with self.work.store() as s:
            say(s, self.account, self.by(s), str(o.get('item')), o.get('choice'))
            return self.all(s)

    def show(self, o):
        with self.work.store() as s:
            r = show(s, self.account, self.by(s), o.get('items'))
            if r['change']:
                self.shown.append(r.pop('change'))
            if r['shown']:
                self.work.dirty.set()
            return self.all(s, did=r)

    def back(self, o):
        """the last press of the large button is taken back: these files wait again"""
        with self.work.store() as s:
            if not self.shown:
                raise Stop('There is nothing to take back here.')
            s.undo(self.shown[-1])
            self.shown.pop()
            self.work.dirty.set()
            return self.all(s)
