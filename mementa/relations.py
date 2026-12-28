"""How two people are related, in plain English, and what one calls the other. It knows no database: give it who is whose parent and partner.

    kin = Kin(parents=[(child, parent)], partners=[(a, b)], sex={id: 'M' or 'F'}, told=[(a, 'cousin', b)])
    kin.word(me, x)   'uncle by marriage'          None when nothing is known
    kin.line(me, x)   "Aunt Rosa's husband"        for the small line under a name
    kin.call(me, x)   'Uncle Max'                  what `me` calls x

told: "a is the cousin of b", when nobody knows the people in between. Nothing is invented for them.
own: a person's own word always goes first: {(me, x): 'Grandpa Joe'}. first and full: the names of everybody."""
import collections, re

# what somebody can be of somebody else: steps up to the common forebear, steps down from there, man or woman. None: joined by marriage, or no relative
WORDS = {'mother': (1, 0, 'F'), 'father': (1, 0, 'M'), 'parent': (1, 0, None), 'daughter': (0, 1, 'F'), 'son': (0, 1, 'M'), 'child': (0, 1, None),
         'wife': (None, None, 'F'), 'husband': (None, None, 'M'), 'partner': (None, None, None),
         'sister': (1, 1, 'F'), 'brother': (1, 1, 'M'), 'grandmother': (2, 0, 'F'), 'grandfather': (2, 0, 'M'), 'granddaughter': (0, 2, 'F'), 'grandson': (0, 2, 'M'),
         'aunt': (2, 1, 'F'), 'uncle': (2, 1, 'M'), 'niece': (1, 2, 'F'), 'nephew': (1, 2, 'M'), 'cousin': (2, 2, None), 'friend': (None, None, None), 'neighbor': (None, None, None)}
TITLE = re.compile(r"(uncle|aunt|auntie|grand\w+|granny|nana|mr|mrs|dr)\b|.*'s ", re.I)      # a name that is a word for somebody already: "Uncle Will", "Rosa's grandfather"
PARTNER, NO_KIN = ('wife', 'husband', 'partner'), ('friend', 'neighbor')
by = lambda sex, m, f, n: m if sex == 'M' else f if sex == 'F' else n
NTH = {2: 'first', 3: 'second', 4: 'third', 5: 'fourth', 6: 'fifth'}


def great(n):
    return 'great-' * n if n < 4 else f'{n}-times-great-'


def blood_word(up, down, sex=None, half=False):
    """up steps to the common forebear, down steps from there"""
    if up == down == 0:
        return 'self'
    if down == 0:
        return by(sex, 'father', 'mother', 'parent') if up == 1 else great(up - 2) + by(sex, 'grandfather', 'grandmother', 'grandparent')
    if up == 0:
        return by(sex, 'son', 'daughter', 'child') if down == 1 else great(down - 2) + by(sex, 'grandson', 'granddaughter', 'grandchild')
    if up == 1:
        if down == 1:
            return by(sex, 'half-brother', 'half-sister', 'half-brother or half-sister') if half else by(sex, 'brother', 'sister', 'brother or sister')
        return great(down - 2) + by(sex, 'nephew', 'niece', 'niece or nephew')
    if down == 1:
        return great(up - 2) + by(sex, 'uncle', 'aunt', 'aunt or uncle')
    if up == down:
        return NTH.get(up, 'distant') + ' cousin'
    cousin = 'cousin' if min(up, down) == 2 else NTH.get(min(up, down), 'distant') + ' cousin'
    return None if up > down else f"{cousin}'s {blood_word(0, down - up, sex)}"      # a parent's cousin needs the parent: Kin.word


class Way:
    """from `me` to x. up and down; first: the ones that are known on the way up; last: on the way down; told: a step that somebody told"""
    def __init__(self, up, down, first, last, told=False):
        self.up, self.down, self.first, self.last, self.told = up, down, first, last, told


