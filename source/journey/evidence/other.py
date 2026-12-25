"""Rebuild the government, registry and institutional evidence snapshot offline.
Usage: python3 other.py work/ci-other
Requires the documented private source cache. Never updates the deployed evidence file.
"""
import collections, csv, gzip, hashlib, html, io, json, re, subprocess, sys, zipfile
import urllib.parse as up
from html.parser import HTMLParser
from functools import lru_cache
from itertools import islice
from urllib.parse import urlsplit
import yaml
import collect  # Same URL validator used by the offline cache importer.
from pathlib import Path

if __name__ != '__main__' or len(sys.argv) != 2:
    raise SystemExit('Usage: python3 other.py work/ci-other')

out=Path(sys.argv[1]).resolve()
repo=Path(__file__).resolve().parents[3]
cache=out/'public-docs'
rows=[r for r in csv.DictReader(gzip.open(repo/'Searchable-APIs.csv.gz','rt',encoding='utf-8-sig')) if not r['id'].startswith(('kr-','community-','world-'))]
archive='https://codeload.github.com/DigitalIndiaArchiver/apisetuarchive/zip/e047d1923a20c9c161817acb6e7edbc826159436'

def refs(r):
    if r['id'].startswith('in-setu-'):return [archive]
    sp=r['specification']
    specs=json.loads(sp) if sp.startswith('[') else [sp]
    if r['id'].startswith('cdr-'):specs.append(r['source'])
    if r['id'].startswith('fr-') and r['documentation']==r['source']:return specs
    return specs+[r['documentation']]

def path(url):return cache/hashlib.sha256(up.urldefrag(url).url.encode()).hexdigest()

index='https://raw.githubusercontent.com/co-cddo/api-catalogue/main/data/catalogue.csv'

def normal(s):return re.sub('[^a-z0-9]','',s.casefold())
uk=list(csv.DictReader(io.StringIO(gzip.decompress(path(index).read_bytes()).decode('utf-8-sig'))))
csv.field_size_limit(5000000)
fr=list(csv.DictReader((out.parent/'fr.csv').open('r'),delimiter=';'))

def matchUk(row):
    candidates=[r for r in uk if normal(r['name'])==normal(row['title'])]
    if not candidates:candidates=[r for r in uk if r['documentation']==row['documentation']]
    if len(candidates)>1:candidates=[r for r in candidates if r['url']==row['url_or_example']]
    return candidates[0] if len(candidates)==1 else {}

def matchFr(row):
    u=row['source']
    return next((r for r in fr if r['url']==u),{})

# Protocol details explain a standard and do not imply a successful call.

