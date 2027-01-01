"""Bringing things in: from a folder, from a scanner, from a downloaded export, from the page "Add photos". Always copies; what is here already is left out."""
import filecmp, os, re, shutil, stat, threading, time, zipfile, zlib
from .imports.folder import KINDS, WORDS, digest, files
from .store import SECRET, SUM, Stop

HOME = dict(photo='photos', film='films', recording='recordings', letter='letters')
SPARE = 1 << 30      # this much of the disk stays free


def safe(name):
    """a name from elsewhere -> one that is harmless here"""
    n = re.sub(r'[\x00-\x1f\x7f<>:"|?*\\]', '_', os.path.basename(name.replace('\\', '/'))).strip(' .')
    return n[-150:] or 'file'


def place(name):
    """which folder of originals it belongs to, or None"""
    e = os.path.splitext(name)[1].lower()
    return HOME[KINDS[e]] if e in KINDS else 'tree' if e == '.ged' else None


def room(a, size):
    if shutil.disk_usage(a).free - size < SPARE:
        raise Stop('The disk is nearly full. Nothing more was taken in.')


ONE = threading.RLock()      # one at a time chooses a name and writes


def spot(to, alike):
    """a free path for a new file: `to`, or "name 2", "name 3". None when one of them is this very file already. alike(path) -> is it the same?"""
    b, e = os.path.splitext(to)
    n = 1
    while os.path.lexists(to):
        if os.path.isfile(to) and alike(to):
            return None
        n += 1
        to = f'{b} {n}{e}'
    return to


def settle(new, to, alike):
    """a finished file -> its place in originals, never over another one. -> the path, or None when it is there already"""
    while (at := spot(to, alike)) is not None:
        try:
            os.makedirs(os.path.dirname(at), exist_ok=True)
        except (FileExistsError, NotADirectoryError):
            raise Stop(f'{os.path.basename(to)}: a file here has the name of its folder. Nothing was replaced.')
        try:
            os.link(new, at)      # fails when something is there, also when another program has just put it there
            os.remove(new)
        except FileExistsError:
            continue
        except OSError:      # a disk that knows no links
            if os.path.lexists(at):
                continue
            os.rename(new, at)
        return at


def sum_of(path):
    c = 0
    with open(path, 'rb') as f:
        while b := f.read(1 << 20):
            c = zlib.crc32(b, c)
    return c


def is_note(p):
    return p.lower().endswith(('.json', '.csv'))


def own_folder(store, who):
    """the name of the folder for what this account adds. Nothing of somebody else lies there: a number behind a name would say that they have one with this name"""
    if not who:
        return ''
    name = store.one('SELECT name FROM account WHERE id=?', who)[0]
    plain = safe(name) == name and not re.fullmatch(r'icloud( \d+)?|added .*|takeout', name, re.I)
    return name if plain else f'{safe(name)} {who[:4]}'      # two names must not become one folder


def secret(store, who):
    """-> f(path): is this a file that only somebody else has? It is no "here already" then, and nobody hears of it (waits.py)"""
    l, o = {r[0] for r in store.all(f'SELECT path FROM item WHERE id IN ({SECRET})', who)}, store.folder + '/originals'
    return lambda f: os.path.relpath(f, o).replace(os.sep, '/') in l


def unwritten(store, who):
    """-> f(path, its sum or None): this file came once, and this person has no record of it now: the family saw the one of somebody else then, and does not any more. So it is new"""
    paths, sums, o = {r[0] for r in store.all('SELECT path FROM item')}, {r[0] for r in store.all(f'SELECT {SUM} FROM item WHERE missing=0 AND id NOT IN ({SECRET})', who)}, store.folder + '/originals'
    return lambda f: os.path.splitext(f)[1].lower() in KINDS and os.path.relpath(f, o).replace(os.sep, '/') not in paths and digest(f) not in sums


def found(to, alike):
    """the file that is there already, by the names that spot() tries"""
    b, e = os.path.splitext(to)
    n = 1
    while os.path.lexists(to):
        if os.path.isfile(to) and alike(to):
            return to
        n += 1
        to = f'{b} {n}{e}'


