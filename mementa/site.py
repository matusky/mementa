"""The archive -> a folder of plain pages. No server program, no account, nothing from outside."""
import concurrent.futures, hashlib, json, os, shutil, time
from . import looking, picture, public
from .store import Stop, same

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'web')
ODD = ('.avi', '.mkv', '.mpg', '.mpeg', '.3gp', '.mts')      # films that no browser plays
SHOWS = ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.avif')


def family(t, r):
    """may the family see this row? The one rule for their pages, and for the page that lists what is held back (held.py)"""
    return r['sees'] in ('family', 'public')      # a word that it does not know is shut


def files(db, ok, pub=False, gone=False):
    """-> ({id: row} of the files that `ok` lets through, the repaired copies). gone: also those whose file is not there now"""
    I = {r['id']: r for r in db.execute(f"SELECT * FROM item {'' if gone else 'WHERE missing=0 '}ORDER BY date IS NULL, replace(date, 'about ', ''), path").fetchall() if ok('item', r)}
    made = {r['item_id']: r for r in db.execute('SELECT * FROM made').fetchall()}
    return {i: r for i, r in I.items() if i not in made or pub or made[i]['from_id'] in I}, made      # a copy of a held picture is held too


def once(db, I):
    """the same file can be here for several people, each with a record of their own (waits.py). The pages show it once, as long as one of these records is open.
    I: {id: row} of the open ones. -> {id: id of the record under which the pages show it}"""
    first, out = {}, {}
    for r in db.execute('SELECT id FROM item ORDER BY rowid').fetchall():
        if r[0] in I:
            k = I[r[0]]['sha256'][:64]
            if k not in first or I[first[k]]['missing'] and not I[r[0]]['missing']:
                first[k] = r[0]
    for i, r in I.items():
        out[i] = first[r['sha256'][:64]]
    return out


def shown(db):
    """once() for everything that the family sees"""
    return once(db, files(db, family, gone=True)[0])


def join(x, y):
    """what an open record says, and what another one of the same file adds. Nothing that is said already is changed"""
    for l in (('title',), ('date', 'date_from'), ('place',), ('at',), ('credit',), ('link',), ('seconds',), ('made',), ('words', 'words_by', 'checked')):
        if l[0] not in x and l[0] in y:
            x.update({k: y[k] for k in l if k in y})
    if y.get('note') and y['note'] not in x.get('note', ''):
        x['note'] = '\n'.join(filter(None, (x.get('note'), y['note'])))
    for k in ('who', 'things'):
        for w in y.get(k, []):
            o = next((o for o in x.get(k, []) if (o['id'], o.get('role')) == (w['id'], w.get('role'))), None)
            if o is None:
                x.setdefault(k, []).append(w)
            elif 'box' not in o and 'box' in w:
                o['box'] = w['box']
    for m in y.get('marks', []):
        if m not in x.get('marks', []):
            x.setdefault('marks', []).append(m)


def who_on(db, item):
    """the rows of item_person of one open photo, also from the other open records of the same file"""
    out = {}
    for i in (item, *(r['id'] for r in same(db, item) if family('item', r))):
        for r in db.execute('SELECT * FROM item_person WHERE item_id=? ORDER BY rowid', (i,)).fetchall():
            o = out.get((r['person_id'], r['role']))
            if o is None or not o['box'] and r['box']:
                out[r['person_id'], r['role']] = r
    return list(out.values())


def who_in(rows, P, by=lambda s: s):
    """who is in one file, as the pages get it. rows: of item_person; P: the people that may be seen"""
    return [{k: v for k, v in dict(id=w['person_id'], role=w['role'], t0=w['t0'], box=json.loads(w['box']) if w['box'] else None, sure=w['sure'], by=by(w['said_by'])).items() if v is not None} for w in rows if w['person_id'] in P]


