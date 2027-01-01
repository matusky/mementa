"""Reads the archive and a finished folder of pages, and says what is wrong. Shares no code with the program that makes the pages."""
import hashlib, json, os, re, sqlite3


def text_files(folder):
    for d, _, names in os.walk(folder):
        for n in names:
            if n.endswith(('.js', '.html', '.css')):
                with open(os.path.join(d, n), encoding='utf-8') as f:
                    yield os.path.relpath(os.path.join(d, n), folder), f.read()


def archive(folder, whole=False):
    """-> list of what is wrong"""
    bad = []
    db = sqlite3.connect(f'{folder}/archive.sqlite')
    db.execute('PRAGMA query_only=ON')
    if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok' or db.execute('PRAGMA foreign_key_check').fetchone():
        bad.append('the archive file itself is damaged: take the last backup')
    for t in ('person', 'other_name', 'fact', 'item_person', 'story', 'place', 'thing', 'thing_name', 'thing_fact', 'item_thing', 'worth', 'not_them'):
        n = db.execute(f"SELECT count(*) FROM {t} WHERE trim(said_by)=''").fetchone()[0]
        if n:
            bad.append(f'{n} records in "{t}" do not say who said it')
    n = sum(db.execute(f'SELECT count(*) FROM {t} f LEFT JOIN source s ON s.id=f.source_id WHERE s.id IS NULL').fetchone()[0] for t in ('fact', 'thing_fact'))
    if n:
        bad.append(f'{n} facts have no source')
    for path, sha, size in db.execute('SELECT path, sha256, bytes FROM item WHERE missing=0'):
        p = f'{folder}/originals/{path}'
        if not os.path.exists(p):
            bad.append(f'{path} is gone')
        elif os.path.getsize(p) != size:
            bad.append(f'{path} was changed')
        elif whole:
            h = hashlib.sha256()
            with open(p, 'rb') as f:
                while b := f.read(1 << 20):
                    h.update(b)
            if h.hexdigest() != sha[:64]:
                bad.append(f'{path} was changed')
    for t in ('person', 'fact', 'source', 'item', 'story', 'thing', 'thing_fact'):
        for (i,) in db.execute(f"SELECT id FROM {t} WHERE sees='public' AND id NOT IN (SELECT row_id FROM yes WHERE tbl=?)", (t,)):
            bad.append(f'{t} {i} is public without a yes')
    db.close()
    return bad


def pages(folder, site):
    """a finished folder: what may not be there, and what asks somebody outside"""
    bad = []
    db = sqlite3.connect(f'{folder}/archive.sqlite')
    db.execute('PRAGMA query_only=ON')
    files = dict(text_files(site))
    data = files.pop('data.js', '')
    try:
        D = json.loads(data[len('window.FAMILY='):].rstrip().rstrip(';'))
    except ValueError:
        return ['data.js cannot be read']
    pub = D['public']
    for n, t in files.items():
        for u in re.findall(r'(?:https?:)?//[\w.-]+\.\w+[^\s"\'<>)]*', t):
            if 'w3.org' not in u:
                bad.append(f'{n} asks an address outside: {u[:60]}')
    shut = "sees<>'public'" if pub else "sees='held'"
    for t in ('person', 'fact', 'source', 'item', 'story', 'thing', 'thing_fact'):
        for (i,) in db.execute(f'SELECT id FROM {t} WHERE {shut}'):
            if i in data or any(i in t for n, t in files.items() if n.startswith('see')) or any(i in n for n in os.listdir(site + '/m')):
                bad.append(f'{t} {i} is on the pages, but it is not open')
    if D.get('host'):
        for d, _, names in os.walk(site):
            bad += [f'{n} is only a pointer: a web host would not get the file' for n in names if os.path.islink(os.path.join(d, n))]
    if pub:
        # the names of everybody without a yes, also inside the words of an open story or letter
        open_ = ' '.join(r[0] for r in db.execute("SELECT name FROM person WHERE sees='public'")).lower().split()
        words = json.dumps(D, ensure_ascii=False).lower()
        closed = [r[0] for r in db.execute("SELECT name FROM person WHERE sees<>'public' UNION SELECT o.name FROM other_name o JOIN person p ON p.id=o.person_id WHERE p.sees<>'public'")]
        for w in sorted({w for n in closed for w in re.findall(r'[^\W\d_]{3,}', n.lower()) if w not in open_ and n != 'Name not known'}):
            if re.search(rf'(?<!\w){re.escape(w)}(?!\w)', words):
                bad.append(f'the word "{w}" is in the public copy; it is a name of somebody without a yes')
        for d, _, names in os.walk(site):
            for n in names:
                p = os.path.join(d, n)
                if os.path.islink(p):
                    bad.append(f'{n} is only a pointer to a private file')
                    continue
                with open(p, 'rb') as f:
                    b = f.read()
                if n.endswith(('.woff2', '.js', '.css', '.html', '.txt')):
                    continue
                e = b.find(b'Exif\0\0')
                if b'ns.adobe.com/xap' in b or b'Photoshop 3.0' in b or b'\xa9xyz' in b or b'quicktime.location' in b or e >= 0 and int.from_bytes(b[e - 2:e], 'big') > 40:
                    bad.append(f'{n} still says where or when it was made')
    db.close()
    return sorted(set(bad))
