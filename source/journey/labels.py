"""One versioned contract for display, exports and audits. No live network discovery."""
import re,html,base64,json,gzip,hashlib,csv,collections
from pathlib import Path
from collections import Counter
from classify import TOPICS,api_topic,dataset_topic,norm
HERE=Path(__file__).resolve().parent
ACCESS={
 'No key':'No API key required', 'API key':'API key required','Free key':'Free API key',
 'open':'Open access','open_with_account':'Account required','No key, header':'No key, header required',
 'OAuth':'OAuth required','Registration':'Registration required','Mixed':'Access varies',
 'Check access':'Check access','Unclear':'Check access','Check eligibility':'Check eligibility',
 'Restricted':'Restricted access','Shared key':'Shared key','Key recommended':'Key recommended',
 'Paid':'Paid access','Participation required':'Participation required','Self-hosted':'Self-hosted',
 'Public identifier':'Public identifier','User-Agent required':'User-Agent required',
 'Key for records':'API key for records','No key for index':'Keyless index','MCP client':'MCP client'
}
WARN={'Failed check':'Last check failed','HTTP 401':'HTTP 401','Auth conflict':'Check credentials','Protected':'Protected','Restricted or paid':'Restricted or paid','HTTP 429':'Rate limited','Side effect':'Starts a job'}
SOURCE_NAMES={'github.com':'GitHub','rapidapi.com':'RapidAPI','developers.google.com':'Google Developers','documenter.getpostman.com':'Postman','docs.microsoft.com':'Microsoft Learn','api.data.gov.in':'data.gov.in'}
PUB={'Ministry of Statistics and Programme Implementation (MoSPI)':'MoSPI','Central Ground Water Board (CGWB), Ministry of Jal Shakti, Government of India':'Central Ground Water Board','Institut national de la statistique et des études économiques (Insee)':'Insee','U.S. Geological Survey (USGS)':'USGS','Ministry of Agriculture and Farmers Welfare':'Ministry of Agriculture and Farmers Welfare'}
def plain(value):
    text=html.unescape(str(value or ''))
    text=re.sub(r'\[([^\]]+)\]\(https?://[^)]+\)',r'\1',text)
    text=re.sub(r'<(?:/?[a-zA-Z][^>]*)>|\*\*|\(\s*\)',' ',text)
    return ' '.join(text.split())
def summary(service):
    name,desc,key=service['service'],plain(service.get('data')),service.get('source_key')
    if key=='cdr':return 'Public banking products listed in Australia’s Consumer Data Right directory.'
    if key=='hub':return 'Dataset catalog in the European data portal. Access varies by resource.'
    if desc=='French API register' and 'Explore API' in name:return 'Local datasets available through the Opendatasoft Explore API.'
    if desc in ['French API register','UK public sector'] or norm(desc)==norm(name) or not desc:
        return '' # avoid presenting a source label as an API capability
    if len(desc)>130:
        lead=re.split(r'(?<=[.!?]) +',desc)[0]
        if 41<len(lead)<=130:desc=lead
        else:desc=desc[:127].rsplit(' ',1)[0].rstrip('.,:;–- ')+'…'
    return desc
def title_of(row):
    title=plain(row['service'])
    if title.startswith('Explore API v2 https://'):
        title='Explore API v2 · '+title.split('https://')[1].strip('/').split('/')[0]
    if title.startswith('Service de visualisation de données pour les Territoire à risque d’inondation (TRI)'):
        title='Risque d’inondation · '+title.split(' - ',1)[-1].replace(' - rapportage ',' · ')
    if title.endswith(' (OGD)'):title=title[:-6].strip()
    return title
def status(r):
    if 'github.com/public-apis/public-apis' in r.get('docs_url',''):return 'Directory link'
    review=r['review']
    if review in WARN: return WARN[review]
    if r.get('source_key')=='hub':return 'Data catalog'
    if r['service_id']=='community-6':return 'Network guide'
    if review=='Metadata only':return 'Metadata only'
    if review=='No confirmed call':return 'Provider link'
    if r.get('format') in {'JSON','GeoJSON','XML','CSV','SOAP XML','SDMX','CKAN JSON','JSON-stat 2.0','OData JSON'}:return r['format']
    n=r.get('op_count',0)
    if n:return str(n)+(' operation' if n==1 else ' operations')
    if r.get('method'):return 'Request details'
    return 'Provider link' if r.get('family')=='community' else 'Reference'
def pick_variant(topic,title,sid):
    t=norm(title)
    semantics={
     'weather':[(2,'rainfall|rain|precipitation'),(4,'snow|winter|arctic|ski'),(3,'rainbow')],
     'transport':[(2,'bus|buses|coach'),(1,'railways?|rail|train|metro|tube|tram'),(4,'bike|cycling|bicycle|velo|cyclable'),(3,'auto|vehicles?|cars?|road|traffic')],
     'oceans':[(2,'ship|boats?|vessel|marine traffic')], 'hazards':[(3,'flood\w*|inondation'),(1,'volcan\w*'),(4,'tornado|cyclone'),(2,'lightning|storm')],
     'energy':[(4,'solar|photovolta\w*'),(1,'wind')], 'travel':[(1,'airline\w*|airport\w*|flight\w*|aviation')],
     'space':[(1,'launch|rocket|spacex'),(2,'planets?|solar system'),(3,'satellite\w*'),(4,'telescop\w*|astronom\w*')]}
    for variant,rule in semantics.get(topic,[]):
        if re.search(r'\b('+rule+r')\b',t):return variant
    return 1+int.from_bytes(hashlib.blake2s(sid.encode(),digest_size=2).digest(),'big')%4