class Kin:
    def __init__(self, parents=(), partners=(), sex=None, told=(), own=None, first=None, full=None):
        self.P, self.C, self.S = (collections.defaultdict(list) for _ in range(3))
        for c, p in parents:
            if p not in self.P[c] and p != c:
                self.P[c].append(p)
                self.C[p].append(c)
        for a, b in partners:
            if a != b and b not in self.S[a]:
                self.S[a].append(b)
                self.S[b].append(a)
        self.sex, self.told = dict(sex or {}), [t for t in told if t[1] in WORDS]
        self.own, self.first, self.full, self._up = own or {}, first or {}, full or {}, {}

    # ---- the family around somebody ----
    def parents(self, x): return list(self.P.get(x, ()))
    def children(self, x): return list(self.C.get(x, ()))
    def partners(self, x): return list(self.S.get(x, ()))
    def siblings(self, x): return list(dict.fromkeys(c for p in self.parents(x) for c in self.children(p) if c != x))

    def up(self, x):
        """every forebear: {id: the people from x to him, both with}"""
        if x not in self._up:
            out, todo = {x: [x]}, [x]
            while todo:
                y = todo.pop(0)
                for p in self.parents(y):
                    if p not in out:
                        out[p] = out[y] + [p]
                        todo.append(p)
            self._up[x] = out
        return self._up[x]

    def _tree(self, a, b):
        A, B = self.up(a), self.up(b)
        c = min((q for q in A if q in B), key=lambda q: (len(A[q]) + len(B[q]), len(A[q])), default=None)
        return Way(len(A[c]) - 1, len(B[c]) - 1, A[c], B[c][::-1]) if c is not None else None

    def way(self, me, x):
        """by blood, the shortest; over at most one step that somebody only told"""
        w = self._tree(me, x)
        if w:
            return w
        best = None
        for a, word, b in self.told:
            u, d, _ = WORDS[word]
            if u is None:
                continue
            for p, q, u2, d2 in ((b, a, u, d), (a, b, d, u)):
                f, t = self._tree(me, p), self._tree(q, x)
                if not f or not t or (f.down and u2) or (f.down + d2 and t.up):
                    continue      # not clear: the cousin of a cousin can be a brother
                w = Way(f.up + u2 + t.up, f.down + d2 + t.down, f.first, t.last, True)
                if not best or w.up + w.down < best.up + best.down:
                    best = w
        return best

    def half(self, a, b):
        A, B = self.parents(a), self.parents(b)
        return len(A) > 1 and len(B) > 1 and len(set(A) & set(B)) == 1

    # ---- names ----
    def call(self, me, x):
        """what `me` calls x: the own word, or made from what is known. A name alone where nothing is known"""
        if (me, x) in self.own:
            return self.own[me, x]
        k, w = self.kind(me, x)
        first, full = self.first.get(x) or self.full.get(x) or '', self.full.get(x) or self.first.get(x) or ''
        if TITLE.match(full):
            return full
        if k in ('blood', 'married') and w.down == 1 and w.up in (2, 3):
            t = by(self.sex.get(x), 'Uncle ', 'Aunt ', '')
            return t + first
        if k in ('self', 'partner', 'step-sibling', 'step-child') or k in ('blood', 'married') and w.down and (w.down > 1 or w.up < 2):
            return first
        if k == 'by partner' and w.down and w.up < 2:
            return first
        return full

    def asks(self, me, x):
        """only `me` knows the word: a parent, a grandparent, the parents of the partner"""
        k, w = self.kind(me, x)
        return (me, x) not in self.own and (k in ('blood', 'by partner') and w.down == 0 and w.up in (1, 2) or k == 'step-parent')

    # ---- how ----
    def kind(self, me, x):
        """-> (kind, way). blood | partner | married (the partner of a blood relative) | by partner (a blood relative of the partner) | step-parent | step-sibling | step-child | far | None"""
        if me is None or x is None:
            return None, None
        if me == x:
            return 'self', Way(0, 0, [me], [x])
        w = self.way(me, x)
        if w:
            return 'blood', w
        if x in self.partners(me) or any(t[1] in PARTNER and {t[0], t[2]} == {me, x} for t in self.told):
            return 'partner', None
        for p in self.parents(me):
            if x in self.partners(p):
                return 'step-parent', Way(1, 0, [me, p], [p])
        near = lambda l: min(l, key=lambda w: w.up + w.down, default=None)
        w = near([v for r in self.partners(x) if (v := self.way(me, r)) and v.last[-1:] == [r]])
        if w:
            return 'married', w
        w = near([v for s in self.partners(me) if (v := self.way(s, x))])
        if w:
            return ('step-child' if (w.up, w.down) == (0, 1) else 'by partner'), w
        for p in self.parents(me):
            for s in self.partners(p):
                if x in self.children(s):
                    return 'step-sibling', Way(1, 1, [me, p, s], [s, x])
        for q in [me, *self.up(me)][1:] + self.children(me) + self.siblings(me):      # the family of somebody who married in
            for s in self.partners(q):
                w = self.way(s, x)
                if w and w.up + w.down <= 2:
                    return 'far', (q, s, w)
        return None, None

    def _parent(self, w):
        return blood_word(1, 0, self.sex.get(w.first[1])) if len(w.first) > 1 else None

    def _blood(self, w, sex, half=False):
        """the word; for a cousin of a parent the parent goes along"""
        if w.up > w.down >= 2:
            k = w.up - w.down
            c = 'cousin' if w.down == 2 else NTH.get(w.down, 'distant') + ' cousin'
            who = self.sex.get(w.first[k]) if len(w.first) > k else None
            return f'{blood_word(k, 0, who)}\'s {c}'
        return blood_word(w.up, w.down, sex, half)

    def word(self, me, x):
        k, w = self.kind(me, x)
        s = self.sex.get(x)
        if k is None:
            return next((t[1] for t in self.told if t[1] in NO_KIN and t[0] == x and t[2] == me), None)
        if k == 'self':
            return 'self'
        spouse = by(s, 'husband', 'wife', 'partner')
        if k == 'blood':
            return self._blood(w, s, (w.up, w.down) == (1, 1) and self.half(me, x))
        if k == 'partner':
            return spouse
        if k == 'step-parent':      # when one parent is not known, this may be the one
            return by(s, 'stepfather', 'stepmother', 'step-parent') if len(self.parents(me)) > 1 else f"{self._parent(w)}'s {spouse}"
        if k == 'step-sibling':
            return by(s, 'stepbrother', 'stepsister', 'stepbrother or stepsister')
        mine = lambda q: blood_word(w.up, w.down, q)
        if k == 'married':
            if (w.up, w.down) in ((0, 1), (1, 1)):
                return by(s, 'son', 'daughter', 'child') + '-in-law' if w.up == 0 else by(s, 'brother-in-law', 'sister-in-law', 'brother-in-law or sister-in-law')
            if w.down == 1:
                return f'{mine(s)} by marriage'
            return f"{self._blood(w, self.sex.get(w.last[-1]))}'s {spouse}"
        my = by(self.sex.get(w.first[0]) if k != 'far' else None, 'husband', 'wife', 'partner')
        if k == 'step-child':
            return by(s, 'stepson', 'stepdaughter', 'stepchild') if len(self.parents(x)) > 1 else f"{my}'s {mine(s)}"
        if k == 'by partner':
            if w.down == 0 and w.up == 1:
                return by(s, 'father', 'mother', 'parent') + '-in-law'
            if (w.up, w.down) == (1, 1):
                return by(s, 'brother-in-law', 'sister-in-law', 'brother-in-law or sister-in-law')
            return f"{my}'s {self._blood(w, s)}"
        q, p, v = w
        return f"{self.word(me, q)}'s {by(self.sex.get(p), 'husband', 'wife', 'partner')}'s {self._blood(v, s)}"

    def line(self, me, x):
        """the small line: how x and `me` are related, over somebody whom `me` knows. None when nothing is known"""
        k, w = self.kind(me, x)
        s, word = self.sex.get(x), self.word(me, x)
        if word is None:
            return None
        if k == 'self':
            return 'you'
        if k == 'blood':
            if w.up >= 2 and w.down < w.up:
                return f"your {self._parent(w)}'s {self._blood(Way(w.up - 1, w.down, w.first[1:], w.last), s)}".replace('first ', '') if len(w.first) > 1 else f'your {word}'
            if w.down >= 2:
                p = w.last[-2] if len(w.last) > 1 else None
                child = blood_word(0, 1, s)
                if p is None or p == me:
                    return f'your {word.replace("first ", "")}'
                if w.down > w.up >= 2:
                    return f"your {self._blood(Way(w.up, w.down - 1, w.first, w.last[:-1]), self.sex.get(p)).replace('first ', '')} {self.call(me, p)}'s {child}"
                return f"your {word.replace('first ', '')}, {self.call(me, p)}'s {child}"
            return f'your {word}'
        spouse = by(s, 'husband', 'wife', 'partner')
        if k == 'married':
            return f"{self.call(me, w.last[-1])}'s {spouse}"
        if k == 'step-parent':
            return f"{'your ' + word + ', ' if word.startswith('step') else ''}{self.call(me, w.first[1])}'s {spouse}"
        if k == 'far':
            return f"{self.call(me, w[1])}'s {self._blood(w[2], s)}"
        if k == 'by partner':
            return f"your {by(self.sex.get(w.first[0]), 'husband', 'wife', 'partner')}'s {self._blood(w, s, False)}".replace('first ', '')
        return f'your {word}'
