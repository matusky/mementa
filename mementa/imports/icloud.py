"""What Apple writes beside the pictures of an iCloud export (privacy.apple.com): "Photo Details.csv" with the day on which each was taken."""
import csv, os, re, unicodedata
from ..dates import WORD
from .folder import files


def day(t):
    """'Saturday June 3,2023 4:32 PM GMT' -> 2023-06-03"""
    m = re.search(rf'({"|".join(WORD)}) (\d\d?), ?(\d{{4}})', t or '')
    return f'{m[3]}-{WORD.index(m[1]) + 1:02}-{int(m[2]):02}' if m else None


def by_name(item):
    """-> f(path of a list, a name in it) -> every picture that the line can mean. Parts of one export can lie in several folders, and a name can have been changed here ("a 2.jpg", "a_b.jpg").
    So it takes all of this name in its own folder and in what came as a .zip, and when there is none, all of this name: better one hidden too many"""
    def key(n):
        return unicodedata.normalize('NFC', re.sub(r'[\x00-\x1f\x7f<>:"|?*\\/]', '_', unicodedata.normalize('NFC', n)).strip(' .')[-150:]).casefold()
    top = lambda p: re.sub(r' \d+$', '', p.split('/')[1]) if p.count('/') > 1 else ''
    names = {}
    for p, r in item.items():
        if p.startswith(('photos/', 'films/')):      # a film of an unpacked export lies in films/
            b, e = os.path.splitext(os.path.basename(p))
            for k in {key(b + e), key(re.sub(r' \d+$', '', b) + e)}:
                names.setdefault(k, []).append((top(p), r))

    def f(p, name):
        l = names.get(key(name), [])
        return [r for t, r in l if t == top(p) or t == 'iCloud' or t.startswith('added ')] or [r for _, r in l]
    return f


def run(store, originals, say=print):
    lists = [p for p in files(originals, 'photos') if re.match(r'photo details.*\.csv$', os.path.basename(p), re.I)]
    if not lists:
        return
    item, n = {r['path']: r for r in store.all('SELECT * FROM item')}, 0
    named = by_name(item)
    with store.change('add what iCloud knows') as ch:
        for p in lists:
            with open(os.path.join(originals, p), encoding='utf-8-sig', newline='', errors='replace') as f:
                for row in csv.DictReader(f):
                    if str(row.get('hidden')).lower() == 'yes':
                        for r in named(p, row.get('imgName') or '?'):
                            if r['sees'] == 'family' and not store.one("SELECT 1 FROM ref WHERE system='iCloud hidden' AND key=?", r['id']):
                                ch.set('item', r['id'], sees='held')      # hidden there, so hidden here too, until somebody says otherwise
                                ch.remember('iCloud hidden', r['id'], 'item', r['id'])
                    r = item.get(os.path.join(os.path.dirname(p), row.get('imgName') or '?').replace(os.sep, '/'))
                    if not r:
                        continue
                    d = day(row.get('originalCreationDate'))
                    if d and (not r['date'] and r['date_from'] != 'scan' or r['date_from'] == 'file name'):
                        ch.set('item', r['id'], date=d, date_from='iCloud')
                        n += 1
    say(f'iCloud: {n} pictures got their day from Apple\'s list.')
