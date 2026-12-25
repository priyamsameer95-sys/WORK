"""Build an additive, independently auditable search pack without moving original IDs."""
from collections import Counter
from pathlib import Path
import base64, gzip, hashlib, json, re, unicodedata, shutil
from urllib.parse import urlsplit, unquote
from classify import TOPICS, infer
HERE=Path(__file__).resolve().parent
STORE=HERE/'batches'
BATCH=4096
def js(obj):return json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def zip64(obj):return base64.b64encode(gzip.compress(js(obj).encode(),compresslevel=5,mtime=0)).decode()
def norm(v):
    s=unicodedata.normalize('NFKC',v or '').casefold()
    return re.sub(r'[\W_]+','',s)
def identity(s):
    return norm(re.sub(r'\b(?:open\s*api|rest|api|v\d+(?:\.\d+)*)\b',' ',s or '',flags=re.I))
def cleanurl(url):
    if not url:return ''
    u=urlsplit(url)
    if u.scheme not in ('https','http') or not u.hostname or u.username or u.password:return ''
    path=re.sub('/+','/',unquote(u.path)).rstrip('/')
    return u.hostname.lower().removeprefix('www.')+path+('#'+u.fragment if u.fragment else '')
def digest(v):return hashlib.blake2b(v.encode(),digest_size=16).digest()
def enough(path,delta=0):
    if shutil.disk_usage(path).free-delta<115*1024**2:raise RuntimeError('Insufficient free storage for atomic catalog replacement')
