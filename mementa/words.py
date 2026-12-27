"""The words of recordings and films, of typed letters, and the date in the corner of a film. By programs on this computer, so each is marked with its program
until a person has checked it. This prints counts, never the words: an AI that is not allowed to read does not get them this way."""
import datetime, json, os, re, shutil, subprocess, tempfile
from . import picture, propose, tools
from .store import Stop


def _put(store, item, words, by):
    with store.change(f'words written down by {by}') as ch:
        for r in store.all('SELECT id FROM passage WHERE item_id=?', item):
            ch.take_out('passage', r[0])
        for n, (t, s) in enumerate(words):
            ch.add('passage', item_id=item, n=n, t0=t, text=s, by=by)


def _checked(store, item):
    r = store.one('SELECT by, checked FROM passage WHERE item_id=? LIMIT 1', item)
    return bool(r) and (r['checked'] or r['by'] == 'the file')


def wanted(store, what, kinds, again=False):
    """the items that are meant by an id, a path, a folder, or "all" that have no words yet"""
    rows = store.all(f"SELECT * FROM item WHERE missing=0 AND sees<>'held' AND id NOT IN (SELECT item_id FROM made) AND kind IN ({','.join('?' * len(kinds))}) ORDER BY path", *kinds)
    if what != 'all':
        rows = [r for r in rows if what in (r['id'], r['path']) or r['path'].startswith(what.strip('/') + '/')]
        if not rows:
            raise Stop(f'There is nothing of this kind at {what}.')
    left = [r for r in rows if not _checked(store, r['id']) and (again or not store.one('SELECT 1 FROM passage WHERE item_id=?', r['id']))]
    return left


def hear(store, what, language=None, say=print):
    """speech -> lines with their seconds"""
    tools.need('speech')
    rows = wanted(store, what, ('recording', 'film'))
    n = [0, 0]

    def line(l):
        if 'error' in l:
            say(f"{l['id']} could not be read: {l['error']}")
            return
        if l['words']:
            _put(store, l['id'], l['words'], 'Whisper')
            n[0] += 1
            n[1] += len(l['words'])
        if l.get('seconds') and store.one('SELECT seconds FROM item WHERE id=?', l['id'])[0] is None:
            with store.change('the length of a recording') as ch:
                ch.set('item', l['id'], seconds=l['seconds'])
    if rows:
        tools.helper('speech', 'speech.py', dict(language=language, files=[dict(id=r['id'], path=f"{store.folder}/originals/{r['path']}") for r in rows]), line)
    say(f'{n[0]} of {len(rows)} have words now, {n[1]} lines. A program heard them: names above all are often wrong until a person has listened.')
    return n[0]


def reader(paths, dates=False):
    """-> {path: [(line, how sure)]}"""
    tools.need('reading')
    v = (tools.note('reading') or {}).get('vision')
    out = {}
    if v and os.path.exists(v):
        r = subprocess.run([v] + ['--dates'] * dates, input='\n'.join(paths) + '\n', capture_output=True, text=True, encoding='utf-8')
        for l in r.stdout.splitlines():
            j = json.loads(l)
            out[j['path']] = [tuple(x) for x in j['lines']]
        return out, "Apple's reader"
    for p in paths:
        r = subprocess.run(['tesseract', p, '-', '--psm', '11' if dates else '3', 'tsv'], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env={**os.environ, 'OMP_THREAD_LIMIT': '4'})
        lines = {}
        for l in r.stdout.splitlines()[1:]:
            c = l.split('\t')
            if len(c) == 12 and c[11].strip():
                lines.setdefault(tuple(map(int, c[1:5])), []).append((c[11].strip(), max(0, float(c[10])) / 100))
        out[p] = [(' '.join(w for w, _ in x), round(sum(s for _, s in x) / len(x), 2)) for x in lines.values()]
    return out, 'Tesseract'


def read(store, what, say=print):
    """typed letters and printed captions -> words"""
    tools.need('reading')
    rows = [r for r in wanted(store, what, ('letter', 'photo')) if not r['path'].lower().endswith(('.txt', '.md', '.pdf', '.docx'))]
    n = weak = 0
    for k in range(0, len(rows), 40):
        there = {f"{store.folder}/originals/{r['path']}": r for r in rows[k:k + 40]}
        got, by = reader(list(there))
        for p, lines in got.items():
            good = [(t, s) for t, s in lines if s >= .4 and re.search(r'\w\w', t)]
            if not good or there[p]['kind'] == 'photo' and sum(len(t) for t, _ in good) < 6:
                continue
            sure = sum(s * len(t) for t, s in good) / sum(len(t) for t, _ in good)
            if sure < .6:      # handwriting, or a pattern that is no writing
                weak += 1
                continue
            _put(store, there[p]['id'], [(None, t) for t, _ in good], by)
            n += 1
    say(f'{n} of {len(rows)} pictures have words now.' + (f' {weak} were left out: probably handwriting. See docs/READING.md.' if weak else ''))
    return n


