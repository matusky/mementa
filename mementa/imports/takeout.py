"""What Google Photos knows about the pictures in originals/takeout (an unpacked Google Takeout): day, place, words, and the names of its face groups.

A name from Google is only a label. It joins no person until somebody in the family says who it is."""
import datetime, json, os, re
from .folder import files


def partner(js, there):
    """the picture of a .json file. Google cuts long names, and writes the number of a double in two ways."""
    d, n = os.path.split(js)
    stem = n[:-5]
    num = re.search(r'\((\d+)\)$', stem)
    if num:
        stem = stem[:num.start()]
    stem = re.sub(r'\.s[uplementa\-tdi]*$', '', stem) if re.search(r'\.s[uplementa\-tdi]*$', stem) else stem      # ".supplemental-metadata", often cut short
    a, e = os.path.splitext(stem)
    names = [f'{a}({num[1]}){e}'] if num else [stem]
    here = there.get(d, [])
    hit = [x for x in here if x in names]
    if not hit and not num and len(stem) >= 40:
        hit = [x for x in here if x.startswith(stem)]
    if len(hit) != 1:
        return []
    a, e = os.path.splitext(hit[0])
    return [os.path.join(d, x).replace(os.sep, '/') for x in here if x == hit[0] or x == a + '-edited' + e]


def run(store, originals, say=print):
    all_ = list(files(originals, 'takeout'))
    if not all_:
        return
    there = {}
    for p in all_:
        if not p.endswith('.json'):
            d, n = os.path.split(p)
            there.setdefault(d, []).append(n)
    item = {r['path']: r for r in store.all('SELECT * FROM item')}
    read = alone = 0
    with store.change('add what Google Photos knows') as ch:
        for p in all_:
            if not p.endswith('.json'):
                continue
            try:
                with open(os.path.join(originals, p), encoding='utf-8') as f:
                    j = json.load(f)
            except (ValueError, OSError):
                continue
            if not isinstance(j, dict) or 'photoTakenTime' not in j:
                continue      # an album or a list, not a picture
            hits = [item[x] for x in partner(p, there) if x in item]
            if not hits:
                alone += 1
                continue
            for r in hits:
                read += 1
                new = {}
                if not r['date'] and r['date_from'] != 'scan' or r['date_from'] == 'file name':
                    try:
                        t = int(j['photoTakenTime']['timestamp'])
                        new.update(date=str((datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=t)).date()), date_from='google')
                    except (KeyError, ValueError, OverflowError, TypeError):
                        pass
                g = j.get('geoData') or {}
                if r['lat'] is None and (g.get('latitude') or g.get('longitude')):
                    new.update(lat=g['latitude'], lon=g['longitude'], place_from='google')
                if not r['note'] and j.get('description'):
                    new['note'] = str(j['description'])
                if new:
                    ch.set('item', r['id'], **new)
                for q in j.get('people') or []:
                    if q.get('name'):
                        label(ch, 'Google Photos', q['name'], r['id'])
    say(f'Google Photos: {read} pictures with a note from Google, {alone} notes without their picture.')


def label(ch, system, text, item, box=None):
    r = ch.db.execute('SELECT * FROM label WHERE system=? AND text=?', (system, text)).fetchone()
    i = r['id'] if r else ch.add('label', system=system, text=text)
    if not ch.db.execute('SELECT 1 FROM item_label WHERE item_id=? AND label_id=?', (item, i)).fetchone():
        ch.add('item_label', item_id=item, label_id=i, box=box)
        who = r and r['person_id']
        if who and not ch.db.execute("SELECT 1 FROM item_person WHERE item_id=? AND person_id=? AND role='in'", (item, who)).fetchone():
            ch.add('item_person', item_id=item, person_id=who, box=box, said_by=r['said_by'])
