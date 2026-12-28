"""The page "Who is this?": every group of faces without a name, the likeliest people first with the reason, everybody else, somebody new, and a page of all people with their names.
It sets no name by itself. guess.py sorts, a person decides, and what they say goes through write.py like everything else. live.py gives it the store."""
import collections, re
from . import faces, looking, site, write
from .guess import Guess
from .relations import PARTNER, WORDS
from .store import Stop

MAY = ('state', 'answer', 'new', 'back', 'name', 'tie', 'say')
MANY = 200      # questions at once
looking_name = lambda t: t.partition(',')[0].strip().casefold()      # "Milton Wright, Lorin's son" is a Milton Wright too
short = lambda t, n=80: re.sub(r'\s+', ' ', str(t or '')).strip()[:n]


def spans(data, k):
    """{person: (first, last) possible year of birth}: from the record, else from parents, children and partner. Nobody is given a birth date by this"""
    P = data['people']
    B = {i: (y, y) for i, p in P.items() for y in (looking.born(p),) if y < 9999}
    Z = dict(B)
    for _ in range(12):
        for i in P:
            if i in B:
                continue
            lo, hi = Z.get(i, (0, 9999))
            for l, a, b in ((k.parents(i), 15, 55), (k.children(i), -55, -15), (k.partners(i), -25, 25)):
                for p in l:
                    q = Z.get(p, (0, 9999))
                    lo, hi = max(lo, q[0] + a), min(hi, q[1] + b)
            if lo <= hi:
                Z[i] = (lo, hi)
    return {i: Z.get(i, (0, 9999)) for i in P}


def alive(p, born, y):
    """could this person be in a picture of that year? Only what is sure speaks against it"""
    if not y:
        return True
    died = [looking.year(f.get('date')) for f in p['facts'] if f['kind'] == 'death']
    return born[0] <= y <= max([d for d in died if d < 9999], default=9999) and (p.get('living') != 'no' or y - born[1] <= 110)


def tree_order(k, me, people):
    """my own house, then out from it: sisters and brothers, parents, their sisters and brothers with their children, grandparents"""
    out = {}

    def put(*l):
        for i in l:
            if i in people:
                out.setdefault(i)

    def house(i):
        put(i, *k.partners(i), *k.children(i))
    if me:
        house(me)
        for x in k.siblings(me):
            house(x)
        gen = k.parents(me)
        while gen:
            for g in gen:
                put(g, *k.partners(g))
                for c in k.siblings(g):
                    house(c)
                    for z in k.children(c):
                        house(z)
            gen = [q for g in gen for q in k.parents(g) if q not in out]
    put(*people)
    return list(out)


