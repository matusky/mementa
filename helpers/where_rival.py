"""Where was this taken, a part of step 3: what speaks AGAINST a place. Only arithmetic (numpy). where_plan.py uses it.

Many same marks do not prove a place: a room that looks alike from both ends, two rooms alike, or the same bookcase in another house give many of them.
So the question is turned round: what have the other photos seen there that this photo should show too, and does it show it?
All of it counts in small places of 25 cm, so that one rich picture or bookcase is one witness and not a thousand."""
import numpy as np
from common import no_internet      # to import it is what turns the internet off

SMALL, NEAR, LIKE = .25, 12, .6      # metres; points of the photo; how alike two descriptions of a mark are


def project(c, X):
    p = (X - c['C']) @ c['R'].T
    z = p[:, 2]
    with np.errstate(all='ignore'):
        v = p[:, :2] / z[:, None]
        r = (v ** 2).sum(1)
        u = v * (1 + c['k'] * r)[:, None] * c['f'] + [c['w'] / 2, c['h'] / 2]
        ok = (z > .05) & (r < 4) & (u[:, 0] > 8) & (u[:, 1] > 8) & (u[:, 0] < c['w'] - 8) & (u[:, 1] < c['h'] - 8)
    return np.where(ok[:, None], u, -1e6), z, ok


class Seen:
    """cams: [dict(C, R, f, k, w, h)] in metres; X: the found points; rays: (point, camera); at, what: the marks of each photo and what they look like"""
    def __init__(s, cams, X, rays, at, what):
        s.cams, s.X, s.at = cams, X, at
        s.what = [w / np.maximum(np.linalg.norm(w, axis=1), 1e-9)[:, None] for w in what]
        s.own = [np.unique(rays[rays[:, 1] == j, 0]) for j in range(len(cams))]
        s.has = np.zeros((len(cams), len(X)), bool)
        s.mark = np.full((len(cams), len(X)), -1, 'i4')
        s.front = []
        for j, c in enumerate(cams):
            s.has[j, s.own[j]] = True
            u, z, _ = project(c, X[s.own[j]])
            for a in range(0, len(u), 1024):
                s.mark[j, s.own[j][a:a + 1024]] = ((u[a:a + 1024, None] - at[j][None]) ** 2).sum(2).argmin(1)
            g = np.full((c['w'] // 40 + 2, c['h'] // 40 + 2), 1e9)      # how near the nearest thing is that the photo itself shows, in each small square of it
            q = np.clip((u / 40).astype(int), 0, np.array(g.shape) - 1)
            np.minimum.at(g, (q[:, 0], q[:, 1]), z)
            s.front.append(g)
        _, v = np.unique(np.floor(X / SMALL).astype(int), axis=0, return_inverse=True)
        s.spot = v.ravel()

    def asked(s, i, refs, move=None, near=NEAR):
        """photo i, also moved to a rival place (R, t: x -> R x + t): [(ref, spots, how many points the ref has seen at each, how many of them the photo shows)].
        Only points that the ref has seen from about the same side and distance, and that nothing nearer hides"""
        c = s.cams[i]
        if move:
            c = dict(c, C=move[0] @ c['C'] + move[1], R=c['R'] @ move[0].T)
        u, z, ok = project(c, s.X)
        ids = np.flatnonzero(ok & s.has[refs].any(0))
        q = (u[ids] / 40).astype(int)
        ids = ids[s.front[i][q[:, 0], q[:, 1]] >= .85 * z[ids]]
        if not len(ids):
            return []
        d = s.X[ids] - c['C']
        r = np.linalg.norm(d, axis=1)
        N = np.concatenate([((u[ids[a:a + 512], None] - s.at[i][None]) ** 2).sum(2) < near ** 2 for a in range(0, len(ids), 512)])
        out = []
        for j in refs:
            if j == i:
                continue
            m = np.flatnonzero(s.has[j, ids])
            if len(m) < 12:
                continue
            e = s.X[ids[m]] - s.cams[j]['C']
            t = np.linalg.norm(e, axis=1)
            m = m[((e * d[m]).sum(1) / t / r[m] > .82) & (t / r[m] > .5) & (t / r[m] < 2)]
            if len(m) < 12:
                continue
            p = ids[m]
            yes = np.zeros(len(m), bool) if move else s.has[i, p].copy()
            yes |= ((s.what[j][s.mark[j, p]] @ s.what[i].T > LIKE) & N[m]).any(1)
            v, w = np.unique(s.spot[p], return_inverse=True)
            n = np.bincount(w)
            y = np.bincount(w, yes)
            b = n >= 3
            if b.any():
                out.append((j, v[b], n[b], y[b]))
        return out


shown = lambda n, y: y >= np.maximum(1, .2 * n)
OWN, TWO, TOO_GOOD, ENOUGH = .5, 3, .4, 20
# In four made-up houses with known plans: a right photo showed nearly always more than half of what it should, a photo of another house at most .30 (OWN).
# Two different things at one place on one day: 0 or 1 such places in a right room, 12 and 36 in two rooms that lay on each other (TWO).
# A right room, laid on itself turned round, showed .10 at most (TOO_GOOD). When more than a third of the photos in a room show other things there, two rooms lie on each other. With fewer than ENOUGH places seen twice in one day a room is not tested.


def turned(r, q=None):
    """the ways to lay a room on itself turned round, or on another room of the same shape: [(R, t)]"""
    mid = lambda r: np.array([(r['x0'] + r['x1']) / 2, 0, (r['z0'] + r['z1']) / 2])
    size = lambda r: np.array([r['x1'] - r['x0'], r['z1'] - r['z0']])
    out = []
    for n in range(4):
        if q is None and n == 0:
            continue
        a, b = size(r), size(q or r)
        if (abs(np.log((a[::-1] if n % 2 else a) / b)) > .12).any():
            continue
        c, s = round(np.cos(n * np.pi / 2)), round(np.sin(n * np.pi / 2))
        R = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], float)
        out.append((R, mid(q or r) - R @ mid(r)))
    return out


