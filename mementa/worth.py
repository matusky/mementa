"""The page "What else is worth a page?": kinds of things that stand in many pictures, films or stories. By the words of the archive, and by what the program "animals" noted.
It only proposes. A person says "Make a page" or "No", and both can be taken back."""
import json, os, re
from . import pets, write
from .dates import year
from .store import Stop, short

LEAST = 3       # so many pictures, films, papers and stories together
SURE = .5       # what the program is less sure of does not count
# word: (what one finds in titles, folders, letters and stories; what Apple's Vision calls it). English words. Words that mostly mean something else (watch, ring, saw) are not here
KINDS = {
    'car': (r'cars?|automobiles?|convertibles?|station wagons?|jeeps?|limousines?', 'car automobile convertible jeep suv sportscar limousine'),
    'truck': (r'trucks?|lorry|lorries|pickups?', 'truck semi_truck'),
    'motorcycle': (r'motorcycles?|motorbikes?|mopeds?', 'motorcycle'),
    'bicycle': (r'bicycles?|bikes?|tricycles?', 'bicycle tricycle'),
    'camper': (r'campers?|caravans?|motorhomes?|camper vans?', 'motorhome'),
    'tractor': (r'tractors?', 'tractor'),
    'boat': (r'boats?|rowboats?|sailboats?|canoes?|kayaks?|dinghy|dinghies|yachts?', 'boat rowboat sailboat canoe kayak yacht speedboat'),
    'airplane': (r'air ?planes?|aeroplanes?|aircraft|flying machines?|gliders?', 'airplane aircraft'),
    'sled': (r'sleds?|sleighs?|toboggans?', 'sled'),
    'wagon': (r'wagons?|buggy|buggies|carriages?', 'wagon'),
    'kite': (r'kites?', 'kite'),
    'house': (r'houses?|farmhouses?', 'house_single'),
    'cabin': (r'cabins?|cottages?', ''),
    'barn': (r'barns?|sheds?', 'barn shed'),
    'tent': (r'tents?', 'tent'),
    'garden': (r'gardens?', 'garden'),
    'swing': (r'porch swings?|swing sets?|hammocks?', 'swing_playground hammock'),
    'piano': (r'pianos?', 'piano'),
    'organ': (r'pump organs?|reed organs?|church organs?', 'organ_instrument'),
    'guitar': (r'guitars?|banjos?|mandolins?|ukuleles?', 'guitar ukulele'),
    'violin': (r'violins?|fiddles?|cellos?', 'violin cello'),
    'accordion': (r'accordions?|concertinas?', 'accordion'),
    'drum': (r'drums?', 'drum bongo_drum'),
    'trumpet': (r'trumpets?|trombones?|tubas?|bugles?|cornets?', 'trumpet trombone tuba brass_music'),
    'flute': (r'flutes?|clarinets?|saxophones?', 'flute clarinet saxophone'),
    'radio': (r'radios?', ''),
    'record player': (r'record players?|gramophones?|phonographs?', 'turntable'),
    'camera': (r'cameras?', 'camera'),
    'typewriter': (r'typewriters?', 'typewriter'),
    'sewing machine': (r'sewing machines?', 'sewing'),
    'clock': (r'(?:grandfather |cuckoo )?clocks?', 'clock'),
    'telescope': (r'telescopes?|binoculars', 'telescope binoculars'),
    'quilt': (r'quilts?', ''),
    'rocking chair': (r'rocking chairs?|high chairs?|cradles?', 'high_chair'),
    'workbench': (r'workbench(?:es)?|lathes?|toolbox(?:es)?|anvils?|chainsaws?', 'toolbox anvil chainsaw power_saw'),
    'doll': (r'dolls?|dollhouses?', 'doll'),
    'teddy bear': (r'teddy bears?|teddy', 'stuffed_animals'),
    'train set': (r'train sets?|model trains?|toy trains?', 'train_toy'),
    'surfboard': (r'surfboards?', 'surfboard'),
    'skis': (r'skis', 'ski_equipment'),
    'wheelchair': (r'wheelchairs?', 'wheelchair'),
    'wedding dress': (r'wedding (?:dress|gown)(?:es|s)?', 'wedding_dress'),
    'uniform': (r'uniforms?', 'military_uniform'),
    'medal': (r'medals?', 'medal'),
    'trophy': (r'trophy|trophies', 'trophy'),
}
WORDS = {k: re.compile(rf'(?<![^\W_])(?:{w})(?![^\W_])', re.I) for k, (w, _) in KINDS.items()}


