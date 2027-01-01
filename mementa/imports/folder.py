"""originals/photos, films, letters, recordings -> one item for each file. The files stay as they are.

A file is known by its contents, so it may be moved or renamed, and the same picture twice is one item."""
import hashlib, json, os, re, secrets, shutil, subprocess, time, zipfile, zlib
import xml.etree.ElementTree as xml
from .. import picture, tools
from ..store import SECRET

KINDS = {'photo': '.jpg .jpeg .png .webp .gif .heic .heif .tif .tiff .avif', 'film': '.mp4 .mov .m4v .webm .avi .mkv .mpg .mpeg .3gp .mts',
         'recording': '.mp3 .m4a .wav .ogg .opus .aac .flac .weba', 'letter': '.txt .md .pdf .docx'}
KINDS = {e: k for k, v in KINDS.items() for e in v.split()}
WORDS = ('.vtt', '.srt')
NAMED = re.compile(r'(?<!\d)(19[0-9]{2}|20[0-4]\d)[-_.]?(0[1-9]|1[0-2])[-_.]?(0[1-9]|[12]\d|3[01])(?!\d)')


def files(root, sub=''):
    for d, dirs, names in os.walk(os.path.join(root, sub)):
        dirs[:] = sorted(x for x in dirs if not x.startswith('.'))
        for n in sorted(names):
            if not n.startswith('.') and not os.path.islink(os.path.join(d, n)):
                yield os.path.relpath(os.path.join(d, n), root).replace(os.sep, '/')


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


class Sums:
    """a file that was not touched since the last time is not read again. check --all reads everything."""
    def __init__(self, originals):
        self.path, self.root, self.old, self.new = os.path.join(os.path.dirname(originals), 'cache', 'sums.json'), originals, {}, {}
        try:
            with open(self.path, encoding='utf-8') as f:
                self.old = json.load(f)
        except (OSError, ValueError):
            pass

    def of(self, p):
        full = os.path.join(self.root, p)
        s = os.stat(full)
        k = [s.st_size, s.st_mtime_ns, s.st_ino]
        o = self.old.get(p)
        self.new[p] = o if o and o[:3] == k else k + [digest(full)]
        return self.new[p][3]

    def keep(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path + '.new', 'w', encoding='utf-8') as f:
            json.dump(self.new, f)
        os.replace(self.path + '.new', self.path)


def film_says(path):
    """length, and the day and place that a phone wrote. Not the day on which an old tape was copied."""
    if not shutil.which('ffprobe'):
        if not tools.program('ffmpeg'):
            return {}
        r = subprocess.run([tools.program('ffmpeg'), '-hide_banner', '-i', path], stdin=subprocess.DEVNULL, capture_output=True, text=True, errors='replace')
        m = re.search(r'Duration: (\d+):(\d\d):(\d\d\.\d+)', r.stderr)
        return dict(seconds=round(int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]), 1)) if m else {}
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:format_tags', '-of', 'json', path], stdin=subprocess.DEVNULL, capture_output=True, text=True)
    try:
        f = json.loads(r.stdout)['format']
    except (ValueError, KeyError):
        return {}
    t = {k.lower(): v for k, v in f.get('tags', {}).items()}
    out = dict(seconds=round(float(f['duration']), 1)) if re.match(r'[\d.]+$', str(f.get('duration'))) else {}
    d = t.get('com.apple.quicktime.creationdate', '')[:10]
    if re.fullmatch(r'\d{4}-\d\d-\d\d', d):
        out.update(date=d, date_from='camera')
    m = re.match(r'([+-]\d+\.\d+)([+-]\d+\.\d+)', t.get('com.apple.quicktime.location.iso6709', ''))
    if m:
        out.update(lat=float(m[1]), lon=float(m[2]), place_from='camera')
    return out


def cues(text):
    """WebVTT or SRT -> [(second, words)]"""
    out = []
    for block in re.split(r'\n\s*\n', text.replace('\r\n', '\n').replace('\r', '\n')):
        m = re.search(r'(?:(\d+):)?(\d\d?):(\d\d)[.,](\d+)\s*-->.*\n([\s\S]+)', block)
        if m:
            said = ' '.join(re.sub(r'<[^>]*>', '', m[5]).split())
            if said:
                out.append((int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3]) + float('0.' + m[4]), said))
    return out


