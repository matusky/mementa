"""Finds faces and puts those that look alike together. Out: groups, never names.

Two faces in one picture are two people, so they are never in one group. Children change, so one group covers a few years only.
The pictures of two people who added some are never in one group either (of): each of them is asked about their own.
Better many small sure groups than a few wrong ones: a person joins them by giving the same name twice."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import job, picture, tell
import cv2, numpy as np

SPAN, LINE, LIKE = 6, .50, .42      # years; how alike two groups must be to become one; to ask "is this also ...?"
j = job()
cv2.setNumThreads(4)
find = cv2.FaceDetectorYN.create(j['models'] + '/yunet.onnx', '', (320, 320), .8, .3, 200)
measure = cv2.FaceRecognizerSF.create(j['models'] + '/sface.onnx', '')


def faces(path):
    """-> rows: left, top, width, height as parts of the picture, points wide, sureness, sharpness, 128 numbers"""
    im = picture(path)
    if im is None:
        return np.zeros((0, 135), np.float32)
    k = min(1, 2000 / max(im.shape[:2]))
    im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else im
    h, w = im.shape[:2]
    rows, k = [], min(1, 1280 / max(h, w))
    small = cv2.resize(im, (int(w * k), int(h * k)), interpolation=cv2.INTER_AREA) if k < 1 else im
    find.setInputSize((small.shape[1], small.shape[0]))
    there = find.detect(small)[1]
    for f in there if there is not None else []:
        f = f.astype(np.float32)
        f[:14] /= k
        if min(f[2], f[3]) < 36:
            continue
        a = measure.alignCrop(im, f[:15])
        v = measure.feature(a).ravel()
        rows.append(np.concatenate([[f[0] / w, f[1] / h, f[2] / w, f[3] / h, f[2], f[14], cv2.Laplacian(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), cv2.CV_32F).var()], v / (np.linalg.norm(v) + 1e-9)]))
    return np.array(rows, np.float32).reshape(-1, 135)


def join(M, item, year, line=LINE):
    """the two most alike become one, again and again, until nothing is alike enough"""
    k = len(M)
    M, n = M.astype(np.float64).copy(), np.ones(k)
    no = np.equal.outer(item, item)
    lo = np.array([y or np.nan for y in year], float)
    hi, own, alive = lo.copy(), [[i] for i in range(k)], np.ones(k, bool)

    def row(i):
        s = M @ M[i] / (np.linalg.norm(M, axis=1) * np.linalg.norm(M[i]) + 1e-9)
        a, b = np.fmin(lo, lo[i]), np.fmax(hi, hi[i])
        s[~alive | no[i] | (b - a > SPAN)] = -9
        s[i] = -9
        return s
    S = np.array([row(i) for i in range(k)]).reshape(k, k)
    while k:
        i, q = np.unravel_index(S.argmax(), S.shape)
        if S[i, q] < line:
            break
        M[i] = (M[i] * n[i] + M[q] * n[q]) / (n[i] + n[q])
        n[i] += n[q]
        own[i] += own[q]
        alive[q] = False
        no[i] = no[i] | no[q]
        no[:, i] = no[i]
        lo[i], hi[i] = np.fmin(lo[i], lo[q]), np.fmax(hi[i], hi[q])
        S[i] = row(i)
        S[:, i] = S[i]
        S[q] = -9
        S[:, q] = -9
    return [own[i] for i in range(k) if alive[i]]


os.makedirs(j['keep'], exist_ok=True)
rows, who, there = [], [], []
for n, x in enumerate(j['items'], 1):
    f = f"{j['keep']}/{x['id']}.npy"
    if not os.path.exists(f):
        np.save(f, faces(x['path']))
    if n % 50 == 0:
        tell(done=n, of=len(j['items']))
    a = np.load(f)
    used = set()
    for p, b in x.get('known', []):      # a face that has a name already
        c = [i for i in range(len(a)) if i not in used and b[0] <= a[i, 0] + a[i, 2] / 2 <= b[0] + b[2] and b[1] <= a[i, 1] + a[i, 3] / 2 <= b[1] + b[3]]
        if c:
            used.add(c[0])
            who.append((p, x.get('year'), a[c[0], 7:]))
    if not x.get('of'):      # nobody is asked about it
        continue
    there.append((x['id'], a))
    for i in range(len(a)):
        if i not in used and a[i, 5] > .85 and a[i, 6] > 15:
            rows.append((x['id'], x.get('year'), a[i], [x['id'], *np.round(a[i, :4], 3).tolist()] in x.get('alone', []), x['of']))
best = {}
for p, _, v in who:
    best.setdefault(p, []).append(v)
best = {p: np.array(l) for p, l in best.items()}


def alike(v):
    """{person: how alike}, the most alike first"""
    return {p: round(s, 3) for s, p in sorted(((float(np.sort(l @ v)[-3:].mean()), p) for p, l in best.items()), reverse=True)}


def together(l, line=LINE):
    return [[l[i] for i in g] for g in join(np.array([r[2][7:] for r in l]).reshape(-1, 128), np.array([r[0] for r in l]), [r[1] for r in l], line)]


def middle(g):
    m = np.mean([r[2][7:] for r in g], 0)
    return m / (np.linalg.norm(m) + 1e-9)


groups = [[r] for r in rows if r[3]]
for o in sorted({r[4] for r in rows}):
    groups += together([r for r in rows if r[4] == o and not r[3]])
out = []
for g in sorted(groups, key=lambda g: (-len(g), -max(r[2][4] for r in g))):
    if len(g) == 1 and g[0][2][4] < 60:      # one small face, seen once: no question
        continue
    g = sorted(g, key=lambda r: -r[2][4])
    m, parts = middle(g), []
    for line in (.56, .62, .68, .74, .8, .86) if len(g) > 2 else ():      # for "Not one person": the same faces in stricter groups
        parts = together(g, line)
        if sum(len(p) > 1 for p in parts) > 1 or len(g) < 5 and len(parts) > 1:
            break
        parts = []
    at, like = {id(r): k for k, r in enumerate(g)}, alike(m)
    out.append((g[0][4], m))
    tell(faces=[dict(item=r[0], box=np.round(r[2][:4], 3).tolist()) for r in g], like=[p for p, s in list(like.items())[:3] if s >= LIKE], alike=like, parts=[[at[id(r)] for r in p] for p in sorted(parts, key=len, reverse=True)])
M = np.array([m for _, m in out]).reshape(-1, 128)
S = M @ M.T
tell(near=[[a, b, round(float(S[a, b]), 3)] for a in range(len(out)) for b in range(a + 1, len(out)) if S[a, b] >= LIKE])      # also between two people: a name that one of them said is known to the family, and helps the question of the other
for i, a in there:      # every face of a picture, also those that are no question: for naming them on the picture
    tell(there=i, boxes=[dict(box=np.round(f[:4], 3).tolist(), alike=dict(list(alike(f[7:]).items())[:5])) for f in a])
