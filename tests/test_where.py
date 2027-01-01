"""Where was this taken: the page's side of it, with drawings and without the tool; and the plan itself from a house of numbers, when numpy is here."""
import contextlib, io, json, math, os, pathlib, random, re, subprocess, sys, unittest
from unittest import mock
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_pets
from test_all import ROOT, command
from mementa import live, public, serve, site, tools, where
from mementa.store import Stop
try:
    import numpy
except ImportError:
    numpy = None
quiet = lambda: contextlib.redirect_stdout(io.StringIO())
SIZES = [dict(name='Door', metres=.9, a={'0' * 12: [1, 2], '1' * 12: [3, 4]}, b={'0' * 12: [5, 6], '1' * 12: [7, 8]}), dict(name='Piano', metres=1.47, a={'0' * 12: [1, 2], '1' * 12: [3, 4]}, b={'0' * 12: [5, 6], '1' * 12: [7, 8]})]
PLAN = dict(rooms=[dict(x0=0., x1=4., z0=0., z1=3., cameras=4, back=[])], openings=[], photos=[], rest=[], bad=[], sizes=[dict(name='Door', known=.9, measured=.9, off=0), dict(name='Piano', known=1.47, measured=1.48, off=.007)], days=2, dust=[])


class Page(test_pets.Drawn):
    for _n in [n for n in dir(test_pets.Drawn) if n.startswith('test_')]: locals()[_n] = None
    del _n

    def setUp(self):
        super().setUp(); self.o = self.a + '/originals/photos/Old house/1987'; os.makedirs(self.o)
        for n in range(where.LEAST): test_pets.drawing(f'{self.o}/{n}.png', n, 24 + n, 16)      # twelve different ones
        with quiet(): command.add(self.s, self.a)
        self.h = self.work.house; self.calls = []

    def helper(self, name, script, job, line=None):
        self.calls.append(script); self.job = job; out = job['out']
        if script == 'where_marks.py': r = dict(step='matches', photos=len(job['photos']), days=2)
        elif script == 'where_solve.py': pathlib.Path(out, 'solved.json').write_text('{}'); r = dict(step='solve', placed=self.placed)
        elif 'sizes' in job:
            if self.wrong: return [dict(wrong=self.wrong, disagree=['Door', 'Piano'])]
            pathlib.Path(out, 'plan.json').write_text(json.dumps(PLAN)); r = dict(step='plan', sure=4)
        else: pathlib.Path(out, 'look.json').write_text(json.dumps(dict(photos=[], sure=8, of=12))); r = dict(step='look', sure=8, of=12)
        if line: line(r)
        return [r]
    placed, wrong = 9, None

    @contextlib.contextmanager
    def tool(self):
        with mock.patch.object(tools, 'ready', return_value=True), mock.patch.object(tools, 'helper', self.helper): yield

    def wait(self, k):
        for _ in range(500):
            s = self.h.look(dict(house=k))['state']['state']
            if s != 'works': return s
            test_pets.threading.Event().wait(.01)
        self.fail('it never ended')

    def test_nothing_is_there_before_somebody_asks(self):
        s = self.h.state({}); self.assertEqual((s['ready'], s['houses']), (False, [])); self.assertFalse(os.path.exists(self.a + '/where'))
        with self.assertRaisesRegex(Stop, 'tools get where'): self.h.start(dict(folder='Old house'))
        self.assertFalse(os.path.exists(self.a + '/where'))

    def test_the_folders_that_could_be_a_house(self):
        self.assertEqual({f['folder']: f['photos'] for f in where.folders(self.a) if 'house' in f['folder']}, {'Old house': 12, 'Old house/1987': 12}); self.assertNotIn('drawn', [f['folder'] for f in where.folders(self.a)])

    def test_from_the_folder_to_the_plan_and_back(self):
        with self.tool():
            k = self.h.start(dict(folder='Old house'))['id']; self.assertEqual((k, self.wait(k)), ('old-house', 'sizes'))
            self.assertNotIn('Old house', [f['folder'] for f in self.h.state({})['folders']])      # it stands under the houses now, not twice
            o = self.h.plan(dict(house=k, sizes=SIZES)); self.assertEqual((o['state']['state'], o['name'], o['plan']['rooms'][0]['x1']), ('plan', 'Old house', 4.))
            self.assertEqual(self.h.name(dict(house=k, room=0, name='Kitchen'))['rooms'], {'0': 'Kitchen'}); self.assertEqual(self.h.name(dict(house=k, room=0, name=''))['rooms'], {})
            for r in (1, -1, None, '0'):
                with self.assertRaises(Stop): self.h.name(dict(house=k, room=r, name='x'))
            self.assertEqual(self.h.again(dict(house=k))['state']['state'], 'sizes')
            self.assertEqual(self.h.start(dict(folder='Old house'))['id'], k); self.wait(k); self.assertEqual(where.houses(self.a), [k])      # the same folder is the same house
        self.assertEqual(self.calls[:4], ['where_marks.py', 'where_solve.py', 'where_plan.py', 'where_plan.py'])

    def test_only_folders_of_the_archive_and_only_its_own_pictures(self):
        with self.tool():
            for f in ('', '..', '../..', '/', '/etc', self.t, '../letters'):
                with self.assertRaises(Stop): self.h.start(dict(folder=f))
            k = self.h.start(dict(folder='Old house'))['id']; self.wait(k)
        d = f'{self.a}/where/{k}/img'; os.makedirs(d); pathlib.Path(d, 'a' * 12 + '.jpg').write_bytes(b'x')
        self.assertTrue(self.h.picture(k, 'a' * 12 + '.jpg'))
        for x in ((k, '../house.json'), ('..', 'a' * 12 + '.jpg'), (k, 'b' * 12 + '.jpg'), ('no', 'a' * 12 + '.jpg'), (k, 'house.json')): self.assertIsNone(self.h.picture(*x))
        for k in ('..', '../x', '', None, 7):
            with self.assertRaises(Stop): self.h.look(dict(house=k))

    def test_too_few_photos_and_no_house(self):
        with self.assertRaisesRegex(Stop, 'at the very least'): where.begin(self.a, self.a + '/originals/photos/drawn')
        self.placed = 0
        with self.tool(): k = self.h.start(dict(folder='Old house'))['id']; self.assertEqual(self.wait(k), 'failed'); self.assertIn('through the open doors', self.h.look(dict(house=k))['state']['why'])

    def test_two_sizes_that_make_sense(self):
        for l in ([], SIZES[:1], SIZES + SIZES[:1], None, 'x', [dict(SIZES[0], metres=0), SIZES[1]], [dict(SIZES[0], metres=float('nan')), SIZES[1]], [dict(SIZES[0], metres=99), SIZES[1]]):
            with self.assertRaises(Stop): where.sizes(l)
        self.assertEqual(where.sizes(SIZES)[0]['a']['0' * 12], [1., 2.])

    def test_wrong_marks_are_sent_back_and_not_kept(self):
        self.wrong = 'The marks do not fit together.'
        with self.tool():
            k = self.h.start(dict(folder='Old house'))['id']; self.wait(k)
            with self.assertRaisesRegex(Stop, 'do not fit'): self.h.plan(dict(house=k, sizes=SIZES))
            self.assertFalse(os.path.exists(f'{self.a}/where/{k}/sizes.json')); self.assertEqual([z['name'] for z in self.h.look(dict(house=k))['disagree']], ['Door', 'Piano'])
            # another object does not talk them round: the old ones are asked too, until the same name is marked again and fits
            self.wrong = None; self.h.plan(dict(house=k, sizes=[dict(SIZES[0], name='Lamp'), dict(SIZES[1], name='door')])); self.assertEqual([(z['name'], z.get('old', False)) for z in self.job['sizes']], [('Lamp', False), ('door', False), ('Piano', True)])
            self.assertEqual(self.h.look(dict(house=k))['disagree'], [])

    def test_no_copy_for_others_holds_a_plan(self):
        with self.tool(): k = self.h.start(dict(folder='Old house'))['id']; self.wait(k); self.h.plan(dict(house=k, sizes=SIZES))
        with quiet(): command.add(self.s, self.a); command.build(self.s, self.a); command.host(self.s, self.a, self.t + '/host', 'Rosa')
        for d in (self.a + '/site', self.t + '/host'):
            for p, _, names in os.walk(d):
                self.assertNotIn('where', p[len(d):].split(os.sep)); self.assertFalse({'plan.json', 'look.json', 'solved.json', 'sizes.json'} & set(names))

    def test_the_page_and_its_key(self):
        H = live.handler(self.work); s = serve.Server(('127.0.0.1', 0), H); self.addCleanup(s.server_close); self.addCleanup(s.shutdown)
        test_pets.threading.Thread(target=s.serve_forever, daemon=True).start()
        def ask(how, path, body=None, **head):
            c = test_pets.http.client.HTTPConnection('127.0.0.1', s.server_address[1], timeout=20); c.request(how, path, body, head); r = c.getresponse(); b = r.read(); c.close(); return r.status, b
        self.assertIn(b'Where was this taken?', ask('GET', '/live/house/')[1])
        for f in ('house.js', 'house.css'): self.assertEqual(ask('GET', '/live/house/' + f)[0], 200)
        self.assertEqual(ask('GET', '/live/house/img/x/y.jpg')[0], 404); self.assertEqual(ask('POST', '/live/house/state', '{}')[0], 403)
        k = {'X-Mementa': self.work.key, 'Origin': f'http://127.0.0.1:{s.server_address[1]}', 'Content-Type': 'application/json'}; self.assertEqual(json.loads(ask('POST', '/live/house/state', '{}', **k)[1])['ready'], False); self.assertEqual(ask('POST', '/live/house/work', '{}', **k)[0], 400)


