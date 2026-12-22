"""Mirror metadata from public Hugging Face dataset repositories, not files."""
import gzip, http.client, json, re, time, sys, shutil, datetime
from urllib.parse import urlsplit
from pathlib import Path
DIR=Path(__file__).resolve().parent/'batches'
DIR.mkdir(exist_ok=True)
FIRST='/api/datasets?limit=1000&expand=downloads&expand=lastModified&expand=gated&expand=tags&sort=downloads&direction=-1'
def collect(limit):
    day=str(datetime.date.today())
    page=FIRST
    count=0
    for f in sorted(DIR.glob('hub.*.gz')):
        key,area,day,rows,page=json.load(gzip.open(f))
        count+=len(rows)
    c=http.client.HTTPSConnection('huggingface.co',timeout=32)
    batch=[]; waits=0; steps=0
    while page and count<limit:
        if shutil.disk_usage(DIR).free < 151*1024*1024:print('reserve');break
        try:
            started=time.monotonic()
            c.request('GET',page,headers={'Accept-Encoding':'gzip','User-Agent':'CommonIndices/2.0 (public dataset metadata)'})
            r=c.getresponse(); body=r.read()
            quota=re.search(r'r=(\d+);t=(\d+)',r.getheader('RateLimit',''))
            if r.status==429 and quota and waits<3:
                time.sleep(int(quota[2])+3);waits+=1;continue
            if r.status>=500: raise IOError(r.status)
            if r.status!=200:print('Stopped',r.status,body[:150]);break
            raw=json.loads(gzip.decompress(body) if r.getheader('content-encoding')=='gzip' else body)
            waits=0
        except (OSError,ValueError,http.client.HTTPException) as err:
            c.close();waits+=1;print(str(err)[:140])
            if waits>=4:break
            time.sleep(2**waits);continue
        for item in raw:
            k=item['id']
            if not re.fullmatch(r'[\w.-]+/[\w.-]+',k) or item.get('gated') is not False:continue
            tags=item.get('tags') or []
            if 'not-for-all-audiences' in tags or any(t in tags for t in ('nsfw','adult','unsafe')):continue
            fields={s:['%s'%t.split(':',1)[1] for t in tags if t.startswith(s+':')][:4] for s in ('license','format','modality','task_categories','language','size_categories')}
            if not (fields['format'] or fields['task_categories'] or fields['modality']):continue
            name=k.split('/')[-1]
            if len(name)<4 or re.fullmatch(r'(?:test|dummy|demo|tmp|example|dataset|untitled)[-_.\d]*',name,re.I):continue
            batch.append([k,name,item.get('lastModified','')[:10],k.split('/')[0],*[','.join(v) for v in fields.values()],item.get('downloads',0)])
        link=re.search(r'<https://huggingface.co(/api/datasets\?[^>]+)>; rel="next"',r.getheader('link',''))
        page=link[1] if link else ''
        steps+=1
        if steps%10==0 or not page:
            count+=len(batch)
            path=DIR/f'hub.{count:07d}.gz'
            with gzip.open(path.with_suffix('.part'),'wt',compresslevel=5) as f:
                json.dump(['hub','Global',day,batch,page],f,separators=(',',':'))
            path.with_suffix('.part').replace(path)
            print(count,steps,len(raw),r.getheader('ratelimit'),round(time.monotonic()-started,2))
            batch=[]
        if quota and int(quota[1])<10:time.sleep(int(quota[2])+2)
        time.sleep(max(.02,.64-(time.monotonic()-started)))
    c.close()
if __name__=='__main__':collect(int(sys.argv[1]) if len(sys.argv)>1 else 780000)