def excerpt(match):
    t, a, b = match.string, match.start(), match.end()
    return ('…' if a > 36 else '') + ' '.join(t[max(0, a - 36):b + 36].split()) + ('…' if b + 36 < len(t) else '')


def ideas(s, folder, items):
    """-> the kinds with enough behind them, the most frequent first. items: what the pages know of each file, for its small picture"""
    rows = {r['id']: r for r in s.all("SELECT * FROM item WHERE missing=0 AND sees<>'held' AND id NOT IN (SELECT item_id FROM made) ORDER BY date IS NULL, replace(date, 'about ', ''), path")}
    rows = {i: r for i, r in rows.items() if os.path.isfile(os.path.join(folder, 'originals', r['path']))}
    said = {}
    for r in s.all('SELECT item_id, text FROM passage ORDER BY item_id, n'):
        said.setdefault(r[0], []).append(r[1])
    tales = s.all("SELECT * FROM story WHERE sees<>'held' ORDER BY date IS NULL, date, rowid")
    things = {r['id']: ' '.join((r['name'], r['what'] or '', *(n[0] for n in s.all('SELECT name FROM thing_name WHERE thing_id=?', r['id'])))) for r in s.all("SELECT * FROM thing WHERE kind='thing' AND sees<>'held'")}
    in_, told = {}, {}
    for r in s.all("SELECT item_id, thing_id FROM item_thing WHERE sure='told'"):
        in_.setdefault(r[0], []).append(r[1])
    for r in s.all('SELECT story_id, thing_id FROM story_thing'):
        told.setdefault(r[0], []).append(r[1])
    of, seen, out, gone = {}, pets.found(folder + '/cache/animals'), [], {r[0] for r in s.all('SELECT word FROM worth')}
    for r in s.all('SELECT story_id, item_id FROM story_link WHERE item_id IS NOT NULL ORDER BY rowid'):
        of.setdefault(r[0], []).append(r[1])
    text = {i: ' \n '.join(filter(None, (r['title'], r['note'], re.sub(r'\.\w+$', '', r['path'].partition('/')[2])))) for i, r in rows.items()}
    talk = {i: ' \n '.join(l) for i, l in said.items() if i in rows}
    for word, find in WORDS.items():
        if word in gone:
            continue
        have = lambda l: any(find.search(things[t]) for t in l if t in things)      # a thing of this kind has its page, and this is in it already
        names = set(KINDS[word][1].split())
        pics, papers, why = [], [], {}
        for i, r in rows.items():
            if have(in_.get(i, ())):
                continue
            visual = r['kind'] in ('photo', 'film')
            match = find.search(text[i]) or find.search(talk.get(i, ''))
            if match:
                why[i] = excerpt(match)
            elif visual and any(p >= SURE for w, p in seen.get(i, {}).get('words', {}).items() if w in names):
                why[i] = 'A guess from the picture'
            else:
                continue
            (pics if visual and items.get(i, {}).get('s') else papers).append(i)
        stories = [t for t in tales if not have(told.get(t['id'], ())) and find.search(t['title'] + ' \n ' + t['text'])]
        n = len(pics) + len(papers) + len(stories)
        if n < LEAST:
            continue
        near = [i for i in dict.fromkeys(i for t in stories for i in of.get(t['id'], ()))
                if i in rows and i not in why and rows[i]['kind'] in ('photo', 'film') and items.get(i, {}).get('s') and not have(in_.get(i, ()))]
        dates = [rows[i]['date'] for i in why] + [t['date'] for t in stories]
        years = [year(d) for date in dates for d in (date or '').split(' to ') if year(d)]
        small = lambda i: dict(id=i, s=items[i]['s'], title=rows[i]['title'], date=rows[i]['date'], why=why.get(i, 'From a story'), on=False)
        out.append(dict(word=word, n=n, years=[min(years), max(years)] if years else None, count=[len(pics), len(papers), len(stories)],
                        pictures=[small(i) for i in pics + near[:4]],
                        papers=[dict(id=i, title=rows[i]['title'] or rows[i]['path'].rpartition('/')[2], kind=rows[i]['kind'], why=why[i]) for i in papers],
                        stories=[dict(id=t['id'], title=t['title'], why=excerpt(find.search(t['title'] + ' \n ' + t['text']))) for t in stories]))
    return sorted(out, key=lambda x: -x['n'])