def collect(db, who, also=()):
    """everything that `who` ('family' or 'public') may see. It starts with nothing and adds only what is open.
    also: ids of files and people that wait for the one person who asks (waits.py). Never for a folder of pages"""
    pub = who == 'public'
    if pub:
        ok = lambda t, r: r['sees'] == 'public' and not public.waits(db, t, r['id'])
    else:
        ok = lambda t, r: family(t, r) or r['id'] in also
    q = lambda sql, *a: db.execute(sql, a).fetchall()
    P = {r['id']: r for r in q('SELECT * FROM person ORDER BY rowid') if ok('person', r)}
    names = {r['name'] for r in P.values()}
    by = lambda s: s if not pub or s in names else 'the family'      # who said it is a name too
    S = {r['id']: r for r in q('SELECT * FROM source') if ok('source', r)}
    I, made = files(db, ok, pub, gone=True)
    at = {**once(db, {i: r for i, r in I.items() if i not in also}), **{i: i for i in also if i in I}}      # under which id a file is on the pages
    I = {i: r for i, r in I.items() if not I[at[i]]['missing'] and (pub or i not in made or not I[at[made[i]['from_id']]]['missing'])}      # of a file that is not there, only the words, when another record has it
    at = {i: at[i] for i in I}
    T = {r['id']: r for r in q('SELECT * FROM thing ORDER BY rowid') if ok('thing', r)}
    items, people, stories, things = {}, {}, [], {}
    for i, r in I.items():
        x = {k: r[k] for k in ('kind', 'title', 'note', 'date', 'place', 'seconds', 'credit', 'link') if r[k]}
        if not pub:
            x.update(date_from=r['date_from'], file=r['path'], at=[r['lat'], r['lon']] if r['lat'] is not None else None)
        x['who'] = who_in(q('SELECT * FROM item_person WHERE item_id=? ORDER BY rowid', i), P, by)
        x['things'] = [{k: v for k, v in dict(id=w['thing_id'], t0=w['t0'], box=json.loads(w['box']) if w['box'] else None, sure=w['sure'], by=by(w['said_by'])).items() if v is not None}
                       for w in q('SELECT * FROM item_thing WHERE item_id=? ORDER BY rowid', i) if w['thing_id'] in T]
        x['words'] = [[w['t0'], w['text']] for w in q('SELECT * FROM passage WHERE item_id=? ORDER BY n', i)]
        h = q('SELECT by, checked FROM passage WHERE item_id=? LIMIT 1', i)
        if h and x['words']:
            x['words_by'] = 'the family' if pub else h[0]['by']
            x['checked'] = h[0]['checked']
        if not pub:
            x['marks'] = [[m['t0'], at.get(m['about_id']), m['question'], m['said_by']] for m in q('SELECT * FROM mark WHERE item_id=? ORDER BY t0', i)]
        if i in made:
            m = made[i]
            x['made'] = {k: v for k, v in dict(how=m['how'], faces=m['faces'], color=m['color'], **{'from': at.get(m['from_id'])}).items() if v}
        items[i] = {k: v for k, v in x.items() if v not in (None, [], '')}
    for i in [i for i in items if at[i] != i]:
        join(items[at[i]], items.pop(i))
    sexes = {} if pub else {r['id']: r['value'] for r in q('SELECT * FROM sex')}
    for i, r in P.items():
        facts = []
        for f in q('SELECT * FROM fact WHERE person_id=? OR other_id=? ORDER BY date IS NULL, date, rowid', i, i):
            if ok('fact', f) and f['source_id'] in S and f['person_id'] in P and (not f['other_id'] or f['other_id'] in P):
                s = S[f['source_id']]
                back = f['other_id'] == i
                kind = 'child' if back and f['kind'] == 'parent' else f['kind']
                facts.append({k: v for k, v in dict(id=f['id'], kind=kind, other=(f['person_id'] if back else f['other_id']), date=f['date'], place=f['place'], text=f['text'], sure=f['sure'], source=s['title'],
                                                    item=at.get(s['item_id']), link=s['link'], by=by(f['said_by']), picked=f['picked'] or None).items() if v is not None})
        people[i] = {k: v for k, v in dict(name=r['name'], living=r['living'], sex=sexes.get(i), portrait=at.get(r['portrait']), facts=facts,
                                           also=[] if pub else [o[0] for o in q('SELECT name FROM other_name WHERE person_id=?', i)]).items() if v not in (None, []) or k == 'facts'}
    for i, r in T.items():
        facts = []
        for f in q("SELECT * FROM thing_fact WHERE thing_id=? ORDER BY date IS NULL, replace(date, 'about ', ''), rowid", i):
            if ok('thing_fact', f) and f['source_id'] in S and (not f['person_id'] or f['person_id'] in P):
                s = S[f['source_id']]
                facts.append({k: v for k, v in dict(id=f['id'], kind=f['kind'], person=f['person_id'], date=f['date'], place=f['place'], text=f['text'], sure=f['sure'], source=s['title'],
                                                    item=at.get(s['item_id']), link=s['link'], by=by(f['said_by'])).items() if v is not None})
        things[i] = {k: v for k, v in dict(kind=r['kind'], name=r['name'], what=r['what'], portrait=at.get(r['portrait']), facts=facts,
                                           also=[] if pub else [o[0] for o in q('SELECT name FROM thing_name WHERE thing_id=?', i)]).items() if v not in (None, []) or k == 'facts'}
    for r in q('SELECT * FROM story ORDER BY date IS NULL, date, rowid'):
        if ok('story', r):
            l = q('SELECT * FROM story_link WHERE story_id=? ORDER BY rowid', r['id'])
            stories.append(dict(id=r['id'], title=r['title'], text=r['text'], date=r['date'], by=by(r['said_by']), written_by=r['written_by'], **(dict(source=S[r['source_id']]['title'], link=S[r['source_id']]['link']) if r['source_id'] in S else {}), people=[x['person_id'] for x in l if x['person_id'] in P], items=list(dict.fromkeys(at[x['item_id']] for x in l if x['item_id'] in I)), things=[x[0] for x in q('SELECT thing_id FROM story_thing WHERE story_id=? ORDER BY rowid', r['id']) if x[0] in T]))
    used = {x.get('place') for x in items.values()} | {f.get('place') for p in (*people.values(), *things.values()) for f in p['facts']}
    if not pub:      # a place that nobody used yet stays. One that only something held back names would tell of it
        used |= {r['name'] for r in q('SELECT name FROM place')} - {r[0] for t in ('item', 'fact', 'thing_fact') for r in q(f'SELECT place FROM {t}')}
    places = {r['name']: [round(r['lat'], 1 if pub else 4), round(r['lon'], 1 if pub else 4)] for r in q('SELECT * FROM place') if r['name'] in used}
    title = (q("SELECT value FROM setting WHERE id='title'") or [['Our family']])[0][0]
    out = dict(title=title, public=pub, people=people, items=items, stories=stories, places=places, things=things)
    if not pub:
        out['asked'] = [r['text'] for r in q("SELECT text FROM question WHERE state='open' ORDER BY rowid")]
        out['open'] = [r['text'] for r in q("SELECT text FROM question WHERE state='nobody knows' ORDER BY rowid")]
    return out, {i: I[i]['path'] for i in items}


