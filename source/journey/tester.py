"""Catalog compiler for public data requests and complete coverage reporting."""
from collections import Counter
from urllib.parse import urlsplit,parse_qsl
import csv,re,json
from serve import check_url
from request_rules import prepare_plan,render
import readme_stats
from post_reads import POST_READS,POST_URLS,reviewed_post
from community_routes import community_route,community_exceptions
from directory_routes import directory_route,directory_reason
from registry_routes import registry_route,registry_exceptions

# These direct browser requests are not part of the server GET allowlist.
BROWSER_POST={'api-0100':'GP','api-0217':'id, numberOfDepartures','api-0219':'lat, lon, range','api-0257':'limit'}
ANON=('No key','No key, header','open')
def field(key,label,kind='text',**kw):
    return dict(key=key,label=label,type=kind,**kw)
def number(key,label,low,high,**kw):
    return field(key,label,'integer',min=low,max=high,**kw)

def infer(k,v):
    name=re.sub(r'[_-]+',' ',k).strip().capitalize()
    key=k.lower()
    if key in ('limit','_limit','size','page-size','pagesize','maxfeatures','$top','rows','per_page'):
        return number(k,'Rows',1,max(50,int(v or 1)))
    if key in ('offset','startrow','$skip'):return number(k,'Skip rows',0,1000000)
    if key in ('page','pagenumber','page_number'):return number(k,'Page',1,10000)
    if key in ('latitude','lat','longitude','lon','lng'):
        lat=key.startswith('lat')
        return field(k,'Latitude' if lat else 'Longitude','number',min=-90 if lat else -180,max=90 if lat else 180)
    if key in ('search','q','querytext','site_name','filters[title]'):return field(k,'Search' if k!='site_name' else 'Site name')
    if key in ('country','lang','language') and re.fullmatch('[a-zA-Z]{2,3}',v):
        return field(k,name+' code','iso')
    if key in ('time','year','date','base_year','classification_year') and re.fullmatch('[0-9]{4}',v):
        return number(k,'Year' if key in ('date','time') else name,1800,2100)
    if key in ('date','time','start','end','start_date','end_date') and re.fullmatch(r'\d{4}-\d\d-\d\d',v):
        return field(k,name,'date')
    if k.endswith('_code') or key in ('codepostal','indicator'):
        return field(k,'Postal code' if key=='codepostal' else name,'identifier')
    return None

def original_fields(r,url):
    sid=r['service_id']
    args=dict(parse_qsl(urlsplit(url).query))
    fields={k:f for k,v in args.items() if (f:=infer(k,v))}
    def add(*items):
        for item in items:fields[item['key']]=item
    if sid.startswith('water-00'):
        if r.get('variants'):
            add(field('q','Search records',optional=True,hint='Try a station or district.'),
                number('offset','Skip rows',0,1000000,optional=True,hint='Start at row 0 by default.'))
        if sid=='water-005':
            add(field('monitoring_location_id','Monitoring location','identifier',optional=True))
        if sid in ('water-006','water-007'):
            add(number('page','Page',1,10000,optional=True))
            if sid=='water-006':add(field('bss_id','Station code','identifier',optional=True))
    if sid.startswith('api-') and int(sid[4:])<=30:
        pattern=r'Optional query fields — ([a-zA-Z0-9_ ,]+)'
        match=re.search(pattern,r.get('parameters',''))
        if match:
            for k in match[1].split(', '):
                if k in args or not re.fullmatch(r'[a-z][a-z0-9_]+',k) or k=='viz_req': continue
                f=infer(k,'') or field(k,k.replace('_',' ').capitalize(),'identifier')
                f['optional']=True
                add(f)

    if sid in ('api-0091','api-0342','api-0343'):
        if 'limit' not in args:add(number('limit','Rows',1,50,optional=True))
        add(number('offset','Skip rows',0,10000,optional=True))
    if sid=='api-0092':add(number('days','Publications',1,50,path=5))
    if sid=='api-0094':add(field('date','Month','month'))
    if sid=='api-0409':add(field('start','Start date','compact'),field('end','End date','compact'))
    if sid=='community-0':
        add(number('forecast_hours','Hours',1,168),
            field('hourly','Weather variable','enum',values=['temperature_2m','relative_humidity_2m','precipitation','wind_speed_10m','cloud_cover']),
            field('timezone','Time zone','enum',values=['Asia/Kolkata','auto','GMT','Europe/London','America/New_York','Asia/Tokyo','Australia/Sydney']))
    if sid in ('community-1','api-0408'):
        add(field('countries','Country codes','country',path=2,hint='Three-letter codes, e.g. IND or IND;BRA.'))
    if sid=='community-7':add(number('post','Post ID',1,100,path=1))
    if sid=='sat-ornl':add(field('startDate','Start date','modis'),field('endDate','End date','modis'))
    if sid in ('sat-earth-search','api-0136'):
        add(field('bbox','Area','bbox',hint='West, south, east, north.'),
            field('datetime','Time interval','range',hint='UTC start and end, separated by a slash.'))
    if sid in ('api-0348','sat-dea-water'):
        add(field('bbox','Area','bbox',latFirst=sid=='api-0348',hint='South, west, north, east.' if sid=='api-0348' else 'West, south, east, north, EPSG:4326.'))
    if r.get('variants') and 'q' in fields:return [fields[k] for k in ['q','limit','offset']]
    return list(fields.values())