# ---- the date in the corner of a film ----
MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}


def stamps(text):
    """every day that the words of one picture could mean -> {'mdy': date, 'dmy': date}, or {} """
    s = re.sub(r'(?<=[\d. ])[OQ](?=[\d. ])', '0', text.upper())
    s = re.sub(r'(?<=[\d. ])[IL|](?=[\d. ])', '1', s)

    def day(y, m, d):
        y = int(y)
        y = y if y > 1900 else 1900 + y if y >= 70 else 2000 + y
        try:
            return datetime.date(y, int(m), int(d)) if 1950 <= y <= datetime.date.today().year else None
        except ValueError:
            return None
    m = re.search(r"([A-Z]{3})[A-Z]*[ .,]*(\d{1,2})[ .,']+(\d{4}|\d{2})(?!\d)", s)
    if m and m[1] in MON:
        d = day(m[3], MON[m[1]], m[2])
        return dict(mdy=d, dmy=d) if d else {}
    m = re.search(r"(?<!\d)(\d{1,2})[ .,]*([A-Z]{3})[A-Z]*[ .,']+(\d{4}|\d{2})(?!\d)", s)
    if m and m[2] in MON:
        d = day(m[3], MON[m[2]], m[1])
        return dict(mdy=d, dmy=d) if d else {}
    m = re.search(r"(?<![\d:])(\d{1,2})\s*[.,\-/ ]\s*(\d{1,2})\s*[.,\-/' ]\s*(\d{4}|\d{2})(?![\d:])", s)
    if m:
        return {k: d for k, d in (('mdy', day(m[3], m[1], m[2])), ('dmy', day(m[3], m[2], m[1]))) if d}
    return {}


def agree(seen, near=60):
    """[(second, stamps)] -> (the days that two pictures close together show, in their order; is the order of day and month sure)"""
    both = [s for _, s in seen if s]
    alike = all(s.get('mdy') == s.get('dmy') for s in both)
    only = {k for s in both if len(s) == 1 for k in s}
    order = 'mdy' if alike or only == {'mdy'} else 'dmy' if only == {'dmy'} else None
    k = order or 'mdy'
    days = [(t, s[k]) for t, s in seen if s.get(k)]
    out = []
    for i, (t, d) in enumerate(days):
        if any(d == e and i != q and abs(t - u) <= near for q, (u, e) in enumerate(days)) and d not in [x for _, x in out]:
            out.append((t, d))
    return out, order is not None


def dates(store, what, by='the film', step=4, say=print):
    """a date in the picture becomes a proposal. A person says whether the clock of the camera was right."""
    tools.need('reading')
    if not tools.program('ffmpeg'):
        raise Stop('This needs the tool "film": mementa.py tools get film --by "Name"')
    rows = [r for r in store.all("SELECT * FROM item WHERE kind='film' AND missing=0 AND sees<>'held' ORDER BY path") if what == 'all' and not str(r['date_from']).startswith('told') or what in (r['id'], r['path'])]
    n = 0
    for r in rows:
        with tempfile.TemporaryDirectory() as t:
            subprocess.run([tools.program('ffmpeg'), '-v', 'error', '-threads', '4', '-i', f"{store.folder}/originals/{r['path']}", '-an', '-vf', f'fps=1/{step},scale=960:-2', '-q:v', '3', t + '/%06d.jpg'], stdin=subprocess.DEVNULL, capture_output=True)
            files = [f'{t}/{x}' for x in sorted(os.listdir(t))]
            got, _ = reader(files, True) if files else ({}, '')
        seen = [((int(os.path.basename(p)[:6]) - 1) * step, stamps(' '.join(x for x, _ in got.get(p, [])))) for p in files]
        days, sure = agree(seen)
        if not days:
            continue
        first, last = min(d for _, d in days), max(d for _, d in days)
        if first.year != last.year:
            date = f'{first.year} to {last.year}'
        elif not sure or first != last:
            date = str(first.year) if not sure or first.month != last.month else f'{first:%Y-%m}'
        else:
            date = str(first)
        propose.add(store, dict(said_by=by, source='The date in the corner of the film', item=r['id'], proposals=[dict(t0=days[0][0], quote=f'The corner of the film shows {first}' + (f' to {last}' if last != first else '') + ('' if sure else ' (or day and month the other way round)') + '. Clocks of old cameras were often wrong.',
                                                                                                        records=[dict(do='item', item=r['id'], date=date)])]), look=False)
        n += 1
    say(f'{n} of {len(rows)} films show a date. Each waits for a person: mementa.py serve, and there "Is this right?".')
    return n
