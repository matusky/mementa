"""Where was this taken, 1 of 3: small upright copies of the photos, marks in each that can be found again (ALIKED), and the same marks in other photos (LightGlue).
Started by mementa/where.py. It reads the photos and writes only into the folder of the job."""
import hashlib, json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import job, tell
import numpy as np
import torch
from datetime import datetime
from PIL import Image, ImageOps

J = job()
OUT, LONG, FEW, TOP = J['out'], 1600, 15, 14      # the long side of a copy; fewer same marks than this are chance; so many partners from the same day, and from other days
D = 'mps' if torch.backends.mps.is_available() else 'cuda' if torch.cuda.is_available() else 'cpu'
torch.set_num_threads(4)
for d in ('img', 'marks'):
    os.makedirs(f'{OUT}/{d}', exist_ok=True)


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()[:12]


def opened(path, name):
    """the picture. A Mac turns the format of an iPhone into JPEG by itself"""
    if path.lower().endswith(('.heic', '.heif')):
        if sys.platform != 'darwin':
            raise OSError
        path, src = f'{OUT}/img/{name}.heic.jpg', path
        subprocess.run(['sips', '-s', 'format', 'jpeg', '-s', 'formatOptions', '92', src, '--out', path], check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    im = Image.open(path)
    im.load()
    return im


def copies():
    """the list of photos. The name of each is made from what is in it, so a photo keeps its name when more photos come"""
    photos, bad, n = {}, [], len(J['photos'])
    for k, (path, label) in enumerate(J['photos']):
        try:
            name = digest(path)
            if name in photos:
                bad.append([label, 'This photo is there twice.'])
                continue
            im = opened(path, name)
            x = im.getexif()
            e = x.get_ifd(0x8769)
            try:
                when = datetime.strptime(str(e.get(0x9003) or ''), '%Y:%m:%d %H:%M:%S').isoformat()
            except ValueError:
                when = None
            f35 = float(e.get(0xA405) or 0) or None
            im = ImageOps.exif_transpose(im).convert('RGB')
            im.thumbnail((LONG, LONG), Image.LANCZOS)
            if not os.path.exists(f'{OUT}/img/{name}.jpg'):
                im.save(f'{OUT}/img/{name}.jpg', quality=90)
                im.thumbnail((480, 480), Image.LANCZOS)
                im.save(f'{OUT}/img/{name}-s.jpg', quality=80)
            im = Image.open(f'{OUT}/img/{name}.jpg')
            model = str(x.get(0x0110) or '').strip()
            photos[name] = dict(name=name, file=label, w=im.width, h=im.height, f=f35 / 36 * LONG if f35 else None, camera=f'{model} {f35}' if model and f35 else None, when=when)
        except (OSError, ValueError, SyntaxError, subprocess.CalledProcessError):
            bad.append([label, 'This file could not be opened.'])
        if k % 10 == 9:
            tell(step='copies', done=k + 1, of=n)
    day, last = 0, None      # a visit: photos with less than six hours between them. A photo without a day is a visit of its own, because nobody knows
    for e in sorted((e for e in photos.values() if e['when']), key=lambda e: e['when']):
        t = datetime.fromisoformat(e['when'])
        day += last is None or (t - last).total_seconds() > 6 * 3600
        last, e['visit'] = t, f'visit {day}'
    for e in photos.values():
        e.setdefault('visit', 'no day ' + e['name'])
    return photos, bad


def marks(names):
    from kornia.feature import ALIKED
    todo = [n for n in names if not os.path.exists(f'{OUT}/marks/{n}.npz')]
    if not todo:
        return
    net = ALIKED('aliked-n16', max_num_keypoints=3072, detection_threshold=.01)
    net.load_state_dict(torch.load(J['models'] + '/where/aliked-n16.pth', map_location='cpu', weights_only=True))
    net = net.eval().to(D)
    for k, n in enumerate(todo):
        im = torch.tensor(np.asarray(Image.open(f'{OUT}/img/{n}.jpg').convert('RGB'))).permute(2, 0, 1).float() / 255
        with torch.inference_mode():
            f = net(im[None].to(D))[0]
        best = torch.argsort(f.detection_scores if hasattr(f, 'detection_scores') else f.keypoint_scores, descending=True).cpu().numpy()
        np.savez(f'{OUT}/marks/{n}.npz', at=f.keypoints.cpu().numpy().astype('f4')[best], what=f.descriptors.cpu().numpy().astype('f2')[best])
        if k % 10 == 9:
            tell(step='marks', done=k + 1, of=len(todo))


def likeness(what, most=512):
    """how many of the strongest marks of each two photos choose each other: a quick look, before the slow one"""
    N = len(what)
    A = torch.zeros(N, most, what[0].shape[1])
    for i, d in enumerate(what):
        A[i, :min(most, len(d))] = torch.nn.functional.normalize(d[:most], dim=1)
    A, S = A.to(D), np.zeros((N, N))
    for i in range(N):
        for a in range(0, N, 64):
            C = torch.einsum('id,njd->nij', A[i], A[a:a + 64])
            v, right = C.max(2)
            back = C.max(1).indices
            S[i, a:a + 64] = ((torch.gather(back, 1, right) == torch.arange(most, device=D)) & (v > .75)).sum(1).cpu().numpy()
    return S + S.T


def pairs(photos, S):
    """each photo with the ones most like it: half of them from OTHER days; of one burst (two minutes) three at most"""
    L, P = list(photos.values()), {}
    burst = lambda e: (e['visit'], int(datetime.fromisoformat(e['when']).timestamp() // 120)) if e['when'] else e['name']
    for i, e in enumerate(L):
        kind, same = {True: 0, False: 0}, {}
        for j in np.argsort(-S[i], kind='stable'):
            o, b = L[j], burst(L[j])
            k = o['visit'] == e['visit']
            if j == i or same.get(b, 0) >= 3 or kind[k] >= TOP:
                continue
            same[b] = same.get(b, 0) + 1
            kind[k] += 1
            P[tuple(sorted((e['name'], o['name'])))] = S[i, j]
            if min(kind.values()) >= TOP:
                break
    return sorted(P, key=lambda p: -P[p])


def matches(photos, at, what, P):
    from kornia.feature import LightGlue
    f = OUT + '/matches.npz'
    M = dict(np.load(f)) if os.path.exists(f) else {}
    todo = [p for p in P if ' '.join(p) not in M]
    if todo:
        net = LightGlue(features=None, input_dim=128, add_scale_ori=False, depth_confidence=.95, width_confidence=.99, filter_threshold=.1)
        w = torch.load(J['models'] + '/where/aliked-lightglue.pth', map_location='cpu', weights_only=True)
        for i in range(net.conf.n_layers):      # the names of the parts in the file are the older ones
            w = {k.replace(f'self_attn.{i}', f'transformers.{i}.self_attn').replace(f'cross_attn.{i}', f'transformers.{i}.cross_attn'): v for k, v in w.items()}
        lost = net.load_state_dict(w, strict=False)
        if [k for k in lost.missing_keys if 'confidence_thresholds' not in k]:
            raise SystemExit(f'LightGlue does not fit its file: {lost}')
        net = net.eval().to(D)
        side = lambda n: dict(keypoints=at[n][None].to(D), descriptors=what[n][None].to(D), image_size=torch.tensor([[photos[n]['w'], photos[n]['h']]]).float().to(D))
        for k, (a, b) in enumerate(todo):
            with torch.inference_mode():
                M[f'{a} {b}'] = net({'image0': side(a), 'image1': side(b)})['matches'][0].cpu().numpy().astype('i4').reshape(-1, 2)
            if k % 25 == 24:
                tell(step='matches', done=k + 1, of=len(todo))
            if k % 400 == 399:
                keep(f, M)
        keep(f, M)
    return {k: M[k] for k in map(' '.join, P)}


def keep(f, M):
    np.savez(f + '.new.npz', **M)
    os.replace(f + '.new.npz', f)


photos, bad = copies()
if len(photos) > 1:
    marks(photos)
    at, what = {}, {}
    for n in photos:
        z = np.load(f'{OUT}/marks/{n}.npz')
        at[n], what[n] = torch.tensor(z['at']), torch.tensor(z['what'].astype('f4'))
    M = matches(photos, at, what, pairs(photos, likeness(list(what.values()))))
    np.savez(OUT + '/pairs.npz', **{k: m for k, m in M.items() if len(m) >= FEW})
with open(OUT + '/photos.json', 'w', encoding='utf-8') as f:
    json.dump(dict(photos=list(photos.values()), bad=bad), f, ensure_ascii=False)
tell(step='matches', photos=len(photos), days=len({e['visit'] for e in photos.values() if e['when']}), bad=len(bad), on=D)
