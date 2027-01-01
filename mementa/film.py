"""A film -> its scenes with a picture of each, and a copy that every browser plays. The film itself stays as it is."""
import os, re, subprocess
from . import picture, tools
from .store import Stop


def scenes(path, line=.32, least=2.0):
    """the seconds at which a new scene begins"""
    r = subprocess.run([tools.program('ffmpeg'), '-hide_banner', '-threads', '4', '-i', path, '-an', '-vf', f"scale=320:-2,select='gt(scene,{line})',showinfo", '-f', 'null', '-'], stdin=subprocess.DEVNULL, capture_output=True, text=True, errors='replace')
    if r.returncode:
        raise Stop('This film cannot be read.')
    out = [0.0]
    for t in re.findall(r'pts_time:\s*([\d.]+)', r.stderr):
        if float(t) - out[-1] >= least:
            out.append(round(float(t), 1))
    return out


def run(store, what, copy=True, say=print):
    if not tools.program('ffmpeg'):
        tools.need('film')
    rows = [r for r in store.all("SELECT * FROM item WHERE kind='film' AND missing=0 AND id NOT IN (SELECT item_id FROM waits) ORDER BY path") if what in ('all', r['id'], r['path'])]
    if not rows:
        raise Stop(f'There is no film {what}.')
    os.makedirs(store.folder + '/cache', exist_ok=True)
    for r in rows:
        src = f"{store.folder}/originals/{r['path']}"
        s = scenes(src)
        with store.change('the scenes of a film') as ch:
            for m in store.all('SELECT id FROM mark WHERE item_id=? AND about_id IS NULL AND question IS NULL', r['id']):
                ch.take_out('mark', m[0])
            for t in s if len(s) > 1 else []:
                ch.add('mark', item_id=r['id'], t0=t, said_by='ffmpeg')
        to = f"{store.folder}/cache/{r['id']}-w.mp4"
        done = copy and (os.path.exists(to) or picture.plays_everywhere(src, to))
        say(f"{r['path']}: {len(s)} scene{'s' * (len(s) > 1)}" + (', and a copy for the pages' if done else ''))
