"""Read-only, resumable audit of public links from Searchable-APIs.
Requires a private cache outside the published site. Never runs inside a build.
No cookies, JavaScript, access keys, proxy settings, changes or TLS bypass.
"""
import csv, gzip, time, socket, ssl, ipaddress, http.client, urllib.parse as url, urllib.robotparser as robot
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter, defaultdict
from pathlib import Path
from datetime import datetime,timezone
import argparse, re, threading, json, zlib, os
BASE=Path(__file__).resolve().parents[3]
ROOT=BASE.parents[1]/'work'/'ci-community'
TOKEN='CommonIndicesResearch'
USER_AGENT=TOKEN+'/1.0 (+https://commonindices.com/)'
TEXT_MIMES=('text/html','text/plain','text/markdown','application/xhtml+xml','application/json','text/yaml','application/yaml','application/x-yaml','application/vnd.oai.openapi')
MAX_DOC=2000000
MAX_DELAY=10
TLS=ssl.create_default_context()
class Refused(Exception):
    pass

def rows():
    with gzip.open(BASE/'Searchable-APIs.csv.gz','rt',encoding='utf-8-sig') as fh:
        return [r for r in csv.DictReader(fh) if re.fullmatch(r'community-\d+',r['id'])]
def digest(u):
    return sha256(u.encode()).hexdigest()
def file_for(u,ext='json'):
    return ROOT/(digest(u)+'.'+ext)
def get_status(u):
    p=file_for(u)
    return json.loads(p.read_text()) if p.exists() else {}
def clean(u):
    u=u.split('#')[0]
    p=url.urlsplit(u)
    if (p.scheme!='https' or not p.hostname or p.username is not None or p.password is not None or p.port not in (None,443)
        or not re.fullmatch('[A-Za-z0-9.-]+',p.hostname) or '.' not in p.hostname or re.search(r'(?i)\.(?:local|internal|localhost|onion|test|invalid|example|lan|home|arpa|corp|devlocal)\.?$',p.hostname)
        or not p.hostname[-1].isalpha() or len(u)>1024 or re.search(r'[\x00-\x20\\]',u)
        or re.search(r'(?i)(?:token|password|key|secret|signature|session|code|authorization|return_to|redirect|oauth|nonce|state|client_id)=',url.unquote(p.query))
        or re.search(r'(?i)(?:^|/)(?:signin|login|logout|register|signup|authorize|callback|oauth/authorize)(?:/|$)',p.path)):
        raise Refused('Link is outside the public documentation scope')
    return url.urlunsplit(('https',p.hostname,url.quote(p.path or '/',safe="/!$&'()*+,;=:@%~-._"),p.query,''))
def key(row):
    return row['documentation'].split('#')[0]
def access(host):
    # Resolve once, then connect only to a vetted literal IP. Keep host for TLS SNI.
    choices=[]
    for af,_,_,_,peer in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM):
        ip=ipaddress.ip_address(peer[0])
        if (not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_link_local or ip.is_unspecified or ip.is_loopback or ip.is_private or
          (ip.version==6 and (ip.ipv4_mapped or ip.sixtofour or ip.teredo or ip in ipaddress.ip_network('64:ff9b::/96'))) or
          (ip.version==4 and ip in ipaddress.ip_network('192.0.0.0/24'))):
            raise Refused('Address is outside public documentation scope')
        choices.append((af!=socket.AF_INET,str(ip)))
    return sorted(choices)[0][1]
def read(u,bot=False):
    p=url.urlsplit(clean(u))
    address=access(p.hostname)
    connection=http.client.HTTPSConnection(p.hostname,443,timeout=7,context=TLS)
    connection._create_connection=lambda _addr,*a,**kw: socket.create_connection((address,443),7)
    try:
        connection.request('GET',url.urlunsplit(('','',p.path,p.query,'')),headers={
            'User-Agent':USER_AGENT,'Accept':'text/plain' if bot else 'text/html, application/json, text/plain, text/markdown','Accept-Encoding':'gzip','Connection':'close'})
        r=connection.getresponse()
        mime=r.headers.get_content_type().lower()
        if r.status!=200:
            return r.status,r.getheader('Location'),b''
        if mime not in TEXT_MIMES and not mime.endswith('+json'):
            raise Refused('Content type outside supported documentation formats')
        if r.getheader('Content-Encoding','') not in ('gzip','identity',''):
            raise Refused('Unsupported document encoding')
        max_bytes=512000 if bot else MAX_DOC
        limit=time.monotonic()+11
        raw=bytearray()
        while len(raw)<=max_bytes:
            if time.monotonic()>limit:raise TimeoutError()
            block=r.read1(65536)
            if not block:break
            raw.extend(block)
        if len(raw)>max_bytes and bot:raise Refused('Robots file too large')
        if r.getheader('Content-Encoding')=='gzip':
            raw=zlib.decompressobj(31).decompress(raw,max_bytes+1)
        if len(raw)>max_bytes and bot:raise Refused('Robots file too large')
        return 200,mime,bytes(raw[:max_bytes])
    finally:
        connection.close()
