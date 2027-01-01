"""What Apple writes beside the pictures of an iCloud export (privacy.apple.com): "Photo Details.csv" with the day on which each was taken."""
import csv, json, os, re
from ..dates import WORD
from .folder import files


def day(t):
    """'Saturday June 3,2023 4:32 PM GMT' -> 2023-06-03"""
    m = re.search(rf'({"|".join(WORD)}) (\d\d?), ?(\d{{4}})', t or '')
    return f'{m[3]}-{WORD.index(m[1]) + 1:02}-{int(m[2]):02}' if m else None


def run(store, originals, say=print):
    lists = [p for p in files(originals, 'photos') if re.match(r'photo details.*\.csv$', os.path.basename(p), re.I)]
    if not lists:
        return
    item, n = {r['path']: r for r in store.all('SELECT * FROM item')}, 0
    with store.change('add what iCloud knows') as ch:
        for p in lists:
            with open(os.path.join(originals, p), encoding='utf-8-sig', newline='', errors='replace') as f:
                for row in csv.DictReader(f):
                    r = item.get(os.path.join(os.path.dirname(p), row.get('imgName') or '?').replace(os.sep, '/'))
                    if not r:
                        continue
                    if str(row.get('hidden')).lower() == 'yes' and r['sees'] == 'family' and not store.one("SELECT 1 FROM ref WHERE system='iCloud hidden' AND key=?", r['id']):
                        ch.set('item', r['id'], sees='held')      # hidden there, so hidden here too, until somebody says otherwise
                        ch.remember('iCloud hidden', r['id'], 'item', r['id'])
                    elif str(row.get('hidden')).lower() == 'yes' and not store.one("SELECT 1 FROM ref WHERE system='iCloud hidden' AND key=?", r['id']):
                        for w in store.all('SELECT * FROM waits WHERE item_id=? AND done=0', r['id']):      # new: the person who added it is asked about it
                            ch.set('waits', w['id'], marks=json.dumps(sorted({*json.loads(w['marks']), 'hidden'})))
                            if not ch.known('iCloud hidden', r['id']):
                                ch.remember('iCloud hidden', r['id'], 'item', r['id'])
                    d = day(row.get('originalCreationDate'))
                    if d and (not r['date'] and r['date_from'] != 'scan' or r['date_from'] == 'file name'):
                        ch.set('item', r['id'], date=d, date_from='iCloud')
                        n += 1
    say(f'iCloud: {n} pictures got their day from Apple\'s list.')
