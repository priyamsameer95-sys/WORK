"""Publish independent, live-checked public catalog APIs.

Metadata adapted from Dateno's data portals registry under CC BY 4.0.
https://github.com/datenoio/dataportals-registry
https://creativecommons.org/licenses/by/4.0/
Uses the registry's announced API paths and the API maintainers' public read
contracts. No arbitrary URL input, redirects, credentials or file downloads.
Run python3 -B expansion/global_v3.py from source/journey. Snapshots are
checkpointed atomically and revalidation may change the set of successes.
"""
import concurrent.futures, collections, csv, datetime, gzip, json, re, sys
import hashlib, time, unicodedata, urllib.request, shutil
from pathlib import Path
from urllib.parse import urlsplit

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from serve import check_url, resolve, decode, curl, Problem

OUT=HERE/'global_v3.jsonl.gz'
REV='ef6843e569e0765dd3eda3367d67b75f3dd4aaf8'
REG='https://raw.githubusercontent.com/datenoio/dataportals-registry/'+REV+'/data/datasets/full.jsonl'
PROTOCOLS={
    'geonode':('https://docs.geonode.org/projects/v4/en/4.4.0/devel/api/V2/index.html',
            'page=1&page_size=1',
            'page is the one-based page number. page_size limits the number of map datasets on each page.',
            'JSON with a datasets list. Look for map layer identifiers and titles. Details and available downloads depend on the publisher.'),
    'nada':('https://ihsn.github.io/nada-api-redoc/catalog/',
            'page=1&ps=1',
            'page selects the page, starting at 1. ps limits the number of survey records.',
            'JSON with result.rows containing study metadata. Underlying microdata can require a separate access request.'),
    'ckan':('https://docs.ckan.org/en/2.12/api/#ckan.logic.action.get.package_search',
            'q=%2A%3A%2A&rows=1&start=0',
            'q is a search phrase. The default *:* matches all datasets. rows limits results and start skips that many matches.',
            'JSON containing result.count and result.results. Each item describes a dataset and may link to downloadable resources.'),
    'dataverse':('https://guides.dataverse.org/en/latest/api/search.html',
            'q=%2A&type=dataset&per_page=1&start=0',
            'q is a search phrase. Use * to match everything. type selects datasets. per_page controls page size and start is the zero-based offset.',
            'JSON with data.total_count and data.items, including names and persistent identifiers where supplied.'),
    'opendatasoft':('https://help.opendatasoft.com/apis/ods-explore-v2/',
            'limit=1&offset=0',
            'limit controls how many dataset entries to return. offset skips that many matches, starting from zero.',
            'JSON with total_count and results. Use a dataset_id to open a specific collection on the portal.'),
    'oai-pmh':('https://www.openarchives.org/OAI/openarchivesprotocol.html',
            'verb=ListMetadataFormats',
            'Choose the read-only verb ListMetadataFormats to list supported metadata formats or Identify for repository information.',
            'OAI-PMH XML with format prefixes, schemas and namespaces. Identify returns repository details instead.'),
}
DAY=datetime.datetime.now(datetime.timezone.utc).date().isoformat()

