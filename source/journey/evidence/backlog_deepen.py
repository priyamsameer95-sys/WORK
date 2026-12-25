"""Find references in Markdown, linked API catalog schemas and HTML document metadata."""
from backlog_extract import *
from backlog_links import FILE,SKIP
from html import unescape
from urllib.parse import urlparse
UNSUITABLE=re.compile(r'(?i)(?:malware|vulnerabilit|phishing|leak|subdomain|exploits?|port scan|pwned|dark web|hacked|email finder|bypass|threat intel|attack|enumerat|penetration|hacking|scanner|ip intelligence|shodan|password|leaked|credential|sexually explicit|nsfw|bioweapon|detection evasion|doxxing|captcha|stolen)')
def hold(r):
    return bool(UNSUITABLE.search(r['title']+' '+r['purpose']+' '+r['source']))
def further(k,us):
    vals={}
    for u in us:
        m=f.get_status(u)
        if m.get('result') in ('Documentation returned HTTP 404','Documentation returned HTTP 410'):
            if not origin(u).startswith(('api.','apis.')) and not origin(u).endswith(('github.io','gitbook.io','netlify.app','vercel.app','docs.google.com')):
                home=urljoin(u,'/')
                if not f.file_for(home).exists():vals[home]=1
            continue
        if m.get('result')!='fetched':continue
        if read_page(u)['kind'] in ('Error or challenge','Unrelated or withdrawn'):continue
        base=m['url']
        src=gzip.decompress(f.file_for(u,'gz').read_bytes()).decode('utf8','replace')
        links=[]
        if 'html' in m['mime']:
            try:d=html.fromstring(src)
            except ValueError:continue
            for tag in d.xpath('//a[@href]|//link[@href]')[:1700]:
                links.append((tag.get('href'),flat(tag.text_content())[:98]))
        else:links.extend((b,a) for a,b in re.findall(r'\[([^\]\n]{1,90})\]\(([^ )]{1,360})\)',src))
        for value in re.findall(r'''["'`( ]((?:https://[a-zA-Z0-9.-]+|\.?)/[a-zA-Z0-9/_.-]{1,130}\.(?:ya?ml|json|md))(?=["'`) \n])''',src):links.append((value,''))
        for value,t in links:
            if not value or value.startswith('#'):continue
            v=url(urljoin(base,unescape(value)))
            if not v or v in (u,base) or f.file_for(v).exists() or not suitable(v) or SKIP.search(v) or UNSUITABLE.search(v) or not related(base,v):continue
            path=urlsplit(v).path
            if len(path)>170 or re.search('(?i)admin|profile|customer|register|/account|/delete|/download|/health|login|^/v[0-9]+/|/console|vpn|webhook|\\.html?\\.(?:json|yaml)|\\.php$|^/api/(?!doc|spec|example|reference|guide|rest$|swagger|openapi)',path):continue
            if FILE.search(path) or re.search(r'(?i)/(?:openapi|swagger)\.json$',path):score=100
            elif re.search(r'(?i)(^|[-._/ ])(?:api-reference|references?|examples?|look-?up|endpoints?|parameters|response|rest-api|developer|api-docs|quickstart|quick-start|getting-started|introduction|first-request|api-guide)(?:$|[-._/ ])',path+' '+t) and (len(path)>1 or origin(v).startswith(('docs.','developers.'))):score=40
            elif re.search('(?i)(docs?|developer|guide|documentation|api-reference|manual|reference|swagger|openapi)',origin(v)+path[:70]) and re.search(r'(?i)\b(?:list|get|find|search|example|introduction|guide|reference|endpoint|api|docs|start|reference|quickstart|parameters|schema|response|requests?)\b',t):score=20
            else:continue
            if re.search('(?i)reference|specification|search|list |examples?|requests?|look-?up|parameters?|endpoint',t):score+=12
            vals[v]=max(vals.get(v,0),score)
    return [v for v,s in Counter(vals).most_common(3)]
if __name__=='__main__':
    init()
    q=rows()
    picks=load(ROOT/'picks.json')
    nxt={k:ls for k,us in sources().items() if k not in picks and not hold(q[k]) and (ls:=further(k,us))}
    write(ROOT/'extra.json',nxt)
    print(len(nxt),sum(map(len,nxt.values())))
