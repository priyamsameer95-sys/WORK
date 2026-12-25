"""Join provider documentation to the interactive catalog by stable ID.

Builds are deterministic and never visit external services. The hosted site
fetches one compressed shard on the way to a detail. Shards are embedded in
the portable edition. Provider strings are inert data, never tester presets.
"""
import collections,csv,gzip,json,math,re,sys,urllib.parse
from pathlib import Path
from card_parts import dest,here
from merge import _store
sys.path.insert(0,str(dest))
from discovery_apis import _link

BASE=here/'evidence'
STATUSES={'docs','spec','registry','snapshot','protocol','catalog','blocked','unavailable'}
DEGRADED={'catalog','blocked','unavailable'}
SENSITIVE=re.compile(r'(?i)bearer\s+[\w.-]{8,}|(?:api[_-]?key|token|password|secret|signature|cookie)\s*[:=]\s*[\w.-]{6,}|gh[pousr]_[\w-]{25,}|(?:sk|pk)_(?:test|live)_[a-z0-9]{15,}|[\w+.-]+@[\w.-]+\.[a-z]{2,}|<\s*(?:script|img|iframe|style|svg)\b')
def clean(v,bound=340):
    if not isinstance(v,str) or SENSITIVE.search(v):return ''
    s=' '.join(re.sub(r'[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]',' ',v).split())
    return s if len(s)<=bound else ''
def fields(values):
    out={}
    for v in values or []:
        name,meaning=(v if isinstance(v,list) and len(v)==2 else (v,''))
        name=clean(name,138)
        meaning=clean(meaning)
        if name and not name.startswith(('http:','https:','<')):out[name]=meaning
    return [[k,v] if v else k for k,v in out.items()]
def validate(record,row):
    status=record['status']
    if status not in STATUSES:raise ValueError((row['id'],status))
    doc=_link(record.get('url',''))
    if not doc and status not in DEGRADED:raise ValueError((row['id'],'Missing public evidence URL',record.get('url','')[:120]))
    e={'status':status,'url':doc or _link(row['documentation'])}
    for k in ('purpose','note','reason','date','failure','protocol','provider','format','access'):
        value=clean(record.get(k),560)
        if value:e[k]=value
    for k in ('extra','request'):
        if record.get(k) and _link(record[k]):e[k]=record[k]
    for k in ('inputs','outputs','topics','concepts'):
        if isinstance(record.get(k),list) and fields(record[k]):e[k]=fields(record[k])
    for op in record.get('operations',[]):
        method=clean(op.get('method'),12).upper()
        route=clean(op.get('path'))
        if not (route.startswith('/') and not route.startswith('//') and '?' not in route and method in ('GET','POST','PUT','DELETE','PATCH','HEAD','OPTIONS')):continue
        item={'path':route,'method':method}
        if clean(op.get('title'),128):item['title']=clean(op['title'],128)
        for k in ('inputs','outputs'):
            if isinstance(op.get(k),list) and fields(op[k]):item[k]=fields(op[k])
        e.setdefault('operations',[]).append(item)
    if record.get('observed') and row['id'].startswith('world-'):
        proof=record['observed']
        if not SENSITIVE.search(json.dumps(proof,ensure_ascii=False)):e['observed']=proof
    if record.get('sample') and type(record['sample']) in (dict,list):
        sample=json.dumps(record['sample'],ensure_ascii=False,allow_nan=False)
        if len(sample)<4000 and not SENSITIVE.search(sample):e['sample']=record['sample']
    return e
def load_json(path):
    def check(pairs):
        obj=dict(pairs)
        if len(obj)!=len(pairs):raise ValueError('Duplicate evidence key in '+str(path))
        return obj
    return json.loads(path.read_bytes(),object_pairs_hook=check)
