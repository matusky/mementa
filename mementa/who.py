"""The page "Who is this?": every group of faces without a name, the likeliest people first with the reason, everybody else, somebody new; and the page "People and names".
Each person who added pictures has a Who of their own, with the faces out of these pictures and no others. The page of the people has one without an account, and no faces.
It sets no name by itself. guess.py sorts, a person decides, and what they say goes through write.py like everything else. live.py gives it the store."""
import collections, contextlib, json, re
from . import accounts, faces, looking, site, waits, write
from .guess import Guess
from .relations import PARTNER, WORDS
from .store import Stop, short

NAMES = ('state', 'new', 'back', 'name', 'tie', 'say')      # what the page of the people may ask for
MAY = (*NAMES, 'answer', 'iam')
MANY, SHOWN = 200, 300      # questions at once; faces of one question
looking_name = lambda t: t.partition(',')[0].strip().casefold()      # "Milton Wright, Lorin's son" is a Milton Wright too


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
    """work: live.Work, for the store, the pictures and the pages. account: whose pictures. None: only the people and their names"""
    def __init__(self, work, account=None):
        self.work, self.account, self.said, self.added, self.freed, self.also, self.shapes = work, account, {}, {}, {}, set(), {}      # what was said since Mementa was started: {group: (answer, person, change, the question as it was)}, {new person: change}

    # ---- what is known now ----
    def look(self, s, o):
        """the family of this archive, through the eyes of the one who looks"""
        files, people = waits.own(s.db, self.account)
        self.also, self.wait, self.at = files | people, files, site.shown(s.db)
        d = self.d = looking.settle(site.collect(s.db, 'family', self.also)[0])
        for r in s.all('SELECT item_id FROM item_label WHERE box IS NOT NULL UNION SELECT item_id FROM item_person WHERE box IS NOT NULL') if files else ():
            if r[0] in files and r[0] not in self.shapes:
                self.shapes[r[0]] = waits.shape(s, r[0])
        self.k = site.eyes(s.db, d)[0]
        me = str(o.get('me') or '')
        if self.account:      # who signed in says who it is, not the page
            a = s.one('SELECT * FROM account WHERE id=?', self.account)
            self.asks = bool(d['people']) and not a['person_id'] and not me.startswith('name:')
            me = a['person_id'] or 'name:' + a['name']
            if me not in d['people'] and not me.startswith('name:'):
                me = 'name:' + a['name']
        self.me = me if me in d['people'] else None
        self.by = d['people'][me]['name'] if self.me else short(me[5:]) if me.startswith('name:') else None
        self.born = spans(d, self.k)

    def crop(self, item, box):
        """a face as [file, left, top, width, height] of the picture; the whole picture when nobody knows where in it"""
        if item in self.wait:      # not on the pages: this person alone gets it (waits.py)
            x, f = dict(r=self.shapes.get(item)), f'../new/whole/{item}'
        else:
            x = self.work.data.get('items', {}).get(self.at.get(item)) or {}
            f = x.get('l') or x.get('m') or x.get('s')
            f = f and '../../m/' + f
        if not f:
            return None
        if not box or not x.get('r'):
            return f
        r = x['r']
        h = min(1, r, max(box[3], box[2] * r) * 1.9)
        w = h / r
        return [f, *(round(v, 4) for v in (max(0, min(1 - w, box[0] + box[2] / 2 - w / 2)), max(0, min(1 - h, box[1] + box[3] / 2 - h * .47)), w, h))]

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
                kids, up, y = k.children(p['id']), k.parents(p['id']), looking.born(P[p['id']])
                rel = lambda a, b, c: {'M': a, 'F': b}.get(P[p['id']].get('sex'), c)
                p['hint'] = f"{P[kids[0]]['name']}'s {rel('father', 'mother', 'parent')}" if kids else f"{P[up[0]]['name']}'s {rel('son', 'daughter', 'child')}" if up else f'born {y}' if y and y < 9999 else None
        return out

    def case(self, g):
        """everything that guess.py may know about one group"""
        I = self.d['items']
        items = [i for f in g['faces'] if (i := self.at.get(f['item'], f['item'])) in I]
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
        mine = accounts.asked(s, self.account)
        self.only_there(s)
        l = faces.waiting(s, mine, self.also)
        out, fresh = [], {q['label']: q['alike'] for q in l}
        for g in [q for *_, q in self.said.values()] + l[:MANY]:
            g = dict(g, faces=[x for x in g['faces'] if x['item'] in mine], alike=fresh.get(g['label'], g['alike']))      # one that was held back since then is not shown again
            f = [(q, n) for n, x in enumerate(g['faces'][:SHOWN]) if (q := self.crop(x['item'], x['box']))]
            if f:
                years = sorted({looking.year(self.d['items'][i].get('date')) for x in g['faces'] if (i := self.at.get(x['item'], x['item'])) in self.d['items']} - {9999})
                n = len(g['faces'])
                say = [f"{n} picture{'s' * (n > 1)}", f"{years[0]}–{years[-1]}" if len(years) > 1 else str(years[0]) if years else None, g['says']]
                r = self.rank(self.case(g), order)
                sure = faces.best(g['alike'])
                out.append(dict(id=g['label'], faces=[q for q, _ in f], at=[n for _, n in f], n=n, line=' · '.join(x for x in say if x), ask=sure if r['top'] and r['top'][0][0] == sure else None, **r))
        return out, max(0, len(l) - MANY)

    def all(self, s, o):
        self.look(s, o)
        people = self.people()
        cards, more = self.cards(s, people) if self.account else ([], 0)
        a = [dict(id='call-' + i, kind='call', text=f"What {'did' if self.d['people'][i].get('living') == 'no' else 'do'} you call {self.d['people'][i]['name']}, {self.k.line(self.me, i)}?", done=False) for i in self.d['people'] if self.me and self.k.asks(self.me, i)]
        return dict(people=people, cards=cards, answers={g: [v[0], v[1]] for g, v in self.said.items()}, ask=a, added=[i for i in self.added if i in self.d['people']], words=list(WORDS), more=more)

    def settle(self, s):
        """somebody new who waited, and is now on a photo that everybody sees"""
        was = {r[0] for r in s.all('SELECT id FROM waits_person')}
        with s.change('somebody new is on a photo that the family sees') as ch:
            waits.settle(ch)
            n = ch.id
        for i in was - {r[0] for r in s.all('SELECT id FROM waits_person')}:
            self.freed[i] = n

    def close(self, s, i):
        """the answer that made somebody visible is taken back"""
        if i in self.freed:
            with contextlib.suppress(Stop):
                s.undo(self.freed.pop(i))

    def now(self, s, o, **more):
        """what the page has to draw again. A question that is new to it waits until it is opened again"""
        self.settle(s)
        self.work.dirty.set()
        r = self.all(s, o)
        return dict(r, cards={c['id']: {k: c[k] for k in ('top', 'rest', 'strong', 'year', 'ask')} for c in r['cards']}, **more)

    def write(self, s, *records, keep=None):
        """-> the number of the change, or None when nothing was different. keep: somebody new waits with the photos of this account"""
        if not self.by:
            raise Stop('Say who you are first.')
        before = s.one('SELECT max(id) FROM change')[0]
        write.run(s, dict(said_by=self.by, records=[r for r in records if r]), own=self.also, keep=keep)
        n = s.one('SELECT max(id) FROM change')[0]
        return n if n != before else None

    # ---- what the page may ask for ----
    def state(self, o):
        with self.work.store() as s:
            r = self.all(s, o)
            there = bool(self.account and waits.rows(s.db, self.account, False))
        mine = bool(self.account)
        return dict(r, whoami=self.asks if mine else not self.by, mine=mine, looks=not mine, split=mine, home='../new/' if mine and there else '../../index.html', new=mine and there, last=None, looking=mine and self.work.looks_for(self.account), name=self.by)

    def iam(self, o):
        """who of the tree signed in, said once"""
        i = str(o.get('person') or '')
        with self.work.store() as s:
            self.look(s, o)
            if i not in self.d['people'] or s.one('SELECT person_id FROM account WHERE id=?', self.account)[0]:
                raise Stop('This is said already.')
            if s.one('SELECT 1 FROM account WHERE person_id=?', i):
                raise Stop('Somebody else signs in as this person. Ask the person who keeps the archive.')
            with s.change(f"{self.by} said who they are in the tree") as ch:
                ch.set('account', self.account, person_id=i)
        return {}

    def answer(self, o):
        g, a, who = o.get('g'), o.get('a'), o.get('who')
        with self.work.store() as s:
            self.look(s, o)
            if not self.by:
                raise Stop('Say who you are first.')
            self.only_there(s)
            old = self.said.get(g)
            mine = accounts.asked(s, self.account)
            group = old[3] if old else next((q for q in faces.waiting(s, mine, self.also) if q['label'] == g), None)
            if not group or a not in ('who', 'unknown', 'nobody', 'split', 'open') or (a == 'who') != (who in self.d['people']):
                raise Stop('This question is not open any more. Please load the page again.')
            if old:
                self.take_back(s, g)
            if a != 'open':
                out = {group['faces'][int(n)]['item'] for n in str(o.get('out') or '').split(',') if n.isdecimal() and int(n) < len(group['faces'])}
                if out and not old and a != 'split':
                    if out >= {f['item'] for f in group['faces']}:
                        raise Stop('Leave one face in, or choose another answer.')
                    faces.split(s, g, out)
                    group = dict(group, faces=[f for f in group['faces'] if f['item'] not in out])
                with s.change(f'{self.by} answers for the faces of their own pictures') as ch:
                    label = faces.apart(ch, s, group.get('at', g), mine)
                group = dict(group, at=label)
                if a == 'who':
                    n = self.write(s, dict(do='who', label=label, person=who))
                else:
                    with s.change(f"{self.by}: {'smaller groups of faces' if a == 'split' else 'not in the family' if a == 'nobody' else 'not sure who this is'}") as ch:
                        n = ch.id
                        if a == 'split':
                            faces.smaller(ch, s, group)
                        else:
                            ch.add('unknown', row_id=label, about='label', said_by=self.by)
                            for f in group['faces'] if a == 'nobody' else ():
                                if f['box']:
                                    ch.add('not_them', item_id=f['item'], box=json.dumps(f['box']), said_by=self.by)
                self.said[g] = (a, who, n, group)
            return self.now(s, o)

    def only_there(self, s):
        """an answer about a group that was thrown away since then is no answer on this page any more"""
        for g in [g for g, v in self.said.items() if not s.one('SELECT 1 FROM label WHERE id=?', v[3].get('at', g))]:
            del self.said[g]

    def take_back(self, s, g):
        change = self.said[g][2]
        if change:
            self.close(s, self.said[g][1])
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
            mine = accounts.asked(s, self.account)
            self.only_there(s)
            old = self.said.get(g)
            group = old[3] if old else next((q for q in faces.waiting(s, mine, self.also) if q['label'] == g), None) if self.account and g else None
            alone = group and all(f['item'] in self.wait for f in group['faces'])      # only on photos that wait: then nobody else has the name yet
            n = self.write(s, {'do': 'person', 'as': '@new', 'name': name}, call and call != name and self.me and dict(do='calls', person='@new', looks=self.me, word=call), *(self.how(s, '@new', word, of) if word else ()), keep=self.account if alone else None)
            i = s.one("SELECT row_id FROM change_row WHERE change_id=? AND tbl='person' AND before IS NULL", n)[0]
            self.added[i] = n
            if alone:
                self.also = self.also | {i}
            if old:      # another answer before, such as "not in the family"
                self.take_back(s, g)
            if group:
                with s.change(f'{self.by} answers for the faces of their own pictures') as ch:
                    label = faces.apart(ch, s, group.get('at', g), mine)
                self.said[g] = ('who', i, self.write(s, dict(do='who', label=label, person=i)), dict(group, at=label))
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
            self.close(s, i)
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