def from_marks(S, pairs, tries=3000):
    """rivals that no wall shows: the same marks at two places of the house. Many of them that one turn and shift explains are a second place for the same photos. pairs: [(photo, photo, marks)]"""
    P = []
    back = [dict(zip(S.mark[j, o].tolist(), o.tolist())) for j, o in enumerate(S.own)]
    for i, j, m in pairs:
        P += [(p, q) for a, b in m.tolist() if (p := back[i].get(a)) is not None and (q := back[j].get(b)) is not None and p != q]
    if not P:
        return []
    P = np.unique(np.array(P), axis=0)
    A, B = S.X[P[:, 0]], S.X[P[:, 1]]
    k = np.linalg.norm(A - B, axis=1) > .5
    A, B, out, g = A[k], B[k], [], np.random.default_rng(0)
    for _ in range(4):
        if len(A) < 60:
            break
        best = (0,)
        for _ in range(tries):
            i, j = g.choice(len(A), 2, replace=False)
            a, b = A[j] - A[i], B[j] - B[i]
            n = np.hypot(a[0], a[2])
            if n < .4 or abs(np.hypot(b[0], b[2]) - n) > .06 or abs(a[1] - b[1]) > .06:
                continue
            t = np.arctan2(b[0], b[2]) - np.arctan2(a[0], a[2])
            R = np.array([[np.cos(t), 0, np.sin(t)], [0, 1, 0], [-np.sin(t), 0, np.cos(t)]])
            e = np.linalg.norm(A @ R.T + B[i] - R @ A[i] - B, axis=1) < .08
            if e.sum() > best[0]:
                best = (e.sum(), R, B[i] - R @ A[i], e)
        if best[0] < 40:
            break
        _, R, t, e = best
        spots = len(np.unique(np.floor(A[e] / SMALL).astype(int), axis=0))
        if spots >= 12:
            t = np.median(B[e] - A[e] @ R.T, axis=0)
            out += [(R, t), (R.T, -R.T @ t)]
        A, B = A[~e], B[~e]
    return out


