"""Second reference pass. Discovery through first-party documentation links, search and official repositories only.
Never promote an example from search snippets. Scrape reference pages independently. Keep raw files private.
"""
from backlog_deepen import *
from urllib.parse import urlsplit
S=ROOT.parent/'second'
def original():
    return {r['id']:r for r in csv.DictReader((S/'baseline.csv').open(encoding='utf-8-sig'))}
def group():
    return {k:v for k,v in original().items() if re.fullmatch('community-1[0-9]{3}',k)}
def mapping(file):
    return load(S/file) if (S/file).exists() else {}
REJECT=re.compile(r'(?i)(?:/account|/new/|/support/ticket|/payment|/register|/test/|/trial/|/logout|/auth|/my/|/delete|/create|/payments|/subscription|/admin|/signup|/jobs/apply|/submit|/redirect|/send|/activate|/verify|/transaction|/private|/dashboard/|/transfer|[?]|/rest/v[0-9]/|\.pdf$|\.aspx$|\.gif$|\.zip$|\.\./|^/(?:api/)?v[0-9]+([./]|$))')
def valid(u):
    if not suitable(u) or not origin(u) or len(u)>290:return False
    path=unquote(urlsplit(u).path)
    if REJECT.search(path) or SKIP.search(path):return False
    if origin(u).startswith(('api.','apis.')) or path.startswith('/api/'):
        if not re.search('(?i)(doc|swagger|openapi|api-reference|reference|guide|example|manual|tutorial|\\.html?$)',path):return False
    return True
def find(r):
    u=r['source']
    host=origin(r['catalog_documentation'] or u)
    tail=re.sub('^(www|developers?|docs?|api|developerportal)[.]','',host or '')
    hits={}
    for title,link in srch.get(r['id'],[]):
        v=url(link)
        if not valid(v) or not tail or not (origin(v)==tail or origin(v).endswith('.'+tail)) or f.file_for(v).exists():continue
        lab=title+' '+v
        if UNSUITABLE.search(lab) or not re.search('(?i)(api|reference|docs|developer|example|manual|documentation|parameter|query|guide|response)',lab):continue
        if origin(v).endswith(('github.io','netlify.app','vercel.app','pages.dev','gitbook.io','readme.io')) and origin(v)!=host:continue
        score=1+6*bool(re.search(r'(?i)openapi|swagger|reference|parameters|endpoint|response|query',lab))+4*bool(re.search(r'(?i)api|example|docs|search',v))
        hits[v]=score
    for x in curated.get(r['id'][10:],[]):
        v=url(x)
        if suitable(v) and not f.file_for(v).exists():hits[v]=20
    return [v for v,score in Counter(hits).most_common(4)]
def all_links():
    ls=sources()
    for k,links in mapping('searched.json').items():
        ls[k]=list(dict.fromkeys(ls[k]+links))
    return ls
def harvest():
    init()
    data=mapping('searched.json')
    for k,r in group().items():
        if hold(r):continue
        ls=find(r)
        if ls:data[k]=list(dict.fromkeys(data.get(k,[])+ls))
    write(S/'searched.json',data)
    batch(data)
if __name__=='__main__':
    curated=mapping('primary.json')
    srch={k:v for p in (S/'search').glob('*.json') for k,v in load(p).items()}
    harvest()