def apis(block,head):
    seen={}; hidden={}; counts=Counter(); extras=[]; reject=Counter()
    # Shared manuals and API gateways are not unique service identities.
    def duplicate(key,provider,name,docs,url):
        keys=[('id',key),('title',norm(provider),identity(name))]
        doc=cleanurl(docs)
        path=cleanurl(url)
        if doc and identity(name):keys.append(('reference',doc,identity(name)))
        if path and path.count('/')>0 and len(path.split('/',1)[-1])>3:
            keys.append(('request',path,urlsplit(url).query))
        if doc and doc not in shared and '/' in doc:keys.append(('manual',doc))
        conflict=next((seen[k] for k in keys if k in seen),None)
        if conflict is None:
            for k in keys:seen[k]=key
        return conflict
    core=[r for i in range(0,len(head),32) for r in block('s'+str(i//32))]
    def docs(r):return r.get('docs_url') or r.get('source_url') or r.get('registry_url') or ''
    shared={k for k,n in Counter(cleanurl(docs(r)) for r in core).items() if n>1}
    previous_aliases=json.loads((HERE/"aliases.json").read_text())
    for i,r in enumerate(core):
        sid=r['service_id']
        if sid in previous_aliases:
            hidden[i]=previous_aliases[sid];continue
        if (r.get('source_key')=='hub' or sid=='community-1530'
            or r['service'].startswith('Open Government,')
            or (r.get('source_key')=='fr' and '/api/v1/datasets/' in (r.get('url') or ''))):
            hidden[i]='directory or dataset route';continue
        if not any((r.get(k) or '').startswith('https://') for k in ('docs_url','registry_url','source_url')):
            hidden[i]='no HTTPS documentation';continue
        dup=duplicate(r['service_id'],r.get('publisher'),r['service'],docs(r),r.get('url'))
        if dup is not None:hidden[i]=dup
    manual=HERE/'excluded.json'
    excluded=json.loads(manual.read_text()) if manual.exists() else {}
    for f in sorted(HERE.glob('*.jsonl.gz'),key=lambda f:('_v3.' in f.name,f.name)):
        lane=f.name.split('.')[0]
        if lane=='guru':continue # Archived commercial and incomplete references, staged only.
        for raw in gzip.open(f):
            r=json.loads(raw)
            if r['id'] in excluded:
                reject['overlaps identified in review']+=1;continue
            if (not all(isinstance(r.get(k),str) and r[k].strip() for k in
                  ('id','name','docs','provider','source','description','inputs','outputs'))
                or any(not v.startswith('https://') or not cleanurl(v) for v in
                    [r[k] for k in ('docs','source','spec','url') if r.get(k)])):
                reject['incomplete']+=1;continue
            duplicate_of=duplicate(r['id'],r['provider'],r['name'],r['docs'],r.get('url'))
            if duplicate_of is not None:
                reject['duplicate']+=1;continue
            topic=r.get('topic','')
            r['label']=topic if topic in TOPICS else (infer(topic)[0] or infer(r['name'])[0] or ('government' if lane=='asia' else 'data'))
            r['lane']=lane
            extras.append(r);counts[lane]+=1
    return extras,hidden,dict(counts),dict(reject)
def groups():
    excluded=json.loads((HERE/'intake.json').read_text())
    for f in sorted(STORE.glob('*.gz'),key=lambda f:(f.name.startswith('hub.'),f.name)):
        if f.name.startswith('research.'):continue
        if excluded.get(f.name,{}).get('selected') is False:continue
        source,place,date,rows,*_=json.load(gzip.open(f))
        yield source,place,date,rows
def key_title(name):
    return norm(re.sub(r'(?i)(?:[ ._-]+v(?:ersion)?[._-]?\d+(?:\.\d+)*)$','',name))
def collect(block,head,n,dest,dry=False):
    extras,hidden,api_counts,declined=apis(block,head)
    ids=set(); titles=set(); seen_native={};removed={}; reject=Counter()
    # Original hash links keep resolving even for entries hidden from discovery.
    for i in range(0,n,384):
        for j,r in enumerate(block('d'+str(i//384))):
            ref=(r[0],r[1])
            if ref in ids:raise ValueError('Core identity conflict')
            ids.add(ref)
            name=key_title(r[2]); titles.add(digest(name))
            marker=digest(js([r[0],name,norm(r[4])]))
            if marker in seen_native and name:
                removed[i+j]=seen_native[marker]
            else:seen_native[marker]=i+j
    del seen_native
    target=dest/'datasets.js'; tmp=target.with_suffix('.js.part')
    summary=Counter(); offsets=[]; labels=bytearray(); rows=[]; chunks=[]
    names=list(TOPICS)
    def flush(handle):
        if not rows:return
        if dry:rows.clear();return
        chunk=zip64(rows)
        enough(dest,len(chunk))
        chunks.append(hashlib.sha256(chunk.encode()).hexdigest())
        handle.write('"'+chunk+'",\n')
        rows.clear()
    from contextlib import nullcontext
    import io
    with (nullcontext(io.StringIO()) if dry else tmp.open('w',encoding='ascii')) as handle:
        handle.write('globalThis.ciPages=[\n')
        for key,place,date,source in groups():
            for raw in source:
                k,title,modified,org=raw[:4]
                if not k or not title or not org and key in ('archive','fr','kr','hub'):
                    reject['incomplete']+=1;continue
                if key=='archive' and k.startswith('10.5061/dryad.') and k.count('/')>1:
                    reject['file DOI']+=1;continue
                if key=='hub':
                    if re.search(r'(?i)(?:nsfw|porn|leaked|leaks?|adultcontent|18plus|xxx|hentai|erotic|explicit|nudes|onlyfans|stealer|passwords?|breached|doxxing|sexting|credential|malware|exploits?)',k) or re.search(r'(?i)\.(?:csv|zip|parquet|jsonl?|txt|wav|py|pdf|jpg|jpg|png|mp4|mp3|gz)$',k):
                        reject['unsuitable name or file']+=1;continue
                    # Repositories sometimes include multiple mirrors of the same upstream dataset.
                    if not (raw[5] or raw[6]) or re.search(r'(?i)(?:^|[-_.])(?:autotrain|test\d*|my[-_]?dataset|split[-_]?\d+|shard[-_]?\d+|chunk[-_]?\d+|part[-_]?\d+|generation[-_]?\d+)(?:$|[-_.])',title):
                        reject['thin record or subset']+=1;continue
                    if raw[-1]<=0 or re.search(r'(?i)(?:^|[._-])(?:tmp|testing|mydataset|nsfw|testdataset|untitled|dummy|placeholder|empty)(?:[._-]|$)',title):
                        reject['low information']+=1;continue
                origin=key if key in ('archive','fr','kr','hub') else 'eu'
                ref=digest(origin+':'+re.sub(r'~~\d+$','',k).casefold())
                if ref in ids:
                    reject['duplicate identifier']+=1;continue
                name=key_title(title)
                mark=digest(name)
                if len(name)<4 or mark in titles:
                    reject['duplicate or ambiguous title']+=1;continue
                ids.add(ref);titles.add(mark)
                if not org:raw[3]=key+' · data.europa.eu'
                topic='data' if dry else (infer(raw[7])[0] if key=='kr' else None) or infer(title.replace('_',' '))[0] or (
                    'science' if key=='archive' else 'ai' if key=='hub' else 'data')
                labels.append(names.index(topic)*4+(len(labels)%4))
                summary[key]+=1;rows.append(raw)
                if len(rows)==BATCH:flush(handle)
            if offsets and offsets[-1][1:]==[key,place,date]:offsets.pop()
            offsets.append([n+len(labels),key,place,date])
        flush(handle); handle.write('];\n')
    stats=dict(apis=len(head)-len(hidden)+len(extras),datasets=n-len(removed)+len(labels),
                original=dict(apis=len(head),datasets=n),added=dict(apis=len(extras),datasets=len(labels)),
                excluded=dict(coreAPIs=len(hidden),coreDatasets=len(removed),apiCandidates=declined,datasetCandidates=dict(reject)),
                apiSources=api_counts,datasetSources=dict(summary),pages=len(chunks),
                datasetPackBytes=0 if dry else tmp.stat().st_size,scope='Searchable listings. Prepared tester coverage and measured popularity remain scoped to the original edition.')
    if dry:return dict(stats=stats)
    if stats['apis']<10000 or stats['datasets']<1000000:
        raise RuntimeError('Staging data incomplete. Keeping previous snapshot. '+str(stats))
    # Compress card labels separately so browsing by topic doesn't require parsing all dataset metadata.
    # Keep the in-memory keys identical to deserialized manifest keys. Otherwise
    # a fresh build and a later incremental export suppress different records.
    pack=dict(stats=stats,suppressed={'s':{str(k):v for k,v in hidden.items()},
                                     'd':{str(k):v for k,v in removed.items()}},services=zip64(extras),
              labels=base64.b64encode(labels).decode(),groups=offsets,size=BATCH,checksums=chunks)
    enough(dest,len(js(pack)))
    manifest=dest/'expansion.json'
    manifest.with_suffix('.json.part').write_text(js(pack))
    tmp.replace(target)
    manifest.with_suffix('.json.part').replace(manifest)
    return pack
def read_pages(dest):
    with (dest/'datasets.js').open() as stream:
        for line in stream:
            if line.startswith('"'):
                yield json.loads(gzip.decompress(base64.b64decode(line.strip()[1:-2],validate=True)))
def format_table(dest, count):
    """Index reported formats without fetching datasets.js during API searches.

    Keep the original strings in a dictionary. The browser uses the same
    normalization for badges and filters. Zero means no declared format.
    """
    table = {'': 0}
    codes = bytearray()
    for page in read_pages(dest):
        for row in page:
            value = (row[5] or '') if len(row) > 5 else ''
            index = table.setdefault(value, len(table))
            codes.extend(index.to_bytes(2, 'little'))
    if len(codes) != 2 * count:
        raise ValueError('Format index and dataset positions diverged')
    packed = gzip.compress(codes, compresslevel=6, mtime=0)
    return dict(labels=list(table), codes=base64.b64encode(packed).decode())

def build(dest,block,head,n,refresh=False,refresh_apis=False):
    extension = _build(dest,block,head,n,refresh,refresh_apis)
    extension['formats'] = format_table(dest, extension['stats']['added']['datasets'])
    return extension

def _build(dest,block,head,n,refresh=False,refresh_apis=False,dry=False):
    file=dest/'expansion.json'
    if refresh or not file.exists():return collect(block,head,n,dest,dry=dry)
    result=json.loads(file.read_text())
    if (dest/'datasets.js').stat().st_size!=result['stats']['datasetPackBytes'] or result['stats']['original']!={'apis':len(head),'datasets':n}:
        raise RuntimeError('Expansion mismatch. Rebuild from harvested inputs with --refresh')
    if refresh_apis:
        # An API-only refresh leaves the dataset pack and every published deep link intact.
        from public_sources import MERGED
        current=json.loads(gzip.decompress(base64.b64decode(result['services'])))
        rows,hidden,counts,rejected=apis(block,head)
        available={r['id']:r for r in rows}
        # Public additions are owned by public_sources.sync, not by the harvest.
        # Aliases that were reviewed after the original harvest are pinned too.
        retired=result['suppressed']['s']
        expected={str(k):v for k,v in hidden.items()}
        for i,h in enumerate(head):
            if h[0] in MERGED and str(i) in retired:
                expected[str(i)]=MERGED[h[0]]
        if expected!=retired:
            raise ValueError('Legacy alias changes require review')
        ordered=[]
        public_count=0
        for saved in current:
            if saved.get('lane')=='public_sources':
                if saved['id'] in available:raise ValueError('Harvest overlaps public API '+saved['id'])
                ordered.append(saved)
                public_count+=1
            else:
                if saved['id'] not in available:raise ValueError('Missing published API '+saved['id'])
                ordered.append(available.pop(saved['id']))
        if public_count:
            counts['public_sources']=public_count
            if available:
                raise ValueError('Cannot insert harvested APIs before published public links. Review API positions first.')
        ordered.extend(available.values())
        result['services']=zip64(ordered)
        stats=result['stats']
        stats.update(apis=len(head)-len(retired)+len(ordered),apiSources=counts)
        stats['added']['apis']=len(ordered)
        stats['excluded']['coreAPIs']=len(retired)
        stats['excluded']['apiCandidates']=rejected
        if dry or js(result)==file.read_text():return result
        enough(dest,len(js(result)))
        tmp=file.with_suffix('.json.part')
        tmp.write_text(js(result))
        tmp.replace(file)
    return result
if __name__=='__main__':
    from card_parts import catalog,dest
    import sys
    packed=catalog()
    def block(k):return json.loads(gzip.decompress(base64.b64decode(packed[k])))
    n=sum(int(v['count']) for k,v in block('cats').items() if k not in ('fr','uk','hub','cdr'))
    head=block('head')
    dry='--dry' in sys.argv
    api_only='--refresh-apis' in sys.argv
    manifest=_build(dest,block,head,n,refresh=not api_only,refresh_apis=api_only,dry=dry)
    if not dry:
        import public_sources
        public_sources.sync(manifest,head)
    print(manifest['stats'])

