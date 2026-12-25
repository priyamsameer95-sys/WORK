"""Private, restartable public documentation check. Run from the journey checkout.
Use only reviewed URLs, never replay example requests from documentation.
"""
import csv,json,re,os,sys,gzip,threading
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
from urllib.parse import urlsplit,urljoin,urldefrag,unquote
import community_fetch as f
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]/'work'/'resolve'
CACHE=ROOT/'docs'
def load(p):return json.loads(p.read_bytes())
def write(p,v):
    tmp=p.with_suffix('.part')
    tmp.write_text(json.dumps(v,ensure_ascii=False,indent=1))
    tmp.replace(p)
def rows():
    with (ROOT/'baseline.csv').open(encoding='utf-8-sig') as stream:
        return {r['id']:r for r in csv.DictReader(stream)}
def selected(r):
    return (r['basis'] in ('Guide headings only','Provider evidence missing') and
            r['id'].startswith('community-') and urlsplit(r['source']).hostname!='github.com')
def origin(u):return urlsplit(u).hostname
def url(u):
    try:return f.clean(urldefrag(u).url)
    except (ValueError,f.Refused):return ''
def init():
    os.umask(0o077)
    CACHE.mkdir(exist_ok=True,parents=True)
    f.ROOT=CACHE
    f.MAX_DELAY=60
    f.MAX_DOC=3200000
    f.TEXT_MIMES+=('application/yaml','text/x-yaml','application/vnd.oai.openapi+json')
BAD=re.compile(r'(?i)(?:^|[/_.-])(?:sign-?up|login|logout|sign-?in|admin|register|verify-email|password|delete|send|callback|authorize|unsubscribe|webhook|export|activate|checkout|execute|reset|subscribe|pay|post|upload|billing|token|join|wallet|account|cart|transaction|install|revoke|support-ticket|profile|oauth2?|download|try-it)(?:[/_.-]|$)|\.(?:zip|tgz|gz|exe|php\.txt|csv|png|mp4|apk|msi|dmg|js|css|iso|sqlite|xlsx|xml|pdf)$')
def suitable(u):
    if not u:return False
    p=urlsplit(u)
    if BAD.search(unquote(p.path)):return False
    if p.query and not re.fullmatch(r'(?i)(action=help|version=[0-9.]+|view=graph-rest-[0-9.]+|doc.api|context=linkedin/context|QryDS=API00|configUrl=/v3/api-docs/swagger-config)',p.query):return False
    return True
def seeds():
    for k,r in rows().items():
        if not selected(r):continue
        us=list(dict.fromkeys(url(r[x]) for x in ['source','catalog_documentation','additional'] if r[x]))
        valid=[u for u in us if suitable(u) and origin(u) not in ('github.com','raw.githubusercontent.com') and not u.startswith('https://rapidapi.com/marketplace')]
        # For a query, file or rejected path use only the named publisher homepage.
        if not valid and us and us[0] and not origin(us[0]).startswith('api.'):
            base=urljoin(us[0],'/')
            if suitable(base):valid=[base]
        yield k,valid
def batch(assignments):
    links=defaultdict(list)
    for u in set(u for urls in assignments.values() for u in urls):
        if suitable(u) and not f.file_for(u).exists():links[origin(u)].append(u)
    print(len(assignments),'entries',sum(map(len,links.values())),'new URLs',len(links),'hosts',flush=True)
    def group(us):
        return [f.inspect(u) for u in sorted(us)]
    counts=Counter()
    with ThreadPoolExecutor(16) as pool:
        queue=[pool.submit(group,l) for l in sorted(links.values(),key=len,reverse=True)]
        for i,future in enumerate(as_completed(queue)):
            counts.update(future.result())
            if i%50==0:print(i,counts.most_common(4),flush=True)
    print(counts,flush=True)
if __name__=='__main__':
    init()
    if len(sys.argv)==1:
        targets=dict(seeds())
        write(ROOT/'seeds.json',targets)
    else:
        targets=load(ROOT/(sys.argv[1]+'.json'))
    batch(targets)
