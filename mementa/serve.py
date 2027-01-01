"""The pages on this computer only: http://127.0.0.1. Nobody else in the house or outside can open them. (For a phone there is a door of its own: door.py)"""
import http.server, mimetypes, os, re, sys, urllib.parse

mimetypes.add_type('video/mp4', '.m4v')
mimetypes.add_type('audio/mp4', '.m4a')
mimetypes.add_type('audio/webm', '.weba')
mimetypes.add_type('font/woff2', '.woff2')


RULES = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; object-src 'self'; frame-ancestors 'self'"


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, address):      # a browser that goes away is no error
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            super().handle_error(request, address)


def own(host):
    """is this the name of this computer, and nothing else?"""
    return bool(re.fullmatch(r'(127\.0\.0\.1|localhost)(:[0-9]{1,5})?', host or ''))


def not_ours(headers, file=False):
    """-> why nothing may be saved for this request, or None. A browser says itself where a request comes from, and a page elsewhere cannot change that.
    file: the body is a file or a piece of sound, else it is JSON"""
    one = lambda k: (headers.get_all(k) or [''])[0] if len(headers.get_all(k) or []) < 2 else None
    if one('Origin') != 'http://' + (headers.get('Host') or '') or one('Sec-Fetch-Site') not in ('', 'same-origin'):
        return 'This can be saved only from the pages of Mementa.'
    return None if file or one('Content-Type') == 'application/json' else 'The page sent something that Mementa does not understand.'


def strange(headers):
    """does a page from elsewhere ask for this? A browser says so itself. Only opening a page is allowed then: a link to it works, and its files go to nobody else.
    Who sends no word of it is no newer browser; the header in end_headers keeps the answer from a page elsewhere"""
    site = headers.get_all('Sec-Fetch-Site') or ['none']
    return site not in (['same-origin'], ['none']) and not (len(site) == 1 and headers.get('Sec-Fetch-Mode') == 'navigate' and headers.get('Sec-Fetch-Dest') == 'document')


def handler(site, inside):
    site, inside = os.path.realpath(site), os.path.realpath(inside)

    class H(http.server.BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self, *a):
            pass

        def end_headers(self):
            self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
            super().end_headers()

        def no(self, code):
            self.send_response(code)
            self.send_header('Content-Length', '0')
            self.end_headers()

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            if not own(self.headers.get('Host')) or strange(self.headers):
                return self.no(403)      # a page on the internet that pretends to be this computer
            p = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path).lstrip('/') or 'index.html'
            if '\0' in p or '..' in p.split('/') or p.startswith('.'):
                return self.no(404)
            f = os.path.realpath(os.path.join(site, p))
            if os.path.commonpath([f, inside]) != inside or not os.path.isfile(f):
                return self.no(404)
            self.file(f)

        def file(self, f, more=()):
            size = os.path.getsize(f)
            a, b, code = 0, size - 1, 200
            m = re.fullmatch(r'bytes=(\d*)-(\d*)', self.headers.get('Range', ''))
            if m and (m[1] or m[2]):      # a film asks for a part, to jump
                a, b = (int(m[1]), min(int(m[2] or b), b)) if m[1] else (max(0, size - int(m[2])), b)
                if a > b:
                    return self.no(416)
                code = 206
            self.send_response(code)
            self.send_header('Content-Type', mimetypes.guess_type(f)[0] or 'application/octet-stream')
            self.send_header('Content-Length', str(b - a + 1))
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Security-Policy', RULES)
            self.send_header('Referrer-Policy', 'no-referrer')
            if code == 206:
                self.send_header('Content-Range', f'bytes {a}-{b}/{size}')
            for k, v in more:
                self.send_header(k, v)
            self.end_headers()
            if self.command == 'HEAD':
                return
            try:
                with open(f, 'rb') as h:
                    h.seek(a)
                    left = b - a + 1
                    while left and (c := h.read(min(1 << 18, left))):
                        self.wfile.write(c)
                        left -= len(c)
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True
    return H


def run(make, port, say=print, begun=None):
    """make: the handler for the pages. The first free number from port on."""
    for p in range(port, port + 20):
        try:
            s = Server(('127.0.0.1', p), make)
        except OSError:
            continue
        say(f'Open http://127.0.0.1:{p}/   (this computer only; Ctrl-C ends it)', flush=True)
        if begun:
            begun()
        try:
            s.serve_forever()
        except KeyboardInterrupt:
            pass
        return
    say('No free door between %d and %d. Say another one with --port.' % (port, port + 19))
