"""The page "Where was this taken?": the photos of one house, two sizes that somebody knows, and a plan with a dot for each photo that has a sure place.
Optional: it needs the tool "where", and nothing of that is here before somebody asks for it. The three programs in helpers/ (where_marks, where_solve, where_plan)
do the work, on this computer and without the internet. A plan is for everybody here, so of the archive it takes only photos that the family sees. All of it lies in the folder "where" of the archive, one folder for each house; no page of the archive shows it."""
import json, math, os, re, threading, time, traceback
from . import site, tools
from .store import Stop, read as open_, short

MAY = ('state', 'start', 'look', 'plan', 'name', 'again')
KIND = ('.jpg', '.jpeg', '.png', '.heic', '.heif', '.tif', '.tiff', '.webp')
LEAST, MOST = 12, 1500      # fewer photos never give a house; more would take a day
KEY = re.compile(r'[0-9a-z-]{1,60}')


def home(a):
    return a + '/where'


def read(path, none=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return none


def save(path, x):
    with open(path + '.new', 'w', encoding='utf-8') as f:
        json.dump(x, f, ensure_ascii=False)
    os.replace(path + '.new', path)


def seen(a):
    """-> (the files of the archive that the family sees, the beginning of the sums of those that it does not see). The disk says neither"""
    db = open_(a + '/archive.sqlite')
    try:
        I = site.files(db, site.family, gone=True)[0]
        good = {r['sha256'][:12] for r in I.values()}
        return {os.path.realpath(f"{a}/originals/{r['path']}") for r in I.values()}, {r[0][:12] for r in db.execute('SELECT sha256 FROM item')} - good
    finally:
        db.close()


def photos(folder, a, may=None):
    """[(path, name)]: every photo in a folder and in the folders in it. In the archive: only what the family sees"""
    out, top, may = [], os.path.realpath(a + '/originals'), seen(a)[0] if may is None else may
    ours = lambda p: os.path.commonpath([p, top]) == top and p not in may
    for p, d, names in os.walk(folder):
        d[:] = sorted(x for x in d if not x.startswith('.'))
        out += [(os.path.join(p, n), os.path.relpath(os.path.join(p, n), folder).replace(os.sep, '/')) for n in sorted(names) if n.lower().endswith(KIND) and not n.startswith('.') and not ours(os.path.realpath(os.path.join(p, n)))]
    return out


def folders(a):
    """the folders of photos in the archive that could be one house"""
    top, out, may = a + '/originals/photos', [], seen(a)[0]
    for p, d, names in os.walk(top):
        d[:] = sorted(x for x in d if not x.startswith('.'))
        n = len(photos(p, a, may)) if p != top else 0
        if n >= LEAST:
            out.append(dict(folder=os.path.relpath(p, top).replace(os.sep, '/'), photos=n))
    return out


def begin(a, folder, name=None):
    """a place for one house. The same folder again goes on where it was: finished photos are not read twice"""
    folder = os.path.realpath(os.path.expanduser(folder))
    if not os.path.isdir(folder):
        raise Stop(f'There is no folder {folder}.')
    if os.path.commonpath([folder, os.path.realpath(home(a))]) == os.path.realpath(home(a)):
        raise Stop('Choose the folder with your own photos.')
    n = len(photos(folder, a))
    if n < LEAST:
        raise Stop(f'There are {n} photos in this folder. Mementa needs {LEAST} at the very least, and about 30 of each room to be useful.')
    if n > MOST:
        raise Stop(f'There are {n} photos in this folder. Choose the {MOST} that show the rooms best.')
    for k in houses(a):
        if read(f'{home(a)}/{k}/house.json')['folder'] == folder:
            return k
    name = short(name) or os.path.basename(folder)
    slug = re.sub(r'[^0-9a-z]+', '-', name.lower()).strip('-')[:40] or 'house'
    k, i = slug, 2
    while os.path.exists(f'{home(a)}/{k}'):
        k, i = f'{slug}-{i}', i + 1
    os.makedirs(f'{home(a)}/{k}', mode=0o700)
    save(f'{home(a)}/{k}/house.json', dict(name=name, folder=folder, made=time.strftime('%Y-%m-%d')))
    return k


def houses(a):
    return sorted(k for k in os.listdir(home(a)) if os.path.exists(f'{home(a)}/{k}/house.json')) if os.path.isdir(home(a)) else []


def place(a, k):
    if not isinstance(k, str) or not KEY.fullmatch(k) or not os.path.exists(f'{home(a)}/{k}/house.json'):
        raise Stop('This house is not here.')
    return f'{home(a)}/{k}'


def closed(a, k):
    """does this house show a photo that the family does not see any more? The name of a picture here is the beginning of its sum"""
    t = ''.join(open(f, encoding='utf-8').read() for f in (f'{home(a)}/{k}/{n}' for n in ('look.json', 'plan.json')) if os.path.exists(f))
    return bool(t) and any(x in t for x in seen(a)[1])


def look(a, k, line=None):
    """finds where the cameras stood. Minutes; it can be stopped and goes on later"""
    out = place(a, k)
    for f in ('look.json', 'plan.json', 'solved.json', 'rooms.json'):
        if os.path.exists(f'{out}/{f}'):
            os.remove(f'{out}/{f}')      # made again in a moment from the same photos
    folder = read(out + '/house.json')['folder']
    got = tools.helper('where', 'where_marks.py', dict(out=out, photos=photos(folder, a)), line)[-1]
    if got['photos'] >= LEAST:
        got = tools.helper('where', 'where_solve.py', dict(out=out), line)[-1]
    if not got.get('placed'):
        raise Stop('No house came out. The photos show too few of the same things. Add wide photos of the rooms, some of them through the open doors, and try again.')
    return tools.helper('where', 'where_plan.py', dict(out=out), line)[-1]


def sizes(l):
    """two known sizes, each with both ends in two photos or more"""
    out = []
    for z in l if isinstance(l, list) else []:
        m = float(z['metres'])
        if not (math.isfinite(m) and .05 <= m <= 30):
            raise Stop('A size is between 5 cm (2 inches) and 30 m (100 feet).')
        out.append(dict(name=short(z.get('name'), 60) or f'Size {len(out) + 1}', metres=m, **{e: {str(n): [float(v[0]), float(v[1])] for n, v in z[e].items()} for e in 'ab'}))
    if len(out) != 2:
        raise Stop('Two sizes are needed: one to measure with, one to check it.')
    return out


def plan(a, k, l=None):
    out = place(a, k)
    if not os.path.exists(out + '/solved.json'):
        raise Stop('The photos have to be looked at first.')
    l = sizes(l) if l is not None else read(out + '/sizes.json')
    if not l:
        raise Stop('Two sizes are needed: one to measure with, one to check it.')
    # sizes that did not fit stay: another object may not talk them round. Marking the same object again, by its name, puts the new marks in place of the old
    same = lambda z: z['name'].casefold()
    old = [z for z in read(out + '/disagree.json', []) if same(z) not in map(same, l)]
    r = tools.helper('where', 'where_plan.py', dict(out=out, sizes=l + [dict(z, old=True) for z in old]))[-1]
    if r.get('wrong'):
        if r.get('disagree'):
            save(out + '/disagree.json', [z for z in l if z['name'] in r['disagree']] + old)
            for f in ('plan.json', 'sizes.json'):
                if os.path.exists(f'{out}/{f}'):
                    os.remove(f'{out}/{f}')
        raise Stop(r['wrong'])
    if os.path.exists(out + '/disagree.json'):
        os.remove(out + '/disagree.json')
    save(out + '/sizes.json', l)
    return r


STEP = dict(copies='Making small copies', marks='Looking for marks that can be found again', matches='Finding the same marks in other photos', solve='Working out where the cameras stood', look='Nearly there')


def run(a, folder, say=lambda t: print(t, flush=True)):
    """for the command line: everything up to the clicks"""
    tools.need('where')
    k, seen = begin(a, folder), []

    def line(l):
        if l.get('step') not in seen[-1:]:
            seen.append(l.get('step'))
            say(STEP.get(l.get('step'), '') + ' ...')
    r = look(a, k, line)
    say(f"{r['sure']} of {r['of']} photos have a first place. It is not tested yet. Now somebody has to show two known sizes, such as the width of a door: mementa.py serve, and there “Where was this taken?”. Then Mementa looks for what speaks against each place, and only what is left gets a dot.")


class Where:
    """work: live.Work. What the page may ask for"""
    def __init__(self, work):
        self.work, self.jobs, self.lock = work, {}, threading.Lock()

    def state(self, o):
        a = self.work.a
        t = tools.CATALOG['where']
        mine = [dict(id=k, name=read(f'{home(a)}/{k}/house.json')['name'], state=self.at(k)) for k in houses(a)]
        begun, top = {read(f'{home(a)}/{k}/house.json')['folder'] for k in houses(a)}, a + '/originals/photos'
        return dict(ready=tools.ready('where'), mb=t['mb'], know=t['know'], houses=mine, folders=[f for f in folders(a) if os.path.realpath(f"{top}/{f['folder']}") not in begun])

    def at(self, k):
        out, j = f'{home(self.work.a)}/{k}', self.jobs.get(k)
        if not j and closed(self.work.a, k):
            return dict(state='stopped', why='A photo of this house is not for everybody any more. Press “Go on”: Mementa makes the plan again without it.')
        return j if j else dict(state='plan') if os.path.exists(out + '/plan.json') else dict(state='sizes') if os.path.exists(out + '/look.json') else dict(state='stopped')

    def start(self, o):
        tools.need('where')
        a, f = self.work.a, str(o.get('folder') or '')
        if o.get('house'):
            k = o['house']
            place(a, k)
        else:
            top = os.path.realpath(a + '/originals/photos')
            full = os.path.realpath(os.path.join(top, f))
            if not f or os.path.commonpath([full, top]) != top:
                raise Stop('Choose a folder of the archive.')      # the page never opens another folder of this computer
            k = begin(a, full)
        with self.lock:
            if any(j['state'] == 'works' for j in self.jobs.values()):
                raise Stop('Mementa is still working on a house. One at a time.')
            self.jobs[k] = dict(state='works', text=STEP['copies'])

        def line(l):
            if l.get('step') in STEP:
                self.jobs[k] = dict(state='works', text=STEP[l['step']], done=l.get('done'), of=l.get('of'))

        def go():
            try:
                look(a, k, line)
                del self.jobs[k]
            except Exception as e:
                self.jobs[k] = dict(state='failed', why=str(e) if isinstance(e, Stop) else 'It stopped with an error. Your photos are as they were.')
                if not isinstance(e, Stop):
                    traceback.print_exc()
        threading.Thread(target=go, daemon=True).start()
        return dict(id=k)

    def look(self, o):
        out = place(self.work.a, o.get('house'))
        if closed(self.work.a, o['house']):
            return dict(name=read(out + '/house.json')['name'], state=self.at(o['house']))
        return dict(name=read(out + '/house.json')['name'], state=self.at(o['house']), look=read(out + '/look.json'), sizes=read(out + '/sizes.json'), disagree=[dict(name=z['name'], metres=z['metres']) for z in read(out + '/disagree.json', [])], plan=read(out + '/plan.json'), rooms=read(out + '/rooms.json', {}))

    def plan(self, o):
        place(self.work.a, o.get('house'))
        if closed(self.work.a, o['house']):
            return self.look(o)
        plan(self.work.a, o.get('house'), o.get('sizes'))
        return self.look(o)

    def name(self, o):
        """what the family calls a room"""
        out, n = place(self.work.a, o.get('house')), short(o.get('name'), 40)
        R = read(out + '/plan.json', {}).get('rooms', [])
        i = o.get('room')
        if not isinstance(i, int) or not 0 <= i < len(R):
            raise Stop('This room is not here.')
        names = read(out + '/rooms.json', {})
        names[str(i)] = n
        save(out + '/rooms.json', {k: v for k, v in names.items() if v})
        return self.look(o)

    def again(self, o):
        """new clicks, or after more photos came"""
        out = place(self.work.a, o.get('house'))
        if os.path.exists(out + '/plan.json'):
            os.remove(out + '/plan.json')
        return self.look(o)

    def picture(self, k, name):
        f = f'{home(self.work.a)}/{k}/img/{name}'
        return f if KEY.fullmatch(k) and re.fullmatch(r'[0-9a-f]{12}(-s)?\.jpg', name) and os.path.isfile(f) and name[:12] not in seen(self.work.a)[1] else None
