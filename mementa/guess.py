"""Who may this face be? Sorts the family by likelihood and says why. A suggestion only: a person decides. Only what comes with Python.

    ranked = Guess(kin, count, born, W).rank(case, people)      -> [(person, score, [reasons])], the likeliest first

What a case says: like {person: how alike the face is to the faces with that name}, here (who is named in the same film or photo), photo (True: one picture, where nobody stands twice),
beside (who is seen in the same moment, so it is somebody else), near {person: in how many other pictures of the same day or occasion}, not_ (who it is not, somebody said),
named (named for this photo in words, and no face there has the name yet),
year, age (with age_off: how far off it can be) and male (what a program reads from the face: weak). All may be missing. count: how often each person is named; born: {person: (first, last possible year)}.
The weights W were learned from faces that people had named, and tried on films that were kept apart. A factor stayed only when it helped (docs/FACES.md)."""
import math

EVEN = .35      # how alike two faces are for the face program: from here on it speaks for the same person
# For somebody of whom no face is known yet, only what is around the face can speak: the closest family in the same picture, the same day, the age, man or woman. Those are the factors "new ..."
NAMES = ('like', 'unlike', 'often', 'unit', 'new', 'else', 'new unit', 'new near', 'new age', 'new sex')
W = dict(zip(NAMES, (1.95, 1.47, -0.24, 1.41, -1.0, 0.7, 1.67, 0.93, 1.29, 0.72)))
NAMED = 4.      # a rule, not learned: the name stands under the picture
lst = lambda l: l[0] if len(l) == 1 else ', '.join(l[:-1]) + ' and ' + l[-1]


class Guess:
    def __init__(self, kin, count=None, born=None, weights=None):
        self.kin, self.count, self.born, self.W, self.U = kin, count or {}, born or {}, {**W, **(weights or {})}, {}

    def unit(self, x):
        """the closest family: {person: what they are of x}"""
        if x not in self.U:
            k = self.kin
            self.U[x] = {**{p: 'sibling' for p in k.siblings(x)}, **{p: 'child' for p in k.children(x)}, **{p: 'parent' for p in k.parents(x)}, **{p: 'partner' for p in k.partners(x)}}
        return self.U[x]

    def features(self, c, x):
        U, like, near = self.unit(x), c.get('like', {}), c.get('near') or {}
        f, s = dict.fromkeys(NAMES, 0.), like.get(x)
        unit = math.log2(1 + sum(p in U for p in c.get('here', ()) if p != x))
        if s is not None:
            f['like'], f['unlike'], f['often'], f['unit'] = max(0., (s - EVEN) * 10), min(0., (s - EVEN) * 10), math.log2(1 + self.count.get(x, 0)), unit
            return f
        f['new'], f['new unit'] = 1., unit
        f['else'] = -max([0., *((v - EVEN) * 10 for v in like.values())])      # somebody else is very like it
        f['new near'] = math.log2(1 + near.get(x, 0) + .5 * sum(near.get(p, 0) > 0 for p in U))
        b, a, y, m, sex = self.born.get(x), c.get('age'), c.get('year'), c.get('male'), self.kin.sex.get(x)
        if b and a is not None and y:
            f['new age'] = -min(3., max(0., y - b[1] - a, a - (y - b[0])) / c.get('age_off', 8))
        if m is not None and sex:
            f['new sex'] = m - .5 if sex == 'M' else .5 - m
        return f

    def why(self, c, x, f):
        """in words, the strongest first"""
        k, W, U, out = self.kin, self.W, self.unit(x), []
        one = lambda p, m, f_, n: m if k.sex.get(p) == 'M' else f_ if k.sex.get(p) == 'F' else n
        if f['like'] > 0:
            out.append((f['like'] * W['like'] + .2, 'the face looks alike' if f['like'] >= .7 else 'the face looks a little alike'))
        u, part = [p for p in c.get('here', ()) if p in U and p != x], []
        for kind, m, f_, n, many in (('parent', 'father', 'mother', 'parent', 'parents'), ('partner', 'husband', 'wife', 'partner', 'partners'), ('child', 'son', 'daughter', 'child', 'children'), ('sibling', 'brother', 'sister', 'sibling', 'brothers and sisters')):
            q = [p for p in u if U[p] == kind]
            s = {one(p, m, f_, None) for p in q}
            if len(q) == 1:
                part.append(one(q[0], m, f_, n))
            elif q:
                part.append(s.pop() + 's' if kind == 'sibling' and len(s) == 1 and None not in s else many)
        if part:
            out.append(((f['unit'] * W['unit'] + f['new unit'] * W['new unit']), f"{one(x, 'his', 'her', 'their')} {lst(part)} {'is' if len(u) == 1 else 'are'} in this {'photo' if c.get('photo') else 'film'}"))
        if x in c.get('named', ()):
            out.append((NAMED, 'is named for this photo, and no face has the name yet'))
        if (c.get('near') or {}).get(x, 0):
            out.append((.1 + f['new near'] * W['new near'], 'in other pictures of that time'))
        if not f['like'] and c.get('age') is not None and f['new'] and out and self.born.get(x):
            out.append((0, 'the age fits' if f['new age'] == 0 else 'the age may not fit') if f['new age'] == 0 or f['new age'] < -.6 else (0, ''))
        return [t for _, t in sorted(out, key=lambda q: -q[0]) if t][:3]

    def rank(self, c, people):
        """those who cannot be it (seen beside it, or somebody said no) come last, without a reason"""
        no = {*c.get('beside', ()), *c.get('not_', ()), *(p for p in (c.get('here', ()) if c.get('photo') else ()) if p not in c.get('named', ()))}
        r = [(x, -99., None) if x in no else (x, sum(self.W[k] * v for k, v in f.items()) + NAMED * (x in c.get('named', ())), f) for x in people for f in (self.features(c, x),)]
        return [(x, s, self.why(c, x, f) if f else []) for x, s, f in sorted(r, key=lambda q: -q[1])]
