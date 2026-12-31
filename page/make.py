"""Makes the web page of Mementa in a new folder: the page, the instructions for an AI, the download, and the sample archive.

  python3 page/make.py <new folder> [--address https://mementa.ai] [--code <address of the repository>]

It sends nothing anywhere. The faces and most pictures on the page come out of the sample itself."""
import argparse, html, json, os, re, shutil, subprocess, sys, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from mementa.picture import cut
LINE = 'Read the instructions at {}/start, help me make our family archive on this computer, and give me the link that opens it.'
# what it does: the title, one line, the picture (a title in the sample, or a file in page/pictures), and where it opens in the sample
DOES = (('Photos', 'See who is in each one, and watch a person grow up through the years.', 'Lorin with three children', '#/pictures'),
        ('Home movies', 'Play your films, with who is in them, when, and where.', 'Orville flies for the Army', ''),
        ('Places', 'See your photos on a map, and add a place with one press.', 'map.webp', '#/places'),
        ('Letters and documents', 'Add PDFs, Word files, and scans, and link them to people.', 'The telegram home', ''),
        ('Family tree', 'Bring one from another program, or build it as you talk.', 'tree.webp', '#/tree'),
        ('Stories', 'Each story opens with its people, photos, and films.', 'The first flight', 'Twelve seconds'),
        ('Interviews', 'Get one good question at a time, and record the answer.', 'interview.webp', None),
        ('Talk about a photo', 'Look at a photo and press Talk. Your voice stays with it.', 'tell.webp', None),
        ('Repair old photos', 'Fix dust, scratches, and faded color in a copy.', 'repair.webp', None),
        ('Words from sound and paper', 'Turn recordings and typed letters into text.', 'words.webp', None))
FACTS = ('Orville Wright', 'birth', 'born'), ('Wilbur Wright', 'death', 'died')
KIND = 'webp' if shutil.which('magick') else 'jpg'
MONTHS = 'January February March April May June July August September October November December'.split()
HEADERS = '''/*
  Content-Security-Policy: default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'
  Cache-Control: public, max-age=0, must-revalidate, no-transform
  Referrer-Policy: no-referrer
  X-Content-Type-Options: nosniff
/start
  Content-Type: text/plain; charset=utf-8
'''


def brief(date):
    """a date as the front of the archive writes it"""
    y = re.search(r'\d{4}', date or '')
    if not y:
        return ''
    return date.replace(' to ', '–') if re.fullmatch(r'\d{4} to \d{4}', date) else ('about ' if date.startswith('about') else '') + y[0]


def place(box, ratio):
    """the whole picture, laid so that its frame shows only the face"""
    w, h, x, y = cut(box, ratio)
    return f'width:{100 / w:.2f}%;height:{100 / h:.2f}%;left:{-100 * x / w:.2f}%;top:{-100 * y / h:.2f}%'


