#!/usr/bin/env python3
"""Serve this preview on loopback and run only the catalogued GET requests in requests.json."""
import argparse
from request_rules import Invalid,render,prepare_plan
import ipaddress
import json
import math
import pathlib
import re
import socket
import subprocess
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

ROOT = pathlib.Path(__file__).resolve().parent
FILES = {
    '/': ('index.html', 'text/html'),
    '/index.html': ('index.html', 'text/html'),
    '/preview.js': ('preview.js', 'text/javascript'),
    '/preview.css': ('preview.css', 'text/css'),
}
LIMIT = 1_500_000
MAX_INPUT = 4096
MAX_ACTIVE = 4
COOLDOWN = 1.0
LOCK = threading.Lock()
ACTIVE = set()
NEXT = {}


class Problem(Exception):
    def __init__(self, status, message, http=None, retry=None):
        super().__init__(message)
        self.status, self.http, self.retry = status, http, retry


def choose_plan(routes, body):
    if not isinstance(body, dict) or set(body) not in ({'id', 'choice'}, {'id', 'choice', 'params'}):
        raise Problem(400, 'Select a listed example.')
    sid, choice = body['id'], body['choice']
    if not isinstance(sid, str) or type(choice) is not int:
        raise Problem(400, 'Select a listed example.')
    items = routes.get(sid)
    if not isinstance(items, list) or not 0 <= choice < len(items):
        raise Problem(404, 'This example is not available for a live request.')
    plan=items[choice]
    if isinstance(plan,str):plan={'url':plan}
    try:
        u=render(plan,body.get('params',{}))
    except Invalid as err:
        raise Problem(400,str(err))
    check_url(u)
    return u,plan


def choose(routes, body):
    return choose_plan(routes,body)[0]


def check_url(url):
    try:
        p = urlsplit(url)
        host = p.hostname
        if (not host or not host.isascii() or p.scheme != 'https' or p.port not in (None, 443)
                or p.username is not None or p.password is not None or p.fragment
                or not re.fullmatch(r'[a-z0-9-]+(?:\.[a-z0-9-]+)+', host)
                or host.endswith(('.local', '.internal', '.localhost', '.lan', '.home.arpa'))
                or re.search(r'[\x00-\x20\x7f\\{}]', url)
                or any(k not in ('possession_code','possession_holding_code') and re.search(r'(?i)(?:key|token|secret|password|signature|auth|credential|session)', k)
                       for k, _ in parse_qsl(p.query, keep_blank_values=True))):
            raise ValueError
        return host
    except (TypeError, ValueError, AttributeError):
        raise Problem(500, 'This example is not a public HTTPS request.')


def resolve(host):
    addresses = []
    try:
        for row in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM):
            ip = ipaddress.ip_address(row[4][0])
            if (not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_loopback
                    or ip.is_link_local or ip.is_private
                    or (ip.version == 6 and (ip.sixtofour or ip.teredo or ip.ipv4_mapped
                        or ip not in ipaddress.ip_network('2000::/3')))):
                raise Problem(502, 'The provider did not resolve to a public address.')
            addresses.append(ip)
    except (OSError, ValueError):
        raise Problem(502, 'The provider address could not be resolved.')
    if not addresses:
        raise Problem(502, 'The provider address could not be resolved.')
    ip = min(addresses, key=lambda x: x.version)
    return str(ip) if ip.version == 4 else '[%s]' % ip


@contextmanager
def slot(host):
    with LOCK:
        if host in ACTIVE or len(ACTIVE) >= MAX_ACTIVE:
            raise Problem(503, 'A request is already running. Try again shortly.', retry=2)
        wait = math.ceil(NEXT.get(host, 0) - time.monotonic())
        if wait > 0:
            raise Problem(429, 'Please wait %d second%s before trying this provider again.' %
                          (wait, '' if wait == 1 else 's'), retry=wait)
        ACTIVE.add(host)
    pause = COOLDOWN
    try:
        yield
    except Problem as e:
        if e.http == 429:
            pause = 60
        raise
    finally:
        with LOCK:
            ACTIVE.discard(host)
            NEXT[host] = time.monotonic() + pause


