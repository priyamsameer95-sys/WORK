"""Offline document parsing. Raw pages, extracted text and unreviewed paths stay in work/.
Run after source_pass.py with lxml, pypdf and Ruby/Psych. No network access.
"""
import csv,gzip,hashlib,io,json,os,re,subprocess,sys
from collections import Counter,defaultdict
from urllib.parse import urlsplit,urldefrag
from lxml import html,etree
from pypdf import PdfReader
import source_pass as p
from source_pass import CACHE,WORK,INTAKE,fetch,load
EXTRACT=CACHE/'parsed'
SPACE=re.compile(r'\s+')
def flat(v):
    return SPACE.sub(' ',str(v or '')).strip()
def key(u):return urldefrag(u).url
def unique(xs):return list(dict.fromkeys(xs))
def resolve(spec,obj):
    seen=set()
    while isinstance(obj,dict) and isinstance(obj.get('$ref'),str):
        ref=obj['$ref']
        if ref in seen or not ref.startswith('#/'):return {}
        seen.add(ref)
        obj=spec
        for name in ref[2:].split('/'):
            obj=obj.get(name.replace('~1','/').replace('~0','~'),{}) if isinstance(obj,dict) else {}
    return obj if isinstance(obj,dict) else {}
def paths(spec):
    rows=[]
    for path,group in spec.get('paths',{}).items():
        if not isinstance(group,dict):continue
        for verb,o in group.items():
            if verb.lower() not in ('get','head','post','put','patch','delete','options','trace') or not isinstance(o,dict):continue
            pars={}
            for val in group.get('parameters',[])+o.get('parameters',[]):
                param=resolve(spec,val)
                if 'name' not in param:continue
                place=param.get('in','')
                name=param['name']
                pars[(name,place)]=dict(name=name,location=place,required=param.get('required') is True or place=='path',type=resolve(spec,param.get('schema',param)).get('type',''))
            body=resolve(spec,o.get('requestBody',{}))
            schema=resolve(spec,body.get('content',{}).get('application/json',{}).get('schema',{}))
            for name,field in schema.get('properties',{}).items():
                pars[(name,'body')]=dict(name=name,location='body',required=name in schema.get('required',[]),type=resolve(spec,field).get('type',''))
            responses=o.get('responses',{})
            outputs=[]
            for code,v in responses.items():
                if not str(code).startswith('2'):continue
                resp=resolve(spec,v)
                for ct in list(resp.get('content',{}).values())+[resp]:
                    schema=resolve(spec,ct.get('schema',{}))
                    if 'items' in schema:schema=resolve(spec,schema['items'])
                    outputs.extend(schema.get('properties',{}))
            rows.append(dict(method=verb.upper(),path=path,inputs=list(pars.values()),outputs=unique(outputs),
                             codes=list(map(str,responses)),title=flat(o.get('summary'))[:175]))
    return rows

def parse(data,mime,u):
    result={'title':'','sections':[],'paths':[]}
    if data.startswith(b'%PDF'):
        reader=PdfReader(io.BytesIO(data),strict=False)
        result['pages']=len(reader.pages)
        text='\n'.join((page.extract_text() or '') for page in reader.pages)
        kind='PDF'
    elif data.lstrip().startswith((b'{',b'[')) or re.match(rb'\s*(openapi|swagger):',data):
        if data.lstrip().startswith((b'{',b'[')):
            obj=json.loads(data)
        else:
            # No object constructors, aliases, remote references or tag expansion.
            proc=subprocess.run(['ruby','-rjson','-ryaml','-rdate','-e','puts JSON.generate(YAML.safe_load(STDIN.read, permitted_classes: [Date,Time]))'],
                input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,timeout=8)
            obj=json.loads(proc.stdout)
        if isinstance(obj,dict) and ('openapi' in obj or 'swagger' in obj) and 'paths' in obj:
            result['title']=flat(obj.get('info',{}).get('title'))
            result['paths']=paths(obj)
            kind='OpenAPI'
        else:kind='JSON response'
        text=json.dumps(obj,ensure_ascii=False)
    elif mime in ('text/xml','application/xml','application/rdf+xml'):
        doc=etree.fromstring(data,etree.XMLParser(resolve_entities=False,no_network=True,load_dtd=False))
        result['sections']=unique(etree.QName(e).localname for e in doc.iter() if isinstance(e.tag,str))
        text=' '.join(doc.itertext())
        kind='XML response'
    elif b'<html' in data[:8000].lower() or mime in ('text/html','application/xhtml+xml'):
        doc=html.fromstring(data,parser=html.HTMLParser(encoding='utf-8',no_network=True,recover=True))
        result['title']=flat(doc.findtext('.//title'))[:180]
        for e in doc.xpath('//script|//noscript|//style|//nav|//svg|//iframe|//footer|//form|//template|//head|//*[@hidden]'):
            e.drop_tree()
        article=doc.xpath('//article' if urlsplit(u).hostname=='github.com' else '//main')
        root=article[0] if article else doc
        result['sections']=unique(flat(h.text_content())[:150] for h in root.xpath('.//h1|.//h2|.//h3') if flat(h.text_content()))
        text=' '.join(root.itertext())
        kind='HTML'
    else:
        text=data.decode('utf-8-sig','replace')
        result['sections']=re.findall(r'(?m)^#+ (.{1,95})$',text)
        kind='Text'
    text=flat(text)
    if not text or (kind=='HTML' and len(text)<120):kind='Thin or script-only'
    elif kind=='HTML' and re.search('(?i)request rejected|access denied|404 not found|verify you are human|are you a robot|just a moment|page not found|domain is for sale|error 404|robot check|temporarily unavailable|checking your browser',result['title']+' '+text[:190]):kind='Error or challenge'
    result.update(kind=kind,chars=len(text),text=text)
    return result

