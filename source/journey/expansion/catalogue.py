"""Build an additive, independently auditable search pack without moving original IDs."""
from collections import Counter
from pathlib import Path
import base64, gzip, hashlib, json, re, unicodedata, shutil
from urllib.parse import urlsplit, unquote
from classify import TOPICS, infer
from .dataset_review import load_alias_review, reconcile_aliases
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
    try:u=urlsplit(url)
    except ValueError:return ''
    if u.scheme not in ('https','http') or not u.hostname or u.username or u.password:return ''
    path=re.sub('/+','/',unquote(u.path)).rstrip('/')
    return u.hostname.lower().removeprefix('www.')+path+('#'+u.fragment if u.fragment else '')
def digest(v):return hashlib.blake2b(v.encode(),digest_size=16).digest()
def enough(path,delta=0):
    if shutil.disk_usage(path).free-delta<115*1024**2:raise RuntimeError('Insufficient free storage for atomic catalog replacement')
def apis(block,head,record=None):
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
            hidden[i]=previous_aliases[sid]
            if record:record('api','original',sid,'alias',target=hidden[i])
            continue
        if (r.get('source_key')=='hub' or sid=='community-1530'
            or r['service'].startswith('Open Government,')
            or (r.get('source_key')=='fr' and '/api/v1/datasets/' in (r.get('url') or ''))):
            hidden[i]='directory or dataset route'
            if record:record('api','original',sid,'excluded',reason=hidden[i])
            continue
        if not any((r.get(k) or '').startswith('https://') for k in ('docs_url','registry_url','source_url')):
            hidden[i]='no HTTPS documentation'
            if record:record('api','original',sid,'excluded',reason=hidden[i])
            continue
        dup=duplicate(r['service_id'],r.get('publisher'),r['service'],docs(r),r.get('url'))
        if dup is not None:hidden[i]=dup
        if record:
            if dup is None:record('api','original',sid,'accepted')
            else:record('api','original',sid,'alias',target=dup)
    manual=HERE/'excluded.json'
    excluded=json.loads(manual.read_text()) if manual.exists() else {}
    for f in sorted(HERE.glob('*.jsonl.gz'),key=lambda f:('_v3.' in f.name,f.name)):
        lane=f.name.split('.')[0]
        if lane=='guru' and not record:continue
        with gzip.open(f) as stream:
            for raw in stream:
                r=json.loads(raw)
                if lane=='guru':
                    record('api',lane,r.get('id'),'skipped',reason='Archived API Guru batch')
                    continue
                if r.get('id') in excluded:
                    reject['overlaps identified in review']+=1
                    if record:record('api',lane,r.get('id'),'rejected',reason='overlaps identified in review')
                    continue
                if (not all(isinstance(r.get(k),str) and r[k].strip() for k in
                      ('id','name','docs','provider','source','description','inputs','outputs'))
                    or any(not isinstance(v,str) or not v.startswith('https://') or not cleanurl(v) for v in
                        [r[k] for k in ('docs','source','spec','url') if r.get(k)])):
                    reject['incomplete']+=1
                    if record:record('api',lane,r.get('id'),'rejected',reason='incomplete')
                    continue
                duplicate_of=duplicate(r['id'],r['provider'],r['name'],r['docs'],r.get('url'))
                if duplicate_of is not None:
                    reject['duplicate']+=1
                    if record:record('api',lane,r['id'],'alias',target=duplicate_of)
                    continue
                topic=r.get('topic','')
                r['label']=topic if topic in TOPICS else (infer(topic)[0] or infer(r['name'])[0] or ('government' if lane=='asia' else 'data'))
                r['lane']=lane
                extras.append(r);counts[lane]+=1
                if record:record('api',lane,r['id'],'accepted')
    return extras,hidden,dict(counts),dict(reject)