class Licenses(unittest.TestCase):
    def test_colmap_is_named_loaded_and_never_inside(self):
        files = [f for f in pathlib.Path(ROOT).rglob('*.py') if not {'tools', 'demo-archive', 'demo-two-sides'} & set(f.relative_to(ROOT).parts)]
        self.assertEqual([f.name for f in files if re.search(r'^\s*(import|from) pycolmap', f.read_text('utf-8'), re.M)], ['where_solve.py'])
        self.assertFalse([f for f in pathlib.Path(ROOT).rglob('*') if 'pycolmap' in f.name.lower() and 'tools' not in f.relative_to(ROOT).parts])
        t = pathlib.Path(ROOT, 'LICENSES.md').read_text('utf-8'); self.assertIn('BSD 3, **with GPL parts**', t); self.assertIn('with GPL parts', tools.CATALOG['where']['license'])

    def test_each_part_is_a_program_of_its_own(self):
        t = pathlib.Path(ROOT, 'mementa/where.py').read_text('utf-8'); self.assertEqual(set(re.findall(r"'(where_\w+\.py)'", t)), {'where_marks.py', 'where_solve.py', 'where_plan.py'})
        for p in pathlib.Path(ROOT, 'mementa').glob('*.py'): self.assertIsNone(re.search(r'^\s*(import|from) (torch|kornia|numpy|PIL)', p.read_text('utf-8'), re.M), p)


