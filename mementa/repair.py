"""A repaired copy of a photo, beside the original and marked. Only for a picture that somebody asked for, never for a whole folder by itself."""
import os
from . import picture, tools
from .imports import folder
from .site import SHOWS
from .store import SUM, Stop

STEPS = {'turn': 'repair', 'straight': 'repair', 'edges': 'repair', 'color': 'repair', 'dust': 'repair', 'sharp': 'repair', 'scratches': 'scratches', 'portraits': 'portraits', 'paint': 'color'}


def source(store, item):
    r = store.one("SELECT * FROM item WHERE (id=? OR path=?) AND kind IN ('photo','letter') AND missing=0 AND id NOT IN (SELECT item_id FROM waits)", item, item)
    if not r:
        raise Stop(f'There is no picture {item}.')
    m = store.one('SELECT from_id FROM made WHERE item_id=?', r['id'])
    if m:      # always from the original, never a copy of a copy
        r = store.one('SELECT * FROM item WHERE id=?', m[0])
    src = f"{store.folder}/originals/{r['path']}"
    if os.path.splitext(src)[1].lower() not in SHOWS or src.lower().endswith(('.gif', '.avif')):
        big = f"{store.folder}/cache/{r['id']}-h.jpg"
        if not os.path.exists(big) and not picture.smaller(src, big, 6000):
            raise Stop('This kind of picture needs ImageMagick, or a Mac, to be opened.')
        src = big
    return r, src


def make(store, item, steps, out):
    """a trial in out. Nothing is in the archive yet."""
    bad = set(steps) - set(STEPS) - {'mask'}
    if bad or not steps:
        raise Stop(f'The steps are: {", ".join(STEPS)}.')
    for s in steps:
        if s in STEPS and steps[s]:
            tools.need(STEPS[s])
    r, src = source(store, item)
    runs = next((STEPS[s] for s in ('portraits', 'paint', 'scratches') if steps.get(s)), 'repair')
    done = tools.helper(runs, 'repair.py', dict(src=src, out=out, steps=steps))[-1]
    if not done['did']:
        raise Stop('The program found nothing to repair in this picture. No copy was made.')
    return r, done


def keep(store, r, made, done, by):
    """the copy goes into originals/repaired, beside nothing else, and says what it is"""
    if not by:
        raise Stop('Say who asked for it: --by "Name"')
    base, _ = os.path.splitext(r['path'])
    n, path = 1, None
    while not path or os.path.exists(f'{store.folder}/originals/{path}'):
        path = f"repaired/{base} (repaired{' ' + str(n) if n > 1 else ''}).jpg"
        n += 1
    full = f'{store.folder}/originals/{path}'
    os.makedirs(os.path.dirname(full), exist_ok=True)
    os.replace(made, full)
    how = ', '.join(done['did'])
    with store.change(f'a repaired copy of {r["path"]}, asked for by {by}') as ch:
        sha = folder.digest(full)
        if store.one(f'SELECT 1 FROM item WHERE {SUM}=?', sha):
            os.remove(full)
            raise Stop('This copy is there already.')
        i = ch.add('item', kind='photo', path=path, sha256=sha, bytes=os.path.getsize(full), title=r['title'], date=r['date'], date_from=r['date_from'], place=r['place'], place_from=r['place_from'], credit=r['credit'], link=r['link'],
                   sees='held' if r['sees'] == 'held' else 'family')
        ch.add('made', item_id=i, from_id=r['id'], how=how[0].upper() + how[1:] + '.', faces=int(bool(done['faces'])), color=done['color'], said_by=by)
    return i


def run(store, item, steps, by):
    if not by:
        raise Stop('No repair without asking. Say who asked for it: --by "Name"')
    os.makedirs(store.folder + '/cache', exist_ok=True)
    out = f'{store.folder}/cache/trial-{os.getpid()}.jpg'
    r, done = make(store, item, steps, out)
    return keep(store, r, out, done, by), done
