#!/usr/bin/env python3
"""One private archive of a family: photos, films, letters, recordings and the tree, with who said what.

  mementa.py demo                          the sample, a family from public photographs: makes it, and opens it here
  mementa.py demo two-sides                a made-up family: the same archive through the eyes of different relatives
  mementa.py new --title "The Examples"    an empty archive with its folders
  mementa.py allow pictures yes --by Rosa  may the AI look at pictures (words: read letters and hear recordings; faces: may a program here measure faces; papers, sexual: may a program here mark new photos, docs/NEW.md)? yes or no, and who said so
  mementa.py add                           reads the folders. Safe to run again. New photos and films wait until somebody has looked through them on the page "New photos" (docs/NEW.md)
  mementa.py add --from <folder>           copies what is new from a scanner, a stick or an export first (--scan: old prints; the camera's day is no date)
  mementa.py add --by Rosa                 the same, and says who added them. Only Rosa sees the new ones until she shows them, and only she is asked who the faces in them are
  mementa.py account Rosa                  a link for Rosa that works once: she chooses a passcode for the pages. Also when she forgot it. --photos all, or a folder: she added those that nobody added yet
  mementa.py status                        how much there is, and what the AI may look at
  mementa.py questions                     what is not known yet, the most useful question first
  mementa.py find "max"                    ids of people, things and pets, files, stories, facts, sources
  mementa.py write file.json               writes down what a person said (write --help shows the form)
  mementa.py build   |   mementa.py serve      the private pages, and the address to open them. While serve runs, the pages can also
                                           add files, say when and where, record an interview, let somebody talk about a picture, and ask who a face is
  mementa.py visitor                       who may look, who waits for a yes, and what is asked about them (docs/LOOKING.md)
  mementa.py visitor nora@example.org --is "Nora Example" --by Rosa      Rosa, who keeps the archive, says who that is. --is guest: somebody of no family; --off: off the list; --change: it is somebody else now
  mementa.py looks "Nora Example"          the family through her eyes: who is near, and what she calls them
  mementa.py interview --for Rosa          questions for a talk, to print
  mementa.py propose file.json             things that somebody seems to have said. They wait for a person's yes (propose --help)
  mementa.py tools   |   mementa.py tools get speech --by Rosa       bigger tools: what each does, its size and license. One command each, after a yes
  mementa.py faces find | forget | file.json   groups of faces: found here, thrown away (and the yes with them), or from another program (docs/FACES.md)
  mementa.py pets find | forget            looks for cats and dogs in the pictures, on a Mac; a person names them on the page "Which pet is this?" (docs/THINGS.md)
  mementa.py words <file|all>              writes down what is said in recordings and films
  mementa.py read <file|folder|all>        reads typed letters and printed captions
  mementa.py dates <film|all>              looks for the date in the corner of a film
  mementa.py film <film|all>               its scenes, and a copy that every browser plays
  mementa.py repair <photo> --do edges,color,dust,sharp --by Rosa      a repaired copy beside the original, only when somebody asked
  mementa.py where <folder>                works out where in one house each photo of a folder was taken (docs/WHERE.md); then the page “Where was this taken?”. An early extra
  mementa.py check [--all]                 what is wrong. --all reads every file again
  mementa.py changes   |   mementa.py undo 12  the last changes, and one of them back
  mementa.py backup <folder>               a copy of the archive file (not of the pictures)
  mementa.py public show|yes|no <id> --by Rosa       one thing at a time. Nothing is public before a yes
  mementa.py public copy <new folder>      a copy for strangers, checked. It is not sent anywhere
  mementa.py host <folder> --by Rosa       the whole private site as a plain folder for a web host, with real files. Lock the
                                           place first: docs/HOST.md. It is not sent anywhere. Run it again to renew the folder
                                           --for "Nora Example": only what is on her side; the rest is not in the folder

The archive is the folder "Family Archive" in your home folder; -a <folder> says another one.
Python 3.9 or later. Nothing to install: everything above works without the tools, except the lines that need one."""
import argparse, json, os, sqlite3, sys, time

sys.dont_write_bytecode = True
if sys.version_info < (3, 9):
    sys.exit('This needs Python 3.9 or later: https://www.python.org/downloads/')