def expand(r,block):
    if r['access'] not in ANON:return []
    sid=r['service_id']
    if r.get('source_key')=='cdr':
        assert r['method']=='GET' and r['url'].endswith('/banking/products?page-size=3')
        assert r['headers']=={'x-v':'5','Accept':'application/json'}
        return [dict(url=r['url'],headers=r['headers'],format='json',evidence='Consumer Data Right register, public product request',
                     fields=[number('page-size','Rows',1,50),number('page','Page',1,1000,optional=True)])]
    if sid=='sat-firms':
        return [dict(url=link['url'],format='csv',fields=[],label=link['label'].replace(' CSV',''),evidence='FIRMS regional feeds') for link in r['resources'] if link['url'].endswith('.csv')]
    if r['family']=='community':plan=community_route(r)
    elif r['family']=='directory':plan=directory_route(r)
    elif r.get('source_key')=='fr':plan=registry_route(r,block)
    else:plan=None
    if not plan:return []
    if 'fields' not in plan:
        plan['fields']=[f for k,v in parse_qsl(urlsplit(plan['url']).query) if (f:=infer(k,v))]
    return [plan]

def reason(r):
    issue={
        'community-1433':'Provider hostname could not be resolved during review.',
        'community-1499':'Provider certificate could not be validated during review.',
        'api-0033':'Requires an MCP client. Use the official client setup instructions.'}
    if r['service_id'] in issue:return issue[r['service_id']]
    if r['access'] in ANON and r.get('method')=='POST':
        return {'api-0112':'A concrete table path is missing in the public example.',
          'api-0182':'The documented HTTPS operation returned HTTP 404.',
          'api-0143':'This API creates a download job and requires email delivery.',
          'api-0180':'The public result includes buyer contact details and tax identifiers.'}.get(r['service_id'],'This operation requires a taxpayer identifier. Use the provider site.')
    if r['access'] not in ANON:return 'Provider access rules apply'
    if r['family']=='directory':return directory_reason(r)
    if r['service_id'] in exceptions():return exceptions()[r['service_id']]
    if r.get('review')=='Failed check':return 'Previous provider check failed'
    if r.get('method')=='POST':return 'Requires a different request method'
    if r['family']=='community':return 'Reference link only'
    if r['access']=='open':return 'No confirmed public example in this registry record'
    return 'No confirmed compatible data request'

def exceptions():
    return {**community_exceptions,**registry_exceptions}

