"""Reviewed sources only. Neither arbitrary spreadsheet URLs nor documentation
examples can grant live access. Existing row numbers stay fixed on refresh.
"""
import base64, csv, gzip, hashlib, io, json, re
from urllib.parse import urlsplit
from card_parts import dest, here
from expansion.catalogue import TOPICS, js, zip64, BATCH
from expansion.export import decode, safe, API_COLUMNS
from pack_evidence import clean, load_json, validate, SENSITIVE

STORE = here / 'intake'
DAY = '2026-12-23'
# Consolidate confirmed aliases. The old detail link still opens the archived entry.
MERGED = {'community-4':'api-0057','community-2715':'api-0164','community-1846':'api-0084'}
# Direct review found unrelated gambling or parked pages at these exact former sources.
# Preserve numeric positions for bookmarks without rendering the former outbound links.
HELD = {'community-161','community-610','community-705','community-734','community-2343','community-2440'}
TYPES = {'api','dataset','portal','restricted','unresolved'}
ACCESS_UPDATES = {
    'Service unavailable', 'API key required', 'Self-hosted', 'Registration required',
    'Check access', 'Service paused', 'Read-only legacy service', 'OAuth required',
    'Registered client required', 'Token and Premium required',
}
KEYS = {f'{cc}-{i:03}' for cc,n in [('IN',36),('EU',1),('SE',11),('FI',10),('NO',7),('DK',8)] for i in range(1,n+1)}

def read():
    items = load_json(STORE/'records.json')
    notes=load_json(STORE/'provider-notes.json')
    if not isinstance(notes,dict) or set(notes)!={r['id'] for r in items}:raise ValueError('Provider notes must cover the exact intake')
    specs=load_json(STORE/'spec-fields.json')
    if not isinstance(specs,dict) or set(specs)-set(notes):raise ValueError('Orphan specification')
    ids = set()
    for r in items:
        sid = r['id']
        if not re.fullmatch(r'[a-z0-9._-]+',sid) or sid in ids or sid in MERGED:
            raise ValueError('Duplicate or unsafe source ID '+sid)
        ids.add(sid)
        n=notes[sid]
        if (n.get('status') not in {'documentation','protocol','guidance'} or
            not n.get('source') or not clean(n.get('title'),165) or
            not clean(n.get('limitation'),380) or not isinstance(n.get('facts'),list) or
            not 1<=len(n['facts'])<=4 or not all(clean(x,400) for x in n['facts']) or
            not re.fullmatch(r'\d{4}-\d{2}-\d{2}',n.get('checked','')) or
            set(n)-{'status','source','title','limitation','facts','checked','versionSource','contract','rendered'}):
            raise ValueError('Invalid provider note '+sid)
        r['providerNote']=n
        if r['kind'] not in TYPES or r['topic'] not in TOPICS or r['key'] not in KEYS:
            raise ValueError((sid,r['kind'],r['topic'],r['key']))
        if not all(clean(r[k],560) for k in ('summary','provider','title','access','country')):
            raise ValueError('Missing or unsafe display fields '+sid)
        if not r.get('url') or len(r['concepts'])<2 or any(len(c)!=2 or not all(clean(v,480) for v in c) for c in r['concepts']):
            raise ValueError('Missing use cases or source '+sid)
        if SENSITIVE.search(js(r)):
            raise ValueError('Review potential sensitive data '+sid)
        links=[r.get(k) for k in ('url','extra','sampleSource','endpoint','checkedURL')]
        links.extend([n['source'],n.get('versionSource')])
        if sid in specs:
            routes={(op['method'],op['path']):op for op in r['operations']}
            matched=set()
            for spec in specs[sid]:
                pair=(spec['method'],spec['route'])
                if pair in matched or pair not in routes or not spec.get('url') or spec['url'] not in links[0:2]+[n['source'],routes[pair].get('source')]:
                    raise ValueError('Specification source or route mismatch '+sid)
                matched.add(pair)
                if any(not re.fullmatch(r'[A-Za-z0-9_.-]{1,90}',name) for name in spec['outputs']+[f['name'] for f in spec['inputs']]):
                    raise ValueError('Unexpected schema field '+sid)
                if any(f['location'] not in ('body','path','query','header') or type(f['required'])!=bool or
                       f['type'] not in ('string','integer','number','boolean','array','object','') for f in spec['inputs']):
                    raise ValueError('Unexpected schema type '+sid)
                if not all(re.fullmatch('[1-5][0-9]{2}',code) for code in spec['codes']):
                    raise ValueError('Unexpected response code '+sid)
                if {item[0] for item in routes[pair]['inputs']}-{item['name'] for item in spec['inputs']}:
                    raise ValueError('Mismatched parameter '+sid)
            r['specFields']=specs[sid]
        for op in r['operations']:
            links.extend([op.get('source'),op.get('url')])
            if not op['path'].startswith('/') or op['path'].startswith('//'):
                raise ValueError('Invalid operation path '+sid)
        for link in filter(None,links):
            u=urlsplit(link)
            if u.scheme!='https' or not u.hostname or '.' not in u.hostname or u.username or u.password or u.port or re.search(r'[\x00-\x20\\<>"]',link):
                raise ValueError((sid,link))
        if r.get('sample') and not r.get('sampleSource'):
            raise ValueError('Missing example attribution '+sid)
        if r['kind']=='api' and (not r.get('operations') or not r.get('endpoint')):
            raise ValueError('API requires a documented request '+sid)
        if r['kind'] in ('portal','restricted','unresolved') and r.get('sample'):
            raise ValueError('Source cards cannot contain provider records '+sid)
    if {r['key'] for r in items}!=KEYS:raise ValueError('Unaccounted workbook rows')
    return items

