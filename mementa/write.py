"""What an AI writes down for the family: one JSON file with records, each with the person who said it. All of it goes in, or nothing."""
import json, os, re, secrets
from .dates import tidy
from .imports.folder import digest
from .imports.takeout import label
from .relations import WORDS
from .store import SUM, Stop

HELP = """{"said_by": "Rosa",                       who said it. Needed. Your own guess is never a record: ask, or write a question
 "source": "Rosa told it, 27 Dec 2026",     where it is known from, for facts and stories. Left out: "Told by Rosa"
 "link": "https://...",                    the web page of that source, if there is one
 "source_item": "recordings/tape 1.m4a",   the recording, letter or picture that says it, if there is one
 "records": [
  {"do": "person", "as": "@max", "name": "Max Example", "living": "no"}      "as" gives a short name for use below in the same file. No name known: say it as they say it, "Rosa's grandfather"
  {"do": "fact", "person": "@max", "kind": "birth", "date": "1931-04-02", "place": "Bern", "text": "", "sure": "told"}
        kind: birth, death, home, work, school, war, note, ... ; parent and partner need "other": a person. {"person": child, "kind": "parent", "other": parent}
        sure: record (a paper says so), told, maybe
  {"do": "item", "item": "photos/box 1/12.jpg", "title": "", "note": "", "date": "1964-07", "place": "The lake"}      date: 1964, 1964-07, 1964-07-14, about 1964 or 1960 to 1965
        "credit" and "link": for a picture that is not the family's own, who made or keeps it, and its web page
  {"do": "item", "folder": "photos/box 1", "scan": true}     these are copies of old prints: the date of the camera is taken off, and the real one is asked
  {"do": "in", "item": "photos/box 1/12.jpg", "person": "@max", "role": "in", "sure": "told"}      role: in, wrote, speaks, named. sure: told, maybe. "t0": the second in a film. "box": [left, top, width, height] of the face, as parts of the picture
        item and in also take "items": [..] or "folder": "photos/box 1" instead of "item"
  {"do": "who", "label": "Oma", "person": "@max"}                          who a label of Google or of a face program is
  {"do": "portrait", "person": "@max", "item": "photos/box 1/12.jpg"}
  {"do": "place", "name": "The lake", "lat": 46.7, "lon": 7.7}               for the map
  {"do": "story", "title": "", "text": "", "date": "1964", "people": ["@max"], "items": ["photos/box 1/12.jpg"], "written_by": "Claude"}
  {"do": "words", "item": "recordings/tape 1.m4a", "words": [[0, "Hello"], [4.5, "It was cold."]], "by": "whisper", "checked": false}
  {"do": "question", "text": "Who drove the lorry?"}
  {"do": "answer", "question": "<id>", "answer": "Uncle Max"}                for a question with [asked]. Without "answer": nobody knows
  {"do": "nobody knows", "about": "date", "ids": ["<id>"]}     for every other question of mementa.py questions: about is its word in brackets, ids are the numbers under it. It is not asked again
  {"do": "living", "person": "@max", "value": "no"}      {"do": "name", "person": "@max", "name": "Maxl"}      {"do": "rename", "person": "@max", "name": "Max E. Example"}
  {"do": "sex", "person": "@max", "value": "M"}         M or F, for words such as aunt and uncle
  {"do": "calls", "person": "@max", "looks": "Nora Example", "word": "Grandpa Max"}      what Nora calls Max. Without it: made from the tree, "Uncle Max", or the plain name
  {"do": "kin", "person": "@lin", "word": "cousin", "other": "@max"}      Lin is the cousin of Max, when nobody knows the people in between
  {"do": "visitor", "address": "nora@example.org", "person": "Nora Example"}      who somebody is that signs in with this address. said_by is the keeper, who says yes (docs/LOOKING.md). Without "person": they wait for a yes; "says" is what they wrote about themselves
  {"do": "visitor", "address": "lin@example.org", "is": "guest", "says": "Lin"}      a "guest", or somebody "not in the tree". "off": true takes the address off the list; "change": true says that an address on the list is somebody else now
  {"do": "thing", "as": "@boat", "name": "The Lina", "what": "a wooden rowing boat"}      a car, a boat, a ring, a table: whatever the family talks about
  {"do": "pet", "as": "@rex", "name": "Rex", "what": "a brown dog"}                       it has a page like a person, and is never in the tree
  {"do": "whose", "thing": "@boat", "person": "@max", "date": "1950 to 1971"}             who had it, one record for each person. Also for a pet
  {"do": "thing fact", "thing": "@rex", "kind": "birth", "date": "1962"}      kind: birth, death, made, bought, home (where it is or was), gone, note, ... ; "date", "place", "text" and "sure" as in a fact
  {"do": "tag", "item": "photos/box 1/12.jpg", "thing": "@boat"}      it is in this picture. "items", "folder", "t0", "box" and "sure" as in "in". A face program never says this
  {"do": "animal", "items": ["photos/box 1/12.jpg"]}      there is a cat or a dog in it, and which one is asked later, on the page "Which pet is this?" (docs/THINGS.md)
  {"do": "which pet", "animal": "<id>", "pets": ["@rex"]}      the answer to one question of that page. Without "pets": "answer": not ours, no animal, not sure, or open, which takes the last answer back
  {"do": "worth", "word": "boat", "answer": "page", "thing": "@boat"}      the kind of thing has its page now, or "answer": "no": it is not proposed any more. "stories": ids of stories that tell about it
        "thing" also goes into portrait, name and rename in place of "person", and a story takes "things": ["@boat"]
  {"do": "same thing", "keep": "<thing>", "gone": "<thing>"}
  {"do": "pick", "fact": "<id>"}                         the right one of two facts that disagree
  {"do": "same", "keep": "<person>", "gone": "<person>"} two records are one person, and somebody said so
  {"do": "hold", "id": "<id>"}   {"do": "release", "id": "<id>"}      off the private site too, and back
  {"do": "wrong", "id": "<id>"}                          take out one fact, one "in" or "tag", one story. Never a file. undo brings it back
 ]}
A person, a thing or a file is named by its id, by "@short", by a full name that only one of them has, or by the path of the file."""