def lay(a, base, l, came=None, key=None, new_=lambda f: False):
    """the files of one export -> originals/base. Its notes find their picture by the folder, so an export stays together:
    when a picture or its note has the name of another one there, the whole export gets a folder of its own. A picture that is in one of these folders already is not copied again.
    l: [(path in the export, alike(path), write(to a new path), is it the note of one picture)]. key: what all parts of this export have in common. -> (base, how many are new, how many were here)"""
    o = f'{a}/originals/'
    at = lambda n: base if n == 1 else f'takeout/{n}{base[7:]}' if base.startswith('takeout') else f'{base} {n}'
    bases = [at(1)]
    while os.path.isdir(o + at(len(bases) + 1)):
        bases.append(at(len(bases) + 1))
    seen = [*bases, *(f'{base}/{d}' for d in (sorted(os.listdir(o + base)) if base.startswith('takeout') and os.path.isdir(o + base) else []) if STAMP.fullmatch(d))]

    def clash(b):
        for p, alike, _, tight in l:
            if (not is_note(p) or tight) and spot(f'{o}{b}/{p}', alike) not in (None, f'{o}{b}/{p}'):
                return True
            d = os.path.dirname(p)
            while d:
                if os.path.isfile(f'{o}{b}/{d}'):
                    return True
                d = os.path.dirname(d)
        return False
    if key:
        top = f'{base}/{key}'
    else:
        n = 1
        while clash(at(n)):
            n += 1
        top = at(n)
    os.makedirs(a + '/cache/coming', exist_ok=True)
    n = twice = 0
    new = f'{a}/cache/coming/{os.getpid()}-{time.time_ns()}-one'
    try:
        for p, alike, write, _ in l:
            there = (not is_note(p) and next((f for b in seen if b != top and os.path.isfile(f := f'{o}{b}/{p}') and alike(f)), None)) or found(f'{o}{top}/{p}', alike)
            if there:
                if came is not None and new_(there):
                    came.append(there[len(o):])
                    n += 1
                else:
                    twice += 1
                continue
            write(new)
            to = settle(new, f'{o}{top}/{p}', alike)
            if to:
                n += 1
                if came is not None:
                    came.append(to[len(o):])
            else:
                twice += 1
    finally:
        if os.path.exists(new):
            os.remove(new)
    return top, n, twice


def receive(store, stream, size, name, sub='', paper=False, came=None, who=None):
    """one file from the page -> (its path in originals or None, is it here already). Read in pieces; nothing stays when the line breaks.
    paper: the picture shows a letter or another document. came: a list that gets the path of every new file. who: the account that signed in"""
    a, name, own, no = store.folder, safe(name), own_folder(store, who), secret(store, who)
    where = place(name)
    if paper and where == 'photos':
        where = 'letters'
    is_zip = name.lower().endswith('.zip')
    if not where and not is_zip:
        raise Stop(f'{name}: this kind of file has no place in the archive.')
    room(a, size)
    os.makedirs(a + '/cache/coming', exist_ok=True)
    new = f'{a}/cache/coming/{os.getpid()}-{time.time_ns()}'
    try:
        left = size
        with open(new, 'wb') as f:
            while left and (b := stream.read(min(1 << 18, left))):
                f.write(b)
                left -= len(b)
        if left:
            raise Stop(f'{name} did not come through to its end.')
        if is_zip:
            return export(store, new, came, name, who), False
        d = digest(new)
        r = store.one(f'SELECT path FROM item WHERE {SUM}=? AND missing=0 AND id NOT IN ({SECRET})', d, who)
        if r:
            return r[0], True
        sub = '/'.join(safe(x) for x in re.split(r'[/\\]', sub) if x.strip(' .'))[:200]
        folder = '/'.join(x for x in (where, own, sub or time.strftime('added %Y-%m-%d')) if x) if where != 'tree' else where
        with ONE:
            to = f'{a}/originals/{folder}/{name}'
            same = lambda f: not no(f) and os.path.getsize(f) == size and digest(f) == d
            at = settle(new, to, same)
            if at is None:      # it came twice at the same time
                b, e = os.path.splitext(to)
                n = 1
                while not same(to):
                    n += 1
                    to = f'{b} {n}{e}'
                return to[len(a) + 11:], True
            path = at[len(a) + 11:]
        if came is not None:
            came.append(path)
        return path, False
    finally:
        if os.path.exists(new):
            os.remove(new)


STAMP = re.compile(r'\d{8}T\d{6}Z')


