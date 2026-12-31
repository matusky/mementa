"""Where was this taken, 2 of 3: from the marks that photos share to the place where each camera stood.

This is the only file of Mementa that touches COLMAP. It is a program of its own: mementa/where.py starts it, and it talks with the rest only through files.
The ready-made package pycolmap (BSD, with GPL parts inside) is not part of Mementa; the computer of the person loads it from pypi.org after a yes. See LICENSES.md."""
import json, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import job, tell
import numpy as np
import pycolmap

J = job()
pycolmap.logging.minloglevel = pycolmap.logging.ERROR      # its long notes help nobody here
OUT = J['out']
MODEL = 'SIMPLE_RADIAL'      # one focal length, one number for the bend of the lens


def solve(L, pairs, at, to):
    """the largest group of photos that hang together, or None"""
    shutil.rmtree(to, ignore_errors=True)
    os.makedirs(to)
    db, cams, ids = pycolmap.Database.open(to + '/db.db'), {}, {}
    for e in L:
        c = (e['camera'], e['w'], e['h']) if e['camera'] and e['f'] else e['name']      # without lens data a photo gets a lens of its own
        if c not in cams:
            cam = pycolmap.Camera(model=MODEL, width=e['w'], height=e['h'], params=[e['f'] or .75 * max(e['w'], e['h']), e['w'] / 2, e['h'] / 2, 0.])
            cam.has_prior_focal_length = bool(e['f'])
            cams[c] = db.write_camera(cam)
        ids[e['name']] = db.write_image(pycolmap.Image(name=e['name'], camera_id=cams[c]))
        db.write_keypoints(ids[e['name']], at[e['name']])
    P = [p for p in pairs if p[0] in ids and p[1] in ids]
    for a, b in P:
        db.write_matches(ids[a], ids[b], pairs[a, b].astype('u4'))
    db.close()
    if not P:
        return None
    with open(to + '/pairs.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(f'{a} {b}' for a, b in P))
    pycolmap.set_random_seed(0)
    o = pycolmap.TwoViewGeometryOptions()
    o.min_num_inliers, o.ransac.max_error = 20, 3.
    pycolmap.verify_matches(to + '/db.db', to + '/pairs.txt', o)
    p = pycolmap.IncrementalPipelineOptions()
    p.min_num_matches, p.num_threads, p.multiple_models, p.max_num_models, p.min_model_size = 20, 4, True, 8, 5
    p.extract_colors = False
    p.mapper.init_min_num_inliers, p.mapper.abs_pose_min_num_inliers = 60, J.get('least', 20)
    R = pycolmap.incremental_mapping(to + '/db.db', OUT + '/img', to, p)
    return max(R.values(), key=lambda r: r.num_reg_images()) if R else None


def cameras(r):
    out = {}
    for i in r.images.values():
        if i.has_pose:
            g, c = i.cam_from_world(), r.cameras[i.camera_id].params
            out[i.name] = dict(R=g.rotation.matrix().tolist(), C=i.projection_center().tolist(), f=float(c[0]), k=float(c[3]))
    return out


def locate(r, seen, pairs, at, e, f=None):
    """the place of one photo in a house that was solved without it, or None"""
    vote, friends = {}, 0
    for (a, b), m in pairs.items():
        if e['name'] not in (a, b):
            continue
        other, q = (b, m) if a == e['name'] else (a, m[:, ::-1])
        if other not in seen:
            continue
        t = seen[other][q[:, 1]]
        friends += (t > 0).sum() >= 8
        for k, p in zip(q[:, 0].tolist(), t.tolist()):
            if p > 0:
                vote.setdefault(k, set()).add(p)
    if len(vote) < 12:
        return None
    K = np.array([k for k, v in vote.items() for _ in v])
    X = np.array([r.points3D[p].xyz for v in vote.values() for p in v])
    xy, known = at[e['name']][K].astype(float), f or e['f']
    cam = pycolmap.Camera(model=MODEL, width=e['w'], height=e['h'], params=[known or .75 * max(e['w'], e['h']), e['w'] / 2, e['h'] / 2, 0.])
    o = pycolmap.AbsolutePoseEstimationOptions()
    o.ransac.max_error, o.ransac.min_num_trials, o.ransac.random_seed, o.estimate_focal_length = 8., 2000, 1, not known
    c = pycolmap.AbsolutePoseRefinementOptions()
    c.refine_focal_length = True
    a = pycolmap.estimate_and_refine_absolute_pose(xy, X, cam, o, c)
    if a is None:
        return None
    ok, R = a['inlier_mask'], a['cam_from_world'].rotation.matrix()
    return dict(R=R.tolist(), C=(-R.T @ a['cam_from_world'].translation).tolist(), n=len(set(K[ok].tolist())), friends=int(friends), spread=float(np.ptp(xy[ok], 0).min() / max(e['w'], e['h'])) if ok.sum() > 2 else 0.)


def held(r, path):
    """the photos that hold together. A room that hangs on the house by one door can come out turned round, and then BOTH answers can be wrong in the same way.
    Two groups of photos belong together only while enough of their shared marks speak for the solved house and not against it; the largest group is the house."""
    I = {i.image_id: i for i in r.images.values() if i.has_pose}
    F, G = {}, {k: {k} for k in I}
    db = pycolmap.Database.open(path)
    ids, two = db.read_two_view_geometries()
    db.close()
    for pid, g in zip(ids, two):
        a, b = pycolmap.pair_id_to_image_pair(pid)
        m = g.inlier_matches
        if a not in I or b not in I or len(m) < 20:
            continue
        A, B = I[a].cam_from_world(), I[b].cam_from_world()
        x, y = (np.c_[r.cameras[I[i].camera_id].cam_from_img(np.array([I[i].points2D[int(k)].xy for k in q])), np.ones(len(q))] for i, q in ((a, m[:, 0]), (b, m[:, 1])))
        R = B.rotation.matrix() @ A.rotation.matrix().T
        t = B.translation - R @ A.translation
        if np.linalg.norm(t) < 1e-9:
            continue
        t = t / np.linalg.norm(t)
        l, n = np.cross(t, x @ R.T), np.cross(y, t) @ R      # the line on which each mark must lie in the other photo
        far = abs((y * l).sum(1)) / np.sqrt(l[:, 0] ** 2 + l[:, 1] ** 2 + n[:, 0] ** 2 + n[:, 1] ** 2 + 1e-12) * r.cameras[I[a].camera_id].params[0]
        s = int((far < 6).sum())      # points of the photo
        F[frozenset((a, b))] = np.array([s, len(m) - s], float)
    while True:
        q = [(v[0], sorted(k)) for k, v in F.items() if v[0] >= 20 and v[0] >= .3 * v.sum()]      # in four made-up houses right groups met at .39 and more, false ones stayed under .15
        if not q:
            break
        a, b = max(q)[1]
        G[a] |= G.pop(b)
        del F[frozenset((a, b))]
        for z in [z for z in F if b in z]:
            c, = z - {b}
            F[frozenset((a, c))] = F.get(frozenset((a, c)), 0) + F.pop(z)
    return sorted(I[k].name for k in max(G.values(), key=len))


def marks_of(r):
    """for each photo: which found point lies behind each of its marks (0: none)"""
    return {i.name: np.array([p.point3D_id if p.has_point3D() else 0 for p in i.points2D], dtype='i8') for i in r.images.values() if i.has_pose}


def groups(L, most=3):
    """whole visits that are left out in turn"""
    V = {}
    for e in L:
        V.setdefault(e['visit'], []).append(e['name'])
    B = sorted((v for v in V.values() if len(v) >= 5), key=len, reverse=True)
    if len(B) < 2:      # one day only, or no dates at all: the check is weaker, and the page says so
        n = B[0] if B else [e['name'] for e in L]
        B = [n[i::3] for i in range(3)]
    F = [[] for _ in range(min(most, max(2, len(B))))]
    for v in B:
        min(F, key=len).extend(v)
    return [f for f in F if f]


def days(L):
    """so many days with enough photos to stand against each other"""
    n = [e['visit'] for e in L if e['when']]
    return sum(n.count(v) >= 5 for v in set(n))


with open(OUT + '/photos.json', encoding='utf-8') as f:
    L = json.load(f)['photos']
z = np.load(OUT + '/pairs.npz') if os.path.exists(OUT + '/pairs.npz') else {}
pairs = {tuple(k.split(' ')): z[k] for k in z}
at = {e['name']: np.load(f"{OUT}/marks/{e['name']}.npz")['at'].astype('f4') + .5 for e in L}
r = solve(L, pairs, at, OUT + '/solve')
F = groups(L)
if r is None:
    shutil.rmtree(OUT + '/solve', ignore_errors=True)
    tell(step='solve', placed=0, of=len(L))
    sys.exit()
A, seen, house = cameras(r), marks_of(r), held(r, OUT + '/solve/db.db')
tell(step='solve', done=1, of=1 + len(F), placed=len(A))
late, checks = {}, []
for e in L:
    if e['name'] not in A and (g := locate(r, seen, pairs, at, e)) and g['n'] >= 40 and g['friends'] >= 3 and g['spread'] > .2:
        late[e['name']] = g
for k, out in enumerate(F):
    q = solve([e for e in L if e['name'] not in out], pairs, at, OUT + '/solve')
    c = dict(cameras=cameras(q) if q else {}, found={})
    if q:
        s = marks_of(q)
        for e in L:
            if e['name'] in out and (g := locate(q, s, pairs, at, e)) and g['n'] >= 25 and g['friends'] >= 2 and g['spread'] > .15:
                c['found'][e['name']] = g
    checks.append(c)
    tell(step='solve', done=2 + k, of=1 + len(F), placed=len(A))
names = {i.image_id: i.name for i in r.images.values() if i.has_pose}
order = {n: k for k, n in enumerate(A)}
P = [p for p in r.points3D.values() if p.error < 2]
rays = np.array([(k, order[names[t.image_id]]) for k, p in enumerate(P) for t in p.track.elements if t.image_id in names], dtype='i4').reshape(-1, 2)
np.savez(OUT + '/points.npz', xyz=np.array([p.xyz for p in P]).reshape(-1, 3), rays=rays)
with open(OUT + '/solved.json', 'w', encoding='utf-8') as f:
    json.dump(dict(cameras=A, late=late, checks=checks, days=days(L), house=house, marks={n: int((s > 0).sum()) for n, s in seen.items()}), f)
shutil.rmtree(OUT + '/solve', ignore_errors=True)