def groups(store=None, manifest=None, record=None, exact=False):
    store=STORE if store is None else store
    manifest=json.loads((HERE/'intake.json').read_text()) if manifest is None else manifest
    if exact:
        missing=[name for name, batch in manifest.items() if batch['selected'] and not (store/name).is_file()]
        if missing:
            raise ValueError(f'Exact dataset replay needs {len(missing)} missing selected batches')
    for f in sorted(store.glob('*.gz'),key=lambda f:(f.name.startswith('hub.'),f.name)):
        info=manifest.get(f.name)
        if exact and info is None:continue
        skipped=f.name.startswith('research.') or info is not None and not info['selected']
        if skipped and not record:continue
        if exact and hashlib.sha256(f.read_bytes()).hexdigest()!=info['sha256']:
            raise ValueError('Dataset batch digest mismatch: '+f.name)
        with gzip.open(f) as stream:
            source,place,date,rows,*_=json.load(stream)
        if exact and (len(rows)!=info['records'] or date!=info['snapshot']):
            raise ValueError('Dataset batch count or snapshot mismatch: '+f.name)
        if skipped:
            for row in rows:
                record('dataset',source,row[0],'skipped',reason='Unselected batch',batch=f.name)
            continue
        yield source,place,date,rows,f.name
def key_title(name):
    return norm(re.sub(r'(?i)(?:[ ._-]+v(?:ersion)?[._-]?\d+(?:\.\d+)*)$','',name))
def dataset_identity(catalog,native_id):
    """Use the provider namespace and native identifier for both input tiers."""
    key=unicodedata.normalize('NFC',native_id.strip())
    # DOI identifiers are case-insensitive. Other providers own their ID syntax.
    if catalog=='archive':key=key.casefold()
    return digest(js([catalog,key]))

_SUSPECT_REPO=re.compile(
    r'(?:nsfw|porn|leaked|leaks?|adultcontent|18plus|xxx|hentai|erotic|explicit|nudes|onlyfans|stealer|passwords?|breached|doxxing|sexting|credential|malware|exploits?)'
    r'|\.(?:csv|zip|parquet|jsonl?|txt|wav|py|pdf|jpg|png|mp4|mp3|gz)$',re.I)
_THIN_REPO=re.compile(r'(?:^|[-_.])(?:autotrain|test\d*|my[-_]?dataset|split[-_]?\d+|shard[-_]?\d+|chunk[-_]?\d+|part[-_]?\d+|generation[-_]?\d+)(?:$|[-_.])',re.I)
_LOW_INFO_REPO=re.compile(r'(?:^|[._-])(?:tmp|testing|mydataset|nsfw|testdataset|untitled|dummy|placeholder|empty)(?:[._-]|$)',re.I)

def dataset_rejection(catalog,row):
    if not isinstance(row,(list,tuple)) or len(row)<4 or any(not isinstance(v,str) for v in row[:4]):
        return 'incomplete'
    key,title,_,provider=row[:4]
    if not key.strip() or not title.strip() or not provider.strip() and catalog in ('archive','fr','kr','hub'):
        return 'incomplete'
    if catalog=='archive' and key.casefold().startswith('10.5061/dryad.') and key.count('/')>1:
        return 'file DOI'
    if catalog=='fr' and (len(row)<9 or not isinstance(row[8],str) or not row[8].strip()):
        return 'incomplete'
    if catalog=='kr' and (len(row)<8 or not isinstance(row[7],str)):
        return 'incomplete'
    if catalog=='hub':
        if len(row)<11 or type(row[-1]) is not int:
            return 'incomplete'
        if _SUSPECT_REPO.search(key):return 'unsuitable name or file'
        if not (row[5] or row[6]) or _THIN_REPO.search(title):return 'thin record or subset'
        if row[-1]<=0 or _LOW_INFO_REPO.search(title):return 'low information'
    return None