OPENS = ('person', 'fact', 'source', 'item', 'story', 'thing', 'thing_fact')      # what can be held, or be public
TABLES = (*OPENS, 'item_person', 'item_thing', 'question')


def where(db, row_id, tables=TABLES):
    for t in tables:
        if db.execute(f'SELECT 1 FROM {t} WHERE id=?', (row_id,)).fetchone():
            return t
    raise Stop(f'There is no record with the id {row_id}.')


def plain(t, k):
    """one line of text: no list, no signs that nobody sees (some of them turn the writing round)"""
    if t is not None and not isinstance(t, str):
        raise Stop(f'"{k}" is text.')
    return re.sub(r'[\x00-\x1f\x7f-\x9f\u200e\u200f\u2028-\u202e\u2066-\u2069]+', ' ', t or '').strip()


def seen(t, k):
    """the name of somebody who may look: also no signs without a width. A story keeps them: some languages and emoji need them"""
    return plain(re.sub(r'[\u00ad\u061c\u200b-\u200d\u2060\ufeff]+', '', t) if isinstance(t, str) else t, k)


class Writer:
    def __init__(self, store, ch, said_by, source, link=None, heard=None, own=(), keep=None):
        # own: files and people that wait for the one who says this. For everybody else they are not there. keep: somebody new waits with them, for this account
        self.own, self.keep = own, keep
        self.shut = {r[0] for r in store.all('SELECT item_id FROM waits UNION SELECT id FROM waits_person')} - set(own)
        self.store, self.ch, self.by, self.source_title, self.link, self.short, self.made = store, ch, said_by, source, link, {}, {}
        self.heard = self.items(dict(item=heard))[0] if heard else None

    def person(self, x):
        if x in self.short:
            if not self.ch.row('person', self.short[x]):
                raise Stop(f'{x} is a thing or a pet here, not a person.')
            return self.short[x]
        if not x or str(x).startswith('@'):
            raise Stop(f'No person has the short name {x} in this file.')
        r = self.store.all('SELECT DISTINCT p.id FROM person p LEFT JOIN other_name o ON o.person_id=p.id WHERE p.id=? OR p.name=? OR o.name=?', x, x, x)
        r = [q for q in r if q[0] not in self.shut]
        if len(r) != 1:
            raise Stop(f'{len(r)} people are called "{x}". Use the id: mementa.py find "{x}"')
        return r[0][0]

    def thing(self, x):
        x = self.short.get(x, x)
        r = self.store.all('SELECT DISTINCT t.id FROM thing t LEFT JOIN thing_name o ON o.thing_id=t.id WHERE t.id=? OR t.name=? OR o.name=?', x, x, x)
        if len(r) != 1:
            raise Stop(f'{len(r)} things or pets are called "{x}". Use the id: mementa.py find "{x}"')
        return r[0][0]

    def items(self, o):
        if 'folder' in o:
            f = o['folder'].strip('/') + '/'
            r = [x['id'] for x in self.store.all('SELECT id, path FROM item ORDER BY path') if x['path'].startswith(f) and x['id'] not in self.shut]
            if not r:
                raise Stop(f'There is no file in the folder {f}')
            return r
        out = []
        for x in o.get('items') or [o.get('item')]:
            r = self.store.one('SELECT id FROM item WHERE id=? OR path=?', x, x)
            if r and r[0] in self.shut:
                raise Stop(f'There is no file {x}. The path starts with photos/, films/, letters/ or recordings/.')
            f = os.path.join(self.store.folder, 'originals', str(x))
            if not r and os.path.isfile(f):      # the second of two equal files
                r = next((x for x in self.store.all(f'SELECT id FROM item WHERE {SUM}=?', digest(f)) if x[0] not in self.shut), None)
                if not r:
                    raise Stop(f'{x} is in the folder, but not in the archive yet. Run mementa.py add first.')
            if not r:
                raise Stop(f'There is no file {x}. The path starts with photos/, films/, letters/ or recordings/.')
            out.append(r[0])
        return out

    def source(self, title):
        r = self.store.one('SELECT id FROM source WHERE id=? OR title=?', title, title)
        return r[0] if r else self.ch.add('source', title=title, link=self.link if title == self.source_title else None, item_id=self.heard if title == self.source_title else None)

    def do(self, o):
        o = dict(o)
        what, by, ch = o.pop('do', None), o.pop('said_by', self.by), self.ch
        if isinstance(o.get('date'), str):
            o['date'] = tidy(o['date'])
        by = plain(by, 'said_by')
        if not by:
            raise Stop('Every record needs "said_by": the person who said it.')
        if len(by) > 200:
            raise Stop('"said_by" has at most 200 letters.')
        short, need = o.pop('as', None), lambda k: o[k] if o.get(k) not in (None, '') else self._need(what, k)
        some = lambda *ks: {k: o[k] for k in ks if k in o}
        i = None
        if what == 'person':
            if any(r[0] not in self.shut for r in self.store.all('SELECT id FROM person WHERE name=?', need('name'))) and not o.get('another'):
                raise Stop(f'There is a {o["name"]} already. Use that one, or add "another": true when it is a different person.')
            i = ch.add('person', name=o['name'], said_by=by, **some('living'), **(dict(sees='held') if self.keep else {}))
            if self.keep:
                ch.add('waits_person', id=i, account_id=self.keep)
        elif what == 'fact':
            src = self.source(o.get('source') or self.source_title or f'Told by {by}')
            other = self.person(o['other']) if o.get('other') else None
            who = self.person(need('person'))
            if (o.get('kind') in ('parent', 'partner')) != bool(other) or other == who:
                raise Stop('"parent" and "partner" need "other": another person. No other kind has it.')
            i = ch.add('fact', person_id=who, other_id=other, kind=need('kind'), source_id=src, said_by=by, picked=int(bool(o.get('picked'))), **some('date', 'place', 'text', 'sure'))
        elif what == 'item':
            f = some('title', 'note', 'date', 'place', 'credit', 'link')
            if f.get('date'):
                if not re.fullmatch(r'(about )?\d{4}(-\d\d(-\d\d)?)?|\d{4} to \d{4}', f['date']):
                    raise Stop(f'The date of a file is 1987, 1987-07, 1987-07-14, about 1987 or 1985 to 1990, not "{f["date"]}". Put other words into "note".')
                f['date_from'] = f'told by {by}'
            if f.get('place'):
                f['place_from'] = f'told by {by}'
            for x in self.items(o):
                scan = dict(date=None, date_from='scan') if o.get('scan') and not str(ch.row('item', x)['date_from']).startswith('told') else {}
                ch.set('item', x, **{**scan, **f})
        elif what == 'in':
            who, role = self.person(need('person')), o.get('role', 'in')
            new = dict(said_by=by, **some('t0', 'sure'), **({'box': json.dumps(o['box'])} if o.get('box') else {}))
            for x in self.items(o):
                r = self.store.one('SELECT id FROM item_person WHERE item_id=? AND person_id=? AND role=?', x, who, role)
                if r:
                    ch.set('item_person', r[0], **new)
                else:
                    i = ch.add('item_person', item_id=x, person_id=who, role=role, **new)
        elif what == 'who':
            r = self.store.all('SELECT * FROM label WHERE id=? OR text=?', need('label'), o['label'])
            if len(r) != 1:
                raise Stop(f'{len(r)} labels are called "{o["label"]}". Use the id: mementa.py questions')
            who = self.person(need('person'))
            ch.set('label', r[0]['id'], person_id=who, said_by=by)
            for x in self.store.all('SELECT * FROM item_label WHERE label_id=?', r[0]['id']):
                there = self.store.one("SELECT id, box FROM item_person WHERE item_id=? AND person_id=? AND role='in'", x['item_id'], who)
                if not there:
                    ch.add('item_person', item_id=x['item_id'], person_id=who, box=x['box'], said_by=by)
                elif x['box'] and not there['box']:      # named for this picture in words: now it is known which face
                    ch.set('item_person', there['id'], box=x['box'])
        elif what in ('thing', 'pet'):
            if self.store.one('SELECT 1 FROM thing WHERE name=? AND kind=?', need('name'), what) and not o.get('another'):
                raise Stop(f'There is a {what} called {o["name"]} already. Use that one, or add "another": true when it is a different one.')
            i = ch.add('thing', kind=what, name=o['name'], said_by=by, **some('what'))
        elif what in ('thing fact', 'whose'):
            src = self.source(o.get('source') or self.source_title or f'Told by {by}')
            if what == 'thing fact' and (o.get('person') or need('kind') == 'whose'):
                raise Stop('Who had it is a record of its own: {"do": "whose", "thing": "...", "person": "..."}')
            i = ch.add('thing_fact', thing_id=self.thing(need('thing')), person_id=self.person(need('person')) if what == 'whose' else None, kind='whose' if what == 'whose' else o['kind'], source_id=src, said_by=by, **some('date', 'place', 'text', 'sure'))
        elif what == 'tag':
            t = self.thing(need('thing'))
            new = dict(said_by=by, sure=o.get('sure', 'told'), **some('t0'), **({'box': json.dumps(o['box'])} if o.get('box') else {}))
            for x in self.items(o):
                r = self.store.one('SELECT id FROM item_thing WHERE item_id=? AND thing_id=?', x, t)
                if r:
                    ch.set('item_thing', r[0], **new)
                    for p in self.sights(x, t):      # said by itself now: it stays when the answer on the page "Which pet is this?" is taken back
                        ch.set('animal_pet', p['id'], made=0)
                else:
                    ch.add('item_thing', item_id=x, thing_id=t, **new)
        elif what == 'animal':
            for x in self.items(o):
                if not self.store.one('SELECT 1 FROM animal_in WHERE item_id=?', x):
                    ch.add('animal_in', animal_id=ch.add('animal', found_by=by), item_id=x)
        elif what == 'which pet':
            self.which_pet(need('animal'), o, by)
        elif what == 'worth':
            if self.store.one('SELECT 1 FROM worth WHERE word=?', need('word')):
                raise Stop(f'"{o["word"]}" has an answer already.')
            t = self.thing(need('thing')) if need('answer') == 'page' else None
            ch.add('worth', word=o['word'], answer=o['answer'], thing_id=t, said_by=by)
            for x in o.get('stories', []) if t else ():
                if not self.store.one('SELECT 1 FROM story_thing WHERE story_id=? AND thing_id=?', x, t):
                    ch.add('story_thing', story_id=x, thing_id=t)
        elif what == 'same thing':
            self.same_thing(self.thing(need('keep')), self.thing(need('gone')), by)
        elif what == 'portrait':
            ch.set('thing', self.thing(o['thing']), portrait=self.items(o)[0]) if o.get('thing') else ch.set('person', self.person(need('person')), portrait=self.items(o)[0])
        elif what == 'place':
            r = self.store.one('SELECT id FROM place WHERE name=?', need('name'))
            if r:
                ch.set('place', r[0], lat=float(need('lat')), lon=float(need('lon')), said_by=by)
            else:
                i = ch.add('place', name=o['name'], lat=float(need('lat')), lon=float(need('lon')), said_by=by)
        elif what == 'story':
            src = o.get('source') or self.source_title
            i = ch.add('story', title=need('title'), text=need('text'), said_by=by, source_id=self.source(src) if src else None, **some('date', 'written_by'))
            for p in o.get('people', []):
                ch.add('story_link', story_id=i, person_id=self.person(p))
            for t in dict.fromkeys(self.thing(t) for t in o.get('things', [])):
                ch.add('story_thing', story_id=i, thing_id=t)
            for x in (self.items(o) if o.get('items') or o.get('folder') else []):
                ch.add('story_link', story_id=i, item_id=x)
        elif what == 'words':
            for x in self.items(o):
                for r in self.store.all('SELECT id FROM passage WHERE item_id=?', x):
                    ch.take_out('passage', r[0])
                for n, w in enumerate(need('words')):
                    t, s = w if isinstance(w, list) else (None, w)
                    ch.add('passage', item_id=x, n=n, t0=t, text=s, by=o.get('by') or by, checked=int(bool(o.get('checked'))))
        elif what == 'question':
            i = ch.add('question', text=need('text'))
        elif what == 'answer':
            ch.set('question', need('question'), said_by=by, state='answered' if o.get('answer') else 'nobody knows', answer=o.get('answer'))
        elif what == 'nobody knows':
            for x in need('ids'):
                if not self.store.one('SELECT 1 FROM unknown WHERE row_id=? AND about=?', x, need('about')):
                    ch.add('unknown', row_id=x, about=o['about'], said_by=by)
        elif what == 'living':
            ch.set('person', self.person(need('person')), living=need('value'))
        elif what == 'name':
            i = ch.add('thing_name', thing_id=self.thing(o['thing']), name=need('name'), said_by=by) if o.get('thing') else ch.add('other_name', person_id=self.person(need('person')), name=need('name'), said_by=by)
        elif what == 'rename' and o.get('thing'):
            t = self.thing(o['thing'])
            ch.add('thing_name', thing_id=t, name=ch.row('thing', t)['name'], said_by=by)
            ch.set('thing', t, name=need('name'))
        elif what == 'rename':
            p = self.person(need('person'))
            ch.add('other_name', person_id=p, name=ch.row('person', p)['name'], said_by=by)
            ch.set('person', p, name=need('name'))
        elif what == 'sex':
            p = self.person(need('person'))
            ch.set('sex', p, value=need('value'), said_by=by) if ch.row('sex', p) else ch.add('sex', id=p, value=need('value'), said_by=by)
        elif what == 'calls':
            looks, p = self.person(need('looks')), self.person(need('person'))
            r = self.store.one('SELECT id FROM calls WHERE looks_id=? AND person_id=?', looks, p)
            ch.set('calls', r[0], word=need('word'), said_by=by) if r else ch.add('calls', looks_id=looks, person_id=p, word=need('word'), said_by=by)
        elif what == 'kin':
            if need('word') not in WORDS:
                raise Stop(f'"kin" knows these words: {", ".join(WORDS)}.')
            ch.add('told_kin', person_id=self.person(need('person')), word=o['word'], other_id=self.person(need('other')), said_by=by)
        elif what == 'visitor':
            a = need('address')
            a = a.strip() if isinstance(a, str) and a.isascii() else ''      # plain letters only: another alphabet has letters that look the same
            a = a.lower()
            if len(a) > 254 or len(a.partition('@')[0]) > 64 or any(len(x) > 63 for x in a.partition('@')[2].split('.')) or a.rpartition('.')[2].isdigit() or not re.fullmatch(r"[a-z0-9!#$%&'*+/=?^_`{|}~-]+(\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*@[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+", a):
                raise Stop('This is no email address.')
            r = self.store.one('SELECT id, who, person_id FROM visitor WHERE address=?', a)
            if not any(o.get('off') is x for x in (None, True, False)):
                raise Stop('"off" is true or false.')
            if len(seen(o.get('says'), 'says')) > 80:
                raise Stop('"says" has at most 80 letters.')
            if o.get('off'):
                if not r:
                    raise Stop('This address is not on the list.')
                return ch.take_out('visitor', r[0])
            if o.get('is') not in (None, 'guest', 'not in the tree'):
                raise Stop('"is" can be "guest" or "not in the tree".')
            if o.get('person'):
                p = self.person(o['person'])
                if ch.row('person', p)['sees'] == 'held':
                    raise Stop('This person is not shown to anybody. Pick somebody else.')
                if ch.row('person', p)['living'] == 'no' or self.store.one("SELECT 1 FROM fact WHERE person_id=? AND kind='death'", p):
                    raise Stop('This person has died. Pick somebody who can look.')
                f = dict(person_id=p, yes_by=by, who='person', says=None)
            else:
                f = dict(person_id=None, yes_by=by if o.get('is') else None, who=o.get('is') or 'waits', says=seen(o.get('says'), 'says') or None)
            if r and r[1] != 'waits' and (r[1], r[2]) != (f['who'], f['person_id']) and o.get('change') is not True:
                raise Stop('This address is on the list already, as somebody else. Say "change": true to change it.')
            ch.set('visitor', r[0], **f) if r else ch.add('visitor', address=a, key=secrets.token_urlsafe(18), **f)
        elif what == 'pick':
            f = ch.row('fact', need('fact')) or self._need(what, 'fact')
            for r in self.store.all('SELECT id FROM fact WHERE person_id=? AND kind=?', f['person_id'], f['kind']):
                if f['kind'] == 'parent' and (self.ch.row('sex', self.ch.row('fact', r[0])['other_id']) or {}).get('value') != (self.ch.row('sex', f['other_id']) or {}).get('value'):
                    continue      # picking the father leaves the mother alone
                ch.set('fact', r[0], picked=int(r[0] == f['id']))
        elif what == 'same':
            self.same(self.person(need('keep')), self.person(need('gone')), by)
        elif what in ('hold', 'release'):
            t = where(ch.db, need('id'), OPENS)
            if o['id'] in self.shut:      # only the one who added it opens it, on the page "New photos"
                raise Stop(f"There is no record with the id {o['id']}.")
            if t == 'item':
                from . import held      # it uses this file too
                for x in held.together(ch.db, o['id'], what == 'release'):
                    ch.set('item', x, sees='held' if what == 'hold' else 'family')
            ch.set(t, o['id'], sees='held' if what == 'hold' else 'family')
        elif what == 'wrong':
            t = where(ch.db, need('id'), ('fact', 'item_person', 'story', 'question', 'thing_fact', 'item_thing'))
            if t == 'story':
                for r in self.store.all('SELECT id FROM story_link WHERE story_id=?', o['id']):
                    ch.take_out('story_link', r[0])
                for r in self.store.all('SELECT id FROM story_thing WHERE story_id=?', o['id']):
                    ch.take_out('story_thing', r[0])
            gone = ch.row(t, o['id'])
            ch.take_out(t, o['id'])
            if t == 'item_thing':
                self.not_in_it(gone)
        else:
            raise Stop(f'There is no "do": "{what}". See: mementa.py write --help')
        if short:
            if not i:
                raise Stop('"as" goes only with a new person, thing or pet.')
            self.short[short] = i
        self.made[what] = self.made.get(what, 0) + 1

    def _need(self, what, k):
        raise Stop(f'"{what}" needs "{k}".')

    # ---- "Which pet is this?" ----
    def sights(self, item, thing):
        """where the answers of that page name this pet in this picture"""
        return self.store.all('SELECT p.*, a.animal_id FROM animal_pet p JOIN animal_in a ON a.id=p.in_id WHERE a.item_id=? AND p.thing_id=?', item, thing)

    def which_pet(self, animal, o, by):
        """one answer. The one before it goes, with everything that came with it"""
        ch, a = self.ch, self.ch.row('animal', animal)
        if not a:
            raise Stop('This question is not there any more.')
        rows = self.store.all('SELECT * FROM animal_in WHERE animal_id=? ORDER BY t0 IS NULL, t0, rowid', animal)
        each, said = o.get('each'), o.get('answer') or 'pet'
        leave = set(o.get('leave') or ())      # not this one: asked by itself
        if said == 'pet':
            pets = {r['id']: list(dict.fromkeys(self.thing(t) for t in (each.get(r['id']) or [] if each is not None else o.get('pets') or []))) for r in rows if r['id'] not in leave}
            if any(ch.row('thing', t)['kind'] != 'pet' for l in pets.values() for t in l):
                raise Stop('This is a thing, not a pet.')
            leave |= {i for i, l in pets.items() if not l}
            if not any(pets.values()):
                raise Stop('Say which pet it is.')
        elif said not in ('not ours', 'no animal', 'not sure', 'open'):
            raise Stop('"answer" is pet, not ours, no animal, not sure or open.')
        old = self._no_pet(rows)
        rest = [r for r in rows if r['id'] not in leave]
        for r in rows:
            if r['id'] in leave and rest:
                ch.set('animal_in', r['id'], animal_id=ch.add('animal', what=a['what'], found_by=a['found_by'], alone=1))
        if said == 'pet':
            for r in rest:
                for t in pets[r['id']]:
                    tag = self.store.one('SELECT * FROM item_thing WHERE item_id=? AND thing_id=?', r['item_id'], t)
                    if not tag:
                        ch.add('item_thing', item_id=r['item_id'], thing_id=t, t0=r['t0'], box=r['box'] if r['t0'] is None and len(pets[r['id']]) == 1 else None, said_by=by)
                    elif tag['sure'] == 'maybe':
                        ch.set('item_thing', tag['id'], sure='told', said_by=by)
                    ch.add('animal_pet', in_id=r['id'], thing_id=t, made=int(not tag or tag['sure'] == 'maybe'))
        ch.set('animal', animal, **(dict(answer=None, said_by=None, at=None) if said == 'open' else dict(answer=said, said_by=by, at=self.store.one('SELECT coalesce(max(at),0)+1 FROM animal')[0])))
        for t in old:
            self._typed_wrong(t, animal)

    def _no_pet(self, rows):
        """takes the names off these sights. A picture keeps its pet when another sight in it, or a person by hand, says so too. -> the pets that were named"""
        ch, old = self.ch, set()
        for r in rows:
            for p in self.store.all('SELECT * FROM animal_pet WHERE in_id=?', r['id']):
                old.add(p['thing_id'])
                ch.take_out('animal_pet', p['id'])
                if p['made']:
                    other = self.sights(r['item_id'], p['thing_id'])
                    tag = self.store.one('SELECT id FROM item_thing WHERE item_id=? AND thing_id=?', r['item_id'], p['thing_id'])
                    if other:
                        ch.set('animal_pet', other[0]['id'], made=1)
                    elif tag:
                        # A confirmation can have an earlier guess underneath it.
                        last = self.store.one("SELECT before FROM change_row WHERE tbl='item_thing' AND row_id=? ORDER BY change_id DESC, seq DESC", tag[0])
                        guess = last and last[0] and json.loads(last[0])
                        if guess and guess['sure'] == 'maybe':
                            ch.set('item_thing', tag[0], sure='maybe', said_by=guess['said_by'])
                        else:
                            ch.take_out('item_thing', tag[0])
        return old

    def _typed_wrong(self, t, animal):
        """a pet that was made with the answer that is gone now, and about which nothing else is known, goes too"""
        born = self.store.one("SELECT 1 FROM change_row x JOIN change_row y ON y.change_id=x.change_id WHERE x.tbl='thing' AND x.row_id=? AND x.before IS NULL AND x.after IS NOT NULL AND y.tbl='animal' AND y.row_id=?", t, animal)
        if born and self.unused(t):
            self.ch.take_out('thing', t)

    def unused(self, t):
        row = self.ch.row('thing', t)
        return row and not row['portrait'] and not row['what'] and row['sees'] == 'family' and not any(
            self.store.one(f'SELECT 1 FROM {x} WHERE thing_id=?', t) for x in ('item_thing', 'thing_fact', 'thing_name', 'story_thing', 'animal_pet', 'worth'))

    def not_in_it(self, tag):
        """Reopen just the sights left without a name, not their answered neighbors."""
        for p in self.sights(tag['item_id'], tag['thing_id']):
            self.ch.take_out('animal_pet', p['id'])
            if self.store.one('SELECT 1 FROM animal_pet WHERE in_id=?', p['in_id']):
                continue
            a = self.ch.row('animal', p['animal_id'])
            if self.store.one('SELECT 1 FROM animal_pet p JOIN animal_in a ON a.id=p.in_id WHERE a.animal_id=?', a['id']):
                self.ch.set('animal_in', p['in_id'], animal_id=self.ch.add('animal', what=a['what'], found_by=a['found_by'], alone=1))
            else:
                self.ch.set('animal', a['id'], answer=None, said_by=None, at=None)

    def same(self, keep, gone, by):
        if keep == gone:
            raise Stop('That is one record already.')
        ch, g = self.ch, self.ch.row('person', gone)
        for r in self.store.all('SELECT * FROM item_person WHERE person_id=?', gone):
            if self.store.one('SELECT 1 FROM item_person WHERE item_id=? AND person_id=? AND role=?', r['item_id'], keep, r['role']):
                ch.take_out('item_person', r['id'])
            else:
                ch.set('item_person', r['id'], person_id=keep)
        for t, c in (('fact', 'person_id'), ('fact', 'other_id'), ('other_name', 'person_id'), ('label', 'person_id'), ('story_link', 'person_id'), ('thing_fact', 'person_id')):
            for r in self.store.all(f'SELECT id FROM {t} WHERE {c}=?', gone):
                ch.set(t, r[0], **{c: keep})
        for r in self.store.all('SELECT * FROM calls WHERE looks_id=?1 OR person_id=?1', gone):
            a, b = (keep if r[k] == gone else r[k] for k in ('looks_id', 'person_id'))
            if a == b or self.store.one('SELECT 1 FROM calls WHERE looks_id=? AND person_id=?', a, b):
                ch.take_out('calls', r['id'])
            else:
                ch.set('calls', r['id'], looks_id=a, person_id=b)
        for r in self.store.all('SELECT * FROM told_kin WHERE person_id=?1 OR other_id=?1', gone):
            a, b = (keep if r[k] == gone else r[k] for k in ('person_id', 'other_id'))
            ch.take_out('told_kin', r['id']) if a == b else ch.set('told_kin', r['id'], person_id=a, other_id=b)
        for r in self.store.all('SELECT id FROM visitor WHERE person_id=?', gone):
            ch.set('visitor', r[0], person_id=keep)
        for r in self.store.all('SELECT id FROM not_them WHERE person_id=?', gone):
            ch.set('not_them', r[0], person_id=keep)
        for r in self.store.all('SELECT id FROM account WHERE person_id=?', gone):      # two accounts stay two: what each of them added stays apart
            ch.set('account', r[0], person_id=None if self.store.one('SELECT 1 FROM account WHERE person_id=?', keep) else keep)
        if s := ch.row('sex', gone):
            ch.take_out('sex', gone)
            if not ch.row('sex', keep):
                ch.add('sex', id=keep, value=s['value'], said_by=s['said_by'])
        for r in self.store.all('SELECT id FROM fact WHERE person_id=other_id'):
            raise Stop('One of them is the parent or partner of the other. Ask again who they are.')
        for r in self.store.all("SELECT id FROM ref WHERE tbl='person' AND row_id=?", gone):
            ch.set('ref', r[0], row_id=keep)
        k = ch.row('person', keep)
        if g['name'] != k['name']:
            ch.add('other_name', person_id=keep, name=g['name'], said_by=by)
        if k['living'] == 'unknown' or 'held' in (k['sees'], g['sees']) or k['sees'] != g['sees']:
            ch.set('person', keep, living=g['living'] if k['living'] == 'unknown' else k['living'], sees='held' if 'held' in (k['sees'], g['sees']) else 'family')
        ch.take_out('person', gone)

    def same_thing(self, keep, gone, by):
        if keep == gone:
            raise Stop('That is one record already.')
        ch, k, g = self.ch, self.ch.row('thing', keep), self.ch.row('thing', gone)
        if k['kind'] != g['kind']:
            raise Stop('One is a pet and the other is a thing. Ask again.')
        for r in self.store.all('SELECT p.*, a.item_id FROM animal_pet p JOIN animal_in a ON a.id=p.in_id WHERE p.thing_id=?', gone):
            if self.store.one('SELECT 1 FROM animal_pet WHERE in_id=? AND thing_id=?', r['in_id'], keep):
                ch.take_out('animal_pet', r['id'])
            else:
                ch.set('animal_pet', r['id'], thing_id=keep, made=0 if self.store.one('SELECT 1 FROM item_thing WHERE item_id=? AND thing_id=?', r['item_id'], keep) else r['made'])
        for r in self.store.all('SELECT id FROM worth WHERE thing_id=?', gone):
            ch.set('worth', r[0], thing_id=keep)
        for t, c in (('item_thing', 'item_id'), ('story_thing', 'story_id')):
            for r in self.store.all(f'SELECT * FROM {t} WHERE thing_id=?', gone):
                if self.store.one(f'SELECT 1 FROM {t} WHERE {c}=? AND thing_id=?', r[c], keep):
                    ch.take_out(t, r['id'])
                else:
                    ch.set(t, r['id'], thing_id=keep)
        for t in ('thing_fact', 'thing_name'):
            for r in self.store.all(f'SELECT id FROM {t} WHERE thing_id=?', gone):
                ch.set(t, r[0], thing_id=keep)
        if g['name'] != k['name']:
            ch.add('thing_name', thing_id=keep, name=g['name'], said_by=by)
        ch.set('thing', keep, what=k['what'] or g['what'], portrait=k['portrait'] or g['portrait'], sees='held' if 'held' in (k['sees'], g['sees']) else 'family' if k['sees'] != g['sees'] else k['sees'])
        ch.take_out('thing', gone)


