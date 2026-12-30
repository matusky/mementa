"""Where was this taken, 3 of 3: which places are sure, how large the house is, where its walls are. Only arithmetic (numpy).
Started by mementa/where.py. With `sizes` it makes plan.json; without, it makes look.json for the page on which a person clicks the known sizes."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import job, tell
import numpy as np
from where_rival import against

J = job()
OUT = J['out']
BIN = .10      # metres along a wall
SURE, ABOUT = (.25, 4), (.75, 10)      # two answers agree within so many metres and degrees
FIT = .03      # two known sizes that differ by more stop the plan
FEW = 150      # fewer marks are no place: a photo of another house once got two answers that agreed, on 67. The weakest right dot in four made-up houses had 387


def load(name):
    with open(f'{OUT}/{name}', encoding='utf-8') as f:
        return json.load(f)


def save(name, x):
    with open(f'{OUT}/{name}.new', 'w', encoding='utf-8') as f:
        json.dump(x, f, ensure_ascii=False)
    os.replace(f'{OUT}/{name}.new', f'{OUT}/{name}')


angle = lambda A, B: float(np.degrees(np.arccos(np.clip((np.trace(A @ B.T) - 1) / 2, -1, 1))))
long = lambda m: f'{round(m / .0254)} inches ({m * 100:.0f} cm)'
between = lambda a, b: float(np.degrees(np.arccos(np.clip(a @ b, -1, 1))))

# ---- the two answers -------------------------------------------------------------------------


def fit(B, A, RB, RA):
    """size, turn and shift that lay the cameras B on the cameras A; wrong ones lose their weight"""
    Rs = np.array([a.T @ b for a, b in zip(RA, RB)])
    good = lambda q: np.array([angle(q, r) < 5 for r in Rs])
    ok = good(max(Rs, key=lambda q: good(q).sum()))
    U, _, V = np.linalg.svd(Rs[ok].mean(0))
    R = U @ np.diag([1, 1, np.linalg.det(U @ V)]) @ V
    X, W, size = B @ R.T, ok * 1., np.median(np.linalg.norm(A - np.median(A, 0), axis=1))
    for _ in range(80):
        w = W / W.sum()
        a, x = w @ A, w @ X
        s = (w[:, None] * (A - a) * (X - x)).sum() / (w[:, None] * (X - x) ** 2).sum()
        t = a - s * x
        W = ok / np.maximum(np.linalg.norm(s * X + t - A, axis=1), .01 * size)
    return s, R, t


def second(C, checks):
    """a second answer for each photo, from a house that the photos of the OTHER days gave"""
    out = {}
    for c in checks:
        both = [n for n in c['cameras'] if n in C]
        if len(both) < 5:
            continue
        Q = c['cameras']
        s, R, t = fit(np.array([Q[n]['C'] for n in both]), np.array([C[n]['C'] for n in both]), [np.array(Q[n]['R']) for n in both], [C[n]['R'] for n in both])
        for n, g in c['found'].items():
            out[n] = (s * R @ np.array(g['C']) + t, np.array(g['R']) @ R.T)
    return out

# ---- upright, along the walls, and metres ----------------------------------------------------


def up_of(R):
    """most people hold a camera level: up is what the sideways lines of all the photos stand square to"""
    X, g, W = np.array([r[0] for r in R]), np.mean([-r[1] for r in R], 0), np.ones(len(R))
    for _ in range(30):
        _, v = np.linalg.eigh((X * W[:, None]).T @ X)
        W = 1 / (1 + (X @ v[:, 0] / .05) ** 2)
    return v[:, 0] * np.sign(v[:, 0] @ g)


def floor_of(P, u):
    """the lowest large level piece: many points at one height, and hardly anything under it"""
    h = P @ u
    tol, g, low, best = (np.percentile(h, 98) - np.percentile(h, 2)) * .006, np.random.default_rng(0), P[h < np.percentile(h, 45)], (0, None, None)
    for _ in range(4000):
        a, b, c = low[g.choice(len(low), 3, replace=False)]
        n = np.cross(b - a, c - a)
        l = np.linalg.norm(n)
        if l < 1e-9 or abs(n @ u) / l < np.cos(np.radians(6)):
            continue
        n = n / l * np.sign(n @ u)
        d = (low - a) @ n
        k = (abs(d) < tol).sum() - 2 * (d < -4 * tol).sum()
        if k > best[0]:
            best = (k, n, a)
    if best[1] is None:
        return u, np.percentile(P, 2, axis=0)
    _, n, a = best
    for _ in range(6):
        near = low[abs((low - a) @ n) < tol]
        a = near.mean(0)
        m = np.linalg.svd(near - a)[2][2]
        n = m * np.sign(m @ u)
    return n, a


def along_walls(q, high):
    """turn about "up" until the points crowd on the fewest lines"""
    x = q[:, [0, 2]] / high * 1.5
    x = x[np.unique((q / high * 1.5 / .04).astype(int), axis=0, return_index=True)[1]]      # one point for each small cube, so that a rich carpet does not win

    def crowd(t, s):
        z, out = x @ np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]]), 0
        for k in (0, 1):
            h = np.histogram(z[:, k], np.arange(z[:, k].min(), z[:, k].max() + s, s))[0].astype(float)
            out += (h * np.log(h + 1)).sum()
        return out
    A = np.radians(np.arange(0, 90, .25))
    A = A[np.argmax([crowd(a, .03) for a in A])] + np.radians(np.arange(-.5, .501, .02))
    return A[np.argmax([crowd(a, .015) for a in A])]


def ray(c, w, h, xy):
    """the line of sight through one point of a photo; the lens bends it a little"""
    u = v = (np.array(xy, float) - [w / 2, h / 2]) / c['f']
    for _ in range(20):
        v = u / (1 + c['k'] * (v @ v))
    d = np.append(v, 1) @ c['R']
    return d / np.linalg.norm(d)


def onto(c, w, h, X):
    p = c['R'] @ (X - c['C'])
    v = p[:2] / p[2]
    return v * (1 + c['k'] * (v @ v)) * c['f'] + [w / 2, h / 2]


def meet(C, E, clicks):
    """the point where the lines of sight meet, the widest angle between them, and by how many points of the photo they miss it"""
    O, D = np.array([C[n]['C'] for n in clicks]), [ray(C[n], E[n]['w'], E[n]['h'], xy) for n, xy in clicks.items()]
    M = [np.eye(3) - np.outer(d, d) for d in D]
    wide = max(between(a, b) for a in D for b in D)
    if wide < .5:
        return None, wide, 999
    X = np.linalg.solve(sum(M), sum(m @ o for m, o in zip(M, O)))
    return X, wide, max(float(np.linalg.norm(onto(C[n], E[n]['w'], E[n]['h'], X) - xy)) for n, xy in clicks.items())


def measured(C, E, sizes):
    """each known size in units of the solver. A size whose clicks do not fit together is sent back"""
    out = []
    for z in sizes:
        ends = [{n: v for n, v in z[e].items() if n in C} for e in 'ab']
        if min(map(len, ends)) < 2:
            if z.get('old'):
                continue
            return None, dict(wrong=f'“{z["name"]}” needs both ends in two photos.')
        (A, wa, ma), (B, wb, mb) = (meet(C, E, e) for e in ends)
        if min(wa, wb) < 4:
            return None, dict(wrong=f'The two photos of “{z["name"]}” were taken from almost the same spot. Choose one from farther away.')
        if max(ma, mb) > 12:
            return None, dict(wrong=f'The marks of “{z["name"]}” do not fit together. Is it the same end in both photos? If it is, one of the two photos has a wrong place, and there is no plan. Mark it again. Another object does not settle it.', disagree=[z['name']])
        out.append(dict(name=z['name'], known=z['metres'], units=float(np.linalg.norm(A - B)), angle=round(min(wa, wb), 1), miss=round(max(ma, mb), 1)))
    return out, None

# ---- rooms: what the cameras could see THROUGH, and where their sight ended -------------------
# A line of sight from a camera to a found point passes through empty air. A wall is a line in the plan that almost no
# sight crosses, except in short stretches: the doors and windows. Nothing is drawn where nothing was seen.


def peaks(v, other, y, step=.02):
    """where points crowd on one line, counted once for each spot, so that one rich picture on the wall does not win"""
    lo, hi = np.percentile(v, .3) - .3, np.percentile(v, 99.7) + .3
    k, n = ((v - lo) / step).astype(int), int((hi - lo) / step) + 2
    ok = (k >= 0) & (k < n)
    spot = {t for t in zip(k[ok].tolist(), (other[ok] / .15).astype(int).tolist(), (y[ok] / .15).astype(int).tolist())}
    g = np.convolve(np.bincount([a for a, _, _ in spot], minlength=n).astype(float), [.5, 1, 1, 1, .5], 'same')
    r, near = int(.4 / step), np.zeros(n)
    for i in range(n):
        near[i] = np.median(g[max(0, i - r):i + r + 1])
    top = [i for i in range(n) if g[i] >= 8 and g[i] == g[max(0, i - 3):i + 4].max()]
    out = []
    for i in sorted(top, key=lambda i: -(g[i] - near[i]) / np.sqrt(near[i] + 4))[:60]:
        c = max(0, i - 2)
        w = g[c:i + 3]
        p = float(lo + ((np.arange(c, c + len(w)) + .5) * w).sum() / w.sum() * step)
        if all(abs(p - q) > .05 for q in out):
            out.append(p)
    return sorted(out)


class Line:
    """one line in the plan (x = p or z = p): where sights cross it, and where they end on it, from the smaller side and from the larger"""
    def __init__(s, ax, p, A, B, lo, n):
        o, a, b, s.p = 2 - ax, A[:, ax], B[:, ax], p
        m = ((a < p - .06) & (b > p + .06)) | ((a > p + .06) & (b < p - .06))
        f = (p - a[m]) / (b[m] - a[m])
        C = A[m] + f[:, None] * (B[m] - A[m])
        C = C[(C[:, 1] > .05) & (C[:, 1] < 2.3)]
        s.open, s.low = s.sum(C[:, o], lo, n, 4), s.sum(C[C[:, 1] < .45, o], lo, n, 2)      # low: under the height of a window sill
        e = (abs(b - p) < .035) & (B[:, 1] > .1)
        s.end = [s.sum(B[e & ((p - a) * side > .1), o], lo, n, 2) for side in (1, -1)]

    def sum(s, v, lo, n, least):
        k = ((v - lo) / BIN).astype(int)
        return np.r_[0, np.cumsum(np.bincount(k[(k >= 0) & (k < n)], minlength=n) >= least)]

    def quality(s, i, j, side):
        """the share of the stretch that no sight crosses, the share of it where sights end, and the share that no sight crosses low"""
        n, e = max(1, j - i), s.end[0 if side > 0 else 1]
        return 1 - (s.open[j] - s.open[i]) / n, (e[j] - e[i]) / n, 1 - (s.low[j] - s.low[i]) / n


def rooms(X, A, B, C):
    m = (X[:, 1] > .1) & (X[:, 1] < 2.6) & (np.min(np.linalg.norm(X[:, None, [0, 2]] - C[None, ::3, [0, 2]], axis=2), 1) < 5.)
    if m.sum() < 200:
        return []
    LX, LZ = peaks(X[m, 0], X[m, 2], X[m, 1]), peaks(X[m, 2], X[m, 0], X[m, 1])
    if len(LX) < 2 or len(LZ) < 2:
        return []
    lo = np.array([min(LX), min(LZ)]) - .5
    n = ((np.array([max(LX), max(LZ)]) + .5 - lo) // BIN + 1).astype(int)
    ix = lambda p, k: int(round((p - lo[k]) / BIN))
    free, f = np.zeros(n + 2), np.random.default_rng(0).random((len(A), 12))      # floor over which a sight passes
    for k in range(12):
        i = (((A + f[:, k:k + 1] * (B - A))[:, [0, 2]] - lo) / BIN).astype(int)
        g = ((i >= 0) & (i < n)).all(1)
        np.add.at(free, (i[g, 0], i[g, 1]), 1)
    S = np.cumsum(np.cumsum(np.pad((free[:n[0], :n[1]] >= 2).astype(float), ((1, 0), (1, 0))), 0), 1)
    shut = lambda e: e[0] >= .5 or e[0] >= .15 and e[2] >= .85      # the second: a wall that is mostly window. Nobody sees through it below the sill
    wall = lambda e: e[0][0] > .55 and max(e[0][1], e[1][1]) > .12
    out = []

    def table(L, k, other):
        """T[p][i][j]: line p over the stretch between the crossing lines i and j, seen from the smaller and from the larger side"""
        e = [ix(v, k) for v in other]
        return [[[(q.quality(e[i], e[j], 1), q.quality(e[i], e[j], -1)) if j > i else None for j in range(len(other))] for i in range(len(other))] for q in L]

    def find(LX, LZ, backs):
        """every four lines that could be a room. backs: (axis, number of the line, which side of the room): the stretch that the lending room covers. Walls that were only seen from the next room"""
        TX, TZ = table([Line(0, p, A, B, lo[1], n[1]) for p in LX], 1, LZ), table([Line(2, p, A, B, lo[0], n[0]) for p in LZ], 0, LX)
        ok = lambda e, *k: shut(e) and (e[1] >= .12 or k in backs)
        cand = []
        for c in range(len(LZ)):
            for d in range(c + 1, len(LZ)):
                if not 1.2 < LZ[d] - LZ[c] < 12:
                    continue
                left, right = ([a for a in range(len(LX)) if ok(TX[a][c][d][s], 0, a, s)] for s in (1, 0))
                mid = [k for k in range(len(LX)) if wall(TX[k][c][d])]
                for a in left:
                    for b in right:
                        if not 1.2 < LX[b] - LX[a] < 12 or not ok(TZ[c][a][b][1], 2, c, 1) or not ok(TZ[d][a][b][0], 2, d, 0):
                            continue
                        lent = [k for k in ((0, a, 1), (0, b, 0), (2, c, 1), (2, d, 0)) if k in backs]
                        stretch = {0: (LZ[c], LZ[d]), 2: (LX[a], LX[b])}
                        beside = all(min(backs[k][1], stretch[k[0]][1]) - max(backs[k][0], stretch[k[0]][0]) >= .6 * (stretch[k[0]][1] - stretch[k[0]][0]) for k in lent)      # not somewhere along the same line
                        if len(lent) > 1 or not beside or any(LX[a] + .7 < LX[k] < LX[b] - .7 for k in mid) or any(LZ[c] + .7 < LZ[k] < LZ[d] - .7 and wall(TZ[k][a][b]) for k in range(c + 1, d)):
                            continue
                        i0, i1, j0, j1 = ix(LX[a], 0), ix(LX[b], 0), ix(LZ[c], 1), ix(LZ[d], 1)
                        air = (S[i1, j1] - S[i0, j1] - S[i1, j0] + S[i0, j0]) / max(1, (i1 - i0) * (j1 - j0))
                        inside = int(((C[:, 0] > LX[a]) & (C[:, 0] < LX[b]) & (C[:, 2] > LZ[c]) & (C[:, 2] < LZ[d])).sum())
                        E = [TX[a][c][d][1], TX[b][c][d][0], TZ[c][a][b][1], TZ[d][a][b][0]]
                        glass = any(e[0] < .5 for e in E)      # with few cameras in the room, "nobody sees through it" means only that nobody looked
                        if air < .5 or inside < (8 if glass else 2 if lent else 1) or glass and lent:
                            continue
                        cand.append((np.mean([max(.5, e[0]) * (.3 + .7 * min(1, e[1] / .5)) for e in E]) + .15 * air + .02 * np.log((LX[b] - LX[a]) * (LZ[d] - LZ[c])) + .05 * min(1, inside / 5),
                                     dict(x0=LX[a], x1=LX[b], z0=LZ[c], z1=LZ[d], cameras=inside, back=[{(0, 1): 'x0', (0, 0): 'x1', (2, 1): 'z0', (2, 0): 'z1'}[k[0], k[2]] for k in lent])))
        for _, r in sorted(cand, key=lambda c: -c[0]):
            area = lambda q: (q['x1'] - q['x0']) * (q['z1'] - q['z0'])
            if all(max(0, min(r['x1'], q['x1']) - max(r['x0'], q['x0'])) * max(0, min(r['z1'], q['z1']) - max(r['z0'], q['z0'])) < .06 * min(area(r), area(q)) for q in out):
                out.append(r)
    find(LX, LZ, {})
    # A room of which few photos exist often lacks one wall: nobody stood with the back to the window and took the door. When the next room
    # shows the other side of that wall, the wall is there, about 12 cm further. One such wall for a room at most, and the page says so.
    for _ in range(2):
        before, both, backs = len(out), [], {}
        for ax, L, lo_, hi_ in ((0, LX, 'x0', 'x1'), (2, LZ, 'z0', 'z1')):
            # the high wall of a room is the back of a low wall (1: the new room begins there), and the other way round
            l = sorted([(p, None, None) for p in L] + [(r[lo_] - .12, 0, r) for r in out] + [(r[hi_] + .12, 1, r) for r in out], key=lambda t: t[0])
            both.append([p for p, _, _ in l])
            backs.update({(ax, i, side): (r['z0'], r['z1']) if ax == 0 else (r['x0'], r['x1']) for i, (_, side, r) in enumerate(l) if side is not None})
        if out:
            find(*both, backs)
        if len(out) == before:
            break
    return out


def exact(v, inside, p, out):
    """the wall itself: pictures and door frames stand before it, so take the outermost line where points still crowd"""
    d = (v[inside] - p) * out
    h, e = np.histogram(d, np.arange(-.05, .0601, .01))
    h = np.convolve(h, [1, 1, 1], 'same')
    ok = np.flatnonzero(h >= max(12, .12 * h.max()))
    if not len(ok):
        return float(p)
    c = e[ok[-1]] + .005
    return float(p + out * np.median(d[abs(d - c) < .015]))


def gaps(ax, p, lo, hi, A, B):
    """short stretches of a wall that sights pass through: the doors and windows"""
    o, a, b = 2 - ax, A[:, ax], B[:, ax]
    m = ((a < p - .10) & (b > p + .10)) | ((a > p + .10) & (b < p - .10))
    f = (p - a[m]) / (b[m] - a[m])
    C = (A[m] + f[:, None] * (B[m] - A[m]))[:, [o, 1]]
    C = C[(C[:, 0] > lo + .03) & (C[:, 0] < hi - .03) & (C[:, 1] > 0) & (C[:, 1] < 2.45)]
    if len(C) < 12:
        return []
    h = np.histogram(C[:, 0], np.arange(lo, hi + .05, .05))[0]
    on, out, i = h >= max(3, .02 * h.max()), [], 0
    while i < len(on):
        if on[i]:
            j = i
            while j + 1 < len(on) and (on[j + 1] or on[j + 2:j + 3].any()):
                j += 1
            c = C[(C[:, 0] >= lo + .05 * i - .05) & (C[:, 0] <= lo + .05 * (j + 1) + .05)]
            if .05 * (j + 1 - i) >= .35 and len(c) >= 25:
                x, y, k = np.sort(c[:, 0]), np.sort(c[:, 1]), max(2, int(.004 * len(c)))
                if y[-1 - k] - y[k] >= .3:
                    out.append(dict(axis='x' if ax == 0 else 'z', at=p, u0=float(x[k]), u1=float(x[-1 - k]), kind='door' if y[k] < .45 else 'window'))
            i = j
        i += 1
    return out


def draw(X, A, B, C):
    """the rooms with their exact walls, and the openings; a door that shows in the wall of both rooms is one door"""
    R, O = rooms(X, A, B, C), []
    for k, r in enumerate(R):
        m = (X[:, 0] > r['x0'] - .1) & (X[:, 0] < r['x1'] + .1) & (X[:, 2] > r['z0'] - .1) & (X[:, 2] < r['z1'] + .1) & (X[:, 1] > .1)
        for e, ax, o in (('x0', 0, -1), ('x1', 0, 1), ('z0', 2, -1), ('z1', 2, 1)):
            if e not in r['back']:
                r[e] = exact(X[:, ax], m, r[e], o)
        for e, ax, lo, hi in (('x0', 0, 'z0', 'z1'), ('x1', 0, 'z0', 'z1'), ('z0', 2, 'x0', 'x1'), ('z1', 2, 'x0', 'x1')):
            O += [dict(g, room=k) for g in gaps(ax, r[e], r[lo], r[hi], A, B)]
    out = []
    for g in O:
        t = next((o for o in out if o['axis'] == g['axis'] and abs(o['at'] - g['at']) < .5 and o['room'] != g['room'] and min(o['u1'], g['u1']) - max(o['u0'], g['u0']) > .5 * min(o['u1'] - o['u0'], g['u1'] - g['u0'])), None)
        if t:
            t.update(at2=g['at'], u0=max(t['u0'], g['u0']), u1=min(t['u1'], g['u1']), kind='door' if 'door' in (t['kind'], g['kind']) else 'window')
        else:
            out.append(g)
    return R, out

# ---- all of it --------------------------------------------------------------------------------


Z, L = load('solved.json'), load('photos.json')
E = {e['name']: e for e in L['photos']}
C = {n: dict(c, C=np.array(c['C']), R=np.array(c['R'])) for n, c in Z['cameras'].items()}
z = np.load(OUT + '/points.npz')
xyz, rays, order = z['xyz'], z['rays'], list(C)
u = up_of([c['R'] for c in C.values()])
n, a = floor_of(xyz, u)
rough = 1.5 / float(np.median([(c['C'] - a) @ n for c in C.values()]))      # metres, roughly: people hold a camera at 1.5 m. Only for the limits
two = second(C, Z['checks'])
P = {}
for e in L['photos']:
    i = e['name']
    c = C.get(i) or (Z['late'].get(i) and dict(C=np.array(Z['late'][i]['C']), R=np.array(Z['late'][i]['R']), f=None, n=Z['late'][i]['n']))
    P[i] = o = dict(name=i, file=e['file'], when=e['when'], state='no', why='')
    if c is None or max(Z['marks'].get(i, 0), c.get('n', 0)) < FEW:
        o['why'] = 'alone'      # too few of the same marks as in other photos
        continue
    o.update(C=c['C'], R=c['R'], view=float(np.degrees(2 * np.arctan(e['w'] / 2 / c['f']))) if c['f'] else 60.)
    if i not in two:
        o['why'] = 'one' if e['when'] or Z['days'] < 2 else 'date'      # one answer, and no photo of another day confirms it. It may be right, but nobody can tell
        continue
    if i not in Z['house']:
        o['why'] = 'against'      # the marks that it shares with the rest of the house speak against its place
        continue
    d, g = float(np.linalg.norm(two[i][0] - c['C'])) * rough, angle(two[i][1], c['R'])
    o['apart'] = (d / rough, round(g, 1))
    o['state'] = 'sure' if d <= SURE[0] and g <= SURE[1] else 'about' if d <= ABOUT[0] and g <= ABOUT[1] else 'no'
    o['why'] = '' if o['state'] == 'sure' else 'far' if o['state'] == 'no' else 'near'
sure = [i for i in C if P[i]['state'] == 'sure']

if not J.get('sizes'):
    # for the page with the clicks: the photos whose place is best known, and for each the ones that see most of the same from somewhere else
    use = sure if len(sure) >= 8 else list(C)
    k = {order.index(i): i for i in use}
    see = {i: set(rays[rays[:, 1] == j, 0].tolist()) for j, i in k.items()}
    near = {}
    for i in use:
        q = []
        for j in use:
            both = see[i] & see[j]
            if j == i or len(both) < 12:
                continue
            m = xyz[list(both)].mean(0)
            w = between((C[i]['C'] - m) / np.linalg.norm(C[i]['C'] - m), (C[j]['C'] - m) / np.linalg.norm(C[j]['C'] - m))
            if w > 8:
                q.append((-len(both) * min(w, 40) / 40, j))
        near[i] = [j for _, j in sorted(q)[:12]]
    save('look.json', dict(photos=[dict(name=i, file=E[i]['file'], w=E[i]['w'], h=E[i]['h'], near=near[i]) for i in sorted(use, key=lambda i: E[i]['file']) if near[i]], sure=len(sure), of=len(E)))
    tell(step='look', sure=len(sure), of=len(E))
    sys.exit()

got, wrong = measured(C, E, J['sizes'])
if wrong:
    tell(**wrong)
    sys.exit()
first = got[0]
s = first['known'] / first['units']
for g in got:
    g['measured'] = round(g.pop('units') * s, 4)
    g['off'] = round(g['measured'] / g['known'] - 1, 4)
    if abs(g['off']) > FIT:
        tell(wrong=f'“{first["name"]}” and “{g["name"]}” do not fit together. When “{first["name"]}” is {long(first["known"])}, “{g["name"]}” is {long(g["measured"])}, and you said {long(g["known"])}. One of the two sizes is wrong, or a mark, or the place of a photo. There is no plan until they fit. Mark both again. Another object does not settle it.', disagree=[first['name'], g['name']])
        sys.exit()
x = np.cross(n, [0, 0, 1.]) if abs(n[2]) < .9 else np.cross(n, [1., 0, 0])
x /= np.linalg.norm(x)
T = np.stack([x, n, np.cross(x, n)])
S = sure or list(C)
q, c = (xyz - a) @ T.T, (np.array([C[i]['C'] for i in S]) - a) @ T.T
high = np.median(c[:, 1])
seen = np.isin(np.arange(len(xyz)), rays[np.isin(rays[:, 1], [order.index(i) for i in S]), 0])
m = seen & (q[:, 1] > .1 * high) & (q[:, 1] < 1.5 * high) & (np.min(np.linalg.norm(q[:, None] - c[None, ::3], axis=2), 1) < 2.7 * high)
t = along_walls(q[m] if m.sum() > 50 else q, high)
T = np.array([[np.cos(t), 0, np.sin(t)], [0, 1, 0], [-np.sin(t), 0, np.cos(t)]]) @ T
place = lambda v: s * (np.asarray(v) - a) @ T.T
# the sights: from sure photos only, to points that were seen from two sides
X, A, B = [], [], []
where = {order.index(i): place(C[i]['C']) for i in S}
Q = place(xyz)
R = rays[np.isin(rays[:, 1], list(where))]
R = R[np.argsort(R[:, 0], kind='stable')]
for g in np.split(R, np.flatnonzero(np.diff(R[:, 0])) + 1) if len(R) else ():
    if len(g) < 2:
        continue
    p, k = Q[g[0, 0]], np.array([where[j] for j in g[:, 1]])
    v = k - p
    v /= np.linalg.norm(v, axis=1)[:, None]
    if np.min(v @ v.T) > np.cos(np.radians(2.5 if len(g) > 2 else 6)):
        continue
    X.append(p)
    A += list(k)
    B += [p] * len(g)
X, A, B = (np.array(v).reshape(-1, 3) for v in (X, A, B))
W, O = draw(X, A, B, np.array(list(where.values()))) if len(X) else ([], [])
# two answers that agree can be wrong in the same way. So every place is also asked what speaks against it, and a room is compared with itself turned round
for o in P.values():
    if o['state'] != 'no' and o['name'] not in C:
        o['state'], o['why'] = 'no', 'one'      # placed afterwards, on the marks of the others: nothing else can be asked
A = [i for i in C if P[i]['state'] != 'no']
near = {order.index(i): k for k, i in enumerate(A)}
cams = [dict(C[i], C=place(C[i]['C']), R=C[i]['R'] @ T.T, w=E[i]['w'], h=E[i]['h'], visit=E[i]['visit']) for i in A]
marks = [np.load(f'{OUT}/marks/{i}.npz') for i in A]
k = np.isin(rays[:, 1], list(near))
z = np.load(OUT + '/pairs.npz')
both = [(A.index(a), A.index(b), z[n]) for n in z.files for a, b in [n.split(' ')] if a in A and b in A]
why, bad, count = against(cams, Q, np.c_[rays[k, 0], [near[j] for j in rays[k, 1].tolist()]], [m['at'] + .5 for m in marks], [m['what'].astype('f4') for m in marks], W, both, Z['days'] > 0) if A else ([], [], [])
for i, w in zip(A, why):
    if w:
        P[i].update(state='no', why=w)
# the page shows some photos of each room that could not be told apart: it has no name and no place, so its photos have to say which one it is
alike = []
for k, r in enumerate(W):
    l = [(np.arctan2(*c['R'][2][[0, 2]]), i) for i, c, w in zip(A, cams, why) if w == 'twin' and r['x0'] - .1 < c['C'][0] < r['x1'] + .1 and r['z0'] - .1 < c['C'][2] < r['z1'] + .1]
    if bad[k] == 'twin' and l:
        l = [i for _, i in sorted(l)]
        alike.append(dict(photos=len(l), show=[l[j] for j in sorted({round(x) for x in np.linspace(0, len(l) - 1, 6)})]))
keep = [k for k in range(len(W)) if not bad[k]]
O = [dict(g, room=keep.index(g['room'])) for g in O if g['room'] in keep]
W = [W[k] for k in keep]
dots, rest = [], []
for o in P.values():
    if 'C' in o:
        p, d = place(o.pop('C')), (o.pop('R') @ T.T)[2]
        if o['state'] != 'no' and not .2 < p[1] < 2.7:
            o['state'], o['why'] = 'no', 'high'
        if o['state'] != 'no':
            o['room'] = next((k for k, r in enumerate(W) if r['x0'] - .1 <= p[0] <= r['x1'] + .1 and r['z0'] - .1 <= p[2] <= r['z1'] + .1), None)
            o.update(x=round(float(p[0]), 3), z=round(float(p[2]), 3), to=[round(float(d[0]), 3), round(float(d[2]), 3)], apart=[round(o['apart'][0] * s, 2), o['apart'][1]])
    if o['state'] == 'no':
        rest.append({k: o[k] for k in ('name', 'file', 'why')})
    else:
        dots.append(o)
m = (X[:, 1] > .15) & (X[:, 1] < 1.3) if len(X) else []
dust = X[m][:, [0, 2]] if len(X) else np.zeros((0, 2))
if W and len(dust):
    dust = dust[np.any([(dust[:, 0] > r['x0']) & (dust[:, 0] < r['x1']) & (dust[:, 1] > r['z0']) & (dust[:, 1] < r['z1']) for r in W], 0)]
dust = dust[np.random.default_rng(0).permutation(len(dust))[:5000]]
r3 = lambda o: {k: round(v, 3) if isinstance(v, float) else v for k, v in o.items()}
save('plan.json', dict(rooms=[r3(r) for r in W], openings=[r3(g) for g in O], photos=dots, rest=rest, bad=L['bad'], sizes=got, days=Z['days'], twins=bad.count('twin'), alike=alike, tested=count, dust=np.round(dust, 2).tolist()))
tell(step='plan', sure=sum(o['state'] == 'sure' for o in dots), about=sum(o['state'] == 'about' for o in dots), rest=len(rest), rooms=len(W), twins=bad.count('twin'))