def enrich(k,r,a,read,why,names,clean,pdf):
    p=r['url_or_example'].lower()
    doc=r['documentation']
    raw=read(doc)
    t=raw.decode('utf8','replace') if not raw.startswith(b'%PDF') else ''
    # A shared manual can span many services. Only show the headings of the
    # matching section. The eight Chennai services use one shared documentation.
    if k.startswith('in-reclaim-') and a['status']!='spec':
        a.pop('topics',None)
        a.update(status='snapshot',reason='Saved public request and route description.',date=r['snapshot'])
    def extract(info,**fields):
        a.update(url=doc,date=why(doc)['date'],reason=info,status='docs',**fields)
    if k in ('api-0079','api-0081','api-0082'):
        vars=names(html.unescape(s) for s in re.findall(r'<input type="checkbox" name="(?:varch|avar|dvar)\d+" value="([^"]+)"',t))
        if vars:extract('Variable names from the ERDDAP selection form.',outputs=vars)
    if k in ('api-0145','api-0157'):
        layers=[[f'Layer {n}',clean(s)] for n,s in re.findall(r'href=".*?/MapServer/(\d+)"[^>]*>([^<]+)',t) if clean(s)]
        if layers:extract('Published ArcGIS layers.',concepts=layers)
    if k in ('api-0231','api-0232','api-0233','api-0234','api-0235'):
        fields=names(re.findall(r'"([\w_]+)"\s*:',t))
        if fields:extract('Field names from the tax authority’s published example.',inputs=fields[:2],outputs=fields[2:])
    if k=='api-0353' and '"links"' in t and '"rel"' in t:
        extract('Linked Data Register landing document.',outputs=['links','links[].rel','links[].href','links[].type','links[].title'])
    if k=='api-0073' and 'Ministry of Statistics' in t:a['extra']=r['source']
    if k=='api-0401' and 'List of APIs' in t:
        names0=names(re.findall(r'<a [^>]*href="/assets/APIs/[^"]+"[^>]*>([^<]+)</a>',t))
        if names0:extract('Entries in the government API catalogue.',topics=names0[:8])
    if k.startswith('api-') and not r['method']:
        a['concepts']=[['Find',r['summary']],['Access',r['inputs'] or r['access']],['Publisher',r['provider']]]
        if k=='api-0329':a['concepts'][1][0]='Operations'
        if k=='api-0282':a['concepts'][1][0]='File selection'
        if k=='api-0309':a['concepts'][1][0]='Discovery'
        if k=='api-0334':a.pop('topics',None)
    if k=='api-0085' and 'government' in t.lower() and 'GIS' in t:
        extract('Published GIS access FAQ.',note='The service is intended for government organisations in India.')
    if k in ('api-0067','api-0068','api-0080') and 'wms' in t.lower() and 'getmap' in t.lower():
        extract('Service type and map operation from Bhuvan.',concepts=[['Capabilities','Read the list of available map layers.'],['GetMap','Request an image for a chosen area and map layer.']])
    if a['status']!='catalog':return
    def protocol(name,ref,how,fields=()):
        # The provider may implement only a subset of parameters and fields.
        a.update(status='protocol',extra=ref,reason='Shared '+name+' documentation matched to the listed example.',note=how)
        if fields:a['outputs']=list(fields)
    if '/api/explore/v2.1/catalog/datasets/' in p and '/records' in p:
        protocol('Explore v2.1','https://help.opendatasoft.com/apis/ods-explore-v2/','The records route returns rows from a selected dataset. Columns vary by publisher.',['total_count','results'])
    elif '/api/3/action/' in p:
        op=p.split('/action/')[1].split('?')[0].strip('/')
        fields={'package_search':['success','result.count','result.results'],'package_show':['success','result.id','result.title','result.resources'],'package_list':['success','result'],'datastore_search':['success','result.records','result.fields','result.total']}.get(op)
        if fields:protocol('CKAN','https://docs.ckan.org/en/2.12/api/','Check the publisher’s CKAN version before using these standard fields.',fields)
    elif 'service=wms' in p and 'getcapabilities' in p:
        protocol('WMS','https://www.ogc.org/standards/wms/','Read supported layer names and coordinate systems in the service description before requesting an image.',['Service','Capability','Layer'])
    elif 'service=wfs' in p and 'getcapabilities' in p:
        protocol('WFS','https://www.ogc.org/standards/wfs/','Check which geographic features and output formats the service advertises before downloading data.',['FeatureTypeList','FeatureType','Name'])
    elif '/sparql' in p and 'query=' in p:
        protocol('SPARQL','https://www.w3.org/TR/sparql11-protocol/','A SELECT query yields bindings for selected variables. Check supported formats and query limits.')
    elif '/rest/services/' in p and '/mapserver?' in p and 'f=json' in p:
        protocol('ArcGIS','https://developers.arcgis.com/rest/services-reference/enterprise/map-service/','Select a layer from the service description before querying features.',['mapName','layers','spatialReference','fullExtent'])
    elif 'gtfs realtime' in (r['summary']+' '+r['outputs']).lower() or 'gtfs-rt' in p or '/gtfs/' in p and 'realtime' in p:
        protocol('GTFS Realtime','https://gtfs.org/documentation/realtime/reference/','A feed contains a header and entries. Individual feeds may carry only a subset of update types.',['header','entity','entity.id'])
    elif 'sdmx' in (p+' '+r['title']).lower():
        protocol('SDMX','https://github.com/sdmx-twg/sdmx-rest','Find the series definition and dimension order before requesting observations. Verify the local SDMX version.')
    elif 'cap-au.xml' in p or 'cap-incidents.xml' in p:
        protocol('Common Alerting Protocol','https://docs.oasis-open.org/emergency/cap/v1.2/CAP-v1.2-os.html','These are alert message fields. Check the issuing authority for current warnings.',['identifier','sender','sent','status','msgType'])

