"""Follow first-party documentation linked by a catalog listing.
Inputs are visible HTML anchors or manually reviewed public URLs, never scripts.
"""
import base64, html
from html.parser import HTMLParser
from community_fetch import *

def directory():
    # The vendor directory suppresses insecure links. Test only HTTPS equivalents.
    original=ROOT.parent/'public-readme-metadata.json'
    if not original.exists():return {}
    text=base64.b64decode(json.loads(original.read_text())['content']).decode()
    hits=defaultdict(set)
    for title,u in re.findall(r'(?m)^\| \[([^\]]+?)\]\((http://[^\s()]+)\)',text):
        hits[title.casefold()].add('https://'+u[7:].split('#')[0])
    out={}
    for row in rows():
        if not key(row).startswith('https://github.com/public-apis/public-apis'):continue
        h=hits[row['title'].casefold()]
        if len(h)==1:
            try:out[row['id']]=clean(next(iter(h)))
            except Refused:pass
    return out

from collections import OrderedDict
BAD=re.compile(r'(?i)(?:signup|signin|trial|contact|register|pricing|auth(?:orize)?|tos|login|privacy|password|\.pdf|api-key|download|support|contact|\.xml|/file|account|https?://[^/]+/(?:delete|remove|post|put|patch|logout|start|upload|create|send|issue|r/|subscriptions?)/?)')
GOOD=re.compile(r'(?i)(?:^|[-_/.\s])(?:docs?|readme|documentation|swagger|openapi|api[-_]?docs?|api_reference|api-reference|reference|quickstart)(?:$|[-_/.\s])')
class Links(HTMLParser):
    def __init__(self,parent):
        super().__init__()
        self.parent=parent
        self.host=url.urlsplit(parent).hostname
        self.matches={}
        self.current=''
        self.text=''
    def handle_starttag(self,tag,attrs):
        if tag=='a':
            self.current=dict(attrs).get('href') or ''
            self.text=''
    def handle_data(self,data):
        if self.current:self.text+=data[:80]
    def handle_endtag(self,tag):
        if tag!='a' or not self.current:return
        value=self.current
        self.current=''
        if not value or value.startswith('#') or '?' in value:return
        try:u=clean(url.urljoin(self.parent,value))
        except (Refused,ValueError):return
        p=url.urlsplit(u)
        if self.parent.rstrip('/')==u.rstrip('/') or p.query or BAD.search(u):return
        if not GOOD.search(p.path+' '+p.hostname):return
        if p.hostname!=self.host:
            base=self.host.removeprefix('www.')
            if p.hostname not in ('docs.'+base,'developers.'+base,'developer.'+base,'api.'+base):return
        if self.host in ('github.com','rapidapi.com','www.github.com','developers.google.com'):return
        if not re.search(r'(?i)(reference|docs|documen|api\b|swagger|openapi|quickstart)',self.text.strip()):return
        score=20*(p.path.endswith('.json'))+10*('reference' in self.text.lower())+6*('api' in self.text.lower())+3*(len(p.path)<15)-p.path.count('/')
        self.matches[u]=score
def follow(u):
    info=get_status(u)
    if info.get('mime') not in ('text/html','application/xhtml+xml'):return
    text=gzip.open(file_for(u,'gz')).read().decode('utf8','ignore')
    # Do not pursue deep links if already viewing a reference.
    if len(re.findall(r'(?i)\bget\s+/(?:v?\d|[a-z])|<pre\b',text))>3:return
    parser=Links(info['url'])
    try:parser.feed(text)
    except Exception:return
    if parser.matches:return max(parser.matches,key=parser.matches.get)
def add_urls(mapping,path):
    visited={key(r) for r in rows()}
    groups=defaultdict(set)
    for u in mapping.values():
        if u not in visited and not get_status(u):groups[url.urlsplit(u).hostname].add(u)
    name=ROOT/(path+'.json')
    if name.exists():mapping={**json.loads(name.read_text()),**mapping}
    name.write_text(json.dumps(mapping,sort_keys=True,indent=2))
    print(path,len(mapping),'records',len(groups),'hosts',flush=True)
    with ThreadPoolExecutor(max_workers=10) as pool:
        print(sum(pool.map(lambda g:Counter(map(inspect,g)),groups.values()),Counter()),flush=True)
if __name__=='__main__':
    os.umask(0o077)
    add_urls(directory(),'directory')
    site={}
    for r in rows():
        u=key(r)
        if not get_status(u):continue
        d=follow(u)
        if d:site[r['id']]=d
    add_urls(site,'same-host')
