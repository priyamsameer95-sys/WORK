"""Verify the shipped extension pack without network calls. Optionally stream rows as JSONL."""
import base64,gzip,hashlib,json,sys,collections
from card_parts import dest,catalog
from .catalogue import read_pages,key_title,norm,digest,cleanurl
def decode(s):return json.loads(gzip.decompress(base64.b64decode(s,validate=True)))
def verify():
    meta=json.loads((dest/'expansion.json').read_text())
    stats=meta['stats'];report=json.loads((dest/'report.json').read_text())
    assert stats==report['expansion']
    pack=catalog()
    block=lambda k:decode(pack[k])
    seen=set(); docs=set(); ids=set();api_ids=set(); stats_by_source=collections.Counter()
    base=stats['original']; counts=collections.Counter()
    def check_api(key,docs_url,name,org):
        assert key and key not in api_ids and name and org and cleanurl(docs_url),(key,docs_url)
        api_ids.add(key)
        k=norm(org),norm(name)
        assert k not in seen,k
        seen.add(k)
    hidden=meta['suppressed']
    for i in range(0,base['apis'],32):
        for j,r in enumerate(block('s'+str(i//32))):
            if str(i+j) in hidden['s']:continue
            ref=next((r[x] for x in ('docs_url','source_url','registry_url') if (r.get(x) or '').startswith('https://')),None)
            check_api(r['service_id'],ref,r['service'],r['publisher'])
    from public_sources import read
    intake={item['id']:item for item in read() if item['kind']=='api' and not item.get('existing')}
    for r in decode(meta['services']):
        check_api(r['id'],r['docs'],r['name'],r['provider'])
        assert all(r[k].strip() for k in ('source','description','outputs','label'))
        # A documented zero-input operation must stay empty in the CSV.
        # Fail closed on missing inputs for a parameterized request.
        if not r['inputs'].strip():
            assert r['id'] in intake and intake[r['id']]['operations'][0]['inputs']==[],r['id']
        if r['id'] in intake:
            assert r['name']==intake[r['id']]['title']
            assert r['docs']==intake[r['id']]['url']
        assert cleanurl(r['docs']) not in docs
        docs.add(cleanurl(r['docs']))
        for k in ('docs','source','spec','url'):
            if r.get(k):assert cleanurl(r[k]) and r[k].startswith('https://')
        counts['with method']+=bool(r.get('method'))
        counts['with endpoint']+=bool(r.get('url'))
        counts['with auth']+=bool(r.get('auth'))
    assert len(api_ids)==stats['apis']
    from public_sources import HELD
    withheld=set()
    for pos,key in hidden['s'].items():
        if key=='held':
            i=int(pos)
            sid=block('s'+str(i//32))[i%32]['service_id']
            assert sid in HELD and sid not in api_ids,sid
            withheld.add(sid)
        elif ' ' not in key:assert key in api_ids,key
    assert withheld==HELD
    seen.clear()
    base_names=set()
    for i in range(0,base['datasets'],384):
        for j,r in enumerate(block('d'+str(i//384))):
            if str(i+j) in hidden['d']:continue
            key=digest(str((r[0],r[1])))
            assert key not in ids and r[1] and r[2]
            ids.add(key)
            t=key_title(r[2])
            k=digest(str((r[0],t,norm(r[4]))))
            assert not t or k not in base_names,(r[0],r[1])
            base_names.add(k);seen.add(digest(t))
    del base_names
    n=0;g=0
    hashes=[]
    with (dest/'datasets.js').open() as stream:
        for line in stream:
            if line.startswith('"'):hashes.append(hashlib.sha256(line.strip()[1:-2].encode()).hexdigest())
    assert hashes==meta['checksums']
    for num,rows in enumerate(read_pages(dest)):
        assert len(rows)==meta['size'] or num==len(hashes)-1
        for row in rows:
            while n+base['datasets']>=meta['groups'][g][0]:g+=1
            _,source,area,snap=meta['groups'][g]
            key,title,when,org=row[:4]
            assert key and title and org and area and snap
            identity=digest(source+':'+key.casefold())
            label=digest(key_title(title))
            assert identity not in ids and label not in seen,(source,key,title)
            if source=='archive':assert not (key.startswith('10.5061/dryad.') and key.count('/')>1)
            if source=='fr':assert row[8]
            if source=='hub':assert row[5] or row[6]
            seen.add(label);ids.add(identity)
            stats_by_source[source]+=1
            if '--rows' in sys.argv:print(json.dumps([source,area,snap,*row],ensure_ascii=False))
            n+=1
    assert stats_by_source==stats['datasetSources']
    assert n==len(base64.b64decode(meta['labels']))==stats['added']['datasets']
    assert len(ids)==stats['datasets']
    assert len(api_ids)>=10000 and len(ids)>=1000000
    print('Validated',len(api_ids),'API listings,',len(ids),'datasets and',len(hashes),'metadata pages.',file=sys.stderr)
    print('Additional API documentation',dict(counts),file=sys.stderr)
if __name__=='__main__':verify()

