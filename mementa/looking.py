"""Who is looking, and what that changes: who comes first, by which name, and which pictures, stories and places are near.

It knows no database and no page. It works on what site.collect gives: people with their facts, things, items, stories, places.
    see = view(data, me, kin(data))      the family through the eyes of one person
    only(data, see)                      the same data without the other side: this is what a lock has to hand out
The family stays one. Nothing here changes a fact; it only puts things in order and gives each person a name.
How two people are related, and what one calls the other, comes from relations.py."""
import re
from .relations import Kin

# THE ONE LIST, the nearest first. How near somebody is = their place in it. It decides two things, and nothing else decides them: who comes first, and who is on your side (all but the last line: only() hands out nobody of that one).
# Each line: the steps up to the common forebear and down from there, and the words for a heading. To change the order, move a line
NEAREST = [((0, 0), 'you'), (None, 'your partner'), ((0, 1), 'children'), ((0, 2), 'grandchildren'), ((1, 0), 'parents'), ((1, 1), 'sisters and brothers'), ((2, 0), 'grandparents'),
           ((1, 2), 'nieces, nephews'), ((2, 1), 'aunts, uncles'), ((2, 2), 'cousins'), (None, 'the rest of your side'), (None, 'not on your side')]
AT = {steps: n for n, (steps, _) in enumerate(NEAREST) if steps}
PARTNER, REST, OTHER = 1, len(NEAREST) - 2, len(NEAREST) - 1
CLOSE = AT[1, 1]      # you and everybody up to your sisters and brothers
year = lambda s: int(m[0]) if (m := re.search(r'\d{4}', s or '')) else 9999


def settle(data):
    """two fathers on record, and the family picked one: the other link stays readable, and carries nothing. out: 1"""
    P = data['people']
    sex = lambda i: P.get(i, {}).get('sex')
    for i, p in P.items():
        up = [f for f in p['facts'] if f['kind'] == 'parent']
        if len({f['other'] for f in up}) < 3:
            continue
        for f in up:
            if not f.get('picked') and any(g.get('picked') and sex(g['other']) == sex(f['other']) for g in up):
                f['out'] = 1
                for g in P[f['other']]['facts']:
                    if g['id'] == f['id']:
                        g['out'] = 1
    return data


def ended(P, i, f):
    """a marriage from 1990 to 2003 is over, unless one of the two died in that year: her family is no longer the side of his second wife"""
    m = re.search(r' to .*?(\d{4})', f.get('date') or '')
    return bool(m) and not any(q['kind'] == 'death' and m[1] in (q.get('date') or '') for x in (i, f['other']) for q in P[x]['facts'])


def kin(data, calls=(), told=()):
    """the family of `data` for relations.py. calls: [(who looks, person, word)]"""
    P, parents, partners, sex = data['people'], [], [], {}
    for i, p in P.items():
        parents += [(i, f['other']) for f in p['facts'] if f['kind'] == 'parent' and not f.get('out')]
        partners += [(i, f['other']) for f in p['facts'] if f['kind'] == 'partner' and not ended(P, i, f)]
        if p.get('sex'):
            sex[i] = p['sex']
    first = {i: p.get('short') or p['name'].split()[0] for i, p in P.items()}
    return Kin(parents, partners, sex, told, {(a, b): w for a, b, w in calls}, first, {i: p['name'] for i, p in P.items()})


def born(p):
    f = [f for f in p['facts'] if f['kind'] == 'birth']
    return year(next((x.get('date') for x in f if x.get('picked')), f[0].get('date') if f else ''))