def supplemental_pdf(k,a,r,pdf,why):
    src=pdf/(k+'.txt')
    if not src.exists():return
    raw=src.read_text()
    doc=r['documentation']
    def enrich(title,**fields):
        a.update(status='docs',date=why(doc)['date'],reason=title,url=doc,**fields)
    def has(fields):return all(s in raw for s in fields)
    records={
    'api-0099':('outputs',['data','monitors','locationStop','geometry','coordinates','properties','municipality']),
    'api-0143':('inputs',['countries','cities','pollutants','dataset','dateTimeStart','dateTimeEnd','aggregationType']),
    'api-0261':('outputs',['KalanDurakSayisi','HattinYonu','KoorY','BisikletAparatliMi','KoorX','EngelliMi','HatNumarasi','HatAdi','OtobusId','Yon']),
    'api-0262':('outputs',['SeferId','Aralik','BaslangicSaati','BitisSaati','Sira','TarifeId']),
    'api-0264':('outputs',['txt','apikod','periods','dimensions','entrydate']),
    'api-0296':('inputs',['series','startDate','endDate','type']),
    'api-0371':('inputs',['function','version','params','site_list','datasource']),
    'api-0382':('outputs',['display','x','y']),
    'api-0386':('outputs',['type','features','geometry','properties','id','status','published']),
    'cl-mercado-publico':('outputs',['Cantidad','FechaCreacion','Version','CodigoExterno','Nombre','CodigoEstado','FechaCierre','Descripcion']),
    'jp-boj-series':('inputs',['format','lang','db','startDate','endDate','code'])}
    if a.get('status')=='spec':return
    if k in records:
        key,fields=records[k]
        if has(fields):enrich('Field names from the published PDF guide.',**{key:fields})
    if k in ('api-0142','api-0201','api-0260') and has(['query','code','selection','filter','response','format']):
        enrich('Published PxWeb examples.',note='After finding a table, create a separate POST query using code, selection and response format. These are body elements, not catalogue filters.')
    if k=='api-0112' and has(['POST','JSON','API query']):
        enrich('Table query instructions from the CYSTAT manual.',concepts=[['Select','Choose the dimensions in the table.'],['Export','Use the API query option to obtain the URL and JSON for the table selection.'],['Repeat','Post the saved body to repeat your selection.']])
    if k=='api-0032' and has(['ETag','304','If-None-Match']):enrich('Published CAP XML integration guide.',note='For the XML file request, store the ETag and send If-None-Match next time. HTTP 304 means reuse the saved file.')
    if k=='api-0263' and has(['r030','exchangedate','cc','rate','exchangenew?json']):
        enrich('Alternative single-date route from the NBU PDF.',operations=[dict(method='GET',path='/NBUStatService/v1/statdirectory/exchangenew',title='Exchange rate for a given date',inputs=['date','valcode','json'],outputs=['r030','txt','cc','rate','exchangedate','special'])],note='The reference shows the single-date operation. The prepared request uses a separate date-range route.')

def finish(k,r,a,clean):
    for key in ['inputs','outputs','topics','note','concepts']:
        if not a.get(key):a.pop(key,None)
    # Limit evidence to the documented path, matching names rather than guessing response values.
    ops=a.get('operations',[])
    if len(ops)==1:
        op=ops[0]
        if op['path']==urlsplit(r['url_or_example']).path:
            for key in ('inputs','outputs'):
                if a.get(key) and (not op.get(key) or k.startswith('cdr-')):op[key]=a[key]
    if k.startswith('in-setu-'):
        for op in ops:
            op['inputs']=[v for v in a['inputs'] if v[0] in op['inputs']]+[v for v in op['inputs'] if v.startswith('certificateParameters.')]
            if op.get('outputs'):op['outputs']=[[v,'File format'] for v in op['outputs']]
            else:op.pop('outputs',None)
        a['outputs']=[[v,'File format'] for v in a['outputs']] if a.get('outputs') else []
        if not a['outputs']:del a['outputs']
    if not a.get('operations') and len(a.get('concepts',[]))<2:
        a.setdefault('concepts',[]).append(['Publisher',r['provider']])
        if len(a['concepts'])==1:a['concepts'].append(['Scope',r['summary'] or r['topic']])
    if not a.get('date') and r['snapshot']:a['date']=r['snapshot']

