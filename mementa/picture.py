"""What a picture file says about itself, a copy that says nothing, and small sizes. Only JPEG and PNG are read here, without any package."""
import os, shutil, struct, subprocess
from .tools import program

SCANNERS = ('scan', 'epson', 'canoscan', 'perfection', 'coolscan', 'fujitsu', 'plustek')


def segments(b):
    """the parts of a JPEG before the picture itself: (marker, start, end)"""
    i = 2
    while i + 4 <= len(b) and b[i] == 0xFF:
        m = b[i + 1]
        if m == 0xFF:
            i += 1
            continue
        if m == 0xDA:
            break
        n = 2 + struct.unpack('>H', b[i + 2:i + 4])[0]
        yield m, i, i + n
        i += n


def _exif(t):
    """a TIFF block -> {tag: value} for the few tags that matter"""
    e = {b'II': '<', b'MM': '>'}.get(t[:2])
    out = {}
    if not e:
        return out
    size = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1, 9: 4, 10: 8}

    def folder(at, name):
        n = struct.unpack(e + 'H', t[at:at + 2])[0]
        for k in range(min(n, 500)):
            p = at + 2 + 12 * k
            tag, typ, cnt = struct.unpack(e + 'HHI', t[p:p + 8])
            ln = size.get(typ, 0) * cnt
            if not ln or ln > 4096:
                continue
            q = p + 8 if ln <= 4 else struct.unpack(e + 'I', t[p + 8:p + 12])[0]
            v = t[q:q + ln]
            if typ == 2:
                v = v.split(b'\0')[0].decode('utf-8', 'replace').strip()
            elif typ in (3, 4):
                v = struct.unpack(e + ('H' if typ == 3 else 'I') * cnt, v)[0]
            elif typ == 5:
                v = [a / b if b else 0 for a, b in struct.iter_unpack(e + 'II', v)]
            out[name, tag] = v
    folder(struct.unpack(e + 'I', t[4:8])[0], 'main')
    for tag, name in ((0x8769, 'photo'), (0x8825, 'gps')):
        if isinstance(out.get(('main', tag)), int):
            folder(out['main', tag], name)
    return out


def about(path):
    """-> dict(date, lat, lon, turned, scanned). Only what the file really says; the date on which a file was made is never used."""
    out = dict(date=None, lat=None, lon=None, turned=1, scanned=False)
    with open(path, 'rb') as f:
        b = f.read(1 << 20)
    if b[:2] != b'\xff\xd8':
        return out
    try:
        x = next((_exif(b[s + 10:e]) for m, s, e in segments(b) if m == 0xE1 and b[s + 4:s + 10] == b'Exif\0\0'), {})
    except (struct.error, IndexError):
        return out
    t = x.get(('main', 0x0112))
    out['turned'] = t if t in range(1, 9) else 1
    maker = ' '.join(str(x.get(('main', k), '')) for k in (0x010F, 0x0110, 0x0131)).lower()
    out['scanned'] = any(w in maker for w in SCANNERS)
    d = x.get(('photo', 0x9003))
    if isinstance(d, str) and d[:4].isdigit() and d[:4] > '1825' and not out['scanned']:      # a scanner writes the day of the scan
        out['date'] = d[:10].replace(':', '-')
    try:
        g = lambda r, v: (1 if x['gps', r] in ('N', 'E') else -1) * (x['gps', v][0] + x['gps', v][1] / 60 + x['gps', v][2] / 3600)
        la, lo = round(g(1, 2), 5), round(g(3, 4), 5)
        if (la or lo) and abs(la) <= 90 and abs(lo) <= 180:
            out['lat'], out['lon'] = la, lo
    except (KeyError, IndexError, TypeError):
        pass
    return out


def clean(b):
    """the same picture without place, date, camera or words. Which way up it is stays. None: this kind cannot be cleaned here."""
    if b[:2] == b'\xff\xd8':
        turned, keep, last = 1, [], 2
        for m, s, e in segments(b):
            if m == 0xE1 and b[s + 4:s + 10] == b'Exif\0\0':
                try:
                    turned = _exif(b[s + 10:e]).get(('main', 0x0112), 1)
                except (struct.error, IndexError):
                    pass
            elif not (0xE1 <= m <= 0xEF and m not in (0xE2, 0xEE) or m == 0xFE) and not (m == 0xE2 and b[s + 4:s + 15] != b'ICC_PROFILE'):
                keep.append(b[s:e])
            last = e
        up = b''
        if turned in range(2, 9):
            t = b'MM\0*\0\0\0\x08\0\x01' + struct.pack('>HHIHH', 0x0112, 3, 1, turned, 0) + b'\0\0\0\0'
            up = b'\xff\xe1' + struct.pack('>H', len(t) + 8) + b'Exif\0\0' + t
        end = b.rfind(b'\xff\xd9')      # a phone may hang a whole second file behind the picture
        first = b.find(b'\xff\xd9', last)
        return b[:2] + up + b''.join(keep) + b[last:(first if first > 0 else end) + 2]
    if b[:8] == b'\x89PNG\r\n\x1a\n':
        out, i = [b[:8]], 8
        while i + 8 <= len(b):
            n = 12 + struct.unpack('>I', b[i:i + 4])[0]
            if b[i + 4:i + 8] not in (b'tEXt', b'iTXt', b'zTXt', b'eXIf', b'tIME'):
                out.append(b[i:i + n])
            if b[i + 4:i + 8] == b'IEND':
                break
            i += n
        return b''.join(out)
    return None