def export(store, path, came=None, name='', who=None):
    """a .zip of Google Takeout, of iCloud, or of plain pictures -> unpacked into originals. Only files of kinds that belong here."""
    a, no = store.folder, secret(store, who)
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        raise Stop('This .zip is damaged. Please load it again.')
    with z:
        l = [i for i in z.infolist() if not i.is_dir() and not stat.S_ISLNK(i.external_attr >> 16)]
        google = any('Takeout/' in i.filename or i.filename.endswith('.supplemental-metadata.json') for i in l)
        want = [i for i in l if os.path.splitext(i.filename)[1].lower() in (*KINDS, *WORDS, '.json', '.csv', '.ged') and '__MACOSX' not in i.filename]
        if not want:
            raise Stop('There are no pictures, films or recordings in this .zip.' + (' It holds more .zip files: unpack it once and drop those.' if any(i.filename.endswith('.zip') for i in l) else ''))
        room(a, sum(i.file_size for i in want))
        base = 'takeout' if google else f"photos/{'iCloud' if any('Photo Details' in i.filename for i in l) else time.strftime('added %Y-%m-%d')}"
        if who:
            base = '/'.join((base.split('/')[0], own_folder(store, who), *base.split('/')[1:]))

        def alike(i):
            return lambda f: not no(f) and os.path.getsize(f) == i.file_size and sum_of(f) == i.CRC

        def write(i):
            def go(to):
                with z.open(i) as f, open(to, 'wb') as h:
                    shutil.copyfileobj(f, h, 1 << 20)
            return go
        l = [('/'.join(safe(x) for x in i.filename.split('/') if x not in ('', '.', '..')), alike(i), write(i), google and i.filename.lower().endswith('.json') and b'"photoTakenTime"' in z.read(i)) for i in want]
        stamp = STAMP.search(name) if google else None      # Google writes it in the name of every part: takeout-20261224T191401Z-1-001.zip
        with ONE:
            base, n, _ = lay(a, base, l, came, stamp and stamp[0], unwritten(store, who))
    return f'{base} ({n} files)'


def folder(store, src, say=print, who=None, came=None):
    """copies what is new from any folder: a scanner, a stick, an unpacked export. -> the folder it went to. who: whose files these are. came: a list that gets the path of every new file"""
    a, no, src = store.folder, secret(store, who), os.path.abspath(os.path.expanduser(src))
    if not os.path.isdir(src):
        raise Stop(f'There is no folder {src}.')
    if os.path.commonpath([os.path.realpath(src), os.path.realpath(a)]) == os.path.realpath(a) or os.path.realpath(a).startswith(os.path.realpath(src) + os.sep):
        raise Stop('This folder is the archive, or the archive lies in it.')
    all_ = list(files(src))
    google = any(p.endswith('.json') and re.search(r'\.s[a-z-]*(\(\d+\))?\.json$|\.(jpg|jpeg|png|heic|mp4)(\(\d+\))?\.json$', p, re.I) for p in all_)
    apple = not google and any('photo details' in p.lower() and p.lower().endswith('.csv') for p in all_)
    name, there = safe(os.path.basename(src)), {r[0] for r in store.all(f'SELECT {SUM} FROM item WHERE missing=0 AND id NOT IN ({SECRET})', who)}
    left, l = 0, {}

    def alike(s):
        return lambda f: not no(f) and filecmp.cmp(f, s, shallow=False)

    def note(s):
        with open(s, 'rb') as f:
            return b'"photoTakenTime"' in f.read()

    def write(s):
        def go(to):
            room(a, os.path.getsize(s))
            shutil.copy2(s, to)
        return go
    n, twice, new_ = 0, 0, unwritten(store, who)
    for p in all_:
        ext = os.path.splitext(p)[1].lower()
        where = 'takeout' if google else place(p) or ('photos' if ext == '.csv' and 'photo details' in p.lower() else HOME['recording'] if ext in WORDS else None)
        if not where or google and ext not in (*KINDS, '.json'):
            left += 1
            continue
        s = f'{src}/{p}'
        if ext in KINDS and not google:
            d = digest(s)
            if d in there:
                twice += 1
                continue
            there.add(d)
        base, to = ('tree', os.path.basename(p)) if where == 'tree' else (f'{where}/{name}', p)
        l.setdefault(base, []).append((to, alike(s), write(s), google and ext == '.json' and note(s)))
    with ONE:
        for base, x in l.items():
            if google or apple and base.startswith('photos/'):
                _, k, t = lay(a, base, x, came, new_=new_)
                n, twice = n + k, twice + t
                continue
            os.makedirs(a + '/cache/coming', exist_ok=True)
            new = f'{a}/cache/coming/{os.getpid()}-{time.time_ns()}-one'
            try:
                for p, same, put, _ in x:
                    to = f'{a}/originals/{base}/{p}'
                    if spot(to, same) is not None:
                        put(new)
                        at = settle(new, to, same)
                        if at:
                            n += 1
                            if came is not None:
                                came.append(at[len(a) + 11:])
                            continue
                    elif came is not None and new_(there_ := found(to, same)):
                        came.append(there_[len(a) + 11:])
                        n += 1
                        continue
                    twice += 1
            finally:
                if os.path.exists(new):
                    os.remove(new)
    say(f'{n} files copied, {twice} were here already, {left} of a kind that has no place here. Nothing in {src} was changed.')
    return name