def doc(r):
    fields={k:r[k] for k in ('url','extra','provider','access','format','note','concepts','operations','sample') if r.get(k)}
    fields.update(status=r.get('basis','docs'),purpose=r['summary'],date=DAY)
    if r.get('sampleSource'):fields['request']=r['sampleSource']
    return fields

def api(r,plan):
    op=r['operations'][0]
    fields=lambda k:', '.join(v[0] if isinstance(v,list) else v for v in op.get(k,[]))
    return dict(id=r['id'],label=r['topic'],topic=TOPICS[r['topic']][0],lane='public_sources',
        name=r['title'],provider=r['provider'],country=r['country'],description=r['summary'],
        auth='No key' if r['access']=='No API key required' else r['access'],
        method=op['method'],url=plan.get('url',''),inputs=fields('inputs'),
        outputs=fields('outputs') or r.get('format',''),docs=r['url'],source=r.get('extra') or r['url'],
        verification='Public example checked' if r.get('check',{}).get('valid') else 'Documentation only',snapshot=DAY)

def datasets(meta,items):
    # Only rewrite the final page(s), with exactly the same original rows.
    stats=meta['stats']
    prev=stats['datasetSources'].get('public',0)
    rows=[r for r in items if r['kind']=='dataset' and not r.get('existing')]
    if not prev and not rows:return
    n=stats['added']['datasets']-prev
    path=dest/'datasets.js'
    lines=path.read_bytes().splitlines(keepends=True)
    if len(lines)!=len(meta['checksums'])+2:raise ValueError('Unexpected dataset packet')
    tail=[]
    first=n//BATCH
    for i in range(first,len(meta['checksums'])):
        encoded=lines[i+1].strip()[1:-2]
        if hashlib.sha256(encoded).hexdigest()!=meta['checksums'][i]:raise ValueError('Stale packet')
        tail.extend(decode(encoded))
    cut=n%BATCH
    if [s[0] for s in tail[cut:]]!=[r['id'] for r in rows[:prev]]:raise ValueError('Never move a public dataset')
    tail=tail[:cut]
    labels=bytearray(base64.b64decode(meta['labels']))[:n]
    meta['groups']=[g for g in meta['groups'] if g[1]!='public']
    for r in rows:
        r['datasetPosition']=stats['original']['datasets']+len(labels)
        tail.append([r['id'],r['title'],r.get('asof',''),r['provider'],r.get('license',''),r.get('format',''),r['url'],r['summary'],r['key']+' '+r['aliases'],r['access']])
        labels.append(list(TOPICS).index(r['topic'])*4+len(labels)%4)
        meta['groups'].append([stats['original']['datasets']+len(labels),'public',r['country'],DAY])
    meta['labels']=base64.b64encode(labels).decode()
    pages=[zip64(tail[i:i+BATCH]) for i in range(0,len(tail),BATCH)]
    meta['checksums'][first:]=[hashlib.sha256(c.encode()).hexdigest() for c in pages]
    out=b''.join(lines[:first+1])+''.join('"'+c+'",\n' for c in pages).encode()+b'];\n'
    stats['datasetSources']['public']=len(rows)
    stats['added']['datasets']=len(labels)
    stats['datasets']+=len(rows)-prev
    stats.update(datasetPackBytes=len(out),pages=len(meta['checksums']))
    if out!=b''.join(lines):
        path.with_suffix('.js.part').write_bytes(out)
        path.with_suffix('.js.part').replace(path)

