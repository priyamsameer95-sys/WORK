"""Inspect references explicitly linked from provider pages, once per listing."""
from community_supplement import *
def links(row):
    u=key(row)
    m=get_status(u)
    if m.get('result')!='fetched':return
    parent=m['url']
    p=url.urlsplit(parent)
    h=gzip.open(file_for(u,'gz')).read().decode('utf8','replace')
    if p.hostname in ('rapidapi.com','github.com','gitlab.com','bitbucket.org'):return
    links=re.findall(r'''(?is)(?:href|spec-url|data-url|url|specUrl|openapiUrl)\s*[=:]\s*['"]([^"'?#<>\s]{1,220})['"]''',h)
    if m['mime'] in ('text/markdown','text/plain'):links.extend(re.findall(r'\]\(([^\s?()#]{1,220})\)',h))
    links+=re.findall(r'''(?is)(?:fetch\s*\(|url\s*:\s*)['"]([\w./-]*(?:swagger|openapi|spec)[\w./-]*\.(?:json|yaml|yml))['"]''',h)
    choices={}
    for link in links:
        if link.startswith('http://'):link='https://'+link[7:]
        try:dest=clean(url.urljoin(parent,link))
        except (Refused,ValueError):continue
        d=url.urlsplit(dest)
        if dest.rstrip('/')==parent.rstrip('/') or BAD.search(dest):continue
        base=p.hostname.removeprefix('www.')
        if d.hostname!=p.hostname and d.hostname not in ('docs.'+base,'developer.'+base,'developers.'+base,'api.'+base):continue
        path=d.path
        if not re.fullmatch(r'/[\w./-]*',path) or len(path)>140:continue
        if path.endswith(('.png','.webp','.svg','.css','.js','.jpg','.xml','.php','.webmanifest','.jpeg','.zip','.ico')):continue
        if re.search(r'(?i)\b(?:static|assets|admin|cdn|privacy|resource|gallery|client|careers|generate|iot|examples?|apps?|data|events?|dashboard|terms|help|report|keys?|send|edit|workflows?|changes|mcp|alerts?|redirect|requests?|subscription|subscribe|my|r|download|address|trial|learn|service|auth|getting-paid|agent|marketplace|cookie|files?)\b',path):continue
        if re.search(r'(?i)(?:spec|swagger|openapi)[-.\w]{0,30}\.(?:yaml|json|yml)$',path):score=100
        elif re.fullmatch(r'(?i)/(?:api/|docs/)?(?:api|docs|api-reference|reference|api-docs|api-doc|apis|developer|developers|quickstart|rest|documentation|reference|overview|openapi)(?:/|\.html|\.md|\.md.txt)?',path):score=80
        elif re.search(r'(?i)/(?:api-reference|docs|documentation|reference|developer|rest|guide|guides|developers|manual)/',path) and re.search(r'(?i)(?:api|guide|getting-started|reference|overview|examples|quickstart|/rest/|/docs/)',path):score=60
        else:continue
        if d.hostname=='developers.google.com' and path.strip('/').split('/')[0]!=p.path.strip('/').split('/')[0]:continue
        choices[dest]=score-path.count('/')
    return max(choices,key=choices.get) if choices else None
def main():
    os.umask(0o077)
    previous=json.loads(Path(__file__).with_name('community.json').read_text())
    mapping={}
    for row in rows():
        data=previous[row['id']]
        if data['status']!='catalog' and not(data.get('topics') and not data.get('outputs') and not data.get('inputs') and not data.get('operations')):continue
        if row['topic']=='Security':continue
        link=links(row)
        if not link or get_status(link):continue
        mapping[row['id']]=link
    add_urls(mapping,'references')
if __name__=='__main__':main()
