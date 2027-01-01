"""Programs that look at new photos before the person does, on this computer only, and put a mark on some. Each needs a yes of its own: mementa.py allow papers yes, mementa.py allow sexual yes (docs/NEW.md).
A mark is a hint. It opens nothing, and a photo without a mark is no safer for it: the person still looks at all of them."""
import json, os, re, subprocess, threading
from . import picture, tools
from .site import SHOWS
from .store import Stop

CHECKS = ('papers', 'sexual')
SCENES = {'hospital', 'bathroom', 'bathroom_faucet', 'bathroom_room', 'bath', 'bathtub', 'shower'}      # words of Apple's Vision
turn = threading.Lock()


def allowed(store, what):
    r = store.one("SELECT value FROM setting WHERE id=?", 'may see ' + what)
    return bool(r) and r[0] == 'yes'


def wanted(store):
    """the programs that have a yes"""
    return {k for k in CHECKS if allowed(store, k)}


ready = tools.ready


def scenes():
    return bool((tools.note('papers') or {}).get('vision'))


def find(store, say=print):
    """looks at every new file that a program with a yes has not seen. What it cannot read gets the mark "unread"."""
    with turn:
        need = {k for k in wanted(store) if ready(k)}
        l = [r for r in store.all("SELECT DISTINCT i.*, w.looked FROM item i JOIN waits w ON w.item_id=i.id WHERE w.done=0 AND i.missing=0 ORDER BY w.at, i.path") if need - set(r['looked'].split())]
        if not need or not l:
            return 0
        say(f'Looking at {len(l)} new files ...')
        for k in range(0, len(l), 40):      # in small parts: what is done is done
            look(store, l[k:k + 40], need)
            say(f'{min(len(l), k + 40)} of {len(l)}')
        return len(l)


def look(store, l, need):
    jobs, got = [], {}
    for r in l:
        f = f"{store.folder}/originals/{r['path']}"
        if r['kind'] == 'photo' and (os.path.splitext(f)[1].lower() not in SHOWS or f.lower().endswith(('.gif', '.avif'))):
            big = f"{store.folder}/cache/{r['id']}-b.jpg"
            f = big if os.path.exists(big) or picture.smaller(f, big, 2000) else None
        got[r['id']] = {'unread'}      # until every program that should look at it has done so
        if f:
            jobs.append(dict(id=r['id'], path=f, film=r['kind'] == 'film'))
    if jobs:
        said = {o['id']: o for o in tools.helper(next(iter(sorted(need))), 'marks.py', dict(items=jobs, checks=sorted(need))) if 'id' in o}
        seen = vision(jobs) if 'papers' in need and scenes() else {j['id']: [] for j in jobs}
        for j in jobs:
            o, s = said.get(j['id']), seen.get(j['id'])
            if o and 'marks' in o and s is not None:
                got[j['id']] = {*o['marks'], *s}
    with store.change('programs on this computer looked at new files') as ch:
        now = wanted(store)      # a yes that was taken back while they were at work
        for i, m in got.items():
            for w in store.all('SELECT * FROM waits WHERE item_id=? AND done=0', i):
                if need <= now:
                    ch.set('waits', w['id'], looked=' '.join(sorted({*w['looked'].split(), *need})), marks=json.dumps(sorted({*json.loads(w['marks']), *m})))


def vision(jobs):
    """Apple's Vision, on a Mac: a hospital, a bathroom. -> {id: marks}. A file that it could not read is not in it"""
    good = [j for j in jobs if not re.search(r'[\t\n\r]', j['path'])]
    p = subprocess.run([tools.note('papers')['vision'], '-'], input=''.join(f"{j['id']}\t{'film' if j['film'] else 'photo'}\t{j['path']}\n" for j in good), capture_output=True, text=True, encoding='utf-8')
    out = {}
    for l in p.stdout.splitlines():
        o = json.loads(l)
        if 'error' not in o:
            w = set(o['seen']) if 'seen' in o else {k for k, v in o['words'].items() if v > .5}
            out[o['id']] = ['care'] if w & SCENES else []
    return out


def stop(ch, what):
    """the yes for one program is taken back: what it marked goes, also out of the history. A photo that it marked and nobody decided about stays private"""
    words = dict(papers=('paper', 'care'), sexual=('sexual',))[what]

    def clean(r):
        m, l = [x for x in json.loads(r['marks']) if x not in words], r['looked'].split()
        rest = [x for x in l if x != what]
        return dict(r, marks=json.dumps([x for x in m if x != 'unread' or rest]), looked=' '.join(rest))
    for r in ch.db.execute('SELECT * FROM waits').fetchall():
        r = dict(r)
        new = clean(r)
        if new['marks'] != r['marks'] and not r['choice']:
            new['choice'] = 'private'
        ch.set('waits', r['id'], **{k: new[k] for k in ('marks', 'looked', 'choice')})
    return lambda t, i, x: clean(x) if t == 'waits' else x