def smaller(src, out, side):
    """a JPEG at most `side` wide or high. False: no program for it on this computer."""
    new = out + '.new.jpg'
    if shutil.which('magick'):
        c = ['magick', src + '[0]', '-auto-orient', '-resize', f'{side}x{side}>', '-strip', '-quality', '82', new]
    elif shutil.which('sips'):
        c = ['sips', '-s', 'format', 'jpeg', '-s', 'formatOptions', '80', '-Z', str(side), src, '--out', new]
    else:
        return False
    try:
        r = subprocess.run(c, stdin=subprocess.DEVNULL, capture_output=True, timeout=120, env={**os.environ, 'MAGICK_THREAD_LIMIT': '1'})
    except subprocess.TimeoutExpired:
        return False
    if r.returncode or not os.path.exists(new):
        return False
    os.replace(new, out)
    return True


def shape(path):
    """(width, height) of a JPEG or PNG as a person sees it, or None"""
    with open(path, 'rb') as f:
        b = f.read(1 << 20)
    if b[:8] == b'\x89PNG\r\n\x1a\n':
        return struct.unpack('>II', b[16:24])
    if b[:2] == b'\xff\xd8':
        for m, s, _ in segments(b):
            if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC) and s + 9 <= len(b):
                h, w = struct.unpack('>HH', b[s + 5:s + 9])
                return (h, w) if about(path)['turned'] > 4 else (w, h)
    return None


def cut(box, ratio):
    """one face with some room round it, 4 to 5 -> width, height, left, top, as parts of the picture. ratio: its width by its height. site.js does the same."""
    h = min(1, ratio * 1.25, max(box[3], box[2] * ratio * 1.15) * 2.1)
    w = h * .8 / ratio
    return w, h, max(0, min(1 - w, box[0] + box[2] / 2 - w / 2)), max(0, min(1 - h, box[1] + box[3] / 2 - h * .47))


def still(film, out, at=1):
    """one picture out of a film, with ffmpeg if it is there"""
    if not program('ffmpeg'):
        return False
    new = out + '.new.jpg'
    r = subprocess.run([program('ffmpeg'), '-v', 'error', '-y', '-ss', str(at), '-i', film, '-map_metadata', '-1', '-frames:v', '1', '-vf', "scale='min(960,iw)':-2", '-threads', '2', new], stdin=subprocess.DEVNULL, capture_output=True)
    if r.returncode or not os.path.exists(new):
        return False
    os.replace(new, out)
    return True


def clean_film(src, out):
    """the same film or sound without what the file says about itself: needs ffmpeg"""
    if not program('ffmpeg'):
        return False
    r = subprocess.run([program('ffmpeg'), '-v', 'error', '-y', '-i', src, '-map', '0:v:0?', '-map', '0:a:0?', '-map_metadata', '-1', '-map_metadata:s', '-1', '-map_chapters', '-1', '-c', 'copy', '-fflags', '+bitexact', out], stdin=subprocess.DEVNULL, capture_output=True)
    return r.returncode == 0


def plays_everywhere(src, out):
    """a film as every browser can play it, at most 720 lines high"""
    return _made([src], out, ['-map', '0:v:0', '-map', '0:a:0?', '-map_metadata', '-1', '-vf', "scale=-2:'min(720,trunc(ih/2)*2)',format=yuv420p", '-c:v', 'libx264', '-crf', '23', '-preset', 'fast', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', '-f', 'mp4'])


def sound_with_length(src, out):
    """the sound that a browser recorded says nothing about its length; the same sound, put into its box again, does"""
    return _made([src], out, ['-map', '0:a:0', '-c', 'copy', '-f', 'webm'])


def _made(src, out, how):
    if not program('ffmpeg'):
        return False
    new = out + '.new'
    r = subprocess.run([program('ffmpeg'), '-v', 'error', '-y', '-i', *src, *how, '-threads', '4', new], stdin=subprocess.DEVNULL, capture_output=True)
    if r.returncode or not os.path.exists(new):
        return False
    os.replace(new, out)
    return True
