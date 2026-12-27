"""The pages on this computer only: http://127.0.0.1. Nobody else in the house or outside can open them."""
import http.server, mimetypes, os, re, urllib.parse

mimetypes.add_type('video/mp4', '.m4v')
mimetypes.add_type('audio/mp4', '.m4a')
mimetypes.add_type('font/woff2', '.woff2')


def handler(site, inside):
    site, inside = os.path.realpath(site), os.path.realpath(inside)

    class H(http.server.BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self, *a):
            pass

        def no(self, code):
            self.send_response(code)
            self.send_header('Content-Length', '0')
            self.end_headers()

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            if self.headers.get('Host', '').split(':')[0] not in ('127.0.0.1', 'localhost'):
                return self.no(403)      # a page on the internet that pretends to be this computer
            p = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path).lstrip('/') or 'index.html'
            if '\0' in p or '..' in p.split('/') or p.startswith('.'):
                return self.no(404)
            f = os.path.realpath(os.path.join(site, p))
            if os.path.commonpath([f, inside]) != inside or not os.path.isfile(f):
                return self.no(404)
            size = os.path.getsize(f)
            a, b, code = 0, size - 1, 200
            m = re.fullmatch(r'bytes=(\d*)-(\d*)', self.headers.get('Range', ''))
            if m and (m[1] or m[2]):      # a film asks for a part, to jump
                a, b = (int(m[1]), min(int(m[2] or b), b)) if m[1] else (max(0, size - int(m[2])), b)
                if a > b:
                    return self.no(416)
                code = 206
            self.send_response(code)
            self.send_header('Content-Type', mimetypes.guess_type(p)[0] or 'application/octet-stream')
            self.send_header('Content-Length', str(b - a + 1))
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'self'; frame-ancestors 'self'")
            self.send_header('Referrer-Policy', 'no-referrer')
            if code == 206:
                self.send_header('Content-Range', f'bytes {a}-{b}/{size}')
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


def run(site, inside, port, say=print):
    for p in range(port, port + 20):
        try:
            s = http.server.ThreadingHTTPServer(('127.0.0.1', p), handler(site, inside))
        except OSError:
            continue
        say(f'Open http://127.0.0.1:{p}/   (this computer only; Ctrl-C ends it)', flush=True)
        try:
            s.serve_forever()
        except KeyboardInterrupt:
            pass
        return
    say('No free door between %d and %d. Say another one with --port.' % (port, port + 19))
