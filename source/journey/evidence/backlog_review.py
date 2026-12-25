"""Compile the reviewed December follow-up from private receipts. No network.
The deterministic public snapshot contains no raw response values or downloaded pages.
"""
from backlog_deepen import *
from copy import deepcopy
from functools import lru_cache
sys.path.insert(0,str(HERE.parent))
from pack_evidence import validate,clean,SENSITIVE
from discovery_apis import _link
DAY='2026-12-23'
# Misattributed platform examples, weak or truncated paths, security-sensitive
# material, marketing widgets, unrelated SDK examples, cross-product redirects.
WITHHOLD=set(map(int,'''67 69 70 72 73 74 129 150 241 269 291 301 315 431 445 511 531 546 607 641 656 680 706 717 738 762 777 850 867 890 892 901 907 1009 1086 1111 1125 1337 1353 1368 1427 1659 1663 1680 1719 1720 1774 1844 1858 1863 1955 2009 2010 2013 2029 2082 2135 2137 2144 2148 2150 2152 2156 2163 2165 2166 2167 2169 2179 2186 2188 2191 2205 2303 2305 2391 2422 2458 2585 2785'''.split()))
@lru_cache(None)
def read(stem):
    p=ROOT/(stem+'.json')
    return load(p) if p.exists() else {}
def curated(k,r,w):
    num=int(k[10:])
    if num in WITHHOLD or hold(r) or not w:return
    d=deepcopy(w['proof'])
    u=w['uri']
    m=f.get_status(u)
    if not m.get('sha256') or m['url']!=d['url'] or not _link(d['url']):return
    if num==1394:
        d['inputs']=['q','city','country','postalcode','limit','format','addressdetails']
        d['outputs']=['place_id','lat','lon','display_name','boundingbox']
    if num==1261:d.pop('inputs',None)
    if num==1003:d.pop('outputs',None)
    if num==1339:d.pop('outputs',None)
    if 'operations' in d:
        ops=[op for op in d['operations'] if not re.search(r'(?i)(?:/health/?$|openapi\.json|/callback|/delete|/cart|/\{\}|/revoke|/create|/reset|\.\.|\.{2,}|/[a-f0-9]{10,})',op['path'])]
        if not ops:return
        d['operations']=ops
        for operation in ops:
            for field in re.findall(r'\{([A-Za-z][\w.-]{0,39})\}',operation['path']):
                if field in ('number','output','endpoint','key','CODE','type') and field not in operation.get('inputs',[]):
                    operation.setdefault('inputs',[]).append(field)
        if num==10:ops[0]['outputs']=d.pop('outputs')
        if num==2111:
            docs=json.loads(gzip.decompress(f.file_for(u,'gz').read_bytes()))
            if '/paper/search' in docs['paths']:
                ops.insert(0,dict(method='GET',path='/paper/search',title='Search papers',inputs=['query','limit','offset','fields'],outputs=['data','total']))
    if d.get('inputs') or d.get('outputs'):
        d['note']='The field list covers examples in the linked guide. Check the selected operation for required inputs and the exact response.'
    return d
def op(path,ins,outs,title):
    return dict(path=path,method='GET',title=title,inputs=ins,outputs=outs)
def fixed():
    out={}
    for k,v in read('repairs').items():
        if k=='community-1594':
            purpose='Explore a historical US COVID-19 report for 2 January 2021.'
            note='This project stopped collecting data in March 2021. The saved request uses a dated archive entry.'
            o=op('/v2/us/daily/{date}.json',[['date','A reporting date in YYYY-MM-DD format']],['data.date','data.cases'],'Look up a US reporting day')
        elif k=='community-2076':
            purpose='Find research records by topic and inspect the title and DOI of each result.'
            note='The initial search returns one record. Change the topic or increase the page size to compare results.'
            o=op('/dois',['query','page[size]'],['data[].id','data[].attributes.titles'],'Find research records')
        else:
            # The portal is official. These keys are observed on a bounded
            # public read, not a provider-issued schema.
            continue
        out[k]=dict(status='docs',url=v['source'],purpose=purpose,note=note,operations=[o],date=DAY)
    out['community-2082']=dict(status='docs',url='https://isevenapi.xyz/',date=DAY,purpose='Check whether a whole number is even.',operations=[op('/iseven/{number}/',['number'],['iseven'],'Check a number')],note='The API base URL ends in /api/. The number belongs in the path.')
    return out