@unittest.skipUnless(numpy, 'numpy is not here')
class Plan(unittest.TestCase):
    """two rooms with a door, known to the centimetre: 4 x 3 m and 3 x 3 m. The cameras of the second one never look back at the wall with the door"""
    SCALE = .5      # the solver's units are not metres

    def setUp(self):
        t = test_pets.test_all.tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.t = t.name
        r, D = random.Random(7), (1., 1.9, 2.)      # the door in the wall x = 4: from z, to z, height
        P = []
        for x0, x1, z0, z1 in ((0, 4, 0, 3), (4.12, 7.12, 0, 3)):
            for _ in range(1500):
                y = r.uniform(.05, 2.3); P += [(x0, y, r.uniform(z0, z1)), (x1, y, r.uniform(z0, z1)), (r.uniform(x0, x1), y, z0), (r.uniform(x0, x1), y, z1)]
            P += [(r.uniform(x0, x1), 0, r.uniform(z0, z1)) for _ in range(1500)]
        self.P = P = [p for p in P if not (3.9 < p[0] < 4.2 and D[0] < p[2] < D[1] and p[1] < D[2])]
        self.C = {}
        for n in range(20):
            one = n < 13; at = (r.uniform(.5, 3.4) if one else r.uniform(4.5, 5.2), r.uniform(1.4, 1.6), r.uniform(.5, 2.5)); a = r.uniform(0, 2 * math.pi) if one else r.uniform(-.5, .5)      # room 2: always away from the door
            d = numpy.array([math.cos(a), -.1, math.sin(a)]); d /= numpy.linalg.norm(d); x = numpy.cross(d, (0, 1., 0)); x /= numpy.linalg.norm(x)
            self.C[f'{n:012x}'] = (numpy.array(at), numpy.stack([x, numpy.cross(d, x), d]))
        rays = [(k, j) for j, (at, R) in enumerate(self.C.values()) for k, p in enumerate(P) if self.sees(at, R, p, D)]
        cam = lambda move=0: {n: dict(R=R.tolist(), C=((at + move) * self.SCALE).tolist(), f=800., k=0.) for n, (at, R) in self.C.items()}
        found = {n: dict(c, n=99) for n, c in cam().items()}; found['0' * 11 + '1']['C'] = [9, 9, 9]
        keep = lambda f, x: pathlib.Path(self.t, f).write_text(json.dumps(x))
        keep('solved.json', dict(cameras=cam(), late={}, checks=[dict(cameras=cam(), found=found)], days=2, marks={n: 1000 for n in self.C}, house=list(self.C))); keep('photos.json', dict(bad=[], photos=[dict(name=n, file=n + '.jpg', w=1600, h=1200, when=None, visit=int(n, 16) % 2 if n in self.C else None) for n in [*self.C, 'f' * 12]]))
        numpy.savez(self.t + '/points.npz', xyz=numpy.array(P) * self.SCALE, rays=numpy.array(rays))
        self.marks([(k, k, j) for k, j in rays])

    def marks(self, seen):
        """seen: (the point that the photo shows, the thing it looks like there, photo)"""
        like = numpy.random.default_rng(1).normal(size=(2 * len(self.P), 64)).astype('f4'); os.makedirs(self.t + '/marks', exist_ok=True)
        for j, (n, (at, R)) in enumerate(self.C.items()):
            l = [(k, w) for k, w, i in seen if i == j]; q = (numpy.array([self.P[k] for k, _ in l]) - at) @ R.T
            numpy.savez(f'{self.t}/marks/{n}.npz', at=q[:, :2] / q[:, 2:] * 800 + [799.5, 599.5], what=like[[w for _, w in l]])
        numpy.savez(self.t + '/pairs.npz')

    def sees(self, at, R, p, D):
        q = R @ (numpy.array(p) - at)
        if q[2] < .2 or abs(q[0] / q[2]) > 1 or abs(q[1] / q[2]) > .75: return False
        if (at[0] < 4.06) != (p[0] < 4.06):
            for w in (4., 4.12):
                f = (w - at[0]) / (p[0] - at[0]); z, y = at[2] + f * (p[2] - at[2]), at[1] + f * (p[1] - at[1])
                if not (D[0] < z < D[1] and y < D[2]): return False
        return True

    def click(self, p):
        out = {}
        for n, (at, R) in self.C.items():
            q = R @ (numpy.array(p) - at)
            if q[2] > .3 and abs(q[0] / q[2]) < 1 and abs(q[1] / q[2]) < .75: out[n] = [q[0] / q[2] * 800 + 800, q[1] / q[2] * 800 + 600]
        return dict(list(out.items())[:4])

    def run_(self, sizes=None):
        r = subprocess.run([sys.executable, str(pathlib.Path(ROOT, 'helpers/where_plan.py'))], input=json.dumps(dict(out=self.t, sizes=sizes)), capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr); return json.loads(r.stdout.splitlines()[-1])
    sizes = lambda self, a=2., b=1.: [dict(name='A', metres=a, a=self.click((0, .5, .5)), b=self.click((0, .5, 2.5))), dict(name='B', metres=b, a=self.click((1, 1, 0)), b=self.click((2, 1, 0)))]

    def test_the_two_rooms_and_the_door(self):
        look = self.run_(); self.assertEqual((look['sure'], look['of']), (19, 21)); got = self.run_(self.sizes()); self.assertEqual((got['sure'], got['rest'], got['rooms']), (18, 3, 2))
        # 19 have two answers that agree. Photo 2 stands close to the door and looks through it: only 2 small places of its own room are in other photos too, and with fewer than 10 a place is not tested
        p = json.loads(pathlib.Path(self.t, 'plan.json').read_text()); s = sorted([round(r['x1'] - r['x0'], 2), round(r['z1'] - r['z0'], 2)] for r in p['rooms'])
        for (a, b), (c, d) in zip(sorted(map(sorted, s)), [(3, 3), (3, 4)]): self.assertAlmostEqual(a, c, delta=.08); self.assertAlmostEqual(b, d, delta=.08)
        self.assertEqual(sorted(len(r['back']) for r in p['rooms']), [0, 1])      # the wall that only the next room saw, and the page says so
        self.assertLess(abs(p['sizes'][1]['off']), .01); self.assertEqual({r['name']: r['why'] for r in p['rest']}, {f'{1:012x}': 'far', f'{2:012x}': 'bare', 'f' * 12: 'alone'}); d = [g for g in p['openings'] if g['kind'] == 'door']; self.assertEqual(len(d), 1); self.assertAlmostEqual(d[0]['u1'] - d[0]['u0'], .9, delta=.12)

    def test_a_place_on_few_marks_is_no_place(self):
        f = pathlib.Path(self.t, 'solved.json'); z = json.loads(f.read_text()); n = next(p['name'] for p in (self.run_(), json.loads(pathlib.Path(self.t, 'look.json').read_text()))[1]['photos'])
        z['marks'][n] = 67; f.write_text(json.dumps(z)); self.assertEqual(self.run_()['sure'], 18); self.assertEqual(self.run_(self.sizes())['sure'], 17)      # and photo 2, which cannot be tested
        self.assertIn((n, 'alone'), [(p['name'], p['why']) for p in json.loads(pathlib.Path(self.t, 'plan.json').read_text())['rest']])

    def test_a_room_that_the_rest_speaks_against_gets_no_dots(self):
        f = pathlib.Path(self.t, 'solved.json'); z = json.loads(f.read_text()); self.run_(); out = [p['name'] for p in json.loads(pathlib.Path(self.t, 'look.json').read_text())['photos']][:3]
        z['house'] = [n for n in z['house'] if n not in out]; f.write_text(json.dumps(z)); self.assertEqual(self.run_()['sure'], 16); self.run_(self.sizes())
        self.assertEqual({p['name'] for p in json.loads(pathlib.Path(self.t, 'plan.json').read_text())['rest'] if p['why'] == 'against'}, set(out))

    def test_two_sizes_that_differ_stop_the_plan(self):
        r = self.run_(self.sizes(b=1.2)); self.assertEqual(r['disagree'], ['A', 'B']); self.assertIn('“A” and “B” do not fit together', r['wrong']); self.assertFalse(os.path.exists(self.t + '/plan.json'))

    def test_a_room_that_shows_two_things_at_one_place_gets_no_dots(self):
        """two ends of a hall that lie on each other: most of it is alike, only what hangs on the walls between 1 and 1.4 m is not. Each photo alone looks right; without the test of the room the hall gets false dots"""
        z = dict(numpy.load(self.t + '/points.npz')); n = len(self.P)      # read out: the same file is written again below
        seen = [(k, k + n * (j < 13 and j % 4 > 1 and 1 < self.P[k][1] < 1.4), j) for k, j in z['rays'].tolist()]
        numpy.savez(self.t + '/points.npz', xyz=numpy.concatenate([z['xyz'], z['xyz']]), rays=numpy.array([(w, j) for _, w, j in seen])); self.marks(seen); r = self.run_(self.sizes())
        p = json.loads(pathlib.Path(self.t, 'plan.json').read_text()); hall = {f'{j:012x}' for j in range(13)}
        self.assertEqual(hall & {q['name'] for q in p['photos']}, set(), 'dots in a hall that shows two things at one place'); self.assertEqual(r['twins'], 1)
        self.assertEqual(len(p['alike']), 1); self.assertTrue(set(p['alike'][0]['show']) <= {q['name'] for q in p['rest'] if q['why'] == 'twin'} and p['alike'][0]['show'])      # the page can show which room it is

    def test_marks_that_do_not_fit(self):
        z = self.sizes(); n = next(iter(z[0]['a'])); z[0]['a'][n] = [z[0]['a'][n][0] + 300, 40]; self.assertIn('do not fit together', self.run_(z)['wrong'])
        z = self.sizes(); z[1]['b'] = dict(list(z[1]['b'].items())[:1]); self.assertIn('two photos', self.run_(z)['wrong'])


if __name__ == '__main__': unittest.main()