def run(store, data, own=(), keep=None):
    if isinstance(data, list):
        data = dict(records=data)
    if not isinstance(data, dict) or not isinstance(data.get('records'), list):
        raise Stop('The file is {"said_by": "...", "records": [...]}. See: mementa.py write --help')
    n = 0
    with store.change(f"written down for {data.get('said_by') or 'the family'}") as ch:
        w = Writer(store, ch, data.get('said_by'), data.get('source'), data.get('link'), data.get('source_item'), own, keep)
        for n, o in enumerate(data['records'], 1):
            try:
                w.do(o)
            except Stop as e:
                raise Stop(f'Record {n}: {e} Nothing was written.')
            except (TypeError, ValueError, KeyError, AttributeError) as e:
                raise Stop(f'Record {n} has a wrong shape ({type(e).__name__}). See: mementa.py write --help. Nothing was written.')
            except Exception as e:
                if type(e).__name__ != 'IntegrityError':
                    raise
                raise Stop(f'Record {n}: the archive does not take this value ({e}). Nothing was written.')
        w.made['rows changed'] = ch.seq
    return w.made


def faces(store, data):
    """the answer of a face program: {"program": "name", "faces": [{"item": path, "group": "1", "box": [l, t, w, h]}]}. Groups, never names."""
    with store.change('add groups of faces') as ch:
        for f in data['faces']:
            r = store.one('SELECT id FROM item WHERE path=? OR id=?', f['item'], f['item'])
            if not r or store.one('SELECT 1 FROM waits WHERE item_id=?', r[0]):
                raise Stop(f'There is no file {f["item"]}. Nothing was written.')
            label(ch, data['program'], f'group {f["group"]}', r[0], json.dumps(f['box']))
    return len(data['faces'])