def curl(url, host, address, headers=None):
    cmd = ['/usr/bin/curl', '--disable', '--silent', '--globoff', '--noproxy', '*',
           '--proto', '=https', '--max-redirs', '0', '--connect-timeout', '5',
           '--max-time', '45' if host=='modis.ornl.gov' else '12', '--max-filesize', str(LIMIT),
           '--resolve', '%s:443:%s' % (host, address),
           *[value for k,v in (headers or {'Accept':'application/json'}).items() for value in ('--header', k+': '+v)],
           '--write-out', '\n%{http_code}\t%{content_type}', '--url', url]
    try:
        with subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, env={'LC_ALL': 'C'}) as proc:
            try:
                # Older curl versions may ignore --max-filesize on chunked responses.
                output = proc.stdout.read(LIMIT + 1025)
                if len(output) > LIMIT + 1024:
                    raise Problem(502, 'The response exceeds the 1.5 MB preview limit.')
                code = proc.wait(timeout=1)
            finally:
                if proc.poll() is None:
                    proc.kill()
    except subprocess.TimeoutExpired:
        raise Problem(504, 'The provider took too long to respond.')
    except OSError:
        raise Problem(502, 'The local request tool is unavailable.')
    return code, output


def invalid_number(_):
    raise ValueError


def decode(code, body, fmt='json'):
    data, _, trailer = body.rpartition(b'\n')
    raw_status, _, mime = trailer.partition(b'\t')
    http = int(raw_status) if re.fullmatch(rb'[1-5][0-9]{2}', raw_status) else None
    if http == 429:
        raise Problem(429, 'The provider is rate limiting requests. Try again in one minute.', 429, 60)
    if code == 28:
        raise Problem(504, 'The provider took too long to respond.', http)
    if code == 63 or len(data) > LIMIT:
        raise Problem(502, 'The response exceeds the 1.5 MB preview limit.', http)
    if code or not http:
        raise Problem(502, 'Could not connect securely to the provider.', http)
    if not 200 <= http < 300:
        raise Problem(502, 'The provider returned HTTP %d.' % http, http)
    mime = mime.split(b';', 1)[0].strip().lower()
    if fmt in ('xml','csv','text'):
        if mime in (b'text/html',b'application/xhtml+xml') or b'\x00' in data:
            raise Problem(502,'The provider returned a web page or binary content.',http)
        try:
            source=data.decode('utf-8-sig')
        except UnicodeError:
            raise Problem(502,'The provider returned a non-UTF-8 response.',http)
        if re.search(r'(?i)<(?:!doctype\s+html|html[ >]|script[ >])',source[:600]):
            raise Problem(502,'The provider returned a web page instead of data.',http)
        if fmt=='xml' and not source.lstrip().startswith('<'):
            raise Problem(502,'The provider did not return XML.',http)
        if fmt=='csv' and (source.lstrip().startswith(('<','{','[')) or 'json' in str(mime)):
            raise Problem(502,'The provider did not return CSV.',http)
        return http,source
    if mime not in (b'application/json', b'text/json') and not mime.endswith(b'+json'):
        raise Problem(502, 'The provider did not return JSON.', http)
    try:
        value = json.loads(data, parse_constant=invalid_number)
        json.dumps(value, allow_nan=False)
    except (ValueError, RecursionError, OverflowError):
        raise Problem(502, 'The provider returned invalid JSON.', http)
    return http, value


def preview(url, plan=None):
    plan=plan or {}
    host = check_url(url)
    fmt=plan.get('format','json')
    headers=dict(plan.get('headers') or {})
    if fmt!='json' and 'Accept' not in headers:
        headers['Accept']={'xml':'application/xml, text/xml, */*','csv':'text/csv, */*','text':'text/plain, */*'}[fmt]
    with slot(host):
        req=(url,host,resolve(host))
        results=curl(*req,headers) if headers else curl(*req)
        http, data = decode(*results,fmt)
        return {'http': http, 'data': data, 'url': url}


