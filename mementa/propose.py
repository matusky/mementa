"""Things that somebody seems to have said in a recording. They wait here until a person says "that is right". Only then they are written down.

An AI makes proposals with: mementa.py propose file.json. Without an AI, "find" looks for a few plain sentences by itself."""
import json, os, re, secrets, time
from .dates import tidy
from .store import Stop

HELP = """{"said_by": "Rosa", "item": "recordings/interviews/tape 1.m4a",        who speaks, and where
 "proposals": [
  {"t0": 192.5, "quote": "I was born in Bern in 1931",                    the second, and the words as they stand in the recording. Other words are refused
   "records": [{"do": "fact", "person": "Rosa Example", "kind": "birth", "date": "1931", "place": "Bern"}]}      as in mementa.py write --help
 ]}
Nothing is written into the archive. A person sees each one with its place in the recording, hears it, and says yes or no."""
MAY = ('fact', 'item', 'in', 'name', 'person', 'living', 'story')


def path(store):
    return store.folder + '/said/proposals.json'


def load(store):
    try:
        with open(path(store), encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return []


def save(store, l):
    os.makedirs(os.path.dirname(path(store)), exist_ok=True)
    fd = os.open(path(store) + '.new', os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
    with open(fd, 'w', encoding='utf-8') as f:
        json.dump(l, f, ensure_ascii=False, indent=1)
    os.replace(path(store) + '.new', path(store))


plain = lambda t: ' '.join(re.findall(r'\w+', t.lower()))


def add(store, data, look=True):
    if not data.get('said_by'):
        raise Stop('Say who speaks: "said_by".')
    r = store.one('SELECT id, title, date, path FROM item WHERE (id=? OR path=?) AND id NOT IN (SELECT item_id FROM waits)', data.get('item'), data.get('item'))
    if not r:
        raise Stop(f'There is no recording {data.get("item")}.')
    words = plain(' '.join(x[0] for x in store.all('SELECT text FROM passage WHERE item_id=? ORDER BY n', r['id'])))
    l, new = load(store), []
    for p in data.get('proposals') or []:
        if not p.get('quote') or not p.get('records'):
            raise Stop('Each proposal needs "quote" and "records".')
        if look and plain(p['quote']) not in words:
            raise Stop(f'These words are not in the recording: "{p["quote"]}". Nothing was kept.')
        if any(o.get('do') not in MAY for o in p['records']):
            raise Stop(f'A proposal may hold only: {", ".join(MAY)}.')
        if any(q['item'] == r['id'] and q['records'] == p['records'] for q in l):
            continue
        new.append(dict(id=secrets.token_hex(5), item=r['id'], t0=p.get('t0'), said_by=data['said_by'], source=data.get('source') or f'{r["title"] or os.path.basename(r["path"])}', quote=p['quote'], records=p['records'], state='waits', at=int(time.time())))
    save(store, l + new)
    return len(new)


def say(store, o):
    """one record in plain words"""
    def who(x):
        r = x and store.one('SELECT name FROM person WHERE id=?', x)
        return r[0] if r else x
    kind = dict(birth='born', death='died', home='lived', work='worked', partner='with', parent='child of', married='married', school='went to school').get(o.get('kind'), o.get('kind'))
    if o['do'] == 'fact':
        return ' '.join(str(x) for x in (who(o.get('person')), kind, who(o.get('other')), o.get('date'), o.get('place') and 'in ' + o['place'], o.get('text')) if x)
    if o['do'] == 'item':
        return ', '.join(str(o[k]) for k in ('title', 'date', 'place', 'note') if o.get(k))
    if o['do'] == 'in':
        return f"{who(o.get('person'))} is in this picture"
    if o['do'] == 'story':
        return f"{o.get('title')}: {o.get('text')}"
    return ' '.join(str(who(v)) for k, v in o.items() if k not in ('do', 'as'))


def waiting(store):
    return [dict(p, says=[say(store, o) for o in p['records']], one=p['records'][0] if len(p['records']) == 1 and p['records'][0]['do'] in ('fact', 'item') else None) for p in load(store) if p['state'] == 'waits' and store.one("SELECT 1 FROM item WHERE id=? AND sees<>'held'", p['item'])]


def answer(store, i, yes, by, date=None, place=None):
    """yes: it is written down as said by the speaker. The person may put the date or the place right first."""
    from . import write
    if not by:
        raise Stop('Say who looked at it.')
    l = load(store)
    p = next((p for p in l if p['id'] == i and p['state'] == 'waits'), None)
    if not p:
        raise Stop('This one is answered already.')
    if yes:
        records = [dict(o) for o in p['records']]
        if len(records) == 1 and records[0]['do'] in ('fact', 'item'):
            for k, v in (('date', date), ('place', place)):
                if v is not None:
                    records[0][k] = tidy(v) if k == 'date' else v
                    if not v:
                        records[0].pop(k)
        t = p['t0']
        at = f', at {int(t // 60)}:{int(t % 60):02}' if t is not None else ''
        write.run(store, dict(said_by=p['said_by'] if p['said_by'] != 'the film' else by, source=f"{p['source']}{at}, checked by {by}", source_item=p['item'], records=records))
    p.update(state='yes' if yes else 'no', by=by)
    save(store, l)


Y = r'(?P<date>(?:(?:about |around )?(?:(?:January|February|March|April|May|June|July|August|September|October|November|December)(?: \d{1,2}(?:st|nd|rd|th)?,?)? )?(?:1[89]|20)\d\d))'
P = r'(?P<place>(?-i:[A-Z])[\w.\'-]+(?:,? (?-i:[A-Z])[\w.\'-]+){0,3})'


def find(words, speaker, people):
    """words: [(second, line)]. people: {name: id}. Only sentences that are as plain as "I was born in 1931 in Bern"."""
    forms = [(rf"\bI was born (?:on |in )?{Y}(?:,? in {P})?", 'birth'), (rf"\bI was born in {P},? (?:on |in )?{Y}", 'birth'), (rf"\bwe (?:got|were) married (?:on |in )?{Y}(?:,? in {P})?", 'married'),
             (rf"\b(?:I|we) moved to {P},? in {Y}", 'home'), (rf"\bin {Y},? (?:I|we) moved to {P}", 'home')]
    out = []

    def fact(t, m, who, kind):
        d = m.groupdict()
        o = dict(do='fact', person=who, kind=kind, date=tidy(re.sub(r'(?<=\d)(st|nd|rd|th)|,', '', d['date'].replace('around', 'about'))))
        if d.get('place'):
            o['place'] = d['place'].rstrip('.')
        out.append(dict(t0=t, quote=m[0], records=[o]))
    for t, s in words:
        for f, kind in forms if speaker else ():
            m = re.search(f, s, re.I)
            if m:
                fact(t, m, speaker, kind)
                break
        for name, i in people.items():
            for f, kind in ((r'was born', 'birth'), (r'(?:died|passed away)', 'death')):
                m = re.search(rf'\b{re.escape(name)} {f} (?:on |in )?{Y}(?:,? in {P})?', s, re.I)
                if m:
                    fact(t, m, i, kind)
    return out
