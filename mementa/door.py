"""A door for one phone or tablet in the same home network. It is shut until a person opens it on the page, and shuts itself when that page is closed.

The address holds a secret that is made new each time. The first device that comes in keeps the door; for every other one it is shut.
Through it goes only what it was opened for: adding pictures, or talking about a run of pictures that the person chose. Never the archive.
It is plain http, as home networks have no certificates: somebody else in the same network could listen. The page says so."""
import ipaddress, os, re, secrets, socket, threading, time
from . import qr, serve
from .store import Stop

QUIET = 25      # seconds without a sign from the page on the computer
MAY = {'add': ('hello', 'add', 'added'), 'tell': ('hello', 'tell', 'rec_begin', 'rec_mark', 'rec_more', 'rec_end')}


def my_address():
    """the address of this computer at home. No packet is sent for this."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        ip = s.getsockname()[0]
    except OSError:
        ip = '127.0.0.1'
    finally:
        s.close()
    a = ipaddress.ip_address(ip)
    if a.is_loopback:
        raise Stop('This computer is in no network just now.')
    if not a.is_private:
        raise Stop('This computer is not in a home network just now. The door stays shut.')
    return ip


class Door:
    def __init__(self, work, what, run, ip=None, acc=None):
        from .live import Asks, PAGES, WEB
        self.work, self.what, self.run, self.ip = work, what, run, ip or my_address()
        self.acc = acc      # who opened it: the pictures that come through it are theirs
        self.secret, self.guest, self.last, self.count = secrets.token_urlsafe(12), None, time.time(), 0
        self.lock, d = work.lock, self
        self.files = {x[k] for x in run for k in ('s', 'm', 'l') if k in x}

        class H(Asks, serve.handler(work.a + '/site', work.a)):
            def inside(self):
                """the rest of the path, when the secret is right"""
                m = re.fullmatch(r'/([\w-]+)/([\w./-]*)', self.path.partition('?')[0])
                ok = self.headers.get('Host') == f'{d.ip}:{d.port}' and m and secrets.compare_digest(m[1].encode(errors='replace'), d.secret.encode())
                return m[2] if ok else None

            def known(self):
                c = re.search(r'(?:^|; )door=([\w-]+)', self.headers.get('Cookie') or '')
                return bool(d.guest and c and secrets.compare_digest(c[1].encode(errors='replace'), d.guest.encode()))

            def do_GET(self):
                if serve.strange(self.headers):
                    return self.no(403)
                p = self.inside()
                if p == '':
                    with open(PAGES + '/live.html', encoding='utf-8') as f:
                        b = f.read().replace('{KEY}', '').replace('{DOOR}', d.what).replace('../fonts', 'fonts').encode()
                    self.send_response(200)
                    for k, v in (('Content-Type', 'text/html; charset=utf-8'), ('Content-Length', str(len(b))), ('Cache-Control', 'no-store'), ('Referrer-Policy', 'no-referrer'), ('Content-Security-Policy', serve.RULES)):
                        self.send_header(k, v)
                    self.end_headers()
                    return self.wfile.write(b) if self.command != 'HEAD' else None
                if p == 'live.css':
                    with open(PAGES + '/live.css', encoding='utf-8') as f:
                        b = f.read().replace('../fonts', 'fonts').encode()
                    self.send_response(200)
                    for k, v in (('Content-Type', 'text/css; charset=utf-8'), ('Content-Length', str(len(b))), ('Cache-Control', 'no-store')):
                        self.send_header(k, v)
                    self.end_headers()
                    return self.wfile.write(b) if self.command != 'HEAD' else None
                if p == 'live.js':
                    return self.file(f'{PAGES}/{p}')
                if p == 'fonts/schibsted.woff2':
                    return self.file(f'{WEB}/{p}')
                if p and p.startswith('m/') and p[2:] in d.files and self.known():
                    return self.file(os.path.realpath(f'{work.a}/site/{p}'))
                self.no(404)

            def do_POST(self):
                p = self.inside()
                if p is None or p not in MAY[d.what] or self.headers.get('X-Mementa') != 'door':
                    self.close_connection = True
                    return self.no(404)
                if p == 'hello':
                    self.rfile.read(min(int(self.headers.get('Content-Length') or 0), 1000))
                    with d.lock:
                        if self.known():
                            return self.words_out(200, dict(what=d.what))
                        if d.guest:
                            return self.words_out(403, dict(error='This code was used by another device already. Make a new one on the computer.'))
                        d.guest = secrets.token_urlsafe(16)
                    return self.words_out(200, dict(what=d.what), [('Set-Cookie', f'door={d.guest}; HttpOnly; SameSite=Strict; Path=/{d.secret}/')])
                if not self.known():
                    self.close_connection = True
                    return self.no(403)
                if p in ('add', 'rec_end'):
                    d.count += 1
                self.ask(d, p, MAY[d.what], d.acc)
        self.server = serve.Server((self.ip, 0), H)
        self.port = self.server.server_port
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        threading.Thread(target=self._watch, daemon=True).start()

    # the few things that go through, each only for what the door was opened for
    a = property(lambda self: self.work.a)
    added = property(lambda self: self.work.added)
    sent = property(lambda self: self.work.sent)
    rec_begin = property(lambda self: lambda o: self.work.rec_begin(dict(o, what='told', person=None)))
    rec_more = property(lambda self: self.work.rec_more)
    rec_end = property(lambda self: lambda o: dict(ok=bool(self.work.rec_end(o))))

    def tell(self, o):
        return dict(pictures=self.run)

    def rec_mark(self, o):
        if o.get('photo') not in {x['id'] for x in self.run}:
            raise Stop('This picture is not in the run.')
        return self.work.rec_mark(dict(o, q=None))

    def says(self):
        url = f'http://{self.ip}:{self.port}/{self.secret}/'
        n, path = qr.svg_path(url)
        return dict(open=True, url=url, size=n, code=path, what=self.what, pictures=len(self.run), used=bool(self.guest), count=self.count)

    def alive(self):
        self.last = time.time()
        return dict(open=self.server is not None, used=bool(self.guest), count=self.count)

    def _watch(self):
        while self.server and time.time() - self.last < QUIET:
            time.sleep(1)
        self.close()

    def close(self):
        s, self.server = self.server, None
        if s:
            s.shutdown()
            s.server_close()