def eyes(db, data):
    """-> (the family for relations.py, everybody who may look). Only for the private pages: a public copy knows no visitors"""
    P, q = data['people'], lambda sql: db.execute(sql).fetchall()
    k = looking.kin(data, [(r['looks_id'], r['person_id'], r['word']) for r in q('SELECT * FROM calls')], [(r['person_id'], r['word'], r['other_id']) for r in q('SELECT * FROM told_kin') if r['person_id'] in P and r['other_id'] in P])
    return k, [i for i, p in P.items() if p['living'] != 'no']


def see(db, data, new, host, me=None):
    """one small file for each person who may look: see/<person>.js. On a web host a visitor comes with their own link: see/k-<key>.js says who has it."""
    k, all_ = eyes(db, data)
    os.makedirs(new + '/see')

    def put(name, what, value):
        with open(f'{new}/see/{name}.js', 'w', encoding='utf-8') as f:
            f.write(f'window.{what}=' + json.dumps(value, ensure_ascii=False, separators=(',', ':')).replace('\u2028', ' ').replace('\u2029', ' ') + ';\n')
    for i in all_ if me is None else [me]:
        if i in data['people']:
            put(i, 'SEE', looking.view(data, i, k))
    if me is not None:
        put('me', 'ME', dict(id=me))
    elif host:
        put('me', 'ME', None)      # a door that knows who signed in answers this address itself
        for v in db.execute('SELECT * FROM visitor WHERE yes_by IS NOT NULL').fetchall():
            if v['person_id'] in all_:
                put('k-' + v['key'], 'ME', dict(id=v['person_id']))
            elif v['who'] != 'person':
                put('k-' + v['key'], 'ME', dict(id=None))      # they see the family as it is, and nobody asks them who they are