HERE = os.path.dirname(os.path.abspath(__file__))
from mementa import accounts, bring, check, faces, film, held, interview, live, looking, marks, pets, propose, public, questions, repair, site, tools, waits, where, words, write
from mementa.imports import folder, gedcom, icloud, takeout
from mementa.store import Stop, Store, read

FOLDERS = dict(photos='pictures; folders are welcome, their names help', films='films and videos', letters='letters and other documents: .pdf, .docx (Word), .txt, .md, or scans', recordings='sound: interviews, tapes',
               tree='a tree file from any program: .ged (GEDCOM)', takeout='an unpacked Google Takeout of Google Photos')


def new(a, title):
    if os.path.exists(a + '/archive.sqlite'):
        raise Stop(f'There is an archive in {a} already.')
    os.makedirs(a, mode=0o700, exist_ok=True)
    for f, what in FOLDERS.items():
        os.makedirs(f'{a}/originals/{f}', exist_ok=True)
    os.umask(0o077)
    s = Store(a + '/archive.sqlite')
    with s.change('a new archive') as ch:
        ch.add('setting', id='title', value=title or 'Our family', said_by='the family')
    return s


def add(s, a):
    folder.run(s, a + '/originals')
    takeout.run(s, a + '/originals')
    icloud.run(s, a + '/originals')
    gedcom.run(s, a + '/originals')


def allow(s, what, value, by):
    if not by:
        raise Stop('Say who said so: --by "Name"')
    if (what, value) == ('faces', 'no'):      # not only from now on: what was found goes too
        return faces.forget(s, by)
    with s.change(f'{by} said {value} to {what}') as ch:
        i = 'may see ' + what
        clean = marks.stop(ch, what) if what in marks.CHECKS and value == 'no' else None
        if ch.row('setting', i):
            ch.set('setting', i, value=value, said_by=by)
        else:
            ch.add('setting', id=i, value=value, said_by=by)
        if clean:
            ch.burn(lambda t, x: False, clean)