def text_of(path):
    with open(path, 'rb') as f:
        b = f.read()
    try:
        return b.decode('utf-8-sig')
    except UnicodeDecodeError:
        return b.decode('cp1252', 'replace')


def word_file(path):
    """the paragraphs of a Word document (.docx). One that is damaged has none; the file itself stays as it is."""
    w = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    try:
        with zipfile.ZipFile(path) as z:
            if z.getinfo('word/document.xml').file_size > 50_000_000:
                return []
            b = z.read('word/document.xml')
        if b'<!DOCTYPE' in b or b'<!ENTITY' in b:      # Word writes neither: they could make a small file swell without end
            return []
        tree = xml.fromstring(b)
    except (zipfile.BadZipFile, KeyError, xml.ParseError, OSError, RuntimeError, NotImplementedError, zlib.error):
        return []
    out = (' '.join(''.join((e.text or '') if e.tag == w + 't' else ' ' if e.tag in (w + 'tab', w + 'br') else '' for e in p.iter()).split()) for p in tree.iter(w + 'p'))
    return [x for x in out if x]


def words(ch, item, passages, by):
    if not ch.db.execute('SELECT 1 FROM passage WHERE item_id=?', (item,)).fetchone():
        for n, (t, s) in enumerate(passages):
            ch.add('passage', item_id=item, n=n, t0=t, text=s, by=by)


def moved(p, left, same, owner, folders, sender):
    """-> the record to which a file at a new path belongs, or None. left: the records of this file that have none now; same: all of them.
    The same file can be here for two people. The path of one may never come to the record of the other: it can name them, and a file that they keep private.
    sender: who sent it just now, or False"""
    l = p.split('/')[1:-1]
    f = folders.get(l[1] if l[1:] and l[0].isdecimal() else l[0]) if l else None
    if sender is not False:
        return next((r for r in left if owner.get(r['id']) in (None, sender) or sender is None and len(same) == 1 and r['sees'] != 'held'), None)
    if len(same) == 1:
        return left[0] if left else None
    if f:      # a folder of one person
        return next((r for r in left if owner.get(r['id']) == f), None)
    if all(r['sees'] != 'held' for r in same):
        return left[0] if left else None
    n = lambda r: os.path.basename(r['path'])
    l = [r for r in same if n(r) == os.path.basename(p)]      # the name is the only other sign
    return l[0] if len(l) == 1 and l[0] in left else None


