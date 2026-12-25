"""Resumable public documentation fetch. No execution of listing examples.
Run separately from builds. Output under work/docs-pass is private and never served.
"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
from collections import Counter,defaultdict
import json,os,sys,csv
from urllib.parse import urldefrag,urlsplit
import community_fetch as fetch

HERE=Path(__file__).resolve().parent
INTAKE=HERE.parent/'intake'
WORK=HERE.parents[4]/'work'
CACHE=WORK/'docs-pass'
fetch.ROOT=CACHE
fetch.TEXT_MIMES+=('application/pdf','application/xml','text/xml','application/octet-stream','application/rdf+xml','application/yaml','text/x-yaml','application/vnd.github+json')
fetch.MAX_DOC=4200000

def load(path):return json.loads(path.read_bytes())
def sources():
    books=load(INTAKE/'registry-docs.json')
    for r in load(INTAKE/'records.json'):
        for role,urls in [('provider',[r['url']]),('support',[r.get('extra')]),('operation',[o.get('source') for o in r['operations']]),('workbook',books[r['key']])]:
            for u in urls:
                if u:yield r['id'],role,urldefrag(u).url

def gaps():
    # No retry of known exclusions or rate limits. Don't replay actual API queries.
    path=HERE.parents[4]/'outputs/Common-Indices-Details-Review/API-gaps.csv'
    with path.open(encoding='utf-8-sig') as stream:
        for r in csv.DictReader(stream):
            u=urldefrag(r['source']).url
            if r['extraction'] in ('blocked','protocol'):continue
            if not u.startswith('https://') or '?' in u or any(x in u for x in ('/raw/','/download/','/export/','/send/','/delete/','/revoke/','/unsubscribe','/webhook')):continue
            yield r['id'],'prior',u

def prior(u):
    """Skip recent provider responses we already have or cannot lawfully retry."""
    for folder in [WORK/'ci-community',WORK/'ci-other'/'public-docs']:
        receipt=folder/(fetch.digest(u)+'.json')
        if receipt.exists():
            m=load(receipt)
            return m.get('result',m.get('status','unknown'))
    return None

def selected(u):
    if prior(u) not in (None,'Request timed out','network_timeout','Documentation returned HTTP 502','Documentation returned HTTP 504'):
        return False
    p=urlsplit(u)
    if not p.hostname or p.query or p.fragment or fetch.get_status(u):return False
    # Public documentation, publisher home pages and project READMEs only.
    import re
    return bool((p.path in ('','/') and not p.hostname.startswith('api.')) or
                p.hostname in ('github.com','gitlab.com') or
                re.search(r'(?:documentation|docs?|reference|guide|swagger|openapi|wiki)',u,re.I))

def main():
    os.umask(0o077)
    CACHE.mkdir(exist_ok=True,mode=0o700)
    target=sys.argv[1] if len(sys.argv)>1 else 'workbook'
    if target=='workbook':pairs=list(sources())
    elif target=='gaps':pairs=[p for p in gaps() if selected(p[2])]
    elif target=='additional':
        fetch.MAX_DELAY=90
        pairs=[r for r in load(INTAKE/'review-docs.json') if not fetch.get_status(r[2])]+[p for p in sources() if fetch.get_status(p[2]).get('result')=='Provider requires a longer crawl delay']
    elif target=='pdf':
        pairs=[p for p in sources() if p[2].endswith('.pdf') and fetch.get_status(p[2]).get('bytes')==fetch.MAX_DOC]
        pairs.extend(p for p in load(INTAKE/'review-docs.json') if p[2].endswith('.pdf') and fetch.get_status(p[2]).get('bytes')==fetch.MAX_DOC)
        (CACHE/'large').mkdir(exist_ok=True)
        fetch.ROOT=CACHE/'large'
        fetch.MAX_DOC=26000000
    else:raise ValueError(target)
    urls=list(dict.fromkeys(p[2] for p in pairs))
    hosts=defaultdict(list)
    for u in urls:hosts[urlsplit(u).hostname].append(u)
    print('Public documentation links',len(urls),'hosts',len(hosts),flush=True)
    history=Counter()
    def group(links):
        return [fetch.inspect(link,retry_delay=target=="additional") for link in links]
    with ThreadPoolExecutor(10) as pool:
        futures=[pool.submit(group,links) for links in sorted(hosts.values(),key=len,reverse=True)]
        for i,f in enumerate(as_completed(futures)):
            history.update(f.result())
            if i%12==0:print(sum(history.values()),history.most_common(5),flush=True)
    if target=='pdf':
        for u in urls:
            m=fetch.get_status(u)
            if m.get('result')=='fetched' and m['bytes']<fetch.MAX_DOC:
                for ext in ('gz','json'):
                    f=fetch.file_for(u,ext)
                    f.replace(CACHE/f.name)
    print(history,flush=True)
if __name__=='__main__':main()
