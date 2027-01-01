"""Looks at new photos and films and says what a person should look at first. In: files, and which of the two programs may look. Out: one line for each file, with its marks. No picture is kept or sent.

papers: PP-OCRv3 finds where text stands. Much of it: a letter, a card, a form, a screen.
sexual: a small model that was made to find sexual pictures, and a few cruel ones. It says for each picture which of three kinds is the likeliest: NSFL, NSFW or SFW. The mark is that answer, as its maker measured it: there is no number of ours in between."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import job, picture, tell
import cv2, numpy as np

j = job()
cv2.setNumThreads(4)
text = safe = None
if 'papers' in j['checks']:
    text = cv2.dnn_TextDetectionModel_DB(cv2.dnn.readNet(j['models'] + '/text.onnx'))
    text.setBinaryThreshold(.3)
    text.setPolygonThreshold(.5)
    text.setUnclipRatio(2.0)
    text.setMaxCandidates(400)
    text.setInputMean((123.675, 116.28, 103.53))
    text.setInputScale(1 / 255 / np.array([.229, .224, .225]))
if 'sexual' in j['checks']:
    import onnxruntime
    how = onnxruntime.SessionOptions()
    how.intra_op_num_threads = 4
    safe = onnxruntime.InferenceSession(j['models'] + '/sexual.onnx', how, providers=['CPUExecutionProvider'])


def paper(im):
    """five pieces of text or more, on a good part of the picture"""
    h, w = im.shape[:2]
    k = 960 / max(h, w)
    a = cv2.resize(im, (max(32, round(w * k / 32) * 32), max(32, round(h * k / 32) * 32)), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR)
    text.setInputSize((a.shape[1], a.shape[0]))
    boxes = text.detect(a)[0]
    full = sum(cv2.contourArea(np.float32(b)) for b in boxes) / (a.shape[0] * a.shape[1])
    return len(boxes) >= 5 and full >= .03      # tried on made-up papers and the sample photos: docs/NEW.md


def sexual(im):
    x = cv2.cvtColor(cv2.resize(im, (224, 224), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB).astype(np.float32).transpose(2, 0, 1)[None]
    p = safe.run(None, {safe.get_inputs()[0].name: x})[0][0]
    if len(p) != 3 or not np.isfinite(p).all():
        raise ValueError('no answer')
    return int(p.argmax()) != 2


def look(im):
    return {n for n, f, m in (('paper', paper, text), ('sexual', sexual, safe)) if m is not None and f(im)}


def film(path):
    """a picture of every fourth second, of every second in a short film. One that gets a mark is enough. Not read to its end: no answer"""
    v = cv2.VideoCapture(path)
    fps, n = v.get(cv2.CAP_PROP_FPS), v.get(cv2.CAP_PROP_FRAME_COUNT)
    if not v.isOpened() or not 1 <= fps <= 1000 or n < 1:
        raise ValueError('not a film that can be read')
    step, out, k = max(1, round(fps * (4 if n / fps >= 12 else 1))), set(), 0
    while v.grab():
        if k % step == 0:
            ok, im = v.retrieve()
            if not ok:
                raise ValueError('a picture that cannot be read')
            out |= look(im)
        k += 1
    if k < n * .95 - fps:
        raise ValueError('it was not read to its end')
    return out


for x in j['items']:
    try:
        if x['film']:
            m = film(x['path'])
        else:
            im = picture(x['path'])
            if im is None:
                raise ValueError('not a picture that can be read')
            m = look(im)
        tell(id=x['id'], marks=sorted(m))
    except (ValueError, cv2.error, RuntimeError, MemoryError):
        tell(id=x['id'], error='cannot be read')
