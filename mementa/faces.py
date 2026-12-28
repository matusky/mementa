"""Groups of faces from the tool "faces". The measurements stay in cache/faces; "forget" throws them away. A person gives the names."""
import json, os, shutil
from . import picture, tools
from .dates import year
from .imports.takeout import label
from .questions import FACES
from .site import SHOWS
from .store import Stop


def allowed(store):
    r = store.one("SELECT value FROM setting WHERE id='may see faces'")
    return bool(r) and r[0] == 'yes'


def keep(store):
    return store.folder + '/cache/faces'


def alone(store, add=None):
    """faces that a person took out of a group: they are asked one by one"""
    f = keep(store) + '/alone.json'
    l = json.load(open(f, encoding='utf-8')) if os.path.exists(f) else []
    if add:
        l += [a for a in add if a not in l]
        os.makedirs(keep(store), exist_ok=True)
        with open(f, 'w', encoding='utf-8') as h:
            json.dump(l, h)
    return l


def find(store, say=print):
    if not allowed(store):
        raise Stop('Ask first: "May a program on this computer measure the faces in your pictures?" (docs/FACES.md) Then: mementa.py allow faces yes --by "Name"')
    tools.need('faces')
    items, single = [], alone(store)
    for r in store.all("SELECT * FROM item WHERE kind='photo' AND missing=0 AND sees<>'held' AND id NOT IN (SELECT item_id FROM made) ORDER BY path"):
        src = f"{store.folder}/originals/{r['path']}"
        if os.path.splitext(src)[1].lower() not in SHOWS or src.lower().endswith(('.gif', '.avif')):
            big = f"{store.folder}/cache/{r['id']}-b.jpg"
            if not os.path.exists(big) and not picture.smaller(src, big, 2000):
                continue
            src = big
        items.append(dict(id=r['id'], path=src, year=year(r['date']), alone=[a for a in single if a[0] == r['id']],
                          known=[[w['person_id'], json.loads(w['box'])] for w in store.all("SELECT person_id, box FROM item_person WHERE item_id=? AND role='in' AND box IS NOT NULL", r['id'])]))
    got = tools.helper('faces', 'faces.py', dict(items=items, keep=keep(store)), lambda l: 'done' in l and say(f"{l['done']} of {l['of']} pictures"))
    groups = [g for g in got if 'faces' in g]
    with store.change('groups of faces, found on this computer') as ch:
        for r in store.all('SELECT * FROM label WHERE system=? AND person_id IS NULL AND id NOT IN (SELECT row_id FROM unknown)', FACES):
            for x in store.all('SELECT id FROM item_label WHERE label_id=?', r['id']):
                ch.take_out('item_label', x[0])
            ch.take_out('label', r['id'])
        shut = [(x['item_id'], json.loads(x['box'])) for x in store.all('SELECT x.* FROM item_label x JOIN label l ON l.id=x.label_id WHERE l.system=? AND x.box IS NOT NULL', FACES)]
        n, like, alike, seen = store.one('SELECT count(*) FROM label WHERE system=?', FACES)[0], {}, {}, 0
        for g in groups:
            f = [x for x in g['faces'] if not any(x['item'] == i and abs(x['box'][0] - b[0]) + abs(x['box'][1] - b[1]) < .02 for i, b in shut)]
            if not f:
                continue
            n += 1
            while store.one('SELECT 1 FROM label WHERE system=? AND text=?', FACES, f'group {n}'):
                n += 1
            for x in f:
                label(ch, FACES, f'group {n}', x['item'], json.dumps(x['box']))
            like[f'group {n}'], alike[f'group {n}'] = g['like'], g.get('alike', {})
            seen += len(f)
    with open(keep(store) + '/like.json', 'w', encoding='utf-8') as h:
        json.dump(like, h)
    with open(keep(store) + '/alike.json', 'w', encoding='utf-8') as h:
        json.dump(alike, h)
    say(f'{seen} faces in {len(like)} groups. A person says who they are: mementa.py serve, and there "Who is this?".')


def waiting(store):
    """the groups without a name, the largest first: [{label, faces: [{item, box}], like: [person ids], alike: {person id: how alike}}]"""
    def kept(name):
        if not os.path.exists(f'{keep(store)}/{name}.json'):
            return {}
        with open(f'{keep(store)}/{name}.json', encoding='utf-8') as f:
            return json.load(f)
    like, alike = kept('like'), kept('alike')
    out = []
    for l in store.all('SELECT l.*, count(*) n FROM label l JOIN item_label x ON x.label_id=l.id JOIN item i ON i.id=x.item_id WHERE l.person_id IS NULL AND i.sees<>\'held\' AND l.id NOT IN (SELECT row_id FROM unknown WHERE about=\'label\') GROUP BY l.id ORDER BY n DESC, l.rowid'):
        f = [dict(item=x['item_id'], box=json.loads(x['box']) if x['box'] else None) for x in store.all('SELECT * FROM item_label WHERE label_id=? ORDER BY rowid', l['id'])]
        out.append(dict(label=l['id'], says=None if l['system'] == FACES else f'{l["system"]} calls this face "{l["text"]}"', faces=f, like=like.get(l['text'], []) if l['system'] == FACES else [], alike=alike.get(l['text'], {}) if l['system'] == FACES else {}))
    return out


def split(store, label_id, items):
    """these faces are somebody else: out of the group"""
    rows = [r for r in store.all('SELECT * FROM item_label WHERE label_id=?', label_id) if r['item_id'] in items]
    if rows:
        with store.change('faces taken out of a group') as ch:
            for r in rows:
                ch.take_out('item_label', r['id'])
        alone(store, [[r['item_id'], *json.loads(r['box'])] for r in rows if r['box']])
    return len(rows)


def forget(store):
    """throws the measurements away. Names that people gave stay."""
    if os.path.isdir(keep(store)):
        shutil.rmtree(keep(store))      # made by "faces find", nothing else lies in it
    with store.change('the groups of faces without a name are forgotten') as ch:
        for r in store.all('SELECT * FROM label WHERE system=? AND person_id IS NULL', FACES):
            for x in store.all('SELECT id FROM item_label WHERE label_id=?', r['id']):
                ch.take_out('item_label', x[0])
            ch.take_out('label', r['id'])