def media(job):
    """the files of one item. -> (id, what the page needs to know, its faces: {person: how many points wide the cut is}) """
    i, path, kind, originals, cache, out, pub, real, boxes, scenes = job
    src, ext = os.path.join(originals, path), os.path.splitext(path)[1].lower()
    put = f'{out}/m/{i}'
    said, faces = {}, {}

    def cached(name, make):
        f = f'{cache}/{name}'
        return f if os.path.exists(f) or make(f) else None

    def give(f, to):
        """a clean copy for strangers; the file itself for a web host; at home only a pointer to it, so that it is not there twice"""
        if real:
            shutil.copyfile(f, to)
            return True
        if not pub:
            try:
                os.symlink(os.path.relpath(os.path.realpath(f), os.path.realpath(os.path.dirname(to))), to)
            except OSError:      # Windows
                shutil.copyfile(f, to)
            return True
        with open(f, 'rb') as h:
            b = picture.clean(h.read())
        if b is None:
            return False
        with open(to, 'wb') as h:
            h.write(b)
        return True
    is_picture = kind == 'photo' or kind == 'letter' and ext not in ('.txt', '.md', '.pdf', '.docx')
    if is_picture:
        small = cached(f'{i}-s.jpg', lambda f: picture.smaller(src, f, 640))
        big = src if ext in SHOWS and not (pub and ext not in ('.jpg', '.jpeg', '.png')) else cached(f'{i}-b.jpg', lambda f: picture.smaller(src, f, 2000))
        if big and give(big, put + (e := os.path.splitext(big)[1].lower())):
            said['m'] = i + e
        if small and give(small, f'{out}/m/{i}-s.jpg'):
            said['s'] = f'{i}-s.jpg'
        elif 'm' in said:
            said['s'] = said['m']
        # the pages show a face as a part of the whole picture: no cut picture is ever saved
        size = boxes and big and picture.shape(big)
        if size and max(size) > 2400:      # a big one goes to the faces in a smaller size
            large = cached(f'{i}-l.jpg', lambda f: picture.smaller(src, f, 1800))
            if large and give(large, f'{out}/m/{i}-l.jpg'):
                said['l'], size = f'{i}-l.jpg', picture.shape(large)
        for who, box in boxes if size else ():
            faces[who] = round(picture.cut(box, size[0] / size[1])[0] * size[0])
    elif kind in ('film', 'recording'):
        better = None
        if not pub and ext in ODD:
            better = cached(f'{i}-w.mp4', lambda f: picture.plays_everywhere(src, f))
        elif not pub and ext == '.weba':
            better = cached(f'{i}-w.weba', lambda f: picture.sound_with_length(src, f))
        elif not pub and os.path.exists(f'{cache}/{i}-w.mp4'):      # made by mementa.py film
            better = f'{cache}/{i}-w.mp4'
        to = os.path.splitext(better or src)[1].lower()
        if (picture.clean_film(src, put + ext) if pub else give(better or src, put + to)):
            said['m'] = i + to
        if kind == 'film':
            s = cached(f'{i}-f.jpg', lambda f: picture.still(src, f))
            if s and give(s, f'{out}/m/{i}-s.jpg'):
                said['s'] = f'{i}-s.jpg'
            for t in scenes:
                s = cached(f'{i}-c{t}.jpg', lambda f: picture.still(src, f, t))
                if s and give(s, f'{out}/m/{i}-c{t}.jpg'):
                    said.setdefault('scenes', []).append([t, f'{i}-c{t}.jpg'])
    elif ext in ('.pdf', '.docx') and not pub and give(src, put + ext):
        said['m'] = i + ext
    if 'm' not in said and ext not in ('.txt', '.md', '.docx'):
        said['cannot'] = 1
    size = 's' in said and picture.shape(f"{out}/m/{said['s']}")
    if size:
        said['r'] = round(size[0] / size[1], 3)
    return i, said, faces


PAGES = 1      # what a copy may hold. 1: no groups of faces without a name. A copy of an older version has them


