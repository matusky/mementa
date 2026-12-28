"""originals/tree/*.ged -> people, facts with their sources, parents and partners. Reads GEDCOM 5.5, 5.5.1 and 7.

A file may be added again after it has grown. Nothing that a person said is written over: a new date in the file becomes a second fact beside the first."""
import os, re
from ..dates import tidy, year, THIS_YEAR
from ..store import Stop
from .folder import files

FACT = {'BIRT': 'birth', 'DEAT': 'death', 'BURI': 'burial', 'IMMI': 'arrived', 'EMIG': 'left', 'NATU': 'citizen', 'CENS': 'census', 'RESI': 'home', 'OCCU': 'work', 'EDUC': 'school', 'GRAD': 'graduated', 'BAPM': 'baptism', 'CHR': 'baptism', 'EVEN': 'event', 'NOTE': 'note'}


def records(path):
    with open(path, 'rb') as f:
        b = f.read()
    if b[:2] in (b'\xff\xfe', b'\xfe\xff'):
        t = b.decode('utf-16')
    else:
        try:
            t = b.decode('utf-8-sig')
        except UnicodeDecodeError:
            t = b.decode('cp1252', 'replace')
    v7 = bool(re.search(r'^\s*2 VERS 7', t, re.M))
    root = dict(tag='', val='', sub=[], x=None)
    stack = [root]
    for line in re.split(r'\r\n|\r|\n', t):
        m = re.match(r'\s*(\d+) (?:(@[^@\s]+@) )?([A-Za-z0-9_]+)(?: (.*))?$', line)
        if not m:      # some programs break a long note over lines without a number
            if line.strip() and len(stack) > 1:
                stack[-1]['val'] += '\n' + line
            continue
        n, val = int(m[1]), m[4] or ''
        val = (val[1:] if val.startswith('@@') else val) if v7 else val.replace('@@', '@')
        n = min(n, len(stack) - 1)
        del stack[n + 1:]
        if m[3] in ('CONT', 'CONC'):
            stack[-1]['val'] += ('\n' if m[3] == 'CONT' else '') + val
            continue
        r = dict(tag=m[3], val=val, sub=[], x=m[2])
        stack[-1]['sub'].append(r)
        stack.append(r)
    if not any(r['tag'] == 'HEAD' for r in root['sub']):
        raise Stop(f'{os.path.basename(path)} is not a GEDCOM file: it has no HEAD line.')
    return root['sub']


def get(r, tag):
    return next((x['val'] for x in r['sub'] if x['tag'] == tag), '') if r else ''


def name_of(v):
    m = re.match(r'([^/]*)(?:/([^/]*)/)?(.*)', ' '.join(v.split()))
    return ' '.join(' '.join(x for x in m.groups() if x).split())


def run(store, originals, say=print):
    for p in files(originals, 'tree'):
        if p.lower().endswith('.ged'):
            one_file(store, os.path.join(originals, p), os.path.basename(p), say)