def render_page(template):
    """Read the packed Rust app from the existing standalone build without duplicating it on disk."""
    if b'@@PACK@@' not in template:
        return template
    for source in [ROOT / 'Common-Indices-MVP.html', ROOT.parent / 'Common-Indices-MVP.html',
                   ROOT.parent / 'app' / 'build' / 'site.pack']:
        if not source.is_file():
            continue
        contents = source.read_bytes()
        if source.suffix == '.html':
            contents = contents.partition(b'<script id="packed" type="application/json">')[2].partition(b'</script>')[0]
        if contents and b'"engine":' in contents and b'</script' not in contents.lower():
            return template.replace(b'@@PACK@@', contents, 1)
    raise FileNotFoundError('Keep Common-Indices-MVP.html in the same folder as serve.py.')


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def send_bytes(self, status, body, mime, retry=None):
        self.send_response(status)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Referrer-Policy', 'no-referrer')
        if retry:
            self.send_header('Retry-After', str(retry))
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def send_json(self, status, obj, retry=None):
        self.send_bytes(status, json.dumps(obj, allow_nan=False).encode(), 'application/json', retry)

    def allowed(self, post=False):
        hosts = self.headers.get_all('Host', [])
        port = self.server.server_port
        if len(hosts) != 1 or hosts[0] not in ('localhost:%d' % port, '127.0.0.1:%d' % port):
            return False
        return not post or (self.headers.get_all('Origin', []) == ['http://' + hosts[0]]
                            and self.headers.get('Sec-Fetch-Site', 'same-origin') == 'same-origin')

    def do_GET(self):
        if not self.allowed():
            return self.send_bytes(403, b'Forbidden', 'text/plain')
        name, mime = FILES.get(self.path.partition('?')[0], (None, None))
        if name:
            try:
                path = ROOT / name
                if not path.is_symlink():
                    raw = path.read_bytes()
                    return self.send_bytes(200, render_page(raw) if name=='index.html' else raw, mime)
            except FileNotFoundError:
                pass
        self.send_bytes(404, b'Not found', 'text/plain')

    do_HEAD = do_GET

    def do_POST(self):
        try:
            if not self.allowed(True):
                raise Problem(403, 'Open this preview on the local server to try requests.')
            if self.path != '/api/try':
                raise Problem(404, 'Unknown request.')
            if self.headers.get_content_type() != 'application/json':
                raise Problem(415, 'Send a JSON selection.')
            sizes = self.headers.get_all('Content-Length', [])
            if ('Transfer-Encoding' in self.headers or len(sizes) != 1 or
                    not re.fullmatch(r'[0-9]{1,7}', sizes[0])):
                raise Problem(400, 'A valid request length is required.')
            if int(sizes[0]) > MAX_INPUT:
                raise Problem(413, 'The selection is too large.')
            try:
                selection = json.loads(self.rfile.read(int(sizes[0])))
            except (ValueError, RecursionError, OSError):
                raise Problem(400, 'Send a valid JSON selection.')
            url,plan = choose_plan(self.server.routes, selection)
            self.send_json(200, preview(url,plan))
        except Problem as e:
            self.send_json(e.status, {'error': str(e), 'http': e.http}, e.retry)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8766)
    opts = parser.parse_args()
    routes = json.loads((ROOT / 'requests.json').read_text(encoding='utf-8'))
    for sid,items in routes.items():
        for plan in items:
            check_url(plan['url'])
            if prepare_plan(plan)!=plan:raise ValueError('Invalid request metadata for '+sid)
    with ThreadingHTTPServer(('127.0.0.1', opts.port), Handler) as server:
        server.routes = routes
        print('http://localhost:%d/' % server.server_port, flush=True)
        server.serve_forever()