def near(k, me, x):
    """-> (how near: the place in NEAREST, side). side: 'own', the id of the parent on whose side x is, 'partner', or None: not on your side.
    Who married in stands at the place of the one they married; the relatives of your partner, step and half relatives stand at the place that the same relative of your own has."""
    kind, w = k.kind(me, x)
    if kind == 'self':
        return 0, 'own'
    if kind == 'partner':
        return PARTNER, 'own'
    n = AT.get((w.up, w.down if w.up else min(w.down, 2)), REST) if hasattr(w, 'up') else None      # a great-grandchild is as near as a grandchild
    if kind in ('blood', 'married'):
        over = 'own'
        if w.up and not (w.up, w.down) == (1, 1) or w.up == 1 and k.half(me, w.last[-1]):
            over = w.first[1] if len(w.first) > 1 else 'own'
        return n, over
    if kind in ('step-parent', 'step-sibling'):
        return n, w.first[1]
    if kind in ('step-child', 'by partner'):
        return n, 'partner'
    if shared(k, me, x):
        return REST, 'own'
    if k.word(me, x):      # told by somebody, without the people in between; or the family of somebody who married in
        return (OTHER, None) if kind == 'far' else (REST, 'own')
    return OTHER, None


def line_up(P, k, me, n):
    """everybody, the nearest first. n: {id: how near}. At one place: your own, then step-parents, then the relatives of your partner; then by the year of birth, then as the record lists the children of each family. Who married in comes right after the one they married.
    In the rest of your side fewer steps come first, so that nobody of 1700 stands before a great-grandmother."""
    kids = {p: {f['other']: i for i, f in reversed(list(enumerate(q['facts']))) if f['kind'] == 'child'} for p, q in P.items()}
    seat = lambda l, x: l.index(x) if x in l else 99

    def key(x):
        kind, w = k.kind(me, x)
        way = hasattr(w, 'up')
        steps = 0 if n[x] != REST else w.up + w.down if way else 2 if shared(k, me, x) else 99
        by = w.last[-1] if kind == 'married' else x
        path = [seat(k.parents(a), b) for a, b in zip(w.first, w.first[1:])] + [kids.get(a, {}).get(b, 99) for a, b in zip(w.last, w.last[1:])] if way else []
        return n[x], steps, 1 if kind == 'step-parent' else 2 if kind == 'by partner' and w.up else 0, born(P[by]), path, by != x, born(P[x])
    return sorted(P, key=key)


def rings(n):
    """the groups with their headings: [[first place, last place, heading]]. It names only who is there. n: {id: how near}"""
    out = [[0, CLOSE, 'Closest to you'], [AT[2, 0], AT[2, 0], 'Grandparents']]
    some = [NEAREST[i][1] for i in range(AT[2, 0] + 1, REST) if i in n.values()]
    l = ', '.join(some).split(', ')
    out.append([AT[2, 0] + 1, REST - 1, cap(', '.join(l[:-1]) + (',' if len(l) > 2 else '') + ' and ' + l[-1] if len(l) > 1 else l[0]) or ''])
    return out + [[i, i, cap(NEAREST[i][1])] for i in (REST, OTHER)]


def shared(k, me, x):
    """a child that both have, also when they are no couple any more"""
    return next((c for c in k.children(me) if c in k.children(x)), None)


def phrase(k, me, x):
    """how you would say it: your mother, your brother Sam, your cousin Dee, Uncle Max"""
    word, n, (kind, w) = k.word(me, x), near(k, me, x)[0], k.kind(me, x)
    if word == 'self':
        return 'you'
    if not word or "'s " in word or n == OTHER:
        return k.call(me, x)
    word = word.replace('first cousin', 'cousin').replace(' by marriage', '')
    alone = kind in ('blood', 'step-parent') and (w.up, w.down) == (1, 0) or word in ('wife', 'husband', 'partner')
    return f"your {word}{'' if alone else ' ' + (k.first.get(x) or k.full[x])}"


def both(l):
    return l[0] if len(l) < 2 else ', '.join(l[:-1]) + ' and ' + l[-1]