def one_file(store, path, name, say):
    recs = records(path)
    book = {r['x']: ' '.join(get(r, 'TITL').split()) or 'A source without a title' for r in recs if r['tag'] == 'SOUR' and r['x']}
    pages = {' '.join(get(r, 'TITL').split()): m[0] for r in recs if r['tag'] == 'SOUR' and r['x'] for m in [re.search(r'https?://\S+', ' '.join(x['val'] for x in r['sub']))] if m}
    notes = {r['x']: r['val'] for r in recs if r['tag'] in ('NOTE', 'SNOTE') and r['x']}
    people = [r for r in recs if r['tag'] == 'INDI' and r['x']]
    by = f'the tree file {name}'
    new = 0
    with store.change(f'add the tree {name}') as ch:
        source = lambda title: ch.known(name, 'source ' + title) or ch.remember(name, 'source ' + title, 'source', ch.add('source', title=title, link=pages.get(title), kind='tree' if title == by else 'record'))
        # the numbers of a tree file can change when it is saved again. Then nothing may be joined by number.
        old = [(ch.row('person', ch.known(name, 'person ' + r['x'])), r) for r in people if ch.known(name, 'person ' + r['x'])]
        said = lambda q: {q['name']} | {x['name'] for x in store.all('SELECT name FROM other_name WHERE person_id=?', q['id'])}
        strange = sum(not ({w for n in said(q) for w in n.lower().split()} & set(name_of(get(r, 'NAME')).lower().split())) for q, r in old if get(r, 'NAME'))
        if strange > max(1, len(old) // 20):
            raise Stop(f'{name} has the numbers of an older file, but {strange} of them now stand for other people. Save it under a new file name, or ask the person which file is right.')

        def fact(key, who, kind, r=None, text=None, other=None):
            nonlocal new
            d, pl = tidy(get(r, 'DATE')), ' '.join(get(r, 'PLAC').split()) if r else ''
            cited = [book.get(c['val'], ' '.join(c['val'].split())[:200]) for c in r['sub'] if c['tag'] == 'SOUR' and c['val']] if r else []
            k = f'fact {key} {kind} {d}|{pl}|{text or ""}|{other or ""}'
            if ch.known(name, k):
                return
            new += 1
            t = '; '.join([text] * bool(text) + (['also in: ' + ', '.join(cited[1:])] if cited[1:] else []))
            ch.remember(name, k, 'fact', ch.add('fact', person_id=who, other_id=other, kind=kind, date=d or None, place=pl or None, text=t or None, sure='record' if cited else 'told', source_id=source(cited[0] if cited else by), said_by=by))

        ids, born = {}, {}
        for r in people:
            names = [n for n in (name_of(x['val']) for x in r['sub'] if x['tag'] == 'NAME') if n] or ['Name not known']
            dead = any(x['tag'] in ('DEAT', 'BURI') for x in r['sub'])
            ys = [year(tidy(get(x, 'DATE'))) for x in r['sub'] if x['tag'] in ('BIRT', 'BAPM', 'CHR')]
            born[r['x']] = next((y for y in ys if y), None)
            i = ch.known(name, 'person ' + r['x'])
            if not i:
                i = ch.remember(name, 'person ' + r['x'], 'person', ch.add('person', name=names[0], said_by=by, living='no' if dead or born[r['x']] and THIS_YEAR - born[r['x']] > 110 else 'unknown'))
                for n in names[1:]:
                    ch.add('other_name', person_id=i, name=n, said_by=by)
                new += 1
            elif dead and ch.row('person', i)['living'] == 'unknown':
                ch.set('person', i, living='no')
            ids[r['x']] = i
            if get(r, 'SEX') in ('M', 'F') and not ch.row('sex', i):      # for the words "aunt" and "uncle"
                ch.add('sex', id=i, value=get(r, 'SEX'), said_by=by)
            for x in r['sub']:
                if x['tag'] in FACT:
                    v = notes.get(x['val'], x['val'])
                    t = ' '.join(' '.join(y for y in (get(x, 'TYPE'), '' if v == 'Y' else v, notes.get(get(x, 'NOTE'), get(x, 'NOTE'))) if y).split())
                    if t or get(x, 'DATE') or get(x, 'PLAC'):
                        fact(r['x'], i, FACT[x['tag']], x, t)
        for r in recs:
            if r['tag'] != 'FAM':
                continue
            says = {'sub': [x for x in r['sub'] if x['tag'] == 'SOUR']}      # what the record of this family is taken from
            two = [ids[x['val']] for x in r['sub'] if x['tag'] in ('HUSB', 'WIFE') and x['val'] in ids]
            if len(two) == 2:
                fact(r['x'], two[0], 'partner', next((x for x in r['sub'] if x['tag'] == 'MARR'), None), other=two[1])
            for c in r['sub']:
                if c['tag'] == 'CHIL' and c['val'] in ids:
                    for q in two:
                        fact(r['x'] + ' ' + c['val'], ids[c['val']], 'parent', says, other=q)
    say(f'Tree {name}: {len(people)} people, {new} new people and facts.')
