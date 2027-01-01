"""Who signs in on the pages of this computer, and who added which files. Only the person who added a picture is asked about the faces in it.

A passcode keeps one person's questions from the others who use the same pages. It does not lock the folder of the archive: who can open the files can read them.
The passcode itself is kept nowhere. Who forgot it gets a link for a new one from the person who keeps the archive: mementa.py account "Rosa"."""
import hashlib, hmac, re, secrets, threading, time
from .store import Stop, short

TURNS, LEAST = 600_000, 6
WAIT, TRIES = 60, 5      # after five wrong passcodes in a row: a minute of rest
wrong, guard = {}, threading.Lock()


def made(word, salt, turns):
    return hashlib.pbkdf2_hmac('sha256', word.encode(), bytes.fromhex(salt), turns).hex()


def lock(word):
    if not isinstance(word, str) or not LEAST <= len(word) <= 200:
        raise Stop(f'A passcode has at least {LEAST} letters or numbers.')
    salt = secrets.token_hex(16)
    return f'{TURNS}${salt}${made(word, salt, TURNS)}'


def fits(kept, word):
    turns, salt, h = kept.split('$')
    return isinstance(word, str) and len(word) <= 200 and hmac.compare_digest(made(word, salt, int(turns)), h)


once = lambda code: hashlib.sha256(code.encode()).hexdigest()


def find(store, name):
    return store.one('SELECT * FROM account WHERE id=?1 OR name=?1', name)


def person(store, name):
    """the one person of the tree with this name, when they have no account yet"""
    r = store.all("SELECT id FROM person WHERE name=? COLLATE NOCASE AND sees<>'held' AND id NOT IN (SELECT person_id FROM account WHERE person_id IS NOT NULL)", name)
    return r[0]['id'] if len(r) == 1 else None


def proper(name):
    if not re.search(r'[^\W\d_]', name) or re.search(r'[\x00-\x1f\x7f<>]', name):
        raise Stop('Please type a name.')


def begin(store, name):
    """the account of this name, for the person who keeps the archive: made when it is not there. Nobody can sign in with a new one until its link was used"""
    name = short(name, 60)
    if not name:
        raise Stop('Say who: --by "Name"')
    proper(name)
    r = find(store, name)
    if r:
        return r['id']
    with store.change(f'an account for {name}') as ch:
        return ch.add('account', name=name, person_id=person(store, name), known=1, code=once(secrets.token_urlsafe(18)))


def trusted(store, name):
    """-> the account that the keeper may give photos to, or Stop. Anybody at the pages can take a free name, so an account that was made there waits for a yes"""
    i = begin(store, name)
    r = store.one('SELECT * FROM account WHERE id=?', i)
    if not r['known']:
        raise Stop(f"""Somebody made the account "{r['name']}" on the page, and nobody has said yet that it is {r['name']}. Ask {r['name']}: "Did you make it?"
Yes: mementa.py account "{r['name']}" --yes
No: mementa.py account "{r['name']}" makes a link for the real one, and the passcode that somebody chose stops working.""")
    return i


def vouch(store, name):
    """the person who keeps the archive says that this account belongs to the one whose name it has"""
    r = find(store, name)
    if not r:
        raise Stop(f'There is no account "{name}".')
    with store.change(f"the account {r['name']} belongs to {r['name']}") as ch:
        ch.set('account', r['id'], known=1)


def link(store, name):
    """-> the word of a link that works once. An old passcode and an old link stop working"""
    i, code = begin(store, name), secrets.token_urlsafe(18)
    with store.change(f'a new link for the account of {short(name, 60)}') as ch:
        ch.set('account', i, lock=None, known=1, code=once(code), **({} if ch.row('account', i)['person_id'] else dict(person_id=person(store, name))))
    return code


def claim(store, code, word):
    r = store.one('SELECT * FROM account WHERE code=?', once(code)) if isinstance(code, str) and code else None
    if not r:
        raise Stop('This link was used already, or a newer one was made. Ask the person who keeps the archive for a new one.')
    new = lock(word)
    with store.change(f"{r['name']} chose a passcode") as ch:
        ch.set('account', r['id'], lock=new, code=None)
    return r['id']


def make(store, name, who, word):
    """on the page: for a name that nobody has yet. An account that was begun for somebody opens only with its link"""
    if who:
        p = store.one("SELECT name FROM person WHERE id=? AND sees<>'held'", str(who))
        if not p:
            raise Stop('This person is not here any more.')
        name = p['name']
    name = short(name, 60)
    if not name:
        raise Stop('Write your name first.')
    proper(name)
    who = who or person(store, name)
    if find(store, name) or who and store.one('SELECT 1 FROM account WHERE person_id=?', who):
        raise Stop(f'{name} has an account already. Sign in with its passcode, or ask the person who keeps the archive for a new link.')
    new = lock(word)
    with store.change(f'an account for {name}') as ch:
        return ch.add('account', name=name, person_id=who, lock=new)


def enter(store, i, word, now=time.time):
    """-> the account, or Stop. Who has no passcode yet and who wrote the wrong one get the same answer"""
    r = store.one('SELECT * FROM account WHERE id=? AND lock IS NOT NULL', str(i))
    if not r:      # only accounts that are there are counted: made-up ones cannot fill the list, or empty it
        raise Stop('This is not the passcode.')
    i = r['id']
    with guard:
        n, t = wrong.get(i, (0, 0))
        if n >= TRIES and now() - t < WAIT:
            raise Stop('That was wrong too often. Please wait a minute.')
        wrong[i] = (n + 1, now())      # counted before it is tried: many at once do not get more tries
    if not fits(r['lock'], word):
        raise Stop('This is not the passcode.')
    with guard:
        wrong.pop(i, None)
    return r['id']


def give(store, i, items):
    """these files were added by this account. What somebody else added stays theirs. -> how many are new"""
    with store.change(f"added by {store.one('SELECT name FROM account WHERE id=?', i)[0]}") as ch:
        there = {r[0] for r in store.all('SELECT id FROM added')}
        new = [x for x in dict.fromkeys(items) if x not in there]
        for x in new:
            ch.add('added', id=x, account_id=i)
    return len(new)


PHOTOS = "SELECT i.id FROM item i {} WHERE i.kind='photo' AND i.missing=0 AND i.sees<>'held' AND i.id NOT IN (SELECT item_id FROM made)"


def mine(store, i):
    """the photos that this account added and that are on the pages: {id}"""
    return {r[0] for r in store.all(PHOTOS.format('JOIN added a ON a.id=i.id') + ' AND a.account_id=?', i)} if i else set()


# the files that wait for the one who added them, and may be asked about: not those that stay private
WAITING = "SELECT w.item_id FROM waits w JOIN added d ON d.id=w.item_id AND d.account_id=w.account_id WHERE w.done=0 AND w.choice IS NOT 'private'"


def asked(store, i):
    """the photos whose faces this account is asked about: those on the pages, and its own that still wait"""
    return mine(store, i) | {r[0] for r in store.all(f"SELECT id FROM item WHERE kind='photo' AND missing=0 AND id IN ({WAITING} AND w.account_id=?)", i)} if i else set()


def nobodys(store):
    """the photos of which nobody said who added them"""
    return {r[0] for r in store.all(PHOTOS.format('') + ' AND i.id NOT IN (SELECT id FROM added)')}