base=repo/'source/journey/evidence'
saved={**json.load(open(out.parent/'mvp/extract/enriched.json')),**json.load(open(out.parent/'mvp/extract/discovery.json'))}
prepared=json.load(open(repo/'requests.json'))
targets={r['id']:r for r in rows}

def take(xs,n):return list(islice(xs,n))

def clean(s,n=95):
    if not isinstance(s,(str,int,float)):return ''
    t=' '.join(re.sub('<[^>]*>',' ',html.unescape(str(s))).split()).strip(' -:;')
    if not t or len(t)>n or re.search(r'[\x00-\x1f<>]|https?://|[a-zA-Z0-9]{50,}|[A-Z0-9.-]+@[a-zA-Z]|[\u202a-\u202e]',t):return ''
    return t

def unique(a):return list(dict.fromkeys(k for k in a if k))

def names(a,n=24):return unique(clean(k,72) for k in a or [])[:n]

def safe(u):
    try:collect.parts(u)
    except Exception:return False
    return not re.search(r'[?&](?:user|email|auth|session|code|state)=',u,re.I)

def read(u):return gzip.decompress(path(u).read_bytes()) if path(u).is_file() else b''

def why(u):
    meta=path(u).with_suffix('.json')
    return json.loads(meta.read_bytes()) if meta.exists() else {}

def setus():
    body=read(archive)
    assert hashlib.sha256(body).hexdigest()=='3bd704a1170ac3b8c6e2c987fb9200d388d7079d73be956c21795e5284365aa8'
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        assert sum(i.file_size for i in z.infolist())<50000000
        fs={Path(f).stem:z.read(f).decode('utf8') for f in z.namelist() if '/OAS/' in f and f.endswith('.yaml') and 'in-setu-'+Path(f).stem in targets}
    assert len(fs)==244
    ruby="""require 'yaml'
require 'json'
puts JSON.generate(JSON.parse(STDIN.read).map{|k,v| [k,YAML.safe_load(v)]}.to_h)"""
    specs=json.loads(subprocess.check_output(['ruby','-e',ruby],input=json.dumps(fs).encode()))
    result={}
    for slug,data in specs.items():
        id='in-setu-'+slug
        r=targets[id]
        ops=[]
        assert data['servers'][0]['url']=='https://apisetu.gov.in/certificate/v3/'+slug
        for suffix,endpoint in data['paths'].items():
            op=endpoint.get('post',{})
            if not op or op.get('security')!=[{'clientId':[], 'apiKey':[]}]:continue
            schema=op['requestBody']['content']['application/json']['schema'];fields=schema['properties']
            if set(schema['required'])!={'txnId','format'} or not {'certificateParameters','consentArtifact'}<=set(fields) or '200' not in op['responses']:continue
            media=names(op['responses']['200'].get('content',{}))
            title=clean(op['summary'],155)
            assert title and suffix.startswith('/') and len(suffix)<98
            ops.append(dict(method='POST',path=suffix,title=title,inputs=names(fields,8)+["certificateParameters."+x for x in names(obj(fields["certificateParameters"]).get("properties",{}),12)],outputs=media or names(fields['format'].get('enum',[]))))
        assert ops
        docs=unique(o['title'] for o in ops)
        scope=', '.join(docs[:2])+(' and other documents' if len(docs)>2 else '')
        result[id]=dict(status='snapshot',date='2021-10-10',url=r['specification'],extra=r['source'],
            reason='Archived API Setu OpenAPI, matched by issuer and path. Current availability unverified.',
            purpose='Explore the archived DigiLocker contract for '+scope+'.',
            concepts=[['Issuer',r['provider']],['Document types',', '.join(docs[:5])],['Consent','Approved partners need citizen consent. Never enter personal details here.']],
            inputs=[['txnId','Required transaction UUID'],['format','Requested document format'],['certificateParameters','Issuer-specific document lookup'],['consentArtifact','Citizen consent record']],
            outputs=unique(f for o in ops for f in o['outputs']),operations=ops,
            note='Archived contract only. Check current partner access and formats with the issuer.')
    return result