def answers(s):
    return [dict(id=r['id'], word=r['word'], answer=r['answer'], thing=r['thing_id'], name=r['name'], by=r['said_by'])
            for r in s.all("SELECT w.*, t.name FROM worth w LEFT JOIN thing t ON t.id=w.thing_id WHERE t.sees IS NULL OR t.sees<>'held' ORDER BY w.rowid DESC")]


def say(s, folder, items, o):
    """Check the choices again under the write lock. Only explicit choices go to the page."""
    by, word, name = short(o.get('by')), o.get('word'), short(o.get('name'), 60)
    if not by:
        raise Stop('Say who you are first.')
    with s.change('worth a page') as ch:
        x = next((x for x in ideas(s, folder, items) if x['word'] == word), None)
        if not x:
            raise Stop('This suggestion changed. Reload to see the latest list.')
        w = write.Writer(s, ch, by, None)
        if o.get('answer') == 'no':
            return w.do(dict(do='worth', word=word, answer='no'))
        if o.get('answer') != 'page':
            raise ValueError
        if not re.search(r'[^\W_]', name):
            raise Stop('Write a name first.')
        if any(r[0].casefold() == name.casefold() for r in s.all("SELECT name FROM thing WHERE kind='thing'")):
            raise Stop('That name is in use. Try another one.')
        files, tales = o.get('items', []), o.get('stories', [])

        def valid(l, offered):
            return isinstance(l, list) and all(isinstance(i, str) for i in l) and set(l) <= {p['id'] for p in offered}
        if not valid(files, x['pictures'] + x['papers']) or not valid(tales, x['stories']):
            raise Stop('A picture or story changed. Reload and choose again.')
        w.do({'do': 'thing', 'as': '@new', 'name': name})
        if files:
            w.do(dict(do='tag', items=list(dict.fromkeys(files)), thing='@new'))
        w.do(dict(do='worth', word=word, answer='page', thing='@new', stories=tales))


def back(s, word, answer):
    """Take back only the decision shown, never another answer to the same word."""
    with s.change('take back a page suggestion') as ch:
        r = s.one("""SELECT w.*, x.change_id FROM worth w JOIN change_row x ON x.tbl='worth' AND x.row_id=w.id AND x.before IS NULL
                     WHERE w.word=? AND w.id=? ORDER BY x.change_id DESC""", str(word), str(answer))
        if not r:
            raise Stop('That answer changed. Reload to see the latest list.')
        # Older answers can be part of a larger import. Never roll that import back.
        for x in s.all('SELECT * FROM change_row WHERE change_id=?', r['change_id']):
            if x['tbl'] == 'worth' and x['row_id'] == answer:
                continue
            if r['thing_id'] and not x['before'] and x['after']:
                if x['tbl'] == 'thing' and x['row_id'] == r['thing_id']:
                    continue
                if x['tbl'] in ('item_thing', 'story_thing') and json.loads(x['after'])['thing_id'] == r['thing_id']:
                    continue
            raise Stop('This answer came with other records. They’re still here.')
        try:
            ch.reverse(r['change_id'])
        except Stop:
            raise Stop('Someone added to this page, so it stays.')