def against(cams, X, rays, at, what, rooms, pairs, dated):
    """-> (for each photo None or the reason why it gets no dot, for each room None or its reason, what was counted). A reason: 'room', 'bare', 'other', 'twin', 'few', 'hangs'"""
    S = Seen(cams, X, rays, at, what)
    P = np.array([c['C'] for c in cams])
    inside = lambda q, r, m: (q[:, 0] > r['x0'] - m) & (q[:, 0] < r['x1'] + m) & (q[:, 2] > r['z0'] - m) & (q[:, 2] < r['z1'] + m)
    room = np.full(len(cams), -1)
    for k, r in enumerate(rooms):
        room[inside(P, r, .1) & (room < 0)] = k
    why, bad, count = ['room' if k < 0 else None for k in room], [None] * len(rooms), []
    here = [np.flatnonzero(inside(X, r, .15)) for r in rooms]
    spots = [set(np.unique(S.spot[h]).tolist()) for h in here]
    marks = from_marks(S, pairs)
    day = lambda i: cams[i]['visit'] if dated else 0
    for k, r in enumerate(rooms):
        ids, no, good = np.flatnonzero(room == k).tolist(), {}, set()
        full = S.has
        S.has = full & np.isin(np.arange(len(X)), here[k])      # what is seen through a door is another room's business
        D = {}
        for i in ids:
            a = b = 0
            for j, v, n, y in S.asked(i, ids):
                ok = shown(n, y)
                a, b = a + len(v), b + int(ok.sum())
                D[i, j] = dict(zip(v.tolist(), zip(ok.tolist(), (y < .05 * n).tolist())))
            if a < 10:
                why[i] = 'bare'      # not contradicted: there is nothing in the other photos to test it by, so it gets no dot
            elif b < OWN * a:
                why[i] = 'other'
        for i, j in D:
            if i < j and (j, i) in D and day(i) == day(j) and not why[i] and not why[j]:
                for v in D[i, j].keys() & D[j, i].keys():
                    if D[i, j][v][1] and D[j, i][v][1]:
                        no[v] = no.get(v, 0) + 1
                    elif D[i, j][v][0] and D[j, i][v][0]:
                        good.add(v)
        two = sum(n >= 2 for n in no.values())
        S.has = full
        ok = [i for i in ids if not why[i]]
        rival = 0.
        for g in turned(r) + [g for q in rooms if q is not r for g in turned(r, q)] + marks:
            a = b = 0
            for i in ok:
                to = (g[0] @ P[i] + g[1])[None]
                if np.linalg.norm(to[0] - P[i]) + np.linalg.norm(g[0] - np.eye(3)) < .3:
                    continue
                m = next((n for n, q in enumerate(rooms) if inside(to, q, .1)[0]), None)
                if m is None:
                    continue
                for j, v, n, y in S.asked(i, np.flatnonzero(room == m).tolist(), g, 30):
                    in_ = np.array([w in spots[m] for w in v.tolist()])
                    a, b = a + int(in_.sum()), b + int((shown(n, y) & in_).sum())
            if a >= 100:
                rival = max(rival, b / a)
        bad[k] = 'twin' if two >= TWO or rival >= TOO_GOOD or len(ids) - len(ok) > len(ids) / 3 else 'few' if len(good) < ENOUGH else None
        count.append(dict(photos=len(ids), other=sum(why[i] == 'other' for i in ids), bare=sum(why[i] == 'bare' for i in ids), agree=len(good), two=two, rival=round(rival, 2)))
    for i, k in enumerate(room):
        if k >= 0 and bad[k]:
            why[i] = bad[k]
    # what hangs on the rest only through a room that cannot be told from its rival has no sure place either
    left = [i for i in range(len(cams)) if not why[i]]
    use = ~np.isin(np.arange(len(X)), np.concatenate([here[k] for k in range(len(rooms)) if bad[k]] or [np.zeros(0, int)]))
    H = S.has[left][:, use].astype('f4')
    M, group = (H @ H.T) >= 30, list(range(len(left)))
    for a in range(len(left)):
        for b in np.flatnonzero(M[a, :a]):
            x, y = group[a], group[b]
            if x != y:
                group = [y if g == x else g for g in group]
    if group:
        most = max(set(group), key=group.count)
        for i, g in zip(left, group):
            if g != most:
                why[i] = 'hangs'
        for k in range(len(rooms)):
            if not bad[k] and not any(room[i] == k and not why[i] for i in left):
                bad[k] = 'hangs' if any(room[i] == k and why[i] == 'hangs' for i in left) else 'few'
    return why, bad, count
