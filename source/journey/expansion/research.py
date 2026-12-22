"""Stream the CC BY 4.0 Google Dataset Search metadata archive, no raw data files.
https://www.kaggle.com/datasets/googleai/dataset-search-metadata-for-datasets
Keep dataset DOIs only. Discard distribution URLs, personal names and HTML.
"""
import io, csv, re, gzip, json, zlib, subprocess, collections, shutil, struct, sys
from pathlib import Path
from urllib.parse import urlsplit
SRC='https://www.kaggle.com/api/v1/datasets/download/googleai/dataset-search-metadata-for-datasets'
OUT=Path(__file__).resolve().parent/'batches'
OUT.mkdir(exist_ok=True)
def blocks():
    proc=subprocess.Popen(['curl','--fail','-sSL','--max-time','1100','--range','0-1356400000',SRC],stdout=subprocess.PIPE)
    try:
        f=proc.stdout
        h=f.read(30)
        if h[:4]!=b'PK\x03\x04' or h[8]!=8:raise ValueError('Unexpected archive')
        size,extra=struct.unpack('<HH',h[26:])
        name=f.read(size)
        if not name.endswith(b'dataset_metadata_2020_08_17.csv'):raise ValueError(name)
        f.read(extra)
        unzip=zlib.decompressobj(-15)
        while not unzip.eof:
            b=f.read(131072)
            if not b: raise EOFError()
            yield unzip.decompress(b)
    finally:
        proc.terminate();proc.wait()
def lines():
    buf=b''
    for block in blocks():
        parts=(buf+block).split(b'\n')
        buf=parts.pop()
        for line in parts:yield line.decode('utf8',errors='replace')+'\n'
    if buf:yield buf.decode('utf8',errors='replace')
def collect(maximum):
    csv.field_size_limit(16000000)
    src=csv.reader(lines())
    assert next(src)[7]=='doi'
    group=[]; stats=collections.Counter(); n=0;tags=set();ids=set()
    for j,row in enumerate(src,1):
        if j%100000==0:print(j,n,stats.most_common(4))
        if len(row)<15:continue
        link,title,_,summary,_,_,_,doi,compact,_,_,modified,_,_,provider=row[:15]
        if not doi and link.startswith('https://doi.org/'):doi=link[16:]
        doi=re.sub(r'^https?://(?:dx\.)?doi.org/','',doi,flags=re.I).strip().lower()
        if not re.fullmatch(r'10\.\d{4,9}/[a-z0-9_:.+;/()~-]{2,190}',doi):continue
        name=' '.join(title.split())
        if not 12<=len(name)<=470 or '...' in name or name.lower().startswith(('supplementary file','supplementary figure','untitled','supplementary material','additional file','table ','figure ','supplementary table','supplemental material','supplemental file','supplementary data ')):continue
        root=re.sub(r'(?:\.v\d+|/v\d+|\.s\d+|(?:\.t|\.g)\d{3})$','',doi)
        if root in ids:continue
        label=re.sub(r'[\W_]+','',name.casefold())
        if len(label)<10 or label in tags:continue
        provider=' '.join(provider.split())[:130]
        if provider.startswith(('name:', 'url:')):provider=''
        if not provider and '://' in link:
            host=urlsplit(link).hostname or ''
            if host not in ('doi.org','dx.doi.org'):provider=host
        ids.add(root);tags.add(label);stats[doi.split('/')[0]]+=1
        group.append([doi,name,modified[:10],provider]);n+=1
        if len(group)==10000:
            if shutil.disk_usage(OUT).free < 155*1024*1024:print('reserve');break
            path=OUT/f'research.{n:07d}.gz'
            with gzip.open(path.with_suffix('.part'),'wt',compresslevel=5) as f:
                json.dump(['research','Global','2020-08-17',group],f,ensure_ascii=False,separators=(',',':'))
            path.with_suffix('.part').replace(path)
            group=[]
            if n>=maximum:break
    print('Selected',n,stats.most_common(20))
if __name__=='__main__':collect(int(sys.argv[1]) if len(sys.argv)>1 else 850000)

