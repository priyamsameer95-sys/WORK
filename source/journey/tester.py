"""Catalog compiler for public data requests and complete coverage reporting."""
from collections import Counter
from urllib.parse import urlsplit,parse_qsl
import csv,re,json
from serve import check_url
from request_rules import prepare_plan,render
from community_routes import community_route,community_exceptions
from directory_routes import directory_route,directory_reason
from registry_routes import registry_route,registry_exceptions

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

def compile_requests(block,head,choices,dest,gaps=None):
    if gaps is None:gaps={}
    # Originals remain independently pinned in approved-routes.json.
    register=[]
    for start in range(0,len(head),32):
        for pos,r in enumerate(block('s'+str(start//32)),start):
            sid=r['service_id']
            fixed=sid in choices
            group=choices.get(sid) if fixed else expand(r,block)
            normalized=[]
            for obj in group:
                rec=dict(obj)
                if fixed:
                    rec.update(fields=original_fields(r,rec['url']),format='json',evidence='Original example')
                rec.setdefault('format','json')
                rec.setdefault('label','')
                rec.setdefault('n',None)
                try:
                    assert r['access'] in ANON and r.get('method')!='POST' and rec.get('method','GET')=='GET' and sid not in exceptions()
                    check_url(rec['url'])
                    plan=prepare_plan(rec)
                    assert render(plan,{})==rec['url']
                except Exception as ex:raise ValueError(f'{sid}: {ex}') from ex
                normalized.append(plan)
            if normalized:choices[sid]=normalized
            fields=sorted({f['key']for opt in normalized for f in opt['fields']})
            labels={v['label'] for v in normalized if v['label']}
            editable=bool(fields or len(labels)>1)
            manual=r['access'] in ANON and r['family'] in ('community','registry') and r.get('method')!='POST' and sid not in exceptions()
            mode='Editable' if editable else 'Fixed GET' if normalized else 'Browser only' if manual else 'Provider'
            if not normalized and r['access'] in ANON:gaps[sid]='manual' if manual else reason(r)
            def safe(x):
                if isinstance(x,str) and x.lstrip().startswith(('=','+','-','@')):return "'"+x
                return x
            register.append([safe(v) for v in [sid,r['service'],r['access'],mode,
                normalized[0]['format'] if normalized else '',len(normalized),', '.join(fields),
                normalized[0].get('evidence','') if normalized else reason(r),
                r.get('docs_url') or r.get('source_url') or '',f'http://localhost:8766/#q=API&view=s&id={pos}']])
    with (dest/'Tester-coverage.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['ID','Listing','Catalog access','Tester','Format','Presets','Editable parameters','Basis or gap','Source','Guide'])
        writer.writerows(register)
    tally=Counter(r[3] for r in register)
    coverage={'modes':dict(tally),'formats':dict(Counter(r[4] for r in register if r[4])),
              'inputs':sum(bool(r[6]) for r in register),
              'by_access':{k:dict(Counter(r[3]for r in register if r[2]==k)) for k in ANON}}
    print('Tester coverage',coverage)
    (dest/'requests.json').write_text(json.dumps(choices,ensure_ascii=False,separators=(',',':')))
    return coverage