def run(store, originals, say=print):
    from .. import bring      # it uses this file too
    count = dict(new=0, known=0, moved=0, twice=0, not_read=0, whose=0)
    seen, here, sums = set(), [], Sums(originals)
    for sub in ('photos', 'films', 'letters', 'recordings', 'takeout', 'repaired'):
        here += list(files(originals, sub))
    old = {r['path']: r for r in store.all('SELECT * FROM item')}
    here.sort(key=lambda p: (p not in old, len(os.path.basename(p)), p))      # of two equal files the known one counts, then the one with the short name: not "12 copy.jpg"
    with store.change('add the files in the folders') as ch:
        by_sum = {}
        for r in store.all('SELECT * FROM item ORDER BY rowid'):
            by_sum.setdefault(r['sha256'][:64], []).append(r)
        hides = {}      # what this person may not hear of
        secret = lambda who: hides.setdefault(who, {r[0] for r in store.all(SECRET, who)})
        owner = {**{r[0]: r[1] for r in store.all('SELECT id, account_id FROM added')}, **{r[0]: r[1] for r in store.all('SELECT item_id, account_id FROM waits')}}
        folders = {bring.own_folder(store, r[0]): r[0] for r in store.all('SELECT id FROM account')}
        home = {old[p]['id'] for p in here if p in old and KINDS.get(os.path.splitext(p)[1].lower()) and sums.of(p) == old[p]['sha256'][:64]}      # still where it was
        for p in here:
            ext = os.path.splitext(p)[1].lower()
            kind = KINDS.get(ext)
            if p.startswith('letters/') and kind == 'photo':
                kind = 'letter'      # a scan of a letter
            if p.startswith('takeout/') and kind == 'letter' or ext in WORDS or ext in ('.json', '.csv'):
                continue
            if not kind:
                count['not_read'] += 1
                continue
            full = os.path.join(originals, p)
            s = sums.of(p)
            same, now = by_sum.setdefault(s, []), p in store.sent
            left = [r for r in same if r['id'] not in seen and (r['path'] == p or r['id'] not in home)]
            r = next((r for r in left if r['path'] == p), None) or moved(p, left, same, owner, folders, store.sent[p] if now else False)
            if r:
                seen.add(r['id'])
                count['known' if r['path'] == p else 'moved'] += 1
                if r['path'] != p:
                    other = ch.db.execute('SELECT id, path FROM item WHERE path=? AND id<>?', (p, r['id'])).fetchone()
                    if other:      # two files changed places
                        ch.set('item', other['id'], path=other['path'] + '#' + other['id'])
                ch.set('item', r['id'], path=p, missing=0)
                continue
            if same and not (now and all(r['id'] in secret(store.sent[p]) or r['id'] not in seen | home for r in same)):      # one that only somebody else has is new for this person, and nobody hears of the other
                count['whose' if left and not now else 'twice'] += 1
                continue
            if p in old:      # another file under a known name: the known item keeps its words, under a name of its own
                ch.set('item', old[p]['id'], path=p + '#' + old[p]['id'], missing=1)
            row = dict(kind=kind, path=p, sha256=s + (' ' + secrets.token_hex(4) if same else ''), bytes=os.path.getsize(full))
            if kind == 'photo':
                a = picture.about(full)
                row.update(lat=a['lat'], lon=a['lon'], place_from='camera' if a['lat'] is not None else None)
                if a['date']:
                    row.update(date=a['date'], date_from='camera')
                m = NAMED.search(os.path.basename(p))
                if not a['date'] and m and not a['scanned']:
                    row.update(date='-'.join(m.groups()), date_from='file name')
            elif kind in ('film', 'recording'):
                row.update(film_says(full))
            wait = store.adds and kind in ('photo', 'film')
            i = ch.add('item', **row, **(dict(sees='held') if wait else {}))
            if wait:
                ch.add('waits', item_id=i, account_id=store.adds(p), at=int(time.time()))      # in the same change: there is no moment in which others have it (waits.py)
            hides.clear()
            seen.add(i)
            same.append(dict(row, id=i, sees='held' if wait else 'family'))
            owner[i] = store.adds(p) if wait else None
            count['new'] += 1
            base = os.path.splitext(full)[0]
            if kind == 'letter' and ext in ('.txt', '.md'):
                words(ch, i, [(None, ' '.join(x.split())) for x in re.split(r'\n\s*\n', text_of(full).replace('\r\n', '\n')) if x.strip()], 'the file')
            if ext == '.docx':
                words(ch, i, [(None, x) for x in word_file(full)], 'the file')
            for e in WORDS:
                if kind in ('film', 'recording') and os.path.exists(base + e):
                    words(ch, i, cues(text_of(base + e)), 'the file')
                    break
        for r in store.all('SELECT id FROM item WHERE missing=0'):
            if r['id'] not in seen:
                ch.set('item', r['id'], missing=1)
    sums.keep()
    say(f"Files: {count['new']} new, {count['known']} known, {count['moved']} moved, {count['twice']} the same picture twice, {count['not_read']} of a kind that is not read.")
    if count['whose']:
        say(f"{count['whose']} files were moved, and two people added the same one. Mementa cannot tell whose it is, so nobody sees it. Put each into the folder of its person again, and run this once more.")
    lost = store.one('SELECT count(*) FROM item WHERE missing=1')[0]
    if lost:
        say(f'{lost} files that were here before are gone. Their names and stories are kept. Ask the person where the files went.')
