"""What is held back: a page on this computer for the person who keeps the archive. It lists what the pages of the family leave out, and opens it again.
It asks the same rule as the pages (site.files), each time anew. So it cannot say something else than they do. Nothing of it goes into any folder of pages."""
import json, os, re, threading, time
from . import picture, site
from .dates import say
from .store import Stop, same
from .write import OPENS, where

KINDS = dict(photo='photo', film='film', letter='document', recording='recording')
REST = dict(person='A person', fact='A fact', source='A source', story='A story', thing='A thing or a pet', thing_fact='A fact')
WITH = ('waits', 'waits_person')      # goes with a file that somebody kept private, when it is shown after all
making = threading.Semaphore(2)      # a page with many pictures asks for all of them at once


def shut(db, acc=None):
    """-> {id: row} of every file that is not on the pages of the family. One that is held stays on the list when its file is gone for now"""
    open_, _ = site.files(db, site.family, gone=True)
    # what waits is on the page "New photos" of the one who added it. What they kept private is here, for them alone (waits.py)
    open_ = {*open_, *(r[0] for r in db.execute('SELECT item_id FROM waits WHERE item_id NOT IN (SELECT item_id FROM waits WHERE done=1 AND (account_id IS NULL OR account_id=?))', (acc,)))}
    l = {r['id']: r for r in db.execute("SELECT * FROM item ORDER BY path") if r['id'] not in open_}
    own, seen = {r[0] for r in db.execute('SELECT item_id FROM waits')}, set()
    for i, r in list(l.items()):      # a photo that was on the pages once is here once
        if i not in own:
            if r['sha256'][:64] in seen:
                del l[i]
            seen.add(r['sha256'][:64])
    return l


def together(db, item, held):
    """the other records of the same file that are held, or that are open, and that nobody has for themselves: who hides or shows the photo means them all"""
    own = {r[0] for r in db.execute('SELECT item_id FROM waits')}
    return [] if item in own else [r['id'] for r in same(db, item) if (r['sees'] == 'held') == held and r['id'] not in own]


def looks(r):
    """is it a picture, or a document that is one?"""
    return r['kind'] == 'photo' or r['kind'] == 'letter' and not r['path'].lower().endswith(('.txt', '.md', '.pdf', '.docx'))


def count(l):
    """3 photos and 1 film"""
    n = [(sum(r['kind'] == k for r in l), w) for k, w in KINDS.items()]
    t = [f'{a} {k}{"s" * (a > 1)}' for a, k in n if a]
    return ' and '.join(filter(None, (', '.join(t[:-1]), *t[-1:])))


def day(d):
    """-> (for the order, the newest first; a month or a year alone comes after its days), the words"""
    m = re.search(r'(\d{4})(-\d\d)?(-\d\d)?', d or '')
    return (m[1] + (m[2] or '-00') + (m[3] or '-00') if m else '', say(d)[:1].upper() + say(d)[1:]) if d else ('', 'No date')


def rest(db):
    """the words that are held back: people, facts, stories, things"""
    q = lambda sql: db.execute(sql).fetchall()
    fact = "||', '||f.kind||coalesce(' '||(SELECT name FROM person WHERE id={}),'')||coalesce(', '||f.date,'')||coalesce(', '||f.place,'')||coalesce(', '||f.text,'')"
    sql = dict(person="SELECT id, name FROM person WHERE sees='held' AND id NOT IN (SELECT id FROM waits_person) ORDER BY name", thing="SELECT id, name FROM thing WHERE sees='held' ORDER BY name", source="SELECT id, title FROM source WHERE sees='held' ORDER BY title", story="SELECT id, title FROM story WHERE sees='held' ORDER BY title",
               fact='SELECT f.id, p.name' + fact.format('f.other_id') + " FROM fact f JOIN person p ON p.id=f.person_id WHERE f.sees='held' AND p.id NOT IN (SELECT id FROM waits_person) ORDER BY p.name, f.date",
               thing_fact='SELECT f.id, t.name' + fact.format('f.person_id') + " FROM thing_fact f JOIN thing t ON t.id=f.thing_id WHERE f.sees='held' ORDER BY t.name, f.date")
    return [dict(id=r[0], what=w, name=r[1]) for t, w in REST.items() for r in q(sql[t])]


def see(store, acc=None):
    """all that the page shows"""
    from . import waits      # it uses this file too
    l, groups = shut(store.db, acc), {}
    for r in l.values():
        k, label = day(r['date'])
        g = groups.setdefault((k, label), dict(key=k, day=label, files=[]))
        # copy: nobody held this one. It is a repaired copy of a picture that is held, and opens with it
        g['files'].append(dict(id=r['id'], kind=r['kind'], name=r['title'] or os.path.basename(r['path']), copy=r['sees'] != 'held', twin=bool(waits.twin(store.db, r['id'])), pic=looks(r) or r['kind'] == 'film', gone=bool(r['missing'])))
    out = sorted(sorted(groups.values(), key=lambda g: g['day']), key=lambda g: g['key'], reverse=True)
    for g in out:
        g['says'] = count(g['files'])
    return dict(count=len(l), says=count(l.values()), days=out, rest=rest(store.db), lately=lately(store, acc))


