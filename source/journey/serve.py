#!/usr/bin/env python3
"""Serve this preview on loopback and run only the catalogued GET requests in requests.json."""
import argparse
import html
import unicodedata
from request_rules import Invalid,render,prepare_plan
import ipaddress
import json
import math
import pathlib
import re
import socket
import subprocess
import base64
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, quote, unquote, urlsplit

ROOT = pathlib.Path(__file__).resolve().parent
FILES = {
    '/': ('index.html', 'text/html'),
    '/index.html': ('index.html', 'text/html'),
    '/datasets.js': ('datasets.js', 'text/javascript'),
    '/preview.js': ('preview.js', 'text/javascript'),
    '/illustrations/monet-16568.jpg': ('source/journey/artwork_samples/monet-16568.jpg', 'image/jpeg'),
    '/illustrations/monet-16571.jpg': ('source/journey/artwork_samples/monet-16571.jpg', 'image/jpeg'),
    '/preview.css': ('preview.css', 'text/css'),
    '/artwork.css': ('artwork.css', 'text/css'),
    '/fonts/inter.woff2': ('fonts/inter.woff2', 'font/woff2'),
    '/fonts/space-grotesk.woff2': ('fonts/space-grotesk.woff2', 'font/woff2'),
    '/fonts/jetbrains-mono.woff2': ('fonts/jetbrains-mono.woff2', 'font/woff2'),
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
                or any(k not in ('possession_code','possession_holding_code')
                       and not (host == 'opintopolku.fi' and p.path == '/konfo-backend/external/search/koulutukset' and k == 'keyword')
                       and re.search(r'(?i)(?:key|token|secret|password|signature|auth|credential|session)', k)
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


def curl(url, host, address, headers=None, body=None):
    cmd = ['/usr/bin/curl', '--disable', '--silent', '--globoff', '--noproxy', '*',
           '--proto', '=https', '--max-redirs', '0', '--connect-timeout', '5',
           '--max-time', '45' if host=='modis.ornl.gov' else '12', '--max-filesize', str(LIMIT),
           '--resolve', '%s:443:%s' % (host, address),
           *[value for k,v in (headers or {'Accept':'application/json'}).items() for value in ('--header', k+': '+v)],
           *(['--data-raw',body] if body is not None else []),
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


def decode(code, body, fmt='json', accept_mislabelled=False):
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
    if fmt=='svg':
        # The provider can return a valid SVG error card with status 200.
        # Keep the document in image context. Never pass remote markup into the page.
        import xml.etree.ElementTree as ET
        if mime!=b'image/svg+xml' or len(data)>200000 or b'<!' in data.replace(b'<!--',b''):
            raise Problem(502,'Expected an SVG card from the provider.',http)
        try:
            root=ET.fromstring(data.decode('utf-8-sig'))
        except (UnicodeError,ValueError,ET.ParseError):
            raise Problem(502,'The provider returned an unreadable card.',http)
        markers=set()
        if root.tag!='{http://www.w3.org/2000/svg}svg':
            raise Problem(502,'The provider did not return an SVG card.',http)
        for node in root.iter():
            tag=node.tag.split('}')[-1].lower()
            if tag in ('script','foreignobject','iframe','image','a','object','embed') or any(
                k.split('}')[-1].lower().startswith('on') or
                (k.split('}')[-1].lower()=='href' and not v.startswith('#')) for k,v in node.attrib.items()):
                raise Problem(502,'The provider returned unsupported image content.',http)
            markers.add(node.get('data-testid'))
        if 'message' in markers or 'main-card-body' not in markers:
            raise Problem(502,'The service could not build this card. Check the public account or repository and try again later.',http)
        return http,'data:image/svg+xml;base64,'+base64.b64encode(data).decode('ascii')
    if fmt=='image':
        signatures={b'image/jpeg':bytes.fromhex('ffd8ff'),b'image/png':bytes.fromhex('89504e470d0a1a0a')}
        # Some providers declare JPEG while returning a PNG. Require both a raster
        # media type and recognized bytes, then present the actual format.
        declared=mime
        mime=next((kind for kind,sig in signatures.items() if data.startswith(sig)),None)
        if declared not in signatures or mime is None:
            raise Problem(502,'Expected a JPEG or PNG image.',http)
        return http,'data:'+mime.decode('ascii')+';base64,'+base64.b64encode(data).decode('ascii')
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
    if not accept_mislabelled and mime not in (b'application/json', b'text/json') and not mime.endswith(b'+json'):
        raise Problem(502, 'The provider did not return JSON.', http)
    try:
        value = json.loads(data, parse_constant=invalid_number)
        json.dumps(value, allow_nan=False)
    except (ValueError, RecursionError, OverflowError):
        raise Problem(502, 'The provider returned invalid JSON.', http)
    return http, value


def preview(url, plan=None, *, preserve_json=False):
    plan=plan or {}
    host = check_url(url)
    fmt=plan.get('format','json')
    headers=dict(plan.get('headers') or {})
    if fmt!='json' and 'Accept' not in headers:
        headers['Accept']={'svg':'image/svg+xml','image':'image/png, image/jpeg','xml':'application/xml, text/xml, */*','csv':'text/csv, */*','text':'text/plain, */*'}[fmt]
    with slot(host):
        req=(url,host,resolve(host))
        if plan.get('method')=='POST':
            from post_reads import reviewed_post
            if not reviewed_post(plan) or url!=plan['url']:raise Problem(400,'Choose a public query preset.')
            results=curl(*req,headers,plan['body'])
        else:results=curl(*req,headers) if headers else curl(*req)
        # These three documented services return JSON objects under text MIME types.
        # Keep the strict JSON parser and never pass HTML through to the client.
        http, data = decode(*results,fmt,accept_mislabelled=host in (
            'search.worldbank.org','automationexercise.com','estadisticas.bcrp.gob.pe'))
        if preserve_json and fmt == 'json':
            # decode() validated the payload above. Keep the exact numeric tokens
            # and spacing for the editor, without serializing the response twice.
            source = results[1].rpartition(b'\n')[0]
            try:
                raw = source.decode(json.detect_encoding(source))
            except UnicodeError:
                raise Problem(502, 'The provider returned unreadable JSON.', http)
            return {'http': http, 'rawJSON': raw, 'url': url}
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


# Public, read-only subset. Paths select IDs in the built JSON, never
# arbitrary local files. These routes neither call providers nor run previews.
_NOISE = set(('a an and api apis are at by can could data dataset datasets do does find for from get '
              'give how i in is it list me my of on our please public search show the this to use '
              'using want with you your').split())
_ALIASES = {'पानी':'water','जल':'water','pani':'water','भूजल':'groundwater','भारत':'india',
            'indian':'india','bharat':'india','मौसम':'weather','mausam':'weather','meteo':'weather',
            'वर्षा':'rainfall','बारिश':'rainfall','मूल्य':'price','भाव':'price','मंडी':'mandi',
            'जनसंख्या':'population','प्रदूषण':'pollution'}


def _terms(text):
    words = re.findall(r'[^\W_]+', unicodedata.normalize('NFC', text.casefold()))
    # Keep Devanagari vowel signs with their base characters.
    if any('\u0900'<=c<='\u097f' for c in text):
        words = re.findall(r'[a-z0-9\u0900-\u097f]+', text.casefold())
    tokens = set()
    for w in words:
        if w in _NOISE:
            continue
        if len(w)>3 and w.endswith('s') and not w.endswith(('ss','us','is','ies','ics','news')):
            w = w[:-1]
        tokens.add(_ALIASES.get(w,w))
    return tokens


def _one_edit(a,b):
    if abs(len(a)-len(b))>1 or min(len(a),len(b))<5 or not re.fullmatch('[a-z]+',a+b):
        return False
    if len(a)>len(b):
        a,b=b,a
    n=next((i for i,v in enumerate(a) if v!=b[i]),len(a))
    if len(a)<len(b):
        return a[n:]==b[n+1:]
    return a[n+1:]==b[n+1:] or (a[n:n+2]==b[n:n+2][::-1] and a[n+2:]==b[n+2:])


def match_guide(item, query):
    if not query:
        return 1,'all reviewed guides',None
    if query.casefold()==item['stableId'].casefold():
        return 10,'exact ID',None
    titles=[item['title'], item['evidence'].get('catalogTitle') or '']
    if query.casefold() in (t.casefold() for t in titles):
        return 9,'exact title',None
    words=_terms(query)
    if not words:
        return None
    best=None
    # One task has to account for the whole request. No fragment of a
    # different task can satisfy a missing field, format or access condition.
    for task in item['tasks']:
        for name in [task['name'], *task.get('aliases',[])]:
            target=_terms(name)
            if len(words)>len(target) or 3*len(words)<2*len(target):
                continue
            missing=words-target
            if missing and (len(missing)>1 or not any(_one_edit(next(iter(missing)),w) for w in target-words)):
                continue
            score=(8 if len(words)==len(target) else 6)-len(missing)
            if not best or score>best[0]:
                best=(score,'matched task',task)
    if best:
        return best
    if any(words<=_terms(title) for title in titles):
        return 4,'title terms',None
    fields=[*titles,item['provider'],item['outcome'],item.get('coverage') or '']
    if words<=_terms(' '.join(map(str,fields))):
        return 3,'provider, coverage or outcome terms',None
    return None


def pilot_search(catalog, query):
    """Return compact hits with evidence. Unknown queries stay unanswered."""
    try:
        pairs=parse_qsl(query, keep_blank_values=True, strict_parsing=True, max_num_fields=4, errors='strict') if query else []
        args=dict(pairs)
        q=args.get('q','').strip()
        kind=args.get('kind')
        size,start=int(args.get('limit','12')),int(args.get('offset','0'))
        if (len(args)!=len(pairs) or set(args)-{'q','kind','limit','offset'} or
            len(q)>256 or kind not in (None,'api','dataset') or not 1<=size<=50 or not 0<=start<=100000):
            raise ValueError
    except ValueError:
        raise Problem(400,'Use q up to 256 characters, kind api or dataset, limit 1–50 and a nonnegative offset.')
    hits=[]
    for sid,item in catalog['items'].items():
        if kind and item['kind']!=kind:
            continue
        match=match_guide(item,q)
        if match is None:
            continue
        rank,reason,task=match
        short={k:item[k] for k in ('stableId','kind','title','provider','outcome','caveat',
                                   'canonicalUrl','metadataUrl','interactiveUrl')}
        short.update(access=item['access']['label'],reason=reason,task=None)
        if task:
            short['interactiveUrl']=task['interactiveUrl']
            short['task']={k:task[k] for k in ('key','name','operationId','preset','params','sampleRef') if k in task}
            op=next((o for o in item['operations'] if task['operationId']==o['operationId']),None)
            if op:
                short['task'].update(method=op['method'], mediaType=op['output']['mediaType'],
                                     preview=op['preview'])
        hits.append((-rank,sid,short))
    hits.sort(key=lambda h:h[:2])
    return dict(schemaVersion=catalog['schemaVersion'], scope=catalog['scope'], catalogSize=len(catalog['items']),
                search='/api/v1/search?q={query}', policy='reviewed-tasks-v1', total=len(hits),offset=start,
                status='matched' if hits else 'no reviewed match',
                limit=size, items=[row for _,_,row in hits[start:start+size]])


# Tiny standalone stylesheet shared by both script-free routes. Avoid downloading
# the interactive catalog or its illustrations when someone only needs a record.
_GUIDE_STYLE = """
<style>
@font-face{font-family:Inter;src:url('/fonts/inter.woff2') format('woff2');font-weight:400 600;font-display:swap}
@font-face{font-family:'Space Grotesk';src:url('/fonts/space-grotesk.woff2') format('woff2');font-weight:300 700;font-display:swap}
@font-face{font-family:'JetBrains Mono';src:url('/fonts/jetbrains-mono.woff2') format('woff2');font-weight:400;font-display:swap}
:root{
  --ci-paper:#FFFFFF;--ci-mist:#F3F5F7;--ci-ink:#0B0D10;--ci-ink-2:#2C323B;--ci-mute:#48505B;--ci-hair:#D8DDE3;
  --ci-signal-get:#03543F;--ci-signal-patch:#78350F;--ci-signal-del:#8E1B12;--ci-tap-min:44px;
  font:16px/1.62 Inter,system-ui,sans-serif;background:var(--ci-paper);color:var(--ci-ink-2)
}
*{box-sizing:border-box}
body{margin:0;padding-bottom:4rem;overflow-wrap:anywhere}
header,main,footer{width:min(90%,1200px);margin-inline:auto}
main{margin-block:20px 40px}
main>*{max-width:50rem}
main>article,main>.tools{max-width:100%}
main p{max-width:72ch}
.skip{position:absolute;left:-400px;padding:12px;background:white;z-index:1}.skip:focus{left:12px}
header,.meta,.tools,footer{display:flex;flex-wrap:wrap;align-items:center;gap:.35rem 1rem}
header{min-height:92px;gap:8px 24px;border-bottom:1px solid var(--ci-hair);padding-block:18px;justify-content:space-between}
header nav{display:flex;align-items:center;flex-wrap:wrap;gap:8px 24px}
header nav a{min-width:44px;text-decoration:none}
a,button,summary{color:var(--ci-ink);min-height:var(--ci-tap-min);font-weight:500;cursor:pointer}
a{display:inline-flex;align-items:center;max-width:100%;text-underline-offset:.2em;text-decoration-thickness:1px}
a:focus-visible,button:focus-visible,input:focus-visible,summary:focus-visible,[tabindex="0"]:focus-visible{outline:2px solid var(--ci-ink);outline-offset:3px}
a:hover,summary:hover{background:var(--ci-mist);text-decoration:underline}
a:active,summary:active{background:var(--ci-hair)}
.brand,h1,h2,h3{color:var(--ci-ink);font:600 1.25rem/1.2 'Space Grotesk',system-ui,sans-serif;letter-spacing:-.028em;text-wrap:pretty}
.brand{gap:.45em;font:700 clamp(16px,1.5vw,22px) 'Space Grotesk',Inter,sans-serif;letter-spacing:-.035em;text-decoration:none}
.brand svg{flex:none;width:1.5em;height:auto;fill:currentColor}
:dir(rtl) .brand svg{transform:scaleX(-1)}
h1{font-size:clamp(30px,4vw,40px);margin:26px 0 18px;text-wrap:balance;line-height:1.12;max-width:38ch;font-weight:650}
h2{font-size:24px;margin:1.5rem 0 .5rem}
h3,article h2{font-size:1.375rem;margin:0}
p{margin:.35rem 0 .8rem}
small,.meta,.tools,footer{font-size:.875rem;color:var(--ci-mute)}
.tools{margin:.55rem 0;font-variant-numeric:tabular-nums}
.tools span{margin-inline-end:auto}
.meta{gap:.45rem .85rem}
.meta b{padding:.1rem .45rem;font-weight:500}
.open{color:var(--ci-signal-get);background:#ECFDF5}
.key{color:var(--ci-signal-patch);background:#FFFBEB}
.retired{color:var(--ci-signal-del);background:#FEF2F2}
article,section,footer{border-top:1px solid var(--ci-hair);padding-block:1rem}
article{position:relative}
article h2 a{text-decoration:none}
article h2 a::after{content:"";position:absolute;inset:0}
article:hover,article:focus-within{background:var(--ci-mist)}
article:hover h2 a,article:focus-within h2 a{text-decoration:underline}
article p{margin:0 0 .55rem}
label{display:block;margin-block-end:.4rem}
.search{display:flex}
input,button,.primary{border-radius:0;border:1px solid var(--ci-ink);font:inherit;padding:.7rem 1rem}
input{min-width:0;flex:1;color:var(--ci-ink);background:var(--ci-paper)}
button,.primary{color:var(--ci-paper);background:var(--ci-ink);font-weight:500;text-decoration:none}
button:hover,.primary:hover{background:var(--ci-ink-2);color:var(--ci-paper)}
button:active,.primary:active{background:var(--ci-mute)}
button:disabled{background:var(--ci-mist);color:var(--ci-mute);border-color:var(--ci-hair);cursor:default}
figure{margin:1.25rem 0;border:1px solid var(--ci-hair);padding:clamp(.75rem,3vw,1.25rem);scroll-margin-block-start:1rem}
figcaption{font-weight:600;color:var(--ci-ink)}
figure strong{font-size:1.5rem}
pre,.table{overflow:auto;max-height:24rem;background:var(--ci-mist);margin:.65rem 0}
pre{padding:1rem;font:400 .875rem/1.6 'JetBrains Mono',ui-monospace,monospace;color:var(--ci-ink);font-variant-numeric:tabular-nums}
table{width:100%;border-collapse:collapse;font-size:.9rem;font-variant-numeric:tabular-nums}
th,td{text-align:start;vertical-align:top;padding:.55rem .7rem;overflow-wrap:normal;border-bottom:1px solid var(--ci-hair)}
summary{padding:.6rem 0}
footer{margin-top:1.25rem}
@media(max-width:840px){
 header,main,footer{width:calc(100% - 40px)}
 header{padding-block:12px;min-height:80px}
}
@media(max-width:650px){
 main{margin-block:16px 40px}
 header,header nav{gap:0 14px}header nav{font-size:14px}
}
@media(max-width:540px){header,main,footer{width:calc(100% - 32px)}}
@media(prefers-reduced-motion:no-preference){
  a,button,summary,article{transition:background-color 120ms cubic-bezier(.2,0,0,1)}
  @keyframes resolve{from{opacity:.55;transform:translateY(3px)}}
  main{animation:resolve 220ms cubic-bezier(.2,0,0,1)}
}
</style>"""

_GUIDE_BRAND = """<a class="brand" href="/" aria-label="Common Indices interactive search">
<svg aria-hidden="true" viewBox="0 0 34 36">
<rect x="0" y="5" width="21" height="5"/><rect x="7" y="15.5" width="20" height="5"/>
<rect x="13" y="26" width="21" height="5"/><rect x="16" y="2" width="2" height="32"/>
</svg>Common Indices</a>"""
_GUIDE_HEADER = f"""<a class="skip" href="#content">Skip to content</a>
<header>{_GUIDE_BRAND}<nav aria-label="Main"><a href="/items">Guides</a><a href="/">Search</a></nav></header>
<main id="content" tabindex="-1">"""


def guide_meta(item):
    """A keyless catalog does not establish access to the files behind it."""
    esc=html.escape
    label=item['access']['label']
    tone={'No API key required':'open', 'Free API key':'key', 'Keyless index':'key'}.get(label,'')
    if label=='Keyless index':
        label='No key for metadata'
    status='<b class="retired">Unmaintained</b>' if item.get('maintenance')=='unmaintained' else ''
    kind='Dataset' if item['kind']=='dataset' else 'API'
    return (f'<div class="meta"><span>{kind} · {esc(item["provider"])}</span>'
            f'<b class="{tone}">{esc(label)}</b>{status}</div>')


def sample_html(sample, anchor, excerpts=None):
    """Label example dates separately from capture dates. Keep all output inert."""
    if not sample:
        return ''
    def text(value):
        return html.escape(str(value)) if value is not None else 'Missing'
    caption=text(sample['caption'])
    source=sample.get('source','')
    evidence=[text(sample['observed'])]
    if sample.get('captured'):
        evidence.append('Saved '+text(sample['captured']))
    if source.startswith('https://'):
        evidence.append(f'<a href="{text(source)}" aria-label="Sample source · {caption}" rel="noreferrer">Sample source</a>')
    if sample['kind']=='number':
        value=text(sample['value'])
        if sample.get('unit'):
            value+=' '+text(sample['unit'])
        content=f'<p><strong>{value}</strong></p>'
    else:
        headings=''.join('<th scope="col">'+text(name)+'</th>' for name in sample['columns'])
        body=''.join('<tr>'+''.join('<td>'+text(v)+'</td>' for v in row)+'</tr>' for row in sample['rows'])
        content=(f'<div class="table" role="region" aria-labelledby="{anchor}-label" tabindex="0">'
                 f'<table aria-labelledby="{anchor}-label"><thead><tr>{headings}</tr></thead>'
                 f'<tbody>{body}</tbody></table></div>')
    excerpt=(excerpts or {}).get(sample.get('request'))
    if excerpt:
        original=text(json.dumps(excerpt['data'],indent=2,ensure_ascii=False))
        content=(f'<p id="{anchor}-format">Saved JSON excerpt · {text(excerpt["captured"])}</p>'
                 f'<pre role="region" aria-labelledby="{anchor}-label {anchor}-format" tabindex="0">{original}</pre>'
                 f'<details><summary aria-label="Show summary · {caption}">Show summary</summary>{content}</details>')
    return (f'<figure id="{anchor}"><figcaption id="{anchor}-label">{caption}</figcaption>'
            f'{content}<small>{" · ".join(evidence)}</small></figure>')


def pilot_html(item):
    """A script-free landing page with deterministic links to both richer views."""
    esc=html.escape
    title=esc(item['title'])
    origin=quote(item['canonicalUrl'],safe='')
    excerpts=item.get('responseExcerpts')
    example=sample_html(item.get('sample'),'guide-example',excerpts)
    tasks=''
    for index,task in enumerate(item['tasks']):
        sample=sample_html(task.get('sample'),f'task-{index}',excerpts)
        if index and example and not sample:
            sample='<small><a href="#guide-example">View the guide example</a></small>'
        name=esc(task['name'])
        tasks+=(f'<section><h3>{name}</h3><p>{esc(task["benefit"])}</p>'
                f'{sample}<p>{esc(task["next"])}</p><a href="{esc(task["interactiveUrl"])}&amp;from={origin}" '
                f'aria-label="Open this task · {name}">Open this task →</a></section>')
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="referrer" content="same-origin">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · Common Indices</title>
<link rel="canonical" href="{esc(item['canonicalUrl'])}">
<link rel="alternate" type="application/json" href="{esc(item['metadataUrl'])}">
{_GUIDE_STYLE}</head><body>
{_GUIDE_HEADER}
<nav class="tools" aria-label="Breadcrumb"><a href="/items">← Reviewed guides</a></nav>
<h1>{title}</h1>{guide_meta(item)}
<h2>{esc(item['outcome'])}</h2><p>{esc(item['audience'])}</p><p>{esc(item['caveat'])}</p>
<div class="tools"><a class="primary" href="{esc(item['interactiveUrl'])}&amp;from={origin}">Open interactive guide (JavaScript) →</a>
<a href="{esc(item['source'])}" rel="noreferrer">Source</a>
<a href="{esc(item['metadataUrl'])}">JSON metadata</a></div>
{example}<h2>What you can do</h2>{tasks}</main>
<footer><a href="/items">All reviewed guides</a></footer></body></html>'''.encode()


def guide_directory(catalog,query):
    """Search reviewed guides even when the full client is unavailable."""
    listing=pilot_search(catalog,query)
    esc=html.escape
    q=dict(parse_qsl(query)).get("q","")
    rows=[]
    for item in listing["items"]:
        record=catalog["items"][item["stableId"]]
        rows.append(f'<article><h2><a href="{esc(item["canonicalUrl"])}">{esc(item["title"])}</a></h2>'
                    f'<p>{esc(item["outcome"])}</p>{guide_meta(record)}</article>')
    reset='<a href="/items">Show all</a>' if len(rows)<listing["catalogSize"] else ''
    results="".join(rows) or "<p>No matching guide. Try another topic or search the full catalog.</p>"
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="referrer" content="same-origin">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Reviewed guides · Common Indices</title>
<link rel="alternate" type="application/json" href="/api/v1/items">
{_GUIDE_STYLE}</head><body>
{_GUIDE_HEADER}
<h1>Reviewed guides</h1>
<form role="search" action="/items" method="get"><label for="q">Find a guide by name or task</label>
<div class="search"><input id="q" type="search" name="q" maxlength="256" value="{esc(q)}"
placeholder="What data do you need today?"><button type="submit">Search</button></div></form>
<div class="tools"><span>Showing {len(rows)} of {listing["catalogSize"]} guides</span>
{reset}<a href="/api/v1/items">JSON catalog</a></div>
{results}</main></body></html>'''.encode()


def pilot_response(path):
    base,_,query=path.partition('?')
    data=ROOT/'pilot-catalog.v1.json'
    if data.is_symlink() or not data.is_file():
        raise Problem(404,'No reviewed catalog in this build.')
    try:
        catalog=json.loads(data.read_bytes())
    except (OSError,ValueError):
        raise Problem(503,'Could not load the reviewed catalog.')
    if base=='/items':
        return guide_directory(catalog,query)
    if base in ('/api/v1/search','/api/v1/items'):
        return pilot_search(catalog,query)
    sid=unquote(base.rsplit('/',1)[-1])
    item=catalog['items'].get(sid)
    if not item or base.rsplit('/',1)[0] not in ('/api/v1/items','/items'):
        raise Problem(404,'Unknown reviewed guide.')
    return pilot_html(item) if base.startswith('/items/') else item


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def send_bytes(self, status, body, mime, retry=None):
        self.send_response(status)
        self.send_header('Content-Type', mime if mime in ('font/woff2', 'image/jpeg') else mime + '; charset=utf-8')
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
        if self.path.partition('?')[0]=='/items' or self.path.startswith(('/items/','/api/v1/')):
            try:
                payload=pilot_response(self.path)
                if isinstance(payload,bytes):
                    return self.send_bytes(200,payload,'text/html')
                return self.send_json(200,payload)
            except Problem as ex:
                return self.send_json(ex.status,{'error':str(ex)})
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
            self.send_json(200, preview(url, plan,
                                        preserve_json=self.headers.get('X-Preview-JSON') == 'raw'))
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
