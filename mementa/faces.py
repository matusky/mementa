"""Groups of faces from the tool "faces". The measurements stay in cache/faces; "forget" throws them away. The person who added the pictures gives the names, and nobody else sees the groups (who.py, tap.py)."""
import json, os, shutil, time
from . import accounts, picture, tools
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
    if add and allowed(store):
        os.makedirs(keep(store), exist_ok=True)
        with open(f, 'w', encoding='utf-8') as h:
            json.dump(l, h)
    return l


def same(a, b):
    """how much two boxes [left, top, width, height] are the same one: 0 to 1"""
    w, h = (min(a[k] + a[k + 2], b[k] + b[k + 2]) - max(a[k], b[k]) for k in (0, 1))
    return w * h / (a[2] * a[3] + b[2] * b[3] - w * h) if w > 0 and h > 0 else 0


SAME = .4      # from here on it is the same face
LIKE, CLEAR = .42, .05      # how alike a face is to somebody, and how much more than to the next one, before a question says a name. helpers/faces.py has the first one too


def kept(store, name):
    """a list of the last "faces find". They lie beside the measurements, and go with them"""
    if not allowed(store):
        return {}
    try:
        with open(f'{keep(store)}/{name}.json', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def find(store, say=print):
    """looks for faces. When somebody takes the yes back while it is at work, nothing of it stays"""
    try:
        search(store, say)
    finally:
        if not allowed(store):
            sweep(store)


def search(store, say):
    """every picture is measured once. The groups are made for each person who added pictures, out of theirs alone"""
    if not allowed(store):
        raise Stop('Ask first: "May a program on this computer measure the faces in your pictures?" (docs/FACES.md) Then: mementa.py allow faces yes --by "Name"')
    tools.need('faces')
    items, single, whose = [], alone(store), {r['id']: r['account_id'] for r in store.all('SELECT * FROM added')}
    for r in store.all("SELECT * FROM item WHERE kind='photo' AND missing=0 AND (sees<>'held' OR id IN (" + accounts.WAITING + ")) AND id NOT IN (SELECT item_id FROM made) ORDER BY path"):
        known = [] if r['sees'] == 'held' else [[w['person_id'], json.loads(w['box'])] for w in store.all("SELECT person_id, box FROM item_person WHERE item_id=? AND role='in' AND box IS NOT NULL", r['id'])]
        if r['id'] not in whose and not known:
            continue      # nobody would be asked, and nothing can be learned from it
        src = f"{store.folder}/originals/{r['path']}"
        if os.path.splitext(src)[1].lower() not in SHOWS or src.lower().endswith(('.gif', '.avif')):
            big = f"{store.folder}/cache/{r['id']}-b.jpg"
            if not os.path.exists(big) and not picture.smaller(src, big, 2000):
                continue
            src = big
        items.append(dict(id=r['id'], path=src, year=year(r['date']), alone=[a for a in single if a[0] == r['id']], known=known, of=whose.get(r['id'])))
    got = tools.helper('faces', 'faces.py', dict(items=items, keep=keep(store)), lambda l: 'done' in l and say(f"{l['done']} of {l['of']} pictures"))
    groups, lists = [g for g in got if 'faces' in g], dict(like={}, alike={}, near={}, parts={}, members={}, boxes={g['there']: g['boxes'] for g in got if 'there' in g})
    with store.change('groups of faces, found on this computer') as ch:
        if not allowed(store):
            raise Stop('The yes for faces was taken back. Nothing was kept.')
        for r in store.all('SELECT * FROM label WHERE system=? AND person_id IS NULL AND id NOT IN (SELECT row_id FROM unknown)', FACES):
            for x in store.all('SELECT id FROM item_label WHERE label_id=?', r['id']):
                ch.take_out('item_label', x[0])
            ch.take_out('label', r['id'])
        shut = {}      # a face with an answer, also one that came while the program was at work
        for x in store.all("SELECT x.item_id, x.box FROM item_label x JOIN label l ON l.id=x.label_id WHERE l.system=? AND x.box IS NOT NULL UNION ALL SELECT item_id, box FROM item_person WHERE role='in' AND box IS NOT NULL UNION ALL SELECT item_id, box FROM not_them WHERE person_id IS NULL", FACES):
            shut.setdefault(x['item_id'], []).append(json.loads(x['box']))
        n, names, seen = 0, [], 0
        for g in groups:
            f = [x for x in g['faces'] if not any(same(x['box'], b) >= SAME for b in shut.get(x['item'], ()))]
            names.append(None)
            if not f:
                continue
            n += 1
            while store.one("SELECT 1 FROM label WHERE system=?1 AND (text=?2 OR text LIKE ?2||'.%')", FACES, f'group {n}'):
                n += 1
            t = names[-1] = f'group {n}'
            for x in f:
                label(ch, FACES, t, x['item'], json.dumps(x['box']))
            lists['like'][t], lists['alike'][t], lists['members'][t] = g['like'], g.get('alike', {}), [[x['item'], *x['box']] for x in g['faces']]
            lists['parts'][t] = [[[g['faces'][k]['item'], *g['faces'][k]['box']] for k in p] for p in g.get('parts', [])]
            seen += len(f)
        for a, b, v in (x for g in got for x in g.get('near', ())):
            if names[a] and names[b]:
                lists['near'].setdefault(names[a], {})[names[b]] = lists['near'].setdefault(names[b], {})[names[a]] = v
    for name, l in lists.items():
        f = f'{keep(store)}/{name}.json'
        with open(f + '.new', 'w', encoding='utf-8') as h:
            json.dump(l, h)
        os.replace(f + '.new', f)
    rest = len(accounts.nobodys(store))
    say(f'{seen} faces in {len(lists["like"])} groups. Only the person who added the pictures is asked who they are: mementa.py serve, sign in, and there "Who is this?".' + (f' Of {rest} photos nobody said who added them, so nobody is asked about them: mementa.py account "Name" --photos all' if rest else ''))


def people(store, also=()):
    """the faces that have a name by now: {picture: [(box, person)]}. What was said about photos that still wait counts only for the one who added them: also, their files and people"""
    out = {}
    for r in store.all("SELECT x.item_id, x.person_id, x.box, i.sees si, p.sees sp FROM item_person x JOIN item i ON i.id=x.item_id JOIN person p ON p.id=x.person_id WHERE x.role='in' AND x.sure='told' AND x.box IS NOT NULL"):
        if r['sp'] == 'held' and r['person_id'] not in also or r['si'] == 'held' and r['item_id'] not in also and store.one('SELECT 1 FROM waits WHERE item_id=?', r['item_id']):
            continue
        out.setdefault(r['item_id'], []).append((json.loads(r['box']), r['person_id']))
    return out


def likes(store, also=()):
    """how alike each group is to whom, with what was said since the last "faces find": {group: {person: how alike}}.
    A face that got a name speaks for the rest of its group, and for the groups that are like it"""
    named, members, near, out = people(store, also), kept(store, 'members'), kept(store, 'near'), {t: dict(l) for t, l in kept(store, 'alike').items()}
    said = {}
    for t, l in members.items():
        said[t] = {p for i, *b in l for c, p in named.get(i, ()) if same(b, c) >= SAME}
    for t, l in out.items():
        for p in said.get(t, ()):
            l[p] = max(.6, l.get(p, 0))
        for other, v in near.get(t, {}).items():
            for p in said.get(other, ()):
                l[p] = max(v, l.get(p, 0))
    return out


def best(alike, no=()):
    """the one person whose name a question may say, or None"""
    l = sorted(((v, p) for p, v in alike.items()), reverse=True)
    return l[0][1] if l and l[0][0] >= LIKE and (len(l) < 2 or l[0][0] - l[1][0] >= CLEAR) and l[0][1] not in no else None


def waiting(store, of=None, also=()):
    """the groups without a name, the largest first: [{label, faces: [{item, box}], alike: {person id: how alike}}]. of: only the faces in these pictures"""
    alike, out, may = likes(store, also), [], allowed(store)
    for l in store.all("SELECT * FROM label WHERE person_id IS NULL AND id NOT IN (SELECT row_id FROM unknown WHERE about='label') ORDER BY rowid"):
        f = [dict(item=x['item_id'], box=json.loads(x['box']) if x['box'] else None) for x in store.all("SELECT x.* FROM item_label x JOIN item i ON i.id=x.item_id WHERE x.label_id=? " + ("AND i.sees<>'held' " if of is None else '') + "ORDER BY x.rowid", l['id']) if of is None or x['item_id'] in of]
        own = l['system'] == FACES
        if f and (may or not own):
            out.append(dict(label=l['id'], text=l['text'], says=None if own else f'{l["system"]} calls this face "{l["text"]}"', faces=f, alike=alike.get(l['text'].partition('.')[0], {}) if own else {}))
    return sorted(out, key=lambda g: -len(g['faces']))


def apart(ch, store, label_id, of):
    """a group of another program can hold faces out of the pictures of two people. The answer is for the faces in these pictures only: -> the group that has only them"""
    rows = store.all('SELECT * FROM item_label WHERE label_id=?', label_id)
    out = [r for r in rows if r['item_id'] not in of]
    if not out:
        return label_id
    l = ch.row('label', label_id)
    new = ch.add('label', system=l['system'], text=free(store, l['system'], l['text']))
    for r in rows:
        if r['item_id'] in of:
            ch.set('item_label', r['id'], label_id=new)
    return new


def free(store, system, text):
    n = 1
    while store.one('SELECT 1 FROM label WHERE system=? AND text=?', system, f'{text}.{n}'):
        n += 1
    return f'{text}.{n}'


def smaller(ch, store, g):
    """"Not one person": the group in stricter ones. -> how many"""
    parts = kept(store, 'parts').get(g['text'], [])
    rows = [(r, json.loads(r['box'])) for r in store.all('SELECT * FROM item_label WHERE label_id=? AND box IS NOT NULL', g['label'])]
    cut = [[r for r, b in rows if any(r['item_id'] == i and same(b, c) >= SAME for i, *c in p)] for p in parts]
    cut = [p for p in cut if p]
    if len(cut) < 2:
        raise Stop('This group cannot be split. Press the faces that are somebody else, or choose "Not sure".')
    for p in cut[1:]:
        new = ch.add('label', system=FACES, text=free(store, FACES, g['text']))
        for r in p:
            ch.set('item_label', r['id'], label_id=new)
    return len(cut)


def unlabel(ch, store, item, box):
    """this face has an answer of its own now: it leaves its group"""
    for r in store.all('SELECT * FROM item_label WHERE item_id=? AND box IS NOT NULL', item):
        if same(json.loads(r['box']), box) >= SAME:
            ch.take_out('item_label', r['id'])
            l = ch.row('label', r['label_id'])
            if not l['person_id'] and not store.one('SELECT 1 FROM item_label WHERE label_id=?', l['id']) and not store.one('SELECT 1 FROM unknown WHERE row_id=?', l['id']):
                ch.take_out('label', l['id'])


def split(store, label_id, items):
    """these faces are somebody else: out of the group"""
    rows = [r for r in store.all('SELECT * FROM item_label WHERE label_id=?', label_id) if r['item_id'] in items]
    if rows:
        with store.change('faces taken out of a group') as ch:
            l = ch.row('label', label_id)
            for r in rows:      # each of them is a question of its own from now on
                if r['box']:
                    ch.set('item_label', r['id'], label_id=ch.add('label', system=l['system'], text=free(store, l['system'], l['text'])))
                else:
                    ch.take_out('item_label', r['id'])
        alone(store, [[r['item_id'], *json.loads(r['box'])] for r in rows if r['box']])
    return len(rows)


def sweep(store):
    """the measurements. They were made by "faces find", and nothing else lies in the folder"""
    for _ in range(20):      # a search that is still at work can write one more
        shutil.rmtree(keep(store), ignore_errors=True)
        if not os.path.exists(keep(store)):
            return
        time.sleep(.1)
    raise Stop(f'The measurements could not be thrown away: {keep(store)}')


def forget(store, by=None):
    """throws everything away that the program found: measurements, groups, where the faces without a name are, also in the history. Names that people gave stay, with the place of the face.
    by: who takes the yes back"""
    with store.change(f'{by} said no to faces, and all that was found is thrown away' if by else 'all that was found about faces is thrown away') as ch:
        if by:
            new = dict(value='no', said_by=by)
            ch.set('setting', 'may see faces', **new) if ch.row('setting', 'may see faces') else ch.add('setting', id='may see faces', **new)
        ids = {r['id'] for r in store.all('SELECT id FROM label WHERE system=?', FACES)}
        for r in store.all("SELECT before, after FROM change_row WHERE tbl='label'"):
            ids |= {x['id'] for x in (json.loads(r[k]) for k in ('before', 'after') if r[k]) if x['system'] == FACES}
        for t, c in (('item_label', 'label_id'), ('unknown', 'row_id'), ('label', 'id')):
            for r in store.all(f'SELECT id, {c} x FROM {t}'):
                if r['x'] in ids:
                    ch.take_out(t, r['id'])
        for r in store.all('SELECT id FROM not_them'):
            ch.take_out('not_them', r['id'])
        now = {r['id']: r['box'] for r in store.all('SELECT id, box FROM item_person')}
        ch.burn(lambda t, x: t == 'not_them' or t == 'label' and x['id'] in ids or t == 'item_label' and x['label_id'] in ids or t == 'unknown' and x['row_id'] in ids,
                lambda t, i, x: dict(x, box=None) if t == 'item_person' and x['box'] and x['box'] != now.get(i) else x)
    sweep(store)
    store.db.execute('VACUUM')      # the file keeps no rest of what was in it
