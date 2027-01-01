"""Bringing things in: from a folder, from a scanner, from a downloaded export, from the page "Add photos". Always copies; what is here already is left out."""
import os, re, shutil, stat, time, zipfile
from .imports.folder import KINDS, WORDS, digest, files
from .store import Stop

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


def free_name(folder, name):
    b, e = os.path.splitext(name)
    n = 1
    while os.path.exists(f'{folder}/{name}'):
        n += 1
        name = f'{b} {n}{e}'
    return name


def receive(store, stream, size, name, sub='', paper=False, came=None):
    """one file from the page -> (its path in originals or None, is it here already). Read in pieces; nothing stays when the line breaks.
    paper: the picture shows a letter or another document. came: a list that gets the path of every new file"""
    a, name = store.folder, safe(name)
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
            return export(store, new, came), False
        r = store.one('SELECT path FROM item WHERE sha256=? AND missing=0', digest(new))
        if r:
            return r[0], True
        sub = '/'.join(safe(x) for x in re.split(r'[/\\]', sub) if x.strip(' .'))[:200]
        folder = '/'.join(x for x in (where, sub or time.strftime('added %Y-%m-%d')) if x) if where != 'tree' else where
        os.makedirs(f'{a}/originals/{folder}', exist_ok=True)
        path = f"{folder}/{free_name(f'{a}/originals/{folder}', name)}"
        os.replace(new, f'{a}/originals/{path}')
        if came is not None:
            came.append(path)
        return path, False
    finally:
        if os.path.exists(new):
            os.remove(new)


def as_new(name, sub=''):
    """the path that a new file of this name would get, for an answer about one that is not kept again"""
    sub = '/'.join(safe(x) for x in re.split(r'[/\\]', sub) if x.strip(' .'))[:200]
    return f"{place(safe(name))}/{sub or time.strftime('added %Y-%m-%d')}/{safe(name)}"


def export(store, path, came=None):
    """a .zip of Google Takeout, of iCloud, or of plain pictures -> unpacked into originals. Only files of kinds that belong here."""
    a = store.folder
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
        n = 0
        for i in want:
            parts = [safe(p) for p in i.filename.split('/') if p not in ('', '.', '..')]
            to = f"{a}/originals/{base}/{'/'.join(parts)}"
            if os.path.exists(to) and os.path.getsize(to) == i.file_size:
                continue
            os.makedirs(os.path.dirname(to), exist_ok=True)
            with z.open(i) as f, open(to, 'wb') as h:
                shutil.copyfileobj(f, h, 1 << 20)
            n += 1
            if came is not None:
                came.append(f"{base}/{'/'.join(parts)}")
    return f'{base} ({n} files)'


def folder(store, src, say=print):
    """copies what is new from any folder: a scanner, a stick, an unpacked export. -> the folder it went to"""
    a, src = store.folder, os.path.abspath(os.path.expanduser(src))
    if not os.path.isdir(src):
        raise Stop(f'There is no folder {src}.')
    if os.path.commonpath([os.path.realpath(src), os.path.realpath(a)]) == os.path.realpath(a) or os.path.realpath(a).startswith(os.path.realpath(src) + os.sep):
        raise Stop('This folder is the archive, or the archive lies in it.')
    all_ = list(files(src))
    google = any(p.endswith('.json') and re.search(r'\.s[a-z-]*(\(\d+\))?\.json$|\.(jpg|jpeg|png|heic|mp4)(\(\d+\))?\.json$', p, re.I) for p in all_)
    name, there = safe(os.path.basename(src)), {r[0] for r in store.all('SELECT sha256 FROM item WHERE missing=0')}
    n = twice = left = 0
    for p in all_:
        ext = os.path.splitext(p)[1].lower()
        where = 'takeout' if google else place(p) or ('photos' if ext == '.csv' and 'photo details' in p.lower() else HOME['recording'] if ext in WORDS else None)
        if not where or google and ext not in (*KINDS, '.json'):
            left += 1
            continue
        s = f'{src}/{p}'
        if ext in KINDS and not google and (d := digest(s)) in there:
            twice += 1
            continue
        to = f'{a}/originals/{where}/{name}/{p}' if where != 'tree' else f'{a}/originals/tree/{os.path.basename(p)}'
        if os.path.exists(to):
            if os.path.getsize(to) == os.path.getsize(s):
                twice += 1
                continue
            to = f'{os.path.dirname(to)}/{free_name(os.path.dirname(to), os.path.basename(to))}'
        room(a, os.path.getsize(s))
        os.makedirs(os.path.dirname(to), exist_ok=True)
        shutil.copy2(s, to)
        if ext in KINDS and not google:
            there.add(d)
        n += 1
    say(f'{n} files copied, {twice} were here already, {left} of a kind that has no place here. Nothing in {src} was changed.')
    return name