def parts(family):
    """the pieces of the page that come from the sample"""
    e, people, items = html.escape, family['people'], family['items']
    born = lambda i: next((re.search(r'\d{4}', f['date'])[0] for f in people[i]['facts'] if f['kind'] == 'birth' and f.get('date')), '9999')
    faces = []
    for i in sorted(people, key=born):
        looks = [(x['id'], w['px'], f'faces/{x["id"]}.{KIND}', place(w['box'], x['r']), brief(x.get('date')), ('Maybe ' if w['sure'] == 'maybe' else '') + people[i]['name'])
                 for x in ({'id': k, **v} for k, v in items.items()) for w in x.get('who') or [] if w['id'] == i and w.get('px', 0) >= 140]
        if not looks:
            continue
        looks.sort(key=lambda l: (re.findall(r'\d{4}', l[4]) or ['9999'])[0] + ('' if l[4].isdigit() else ' '))
        at = next((n for n, l in enumerate(looks) if l[0] == people[i].get('portrait')), max(range(len(looks)), key=lambda n: looks[n][1]))
        _, _, src, where, year, name = looks[at]
        faces.append((-len(looks), len(faces), f'    <a class="face" href="demo/index.html#/person/{i}" aria-label="{e(name)}" data-at="{at}" data-looks="{e(json.dumps([l[2:] for l in looks], ensure_ascii=False))}">'
                     f'<span class="cut"><img src="{src}" alt="" style="{where}"{{lazy}}></span><i>{year}</i><span class="tip">{e(name)}</span></a>'))
    faces = [f.replace('{lazy}', '') if n < 6 else f.replace('{lazy}', ' loading="lazy"') for n, (_, _, f) in enumerate(sorted(faces))]      # who has the most years comes first
    used = sorted({s for f in faces for s in re.findall(r'faces/(\w+)\.', f)})
    left = lambda c: c - len(faces) % c
    does = []
    for title, line, see, to in DOES:
        i = next((i for i, x in items.items() if x.get('title') == see), None)
        if i is None and not see.endswith('.webp'):
            sys.exit(f'The sample has nothing with the title "{see}".')
        if to == '':
            to = '#/item/' + i
        elif to and not to.startswith('#'):
            to = '#/story/' + next(s['id'] for s in family['stories'] if s['title'] == to)
        tag, at = ('a', f' href="demo/index.html{to}"') if to else ('div', '')
        kind = ' page' if i is None else ' play' if items[i]['kind'] == 'film' else ''
        src = f'demo/m/{items[i]["s"]}' if i else 'pictures/' + see
        does.append(f'    <{tag} class="do"{at}><span class="look{kind}"><img src="{src}" alt=""></span><b>{e(title)}</b><span class="say">{e(line)}</span></{tag}>')
    facts = []
    for who, kind, word in FACTS:
        i = next(i for i, p in people.items() if p['name'] == who)
        f = next(f for f in people[i]['facts'] if f['kind'] == kind and f.get('source'))
        facts.append(f'      <p><b>{e(who)}</b>, {word} {long(f.get("date"))}{", " + e(f["place"]) if f.get("place") else ""}<span class="from">Source: {e(f["source"])}. Said by {e(f["by"])}.</span></p>')
    return used, dict(FACES='\n'.join(faces), DOES='\n'.join(does), FACTS='\n'.join(facts), SPANS=f'--c2:{left(2)};--c3:{left(3)};--c5:{left(5)}',
                PICTURES=str(sum(x['kind'] == 'photo' for x in items.values())), QUESTION=e(next(q for q in family['asked'] if 'daughter' in q)))


