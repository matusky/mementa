"""What is not known yet, the most useful question first. An AI asks these; it never answers them itself."""
import os
from . import pets

FACES = 'faces on this computer'      # the groups of mementa.py faces find. Who they may be is asked of the person who added the pictures, and of nobody else (faces.py)


def group(rows):
    """pictures of one folder and one day belong together"""
    g = {}
    for r in rows:
        g.setdefault((os.path.dirname(r['path']), r['date'] or ''), []).append(r)
    return sorted(g.items(), key=lambda x: -len(x[1]))


def ask(store):
    """-> [(how useful, [about], question, ids)]"""
    gone = {}
    for r in store.all('SELECT row_id, about FROM unknown'):
        gone.setdefault(r['about'], set()).add(r['row_id'])
    out = []

    def put(weight, about, text, ids):
        if not set(ids) <= gone.get(about, set()):
            out.append((weight, about, text, ids))
    left = lambda rows, about: [r for r in rows if r['id'] not in gone.get(about, ())]
    for r in store.all("SELECT * FROM question WHERE state='open' ORDER BY rowid"):
        put(100, 'asked', r['text'], [r['id']])
    for r in store.all("SELECT l.*, count(*) n, min(i.path) path FROM label l JOIN item_label x ON x.label_id=l.id JOIN item i ON i.id=x.item_id WHERE l.person_id IS NULL AND i.id NOT IN (SELECT item_id FROM waits) AND l.id NOT IN (SELECT label_id FROM item_label WHERE box IS NOT NULL) GROUP BY l.id ORDER BY n DESC"):
        put(90, 'label', f'{r["system"]} calls somebody "{r["text"]}" in {r["n"]} picture{"s" * (r["n"] > 1)}, for example {r["path"]}. Who is that?', [r['id']])
    for r in store.all("SELECT a.id, a.name, count(DISTINCT l.id) n FROM label l JOIN item_label x ON x.label_id=l.id JOIN added d ON d.id=x.item_id JOIN account a ON a.id=d.account_id JOIN item i ON i.id=x.item_id WHERE l.person_id IS NULL AND x.box IS NOT NULL AND i.sees<>'held' AND l.id NOT IN (SELECT row_id FROM unknown WHERE about='label') GROUP BY a.id"):
        put(80, 'label', f'{r["n"]} group{"s" * (r["n"] > 1)} of faces wait{"s" * (r["n"] == 1)} for {r["name"]} on the page "Who is this?" (mementa.py serve). Only {r["name"]} sees them, so do not ask anybody else.', [r['id']])      # nothing about which pictures
    for r in store.all("SELECT p.name, f.kind, f.person_id, group_concat(f.date, ' or ') d, group_concat(f.id, ' ') ids FROM fact f JOIN person p ON p.id=f.person_id WHERE f.kind IN ('birth','death') AND f.date IS NOT NULL GROUP BY f.person_id, f.kind HAVING count(DISTINCT f.date)>1 AND sum(f.picked)=0"):
        put(85, 'two dates', f'{r["name"]}: two dates of {r["kind"]}, {r["d"]}. Which one is right, and how do you know?', r['ids'].split())
    photos = store.all("SELECT * FROM item WHERE kind IN ('photo','film') AND missing=0 AND id NOT IN (SELECT item_id FROM made) AND id NOT IN (SELECT item_id FROM waits) ORDER BY path")
    for (d, _), rows in group(left([r for r in photos if not r['date']], 'date')):
        put(70 + min(9, len(rows) // 10), 'date', f'{len(rows)} in {d} without a date. When was that, and where? The year is enough.', [r['id'] for r in rows])
    l = pets.Now(store).open()
    if l:
        put(61, 'pet', f'{len(l)} times a cat or a dog without a name. Which pet is it? (The page "Which pet is this?" shows them: mementa.py serve)', l)
    seen = {r[0] for r in store.all('SELECT item_id FROM item_person UNION SELECT item_id FROM item_label')}
    for (d, day), rows in group(left([r for r in photos if r['id'] not in seen], 'who')):
        put(60 + min(9, len(rows) // 10), 'who', f'{len(rows)} in {d}{" of " + day if day else ""} with nobody named. Who is there?', [r['id'] for r in rows])
    l = left(store.all("SELECT id, name FROM person WHERE living='unknown' AND id NOT IN (SELECT id FROM waits_person) ORDER BY name"), 'living')
    if l:
        put(50, 'living', f'Which of these people are living: {", ".join(r["name"] for r in l[:12])}{" and others" if len(l) > 12 else ""}? Until you say so, all of them count as living.', [r['id'] for r in l])
    for r in store.all("SELECT * FROM item WHERE kind IN ('letter','recording') AND missing=0 AND id NOT IN (SELECT item_id FROM passage) ORDER BY path"):
        put(45, 'words', f'The words of {r["path"]} are not written down yet. May I do that? (docs/READING.md)', [r['id']])
    for r in store.all("SELECT f.*, p.name FROM fact f JOIN person p ON p.id=f.person_id WHERE f.sure='maybe'"):
        put(40, 'maybe', f'{r["name"]}, {r["kind"]}{" " + r["date"] if r["date"] else ""}: only a maybe. Is there a paper, or somebody who knows?', [r['id']])
    for r in store.all("SELECT x.id, p.name, i.path FROM item_person x JOIN person p ON p.id=x.person_id JOIN item i ON i.id=x.item_id WHERE x.sure='maybe' AND i.id NOT IN (SELECT item_id FROM waits)"):
        put(40, 'maybe', f'Is that really {r["name"]} in {r["path"]}? Until now it is only a maybe.', [r['id']])
    for r in store.all("SELECT x.id, t.name, i.path FROM item_thing x JOIN thing t ON t.id=x.thing_id JOIN item i ON i.id=x.item_id WHERE x.sure='maybe' AND i.id NOT IN (SELECT item_id FROM waits)"):
        put(40, 'maybe', f'Is that really {r["name"]} in {r["path"]}? Until now it is only a maybe.', [r['id']])
    for r in store.all("SELECT t.name, f.* FROM thing_fact f JOIN thing t ON t.id=f.thing_id WHERE f.sure='maybe'"):
        put(40, 'maybe', f'{r["name"]}, {r["kind"]}{" " + r["date"] if r["date"] else ""}: only a maybe. Is there a paper, or somebody who knows?', [r['id']])
    for r in store.all("SELECT id, kind, name FROM thing WHERE id NOT IN (SELECT thing_id FROM thing_fact WHERE kind='whose')"):
        put(38, 'whose', f'{r["name"]}: whose {"pet was that" if r["kind"] == "pet" else "was that"}, and from when to when?', [r['id']])
    for (d, _), rows in group([{**dict(r), 'date': ''} for r in left([r for r in photos if r['date_from'] == 'file name'], 'file name')]):
        put(35, 'file name', f'{len(rows)} in {d} have a date only from the name of the file. Is it right?', [r['id'] for r in rows])
    for r in store.all('SELECT place, count(*) n, min(id) id FROM item WHERE place IS NOT NULL AND id NOT IN (SELECT item_id FROM waits) AND place NOT IN (SELECT name FROM place) GROUP BY place ORDER BY n DESC'):
        put(30, 'place', f'"{r["place"]}" is not on the map yet. Where is it? The next town is enough.', [r['id']])
    told = {r[0] for r in store.all('SELECT item_id FROM story_link WHERE item_id IS NOT NULL')}
    for (d, day), rows in group(left([r for r in photos if r['date'] and r['id'] not in told], 'story')):
        put(20 + min(9, len(rows)), 'story', f'{len(rows)} from {day} in {d}. Is there a story to that day?', [r['id'] for r in rows])
    return sorted(out, key=lambda x: -x[0])
