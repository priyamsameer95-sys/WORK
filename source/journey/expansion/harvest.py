"""Fetch DCAT catalog pages without harvesting data files or translating titles."""
import csv, io, json, gzip, subprocess, sys, time, re, html, threading, shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from datetime import date
HERE=Path(__file__).resolve().parent
STORE=HERE/'batches'
END='https://data.europa.eu/sparql'
BASE='http://data.europa.eu/88u/'
# id, primary language, territory, upper bound for pagination (not an imported count).
SOURCES=[
 ('data-gov-uk','en','United Kingdom',62000),('datos-gob-es','es','Spain',118000),
 ('govdata','de','Germany',177000),('gdi-de','de','Germany',630000),
 ('data-gv-at','de','Austria',78000),('dati-gov-it','it','Italy',75000),
 ('geocatalogue-fr','fr','France',106000),('plateforme-ouverte-des-donnees-publiques-francaises','fr','France',79000),
 ('data-gov-ua','uk','Ukraine',37000),('nkod-opendata-cz','cs','Czechia',31000),
 ('zenodo','en','Global',29000),('idee','es','Spain',29000)]
PAGE=10000
def fetch(key,lang,offset):
    query=f"""SELECT ?d ?t ?m ?p WHERE {{
    {{ SELECT ?d WHERE {{ <{BASE}catalogue/{key}> <http://www.w3.org/ns/dcat#dataset> ?d }} LIMIT {PAGE} OFFSET {offset} }}
    ?d <http://purl.org/dc/terms/title> ?t .
    FILTER(langMatches(lang(?t),"{lang}") || lang(?t)="")
    OPTIONAL {{ ?d <http://purl.org/dc/terms/modified> ?m }}
    OPTIONAL {{ ?d <http://purl.org/dc/terms/publisher>/<http://xmlns.com/foaf/0.1/name> ?p }}
    }}"""
    output=subprocess.check_output(['curl','-sfSLG','--compressed','--max-time','65',END,'--data-urlencode','query='+query,'--data-urlencode','format=text/csv'])
    rows=csv.reader(io.StringIO(output.decode('utf-8')),strict=True)
    if next(rows)!=['d','t','m','p']: raise ValueError(output[:150])
    def clean(v):return ' '.join(html.unescape(re.sub('<[^>]{1,100}>',' ',v)).split())
    result={}
    for d,t,m,p in rows:
        if not d.startswith(BASE+'dataset/'):continue
        k=d[len(BASE+'dataset/'):]
        title=clean(t)
        if not k or len(title)<5 or len(title)>900: continue
        result.setdefault(k,[k,title,m[:10],clean(p)[:260]])
    return list(result.values())
def page(job):
    key,lang,area,offset=job
    path=STORE/f'{key}.{offset:06d}.gz'
    if path.exists() or stop.is_set():return
    if shutil.disk_usage(HERE).free < 145*1024*1024:
        stop.set();print('Disk reserve reached');return
    time.sleep(8)
    start=time.monotonic()
    try:
        rows=fetch(key,lang,offset)
        if not rows: print(key,offset,'empty');return
        tmp=path.with_suffix('.part')
        with gzip.open(tmp,'wt',encoding='utf8',compresslevel=5) as out:
            json.dump([key,area,str(date.today()),rows],out,ensure_ascii=False,separators=(',',':'))
        tmp.replace(path)
        print(key,offset,len(rows),path.stat().st_size,round(time.monotonic()-start,1))
    except Exception as err:
        stop.set()
        print('paused',key,offset,str(err)[:100])
stop=threading.Event()
if __name__=='__main__':
    STORE.mkdir(exist_ok=True)
    jobs=[(key,lang,area,i) for i in range(0,640000,PAGE) for key,lang,area,n in SOURCES if i<n]
    with ThreadPoolExecutor(max_workers=1) as pool: list(pool.map(page,jobs))

