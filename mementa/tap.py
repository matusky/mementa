"""Naming faces on an open picture: only for the person who added it. Every face has a box with a name, a name with a question mark, or "Who?".
A tap says who it is; a tap beside the boxes adds a face that the program missed. What was said goes into the archive at once, as one change, and Undo takes it back.
The question mark is the program's, and it is written down nowhere: a name is known only after the person pressed."""
import contextlib, hashlib, json, math, re
from . import accounts, faces, site, waits, who
from .store import Stop, same, short

MAY = ('state', 'photo', 'save', 'undo')
CHANGED = 'The names here were changed somewhere else. Please look again.'


def box(b):
    """left, top, width, height as parts of the picture, as the page sent them"""
    if not isinstance(b, list) or len(b) != 4 or not all(type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 1 for v in b):
        raise Stop('The page sent something that Mementa does not understand.')
    l, t, w, h = (round(v, 4) for v in b)
    if w < .004 or h < .004 or l + w > 1.001 or t + h > 1.001:
        raise Stop('This is no place for a face.')
    return [l, t, w, h]


class Tap:
    def __init__(self, work, account):
        self.work, self.account, self.done = work, account, {}      # done: {picture: [changes of this person since Mementa was started]}

    def by(self, s):
        return s.one('SELECT coalesce((SELECT name FROM person p WHERE p.id=a.person_id), a.name) FROM account a WHERE a.id=?', self.account)[0]

    def here(self, s, o):
        i, mine = o.get('item'), accounts.mine(s, self.account)
        if isinstance(i, str) and i not in mine and s.one("SELECT 1 FROM item WHERE id=? AND sees<>'held'", i):      # the page shows a file once, maybe with the record of somebody else
            i = next((r['id'] for r in same(s.db, i) if r['id'] in mine), None)
        if not isinstance(i, str) or i not in mine:
            raise Stop('This is not here.')
        return i

    def faces(self, s, i):
        """every face of this picture: [{box, who, how, ...}]. how: 'yes' somebody said so, 'maybe' somebody was not sure, 'guess' only the program thinks so, 'none' not in the family, '' nobody yet"""
        out = [dict(box=json.loads(r['box']), who=r['person_id'], how='yes' if r['sure'] == 'told' else 'maybe', row=r['id']) for r in s.all("SELECT * FROM item_person WHERE item_id=? AND role='in' AND box IS NOT NULL AND person_id IN (SELECT id FROM person WHERE sees<>'held') ORDER BY rowid", i)]
        no = [(json.loads(r['box']), r['person_id'], r['id']) for r in s.all('SELECT * FROM not_them WHERE item_id=? ORDER BY rowid', i)]
        out += [dict(box=b, who=None, how='none', none=n) for b, p, n in no if not p]
        found = [f['box'] for f in faces.kept(s, 'boxes').get(i, [])] + [json.loads(r[0]) for r in s.all('SELECT box FROM item_label WHERE item_id=? AND box IS NOT NULL', i)]
        for f in out:      # a person added this face: it can go again
            f['add'] = f['how'] in ('yes', 'maybe') and all(faces.same(f['box'], b) < faces.SAME for b in found)
        free = lambda b: all(faces.same(f['box'], b) < faces.SAME for f in out)
        alike = {}      # the group of a face knows more than the face alone
        for g in faces.waiting(s, {i}):
            for f in g['faces']:
                if f['box'] and free(f['box']):
                    alike[len(out)] = g['alike']
                    out.append(dict(box=f['box'], who=None, how=''))
        for f in faces.kept(s, 'boxes').get(i, []):
            if free(f['box']):
                alike[len(out)] = f['alike']
                out.append(dict(box=f['box'], who=None, how=''))
        for b, p, _ in no:      # a name was taken off here, and no program knows this face
            if p and free(b):
                out.append(dict(box=b, who=None, how=''))
        for k in alike:
            alike[k] = {p: v for p, v in alike[k].items() if not any(q == p and faces.same(b, out[k]['box']) >= faces.SAME for b, q, _ in no)}
        there = {f['who'] for f in out if f['who']} | {r[0] for r in s.all("SELECT id FROM person WHERE sees='held'")}
        for v, k, p in sorted(((alike[k][p], k, p) for k in alike if (p := faces.best(alike[k], there))), key=lambda q: -q[0]):      # nobody stands on two faces
            if p not in there and s.one('SELECT 1 FROM person WHERE id=?', p):
                out[k].update(who=p, how='guess')
                there.add(p)
        for k, a in alike.items():
            out[k]['like'] = [p for p in sorted(a, key=lambda p: -a[p]) if a[p] >= .3][:3]
        return sorted(out, key=lambda f: f['box'][0] + f['box'][2] / 2)

    def mark(self, l):
        """two windows at once: a save says what it has seen"""
        return hashlib.sha256(json.dumps([[f['box'], f['who'], f['how']] for f in l]).encode()).hexdigest()[:12]

    def shown(self, s, i, **more):
        l = self.faces(s, i)
        open_ = {r[0] for r in s.all("SELECT id FROM person WHERE sees<>'held'")}
        return dict(mark=self.mark(l), faces=[{k: f[k] for k in ('box', 'who', 'how', 'like', 'add') if f.get(k) or k == 'how'} for f in l], who=site.who_in(site.who_on(s.db, i), open_), back=bool(self.done.get(i)), **more)

    # ---- what the page may ask for ----
    def state(self, o):
        """the pictures of this person, and everybody of the family, the nearest first"""
        with self.work.store() as s:
            w = who.Who(self.work, self.account)
            w.look(s, {})
            return dict(mine=sorted({w.at.get(i, i) for i in accounts.mine(s, self.account)}), people=[dict(id=p['id'], call=p['call'], full=p['full'], line=p['line'] or p.get('hint') or '', also=p['also'], pic=p['pics'][-1][0] if p['pics'] else None) for p in w.people()])

    def photo(self, o):
        with self.work.store() as s:
            return self.shown(s, self.here(s, o))

    def save(self, o):
        do, person, name = o.get('do'), o.get('person'), o.get('name')
        if do not in ('name', 'none', 'off', 'gone', 'right') or (do == 'name') != (bool(person) != bool(name)) or do != 'name' and (person or name):
            raise Stop('The page sent something that Mementa does not understand.')
        with self.work.store() as s:
            i, by, new = self.here(s, o), self.by(s), None
            l = self.faces(s, i)
            if o.get('mark') != self.mark(l):
                return self.shown(s, i, wrong=CHANGED)
            b = None if do == 'right' else box(o.get('box'))
            people = {r['id']: r['name'] for r in s.all("SELECT id, name FROM person WHERE sees<>'held' OR id IN (SELECT id FROM waits_person WHERE account_id=?)", self.account)}      # also somebody that this person named on a photo that still waits
            if person and person not in people:
                raise Stop('This person is not here any more.')
            if name:
                name = short(name, 60)
                if not re.search(r'[^\W\d_]', name) or re.search(r'[\x00-\x1f\x7f<>]', name):
                    raise Stop('Please type a name.')
                hit = [p for p, n in people.items() if n.casefold() == name.casefold()] or [p for p in {r['person_id'] for r in s.all('SELECT person_id, name FROM other_name') if r['name'].casefold() == name.casefold()} if p in people]
                if len(hit) > 1:
                    raise Stop(f'{len(hit)} people are called {name}. Choose one from the list.')
                person = hit[0] if hit else None
            if do == 'name' and not person:      # a change of its own: when somebody else has the name by then, Undo takes back only the face
                with s.change(f'{by} added somebody: {name}') as ch:
                    person = new = ch.add('person', name=name, said_by=by)
                    made = ch.id
            with s.change(f'{by} named faces on a picture') as ch:
                if do == 'right':
                    for f in l:
                        if f['how'] in ('guess', 'maybe'):
                            self.name(ch, s, i, f, f['box'], f['who'], by)
                else:
                    f = max(l, key=lambda f: faces.same(f['box'], b), default=None)
                    f = f if f and faces.same(f['box'], b) >= faces.SAME else None
                    if do == 'name':
                        self.name(ch, s, i, f, f['box'] if f else b, person, by)
                    elif f:
                        self.clear(ch, s, i, f)
                        if do == 'none':
                            ch.add('not_them', item_id=i, box=json.dumps(f['box']), said_by=by)
                        if do == 'off' and f['who']:      # the program must not ask for this name again
                            ch.add('not_them', item_id=i, box=json.dumps(f['box']), person_id=f['who'], said_by=by)
                waits.settle(ch)      # this photo is open, so who is on it is too
                number, wrote = ch.id, ch.seq
            if wrote:
                self.done.setdefault(i, []).append((number, made if new else None))
                self.work.dirty.set()
            return self.shown(s, i, **(dict(new=dict(id=new, call=name, full=name, line='', also=[], pic=None)) if new else {}))

    def name(self, ch, s, i, f, b, person, by):
        """this face is this person. Nobody stands on two faces: another face with the name has none again"""
        if f:
            self.clear(ch, s, i, f, but=person)
        r = s.one("SELECT * FROM item_person WHERE item_id=? AND person_id=? AND role='in'", i, person)
        new = dict(box=json.dumps(b), sure='told', said_by=by)
        ch.set('item_person', r['id'], **new) if r else ch.add('item_person', item_id=i, person_id=person, role='in', **new)
        for x in s.all('SELECT * FROM not_them WHERE item_id=? AND person_id=?', i, person):
            if faces.same(json.loads(x['box']), b) >= faces.SAME:
                ch.take_out('not_them', x['id'])
        faces.unlabel(ch, s, i, b)

    def clear(self, ch, s, i, f, but=None):
        if f.get('row') and f['who'] != but:
            ch.take_out('item_person', f['row'])
        if f.get('none'):
            ch.take_out('not_them', f['none'])
        faces.unlabel(ch, s, i, f['box'])

    def undo(self, o):
        with self.work.store() as s:
            i = self.here(s, o)
            l = self.done.get(i)
            if not l:
                raise Stop('There is nothing to take back here.')
            number, made = l[-1]
            s.undo(number)
            l.pop()
            if made:
                with contextlib.suppress(Stop):      # somebody on another photo has this name too
                    s.undo(made)
            self.work.dirty.set()
            return self.shown(s, i)
