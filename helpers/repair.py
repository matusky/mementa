"""Makes a repaired copy of one picture. The steps come in this order, each only when it was asked for:
turn, straight, edges, color (faded), dust, scratches (LaMa), portraits (GFPGAN), paint (DDColor), sharp.
The original is only read."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import job, picture, tell
import cv2, numpy as np

cv2.setNumThreads(4)
j = job()
gray = lambda im: cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)


def turn(im, deg):
    return cv2.rotate(im, {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}[int(deg) % 360]) if int(deg) % 360 else im


def outline(im):
    """the four corners of the photo on a plain scanner bed, or None"""
    k = 900 / max(im.shape[:2])
    s = cv2.GaussianBlur(cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), (5, 5), 0).astype(np.float32)
    h, w = s.shape[:2]
    edge = np.concatenate([s[:6].reshape(-1, 3), s[-6:].reshape(-1, 3), s[:, :6].reshape(-1, 3), s[:, -6:].reshape(-1, 3)])
    bed = np.median(edge, 0)
    if np.mean(np.abs(edge - bed).max(1) < 14) < .8:      # no even bed round it
        return None
    m = (np.abs(s - bed).max(2) > 18).astype(np.uint8)
    m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5))), cv2.MORPH_CLOSE, np.ones((25, 25)))
    m[:3] = m[-3:] = m[:, :3] = m[:, -3:] = 0
    c = max(cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0], key=cv2.contourArea, default=None)
    if c is None or not .15 < cv2.contourArea(c) / (w * h) < .985:
        return None
    r = cv2.minAreaRect(c)
    if cv2.contourArea(c) / (r[1][0] * r[1][1] + 1e-9) < .9:
        return None
    return (r[0][0] / k, r[0][1] / k), (r[1][0] / k, r[1][1] / k), r[2]


def edges(im):
    """cuts off the scanner bed round a print, and sets the print straight"""
    r = outline(im)
    if not r:
        return im, False
    (cx, cy), (w, h), a = r
    while abs(a) > 45:      # the older and newer OpenCV count these angles differently
        a, w, h = a - 90 * np.sign(a), h, w
    if abs(a) > 20:
        return im, False
    M = cv2.getRotationMatrix2D((cx, cy), a, 1)
    M[0, 2] += w / 2 - cx
    M[1, 2] += h / 2 - cy
    e = max(2, int(min(w, h) * .004))
    out = cv2.warpAffine(im, M, (int(w), int(h)), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return out[e:-e, e:-e], True


def straight(im, deg):
    """turns by a few degrees and cuts the empty corners away"""
    h, w = im.shape[:2]
    a = np.radians(abs(deg))
    k = max((w * np.cos(a) + h * np.sin(a)) / w, (w * np.sin(a) + h * np.cos(a)) / h)
    return cv2.warpAffine(im, cv2.getRotationMatrix2D((w / 2, h / 2), -deg, k), (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def color(im):
    """faded prints: each color gets its full range back, two thirds of the way. A gray picture stays gray."""
    h, w = im.shape[:2]
    mid = im[h // 25:h - h // 25, w // 25:w - w // 25].reshape(-1, 3)
    plain = float(np.mean(mid.max(1).astype(int) - mid.min(1))) < 6
    lo, hi = (np.percentile(mid, p, axis=0).astype(np.float32) for p in (.4, 99.6))
    if plain:
        lo[:], hi[:] = lo.mean(), hi.mean()
    x = im.astype(np.float32)
    full = (x - lo) * 250 / np.maximum(hi - lo, 40) + 3
    out = x * .33 + full * .67
    if not plain:      # what should be gray is a little less yellow or red
        m = out.reshape(-1, 3)[::97].mean(0)
        out *= (1 + .5 * (m.mean() / np.maximum(m, 1) - 1)).astype(np.float32)
    return np.clip(out, 0, 255).astype(np.uint8)


def specks(im, strong=1.0):
    """small and thin things that are much lighter or darker than what is round them, away from busy places"""
    g = gray(im)
    s = max(5, int(max(g.shape) / 220) | 1)
    e = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (s, s))
    d = cv2.max(cv2.morphologyEx(g, cv2.MORPH_TOPHAT, e), cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, e)).astype(np.float32)
    f = g.astype(np.float32)
    around = cv2.medianBlur(g, 5).astype(np.float32)
    busy = np.sqrt(np.maximum(0, cv2.blur(around * around, (s * 5, s * 5)) - cv2.blur(around, (s * 5, s * 5)) ** 2))
    m = (d > np.maximum(18, busy * 2.2) / strong).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    keep = np.zeros(n, bool)
    keep[1:] = (st[1:, 4] >= 2) & (np.minimum(st[1:, 2], st[1:, 3]) < s * 4) | (np.maximum(st[1:, 2], st[1:, 3]) > s * 8)
    m = keep[lab].astype(np.uint8)
    # many of them close together are twigs, grass or lace, and those belong to the picture
    z = max(g.shape) // 12 | 1
    crowd = cv2.blur(m.astype(np.float32), (z, z)) > .025
    n, lab = cv2.connectedComponents(m, connectivity=8)
    hit = np.bincount(lab.ravel(), weights=crowd.ravel(), minlength=n) / np.maximum(np.bincount(lab.ravel(), minlength=n), 1)
    m = ((hit < .5) & (np.arange(n) > 0))[lab].astype(np.uint8)
    for x, y, w, h in people(im):      # eyes, teeth and jewels are no dust
        m[max(0, y):y + h, max(0, x):x + w] = 0
    return cv2.dilate(m, np.ones((3, 3), np.uint8))


def people(im):
    f = j['models'] + '/yunet.onnx'
    if not os.path.exists(f):
        return []
    k = min(1, 1280 / max(im.shape[:2]))
    s = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    r = cv2.FaceDetectorYN.create(f, '', (s.shape[1], s.shape[0]), .7).detect(s)[1]
    return [] if r is None else [[int(v / k) for v in q[:4]] for q in r]


def dust(im):
    m = specks(im)
    if m.mean() > .06:      # so much is no dust, it is the picture
        return im, 0
    return cv2.inpaint(im, m, 3, cv2.INPAINT_TELEA), int(cv2.connectedComponents(m)[0] - 1)


def lama(im, mask):
    """fills what is white in the mask. In parts of 512 points, so that the rest stays exactly as it is."""
    net = cv2.dnn.readNetFromONNX(j['models'] + '/lama.onnx')
    out, S = im.copy(), 512
    h, w = im.shape[:2]
    H, W = max(h, S), max(w, S)
    out = cv2.copyMakeBorder(out, 0, H - h, 0, W - w, cv2.BORDER_REFLECT_101)
    mask = cv2.copyMakeBorder((mask > 0).astype(np.uint8), 0, H - h, 0, W - w, cv2.BORDER_CONSTANT)
    for y in sorted({min(y, H - S) for y in range(0, H, S - 96)}):
        for x in sorted({min(x, W - S) for x in range(0, W, S - 96)}):
            m = mask[y:y + S, x:x + S]
            if not m.any():
                continue
            p = out[y:y + S, x:x + S]
            net.setInput(cv2.dnn.blobFromImage(p, 1 / 255.), 'image')
            net.setInput(cv2.dnn.blobFromImage(m.astype(np.float32)), 'mask')
            r = np.clip(net.forward()[0].transpose(1, 2, 0), 0, 255)
            a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.2)[..., None]
            a = np.maximum(a, m[..., None])
            out[y:y + S, x:x + S] = (p * (1 - a) + r * a).astype(np.uint8)
            mask[y:y + S, x:x + S] = 0
    return out[:h, :w]


def load(name):
    import torch, spandrel
    if name == 'ddcolor':
        if not hasattr(torch.jit, 'script'):      # newer PyTorch is without it, and here it only made things faster
            torch.jit.script = lambda f, *a, **k: f
        import spandrel_extra_arches
        spandrel_extra_arches.install()
    torch.set_num_threads(4)
    return torch, spandrel.ModelLoader(device='cpu').load_from_file(f"{j['models']}/{name}.pth").eval()


PLACES = np.array([[192.98138, 239.94708], [318.90277, 240.1936], [256.63416, 314.01935], [201.26117, 371.41043], [313.08905, 371.15118]], np.float32)      # where eyes, nose and mouth lie in the pictures that GFPGAN learned from


def portraits(im, part=.75):
    """draws each face again and lays it back over the old one, with a soft edge and a quarter of the old face in it"""
    k = min(1, 1280 / max(im.shape[:2]))
    s = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    r = cv2.FaceDetectorYN.create(j['models'] + '/yunet.onnx', '', (s.shape[1], s.shape[0]), .75).detect(s)[1]
    if r is None:
        return im, 0
    torch, m = load('gfpgan')
    out, n = im.astype(np.float32), 0
    for f in r:
        pts = (f[4:14].reshape(5, 2) / k).astype(np.float32)
        M, _ = cv2.estimateAffinePartial2D(pts, PLACES, method=cv2.LMEDS)
        if M is None:
            continue
        a = cv2.warpAffine(im, M, (512, 512), borderMode=cv2.BORDER_REFLECT_101)
        t = torch.from_numpy(a[..., ::-1].copy()).permute(2, 0, 1)[None].float() / 255
        with torch.no_grad():
            b = m(t)[0].clamp(0, 1).permute(1, 2, 0).numpy()[..., ::-1] * 255
        if np.mean(np.abs(a.max(2).astype(int) - a.min(2))) < 6:
            b = np.repeat(gray(b.astype(np.uint8))[..., None], 3, 2).astype(np.float32)
        soft = np.zeros((512, 512), np.float32)
        soft[48:-48, 48:-48] = part
        soft = cv2.GaussianBlur(soft, (0, 0), 16)
        I = cv2.invertAffineTransform(M)
        size = (im.shape[1], im.shape[0])
        w = cv2.warpAffine(soft, I, size)[..., None]
        out = out * (1 - w) + cv2.warpAffine(b.astype(np.float32), I, size, flags=cv2.INTER_AREA) * w
        n += 1
    return np.clip(out, 0, 255).astype(np.uint8), n


def paint(im):
    """the light of the picture stays, the colors are guessed"""
    torch, m = load('ddcolor')
    L = cv2.cvtColor(im.astype(np.float32) / 255, cv2.COLOR_BGR2Lab)[..., :1]
    s = cv2.resize(im.astype(np.float32) / 255, (512, 512))
    l = cv2.cvtColor(s, cv2.COLOR_BGR2Lab)[..., :1]
    g = cv2.cvtColor(np.concatenate([l, np.zeros_like(l), np.zeros_like(l)], 2), cv2.COLOR_Lab2RGB)
    with torch.no_grad():
        ab = m.model(torch.from_numpy(g).permute(2, 0, 1)[None].float())[0].permute(1, 2, 0).numpy()
    ab = cv2.resize(ab, (im.shape[1], im.shape[0]))
    return (np.clip(cv2.cvtColor(np.concatenate([L, ab.reshape(*im.shape[:2], 2)], 2).astype(np.float32), cv2.COLOR_Lab2BGR), 0, 1) * 255).round().astype(np.uint8)


def sharp(im):
    y = cv2.cvtColor(im, cv2.COLOR_BGR2YCrCb)
    l = y[..., 0].astype(np.float32)
    soft = cv2.GaussianBlur(l, (0, 0), max(1, max(l.shape) / 1600))
    d = l - soft
    y[..., 0] = np.clip(l + .6 * np.where(np.abs(d) > 2, d, 0), 0, 255).astype(np.uint8)
    return cv2.cvtColor(y, cv2.COLOR_YCrCb2BGR)


im = picture(j['src'])
if im is None:
    sys.exit('This picture cannot be read here.')
did, S = [], j['steps']
if S.get('turn'):
    im = turn(im, S['turn'])
    did.append('turned')
if S.get('edges'):
    im, ok = edges(im)
    did += ['edges cut off'] * ok
if S.get('straight'):
    im = straight(im, float(S['straight']))
    did.append('set straight')
if S.get('color'):
    im = color(im)
    did.append('faded color and light brought back')
if S.get('scratches'):
    if S.get('mask'):      # what the person painted over on the page
        m = cv2.resize(cv2.cvtColor(picture(S['mask']), cv2.COLOR_BGR2GRAY), (im.shape[1], im.shape[0])) > 127
    else:
        m = specks(im, 1.25)
    if 0 < m.mean() <= .3:
        im = lama(im, m)
        did.append('scratches and stains filled in by a program (LaMa)')
if S.get('dust'):
    im, n = dust(im)
    did += ['dust and small scratches taken out'] * bool(n)
faces = 0
if S.get('portraits'):
    im, faces = portraits(im)
    did += [f'{faces} face{"s" * (faces > 1)} drawn again by a program (GFPGAN)'] * bool(faces)
if S.get('paint'):
    im = paint(im)
    did.append('colors guessed by a program (DDColor)')
if S.get('sharp'):
    im = sharp(im)
    did.append('a little sharper')
ok, b = cv2.imencode('.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, 94])
with open(j['out'], 'wb') as f:
    f.write(b.tobytes())
tell(did=did, faces=faces, color=int(bool(S.get('paint'))), size=[im.shape[1], im.shape[0]])