def robots(origin):
    u=origin+'/robots.txt'
    for hop in range(4):
        status,loc,body=read(u,True)
        if status in (404,410):return None
        if status in (301,302,303,307,308) and loc:
            u=clean(url.urljoin(u,loc))
            if url.urlsplit(u).path!='/robots.txt':raise Refused('Cannot verify robots policy after redirect')
            time.sleep(1)
            continue
        if status!=200:raise Refused('Robots policy returned HTTP '+str(status))
        text=body.decode('utf-8-sig','replace')
        if '<html' in text[:2000].lower():raise Refused('Robots policy returned HTML')
        # Honor bot-specific and wildcard disallow paths, including globs.
        lines=[line.split('#',1)[0].strip() for line in text.splitlines()]
        rp=robot.RobotFileParser()
        rp.parse(lines)
        extra=[]
        targeted=False
        directive=False
        for line in lines:
            tag,_,v=line.partition(':')
            tag,v=tag.lower(),v.strip()
            if tag=='user-agent':
                targeted=(not directive and targeted) or (v.lower() in (TOKEN.lower(),'*'))
                directive=False
            elif tag in ('allow','disallow','crawl-delay'):
                directive=True
                if targeted and tag=='disallow' and v and ('*' in v or '$' in v):
                    extra.append(v)
        return rp,extra
    raise Refused('Robots policy redirected repeatedly')

guards=defaultdict(threading.Lock)
policy={}
when={}
def wait(host):
    delay=when.get(host,0)-time.monotonic()
    if delay>0:time.sleep(delay)
def disallowed(pattern,path):
    pieces=pattern.removesuffix('$').split('*')
    if not path.startswith(pieces[0]):return False
    offset=0
    for i,piece in enumerate(pieces):
        if i==len(pieces)-1 and pattern.endswith('$'):
            return path.endswith(piece,offset) and (i>0 or path==piece)
        at=path.find(piece,offset)
        if at<0:return False
        offset=at+len(piece)
    return True
def allowed(u):
    p=url.urlsplit(u)
    origin='https://'+p.hostname
    with guards[p.hostname]:
        first=origin not in policy
        if first:
            try:
                policy[origin]=robots(origin)
            except Exception:
                policy[origin]=False
                raise
            finally:
                when[p.hostname]=time.monotonic()+1
        rp=policy[origin]
        if rp is False:raise Refused('Robots policy unavailable or host rate limited')
        delay=1
        if rp:
            rules,patterns=rp
            if not rules.can_fetch(TOKEN,u):raise Refused('Robots policy excludes this URL')
            for pattern in patterns:
                if disallowed(pattern,url.unquote(u[len(origin):])):raise Refused('Robots pattern excludes this URL')
            delay=max(delay,rules.crawl_delay(TOKEN) or 0)
            rate=rules.request_rate(TOKEN)
            if rate:delay=max(delay,rate.seconds/max(1,rate.requests))
            if delay>MAX_DELAY:raise Refused('Provider requires a longer crawl delay')
            if first:when[p.hostname]=time.monotonic()+delay
        wait(p.hostname)
        when[p.hostname]=time.monotonic()+delay
        status,loc,data=read(u)
        if status in (429,503):policy[origin]=False
        return status,loc,data
def inspect(u,retry_timeout=False,retry_delay=False):
    path=file_for(u)
    if path.exists():
        old=get_status(u)
        if old['result']=='Request timed out' and retry_timeout and not old.get('retried'):pass
        elif retry_delay and old['result']=='Provider requires a longer crawl delay':pass
        elif old['result']!='Robots pattern excludes this URL':return old['result']
    result={'date':datetime.now(timezone.utc).date().isoformat()}
    try:
        current=clean(u)
        if current.startswith('https://github.com/public-apis/public-apis'):
            raise Refused('Catalog points to a directory, not provider documentation')
        history=set()
        for _ in range(5):
            if current in history:raise Refused('Repeated redirect')
            history.add(current)
            status,loc,data=allowed(current)
            if status in (301,302,303,307,308) and loc:
                current=clean(url.urljoin(current,loc))
                continue
            if status!=200:raise Refused('Documentation returned HTTP '+str(status))
            if not data:raise Refused('Empty document')
            result.update(result='fetched',url=current,mime=loc,bytes=len(data),sha256=sha256(data).hexdigest())
            file_for(u,'gz').write_bytes(gzip.compress(data,compresslevel=3))
            break
        else:raise Refused('Too many redirects')
    except Refused as ex:result['result']=str(ex)
    except socket.gaierror:result['result']='Hostname did not resolve'
    except (socket.timeout,TimeoutError):result['result']='Request timed out'
    except ssl.SSLError:result['result']='TLS verification failed'
    except Exception as ex:result['result']='Fetch failed ('+type(ex).__name__+')'
    if retry_timeout:result['retried']=True
    path.with_suffix('.tmp').write_text(json.dumps(result))
    path.with_suffix('.tmp').replace(path)
    return result['result']
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--workers',type=int,default=20)
    parser.add_argument('--limit',type=int)
    parser.add_argument('--glob-review', action='store_true')
    parser.add_argument('--retry-timeouts',action='store_true')
    args=parser.parse_args()
    os.umask(0o077)
    ROOT.mkdir(exist_ok=True,mode=0o700,parents=True)
    urls=list(dict.fromkeys(map(key,rows())))[:args.limit]
    if args.glob_review:urls=[u for u in urls if get_status(u).get('result')=='Robots pattern excludes this URL']
    if args.retry_timeouts:urls=[u for u in urls if get_status(u).get('result')=='Request timed out']
    groups=defaultdict(list)
    for u in urls: groups[url.urlsplit(u).hostname].append(u)
    def group(v):return Counter(inspect(r,args.retry_timeouts) for r in v)
    done=Counter()
    print('Starting',len(urls),'unique URLs across',len(groups),'hosts',flush=True)
    with ThreadPoolExecutor(max_workers=min(args.workers,32)) as pool:
        futures=[pool.submit(group,v) for v in sorted(groups.values(),key=len,reverse=True)]
        for i,f in enumerate(as_completed(futures)):
            done.update(f.result())
            if not i%50:print(sum(done.values()),done.most_common(6),flush=True)
    print(done,flush=True)
if __name__=='__main__':main()