def compile_requests(block,head,choices,dest,gaps=None,additional=(),hidden=(),updates=None):
    from expansion.trials import curated,from_listing,parameters,editable_fixed
    from public_sources import read, load_json, STORE
    reviewed=curated()
    intake={item['id']:item for item in read() if item['kind']=='api'}
    demos=load_json(STORE/'trials.json')
    for sid in intake:
        reviewed.pop(sid,None)
        choices.pop(sid,None)
    # All listings use one validator and one route map. IDs remain stable across editions.
    def pages():
        for start in range(0,len(head),32):yield start,block('s'+str(start//32))
        yield len(head),[dict(service_id=r['id'],family='expansion',method=r.get('method'),service=r['name'],
              access=r['auth'] or 'Check access',docs_url=r['docs'],extension=r) for r in additional]
    if gaps is None:gaps={}
    # Originals remain independently pinned in approved-routes.json.
    register=[]
    for start,page in pages():
        for pos,r in enumerate(page,start):
            sid=r['service_id']
            correction=(updates or {}).get(sid,{})
            if correction.get('access'):
                r=dict(r,access=correction['access'],docs_url=correction['url'])
            fixed=sid in choices
            updated=intake.get(sid)
            if updated:
                r=dict(r,service=updated['title'],docs_url=updated['url'],
                       method=updated['operations'][0]['method'],
                       access='No key' if updated['access']=='No API key required' else updated['access'])
                group=[demos[sid]] if sid in demos else []
            elif fixed:group=choices[sid]
            elif sid in POST_READS:
                assert r['method']=='POST' and r['url']==POST_URLS[sid]
                group=[dict(option,url=r['url'],method='POST',evidence=r['docs_url'] or 'Read-only query') for option in POST_READS[sid]]
            elif sid==readme_stats.ID:group=readme_stats.requests_for(r)
            elif sid in reviewed:
                plan=reviewed.pop(sid)
                if 'fields' not in plan:plan['fields']=parameters(sid,plan['url'])
                group=[plan]
            elif 'extension' in r:group=from_listing(r['extension'])
            else:group=expand(r,block)
            normalized=[]
            for obj in group:
                rec=dict(obj)
                if fixed:
                    rec.update(fields=original_fields(r,rec['url']),format='json',evidence='Original example')
                rec.setdefault('format','json')
                rec.setdefault('label','')
                rec.setdefault('n',None)
                try:
                    assert r['access'] in ANON and sid not in exceptions()
                    assert (r.get('method')!='POST' and rec.get('method','GET')=='GET') or (sid in POST_READS and reviewed_post(rec))
                    editable_fixed(rec)
                    check_url(rec['url'])
                    plan=prepare_plan(rec)
                    assert render(plan,{})==rec['url']
                except Exception as ex:raise ValueError(f'{sid}: {ex}') from ex
                normalized.append(plan)
            if normalized:choices[sid]=normalized
            fields=sorted({f['key']for opt in normalized for f in opt['fields']})
            labels={v['label'] for v in normalized if v['label']}
            editable=bool(fields or len(labels)>1)
            manual=(not updated and r['access'] in ANON and r.get('method') in (None,'','GET') and
                    (sid not in exceptions() or exceptions()[sid].startswith('Image output')) and
                    sid not in ('api-0327','api-0218','api-0222','api-0231','api-0225','api-0198','api-0141'))
            mode='Editable' if editable else 'Fixed GET' if normalized else 'Browser only' if manual else 'Provider'
            gap='Provider reference only. No approved browser request.' if updated else reason(r)
            if updated and updated.get('check',{}).get('http')==403:
                gap='HTTP 403 during the browser-origin check. See the saved example and provider guide.'
            if not normalized and r['access'] in ANON:gaps[sid]='manual' if manual else gap
            if sid in BROWSER_POST:
                assert r.get('method')=='POST' and r['access']=='No key' and not normalized
                mode='Browser POST'
                gaps[sid]='post'
                fields=BROWSER_POST[sid].split(', ')
            def safe(x):
                if isinstance(x,str) and x.lstrip().startswith(('=','+','-','@')):return "'"+x
                return x
            title=readme_stats.GUIDE['title'] if sid==readme_stats.ID else r['service']
            register.append([safe(v) for v in [sid,title,r['access'],mode,
                normalized[0]['format'] if normalized else 'json' if mode=='Browser POST' else '',len(normalized),', '.join(fields),
                normalized[0].get('evidence','') if normalized else 'Read-only POST via browser' if mode=='Browser POST' else gap,
                r.get('docs_url') or r.get('source_url') or '',f'http://localhost:8766/#q=API&view=s&id={pos}',
                'Archived' if str(pos) in hidden or pos in hidden else 'Searchable']])
    if reviewed:raise ValueError(f'Unknown or duplicate IDs: {list(reviewed)}')
    with (dest/'Tester-coverage.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['ID','Listing','Catalog access','Tester','Format','Presets','Editable parameters','Basis or gap','Source','Guide','Visibility'])
        writer.writerows(register)
    tally=Counter(r[3] for r in register)
    coverage={'modes':dict(tally),'formats':dict(Counter(r[4] for r in register if r[4])),
              'inputs':sum(bool(r[6]) for r in register),
              'by_access':{k:dict(Counter(r[3]for r in register if r[2]==k)) for k in ANON}}
    active=[r for r in register if r[-1]=='Searchable']
    coverage['active']=dict(Counter(r[3] for r in active))
    coverage['activeByAccess']={k:dict(Counter(r[3] for r in active if r[2]==k)) for k in ANON}
    print('Tester coverage',coverage['active'],coverage['activeByAccess'])
    (dest/'requests.json').write_text(json.dumps(choices,ensure_ascii=False,separators=(',',':')))
    return coverage