class Who:
    """work: live.Work, for the store, the pictures and the pages"""
    def __init__(self, work):
        self.work, self.said, self.added = work, {}, {}      # what was said since Mementa was started: {group: (answer, person, change, the question as it was)}, {new person: change}

    # ---- what is known now ----
    def look(self, s, o):
        """the family of this archive, through the eyes of the one who looks"""
        d = self.d = looking.settle(site.collect(s.db, 'family')[0])
        self.k = site.eyes(s.db, d)[0]
        me = str(o.get('me') or '')
        self.me = me if me in d['people'] else None
        self.by = d['people'][me]['name'] if self.me else short(me[5:]) if me.startswith('name:') else None
        self.born = spans(d, self.k)

    def crop(self, item, box):
        """a face as [file, left, top, width, height] of the picture; the whole picture when nobody knows where in it"""
        x = self.work.data.get('items', {}).get(item) or {}
        f = x.get('l') or x.get('m') or x.get('s')
        if not f:
            return None
        if not box or not x.get('r'):
            return '../../m/' + f
        r = x['r']
        h = min(1, r, max(box[3], box[2] * r) * 1.9)
        w = h / r
        return ['../../m/' + f, *(round(v, 4) for v in (max(0, min(1 - w, box[0] + box[2] / 2 - w / 2)), max(0, min(1 - h, box[1] + box[3] / 2 - h * .47)), w, h))]

    def people(self):
        d, k, me = self.d, self.k, self.me
        pics = collections.defaultdict(list)
        for i, x in d['items'].items():
            for w in x.get('who', []):
                if w.get('box') and w['role'] == 'in' and w['sure'] == 'told' and (f := self.crop(i, w['box'])):
                    pics[w['id']].append([f, looking.year(x.get('date')) if x.get('date') else None])
        P = d['people']
        out = []
        for i in tree_order(k, me, sorted(P, key=lambda i: P[i]['name'])):
            l, call = pics[i], k.call(me, i) if me else P[i]['name']
            step = max(1, len(l) // 6)
            out.append(dict(id=i, call=call, full=P[i]['name'], line=k.line(me, i) if me else None, pics=l[::step][:6], tree=True, me=i == me, also=sorted({*P[i].get('also', [])} - {call, P[i]['name']})))
        same = collections.Counter(looking_name(p['full']) for p in out)
        for p in out:      # two people of one name, and no word yet how one of them is related: say whose father or child it is
            if same[looking_name(p['full'])] > 1 and not p['line']:
                kids, up, y = k.children(p['id']), k.parents(p['id']), looking.born(P[p['id']])[0]
                rel = lambda a, b, c: {'M': a, 'F': b}.get(P[p['id']].get('sex'), c)
                p['hint'] = f"{P[kids[0]]['name']}'s {rel('father', 'mother', 'parent')}" if kids else f"{P[up[0]]['name']}'s {rel('son', 'daughter', 'child')}" if up else f'born {y}' if y and y < 9999 else None
        return out

    def case(self, g):
        """everything that guess.py may know about one group"""
        I = self.d['items']
        items = [f['item'] for f in g['faces'] if f['item'] in I]
        here, seen, words, near = {}, set(), set(), collections.Counter()
        dates = [I[i]['date'] for i in items if I[i].get('date')]
        for i in items:
            for w in I[i].get('who', []):
                if w['role'] == 'in':
                    here[w['id']] = 1
                    (seen if w.get('box') else words).add(w['id'])
        days = {x for x in dates if re.fullmatch(r'\d{4}-\d\d(-\d\d)?', x)}
        for i, x in I.items():
            if x.get('date') in days and i not in items:
                near.update({w['id'] for w in x.get('who', []) if w['role'] == 'in'})
        years = sorted(looking.year(x) for x in dates)
        return dict(like=g.get('alike') or {}, here=list(here), beside=list(seen), named=list(words - seen), photo=True, near=near, year=years[len(years) // 2] if years else None)

    def rank(self, c, order):
        P = self.d['people']
        may = [i for i in order if alive(P[i], self.born[i], c['year'])]
        r = self.G.rank(c, may)
        ok = [x for x in r if x[1] > -90]
        at = {i: n for n, i in enumerate(order)}
        known = [x for x in ok if x[2]][:3]      # only somebody for whom there is a reason stands at the top as likely
        top = {x[0] for x in known}
        return dict(top=[[i, why] for i, _, why in known], rest=[at[i] for i, _, _ in ok if i not in top], strong=len(known) > 0 and (len(ok) < 2 or known[0][0] == ok[0][0] and ok[0][1] - ok[1][1] > 1), year=c['year'])

    def cards(self, s, people):
        order = [p['id'] for p in people]
        count = collections.Counter(w['id'] for x in self.d['items'].values() for w in x.get('who', []) if w['role'] == 'in')
        self.G = Guess(self.k, count, {i: b for i, b in self.born.items() if 0 < b[0] and b[1] < 9999})
        l = faces.waiting(s)
        out = []
        for g in [q for *_, q in self.said.values()] + l[:MANY]:
            f = [q for q in (self.crop(x['item'], x['box']) for x in g['faces'][:4]) if q]
            if f:
                years = sorted({looking.year(self.d['items'][x['item']].get('date')) for x in g['faces'] if x['item'] in self.d['items']} - {9999})
                n = len(g['faces'])
                say = [f"{n} picture{'s' * (n > 1)}", f"{years[0]}–{years[-1]}" if len(years) > 1 else str(years[0]) if years else None, g['says']]
                out.append(dict(id=g['label'], faces=f, line=' · '.join(x for x in say if x), **self.rank(self.case(g), order)))
        return out, max(0, len(l) - MANY)

    def all(self, s, o):
        self.look(s, o)
        people = self.people()
        cards, more = self.cards(s, people)
        a = [dict(id='call-' + i, kind='call', text=f"What {'did' if self.d['people'][i].get('living') == 'no' else 'do'} you call {self.d['people'][i]['name']}, {self.k.line(self.me, i)}?", done=False) for i in self.d['people'] if self.me and self.k.asks(self.me, i)]
        return dict(people=people, cards=cards, answers={g: [v[0], v[1]] for g, v in self.said.items()}, ask=a, added=[i for i in self.added if i in self.d['people']], words=list(WORDS), more=more)

    def now(self, s, o, **more):
        """what the page has to draw again. A question that is new to it waits until it is opened again"""
        self.work.dirty.set()
        r = self.all(s, o)
        return dict(r, cards={c['id']: {k: c[k] for k in ('top', 'rest', 'strong', 'year')} for c in r['cards']}, **more)

    def write(self, s, *records):
        """-> the number of the change, or None when nothing was different"""
        if not self.by:
            raise Stop('Say who you are first.')
        before = s.one('SELECT max(id) FROM change')[0]
        write.run(s, dict(said_by=self.by, records=[r for r in records if r]))
        n = s.one('SELECT max(id) FROM change')[0]
        return n if n != before else None

    # ---- what the page may ask for ----
    def state(self, o):
        with self.work.store() as s:
            r = self.all(s, o)
        return dict(r, whoami=not self.by, looks=True, split=True, home='../../index.html', last=None)

    def answer(self, o):
        g, a, who = o.get('g'), o.get('a'), o.get('who')
        with self.work.store() as s:
            self.look(s, o)
            if not self.by:
                raise Stop('Say who you are first.')
            old = self.said.get(g)
            group = old[3] if old else next((q for q in faces.waiting(s) if q['label'] == g), None)
            if not group or a not in ('who', 'unknown', 'nobody', 'open') or (a == 'who') != (who in self.d['people']):
                raise Stop('This question is not open any more. Please load the page again.')
            if old:
                self.take_back(s, g)
            if a != 'open':
                out = {group['faces'][int(n)]['item'] for n in str(o.get('out') or '').split(',') if n.isdigit() and int(n) < len(group['faces'])}
                if out and not old:
                    faces.split(s, g, out)
                    group = dict(group, faces=[f for f in group['faces'] if f['item'] not in out])
                self.said[g] = (a, who, self.write(s, dict(do='who', label=g, person=who) if a == 'who' else dict(do='nobody knows', about='label', ids=[g])), group)
            return self.now(s, o)

    def take_back(self, s, g):
        change = self.said[g][2]
        if change:
            s.undo(change)
        del self.said[g]

    def new(self, o):
        name, call, word, of, g = short(o.get('name'), 60), short(o.get('call'), 40), o.get('word') or None, o.get('of') or None, o.get('g')
        with self.work.store() as s:
            self.look(s, o)
            if not re.search(r'[^\W\d_]', name):
                raise Stop('A name is needed.')
            if any(p['name'].lower() == name.lower() for p in self.d['people'].values()):
                raise Stop(f'{name} is here already. Look in the list.')
            if bool(word) != bool(of) or of and of not in self.d['people']:
                raise Stop('Choose both: how, and of whom. Or leave both open.')
            n = self.write(s, {'do': 'person', 'as': '@new', 'name': name}, call and call != name and self.me and dict(do='calls', person='@new', looks=self.me, word=call), *(self.how(s, '@new', word, of) if word else ()))
            i = s.one("SELECT row_id FROM change_row WHERE change_id=? AND tbl='person' AND before IS NULL", n)[0]
            self.added[i] = n
            group = next((q for q in faces.waiting(s) if q['label'] == g), None)
            if group:
                self.said[g] = ('who', i, self.write(s, dict(do='who', label=g, person=i)), group)
            return self.now(s, o, id=i)

    def how(self, s, a, word, b):
        """a is the <word> of b. Parent, child and partner are what the tree knows. Everything else is written down as it was told, and nobody is made up for it"""
        if word not in WORDS:
            raise Stop('That word for a relative is not known here.')
        up, down, sex = WORDS[word]
        r = [dict(do='sex', person=a, value=sex)] if sex and not s.one('SELECT 1 FROM sex WHERE id=?', a) else []
        if (up, down) in ((1, 0), (0, 1)):
            child, parent = (b, a) if up else (a, b)
            if len(self.k.parents(child)) > 1:
                raise Stop('Both parents are in the tree already.')
            return r + [dict(do='fact', person=child, kind='parent', other=parent)]
        if word in PARTNER:
            return r + [dict(do='fact', person=a, kind='partner', other=b)]
        return r + [dict(do='kin', person=a, word=word, other=b)]

    def back(self, o):
        """somebody who was added here goes out again; first the answers with this name are open again"""
        i = o.get('person')
        with self.work.store() as s:
            self.look(s, o)
            if i not in self.added:
                raise Stop('Only somebody who was added just now can be taken out here.')
            for g in [g for g, v in self.said.items() if v[1] == i]:
                self.take_back(s, g)
            s.undo(self.added[i])
            del self.added[i]
            return self.now(s, o)

    def name(self, o):
        i, call, full = o.get('person'), short(o.get('call'), 40), short(o.get('full'), 60)
        with self.work.store() as s:
            self.look(s, o)
            if i not in self.d['people']:
                raise Stop('This person is not here any more.')
            r = []
            if full and full != self.d['people'][i]['name']:
                r.append(dict(do='rename', person=i, name=full))
            if self.me and call and call != self.k.call(self.me, i):
                r.append(dict(do='calls', person=i, looks=self.me, word=call))
            if r:
                self.write(s, *r)
            if self.me and not call:      # empty: the word goes, the made one comes back
                old = s.one('SELECT id FROM calls WHERE looks_id=? AND person_id=?', self.me, i)
                if old:
                    with s.change(f'{self.by} takes back a word for somebody') as ch:
                        ch.take_out('calls', old[0])
            return self.now(s, o)

    def tie(self, o):
        with self.work.store() as s:
            self.look(s, o)
            a, b = o.get('person'), o.get('of')
            if a == b or a not in self.d['people'] or b not in self.d['people']:
                raise Stop('Choose two people.')
            self.write(s, *self.how(s, a, o.get('word'), b))
            return self.now(s, o)

    def say(self, o):
        i, t = str(o.get('q') or '').removeprefix('call-'), short(o.get('text'), 40)
        with self.work.store() as s:
            self.look(s, o)
            if not self.me or i not in self.d['people'] or not t:
                raise Stop('Write the word first.')
            self.write(s, dict(do='calls', person=i, looks=self.me, word=t))
            return self.now(s, o)
