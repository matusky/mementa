"""Questions for a talk with somebody of the family: one at a time, about their own pictures and people, and about what is not known yet.
A good question asks for a room, a day or a dish, not for a life."""
from . import questions
from .dates import year

FOLLOW = {
    'person': ['What did a normal day with them look like?', 'What did they say again and again?', 'Is there something of theirs that you still have?'],
    'photo': ['Who else was there that day?', 'What happened just before, or just after?', 'Who took the picture?'],
    'place': ['Walk me through the front door. What do you see?', 'Who slept where?', 'What could you hear at night?'],
    'gap': ['How do you know that? Who told you?', 'Is there a paper or a letter about it?', 'Who else could we ask?'],
}
FIRST = ('What is the first home that you remember?', 'place')
GENERAL = [
    ('What did you eat on an ordinary weekday when you were ten, and who cooked it?', ['Where did everybody sit?', 'What did you have to finish, and what did you hope for?', 'What did the kitchen smell like?']),
    ('How did you get to school, and who went with you?', ['What did you pass on the way?', 'What was in your bag?', 'What was the walk like in winter?']),
    ('What was the first thing you bought with your own money?', ['How did you get the money?', 'What did your parents say?', 'What became of it?']),
    ('Who was the funniest person in the family? Tell me one thing that they did.', 'person'),
    ('What did you get into real trouble for?', ['Who found out?', 'What happened then?', 'Would you do it again?']),
    ('How did you meet the person you married, or the best friend you ever had?', ['What did you think in the first minute?', 'Who else was there?', 'What happened next?']),
    ('What did your family do on a Sunday?', ['Who came by?', 'What did you wear?', 'What did you wish you could do instead?']),
    ('What was your first real job, and what did the place smell like?', ['Who showed you how it is done?', 'What did you earn, and what did you do with it?', 'Why did you leave?']),
    ('Which song takes you straight back, and where to?', ['Can you hum it?', 'Who is with you there?', 'Where did the music come from: a radio, a record, somebody who played?']),
    ('Was there a time when money was short? How did you notice it as a child?', ['What was done without?', 'Who helped?', 'What do you still do today because of it?']),
    ('What did the family never talk about? Only as much as you want to say.', ['Who knew?', 'How did you find out?']),
    ('Which dish should not get lost? Tell me how it is made.', ['Who made it best?', 'What is never written in the recipe?', 'When was it on the table?']),
    ('When did you leave home, and what did you take with you?', ['Who saw you off?', 'What was the first night like?', 'What did you leave behind?']),
]
LAST = [('What would you like the small ones in the family to know about you?', ['What do you hope they never have to go through?', 'What should they keep doing?']), ('What did I not ask that I should have?', ['Who else should we talk to?'])]


def names(l):
    return l[0] if len(l) == 1 else ', '.join(l[:-1]) + ' and ' + l[-1]


def ask(store, person=None, most=18):
    """-> [{q, more: [..], photo, about}] in the order of a good talk. person: the id of the one who tells, when the tree knows them."""
    who = {r['id']: r['name'] for r in store.all("SELECT id, name FROM person WHERE sees<>'held'")}
    first = lambda i: who[i].split(' ')[0]
    kin = lambda i: [r[0] for r in store.all("SELECT other_id FROM fact WHERE person_id=? AND kind='parent' UNION SELECT other_id FROM fact WHERE person_id=? AND kind='partner' UNION SELECT person_id FROM fact WHERE other_id=? AND kind='parent' UNION SELECT person_id FROM fact WHERE other_id=? AND kind='partner'", i, i, i, i) if r[0] in who]
    q = lambda text, kind, photo=None, about=None: dict(q=text, more=FOLLOW[kind] if isinstance(kind, str) else kind, photo=photo, about=about)
    photos = store.all("SELECT * FROM item WHERE kind='photo' AND missing=0 AND sees<>'held' AND id NOT IN (SELECT item_id FROM made) AND id NOT IN (SELECT about_id FROM mark WHERE about_id IS NOT NULL) ORDER BY date IS NULL, replace(date, 'about ', ''), path")
    inside = {}
    for r in store.all("SELECT item_id, person_id, sure FROM item_person WHERE role='in'"):
        if r['person_id'] in who:
            inside.setdefault(r['item_id'], []).append(r['person_id'])
    near = [person] + kin(person) if person in who else []
    mine = [r for r in photos if set(inside.get(r['id'], [])) & set(near)] or [r for r in photos if inside.get(r['id'])]
    mine = sorted(mine, key=lambda r: person not in inside.get(r['id'], []))[:40]
    mine = sorted(mine, key=lambda r: r['date'] is None)
    step = max(1, len(mine) // 5)
    P = []
    for r in mine[::step][:5]:
        l, y = [i for i in inside[r['id']] if i != person][:4], year(r['date'])
        when = f' in {y}' if y and not (r['date'] or '').startswith('about') else f' around {y}' if y else ''
        if person in inside[r['id']]:
            t = f'This is you{when}' + (f', with {names([who[i] for i in l])}' if l else '') + '. What was going on in your life then?'
        else:
            t = f'Here {"are" if len(l) > 1 else "is"} {names([who[i] for i in l])}{when}. What do you remember about ' + ('them then?' if len(l) > 1 else f'{first(l[0])} at that time?')
        P.append(q(t, 'photo', r['id']))
    for r in [r for r in photos if r['id'] not in inside][:2]:
        P.append(q('Who do you see here? Begin on the left.', 'photo', r['id']))
    for r in [r for r in photos if not r['date'] and r['id'] in inside][:2]:
        P.append(q('When could this have been? What gives it away: a dress, a car, how tall the children are?', 'photo', r['id']))
    G = [q(r['text'], 'gap', about=r['id']) for r in store.all("SELECT * FROM question WHERE state='open' ORDER BY rowid LIMIT 4")]
    told = {}
    for r in store.all("SELECT person_id, kind FROM fact"):
        told.setdefault(r['person_id'], set()).add(r['kind'])
    for i in [i for i in (near[1:] or sorted(who, key=lambda i: -sum(i in l for l in inside.values()))[:6]) if not told.get(i, set()) & {'work', 'home', 'note', 'school'}][:4]:
        G.append(q(f'Tell me about {who[i]}. When you think of {first(i)}, what do you see first?', 'person', about=i))
    for i in [i for i in near[1:] if 'birth' not in told.get(i, set())][:2]:
        G.append(q(f'Where and when was {who[i]} born, as far as you know?', 'gap', about=i))
    out, rest = [q(*FIRST)], [q(*g) for g in GENERAL]
    while (P or G or rest) and len(out) < most - len(LAST):      # a picture, something that is missing, something for everybody
        for l in (P, G, rest):
            if l and len(out) < most - len(LAST):
                out.append(l.pop(0))
    return out + [q(*g) for g in LAST]


def paper(store, person=None, name=''):
    """the same as a list to print"""
    where = {r['id']: r['title'] or r['path'].rsplit('/', 1)[-1] for r in store.all('SELECT id, title, path FROM item')}
    out = [f'Questions for {name or "a talk in the family"}', '', 'Ask one, then listen. Silence is fine. When a story comes, forget the list.', '']
    for n, x in enumerate(ask(store, person), 1):
        out += [f'{n}. {x["q"]}' + (f'  (Take the picture along: {where[x["photo"]]})' if x['photo'] else '')] + ['     ' + m for m in x['more']] + ['']
    return '\n'.join(out)