def reason(us):
    kinds=[read_page(u)['kind'] for u in us]
    if any(x in ('HTML','Text','OpenAPI') for x in kinds):return 'limited'
    if 'Thin or script-only' in kinds:return 'viewer'
    if any('robot' in x.lower() or '403' in x or '429' in x for x in kinds):return 'blocked'
    return 'unavailable'
def compile_batch():
    init()
    a=rows()
    us=sources()
    candidates=read('picks')
    proof={}
    states={}
    audit={}
    for k,urls in us.items():
        v=curated(k,a[k],candidates.get(k))
        if v and k not in read('precision'):proof[k]=v
        states[k]=reason(urls)
    for stem in ['repos','world','special','manual','focused']:
        for k,v in read(stem+'-status').items():
            if k not in a:raise ValueError(k)
            audit[k]=v
            if stem=='world':states[k]='protocol'
            elif v['result']=='retired':states[k]='retired'
            elif v['result'] in ('unavailable','excluded'):states.setdefault(k,'unavailable')
            else:states.setdefault(k,'limited')
        proof.update(read(stem))
    proof.update(fixed())
    if set(states)!=set(a) or not set(proof)<=set(a):raise ValueError('Wrong queue')
    browsers={**read('browser'),**read('retry-browser')}
    local=read('relay')
    local.update({k:dict(result='Local read passed',fields=v['keys']) for k,v in read('world/relay-checks').items() if v['result']=='ok'})
    checks={}
    for k,r in a.items():
        d=proof.get(k)
        if d and d.get('protocol') and not d.get('request'):
            # The catalog paginator requires an address. A SOAP, Python or
            # GraphQL reference describes fields only.
            d['note']=d.pop('protocol')+' · '+d.get('note','')
        if d:
            try:validate(d,dict(id=k,documentation=r['source']))
            except ValueError:
                print('Rejected URL',k)
                proof.pop(k)
                d=None
        if d and not d.get('failure'):
            if d.get('observed'):states[k]='metadata'
            elif d.get('inputs') or d.get('outputs') or any(o.get('inputs') or o.get('outputs') for o in d.get('operations',[])):states[k]='fields'
            else:states[k]='path'
        if k in read('india'):states[k]='template'
        if k=='community-1182':states[k]='parked'
        b=browsers.get(k,{})
        loc=local.get(k,{})
        if b.get('result')=='Passed':trial='passed'
        elif k in ['community-24','community-41','community-1181','community-2637']:trial='withdrawn'
        elif loc.get('result')=='Local read passed' or states[k]=='metadata':trial='server'
        elif b:trial='failed'
        elif k in read('preflight') or r['basis']=='Shared protocol':trial='unchecked'
        else:trial='reference'
        check=dict(source=states[k],demo=trial,date=DAY)
        if k in ('api-0363','api-0364'):
            check['reference']=read('repairs')[k]['source']
            check['note']='The one-record planning query uses 1–20 October 2026 and fixed pagination. Only the response field names were saved.'
        if k=='community-1182':check['reference']='https://github.com/alexislours/ACNHAPI'
        if trial=='withdrawn':check['note']=read('world/repair-blockers')[k]
        if states[k]=='retired':check['note']=audit[k]['notes']
        if trial=='failed' and k in read('world/repair-blockers'):check['note']=read('world/repair-blockers')[k]
        if trial in ('passed','server'):
            fields=names((b if trial=='passed' else loc).get('fields',[]))
            if fields:check['fields']=fields
        if SENSITIVE.search(json.dumps(check)):raise ValueError(k)
        checks[k]=check
    print('Sources',Counter(states.values()),'Demos',Counter(c['demo'] for c in checks.values()))
    write(HERE/'followup.json',dict(proof=proof,checks=checks))
if __name__=='__main__':compile_batch()
