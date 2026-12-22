"""Extract dataset-level records from the official French and Korean bulk registers."""
import gzip, re, sys, json, csv, io, urllib.request
from pathlib import Path
import asia, shutil
DIR=Path(__file__).resolve().parent/'batches'
FR='https://static.data.gouv.fr/resources/catalogue-des-donnees-de-data-gouv-fr/20261220-055206/export-dataset-20261220-055206.csv'
def fr():
    csv.field_size_limit(32000000)
    with urllib.request.urlopen(FR,timeout=150) as req:
        for row in csv.DictReader(io.TextIOWrapper(req,encoding='utf-8-sig'),delimiter=';'):
            if row['archived'].casefold() in ('true','1') or not row['organization'] or int(row['resources_count'] or 0)<1:continue
            if not re.fullmatch('[a-f0-9]{24}',row['id']):continue
            yield [row['id'],' '.join(row['title'].split()),row['last_modified'][:10],row['organization'],row['license'],row['resources_formats'][:100],row['frequency'],'',row['slug']]
def kr():
    with urllib.request.urlopen(urllib.request.Request(asia.CSV, headers={'Referer': asia.SOURCE}), timeout=160) as req:
        rows=csv.reader(io.TextIOWrapper(req,encoding='cp949'))
        next(rows)
        for row in rows:
            if len(row)!=12:continue
            k,name,tags,org,agency,kind,mode,fmt,_,_,freq,n=map(asia.clean,row)
            if not org or kind!='FILE' or not re.fullmatch(r'15\d{6}',k) or int(k)<15050000:continue
            if not re.search(r'CSV|XLS|JSON|XML|SHP|TSV|GEOJSON|TXT',fmt):continue
            if re.search('종료예정|폐지예정|중단예정|테스트용',name):continue
            terms=[v for term,v in asia.TERMS.items() if term in name+' '+tags]
            yield [k,name.replace('_',' '),'',org,'',fmt,freq,', '.join([tags,*terms])]
def save(key,region,date,rows):
    group=[];n=0
    def write():
        path=DIR/f'{key}.{n:06d}.gz'
        encoded=gzip.compress(json.dumps([key,region,date,group],ensure_ascii=False,separators=(',',':')).encode(),6)
        used=sum(x.stat().st_size for pat in ['kr.*.gz','fr.*.gz'] for x in DIR.glob(pat))
        if used+len(encoded)>12*1024**2 or shutil.disk_usage(DIR).free-len(encoded)<173*1024**2:
            raise SystemExit('Stop at 12 MiB import cap or 173 MiB system reserve')
        path.with_suffix('.part').write_bytes(encoded)
        path.with_suffix('.part').replace(path)
        print(key,n)
    for row in rows:
        if not 5<=len(row[1])<=650:continue
        group.append(row);n+=1
        if len(group)>=10000:write();group=[]
    if group:write()
if __name__=='__main__':
    DIR.mkdir(exist_ok=True)
    if shutil.disk_usage(DIR).free<185*1024**2:raise SystemExit('Low space')
    save('kr','South Korea','2026-07-03',kr())
    save('fr','France','2026-12-20',fr())