def clean(s):return ' '.join((s or '').split())
def key(s):return re.sub(r'[\W_]+','',unicodedata.normalize('NFKC',s).casefold())
def host(u):return (urlsplit(u).hostname or '').lower().removeprefix('www.')
def existing():
    prior=set()
    with gzip.open(HERE.parents[2]/'Searchable-APIs.csv.gz','rt',encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            if row['id'].startswith('world-v3-'):continue
            for k in ('documentation','source','url_or_example'):
                if row[k].startswith('https://'):prior.add(host(row[k]))
    return prior

def example(ep):
    kind=ep.get('type')
    raw=ep.get('url') or ''
    if not raw.startswith('https://') or not raw.isascii() or len(raw)>220:return
    u=urlsplit(raw)
    if u.fragment or u.query and not re.fullmatch(r'verb=(?:Identify|ListMetadataFormats)',u.query):return
    if '..' in u.path or not re.fullmatch('[a-zA-Z0-9._/-]+',u.path):return
    base=raw.partition('?')[0].rstrip('/')
    if kind=='ckan:package-search' and base.endswith('/api/3/action/package_search'):p='ckan'
    elif kind=='dataverseapi' and base.endswith('/api/search'):p='dataverse'
    elif kind in ('opendatasoft:explore','opendatasoft:v2.1','opendatasoftapi'):
        if base.endswith('/api'):base+='/explore/v2.1/catalog/datasets'
        if not base.endswith('/api/explore/v2.1/catalog/datasets'):return
        p='opendatasoft'
    elif kind=='geonode:datasets' and base.endswith('/api/v2/datasets'):
        p='geonode';base=raw.partition('?')[0]
    elif kind=='nada:catalog-search' and base.endswith('/api/catalog/search'):
        p='nada'
    elif kind=='oaipmh20' and re.search('oai',u.path,re.I):
        p='oai-pmh'
        base=raw.partition('?')[0]
    else:return
    url=base+'?'+PROTOCOLS[p][1]
    check_url(url)
    return p,url

def candidates(extra=False):
    grouped=collections.defaultdict(list)
    ignore=existing()
    done=set()
    with urllib.request.urlopen(REG,timeout=55) as source:
        for line in source:
            item=json.loads(line)
            if not item.get('api') or item.get('api_status')!='active' or 'open' not in item.get('access_mode',[]):continue
            owner=item.get('owner') or {}
            scope=(owner.get('location') or {}).get('country') or {}
            country=scope.get('name')
            ref=(item.get('link') or '').strip()
            if not country or country in ('Unknown','World','Multinational') or not ref.startswith('https://'):continue
            institution=clean(owner.get('name'))
            portal=clean(item.get('name'))
            if not institution or not portal or key(institution) in ('unknown','notspecified','na','other','none','unspecified','private'):continue
            if re.search(r'\b(test|sandbox|demo|development|staging|example|localhost|backup|dev)\b',portal+' '+ref,re.I):continue
            if not (3<len(portal)<180 and 3<len(institution)<210) or '@' in institution:continue
            for ep in item.get('endpoints',[]):
                try:
                    ex=example(ep)
                    if not ex:continue
                    protocol,url=ex
                    if extra != (protocol in ('geonode','nada')):continue
                    h=host(url)
                    if h!=host(ref) or h in ignore or h in done or not check_url(ref):continue
                except (Problem,ValueError):continue
                providerkey=(country,key(institution))
                if providerkey in done or key(portal) in done:continue
                done.update((providerkey,h,key(portal)))
                country={'United States of America':'United States','UK':'United Kingdom','Czech Republic':'Czechia','South Korea':'South Korea','Russian Federation':'Russia'}.get(country,country)
                grouped[country].append((protocol,url,ref,country,institution,portal))
                break
    priority=sorted(grouped,key=lambda c:(len(grouped[c]),c))
    print('Candidates',sum(map(len,grouped.values())),len(grouped),'countries, India',len(grouped['India']),flush=True)
    yield from grouped.pop('India',[])
    for i in range(max(map(len,grouped.values()),default=0)):
        for c in priority:
            if i<len(grouped.get(c,())):yield grouped[c][i]

def verify(candidate):
    p,url,ref,country,provider,name=candidate
    fmt='xml' if p=='oai-pmh' else 'json'
    try:
        h=check_url(url)
        headers={'Accept':'application/xml, text/xml, */*'} if fmt=='xml' else {}
        status,data=decode(*curl(url,h,resolve(h),headers),fmt)
        if p=='geonode':
            ok=len(data['datasets'])==1 and data['datasets'][0].get('title')
        elif p=='nada':
            ok=len(data['result']['rows'])==1 and isinstance(data['result']['rows'][0],dict)
        elif p=='ckan':
            ok=data['success'] is True and data['result']['count']>0 and len(data['result']['results'])==1 and data['result']['results'][0]['id']
        elif p=='dataverse':
            ok=data['status']=='OK' and data['data']['total_count']>0 and len(data['data']['items'])==1 and data['data']['items'][0].get('type')=='dataset'
        elif p=='opendatasoft':
            ok=data['total_count']>0 and len(data['results'])==1 and data['results'][0]['dataset_id']
        else:
            ok=('<OAI-PMH' in data and '<ListMetadataFormats' in data and '<metadataPrefix>' in data and '<error' not in data and '<!DOCTYPE' not in data and '<!ENTITY' not in data)
        if not ok:return
    except (Problem,KeyError,TypeError,IndexError,ValueError,OSError,AttributeError):return
    manual,_,inputs,outputs=PROTOCOLS[p]
    if p=='oai-pmh':
        service='Repository metadata'
        description=f'Inspect {name} in {country}. Check its supported metadata formats before connecting a library search or citation tool.'
        topic='books'
    elif p=='geonode':
        service='Geospatial dataset search'
        description=f'Browse map layers on {name} in {country}. Check each layer’s scope and publisher before using it in a map.'
        topic='geography'
    elif p=='nada':
        service='Survey catalog'
        description=f'Browse study descriptions from {name} in {country}. Compare survey coverage and dates before requesting microdata.'
        topic='statistics'
    else:
        service='Dataset search'
        description=f'Browse published datasets from {name} in {country}. Use the catalog to locate a collection and check its resources before downloading.'
        topic='data'
    return dict(id='world-v3-'+hashlib.sha256(h.encode()).hexdigest()[:14],
        name=name+' · '+service,provider=provider,country=country,topic=topic,
        description=description,docs=ref,url=url,spec=manual,source=ref,
        updated=DAY,license='',auth='No key',method='GET',inputs=inputs,outputs=outputs,
        protocol=p,format=fmt,verification='HTTP '+str(status)+' · '+fmt.upper()+' service response checked '+DAY)

def save(records,output=OUT):
    if not records:return
    blob=gzip.compress(b''.join((json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n').encode('utf8') for r in sorted(records,key=lambda r:r['id'])),mtime=0)
    if len(blob)>2500000 or shutil.disk_usage(HERE).free-len(blob)<100*1024**2:raise RuntimeError('Storage limit reached.')
    tmp=output.with_name(output.name+'.writing.part')
    tmp.write_bytes(blob); tmp.replace(output)

def main(seconds=275,extra=False):
    start=time.monotonic()
    todo=iter(candidates(extra))
    staging=OUT.with_name('global_v3.'+('extra' if extra else 'primary')+'.part')
    hits=[]
    n=0
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        pending={pool.submit(verify,c) for _,c in zip(range(12),todo)}
        while pending:
            done,pending=concurrent.futures.wait(pending,return_when=concurrent.futures.FIRST_COMPLETED)
            for f in done:
                found=f.result();n+=1
                if found:hits.append(found)
                if n%100==0 or n==40:
                    save(hits,staging)
                    print('Checked',n,'accepted',len(hits),'countries',len(set(x['country'] for x in hits)),'India',sum(x['country']=='India' for x in hits),'seconds',round(time.monotonic()-start),flush=True)
                if time.monotonic()-start<seconds:
                    c=next(todo,None)
                    if c:pending.add(pool.submit(verify,c))
    save(hits,staging)
    print('Accepted',len(hits),'of',n,'protocols',collections.Counter(x['protocol'] for x in hits),flush=True)

    return hits
COUNTRY_NAMES={
    'Niger (the)':'Niger','Republic of North Macedonia':'North Macedonia',
    'Republica Dominicana':'Dominican Republic','Turkey':'Türkiye',
    'Venezuela (Bolivarian Republic of)':'Venezuela','European Union':'Europe',
}
def finalize(rows):
    """Choose a single successful contract per host, organization and place."""
    policy=['ckan','dataverse','opendatasoft','nada','geonode','oai-pmh']
    sources=existing()
    extra_india=HERE/'india_v3.jsonl.gz'
    if extra_india.exists():
        with gzip.open(extra_india) as source:
            for line in source:
                row=json.loads(line)
                sources.update(host(row.get(k) or '') for k in ('url','docs','source'))
    seen=set()
    records=[]
    for r in sorted(rows,key=lambda v:(policy.index(v['protocol']),v['id'])):
        old=r['country']
        region='Syria' if old.startswith('Syrian Arab Republic') else COUNTRY_NAMES.get(old,old)
        r['country']=region
        r['description']=r['description'].replace(' in '+old+'.',' in '+region+'.')
        h=host(r['url'])
        if h in sources or h.endswith('akvotest.org'):continue
        if any(c in r['provider']+r['name'] for c in '<>'):continue
        keys=[('organization',key(r['provider']),region),('host',h),('title',key(r['name']))]
        if any(k in seen for k in keys):continue
        seen.update(keys)
        r['metadata_source']=REG
        r['metadata_credit']='Dateno Data Portals Registry · CC BY 4.0 · adapted labels and verified public reads'
        records.append(r)
    if len(records)<1:raise ValueError('No validated services')
    for f in ('id','url','docs','name'):
        assert len({key(r[f]) for r in records})==len(records),f
    save(records)
    print('Published',len(records),'countries/regions',len({r['country'] for r in records}),
          collections.Counter(r['country'] for r in records).most_common(10),
          collections.Counter(r['protocol'] for r in records))
    return records

if __name__=='__main__':
    if '--extra' in sys.argv:main(105,True)
    else:finalize(main()+main(105,True))