def guide(text):
    """one of the guides in docs/ as a part of a web page. It knows what they use: headings, lists, bold, code and links, one line each."""
    def words(t):
        t = re.sub(r'`([^`]+)`', r'<code>\1</code>', html.escape(t, quote=False))
        return re.sub(r'\[([^]]+)\]\((https?:[^)"]+)\)', r'<a class="link" href="\2">\1</a>', re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', t))
    out = []
    for block in re.split(r'\n\s*\n', text.strip()):
        lines = block.split('\n')
        many = next((tag for tag, mark in (('ul', r'- '), ('ol', r'\d+\. ')) if all(re.match(mark, l) for l in lines)), None)
        if many:
            out.append(f'<{many}>' + ''.join('<li>' + words(re.sub(r'^(- |\d+\. )', '', l)) + '</li>' for l in lines) + f'</{many}>')
        elif lines[0].startswith('#'):
            n = len(lines[0]) - len(lines[0].lstrip('#'))
            out.append(f'<h{n}>{words(lines[0][n:].strip())}</h{n}>')
        else:
            out.append(f'<p>{words(" ".join(lines))}</p>')
    return '\n'.join('  ' + x for x in out)


def long(date):
    m = re.fullmatch(r'(\d{4})-(\d\d)-(\d\d)', date or '')
    return f'{int(m[3])} {MONTHS[int(m[2]) - 1]} {m[1]}' if m else html.escape(date or '')


def house(to):
    """the early extra, shown on a made-up house: the real page of the program, with a finished run (page/house/run.json) in place of the program"""
    shutil.copytree(ROOT + '/page/house', to)
    os.makedirs(to + '/img/the-made-up-house')
    for f in os.listdir(to + '/img'):
        if f.endswith('.webp'):
            os.replace(f'{to}/img/{f}', f'{to}/img/the-made-up-house/{f}')
    for f in ('live.css', 'house.css', 'house.js'):
        with open(f'{ROOT}/mementa/live-pages/{f}', encoding='utf-8') as h:
            text = h.read()
        with open(f'{to}/{f}', 'w', encoding='utf-8') as h:
            h.write(text.replace("${small ? '-s' : ''}.jpg", "${small ? '-s' : ''}.webp"))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('out')
    p.add_argument('--address', default='https://mementa.ai')
    p.add_argument('--code', default='mementa.zip')
    o = p.parse_args()
    line = LINE.format(o.address)
    if len(line) > 160:
        sys.exit('The line to paste is longer than 160 characters.')
    subprocess.run([sys.executable, ROOT + '/mementa.py', 'demo', '--only-make'], check=True, stdout=subprocess.DEVNULL)
    os.makedirs(o.out)
    read = lambda f: open(os.path.join(ROOT, f), encoding='utf-8').read()
    data = read('demo-archive/site/data.js')
    family = json.loads(data[len('window.FAMILY='):].rstrip().rstrip(';'))
    page = read('page/index.html')
    used, pieces = parts(family)
    os.makedirs(o.out + '/faces')
    for i in used:      # the same whole pictures as in the sample, lighter for a phone when ImageMagick is here
        src, to = f"{ROOT}/demo-archive/site/m/{family['items'][i]['m']}", f'{o.out}/faces/{i}.{KIND}'
        subprocess.run(['magick', src, '-resize', '1000x1000>', '-strip', '-quality', '58', to], check=True) if KIND == 'webp' else shutil.copyfile(src, to)
    for k, v in dict(pieces, CODE=html.escape(o.code), ADDRESS=html.escape(o.address), LINE=html.escape(line)).items():
        page = page.replace('{' + k + '}', v)

    def write(f, text):
        with open(os.path.join(o.out, f), 'w', encoding='utf-8') as h:
            h.write(text)
    write('index.html', page)
    write('where.html', read('page/where.html').replace('{CODE}', html.escape(o.code)))
    first, _, rest = read('page/where.html').replace('{CODE}', html.escape(o.code)).partition('<main class="plain">')      # the guide wears the same head and foot
    first = re.sub(r'(<meta name="description" content=")[^"]*', r'\1Keep your family site at home, or put it on a web host with a lock.', first).replace('<title>Where your things go', '<title>Where your site can live')
    write('host.html', first + '<main class="plain guide">\n' + guide(read('docs/HOST.md')) + '\n</main>' + rest.partition('</main>')[2])
    write('_headers', HEADERS)
    for f in ('start', 'start.txt'):      # the same words: one for an AI, one that every browser shows
        write(f, read('START.md').replace('https://mementa.ai', o.address))
    write('LICENSE.txt', read('LICENSE'))
    for f in ('page.css', 'page.js'):
        shutil.copyfile(f'{ROOT}/page/{f}', f'{o.out}/{f}')
    for f in ('icon.svg', 'icon-32.png', 'icon-180.png'):
        shutil.copyfile(f'{ROOT}/mementa/web/{f}', f'{o.out}/{f}')
    shutil.copyfile(ROOT + '/page/share.png', o.out + '/share.png')
    shutil.copytree(ROOT + '/page/pictures', o.out + '/pictures')
    shutil.copytree(ROOT + '/mementa/web/fonts', o.out + '/fonts')
    shutil.copytree(ROOT + '/demo-archive/site', o.out + '/demo')      # follows the pointers: real files
    os.remove(o.out + '/demo/.made-by-mementa')
    demo = read('demo-archive/site/index.html')
    write('demo/index.html', demo.replace('<footer id="foot"></footer>', '<footer id="foot"><a href="../index.html">About Mementa</a></footer>'))
    house(o.out + '/house')
    files = subprocess.run(['git', '-C', ROOT, 'ls-files', '-z'], capture_output=True, text=True, check=True).stdout.split('\0')
    with zipfile.ZipFile(o.out + '/mementa.zip', 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(x for x in files if x and not x.startswith(('page/', '.github/'))):
            i = zipfile.ZipInfo('mementa/' + f, (2026, 1, 1, 0, 0, 0))
            i.compress_type, i.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            with open(os.path.join(ROOT, f), 'rb') as h:
                z.writestr(i, h.read())
    print(f'{o.out}/index.html\n{line}')


if __name__ == '__main__':
    main()