def stamp():
    """which version of Mementa makes the pages: another one makes them again before it shows them"""
    h = hashlib.sha256()
    for f in sorted([*(os.path.join(p, f) for p, _, l in os.walk(WEB) for f in l if not f.startswith('.')), *(os.path.join(os.path.dirname(WEB), f) for f in ('site.py', 'looking.py'))]):
        with open(f, 'rb') as x:
            h.update(hashlib.sha256(x.read()).digest())
    return h.hexdigest()


def fresh(out):
    """were these pages made by this version?"""
    try:
        with open(out + '/.version', encoding='utf-8') as f:
            return f.read() == stamp()
    except OSError:
        return False


def build(db, folder, out, who='family', say=print, sample=False, host=False, me=None):
    """host: the pages of the family with real files in place of pointers, for a web host. me: only what is on the side of this person; the rest is not in the folder at all"""
    data, paths = collect(db, who)
    looking.settle(data)
    if me is not None:
        data = looking.only(data, looking.view(data, me, eyes(db, data)[0]))
        paths = {i: p for i, p in paths.items() if i in data['items']}
    elif who != 'public':
        data['ask'] = looking.likely(data, '')      # "Which one are you?"
    if host:
        for x in data['items'].values():
            x['file'] = x['file'].split('/')[-1]      # the folders say who added it: nobody outside needs that
        data['host'] = time.strftime('%Y-%m-%d')
    if sample:
        data['sample'] = sample
        if sample == 'two-sides':
            data['first'] = db.execute("SELECT person_id FROM visitor WHERE who='person' ORDER BY address").fetchone()[0]
            new_ = db.execute("SELECT address FROM visitor WHERE who='waits' ORDER BY address").fetchone()[0]
            data['door'] = dict(address=new_, likely=looking.likely(data, new_, (data['first'],)))
    originals, cache = folder + '/originals', folder + '/cache'
    os.makedirs(cache, exist_ok=True)
    new = out + '.new'
    if os.path.lexists(new):
        shutil.rmtree(new)
    if os.path.exists(out) and not os.path.exists(out + '/.made-by-mementa'):
        raise Stop(f'{out} is there already and was not made by Mementa. Choose another folder.')
    shutil.copytree(WEB, new)
    os.makedirs(new + '/m')
    jobs = [(i, p, data['items'][i]['kind'], originals, cache, new, who == 'public', host, [(w['id'], w['box']) for w in (*data['items'][i].get('who', []), *data['items'][i].get('things', [])) if w.get('box')], [m[0] for m in data['items'][i].get('marks', []) if not m[1] and not m[2]]) for i, p in paths.items()]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for n, (i, said, faces) in enumerate(pool.map(media, jobs), 1):
            data['items'][i].update(said)
            for w in (*data['items'][i].get('who', []), *data['items'][i].get('things', [])):
                if w.get('box') and w['id'] in faces:
                    w['px'] = faces[w['id']]
            if n % 500 == 0:
                say(f'{n} of {len(jobs)} files')
    if who == 'public':
        dead = [i for i, x in data['items'].items() if 'cannot' in x]
        if dead:
            shutil.rmtree(new)
            raise Stop(f'{len(dead)} files cannot be cleaned of their hidden place and date on this computer: {", ".join(paths[i] for i in dead[:5])}. Films need ffmpeg; HEIC, WebP and TIFF need ImageMagick; a PDF cannot go out, its words can. No public copy was made.')
    with open(new + '/data.js', 'w', encoding='utf-8') as f:
        f.write('window.FAMILY=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('\u2028', ' ').replace('\u2029', ' ') + ';\n')
    if who != 'public':
        see(db, data, new, host, me)
    if host:
        with open(new + '/_headers', 'w', encoding='utf-8') as f:      # some hosts read this file; the others let it lie
            f.write('/*\n  X-Robots-Tag: noindex, nofollow\n  Referrer-Policy: no-referrer\n  X-Content-Type-Options: nosniff\n')
    with open(new + '/.made-by-mementa', 'w', encoding='utf-8') as f:
        f.write('host' if host else who)
    if not host and who != 'public':
        with open(new + '/.version', 'w', encoding='utf-8') as f:
            f.write(stamp())
    if os.path.exists(out):
        shutil.rmtree(out)      # made by Mementa; no original lies in it, only pointers
    os.rename(new, out)
    n = sum('cannot' in x for x in data['items'].values())
    if n:
        say(f'{n} files have no picture on the pages: this computer has no program that can read them (docs/READING.md).')
    return data