tasks=json.loads((base/'other_tasks.json').read_text())
ukdraft,frdraft,workflows=tasks["uk"],tasks["fr"],tasks["workflow"]

def simple(op):
    p=op.get("path") or '';m=op.get("method") or ''
    if not p.startswith('/') or p.startswith('//') or re.search(r'[\x00-\x1f<>\\?@]|[a-f0-9]{40,}',p) or len(p)>152 or m not in ['GET','POST','PUT','PATCH','DELETE','HEAD']:return
    title=clean(op.get("summary"),86)
    if not title or title.endswith('…') or len(title.split())>11:title=p.split('/')[-1].replace('-',' ').replace('_',' ') or 'Service root'
    inputs=names(v['name'] for v in op.get("parameters",[]) if 'name' in v)
    outputs=names(f['name'] for rsp in op.get('responses',[]) if str(rsp.get('code','')).startswith('2') for f in rsp.get('fields',[]) if f.get('name'))
    return {k:v for k,v in dict(path=p,method=m,title=title,inputs=inputs,outputs=outputs).items() if v}

def archived(r):
    d=saved.get(r['id'],{})
    ops=[op for op in d.get('operations',[]) if op.get('source') and safe(op['source'])]
    if not ops:return {}
    p=up.urlsplit(r['url_or_example']).path
    ops.sort(key=lambda op: (not (len(op.get('path',''))>=2 and p.endswith(op['path'])),op.get('method')!='GET'))
    source=ops[0]['source'];items=[simple(op) for op in ops if op['source']==source];items=[x for x in items if x][:8]
    if not items:return {}
    kind=next((a['kind'] for a in d.get('sources',[]) if a['url']==source and a.get('kind')),'')
    return dict(status='snapshot',reason='Saved '+(kind+' ' if kind else '')+'operation extract.',url=source,date=r['snapshot'] or '2026-12-20',operations=items)

def cdr(r):
    d=archived(r)
    assert d and d['operations'][0]['path']=='/banking/products'
    u=r["source"]
    text=read(u).decode()
    assert all(t in text for t in ['BankingProductV6','productId','productCategory','effectiveFrom','brandName','updated-since','x-v','page-size','GET /banking/products'])
    d.update(status='protocol',url=u+'#cdr-banking-api_get-products',extra=r['documentation'],date=why(u)['date'],
        reason='Australian CDR standard and institution-specific public product route.',
        purpose='Compare public products from '+r['title']+' by category, brand and effective date.',
        inputs=[['x-v','Required version header'],['effective','Filter by when products apply'],['updated-since','Changes after this timestamp'],['brand','Select one brand'],['product-category','Filter by product class'],['page','Page number'],['page-size','Products per page']],
        outputs=[['data.products','List of products'],['productId','Identifier for a product detail lookup'],['name','Product name'],['brand','Product brand'],['productCategory','Class of banking product'],['lastUpdated','Last recorded change'],['effectiveFrom','Start of availability if supplied'],['effectiveTo','End of availability if supplied']],
        concepts=[['Institution',up.urlsplit(r['url_or_example']).hostname],['Compare','Select the same product category and effective period across institutions.']],
        note='Public product information only. The listing cannot access individual accounts.')
    return d