def release(store, ids, by, acc=None):
    """exactly these, as the page showed them. What was held since then stays held"""
    if not by:
        raise Stop('Say who you are first.')
    if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
        raise Stop('The page sent something that Mementa does not understand.')
    before, no = shut(store.db, acc), {r[0] for r in store.all('SELECT item_id FROM waits UNION SELECT id FROM waits_person')}
    if any(i in no and i not in before for i in ids):      # of somebody else
        raise Stop('This is not held back any more. Open the page again.')
    from . import waits      # it uses this file too
    with store.change(f'{by} released what was held back') as ch:
        n = 0
        for i in dict.fromkeys(ids):
            t = where(store.db, i, OPENS)
            if ch.row(t, i)['sees'] == 'held':
                for x in together(store.db, i, True) if t == 'item' else ():
                    ch.set('item', x, sees='family')
                n += ch.set(t, i, sees='family')
                for w in store.all('SELECT id FROM waits WHERE item_id=?', i):
                    ch.take_out('waits', w[0])
        waits.settle(ch)
        if not n:
            raise Stop('This is not held back any more. Open the page again.')
        number, now = ch.id, shut(store.db, acc)
        opened = [r for i, r in before.items() if i not in now]
        words = n - sum(i in before for i in set(ids))
        days = {day(r['date'])[1] for r in opened}
        what = ' and '.join(filter(None, (count(opened) + (f', {days.pop()}' if len(days) == 1 else '') if opened else '', f'{words} other record{"s" * (words > 1)}' if words > 0 else ''))) or '1 copy, but its original is still held back'
        store.db.execute('UPDATE change SET why=? WHERE id=?', (f'{by} released {what}', number))
    return dict(change=number, what=what)


def only_released(store, number):
    """the rows of a change that did nothing but release. Nothing else can be undone on this page"""
    l = [(r['tbl'], r['row_id'], *(json.loads(r[k]) if r[k] else {} for k in ('before', 'after'))) for r in store.all('SELECT * FROM change_row WHERE change_id=?', number)]
    return l if l and any(t in OPENS for t, *_ in l) and all(t in WITH and not a or t in OPENS and b and b.get('sees') == 'held' and a == {**b, 'sees': 'family'} for t, _, b, a in l) else None


def theirs(store, number, acc):
    """did this release show what somebody else had kept private? Only they, or whoever is at the computer when nobody signed in for it, hear of it"""
    return any(json.loads(r[0])['account_id'] not in (None, acc) for r in store.all("SELECT before FROM change_row WHERE change_id=? AND tbl IN ('waits', 'waits_person') AND before IS NOT NULL", number))


def undo(store, number, acc=None):
    if type(number) is not int or not only_released(store, number) or theirs(store, number, acc):
        raise Stop('This is no release. Nothing was changed.')
    store.undo(number)
    return {}


def lately(store, acc=None):
    """what was released in the last seven days and can still be held back with one press"""
    out = []
    for c in store.all("SELECT * FROM change WHERE undone_by IS NULL AND at>? AND why LIKE '% released %' ORDER BY id DESC LIMIT 40", int(time.time()) - 7 * 86400):
        l = only_released(store, c['id'])
        if l and not theirs(store, c['id'], acc) and all((dict(r) if (r := store.one(f'SELECT * FROM {t} WHERE id=?', i)) else {}) == a for t, i, _, a in l):
            out.append(dict(change=c['id'], why=c['why']))
    return out[:5]


def file(r, a, size):
    """a picture for this page alone, or None. r: a row of shut()"""
    if r['missing']:
        return None
    src, ext, c = f"{a}/originals/{r['path']}", os.path.splitext(r['path'])[1].lower(), f"{a}/cache/{r['id']}"

    def made(f, make):      # the same small files that the pages would use
        with making:
            return f if os.path.exists(f) or make(f) else None
    if size == 'small':
        return made(c + '-s.jpg', lambda f: picture.smaller(src, f, 640)) or (src if ext in site.SHOWS else None) if looks(r) else made(c + '-f.jpg', lambda f: picture.still(src, f)) if r['kind'] == 'film' else None
    if looks(r) and ext not in site.SHOWS:
        return made(c + '-b.jpg', lambda f: picture.smaller(src, f, 2000))
    if ext in site.ODD:
        return made(c + '-w.mp4', lambda f: picture.plays_everywhere(src, f)) or src
    return src