def read_doc(u,prior=False):
    m=fetch.get_status(u)
    fn=fetch.file_for(u,'gz')
    if not m and prior:
        for folder in [WORK/'ci-community',WORK/'ci-other'/'public-docs']:
            f=folder/(fetch.digest(u)+'.json')
            if not f.exists():continue
            m=load(f)
            fn=folder/(fetch.digest(u)+('.gz' if folder.name=='ci-community' else ''))
            if m.get('status')=='ok':m.update(result='fetched',url=m.get('final_url',u))
            m['cached']=True
            break
    if m.get('result')!='fetched':return m,{}
    if not fn.exists():return m,{'kind':'Missing cached body'}
    data=gzip.decompress(fn.read_bytes())
    sha=hashlib.sha256(data).hexdigest()
    if m.get('sha256') and sha!=m['sha256']:raise ValueError('Changed receipt '+u)
    out=EXTRACT/(sha+'.json')
    if not out.exists() or (not prior and load(out)['kind'] in ('Parse failed','OpenAPI')):
        try:d=parse(data,m.get('mime',''),m.get('url',u))
        except Exception as e:d={'kind':'Parse failed','reason':type(e).__name__}
        out.write_text(json.dumps(d,ensure_ascii=False))
    return m,load(out)

def workbook():
    assignments=defaultdict(list)
    for sid,role,u in list(p.sources())+load(INTAKE/'review-docs.json'):
        assignments[u].append((sid,role))
    docs=[]
    specs=defaultdict(list)
    for u,rows in assignments.items():
        m,d=read_doc(u)
        if not m:raise ValueError('Missing receipt '+u)
        ids=unique(sid for sid,role in rows)
        report=dict(ids=ids,roles=unique(role for sid,role in rows),url=u,resolved=m.get('url',''),
            date=m.get('date',''),result=m['result'],content=d.get('kind',''),bytes=m.get('bytes',0),
            sha256=m.get('sha256',''),characters=d.get('chars',0),sections=len(d.get('sections',[])),
            operations=len(d.get('paths',[])),pages=d.get('pages',0))
        docs.append(report)
        for sid in ids:
            if d.get('paths'):specs[sid].append((u,d))
    (CACHE/'receipts.json').write_text(json.dumps(docs,indent=1))
    print(Counter(r['content'] or 'Unfetched' for r in docs))
    # Only import field names for reviewed operations, never scripts or live presets.
    # Match the longest versioned suffix, with the explicit Finto vocabulary binding.
    contracts={}
    for r in load(INTAKE/'records.json'):
        sid=r['id']
        for u,d in specs[sid]:
            for op in r['operations']:
                route=op['path']
                if sid=='public-fi-006' and route=='/rest/v1/yso/search':route='/rest/v1/{vocid}/search'
                hits=[v for v in d['paths'] if v['method']==op['method'] and
                      route.endswith(v['path']) and v['path']!='/']
                if not hits:continue
                v=max(hits,key=lambda o:len(o['path']))
                if {f[0] for f in op.get('inputs',[])}-{x['name'] for x in v['inputs']}:
                    raise ValueError('Input mismatch, review required '+sid)
                item={'url':u,'method':v['method'],'route':op['path'],'path':v['path'],
                      'inputs':v['inputs'],'codes':v['codes'],'outputs':v['outputs']}
                contracts.setdefault(sid,[]).append(item)
    print('Review candidates',len(contracts),'specifications and',sum(map(len,contracts.values())),'routes')
    (CACHE/'spec-fields.json').write_text(json.dumps(contracts,ensure_ascii=False,indent=2)+'\n')
def gaps():
    receipt=[]
    for sid,role,u in p.gaps():
        m,d=read_doc(u,True)
        receipt.append(dict(id=sid,url=u,visit='cached' if m.get('cached') else 'new' if m else 'skipped',
            result=m.get('result',m.get('status','Not a selected documentation URL')),content=d.get('kind',''),
            sections=len(d.get('sections',[])),operations=len(d.get('paths',[])),sha256=m.get('sha256','')))
    print(Counter((r['visit'],r['content'] or 'Unfetched') for r in receipt))
    (CACHE/'prior.json').write_text(json.dumps(receipt))
if __name__=='__main__':
    os.umask(0o077)
    EXTRACT.mkdir(exist_ok=True)
    if 'gaps' in sys.argv:gaps()
    else:workbook()