def directory(r):
    k=r['id'];isuk=k.startswith('uk-')
    raw=matchUk(r) if isuk else matchFr(r)
    assert raw
    date=(raw['dateUpdated'] or raw['dateAdded']) if isuk else raw['metadata_modified_at'][:10]
    d=dict(status='registry',reason='UK government API catalogue entry.' if isuk else 'French government data service entry.',url=r['source'],date=date or r['snapshot'])
    if isuk:d['extra']=index
    draft=ukdraft.get(k) or frdraft.get(k)
    if draft:
        a,b=draft
        d.update(purpose=b+'.',concepts=[['Scenario',a],['Use',b],['Publisher',r['provider']]])
    elif 'Explore API' in r['title']:
        d.update(purpose='Explore datasets from '+r['provider']+' before choosing a table to query.',concepts=[['Portal',up.urlsplit(r['url_or_example']).hostname or r['provider']],['Search','Look up catalogue entries before requesting records from a particular dataset.']])
    elif 'Risque d’inondation' in r['title']:
        _,zone,year=r['title'].split(' · ')
        d.update(purpose='Explore historical flood risk mapping in '+zone+' for '+year+'.',concepts=[['Area',zone],['Map edition',year],['Scope','Historical flood risk maps. Use current official warnings for active events.']])
    else:raise ValueError(k)
    if isuk:
        title=r['title'];code=re.search(r'\b(FHIR|SOAP|HL7 V3|EDIFACT|MESH|REST|ORD|LDAP|HSCN)\b',title)
        if code:d["concepts"].append(['Interface',code[0]])
        if r['provider']=='NHS Digital':d['note']='Verify current NHS onboarding and permitted uses. No patient information is needed for this preview.'
        elif 'dataUpdated' in raw or date:d['note']='Confirm current access and service status with '+r['provider']+'.'
    else:
        if raw['tags']:
            tags=names((s.strip() for s in re.split(r'[,;|]',raw['tags']) if len(s.strip())>=3),7)
            if tags:d['topics']=tags
        if 'Explore API' in r['title'] and '/catalog/datasets' in r['url_or_example']:
            d['inputs']=['limit','offset']
            d['outputs']=['total_count','results','dataset_id']
            d['extra']='https://help.opendatasoft.com/apis/ods-explore-v2/'
            d['reason']='French portal entry and shared Explore v2 catalogue schema.'
            d['operations']=[dict(method='GET',path=up.urlsplit(r['url_or_example']).path,title='List datasets',inputs=d['inputs'],outputs=d['outputs'])]
    return d

def obj(s):return s if isinstance(s,dict) else {}

def getops(u,raw):
    if len(raw)>3200000:return {}
    try:
        if raw.lstrip().startswith(b'{'):d=json.loads(raw)
        elif re.search(rb'(?im)^(?:openapi|swagger):',raw[:3000]) and len(raw)<600000:d=yaml.safe_load(raw)
        else:return {}
        if not obj(d).get("paths") or not (d.get('swagger') or d.get('openapi')):return {}
    except (ValueError,TypeError,RecursionError,yaml.YAMLError):return {}
    def resolve(s):
        v=obj(s)
        for _ in range(6):
            ref=v.get("$ref")
            if not isinstance(ref,str) or not ref.startswith('#/'):break
            v=d
            for part in ref[2:].split('/')[:20]:v=obj(v).get(part.replace('~1','/').replace('~0','~'),{})
            v=obj(v)
        return v
    def schema(s):
        s=resolve(s)
        return resolve(s.get('schema') or obj(obj(s.get('content')).get('application/json')).get('schema'))
    def fields(s,prefix='',level=0):
        if level>=4:return
        s=resolve(s)
        if obj(s.get('items')):yield from fields(s['items'],prefix+'[]',level+1)
        for name,v in take(obj(s.get('properties')).items(),30):
            if isinstance(name,str):
                key=prefix+'.'+name if prefix else name
                yield key
                if level<=1:yield from fields(v,key,level+1)
    ops=[]
    for p,paths in take(obj(d.get('paths')).items(),250):
        for method,q in obj(paths).items():
            if method not in ('get','post') or not isinstance(p,str) or not isinstance(q,dict):continue
            ps=[resolve(f) for burst in (paths,q) if isinstance(burst.get('parameters'),list) for f in burst['parameters'][:75]]
            ps.extend({'name':k} for k in take(fields(schema(q.get('requestBody'))),30))
            reply=next((schema(v) for k,v in obj(q.get('responses')).items() if str(k).startswith('2')),{})
            o=simple(dict(path=p,method=method.upper(),summary=q.get('summary') or q.get('operationId'),parameters=ps,responses=[dict(code=200,fields=[dict(name=k) for k in take(fields(reply),32)])]))
            if o:ops.append(o)
    return ops

