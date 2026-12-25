"""Collect the public metadata on the 1,181 known catalog reads, without fetching files.
Run from source/journey. Never send credentials or follow redirects. No raw responses on disk.
"""
import collections, concurrent.futures, datetime, gzip, json, re, sys, time
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl
from urllib.robotparser import RobotFileParser
import xml.etree.ElementTree as ET
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from serve import check_url, resolve, curl, decode, Problem
from expansion.global_v3 import PROTOCOLS
DAY=datetime.datetime.now(datetime.timezone.utc).date().isoformat()
AGENT='CommonIndicesMetadata/1.0 (+https://commonindices.com/)'
COLUMNS={
 'ckan':('result.count','result.results','id','title','name','num_resources'),
 'geonode':('total','datasets','pk','title','name','subtype'),
 'opendatasoft':('total_count','results','dataset_id','dataset_uid','has_records'),
 'dataverse':('data.total_count','data.items','name','global_id','type','fileCount'),
 'nada':('result.total','result.rows','id','idno','title','year_start','year_end'),
 'oai-pmh':('metadataPrefix','schema','metadataNamespace')
}
def policy(host,ip,url):
    code,res=curl('https://'+host+'/robots.txt',host,ip,{'User-Agent':AGENT,'Accept':'text/plain'})
    raw,_,trailer=res.rpartition(b'\n')
    http=trailer.partition(b'\t')[0]
    if code: raise ValueError('robots unavailable')
    if http in (b'404',b'410'): return
    if http!=b'200' or len(raw)>524288 or b'<html' in raw.lower(): raise ValueError('robots status '+http.decode()[:3])
    robot=RobotFileParser()
    robot.parse(raw.decode('utf8','replace').splitlines())
    if not robot.can_fetch(AGENT,url):raise ValueError('robots excluded')
    delay=robot.crawl_delay(AGENT) or 0
    rate=robot.request_rate(AGENT)
    if rate: delay=max(delay,rate.seconds/rate.requests)
    if delay>150:raise ValueError('long crawl delay')
    time.sleep(max(0.4,delay))
def select(data,dotted):
    for key in dotted.split('.'):
        if not isinstance(data,dict):return
        data=data.get(key)
    return data
def public_fields(p,data):
    if p=='oai-pmh':
        if '<!' in data or '<ListMetadataFormats' not in data:raise ValueError('unexpected metadata XML')
        root=ET.fromstring(data)
        entries=[]
        for entry in root.findall('.//{*}metadataFormat'):
            prefix=entry.findtext('{*}metadataPrefix') or ''
            schema=entry.findtext('{*}schema') or ''
            if not re.fullmatch(r'[\w.:+-]{1,64}',prefix):continue
            obj={'metadataPrefix':prefix}
            if re.fullmatch(r'https?://[a-zA-Z0-9_./~:%+-]{3,220}',schema):obj['schema']=schema
            entries.append(obj)
        if not entries:raise ValueError('no formats')
        return {'formats':entries[:60]}
    total,listkey,*fields=COLUMNS[p]
    rows=select(data,listkey)
    if not isinstance(rows,list) or not rows or not isinstance(rows[0],dict):raise ValueError('unexpected catalog structure')
    single=rows[0]
    record={}
    for field in fields:
        v=single.get(field)
        if isinstance(v,(int,bool)) or isinstance(v,str) and len(v)<=165 and not re.search(r'[<>{}@\\\x00-\x1f]|https?://|(?:secret|token|password)',v,re.I):
            record[field]=v
    if not record:raise ValueError('missing public fields')
    n=select(data,total)
    return {'record':record,'fields':[k for k in single if re.fullmatch(r'[a-zA-Z0-9_]{1,55}',k) and not re.search(r'(?i)secret|token|email|password|phone|key',k)][:55],**({'count':n} if type(n) is int and n>=1 else {})}
def enrich(r):
    p,url=r['protocol'],r['url']
    u=urlsplit(url)
    assert u.query==PROTOCOLS[p][1] and r['spec']==PROTOCOLS[p][0] and u.hostname.removeprefix('www.')==urlsplit(r['docs']).hostname.removeprefix('www.')
    out=dict(status='protocol',url=r['spec'],extra=r['docs'],date=r['updated'],protocol=p,
             request=url,inputs=[k for k,v in parse_qsl(u.query)],outputs=list(COLUMNS[p][:3]),reason='Shared API specification and previously checked provider request')
    try:
        host=check_url(url)
        ip=resolve(host)
        policy(host,ip,url)
        headers={'User-Agent':AGENT,'Accept':'application/xml, text/xml, */*' if p=='oai-pmh' else 'application/json'}
        status,data=decode(*curl(url,host,ip,headers),r['format'])
        proof=public_fields(p,data)
        out.update(observed=proof,date=DAY,reason='Shared API specification and provider metadata sampled on '+DAY)
    except (Problem,ET.ParseError,ValueError,TypeError,RecursionError,OSError,AttributeError) as error:
        out['failure']=str(error)[:85] if isinstance(error,(Problem,ValueError)) else 'No usable metadata'
    return r['id'],out
def main():
    rows=[json.loads(b) for b in gzip.open(HERE.parent/'expansion/global_v3.jsonl.gz')]
    assert len({urlsplit(r['url']).hostname for r in rows})==len(rows)
    path=HERE/'world.json'
    dest={} if not path.exists() else json.loads(path.read_text())
    todo=[r for r in rows if r['id'] not in dest or '--refresh' in sys.argv]
    if '--deferred' in sys.argv:
        todo=[r for r in rows if dest.get(r['id'],{}).get('failure') in ('long crawl delay','robots unavailable','The provider address could not be resolved.','The provider took too long to respond.')]
    if '--probe' in sys.argv:todo=todo[:6]
    def save():
        temp=path.with_suffix('.tmp')
        temp.write_text(json.dumps(dest,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n')
        temp.replace(path)
        print(len(dest),'records',sum('observed' in v for v in dest.values()),'samples',collections.Counter(v['failure'] for v in dest.values() if 'failure'in v).most_common(5),flush=True)
    with concurrent.futures.ThreadPoolExecutor(16) as pool:
        for item in concurrent.futures.as_completed([pool.submit(enrich,r) for r in todo]):
            key,record=item.result()
            dest[key]=record
            if len(dest)%40==0:save()
    save()
if __name__=='__main__':main()
