"""The page "Which pet is this?": one animal at a time, in similar pictures; a person says the name.
A program on this computer may find the cats and dogs (tools: animals); without it a person marks the pictures. No name is ever set by itself."""
import array, base64, collections, json, math, operator, os, re, shutil, subprocess, sys
from . import site, tools, write
from .dates import year
from .store import Stop, short

MAY = ('state', 'answer', 'back', 'done', 'look', 'mark')
BY = "Apple's Vision"
NEAR = .75      # a clue for ordering names, never a name
SAME_DAY, ACROSS_DAYS = .82, .96      # minimum likeness for every pair in a group
SURE = .5
BEST = 6        # so many moments of one animal are kept from a film
DAY = r'\d{4}-\d\d-\d\d'


# ---- what the program saw. It lies in cache/animals, and "forget" throws it away ----
def keep(store):
    return store.folder + '/cache/animals'


def found(folder):
    """{file: {animals: [...], words: {...}}}"""
    try:
        with open(folder + '/found.json', encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def numbers(v):
    """how an animal looks, as numbers of the length 1; None when nobody measured it"""
    if not v:
        return None
    a = array.array('f')
    a.frombytes(base64.b64decode(v))
    if sys.byteorder == 'big':
        a.byteswap()
    n = math.sqrt(sum(map(operator.mul, a, a)))
    return array.array('f', (x / n for x in a)) if n else None


def alike(a, b):
    """1: the same picture; about .7 and more: probably the same animal"""
    return sum(map(operator.mul, a, b)) if a and b and len(a) == len(b) else 0


def groups(l, days=None):
    """Every pair has to agree. A chain of similar pictures cannot join two different dogs.
    A pair without a shared day needs a much closer match. No two from one frame."""
    out = []
    for i, (frame, v) in enumerate(l):
        best, score = None, -1
        for g in out if v else ():
            least = 1
            for j in g:
                other, w = l[j]
                same = days is None or days[i] and days[i] == days[j]
                if frame == other or not w:
                    break
                d = alike(v, w)
                if d < (SAME_DAY if same else ACROSS_DAYS):
                    break
                least = min(least, d)
                if least <= score:
                    break
            else:
                best, score = g, least
        if best is None:
            out.append([i])
        else:
            best.append(i)
    return out


def best_moments(animals, folder):
    """a film shows one dog a hundred times: the clearest moments stay, the stills of the others go"""
    stay = []
    for what in ('cat', 'dog'):
        l = sorted((a for a in animals if a['what'] == what and a['p'] >= SURE), key=lambda a: -a['p'])[:150]
        for g in groups([(a['t'], numbers(a.get('v'))) for a in l]):
            stay += [l[i] for i in sorted(g)[:BEST]]
    for name in {a['still'] for a in animals} - {a['still'] for a in stay}:
        if re.fullmatch(r'[\w-]+\.jpg', name) and os.path.exists(f'{folder}/{name}'):
            os.remove(f'{folder}/{name}')
    return sorted(stay, key=lambda a: a['t'])


def find(store, say=print):
    """looks at what is new, and makes the questions. What somebody answered stays as it is"""
    if not tools.ready('animals'):
        if sys.platform != 'darwin' or not shutil.which('swiftc'):
            return say(tools.NO_ANIMALS)
        tools.need('animals')
    d, stills = keep(store), keep(store) + '/stills'
    os.makedirs(stills, exist_ok=True)
    rows = store.all("SELECT * FROM item WHERE kind IN ('photo','film') AND missing=0 AND sees<>'held' AND id NOT IN (SELECT item_id FROM made) ORDER BY path")
    there, got = {r['id'] for r in store.all('SELECT id FROM item')}, found(d)
    got = {i: x for i, x in got.items() if i in there}
    jobs = []
    for r in rows:
        f = f"{store.folder}/originals/{r['path']}"
        if r['kind'] == 'film' and os.path.exists(f"{store.folder}/cache/{r['id']}-w.mp4"):
            f = f"{store.folder}/cache/{r['id']}-w.mp4"
        if r['id'] not in got and not re.search(r'[\t\n\r]', f):
            jobs.append('\t'.join((r['id'], r['kind'], f)))

    def save():
        with open(d + '/found.new', 'w', encoding='utf-8') as h:
            json.dump(got, h)
        os.replace(d + '/found.new', d + '/found.json')
    bad = 0
    if jobs:
        p = subprocess.Popen([tools.note('animals')['vision'], stills], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8')
        p.stdin.write('\n'.join(jobs) + '\n')
        p.stdin.close()
        for n, l in enumerate(p.stdout, 1):
            o = json.loads(l)
            if 'error' in o:
                bad += 1
            else:
                l = [a for a in o['animals'] if a['what'] in ('cat', 'dog') and a['p'] >= SURE]
                got[o['id']] = dict(animals=best_moments(o['animals'], stills) if any('still' in a for a in o['animals']) else l, words=o['words'])
            if n % 100 == 0:
                say(f'{n} of {len(jobs)} files')
                save()
        save()
        if p.wait():
            raise Stop('The program stopped with an error. What it saw until then is kept: start it again.')
    n = ask(store, rows, got)
    if bad:
        say(f'{bad} files could not be read.')
    say(f'{n} questions wait: mementa.py serve, and there "Which pet is this?".' if n else 'No question about a cat or a dog is open.')


def ask(store, rows, got):
    """Group close matches. Keep films separate, and never regroup an answer or a picture set aside."""
    with store.change('cats and dogs, seen on this computer') as ch:
        for a in store.all('SELECT id FROM animal WHERE answer IS NULL AND alone=0 AND found_by=?', BY):
            for r in store.all('SELECT id FROM animal_in WHERE animal_id=?', a[0]):
                ch.take_out('animal_in', r[0])
            ch.take_out('animal', a[0])
        had = {r[0] for r in store.all('SELECT known FROM animal_in WHERE known IS NOT NULL')}
        hand = {r[0] for r in store.all('SELECT i.item_id FROM animal_in i JOIN animal a ON a.id=i.animal_id WHERE a.found_by<>?', BY)}
        sets = collections.defaultdict(list)
        for r in rows:
            i = r['id']
            if i in hand or r['missing'] or r['sees'] == 'held':
                continue
            for n, a in enumerate(got.get(i, {}).get('animals', [])):
                if f'{i}/{n}' not in had:
                    film = r['kind'] == 'film'
                    day = i if film else r['date'] if re.fullmatch(DAY, r['date'] or '') else None
                    sets[i if film else None, a['what']].append((i, f'{i}/{n}', a, day))
        cards = []
        for (_, what), l in sets.items():
            l.sort(key=lambda x: -x[2]['p'])
            for g in groups([((i, a.get('t')), numbers(a.get('v'))) for i, _, a, _ in l], [x[3] for x in l]):
                cards.append((what, [l[i][:3] for i in g]))
        for what, l in sorted(cards, key=lambda c: -len(c[1])):
            c = ch.add('animal', what=what, found_by=BY)
            for i, known, a in sorted(l, key=lambda x: -x[2]['p']):
                ch.add('animal_in', animal_id=c, item_id=i, t0=a.get('t'), box=json.dumps([round(v, 4) for v in a['box']]), known=known)
    return waiting(store)


def forget(store):
    """throws away what the program saw, and its open questions. Names that people gave stay"""
    if os.path.isdir(keep(store)):
        shutil.rmtree(keep(store))      # made by "pets find", nothing else lies in it
    with store.change('what the program saw of cats and dogs is forgotten') as ch:
        for a in store.all('SELECT id FROM animal WHERE answer IS NULL AND found_by=?', BY):
            for r in store.all('SELECT id FROM animal_in WHERE animal_id=?', a[0]):
                ch.take_out('animal_in', r[0])
            ch.take_out('animal', a[0])


class Now:
    """everything about the animals, as the archive has it at this moment"""
    def __init__(self, s):
        self.ins, self.tags, self.sights, self.names = collections.defaultdict(list), collections.defaultdict(set), collections.Counter(), collections.defaultdict(list)
        self.cards = {r['id']: r for r in s.all('SELECT * FROM animal ORDER BY rowid')}
        self.items = {r['id']: r for r in s.all("SELECT * FROM item WHERE missing=0 AND sees<>'held' AND id IN (SELECT item_id FROM animal_in)")}
        self.items = {i: r for i, r in self.items.items() if os.path.isfile(os.path.join(s.folder, 'originals', r['path']))}
        self.pets = {r['id']: r['name'] for r in s.all("SELECT id, name FROM thing WHERE kind='pet' AND sees<>'held' ORDER BY name COLLATE NOCASE")}
        for r in s.all('SELECT * FROM animal_in ORDER BY t0 IS NULL, t0, rowid'):
            if r['item_id'] in self.items:
                self.ins[r['animal_id']].append(r)
                self.sights[r['item_id']] += 1
        for r in s.all("SELECT x.item_id, x.thing_id FROM item_thing x JOIN thing t ON t.id=x.thing_id WHERE t.kind='pet' AND t.sees<>'held' AND x.sure='told'"):
            self.tags[r[0]].add(r[1])
        for r in s.all('SELECT * FROM animal_pet ORDER BY rowid'):
            self.names[r['in_id']].append(r['thing_id'])

    def pending(self, r):
        i = r['item_id']
        return len(self.tags[i]) < self.sights[i]

    def open(self):
        return [c for c, r in self.cards.items() if not r['answer'] and any(map(self.pending, self.ins[c]))]

    def last(self):
        return max((r for r in self.cards.values() if r['answer']), key=lambda r: r['at'], default=None)


def waiting(store):
    return len(Now(store).open())


class Pets:
    """work: live.Work, for the store, the pictures and the pages"""
    def __init__(self, work):
        self.work, self.seen, self.of = work, {}, None

    def known(self):
        """what the program saw, read again only when it is new"""
        f = self.work.a + '/cache/animals/found.json'
        at = os.stat(f).st_mtime_ns if os.path.exists(f) else None
        if at != self.of:
            self.seen = {f'{i}/{n}': dict(a, v=numbers(a.get('v'))) for i, x in found(os.path.dirname(f)).items() for n, a in enumerate(x['animals'])}
            self.of = at
        return self.seen

    def by(self, s, o):
        me = str(o.get('me') or '')
        r = s.one("SELECT name FROM person WHERE id=? AND sees<>'held'", me)
        return r[0] if r else short(me[5:]) if me.startswith('name:') else None

    def crop(self, r):
        """one sight: [file, left, top, width, height], or a file: the whole picture. No cut picture is ever saved"""
        x, a = self.work.on_pages(r['item_id'])[1] or {}, self.known().get(r['known']) or {}
        box = json.loads(r['box']) if r['box'] else None
        if re.fullmatch(r'[\w-]+\.jpg', a.get('still') or '') and os.path.exists(f"{self.work.a}/cache/animals/stills/{a['still']}"):
            f, ratio = 'still/' + a['still'], a.get('r')
        else:
            f, ratio = x.get('s'), x.get('r')
            if x.get('kind') == 'film':
                box = None      # the picture of a film is another moment
            elif box and max(box[2], box[3]) < .6:
                f = x.get('l') or x.get('m') or f
            f = f and '../../m/' + f
        if not f or not box or not ratio:
            return f
        h = min(1, ratio, max(box[3], box[2] * ratio) * 1.3)
        w = h / ratio
        return [f, *(round(v, 4) for v in (max(0, min(1 - w, box[0] + box[2] / 2 - w / 2)), max(0, min(1 - h, box[1] + box[3] / 2 - h / 2)), w, h))]

    def shown(self, now, c):
        return [(r, p) for r in now.ins[c] if now.cards[c]['answer'] or now.pending(r) for p in (self.crop(r),) if p]

    # ---- who comes first ----
    def rank(self, s, now, c):
        """all pets, the likeliest first, each with a reason when there is one. Only an order: nobody is left out"""
        seen, rows = self.known(), [r for r, _ in self.shown(now, c)]
        look = lambda r: (seen.get(r['known']) or {}).get('v')
        mine, dates = [v for v in map(look, rows) if v], {now.items[r['item_id']]['date'] for r in rows}
        like, kinds, same = {}, collections.defaultdict(collections.Counter), set()
        for q, l in now.ins.items():
            if q == c:
                continue
            for r in l:
                l_ = now.names[r['id']]
                if not l_ and not now.cards[q]['answer'] and now.sights[r['item_id']] == len(now.tags[r['item_id']]) == 1:
                    l_ = list(now.tags[r['item_id']])      # one animal, and one pet that somebody named by hand
                if len(l_) == 1:
                    v = look(r)
                    if v and mine:
                        like[l_[0]] = max(like.get(l_[0], 0), max(alike(v, m) for m in mine[:4]))
                    kinds[l_[0]][now.cards[q]['what']] += 1
                    if now.items[r['item_id']]['date'] in dates and re.fullmatch(DAY, now.items[r['item_id']]['date'] or ''):
                        same.add(l_[0])
        facts = collections.defaultdict(list)
        for f in s.all("SELECT f.* FROM thing_fact f JOIN source s ON f.source_id=s.id WHERE s.sees<>'held' AND f.sees<>'held' AND f.sure<>'maybe'"):
            facts[f['thing_id']].append(f)
        here = {r[0]: r[1] for i in {r['item_id'] for r in rows} for r in s.all("SELECT p.id, p.name FROM item_person x JOIN person p ON p.id=x.person_id WHERE x.item_id=? AND x.role='in' AND x.sure='told' AND p.sees<>'held'", i)}
        plain = lambda d: year(d) if re.match(r'\d{4}(-|$)', d or '') and ' to ' not in d else None
        years = [y for y in map(plain, dates) if y]
        what, count, out = now.cards[c]['what'], collections.Counter(t for l in now.tags.values() for t in l), []
        for t, name in now.pets.items():
            score, why = like.get(t, .5), None
            if like.get(t, 0) >= 1 - NEAR * NEAR / 2:
                why = 'looks alike'
            if t in same:
                score, why = score + .1, why or 'named on the same day'
            owner = next((here[f['person_id']] for f in facts[t] if f['person_id'] in here), None)
            if owner:
                score, why = score + .1, why or f'{owner} is in the picture'
            if what != 'animal' and kinds[t] and not kinds[t][what] and not kinds[t]['animal']:
                score, why = score - 1, f'may be a {next(iter(kinds[t]))}'
            first, last = (next((y for f in facts[t] if f['kind'] == k and (y := plain(f['date']))), None) for k in ('birth', 'death'))
            if years and (first and max(years) < first or last and min(years) > last):
                score, why = score - 2, f'born {first}' if first and max(years) < first else f'died {last}'
            out.append((-score - min(count[t], 50) / 1000, name.casefold(), dict(id=t, name=name, why=why)))
        return [x[2] for x in sorted(out, key=lambda x: x[:2])]

    # ---- one question, ready to be drawn ----
    def version(self, s, c):
        """A fresh number even if an answer was undone and given again."""
        return s.one("SELECT max(change_id) FROM change_row WHERE tbl='animal' AND row_id=?", c)[0]

    def last_key(self, s, last):
        # Several answers from one file can have the same change number.
        return [self.version(s, last['id']), last['at']] if last else None

    def card(self, s, o, c=None):
        # This connection closes with the response. Read the question, pictures and version together.
        s.db.execute('BEGIN')
        now = Now(s)
        visible = {q: l for q in now.open() if (l := self.shown(now, q))}
        # A group of distinct pictures saves more work than repeated stills of a film.
        def size(q):
            return len({i['item_id'] for i, _ in visible[q]}), len(visible[q])
        open_ = sorted(visible, key=size, reverse=True)
        if c not in now.cards or not self.shown(now, c):
            c = next(iter(open_), None)
        last = now.last()
        first = dict(left=len(open_), pictures=len({i['item_id'] for l in visible.values() for i, _ in l}), back=bool(last), last=self.last_key(s, last),
                     me=self.by(s, o), marked=any(r['found_by'] != BY for r in now.cards.values()), program=tools.ready('animals'), can=sys.platform == 'darwin', plain=tools.NO_ANIMALS)
        if not c:
            return dict(first, card=None)
        a, l = now.cards[c], self.shown(now, c)
        x = now.items[l[0][0]['item_id']]
        dates = {now.items[r['item_id']]['date'] for r, _ in l}
        then = next((q for q in open_ if q != c), None)
        each = {r['id']: [t for t in now.names[r['id']] if t in now.pets] for r, _ in l}
        return dict(first, card=dict(id=c, version=self.version(s, c), what=a['what'], date=x['date'] if len(dates) == 1 else None,
                                     film=(x['title'] or os.path.basename(x['path'])) if x['kind'] == 'film' else None,
                                     pics=[dict(id=r['id'], src=p, date=now.items[r['item_id']]['date']) for r, p in l],
                                     answer=a['answer'], each=each, names=self.rank(s, now, c)),
                    soon=[p for _, p in visible[then][:6]] if then else [])

    # ---- what the page may ask for ----
    def state(self, o):
        with self.work.store() as s:
            g = o.get('g') if isinstance(o.get('g'), str) else None
            r = self.card(s, o, g)
            if not r['me']:
                r['people'] = [dict(id=p['id'], name=p['name']) for p in s.all("SELECT id, name FROM person WHERE sees<>'held' AND living<>'no' ORDER BY name")]
            return r

    def answer_change(self, s, last):
        """Find the original press, also after undoing a correction.
        For a mixed import or a merged pet, remove just the surviving answer instead."""
        g = last['id']
        change = s.one("""SELECT c.id, c.why, x.after FROM change c JOIN change_row x ON c.id=x.change_id
                          WHERE x.tbl='animal' AND x.row_id=? AND c.undone_by IS NULL AND c.undoes IS NULL
                          ORDER BY c.id DESC, x.seq DESC LIMIT 1""", g)
        if not change or not change['after'] or json.loads(change['after']) != dict(last):
            return None
        rows = s.all('SELECT * FROM change_row WHERE change_id=?', change['id'])
        if change['why'] != 'pet answer ' + g:
            # Older versions used write.run. Only reverse records that belong to this one question.
            sights = {r['id']: r['item_id'] for r in s.all('SELECT * FROM animal_in WHERE animal_id=?', g)}
            links = [json.loads(x['after'] or x['before']) for x in rows if x['tbl'] == 'animal_pet']
            pairs = {(sights[l['in_id']], l['thing_id']) for l in links if l['in_id'] in sights}
            for x in rows:
                r = json.loads(x['after'] or x['before'])
                if x['tbl'] == 'animal' and x['row_id'] == g and x['before']:
                    continue
                if x['tbl'] == 'animal_pet' and r['in_id'] in sights:
                    continue
                if x['tbl'] == 'item_thing' and (r['item_id'], r['thing_id']) in pairs:
                    continue
                if x['tbl'] == 'thing' and any(t == r['id'] for _, t in pairs) and not (x['before'] and x['after']):
                    continue
                return None
        for x in rows:
            if x['tbl'] == 'animal_pet' and x['after']:
                link = s.one('SELECT * FROM animal_pet WHERE id=?', x['row_id'])
                old = json.loads(x['after'])
                if link and (link['thing_id'] != old['thing_id'] or link['made'] > old['made']):
                    return None
        return change['id']

    def back(self, o):
        """Undo one press, including a correction or a split, even when its picture is gone."""
        with self.work.store() as s:
            with s.change('Back on Which pet is this?') as ch:
                by, last = self.by(s, o), Now(s).last()
                if not by:
                    raise Stop('Say who you are first.')
                if not last or o.get('last') != self.last_key(s, last):
                    raise Stop('The last answer changed. Reload to see it.')
                g = last['id']
                w = write.Writer(s, ch, by, None)
                # A later hand tag no longer belongs to this answer. Keep it, and
                # any new pet that has since acquired a name, a story or other use.
                hand = set()

                def keep(table, i, before, after):
                    if table == 'thing' and not before:
                        return ch.row(table, i) != after or not w.unused(i)
                    if table in ('animal_pet', 'item_thing') and after and not ch.row(table, i):
                        return True      # "Not in it" already removed this name
                    if table == 'animal_pet' and not before and after['made']:
                        p = ch.row(table, i)
                        if not p['made']:
                            hand.add((ch.row('animal_in', p['in_id'])['item_id'], p['thing_id']))
                            ch.take_out(table, i)
                            return True
                    if table == 'item_thing':
                        tag = after or before
                        return (tag['item_id'], tag['thing_id']) in hand
                    return False

                change = self.answer_change(s, last)
                if change:
                    ch.reverse(change, keep)
                else:
                    w.which_pet(g, dict(answer='open'), by)
            self.work.dirty.set()
            return self.card(s, o, g)

    def answer(self, o):
        """Check the very question the person saw inside the change that saves it."""
        g, a = o.get('g'), o.get('a')
        texts = lambda l: isinstance(l, list) and all(isinstance(x, str) for x in l)
        if not isinstance(g, str) or a not in ('pet', 'not ours', 'no animal', 'not sure', 'open'):
            raise Stop('Reload to see the current question.')
        with self.work.store() as s:
            with s.change('pet answer ' + g) as ch:
                by, now = self.by(s, o), Now(s)
                if not by:
                    raise Stop('Say who you are first.')
                seen = [r['id'] for r, _ in self.shown(now, g)] if g in now.cards else []
                if not seen or o.get('version') != self.version(s, g) or o.get('shown') != seen:
                    raise Stop('This question changed. Reload to see the saved answers.')
                if a == 'open' and not now.cards[g]['answer']:
                    raise Stop('This question has no answer yet.')
                hidden = [x[0] for x in s.all('SELECT id FROM animal_in WHERE animal_id=?', g) if x[0] not in seen]
                if now.cards[g]['answer'] and (hidden or any(t not in now.pets for i in seen for t in now.names[i])):
                    raise Stop('Part of this answer is hidden. Bring it back before changing the answer.')
                leave = o.get('leave', [])
                if not texts(leave) or not set(leave) < set(seen) or a == 'open' and leave:
                    raise Stop('Keep at least one picture.')
                r = dict(do='which pet', animal=g, answer=a, leave=hidden + leave)
                new = {}
                if a == 'pet':
                    each = o.get('each') if 'each' in o else {i: o.get('pets') for i in seen if i not in leave}
                    if not isinstance(each, dict) or not set(each) <= set(seen) - set(leave) or not all(texts(l) for l in each.values()):
                        raise ValueError
                    r['each'] = {i: [self.named(s, now, t, new) for t in l] for i, l in each.items()}
                w = write.Writer(s, ch, by, None)
                for record in (*new.values(), r):
                    w.do(record)
            self.work.dirty.set()
            return self.card(s, o)

    def named(self, s, now, t, new):
        """a pet of the archive, or one that somebody typed just now"""
        if not t.startswith('new:'):
            if t not in now.pets:
                raise Stop('This pet is not here any more. Please load the page again.')
            return t
        name = short(t[4:], 41)
        if len(name) > 40:
            raise Stop('The name of a pet has at most 40 letters.')
        if not re.search(r'[^\W_]', name):
            raise Stop('Write the name first.')
        l = [i for i, n in now.pets.items() if n.casefold() == name.casefold()]
        if not l:
            l = list({r[0] for r in s.all('SELECT thing_id, name FROM thing_name') if r[0] in now.pets and r[1].casefold() == name.casefold()})
        if len(l) > 1:
            raise Stop(f'{len(l)} pets are called {name}. Press the right one.')
        if l:
            return l[0]
        new.setdefault(name.casefold(), {'do': 'pet', 'as': f'@new{len(new)}', 'name': name})
        return new[name.casefold()]['as']

    def done(self, o):
        """all answers, the last one first, and the pets with their number of pictures"""
        with self.work.store() as s:
            now, out = Now(s), []
            for r in sorted((r for r in now.cards.values() if r['answer']), key=lambda r: -r['at']):
                l = self.shown(now, r['id'])
                if l:
                    names = dict.fromkeys(now.pets[t] for i, _ in l for t in now.names[i['id']] if t in now.pets)
                    out.append(dict(id=r['id'], src=l[0][1], answer=r['answer'], say=(' and '.join(names) or 'Pet') if r['answer'] == 'pet' else r['answer'], by=r['said_by']))
            n = collections.Counter(r[0] for r in s.all("SELECT x.thing_id FROM item_thing x JOIN item i ON i.id=x.item_id WHERE i.sees<>'held' AND i.missing=0 AND x.sure='told' AND i.kind IN ('photo','film')"))
            return dict(answers=out, pets=[dict(id=t, name=name, n=n[t]) for t, name in now.pets.items()])

    # ---- without the program: a person looks through the pictures ----
    def look(self, o):
        """pictures in which nobody has seen an animal yet, sixty at once, the oldest first"""
        at = o.get('from') or 0
        if not isinstance(at, int) or at < 0:
            raise ValueError
        with self.work.store() as s:
            items = self.work.data.get('items', {})
            once = site.shown(s.db)
            l = [dict(id=i, src='../../m/' + items[i]['s'], date=items[i].get('date'), title=items[i].get('title'))
                 for i in self.unmarked(s) if once.get(i) == i and items.get(i, {}).get('s')]
        return dict(pictures=l[at:at + 60], left=max(0, len(l) - at - 60))

    def unmarked(self, s):
        return [r['id'] for r in s.all("""SELECT id, path FROM item WHERE kind IN ('photo','film') AND missing=0 AND sees<>'held'
                    AND id NOT IN (SELECT item_id FROM animal_in UNION SELECT item_id FROM made UNION
                    SELECT x.item_id FROM item_thing x JOIN thing t ON t.id=x.thing_id WHERE t.kind='pet' AND t.sees<>'held' AND x.sure='told')
                    ORDER BY date IS NULL, replace(date, 'about ', ''), path""")
                if os.path.isfile(os.path.join(s.folder, 'originals', r['path']))]

    def mark(self, o):
        l = o.get('items')
        if not isinstance(l, list) or not l or len(l) > 200 or not all(isinstance(i, str) for i in l):
            raise ValueError
        with self.work.store() as s:
            with s.change('mark pictures with pets') as ch:
                by = self.by(s, o)
                if not by:
                    raise Stop('Say who you are first.')
                if not set(l) <= set(self.unmarked(s)):
                    raise Stop('One of these pictures changed. Reload to see what’s left.')
                write.Writer(s, ch, by, None).do(dict(do='animal', items=l))
            return self.card(s, o)
