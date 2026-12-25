"""Find a limited set of provider-linked documentation, without executing page scripts."""
from backlog_fetch import *
from lxml import html
from urllib.parse import urlparse
DOC=re.compile(r'(?i)(?:^|[-/_. ])(?:rest-api|api-docs?|docs?|apis?|documentations?|reference|api-reference|guides?|endpoints?|examples?|v[1-9]|developer|developers|quickstart|get-started|getting-started|tutorial|manual|openapi|swagger)(?:[-/_. ]|$)')
FILE=re.compile(r'(?i)(?:swagger|api-docs|openapi|specification|api-spec|spec)(?:[-a-z.0-9_/]*)(?:\.json|\.yaml|\.yml)$')
SKIP=re.compile(r'(?i)(?:privacy|cookies?|legal|terms|helpdesk|contact|forum|discord|github.io/[^/]+/issues|docsearch|javascript:|cli-tools|password|oauth|authenticat|healthz|news|changelog|pricing|blog/|blog$|enterprise|/add-|/edit-|/invite|checkout|/try/|download|/playground|/test/|/live/|pricing|log-in|/user/|settings|webhooks?|billing|/write|/report/|/new/|/enroll|/action/|\.php/|spec\.openapis\.org)')
def related(a,b):
    a,b=origin(a),origin(b)
    if not a or not b:return False
    if a==b:return True
    tail=lambda h:re.sub(r'^(?:www|developers?|docs?|api|reference|help|guides?|manual|support)\.','',h)
    return tail(a)==tail(b) and '.' in tail(a)
def follow(u,mark):
    m=f.get_status(u)
    if m.get('result')!='fetched' or 'html' not in m['mime']:return {}
    raw=gzip.decompress(f.file_for(u,'gz').read_bytes())
    page=m['url']
    try:dom=html.fromstring(raw,parser=html.HTMLParser(no_network=True,recover=True,encoding='utf-8'))
    except Exception:return {}
    found={}
    def add(link,label='',spec=False):
        if not link or link.startswith('#') or len(link)>360 or '?' in link:return
        v=url(urljoin(page,link))
        if not v or v in (u,page) or not related(page,v) or not suitable(v) or SKIP.search(v):return
        p=urlsplit(v).path
        if len(p)<3 or len(p)>260:return
        t=label.strip().lower()[:65]
        if FILE.search(p) or (spec and re.search(r'(?i)(?:swagger|openapi|api-docs|\.json$|\.ya?ml$)',p)):score=90
        elif (not DOC.search(p) and not DOC.search(t)) or re.search(r'(?i)(?:^/v\d|^/api/v\d|^/api/[^/]+$)',p) and not re.search('(?i)(doc|guide|developer|spec|reference|swagger|example)',p):return
        elif re.search(r'(?i)(/search|/list|/get-|/lookup|query|/find|/countries|/latest|/example|/get[A-Z]|/fetch-|requests?|/getting-started|/quickstart)',p) and re.search('(?i)(doc|reference|guide|example)',p):score=47
        elif re.fullmatch('(?:read |view )?(?:api )?(?:documentation|docs|api reference|reference|quick start|developer docs|examples|rest api)',t):score=43
        elif re.search(r'(?i)rest-api|reference|/documentation|/docs',p):score=33
        else:return
        if mark:
            tokens=set(re.findall('[a-z]{4,}',mark.lower()))-{'https','http','json','search','query','limit','rows','page','size'}
            score+=min(18,sum(9 for x in tokens if x in p.lower()))
        found[v]=max(found.get(v,0),score)
    for a in dom.xpath('//a[@href]')[:700]:add(a.get('href'),' '.join(a.itertext())[:90])
    # A literal URL in an OpenAPI viewer is a source reference, never code to run.
    body=raw.decode('utf8','replace')
    if re.search('(?i)swagger|openapi|redoc|scalar',body):
        for a in re.findall(r'''(?i)(?:spec-url|specUrl|data-url|["']?url["']?|data-spec-url)\s*[:=]\s*["']([^"'{}<>\s]{3,300})["']''',body):
            add(a,spec=True)
    return found
def discover():
    init()
    targets={}
    pilots=load(HERE.parents[2]/'requests.json')
    seeds=load(ROOT/'seeds.json')
    visited={u for us in seeds.values() for u in us}
    for k,us in seeds.items():
        picks=Counter()
        for u in us:
            mark=pilots.get(k,[{}])[0].get('url','')
            for v,score in follow(u,mark).items():
                if v not in visited:picks[v]=max(score,picks[v])
        if picks:targets[k]=[v for v,score in picks.most_common(3 if k in pilots else 2)]
    write(ROOT/'linked.json',targets)
    print(len(targets),sum(map(len,targets.values())))
if __name__=='__main__':discover()
