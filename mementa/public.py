"""Public is a yes of a person for one thing at a time. A thing goes into the public copy only when everything that it shows has its own yes."""
import time
from .store import Stop
from .write import OPENS as THINGS, where


def waits(db, t, row_id):
    """-> what else needs a yes before this may be in a public copy"""
    q = lambda sql: db.execute(sql, (row_id,)).fetchall()
    out = []
    person = lambda sql: [out.append(f'{r["name"]} ({r["id"]}){" is living, or may be" if r["living"] != "no" else ""}: no yes yet') for r in q(sql + " AND p.sees<>'public'")]
    if t == 'item':
        person('SELECT DISTINCT p.* FROM item_person x JOIN person p ON p.id=x.person_id WHERE (x.item_id=?1 OR x.item_id IN (SELECT from_id FROM made WHERE item_id=?1))')
        out += [f'somebody in it is only the label "{r["text"]}": say who it is' for r in q('SELECT l.text FROM item_label x JOIN label l ON l.id=x.label_id WHERE (x.item_id=?1 OR x.item_id IN (SELECT from_id FROM made WHERE item_id=?1)) AND l.person_id IS NULL')]
    if t == 'fact':
        person('SELECT DISTINCT p.* FROM fact f JOIN person p ON p.id=f.person_id OR p.id=f.other_id WHERE f.id=?')
        out += [f'its source "{r["title"]}" ({r["id"]}): no yes yet' for r in q("SELECT s.* FROM fact f JOIN source s ON s.id=f.source_id WHERE f.id=? AND s.sees<>'public'")]
    if t == 'thing_fact':
        person('SELECT DISTINCT p.* FROM thing_fact f JOIN person p ON p.id=f.person_id WHERE f.id=?')
        out += [f'{r["name"]} ({r["id"]}): no yes yet' for r in q("SELECT t.* FROM thing_fact f JOIN thing t ON t.id=f.thing_id WHERE f.id=? AND t.sees<>'public'")]
        out += [f'its source "{r["title"]}" ({r["id"]}): no yes yet' for r in q("SELECT s.* FROM thing_fact f JOIN source s ON s.id=f.source_id WHERE f.id=? AND s.sees<>'public'")]
    if t == 'story':
        person('SELECT DISTINCT p.* FROM story_link x JOIN person p ON p.id=x.person_id WHERE x.story_id=?')
        person('SELECT DISTINCT p.* FROM story_link x JOIN item_person y ON y.item_id=x.item_id OR y.item_id IN (SELECT from_id FROM made WHERE item_id=x.item_id) JOIN person p ON p.id=y.person_id WHERE x.story_id=?')
    return sorted(set(out))


def there(store, row_id):
    """-> the table. What waits for the one who added it is not there for anybody else"""
    if store.one('SELECT 1 FROM waits WHERE item_id=?1 UNION SELECT 1 FROM waits_person WHERE id=?1', row_id):
        raise Stop(f'There is no record with the id {row_id}.')
    return where(store.db, row_id, THINGS)


def show(store, row_id):
    """all the words that strangers would read"""
    t = there(store, row_id)
    r = dict(store.one(f'SELECT * FROM {t} WHERE id=?', row_id))
    keep = dict(person=('name',), fact=('kind', 'date', 'place', 'text'), source=('title', 'link'), item=('kind', 'path', 'title', 'note', 'date', 'place', 'credit', 'link'), story=('title', 'text', 'date'), thing=('name', 'what'), thing_fact=('kind', 'date', 'place', 'text'))[t]
    lines = [f'{t} {row_id}, now: {r["sees"]}'] + [f'  {k}: {r[k]}' + (' (the name of the file is not shown)' if k == 'path' else '') for k in keep if r[k]]
    if t == 'person':
        lines += ['  This opens the name, and whether the person is living. Each fact, picture and story needs its own yes.']
    if t == 'thing':
        lines += ['  This opens the name and what it is. Each fact, picture and story needs its own yes. A picture shows only the names of things that are open.']
    if t == 'item':
        lines += ['  words: ' + p['text'] for p in store.all('SELECT text FROM passage WHERE item_id=? ORDER BY n', row_id)]
        lines += [f'  it is a copy that a program changed: {r["how"]}' for r in store.all('SELECT how FROM made WHERE item_id=?', row_id)]
        lines += ['  in it: ' + p['name'] for p in store.all('SELECT DISTINCT p.name FROM item_person x JOIN person p ON p.id=x.person_id WHERE x.item_id=?1 OR x.item_id IN (SELECT from_id FROM made WHERE item_id=?1)', row_id)]
    return lines + ['  waits for: ' + w for w in waits(store.db, t, row_id)]


def answer(store, row_id, yes, by):
    if not by:
        raise Stop('Say who gave the yes: --by "Name"')
    t = there(store, row_id)
    if yes and store.one(f'SELECT sees FROM {t} WHERE id=?', row_id)[0] == 'held':
        raise Stop('This is held. Release it first, when the person says so.')
    with store.change(f'public {"yes" if yes else "no"} by {by}') as ch:
        ch.set(t, row_id, sees='public' if yes else 'family')
        if yes:
            ch.add('yes', tbl=t, row_id=row_id, said_by=by, at=int(time.time()))
    return waits(store.db, t, row_id) if yes else []