def view(data, me, k):
    """everything that is different for one person. Small enough to send: ids, numbers and short words."""
    P = data['people']
    people = {}
    for x in P:
        n, side = near(k, me, x)
        people[x] = dict(near=n, side=side, call=k.call(me, x), line=k.line(me, x) or (c := shared(k, me, x)) and f"{k.call(me, c)}'s {k.word(c, x)}")
    how = {x: p['near'] for x, p in people.items()}
    order = line_up(P, k, me, how)
    rank = {x: n for n, x in enumerate(order)}
    say = {x: phrase(k, me, x) for x in P}

    def weigh(ids):
        """-> (how much it is yours, how near the nearest is, who of yours is there: the nearest first)"""
        l = sorted({i for i in ids if i in P}, key=rank.get)
        mine = [i for i in l if people[i]['near'] < OTHER]
        return round(sum(2.0 ** -people[i]['near'] for i in mine), 4), people[l[0]]['near'] if l else None, mine

    def there(mine):
        a = [say[i] for i in mine[:3]]
        return both(a), len(mine) > 1 or a == ['you']

    items = {}
    for i, x in data['items'].items():
        who = [(w['id'], w['role']) for w in x.get('who', [])]
        much, n, mine = weigh([w for w, _ in who])
        why = None
        if mine:
            role = next(r for w, r in who if w == mine[0])
            same = [w for w in mine if (w, role) in who]
            t, many = there(same)
            why = f"{t} {'are' if many else 'is'} in it" if role == 'in' else f'{t} wrote it' if role == 'wrote' else f'you hear {t}' if role == 'speaks' else f'it speaks of {t}'
        items[i] = [much, OTHER if n is None else n, cap(why)]      # nobody named: nobody's side, so no reason, and never lost: the page shows it last
    stories = {}
    for s in data['stories']:
        much, n, mine = weigh(s['people'] + [w['id'] for i in s['items'] for w in data['items'][i].get('who', [])])
        about = [i for i in mine if i in s['people']] or mine
        stories[s['id']] = [much, OTHER if n is None else n, cap('about ' + there(about)[0]) if about else None]
    places = {}
    for name in sorted(set(data['places']) | {x['place'] for x in data['items'].values() if x.get('place')} | {f['place'] for p in P.values() for f in p['facts'] if f.get('place')}):
        facts = sorted(((rank[i], i, f['kind']) for i, p in P.items() for f in p['facts'] if f.get('place') == name and f['kind'] not in ('child',)))
        pics = [i for i, x in data['items'].items() if x.get('place') == name]
        much, n, mine = weigh([i for _, i, _ in facts] + [w['id'] for i in pics for w in data['items'][i].get('who', [])])
        why = None
        if mine:
            what = dict(birth='born here', home='lived here', work='worked here', school='went to school here', partner='married here')
            f = [(i, what[t]) for _, i, t in facts if t in what and people[i]['near'] < OTHER]
            if f:
                l = list(dict.fromkeys(say[i] for i, t in f if t == f[0][1]))[:2]
                many = len(l) > 1 or l == ['you']
                why = f"{both(l)} {('were ' if many else 'was ') if f[0][1] == 'born here' else ''}{f[0][1]}"
            else:
                c = sum(any(w['id'] == mine[0] for w in data['items'][i].get('who', [])) for i in pics)
                why = f"{c} picture{'s' * (c > 1)} with {say[mine[0]]}"
        places[name] = [much, OTHER if n is None else n, cap(why)]
    things = {}
    for i, t in data.get('things', {}).items():      # a thing or a pet stands where the nearest person stands who had it; without an owner, where the people in its pictures stand
        had = [f for f in t['facts'] if f.get('person') and f.get('sure') != 'maybe']
        pics = [x for x in data['items'].values() if any(w['id'] == i and w.get('sure') != 'maybe' for w in x.get('things', []))]
        much, n, mine = weigh([f['person'] for f in had] or [w['id'] for x in pics for w in x.get('who', []) if w.get('sure') != 'maybe' and w['role'] == 'in'])
        why = None
        if mine and had:
            has = {f['person']: P[f['person']]['living'] == 'yes' and not re.search(r' to |before', f.get('date') or '') for f in had}
            l = [x for x in mine if has[x] == has[mine[0]]]
            t_, many = there(l)
            why = f"{t_} {'had' if not has[l[0]] else 'have' if many else 'has'} it"
        elif mine:
            why = f'in a picture with {say[mine[0]]}'
        things[i] = [much, OTHER if n is None else n, cap(why)]
    return dict(me=me, order=order, far=OTHER, rings=rings(how), things=things, people={x: [p['near'], p['side'], p['call'], p['line']] for x, p in people.items()}, items=items, stories=stories, places=places,
                asks=[x for x in order if k.asks(me, x)])


