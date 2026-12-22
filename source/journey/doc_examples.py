"""Look only for links published in public API docs. Output is editorial staging, never a relay allowlist."""
import csv, html, json, re, time, subprocess, collections
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit,parse_qsl
from serve import check_url,resolve
from request_rules import RESERVED
from card_parts import dest
def page(url):
    for _ in range(3):
        host=check_url(url)
        addr=resolve(host)
        a=subprocess.run(['/usr/bin/curl','--disable','-fsSg','--noproxy','*','--proto','=https','--max-filesize','1000000','--connect-timeout','4','--max-time','9','--resolve',host+':443:'+addr,'--write-out','\n%{http_code}\t%{redirect_url}', '--user-agent','CommonIndices/2.0 (public API documentation)','--url',url],capture_output=True)
        if a.returncode:return ''
        raw,_,tail=a.stdout.rpartition(b'\n')
        status,_,addr=tail.partition(b'\t')
        if status==b'200':return raw.decode('utf-8','replace')
        if not addr:return ''
        url=addr.decode()
    return ''
def candidates(item):
    k,doc=item
    try:
        result=[]
        hostname=urlsplit(doc).hostname
        if hostname=='github.com' and len(doc.strip('/').split('/'))==5:doc='https://raw.githubusercontent.com/'+doc.split('.com/')[1].rstrip('/')+'/HEAD/README.md'
        source=page(doc)
        if not source:return None
        text=html.unescape(re.sub('<[^>]{1,300}>','',re.sub('(?is)<(style|script).*?</\\1>','',source)))
        for match in re.finditer(r'https://[\w.-]+(?:/[\w.~-]+)+/?(?:\?[\w&.,:+%=-]+)?',text,re.I):
            v=match.group().rstrip('.,')
            parsed=urlsplit(v)
            if parsed.hostname!=hostname and not (parsed.hostname or '').endswith('.'+hostname.removeprefix('www.')) and hostname!='github.com':continue
            if re.search(r'(?i)(?:github|example\.|\.html|\.md$|\.com/docs|\.png|\.ico|\.svg|swagger|^https://www\.|download|\/(?:set|update|edit|delete|add|save|send|report|login|post|upload|write|register|contact|subscribe|remove|logout|create|verify|sign|auth|postback|oauth|reset|mail|shorten|administrator|config|users/me)(?:[/?.]|$)|key=|secret|token|password|signature|credential|api[-_]key|email=|redirect|callback|url=|/docs/|\.pdf|discord|\.css|youtube|google\.com|amazon\.|facebook|shields\.io|badge|twitter|t\.me|githubusercontent|\.zip)',v):continue
            if len(v)>240 or re.search(r'[/?&]$|[\w-]{35,}',v) or v==doc or text[match.end():match.end()+1] in '{#[]':continue
            if any(RESERVED.search(n) for n,x in parse_qsl(parsed.query)):continue
            if not re.search(r'(?i)api|/v[1-9]|\.json$|\?',v):continue
            if v not in result:result.append(v)
        if result:return [k,sorted(result,key=lambda s:('?' not in s,len(s)))[:3]]
    except Exception:return None

if __name__=='__main__':
    ignore=re.compile(r'(?i)crypto|phishing|security|spam|phone|password|fraud|email|identity|proxy|contact|wallet|malware|hack|ip address|personal data|attack|porn|nsfw|blockchain|threat|adult|penetration|leak|breach|shorten|exploit|bitcoin|darkweb|bypass|token|telegram|doxx|smtp|otp|vulnerabilit|password|genome|protein')
    hidden=json.load(open(dest/'expansion.json'))['suppressed']['s']
    tasks=[]
    with open(dest/'Catalog.csv',encoding='utf-8-sig') as f,open(dest/'Tester-coverage.csv',encoding='utf-8-sig') as g:
        for i,(row,t) in enumerate(zip(csv.DictReader(f),csv.DictReader(g))):
            if str(i) in hidden or t['Tester']!='Browser only' or row['topic_id'] in ('security','crypto','communications','health','ai','code'):continue
            if ignore.search(' '.join(row.values())):continue
            if not row['source'].startswith('https://') or 'public-apis/public-apis' in row['source']:continue
            tasks.append((row['listing_id'],row['source']))
    print(len(tasks),'documentation pages')
    with ThreadPoolExecutor(max_workers=6) as ex,open('/private/tmp/ci_public_doc_links.ndjson','w') as out:
        for n,v in enumerate(ex.map(candidates,tasks)):
            if v:print(json.dumps(v),file=out,flush=True)
            if n%100==0:print(n)