def collect(block,head,n,dest,dry=False,*,record=None,source_groups=None,review=None):
    extras,hidden,api_counts,declined=apis(block,head,record)
    ids={}; titles=set(); removed={}; reject=Counter(); title_reviews=Counter()
    decisions,alias_counts=load_alias_review(block,n) if review is None else review
    # Original hash links keep resolving even for entries hidden from discovery.
    for i in range(0,n,384):
        for j,r in enumerate(block('d'+str(i//384))):
            source,sid,title=r[:3]
            position=i+j
            ref=dataset_identity(source,sid)
            if ref in ids:raise ValueError('Core identity conflict')
            ids[ref]=position
            titles.add(digest(key_title(title)))
            decision=decisions.get(position)
            if decision and not decision[1]:removed[position]=decision[0]
            if record:
                if position in removed:
                    record('dataset',source,sid,'held for review',position=position,targetPosition=removed[position],reason=decision[2])
                else:record('dataset',source,sid,'accepted',position=position)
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
        for key,place,date,source,batch in groups(record=record) if source_groups is None else source_groups:
            before=len(labels)
            for raw in source:
                reason=dataset_rejection(key,raw)
                if reason:
                    reject[reason]+=1
                    if record:
                        identifier=raw[0] if isinstance(raw,(tuple,list)) and raw and isinstance(raw[0],str) else None
                        record('dataset',key,identifier,'rejected',reason=reason,batch=batch)
                    continue
                k,title,_,org=raw[:4]
                ref=dataset_identity(key,k)
                if ref in ids:
                    reject['duplicate identifier']+=1
                    if record:
                        target=ids[ref]
                        record('dataset',key,k,'alias',targetPosition=removed.get(target,target),batch=batch,reason='duplicate identifier')
                    continue
                name=key_title(title)
                mark=digest(name)
                title_reason='short title' if len(name)<4 else 'shared title' if mark in titles else None
                if title_reason:title_reviews[title_reason]+=1
                position=n+len(labels)
                ids[ref]=position
                titles.add(mark)
                if not org.strip():raw=[*raw[:3],key+' · data.europa.eu',*raw[4:]]
                topic='data' if dry else (infer(raw[7])[0] if key=='kr' else None) or infer(title.replace('_',' '))[0] or (
                    'science' if key=='archive' else 'ai' if key=='hub' else 'data')
                labels.append(names.index(topic)*4+(len(labels)%4))
                summary[key]+=1;rows.append(raw)
                if record:record('dataset',key,k,'accepted',position=position,titleReview=title_reason,batch=batch)
                if len(rows)==BATCH:flush(handle)
            if len(labels)>before:
                if offsets and offsets[-1][1:]==[key,place,date]:offsets.pop()
                offsets.append([n+len(labels),key,place,date])
        flush(handle); handle.write('];\n')
    stats=dict(apis=len(head)-len(hidden)+len(extras),datasets=n-len(removed)+len(labels),
                original=dict(apis=len(head),datasets=n),added=dict(apis=len(extras),datasets=len(labels)),
                excluded=dict(coreAPIs=len(hidden),coreDatasets=len(removed),apiCandidates=declined,datasetCandidates=dict(reject)),
                apiSources=api_counts,datasetSources=dict(summary),datasetTitleReview=dict(title_reviews),
                datasetAliasReview=alias_counts,pages=len(chunks),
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
    previous=file.read_text()
    result=json.loads(previous)
    if (dest/'datasets.js').stat().st_size!=result['stats']['datasetPackBytes'] or result['stats']['original']!={'apis':len(head),'datasets':n}:
        raise RuntimeError('Expansion mismatch. Rebuild from harvested inputs with --refresh')
    decisions,counts=load_alias_review(block,n)
    reconciled=reconcile_aliases(result,decisions,counts)
    if refresh_apis:
        # An API-only refresh leaves the dataset pack and every published deep link intact.
        from public_sources import HELD, MERGED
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
            if h[0] in HELD:
                expected[str(i)]='held'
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
    if (reconciled or refresh_apis) and not dry:
        encoded=js(result)
        if encoded==previous:return result
        enough(dest,len(encoded))
        tmp=file.with_suffix('.json.part')
        tmp.write_text(encoded)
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