def cap(t):
    return t[0].upper() + t[1:] if t else None


def only(data, see):
    """the data without the other side. A list in a page is no lock: whoever keeps the door has to send this and nothing else, and the files of these items and no others.
    A picture with somebody of yours stays; other people in it lose their names. What nobody has named yet stays out: nobody knows whose it is."""
    mine = {i for i, p in see['people'].items() if p[0] < OTHER}
    items = {i: {**x, **({'who': [w for w in x['who'] if w['id'] in mine]} if x.get('who') else {})} for i, x in data['items'].items() if see['items'][i][1] < OTHER}
    things = {i: {**t, 'facts': [f for f in t['facts'] if not f.get('person') or f['person'] in mine], **({'portrait': None} if t.get('portrait') not in items else {})} for i, t in data.get('things', {}).items() if see['things'][i][1] < OTHER}
    for x in items.values():
        x.pop('labels', None)
        if x.get('things'):
            x['things'] = [w for w in x['things'] if w['id'] in things]
        if (x.get('made') or {}).get('from') not in items:
            x.get('made', {}).pop('from', None)
        if x.get('marks'):
            x['marks'] = [m for m in x['marks'] if not m[1] or m[1] in items]
    people = {i: {**p, 'facts': [f for f in p['facts'] if not f.get('other') or f['other'] in mine], **({'portrait': None} if p.get('portrait') not in items else {})} for i, p in data['people'].items() if i in mine}
    stories = [{**s, 'people': [i for i in s['people'] if i in mine], 'items': [i for i in s['items'] if i in items], 'things': [i for i in s.get('things', []) if i in things]} for s in data['stories'] if see['stories'][s['id']][1] < OTHER]
    used = {x.get('place') for x in items.values()} | {f.get('place') for p in (*people.values(), *things.values()) for f in p['facts']}
    out = {**data, 'things': things, 'people': people, 'items': items, 'stories': stories, 'places': {n: v for n, v in data['places'].items() if n in used}}
    for q in ('asked', 'open'):      # open questions are free words: they can name anybody
        out.pop(q, None)
    return out


def likely(data, address, taken=(), sure=False):
    """which one can this visitor be? -> ids, the likeliest first. Only an order: the person says who they are, and the keeper says yes. sure: only those whose name is in the address"""
    words = {w for w in re.split(r'[^a-z]+', (address or '').split('@')[0].lower()) if len(w) > 1}

    def score(i):
        p = data['people'][i]
        names = [w for n in [p['name'], *p.get('also', [])] for w in re.findall(r'[a-z]+', n.lower())]
        hit = sum(3 if w in words else 1 if any(len(w) > 2 and (w in q or len(q) > 3 and q in w) for q in words) else 0 for w in set(names))
        initials = 1 if len(names) > 1 and any(q == names[0][0] + names[-1] for q in words) else 0
        return -(hit + initials * 3), i in taken, abs(born(p) - 1975)      # without a hint: grown-ups before children
    return sorted((i for i, p in data['people'].items() if p.get('living') != 'no' and (not sure or score(i)[0] < 0)), key=score)