def version():
    """The day of this Mementa, and after three months a word to look for a newer one. It asks nothing on the internet."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'VERSION')) as f: day = f.read().strip()
        old = time.time() - time.mktime(time.strptime(day, '%Y-%m-%d')) > 92 * 86400
    except (OSError, ValueError): return 'This Mementa has no date. Look at https://mementa.ai/start for a newer one.'
    return f'Mementa of {day}.' + (' That is more than three months ago. Look at https://mementa.ai/start for a newer one.' if old else '')


def status(s):
    n = lambda sql: s.one(sql)[0]
    print(f"{s.one('SELECT value FROM setting WHERE id=?', 'title')[0]}: {n('SELECT count(*) FROM person WHERE id NOT IN (SELECT id FROM waits_person)')} people, {n('SELECT count(*) FROM fact WHERE person_id NOT IN (SELECT id FROM waits_person) AND (other_id IS NULL OR other_id NOT IN (SELECT id FROM waits_person))')} facts, {n('SELECT count(*) FROM thing')} things and pets, {n('SELECT count(*) FROM story')} stories")
    for r in s.all('SELECT kind, count(*) n, sum(date IS NULL) d, sum(id NOT IN (SELECT item_id FROM item_person)) w FROM item WHERE missing=0 AND id NOT IN (SELECT item_id FROM waits) GROUP BY kind'):
        print(f"  {r['n']} {r['kind']}{'s' * (r['n'] > 1)}: {r['d']} without a date, {r['w']} with nobody named")
    for what, words in (('pictures', 'look at pictures'), ('words', 'read letters and transcripts'), ('faces', 'let a program on this computer measure faces'), ('papers', 'let a program on this computer mark new photos of papers, hospitals and bathrooms'), ('sexual', 'let a program on this computer mark new photos that may be sexual')):
        r = s.one('SELECT * FROM setting WHERE id=?', 'may see ' + what)
        print(f"  May the AI {words}? " + (f"{r['value']}, said {r['said_by']}" if r else 'NOT ASKED YET. That means no.'))
    print('  ' + version())
    print('  Tools here: ' + (', '.join(t for t in tools.CATALOG if tools.ready(t)) or 'none') + '. mementa.py tools shows them all')
    n_ = len(propose.waiting(s))
    if n_:
        print(f'  {n_} things that somebody said wait for a yes')
    n_ = pets.waiting(s)
    if n_:
        print(f'  {n_} animals wait for a name: mementa.py serve, and there "Which pet is this?"')
    if waits.rows(s.db, None, False):
        print('  New photos wait until somebody has looked through them: mementa.py serve, and there "New photos". Do not look at them before that.')
    old_copy(s)
    print(f"  Public: {sum(n(f'SELECT count(*) FROM {t} WHERE sees=' + chr(39) + 'public' + chr(39)) for t in public.THINGS)} things with a yes")


def find(s, text):
    like = '%' + text.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
    for t, show, cols in (('person', "name||' ('||CASE living WHEN 'no' THEN 'not living' WHEN 'yes' THEN 'living' ELSE 'living or not: unknown' END||')'", "name||coalesce((SELECT group_concat(name,' ') FROM other_name WHERE person_id=person.id),'')"),
                          ('item', "path||coalesce('  '||date,'')||coalesce('  '||title,'')", "path||coalesce(title,'')||coalesce(note,'')||coalesce(place,'')"),
                          ('story', 'title', 'title||text'), ('thing', "name||' ('||kind||coalesce(', '||what,'')||')'", "name||coalesce(what,'')||coalesce((SELECT group_concat(name,' ') FROM thing_name WHERE thing_id=thing.id),'')"), ('source', 'title', 'title'), ('fact', "(SELECT name FROM person WHERE id=person_id)||', '||kind||coalesce(' '||(SELECT name FROM person WHERE id=other_id),'')||coalesce(' '||date,'')||coalesce(', '||place,'')||coalesce(', '||text,'')",
                           "(SELECT name FROM person WHERE id=person_id)||coalesce(place,'')||coalesce(text,'')||coalesce(date,'')"),
                          ('thing_fact', "(SELECT name FROM thing WHERE id=thing_id)||', '||kind||coalesce(' '||(SELECT name FROM person WHERE id=person_id),'')||coalesce(' '||date,'')||coalesce(', '||place,'')||coalesce(', '||text,'')",
                           "(SELECT name FROM thing WHERE id=thing_id)||coalesce((SELECT name FROM person WHERE id=person_id),'')||coalesce(place,'')||coalesce(text,'')||coalesce(date,'')")):
        open_ = dict(person=' AND id NOT IN (SELECT id FROM waits_person)', item=' AND id NOT IN (SELECT item_id FROM waits)', fact=" AND person_id NOT IN (SELECT id FROM waits_person) AND coalesce(other_id, '') NOT IN (SELECT id FROM waits_person)").get(t, '')
        for r in s.all(f"SELECT id, {show} x FROM {t} WHERE ({cols}) LIKE ? ESCAPE '\\'{open_} LIMIT 40", like):
            print(f"{r['id']}  {t:7} {r['x']}")


def build(s, a, sample=False):
    d = site.build(s.db, a, a + '/site', sample=sample)
    print(f"Pages: {len(d['people'])} people, {len(d['items'])} files, {len(d['stories'])} stories. {a}/site/index.html")
    report(check.archive(a) + check.pages(a, a + '/site'))
    old_copy(s)


def old_copy(s):
    """a copy that an older version made for a web host"""
    at, n = (s.one('SELECT value FROM setting WHERE id=?', i) for i in ('web copy', 'web copy pages'))
    if at and (not n or int(n[0]) < site.PAGES):
        print(f'The copy for a web host of {at[0]} was made by an older Mementa. It can show faces without a name to everybody who opens it. Make it again and put it up again: docs/HOST.md')


def report(bad):
    print('\n'.join('NOT RIGHT: ' + b for b in bad[:40]) or 'Checked: all right.')
    return bool(bad)


def looks(s, name):
    d = looking.settle(site.collect(s.db, 'family')[0])
    r = [i for i, p in d['people'].items() if name in (i, p['name'], *p.get('also', []))]
    if len(r) != 1:
        raise Stop(f'{len(r)} people are called "{name}". Use the id: mementa.py find "{name}"')
    v = looking.view(d, r[0], site.eyes(s.db, d)[0])
    for i in v['order']:
        n, _, call, line = v['people'][i]
        print(f"{n if n < looking.OTHER else '-'}  {call:24} {d['people'][i]['name']}{', ' + line if line else ''}")
    seen = sum(x[1] < looking.OTHER for x in v['items'].values())
    print(f"{seen} of {len(v['items'])} files show somebody on this side.")
    if v['asks']:
        print('Ask what they call: ' + ', '.join(d['people'][i]['name'] for i in v['asks']))


def visitor(s, address, who, by, off=False, change=False):
    if address:
        if not (who or off) or not by:
            raise Stop('Say who that is, and who says so: mementa.py visitor <address> --is "Name" --by "Keeper"   (or --is guest, or --off)')
        write.run(s, dict(said_by=by, records=[dict(do='visitor', address=address, change=change, **(dict(off=True) if off else {'is': 'guest'} if who == 'guest' else dict(person=who)))]))
    P = looking.settle(site.collect(s.db, 'family')[0])
    for v in s.all('SELECT v.*, p.name, p.sees FROM visitor v LEFT JOIN person p ON p.id=v.person_id ORDER BY v.yes_by IS NOT NULL, v.address'):
        if v['yes_by']:
            print(f"{v['address']}: {v['name'] or ', '.join(filter(None, (v['says'], v['who'])))}, said {v['yes_by']}. {'This person is not shown to anybody now, so the address opens nothing.' if v['sees'] == 'held' else 'Their own link ends with index.html#/i/' + v['key']}")
        else:
            print(f"{v['address']} waits for a yes. {'They say: ' + v['says'] + '. ' if v['says'] else ''}It could be: {', '.join(P['people'][i]['name'] for i in looking.likely(P, v['address'])[:3])}")
    if not s.one('SELECT 1 FROM visitor'):
        print('Nobody yet. Without this, everybody sees the family as it is, with full names.')


def account(s, name, photos, yes=False):
    """who signs in on the pages of this computer, and who added which photos (docs/FACES.md)"""
    if name and yes:
        accounts.vouch(s, name)
        print(f'Written down: the account {name} belongs to {name}.')
    if name and photos:
        f, i = photos.strip('/'), accounts.trusted(s, name)
        l = [r['item_id'] for r in s.all('SELECT w.item_id, i.path FROM waits w JOIN item i ON i.id=w.item_id WHERE w.account_id IS NULL') if f == 'all' or r['path'].startswith(f + '/')]
        if l:      # new ones that came without a name: from now on they wait for this person alone
            accounts.give(s, i, l)
            print(f'{waits.claim(s, i, l)} new files wait for {name} now.')
        l = accounts.nobodys(s) if f == 'all' else {r['id'] for r in s.all('SELECT id, path FROM item') if r['path'].startswith(f + '/')} & accounts.nobodys(s)
        print(f'{accounts.give(s, accounts.trusted(s, name), sorted(l)) if l else 0} photos are written down as added by {name}. What somebody else added stays theirs.')
    elif name and not yes:
        print(f'For {name} alone, and only once: start mementa.py serve, and put this behind the address that it gives:\n  live/#in/{accounts.link(s, name)}\nThere {name} chooses a passcode. An old one stops working.')
    for r in s.all('SELECT a.*, (SELECT count(*) FROM added d WHERE d.account_id=a.id AND d.id NOT IN (SELECT item_id FROM waits)) n FROM account a ORDER BY a.name'):
        print(f"{r['name']}: added {r['n']} files. {'Has a passcode.' if r['lock'] and r['known'] else 'Made on the page; nobody has said yet who it is. When it is ' + r['name'] + ': mementa.py account ' + json.dumps(r['name'], ensure_ascii=False) + ' --yes' if r['lock'] else 'Has no passcode yet. A link for it: mementa.py account ' + json.dumps(r['name'], ensure_ascii=False)}")
    rest = len(accounts.nobodys(s))
    if rest:
        print(f'Of {rest} photos nobody said who added them, so nobody is asked about the faces in them. Ask, then: mementa.py account "Name" --photos all')


def host(s, a, folder, by, me=None):
    """everything the family sees, in one folder that any web host takes. Whoever can open it there sees all of it."""
    if not by:
        raise Stop('Say who asked for it: --by "Name". First read docs/HOST.md: this copy holds everything the family sees, so it needs a lock.')
    out, home = os.path.realpath(os.path.expanduser(folder)), os.path.realpath(a)
    if (out + os.sep).startswith(home + os.sep) or (home + os.sep).startswith(out.rstrip(os.sep) + os.sep):
        raise Stop('Name a folder outside the archive.')
    mark = out + '/.made-by-mementa'
    if os.path.lexists(out) and not (os.path.isfile(mark) and open(mark, encoding='utf-8').read() == 'host'):
        raise Stop(f'{out} is there already and is not such a copy. Name a new folder.')      # a copy for strangers must never turn into this one
    d = site.build(s.db, a, out, host=True, me=me)
    if report(check.archive(a) + check.pages(a, out)):
        import shutil
        shutil.rmtree(out)      # made a moment ago by this command
        print('The copy was thrown away.')
        return True
    with s.change(f'{by} asked for a copy for a web host') as ch:
        now = dict(value=time.strftime('%Y-%m-%d %H:%M:%S'), said_by=by)
        ch.set('setting', 'web copy', **now) if ch.row('setting', 'web copy') else ch.add('setting', id='web copy', **now)
        now = dict(value=str(site.PAGES), said_by=by)
        ch.set('setting', 'web copy pages', **now) if ch.row('setting', 'web copy pages') else ch.add('setting', id='web copy pages', **now)
    size = sorted((os.path.getsize(os.path.join(p, f)), f) for p, _, names in os.walk(out) for f in names)
    mb = lambda n: f'{n / 1e6:.1f} MB' if n < 1e9 else f'{n / 1e9:.1f} GB'
    print(f"{len(d['people'])} people, {len(d['items'])} files, {len(d['stories'])} stories in {out}")
    print(f'{len(size)} files, {mb(sum(n for n, _ in size))} in all. The largest is {mb(size[-1][0])}.')
    big = [f.split('-')[0].split('.')[0] for n, f in size if n > 25 * 1024 * 1024]
    if big:
        print(f"{len(big)} {'is' if len(big) == 1 else 'are'} larger than 25 MiB, which some hosts refuse (docs/HOST.md): {', '.join(d['items'][i].get('title') or s.one('SELECT path FROM item WHERE id=?', i)[0] for i in big[:5] if i in d['items'])}{' and more' if len(big) > 5 else ''}")
    print('It holds only what is on the side of ' + d['people'][me]['name'] + ', and the names there, the living too.\nNothing was sent. Lock the place first, then upload, then try the lock: docs/HOST.md' if me else 'It holds everything the family sees: names, the living too, exact places, and what the cameras wrote into the files.\nNothing was sent. Lock the place first, then upload, then try the lock: docs/HOST.md')


def load(path):
    try:
        with (sys.stdin if path == '-' else open(path, encoding='utf-8-sig')) as f:
            return json.load(f)
    except FileNotFoundError:
        raise Stop(f'There is no file {path}.')
    except ValueError as e:
        raise Stop(f'This is not JSON: {e}')


def demo(port, only_make, which):
    a, ex = (os.path.join(HERE, 'demo-archive'), HERE + '/example') if which == 'wright' else (os.path.join(HERE, 'demo-two-sides'), HERE + '/example/two-sides')
    if not os.path.exists(a + '/demo-is-ready'):
        import shutil
        if os.path.exists(a):
            shutil.rmtree(a)      # a sample that stopped half way; only copies of example/ are in it
        s = new(a, 'The Wrights' if which == 'wright' else 'Two sides')
        for f in FOLDERS:
            if os.path.exists(f'{ex}/{f}'):
                shutil.copytree(f'{ex}/{f}', f'{a}/originals/{f}', dirs_exist_ok=True)
        add(s, a)
        allow(s, 'pictures', 'yes', 'the sample')
        allow(s, 'words', 'yes', 'the sample')
        for f in sorted(os.listdir(ex + '/said')):
            write.run(s, load(f'{ex}/said/{f}'))
        open(a + '/demo-is-ready', 'w').close()
    s = Store(a + '/archive.sqlite')
    status(s)
    sample = True if which == 'wright' else 'two-sides'
    build(s, a, sample=sample)
    if not only_make:
        live.run(a, port, add, sample=sample)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage='mementa.py [-a folder] command')
    p.add_argument('-a', '--archive', default=os.environ.get('FAMILY_ARCHIVE') or os.path.expanduser('~/Family Archive'))
    c = p.add_subparsers(dest='do', metavar='command', required=True)
    cmd = lambda n, *args, **kw: [c.add_parser(n, **kw)] and [c.choices[n].add_argument(*x, **y) for x, y in args]
    by, port = (('--by',), {}), (('--port',), dict(type=int, default=8870))
    cmd('demo', (('which',), dict(nargs='?', choices=('wright', 'two-sides'), default='wright')), port, (('--only-make',), dict(action='store_true')))
    cmd('new', (('--title',), {}))
    cmd('allow', (('what',), dict(choices=('pictures', 'words', 'faces', 'papers', 'sexual'))), (('value',), dict(choices=('yes', 'no'))), by)
    for n in ('status', 'build', 'changes'):
        cmd(n)
    cmd('add', (('--from',), dict(dest='src')), (('--scan',), dict(action='store_true')), by)
    cmd('interview', (('--for',), dict(dest='name', default='')))
    cmd('tools', (('what',), dict(nargs='?', choices=('get',))), (('name',), dict(nargs='?', choices=tuple(tools.CATALOG))), by)
    cmd('propose', (('file',), {}), description=propose.HELP, formatter_class=argparse.RawDescriptionHelpFormatter)
    cmd('words', (('item',), {}), (('--language',), dict(help='two letters, when it is not found by itself: en, de, it')))
    for n in ('read', 'dates', 'film'):
        cmd(n, (('item',), {}))
    cmd('repair', (('item',), {}), (('--do',), dict(dest='steps', required=True, help=', '.join(repair.STEPS) + '. turn=90 and straight=-1.5 take a number')), by)
    cmd('questions', (('--number',), dict(type=int, default=5)), (('--ids',), dict(action='store_true')))
    cmd('find', (('text',), {}))
    cmd('write', (('file',), dict(help='a JSON file, or - for what comes in')), description=write.HELP, formatter_class=argparse.RawDescriptionHelpFormatter)
    cmd('faces', (('file',), dict(help='find, forget, or a file')), by)
    cmd('account', (('name',), dict(nargs='?')), (('--photos',), dict(help='all, or a folder such as "photos/box 1"')), (('--yes',), dict(action='store_true', help='the account that was made on the page belongs to this person')))
    cmd('pets', (('what',), dict(choices=('find', 'forget'))))
    cmd('where', (('folder',), {}))
    cmd('serve', port)
    cmd('check', (('--all',), dict(action='store_true')))
    cmd('undo', (('number',), dict(type=int)))
    cmd('backup', (('folder',), {}))
    cmd('public', (('what',), dict(choices=('show', 'yes', 'no', 'copy'))), (('id',), {}), by)
    cmd('host', (('folder',), {}), (('--for',), dict(dest='me')), by)
    cmd('looks', (('name',), {}))
    cmd('visitor', (('address',), dict(nargs='?')), (('--is',), dict(dest='who')), (('--off',), dict(action='store_true')), (('--change',), dict(action='store_true')), by)
    o = p.parse_args()
    a = os.path.abspath(os.path.expanduser(o.archive))
    if o.do == 'demo':
        return demo(o.port, o.only_make, o.which)
    if o.do == 'tools':
        if o.what and not o.name:
            raise Stop('Which one? mementa.py tools shows them.')
        return tools.get(o.name, o.by) if o.what else print(tools.show())
    if o.do == 'new':
        new(a, o.title)
        print(f'A new archive: {a}\nPut things into these folders. They are copies for the archive; nothing here changes them.')
        print('\n'.join(f'  originals/{f:11} {w}' for f, w in FOLDERS.items()))
        return
    if not os.path.exists(a + '/archive.sqlite'):
        raise Stop(f'There is no archive in {a}. Make one: mementa.py new --title "..."')
    s = Store(a + '/archive.sqlite')
    if o.do == 'add':
        there = {r[0] for r in s.all('SELECT id FROM item')}
        who, came = accounts.trusted(s, o.by) if o.by else None, []      # before anything is copied
        if o.src:
            bring.folder(s, o.src, who=who, came=came)
        s.adds = lambda p: who      # new photos and films wait for this person, or for whoever is at the computer
        if os.path.exists(a + '/cache/came.json'):      # a file that somebody sent through the page, and that is not in the archive yet, stays theirs
            sent = load(a + '/cache/came.json')
            s.adds = lambda p: sent.get(p, who)
            s.sent = sent
        s.sent = {**s.sent, **dict.fromkeys(came, who)}
        add(s, a)
        s.adds, s.sent = None, {}
        new_ = [r['id'] for r in s.all('SELECT id FROM item WHERE id NOT IN (SELECT item_id FROM waits WHERE account_id IS NOT ?)', who) if r['id'] not in there]
        if o.by and new_:
            accounts.give(s, accounts.trusted(s, o.by), new_)
            print(f'{o.by} added them.')
        rest = len(accounts.nobodys(s))
        if rest:
            print(f'Of {rest} photos nobody said who added them. Only who added a photo is asked about the faces in it: mementa.py account "Name" --photos all')
        if o.scan:
            fresh = [i for i in new_ if s.one("SELECT 1 FROM item WHERE id=? AND kind='photo'", i)]
            if fresh:
                write.run(s, dict(said_by=o.by or 'the family', records=[dict(do='item', items=fresh, scan=True)]), own=fresh)
        left = [r['item_id'] for r in waits.rows(s.db, who, False) if r['item_id'] not in there]
        if left:
            print(f'{held.count(waits.rows(s.db, who, False))} wait, and nobody else sees them. {o.by or "Somebody"} looks through them first: mementa.py serve, ' + (f'sign in as {o.by}, ' if o.by else '') + 'and there "New photos". Do not open them yourself before that.')
            marks.find(s)
    elif o.do == 'allow':
        allow(s, o.what, o.value, o.by)
    elif o.do == 'status':
        status(s)
    elif o.do == 'questions':
        q = questions.ask(s)
        for _, about, t, ids in q[:o.number]:
            print(f"- [{about}] {t}\n    {' '.join(ids if o.ids else ids[:6])}{' and ' + str(len(ids) - 6) + ' more (--ids shows them)' if len(ids) > 6 and not o.ids else ''}")
        print(f'{len(q)} questions in all.')
    elif o.do == 'find':
        find(s, o.text)
    elif o.do == 'write':
        print('Written: ' + ', '.join(f'{n} {k}' for k, n in write.run(s, load(o.file)).items()) + f". Back with: mementa.py undo {s.one('SELECT max(id) FROM change')[0]}")
    elif o.do == 'faces' and o.file == 'find':
        faces.find(s)
    elif o.do == 'faces' and o.file == 'forget':
        faces.forget(s, o.by or 'the person who keeps the archive')
        print('The measurements and the groups are gone, also from the history. They cannot come back. Names that people gave stay.\nThe answer for faces is "no" now. Before the next search somebody has to say yes again: mementa.py allow faces yes --by "Name"')
    elif o.do == 'pets' and o.what == 'find':
        pets.find(s)
    elif o.do == 'pets':
        pets.forget(s)
        print('What the program saw and its open questions are gone. Names that people gave stay.')
    elif o.do == 'propose':
        print(propose.add(s, load(o.file)), 'wait for a yes: mementa.py serve, and there "Is this right?"')
    elif o.do == 'interview':
        who = s.all('SELECT id FROM person WHERE name=? OR id=?', o.name, o.name)
        print(interview.paper(s, who[0]['id'] if len(who) == 1 else None, o.name))
    elif o.do == 'words':
        words.hear(s, o.item, o.language)
    elif o.do == 'read':
        words.read(s, o.item)
    elif o.do == 'dates':
        words.dates(s, o.item)
    elif o.do == 'film':
        film.run(s, o.item)
    elif o.do == 'where':
        where.run(a, o.folder)
    elif o.do == 'repair':
        steps = {k: v or True for k, _, v in (x.strip().partition('=') for x in o.steps.split(','))}
        i, done = repair.run(s, o.item, steps, o.by)
        print(f"A repaired copy: {', '.join(done['did'])}. Its id is {i}. The original is as it was. Back with: mementa.py undo {s.one('SELECT max(id) FROM change')[0]}")
    elif o.do == 'faces':
        try:
            print(write.faces(s, load(o.file)), 'faces in groups. mementa.py questions asks who they are.')
        except (KeyError, TypeError):
            raise Stop('The form of this file is in docs/FACES.md. Nothing was written.')
    elif o.do == 'build':
        build(s, a)
    elif o.do == 'serve':
        if not site.fresh(a + '/site'):      # also after a new version: the old pages can show groups of faces to everybody
            build(s, a)
        live.run(a, o.port, add)
    elif o.do == 'check':
        return report(check.archive(a, o.all) + (check.pages(a, a + '/site') if os.path.exists(a + '/site') else []))
    elif o.do == 'changes':
        for r in s.all('SELECT c.*, (SELECT count(*) FROM change_row WHERE change_id=c.id) n FROM change c ORDER BY id DESC LIMIT 20'):
            print(f"{r['id']:4}  {time.strftime('%Y-%m-%d %H:%M', time.localtime(r['at']))}  {r['n']} rows  {r['why']}{'  (thrown away for good)' if r['undone_by'] == r['id'] else '  (undone)' if r['undone_by'] else ''}")
    elif o.do == 'undo':
        may = faces.allowed(s)
        s.undo(o.number)
        if may and not faces.allowed(s):      # the yes itself was undone
            faces.forget(s)
        print('It is as it was before.')
    elif o.do == 'backup':
        os.makedirs(o.folder, exist_ok=True)
        f = os.path.join(o.folder, time.strftime('archive-%Y%m%d-%H%M%S.sqlite'))
        os.close(os.open(f, os.O_CREAT | os.O_EXCL, 0o600))
        b = sqlite3.connect(f)
        s.db.backup(b)
        b.close()
        print(f'{f}\nIt holds every name and story in plain form. The pictures are not in it: copy the folder originals too.')
    elif o.do == 'host':
        who = s.all('SELECT id FROM person WHERE name=? OR id=?', o.me, o.me) if o.me else []
        if o.me and len(who) != 1:
            raise Stop(f'{len(who)} people are called "{o.me}". Use the id: mementa.py find "{o.me}"')
        return host(s, a, o.folder, o.by, who[0]['id'] if who else None)
    elif o.do == 'looks':
        looks(s, o.name)
    elif o.do == 'account':
        account(s, o.name, o.photos, o.yes)
    elif o.do == 'visitor':
        visitor(s, o.address, o.who, o.by, o.off, o.change)
    elif o.do == 'public':
        if o.what == 'show':
            print('\n'.join(public.show(s, o.id)))
        elif o.what == 'copy':
            out = os.path.abspath(o.id)
            if os.path.exists(out):
                raise Stop(f'{out} is there already. Name a new folder.')
            d = site.build(read(a + '/archive.sqlite'), a, out, 'public')
            bad = check.archive(a) + check.pages(a, out)
            if report(bad):
                import shutil
                shutil.rmtree(out)      # made a moment ago by this command
                print('The copy was thrown away.')
                return True
            print(f"{len(d['people'])} people, {len(d['items'])} files, {len(d['stories'])} stories in {out}\nNothing was sent. Let the person open index.html there and look at every page first.")
        else:
            for w in public.answer(s, o.id, o.what == 'yes', o.by):
                print('It stays out of the public copy until: ' + w)
            print('Written down.')


if __name__ == '__main__':
    try:
        sys.exit(1 if main() else 0)
    except Stop as e:
        sys.exit(f'STOP: {e}')
    except BrokenPipeError:
        pass
