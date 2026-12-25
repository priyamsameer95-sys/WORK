"""Bind read-only, source-reviewed examples to typed inputs. No discovery at runtime."""
import json,re
from pathlib import Path
from urllib.parse import urlsplit,parse_qsl
from request_rules import RESERVED
HERE=Path(__file__).resolve().parent

def curated():
    result={}
    for name in ('doc_picks.json','keyless_v3.json'):
        file=HERE/name
        if file.exists():result.update(json.loads(file.read_text()))
    for sid,url,fields in [
        ('community-29','https://http.cat/200',[path('status','Status code',0,'enum',values=['200','201','301','400','401','403','404','418','500','503'])]),
        ('community-30','https://http.dog/200.jpg',[path('code','Status image',0,'enum',values=['200.jpg','201.jpg','400.jpg','404.jpg','418.jpg','500.jpg'])]),
        ('community-2434','https://robohash.org/India.png?size=160x160',[path('seed','Avatar name',0,'identifier'),
            dict(key='size',label='Image size',type='enum',values=['100x100','160x160','240x240','320x320'])]),
        *[('community-'+n,'https://'+host+'/200/200',[path('width','Width',0,'integer',min=64,max=640),
              path('height','Height',1,'integer',min=64,max=640)]) for n,host in [('35','placebear.com'),('36','place.dog')]]]:
        result[sid]=dict(url=url,fields=fields,format='image',evidence='https://'+urlsplit(url).hostname+'/')
    return result

def path(key,label,pos,kind='slug',**extra):
    return dict(key=key,label=label,path=pos,type=kind,**extra)

PATHS={
    'ca-valet':[path('series','Series code',2)],
    'sg-singstat':[path('table','Table code',3)],
    'learn-codewars':[path('challenge','Challenge slug',3)],
    'br-senado-admin':[path('year','Year',5,'integer',min=2008,max=2100)],
    'pe-bcrpdata':[path('series','Series code',3),path('begin','Start period',5,'identifier'),path('end','End period',6,'identifier')],
    'geo-boundaries':[path('country','Country code',3,'iso'),path('level','Boundary level',4,'enum',values=['ADM0','ADM1','ADM2','ADM3'])],
    'in-public-rto-directory':[path('state','State code',3,'iso')],
    'hk-kmb-eta':[path('stop','Stop ID',4),path('route','Route',5),path('service','Service type',6,'integer',min=1,max=100)],
    'hk-batch-stop-eta':[path('operator','Operator',4),path('stop','Stop ID',5)],
    'community-469':[path('base','Base currency',2,'iso')],
    'community-1213':[path('mount','Mount ID',2,'integer',min=1,max=99999)],
    'community-1235':[path('entry','Entry name',3)],
    'community-1325':[path('east','Easting',1,'integer',min=0,max=700000),path('north','Northing',2,'integer',min=0,max=1300000)],
    'community-2749':[path('city','City',2)],
}
def parameters(sid,url,protocol=''):
    from tester import field,infer,number
    fields=list(PATHS.get(sid,[]))
    for k,v in parse_qsl(urlsplit(url).query):
        lower=k.lower()
        if RESERVED.search(k) or lower in ('format','f','fl','wkid','benchmark','output','orderby','sort_by','direction'):continue
        if lower=='type' and protocol=='dataverse':continue
        name={'qterm':'Search','query':'Search','ps':'Rows','sok':'Search','cc':'Country code','cp':'Postal code','ins':'Additive code','sta':'Station','x':'Longitude','y':'Latitude','tru':'Settlement type','uid':'Station ID','povline':'Poverty line','treffperside':'Rows'}.get(lower,k.replace('_',' ').capitalize())
        if lower=='verb':f=field(k,'Repository request','enum',values=['ListMetadataFormats','Identify'])
        elif lower in ('ps','page_size','max','treffperside','lastnobservations'):f=number(k,'Rows',1,50)
        elif lower=='start' and v.isdigit():f=number(k,'Skip rows',0,100000)
        elif v in ('true','false'):f=field(k,name,'enum',values=['true','false'])
        elif lower=='order':f=field(k,name,'enum',values=['asc','desc'])
        elif lower=='tru':f=field(k,name,'enum',values=['total','rural','urban'])
        elif re.fullmatch(r'\d{4}-\d\d-\d\d',v):f=field(k,name,'date')
        elif lower in ('povline','x','y','radius','hours','principal','annualrate','years','km','radius_mi'):
            lo,hi={'x':(-180,180),'y':(-90,90),'hours':(1,168),'radius':(1,10000),'km':(1,200),'radius_mi':(1,100)}.get(lower,(0,1e9))
            f=field(k,name,'number',min=lo,max=hi)
        else:f=infer(k,v) or field(k,name)
        fields.append(f)
    return fields

def from_listing(r):
    sid=r['id']
    if r.get('lane')=='public_sources':return []
    if r['auth']!='No key' or r['method']!='GET' or not r.get('url'):return []
    url=r['url']
    if sid=='in-reclaim-cpi':
        if url!='https://cpi.reclaimchennai.city/api/meta':
            raise ValueError('Review Reclaim provider and sample before updating the URL')
        return [dict(label='Products and centres',url=url,format='json',evidence=r['docs'],fields=[]),
                dict(label='Daily prices',url='https://cpi.reclaimchennai.city/api/map?date=2025-07-15',
                     format='json',evidence=r['docs'],fields=[dict(key='date',label='Price date',type='date')])]
    if sid=='learn-challenges':url='https://apichallenges.com/api/challenges'
    if sid=='gb-ukhsa-dashboard':url=url.rstrip('/')+'/'
    if sid=='br-senado-admin':url=url.rsplit('/',1)[0]+'/2008'
    fmt=r.get('format') or {'science-pangaea':'xml','science-re3data':'xml','il-boi-sdmx':'csv'}.get(sid,'json')
    return [dict(url=url,format=fmt,evidence=r.get('spec') or r['docs'],fields=parameters(sid,url,r.get('protocol','')))]

def editable_fixed(p):
    """Only vary version/response values on known capabilities and ArcGIS queries."""
    from tester import field
    if p.get('fields'):return
    args=dict(parse_qsl(urlsplit(p['url']).query))
    keys={k.lower():k for k in args}
    service=args.get(keys.get('service'),'').upper()
    versions={'WFS':['1.0.0','1.1.0','2.0.0'],'WMS':['1.1.1','1.3.0']}
    if args.get('f') in ('json','pjson') and len(args)==1:
        p['fields']=[field('f','JSON style','enum',values=['json','pjson'])]
    elif service in versions and args.get(keys.get('request'),'').lower()=='getcapabilities':
        key=keys.get('version','VERSION' if 'SERVICE' in args else 'version')
        p['fields']=[field(key,'Service version','enum',values=list(dict.fromkeys(versions[service]+[args.get(key,'')])) if key in args else versions[service],optional=key not in args)]