def access_conflict(sid):
    from tester import exceptions
    reason=exceptions().get(sid,'')
    return sid=='api-0327' or bool(reason and not reason.startswith('Image output'))

def build_labels(packed,out,routes):
    def read(k):return json.loads(gzip.decompress(base64.b64decode(packed[k])))
    from geography import build_geography
    geo=build_geography(packed)
    regions=base64.b64decode(geo['api'])
    head=read('head'); cats=read('cats')
    overrides=json.loads((HERE/'overrides.json').read_text())
    import readme_stats
    overrides[readme_stats.ID]={k:readme_stats.GUIDE[k] for k in ('title','provider','summary')}
    seen=set()
    topics=list(TOPICS)
    entries={}; rows=[]; by_topic=Counter(); by_dataset=Counter()
    counts=Counter()
    for start in range(0,len(head),32):
        for n,r in enumerate(read('s'+str(start//32)),start):
            sid=r['service_id']
            assert sid==head[n][0] and sid not in seen,sid
            seen.add(sid)
            topic,evidence,term=api_topic(r)
            patch=overrides.get(sid,{})
            assert set(patch)<=set('topic title summary variant provider region'.split()),sid
            if 'topic' in patch:topic,evidence,term=patch['topic'],'editorial',r.get('topic','')
            assert topic in TOPICS and evidence!='review',(sid,evidence)
            variant=patch.get('variant') or pick_variant(topic,r['service'],sid)
            assert type(variant)==int and variant in range(1,5)
            asset=topic+'-'+str(variant)
            title=patch.get('title') or title_of(r)
            desc=patch.get('summary') or summary(r)
            provider=plain(r.get('publisher')) or cats.get(r.get('source_key'),{}).get('name') or 'Provider unspecified'
            by=patch.get('provider') or PUB.get(provider) or SOURCE_NAMES.get(provider) or provider.removeprefix('www.')
            region=patch.get('region') or plain(r.get('area'))
            if not region and regions[n]:
                codes=[regions[n], *geo['secondary']['api'].get(str(n),[])]
                region=', '.join(geo['names'][i] for i in codes)
            live=sid in routes
            if live:
                from post_reads import reviewed_post
                assert r['access'] in ('No key','No key, header','open') and routes[sid]
                assert r.get('method')!='POST' or all(reviewed_post(item) for item in routes[sid])
            access=ACCESS[r['access']]
            if r['review']=='Auth conflict' or (r['review'] in WARN and r['access']=='No key'):access='Check access'
            if access_conflict(sid):access='Check access'
            chip=routes[sid][0]['format'].upper() if live else status(r)
            assert title and by and desc and access and chip, sid
            icon=('agency' if (r['family']=='measurement' or r.get('source_key') in ('fr','uk') or re.search(r'\b(Ministry|Government|department|government|National|MoSPI|Office|Board|Authority|Institute|INSEE|USGS|Bureau|Council)\b',by)) else
                  'link' if r['family']=='community' and ('.' in by or provider in SOURCE_NAMES) else 'provider')
            # Fixed position arrays are used only in the compressed browser index.
            entries[sid]=[topic,variant,title,by,region,desc,access,chip,icon,1 if live else 0]
            kind='Try API' if live else 'View details'
            rows.append(dict(listing_id=sid,topic=TOPICS[topic][0],topic_id=topic,artwork=asset+'.svg',title=title,provider=by,coverage=region,summary=desc,access=access,reference=chip,action=kind,review=r['review'],label_basis=evidence,matched=term,source_topic=r.get('topic',''),original_title=r['service'],source=r.get('docs_url') or r.get('source_url') or r.get('registry_url') or '',position=n))
            counts[evidence]+=1; by_topic[topic]+=1
    assert not set(overrides).difference(seen), 'Orphan overrides '+str(set(overrides)-seen)
    assert set(routes)<=seen and len(rows)==len(head)
    def safe(value):
        return "'"+value if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@','\t','\r')) else value
    with (out/'Catalog.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader()
        for row in rows:w.writerow({k:safe(v) for k,v in row.items()})
    dataset_codes=bytearray()
    # Adjacent records nearly always share an access label and delivery role.
    # End-exclusive spans allow filtering without inflating each dataset block.
    delivery=[]
    for group in range(sum(bool(re.fullmatch('d[0-9]+',k)) for k in packed)):
        records=read('d'+str(group))
        for row in records:
            topic=dataset_topic(row); by_dataset[topic]+=1
            assert row[7] in ACCESS and row[2] and row[0] in cats
            variant=hashlib.blake2b((row[0]+'|'+str(row[1])).encode(),digest_size=1).digest()[0]%4
            dataset_codes.append(topics.index(topic)*4+variant)
            labels=[ACCESS[row[7]],row[9]]
            if delivery and delivery[-1][1:]==labels:
                delivery[-1][0]+=1
            else:
                delivery.append([len(dataset_codes),*labels])
    assert len(dataset_codes)==sum(int(v['count']) for k,v in cats.items() if k not in ('fr','uk','hub','cdr'))
    digest=hashlib.sha256(dataset_codes).hexdigest()
    data={'schema':1,'geo':geo,'delivery':delivery,'topics':TOPICS,'api':entries,'datasetAccess':ACCESS,'datasetCodes':base64.b64encode(dataset_codes).decode()}
    report={'schema':1,'apis':len(entries),'datasets':len(dataset_codes),'live':len(routes),'presets':sum(map(len,routes.values())),
        'label_sources':dict(counts),'dataset_label_hash':digest,'topics':{k:{'label':TOPICS[k][0],'apis':by_topic[k],'datasets':by_dataset[k]} for k in topics}}
    print('Classified',len(rows),'APIs and',len(dataset_codes),'datasets',counts)
    return data,report