def spec(r):
    urls=[u for u in refs(r) if u and safe(u)]
    p=up.urlsplit(r['url_or_example']).path
    for u in urls:
        b=read(u)
        if not b:continue
        ops=getops(u,b)
        if not ops:continue
        ops.sort(key=lambda o:(not(len(o['path'])>1 and p.endswith(o['path'])),o['method']!='GET',not bool(o.get('outputs')),not bool(o.get('inputs'))))
        return dict(status='spec',url=u,date=why(u)['date'],reason='Provider OpenAPI extract. Selected operations only.' if len(ops)>8 else 'Provider OpenAPI extract.',operations=ops[:8])
    return {}

class Headings(HTMLParser):
    def __init__(self):super().__init__();self.hrefs=[];self.tag=None;self.current=[];self.skip=False
    def handle_starttag(self,t,attrs):
        if t in ('script','style','nav','footer','aside'):self.skip=True
        elif not self.skip and t in ('h2','h3','h4'):self.current=[];self.tag=t
    def handle_endtag(self,t):
        if t in ('script','style','nav','footer','aside'):self.skip=False
        if self.tag==t:
            label=clean(" ".join(self.current),67).strip('# →¶')
            if 4<len(label)<=64 and re.search(r'(?i)\b(api|data|request|response|endpoints?|schema|methods?|parameters?|datasets?|examples?|access|features?|observations?|metadata|download|query|search|format|filter|resources?|get|post|services?|station|forecast|measurements|statistics|documentation|guides?|authentication|licence|maps?|products?)\b',label) and not re.search(r'(?i)cookie|page not found|login|forbidden|please|error|\d{3,}|@|sign in|^documentation$|^examples?$|^api documentation$|^resources?$|skip to|^services?$|^access$',label):
                self.hrefs.append(label)
            self.tag=None
    def handle_data(self,d):
        if self.tag:self.current.append(d)

def doc(r):
    u=r['documentation'];raw=read(u)
    if raw and safe(u) and b'html' in raw[:1024].lower():
        parser=Headings()
        try:parser.feed(raw[:900000].decode('utf-8','replace'))
        except Exception:return {}
        topics=unique(t for t in parser.hrefs if '�' not in t and len(t.split())<8)[:5]
        if topics:return dict(topics=topics,url=u,date=why(u)['date'],status='docs',reason='Section names extracted from the linked documentation.')
    return {}

def baseinfo(r):
    id=r['id'];a=archived(r)
    if not a:
        s=doc(r)
        if s:a=s
    if not a:
        sources=[i for i in saved.get(id,{}).get('sources',[]) if i.get('status') in ['metadata','parsed'] and safe(i.get('url',''))]
        if sources:a=dict(status='snapshot',date=r['snapshot'] or '2026-12-20',reason='Saved documentation metadata. No verified response schema.',url=sources[0]['url'])
    if not a:
        why0=why(r['documentation']).get('status','')
        label='Documentation unavailable.'
        if why0.startswith('robots_'):label='Documentation crawl restricted or robots rules unavailable.'
        if why0=='ok':label='No reliable structure extracted from the documentation.'
        if why0=='service_endpoint':label='Documentation URL also listed as a service endpoint.'
        snapshot=id.startswith('water-') or (id.startswith('in-') and not id.startswith('in-setu-')) or id.startswith('api-') and r['outputs'].startswith('[')
        a=dict(status='snapshot' if snapshot else 'catalog',reason='Saved source fields. '+label if snapshot else label,url=r['documentation'])
        if r['snapshot']:a['date']=r['snapshot']
    if not safe(a['url']):a['url']=r['source']
    p=r['summary']
    if p and not p.endswith('…') and clean(p,190):a["purpose"]=p
    if r['outputs'].startswith('['):
        try:
            fields=names(json.loads(r['outputs']))
            if fields:a["outputs"]=fields
        except ValueError:pass
    if id in prepared and prepared[id][0].get('fields'):
        a["inputs"]=[(k['key'],k['label']) for k in prepared[id][0]['fields'][:24] if clean(k.get('key')) and clean(k.get('label'))]
    elif r['url_or_example']:
        qs=up.parse_qsl(up.urlsplit(r['url_or_example']).query,keep_blank_values=True)
        a["inputs"]=names(k for k,v in qs if re.fullmatch(r'[a-zA-Z.0-9_\[\]$-]+',k))
    if 'inputs' not in a and r['inputs'] and re.fullmatch(r'[a-zA-Z_,. 0-9-]{2,200}',r['inputs']):
        a["inputs"]=names(x for x in r['inputs'].split(',') if len(x.split())==1)
    if not a.get('operations') and r['method'] and r['url_or_example'].startswith('https:') and up.urlsplit(r['url_or_example']).path and not re.search(r'(?i)\.(html|md|pdf)$|/docs/?|/swagger',up.urlsplit(r['url_or_example']).path):
        op=simple(dict(method=r['method'],path=up.urlsplit(r['url_or_example']).path,summary=r['title']))
        if op and op['path']!='/':a['operations']=[op]
    a['concepts']=[]
    for k,label in [('inputs','Start with'),('outputs','Result')]:
        t=r[k]
        if not a.get(k) and t and not t.startswith('[') and len(t)>4 and clean(t,285):a['concepts'].append([label,t])
    if r['summary'] and clean(r['summary'],190) and not a['concepts']:a['concepts'].append(['Coverage',r['summary']])
    return a