def inventory():
    with gzip.open(dest/'Searchable-APIs.csv.gz','rt',encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def ingest(rows):
    records={}
    for group in ('world','korea','community','other'):
        batch=load_json(BASE/(group+'.json'))
        if set(batch)&set(records):raise ValueError('Duplicate service across documentation sources')
        records.update(batch)
    from public_sources import read, doc, MERGED, HELD
    excluded=set(MERGED)|HELD
    items=read()
    for k in excluded:records.pop(k)
    for entry in items:
        if not entry.get('existing') and entry['kind']=='api':
            records[entry['id']]=doc(entry)
    if len(records)!=len(rows) or set(records)!={r['id'] for r in rows}:
        raise ValueError('Provider evidence and active catalog do not match')
    secondary=load_json(BASE/'archives.json')
    approved=load_json(BASE/'editorial.json')
    for k in excluded:
        approved.pop(k,None)
        secondary.pop(k,None)
    for name in ('recovered','other_rescue','community_rescue','community_final'):
        path=BASE/(name+'.json')
        if path.is_file():
            for key,record in load_json(path).items():
                if key in excluded:continue
                if key not in records:raise ValueError('Inactive recovery ID '+key)
                old=approved.get(key) or records[key]
                if key not in approved and (name=='other_rescue' or old['status'] in DEGRADED or mode(old)=='guide topics' and 'topics' in old):
                    approved[key]=record
    services=load_json(BASE/'korea_extra.json')
    if not set(services)<=set(records):raise ValueError('Inactive Korean service')
    if (set(approved)|set(secondary))-set(records):raise ValueError('Stale service in editorial additions')
    # Keep shared-protocol observations, replace the provider-specific guidance.
    for entry in items:
        k=entry['id']
        if entry.get('existing') and entry['kind']=='api':
            prior=approved.get(k,records[k])
            updated=doc(entry)
            if k.startswith('world-'):
                updated={**prior,**updated,'request':prior['request']}
            approved[k]=updated
    regional=load_json(BASE/'regional_recovery.json')
    if not set(regional)<=set(records):raise ValueError('Unmatched regional recovery')
    approved.update(regional)
    recovered=load_json(BASE/'verified_documentation.json')
    for sid,proof in recovered.items():
        if sid not in records or sid in regional or not any(proof.get(k) for k in ('operations','inputs','outputs')) or proof.get('status')!='docs':
            raise ValueError('Invalid documentation update '+sid)
        approved[sid]=proof
    refresh=load_json(BASE/'followup.json')
    checks=refresh['checks']
    if not set(refresh['proof'])<=set(checks)<=set(records):
        raise ValueError('Unmatched provider follow-up')
    approved.update(refresh['proof'])
    # Keep the original review immutable. A later check must refer to a known
    # listing and cannot silently upgrade a failed protocol read to a sample.
    revision=load_json(BASE/'second.json')
    if not set(revision['proof'])<=set(revision['checks'])<=set(checks):
        raise ValueError('Unmatched second review')
    for sid,proof in revision['proof'].items():
        if sid.startswith('world-') and not (proof.get('failure') or proof.get('observed')):
            raise ValueError('Unsubstantiated protocol update '+sid)
    approved.update(revision['proof'])
    checks.update(revision['checks'])
    result={}
    for r in rows:
        sid=r['id']
        src=records[sid]
        if sid in secondary and not (src.get('operations') or src.get('outputs') or src.get('sample')):
            src={**secondary[sid],'primaryStatus':src['status']}
        if sid in approved:src=approved[sid]
        # Documentation with only a section title doesn't establish a contract.
        # Retain a distinct, previously reviewed catalog GET when one exists.
        if mode(src) in ('catalog comparison','guide topics') and r['id'].startswith('community-') and r['method']=='GET' and r['review'].startswith(('Editable','Fixed GET')):
            target=urllib.parse.urlsplit(r['url_or_example'])
            if target.scheme=='https' and target.hostname and not target.username and not target.password:
                params=[k for k,v in urllib.parse.parse_qsl(target.query) if re.fullmatch('[A-Za-z][A-Za-z0-9_.-]{0,36}',k) and not re.search('key|pass|token|secret|auth|sign',k,re.I)]
                if params:
                    src={**src,'inputs':params,'note':(src.get('note','')+' These parameter names come from the saved Common Indices request. The provider may support additional options.').strip()}
                    src['catalogInputs']=True
        e=validate(src,r)
        if sid in checks:
            check=checks[sid]
            if (check['source'] not in {'fields','metadata','path','protocol','template','retired','parked','limited','viewer','blocked','unavailable'}
                or check['demo'] not in {'reference','unchecked','passed','failed','server','withdrawn'}
                or set(check)-{'source','demo','date','note','reference','fields'}
                or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',check['date'])
                or check.get('reference') and not _link(check['reference'])
                or check.get('note') and not clean(check['note'],560)
                or fields(check.get('fields'))!=check.get('fields',[])
                or SENSITIVE.search(json.dumps(check))):
                raise ValueError('Invalid review for '+sid)
            e['check']=check
        if sid in services:
            page=services[sid]
            if not sid.startswith('kr-') or page['url']!=e['extra']:raise ValueError('Service guide mismatch '+sid)
            functions=[]
            for op in page['operations']:
                title=clean(op.get('title'),200)
                inputs,outputs=fields(op.get('inputs')),fields(op.get('outputs'))
                if title and (inputs or outputs):
                    functions.append(dict(title=title,inputs=inputs,outputs=outputs))
            if functions:
                e.update(functions=functions,functionDate=clean(page.get('date'),10))
        if src.get('catalogInputs'):e['catalogInputs']=True
        if src.get('primaryStatus'):e['primaryStatus']=src['primaryStatus']
        result[sid]=e
    return result

def mode(e):
    if 'observed' in e:return 'provider metadata'
    if 'protocol' in e:return 'protocol explorer'
    if e.get('sample'):return 'example'
    if e.get('operations'):return 'operation explorer'
    if e.get('inputs') or e.get('outputs'):return 'field explorer'
    if e.get('concepts') or e.get('topics'):return 'guide topics'
    return 'catalog comparison'

# Match alternatives only within a catalog topic, and only when terms overlap.
# Never use a related service's fields or examples as the current service's data.
def compare(rows,records):
    stop=set('api data search information access get find free developer tools open your create based from about that public source list provides online with using service queries this into through and for about over users you use the are web all services provides global rest simple real time application available platform fast from allows check more can any one these provider offers'.split())
    def terms(r):
        return {v for v in re.findall(r'[^\W_]{3,}',(r['title']+' '+r['summary']).casefold()) if v not in stop}
    groups=collections.defaultdict(list)
    words={r['id']:terms(r) for r in rows}
    freq=collections.Counter(t for w in words.values() for t in w)
    for r in rows:
        e=records[r['id']]
        if e['status'] not in DEGRADED and mode(e)!='catalog comparison':
            groups[r['topic'].casefold()].append(r)
    for r in rows:
        sid=r['id'];e=records[sid]
        if mode(e) not in ('catalog comparison','guide topics'):continue
        scores=[]
        for other in groups[r['topic'].casefold()]:
            key=other['id']
            if sid==key or r['documentation']==other['documentation']:continue
            shared=words[sid]&words[key]
            if not shared:continue
            score=math.fsum(math.log(len(words)/freq[t]) for t in sorted(shared))/math.sqrt(len(words[key])+3)
            scores.append((score,key))
        if scores:e['related']=[v for _,v in sorted(scores,reverse=True)[:3]]

def pack(packed,keys):
    rows=inventory()
    evidence=ingest(rows)
    compare(rows,evidence)
    # 64 adjacent entries normally compress to a small, cacheable request.
    for key in list(packed):
        if re.fullmatch(r'ev\d+',key):del packed[key]
    if len(set(keys))!=len(keys) or not set(evidence).issubset(keys):raise ValueError('Invalid evidence index')
    for offset in range(0,len(keys),64):
        _store(packed,'ev'+str(offset//64),{k:evidence[k] for k in keys[offset:offset+64] if k in evidence})
    report={'total':len(evidence),'sources':collections.Counter(x['status'] for x in evidence.values()),
            'material':collections.Counter(mode(e) for e in evidence.values())}
    # A guide title or a protocol reference alone cannot demonstrate a working service.
    notes={}
    for sid,e in evidence.items():
        if e['status'] in DEGRADED:notes[sid]='Unverified listing'
        elif e.get('failure'):notes[sid]='Sample unavailable'
        elif e['status']=='snapshot':notes[sid]='Saved reference'
        elif e['status']=='registry' and not e.get('functions'):notes[sid]='Registry entry'
        elif e.get('topics') and not e.get('concepts') and mode(e)=='guide topics':notes[sid]='Guide only'
    report['coverageNotes']=notes
    print('Provider evidence', {k:v for k,v in report.items() if k!='coverageNotes'})
    return report