def sync(meta,head):
    items=read()
    plans=load_json(STORE/'trials.json')
    checks=load_json(STORE/'browser-checks.json')
    for r in items:
        url=checks['passed'].get(r['id'])
        if url and url==plans.get(r['id'],{}).get('url'):
            r['browserCheck']=checks['date']
    services=decode(meta['services'])
    old=[a['id'] for a in services if a['lane']=='public_sources']
    if old and [a['id'] for a in services[-len(old):]]!=old:raise ValueError('API tail moved')
    base=services[:len(services)-len(old)]
    positions={sid:i for i,sid in enumerate([r[0] for r in head]+[r['id'] for r in base])}
    for alias,target in MERGED.items():
        if target not in positions:raise ValueError(target)
        meta['suppressed']['s'][str(positions[alias])]=target
    for sid in HELD:
        meta['suppressed']['s'][str(positions[sid])]='held'
    new=[]
    for r in items:
        if r.get('existing'):
            if r['id'] not in positions or str(positions[r['id']]) in meta['suppressed']['s']:
                raise ValueError('Existing API mismatch '+r['id'])
        elif r['id'] in positions:raise ValueError('Duplicate listing '+r['id'])
        elif r['kind']=='api':new.append(api(r,plans.get(r['id'],{})))
    if [r['id'] for r in new[:len(old)]]!=old:raise ValueError('Never renumber API links')
    for k,v in plans.items():
        card=next(r for r in items if r['id']==k)
        if card['access']!='No API key required' or card['kind']!='api' or card['operations'][0]['method']!='GET' or v['url']!=card.get('checkedURL') or v['format'] not in ('json','xml','csv'):
            raise ValueError('No approved public GET '+k)
    meta['services']=zip64(base+new)
    stats=meta['stats']
    stats['apiSources']['public_sources']=len(new)
    stats['added']['apis']=len(base)+len(new)
    stats['excluded']['coreAPIs']=len(meta['suppressed']['s'])
    stats['apis']=len(positions)+len(new)-len(meta['suppressed']['s'])
    stats['scope']='Searchable API listings, including references. A prepared request is not proof of uptime.'
    datasets(meta,items)
    file=dest/'expansion.json'
    if file.read_text()!=js(meta):
        file.with_suffix('.json.part').write_text(js(meta))
        file.with_suffix('.json.part').replace(file)
    return items

def listing_updates():
    updates=load_json(here/'evidence'/'regional_recovery.json')
    recovered=load_json(here/'evidence'/'verified_documentation.json')
    for key,value in recovered.items():
        if key in updates or key in HELD:raise ValueError('Overlapping listing upgrade '+key)
        updates[key]={k:value[k] for k in ('purpose','access','url') if value.get(k)}
    batch=load_json(here/'evidence'/'followup.json')
    batch['proof'].update(load_json(here/'evidence'/'second.json')['proof'])
    for key,value in batch['proof'].items():
        if key in HELD or key in MERGED:raise ValueError('Inactive follow-up '+key)
        if key.startswith('world-'):continue
        updates[key]={k:value[k] for k in ('purpose','url') if value.get(k)}
        if value.get('access') in ACCESS_UPDATES:
            updates[key]['access']=value['access']
    return updates

def export(meta,block,items):
    """Reconcile visible rows before packing evidence. Use the built tester register."""
    from expansion.export import all_apis
    approved=load_json(STORE/'trials.json')
    regional=listing_updates()
    index={r['id']:r for r in items if r['kind']=='api' or r.get('existing')}
    path=dest/'Searchable-APIs.csv.gz'
    columns=API_COLUMNS
    buf=io.StringIO(newline='')
    writer=csv.writer(buf)
    writer.writerow(columns)
    seen=set()
    for row in all_apis(meta,block):
        if row[0] in seen:raise ValueError('Duplicate '+row[0])
        seen.add(row[0])
        r=index.get(row[0])
        if r:
            row[1:7]=[r[k] for k in ('title','provider','country','topic','summary','access')]
            row[11]=r['url']
            row[13]=r.get('extra') or r['url']
            op=next(iter(r['operations']),{})
            row[7]=op.get('method','')
            row[8]=r.get('checkedURL') or r.get('endpoint','')
            for idx,name in ((9,'inputs'),(10,'outputs')):
                row[idx]=', '.join(x[0] if isinstance(x,list) else x for x in op.get(name,[]))
            row[12]=''
            row[14]=DAY
            row[15]=('Unverified request template' if r['providerNote'].get('contract') else
                     'Prepared public GET' if row[0] in approved else
                     'Saved example only' if r.get('sample') else 'Access reference' if r['kind']=='restricted' else 'Documentation only')
        if row[0] in regional:
            saved=regional[row[0]]
            row[5]=saved.get('purpose') or row[5]
            row[6]=saved.get('access') or row[6]
            row[11]=saved['url']
            if saved.get('access')=='Service unavailable':
                row[7:11]=['','','','']
                row[12]=''
                row[13]=saved['url']
                row[15]='Archived reference'
        row[-1]=row[-1].replace('localhost:8766','localhost:8777')
        writer.writerow(map(safe,row))
    if len(seen)!=meta['stats']['apis'] or set(index)-seen:raise ValueError('Wrong export count')
    data=buf.getvalue().encode('utf-8-sig')
    if not path.exists() or gzip.decompress(path.read_bytes())!=data:
        path.with_suffix('.part').write_bytes(gzip.compress(data,mtime=0))
        path.with_suffix('.part').replace(path)

    return seen