def runmain():
    facts=setus()
    for r in rows:
        key=r['id']
        if key in facts:continue
        if key.startswith('cdr-'):facts[key]=cdr(r);continue
        national=key.startswith(('uk-','fr-'))
        a=directory(r) if national else baseinfo(r)
        fresh=spec(r)
        if fresh:
            extra=a['url']
            if extra!=fresh['url']:a['extra']=extra
            a.update(fresh)
        if national and not fresh and not a.get('operations'):
            earlier=archived(r)
            if earlier:
                a.update(earlier)
                a['extra']=r['source']
        facts[key]={k:v for k,v in a.items() if v}
    for k,a in facts.items():
        r=targets[k]
        if not k.startswith(('in-setu-','uk-','fr-','cdr-')):
            enrich(k,r,a,read,why,names,clean,out/'pdf')
            supplemental_pdf(k,a,r,out/'pdf',why)
        finish(k,r,a,clean)
        if k in workflows:
            subject,first,second=workflows[k]
            a['concepts']=[['Start',first],['Next',second],['Provider',r['provider']]]
            if not a.get('purpose'):a['purpose']=first
            if len(a.get('operations',[]))==1 and not a['operations'][0].get('title'):a['operations'][0]['title']=subject
        if a.get('status')=='catalog':
            had=why(r['documentation']).get('status')
            if had=='robots_disallowed' or had=='robots_http_403':a['status']='blocked'
            if had in ('robots_unreachable','http_404','network_timeout','provider_delay','robots_cross_host','not_public_https'):a['status']='unavailable'
        if a.get('status')=='protocol' and not k.startswith('cdr-') and a.get('extra'):
            a['url'],a['extra']=a['extra'],a['url']
            a['date']='2026-12-22'
        if k.startswith('api-') and a.get('status')=='spec' and a.get('topics'):a.pop('topics',None)
        if a.get('operations') and any(x.get('title') for x in a['operations']):
            for item in a['operations']:
                if item.get('title') and not clean(item['title'],125):item.pop('title')
        if a.get('operations') and k.startswith('cdr-'):a['operations'][0]['title']='Public banking products · '+r['title']

    print('written',len(facts),collections.Counter(f['status'] for f in facts.values()),sum(len(f.get('operations',[])) for f in facts.values()))
    for k,v in facts.items():
        if not safe(v['url']):print('invalid',k)
        if v.get('date') and not re.fullmatch(r'\d{4}-\d\d-\d\d',v['date']):print('bad date',k,v['date'])
    assert set(facts)==set(targets)
    tmp=out/'other.rebuilt.json.tmp'
    tmp.write_text(json.dumps(dict(sorted(facts.items())),ensure_ascii=False,separators=(',',':'))+'\n')
    tmp.replace(out/'other.rebuilt.json')
runmain()
