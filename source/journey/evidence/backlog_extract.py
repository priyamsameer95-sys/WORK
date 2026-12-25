"""Private, offline reference review. Only explicitly labelled operations,
query names, table headers and response keys can reach the evidence overlay.
Do not import example values, external code, user accounts or scripts.
"""
from backlog_fetch import *
from backlog_links import related,follow
from extract_sources import parse, flat
from community_extract import safe_field,endpoint,uniq,response_fields,op_name,BLACKLIST,OMIT
from lxml import html
from functools import lru_cache
IGNORE=re.compile(r'(?i)(?:domain (?:has expired|available|for sale)|domain is for sale|buy this domain|404 not found|parkingcrew|verify you are|hcaptcha|page not found|discontinued|api (?:has been )?shut down|casino|temporarily offline|coming soon|403 forbidden|domain parking|malware|penetration testing|vulnerability|breach database|passwords|phishing|threat intelligence|captcha solver)')
EXCLUDE=re.compile(r'(?i)^(?:url|note|example|content-type|accept|api|x-.*|size of|id of|endpoint|optional|required|usage|resource|returns|parameters?|response|output|body|header|authorization|formatting|description|utf-8|access|http|https|error|query parameters?|type|props|default value|null|id_token|etag|params?|property|authorization|example|kind of|ok|type of|headers|limit \(optional\))$')
def names(values):
    return uniq([s for s in values if isinstance(s,str) and safe_field(s) and not EXCLUDE.match(s)],14)
def record(t,op):
    route=op['path']
    if re.match(r'(?i)^/(?:docs?|reference|guide|assets|static|openapi|swagger|api-docs|example|foo|bar|api/example)(/|$)',route):return
    if route.count('{')!=route.count('}') or route.endswith(('/v','/-','/{','/api/','/:')):return
    old=t.get(route)
    if not old or len(op.get('inputs',[]))>len(old.get('inputs',[])):t[route]=op
def spec(d):
    ops={}
    for p in d['paths']:
        if p['method']!='GET':continue
        op=endpoint(p['path'])
        if not op:continue
        for side,fields in [('inputs',[x['name'] for x in p['inputs'] if x['location'] in ('path','query')]),('outputs',p['outputs'])]:
            fields=names(fields)
            if fields:op[side]=fields
        op['title']=op_name(op)
        record(ops,op)
    return sorted(ops.values(),key=lambda op:(-bool(op.get('outputs')),-bool(op.get('inputs'))))[:6]
def header(e):
    h=e.xpath('preceding::*[self::h1 or self::h2 or self::h3 or self::h4 or self::h5 or self::strong or self::p][1]')
    return flat(h[-1].text_content())[-170:].lower() if h else ''
def fields(raw):
    doc=html.fromstring(raw,parser=html.HTMLParser(no_network=True,recover=True,encoding='utf-8'))
    for e in doc.xpath('//script|//style|//svg|//nav|//footer|//form|//template|//head|//aside|//noscript'):e.drop_tree()
    found=defaultdict(list)
    for table in doc.xpath('//table|//dl')[:50]:
        h=header(table)
        if table.tag=='table':
            lines=table.xpath('.//tr')[:35]
            if len(lines)<2:continue
            hdr=[flat(c.text_content()).lower().strip(':*') for c in lines[0].xpath('./th|./td')]
            col=next((i for i,w in enumerate(hdr) if re.fullmatch(r'(?:(?:request |query |path |url |input |output |response )?(?:parameters?|param|field|argument|attribute|key|property|variable)(?: name)?|name)',w)),None)
            if col is None:continue
            h+=' '+hdr[col]
            vals=[flat(c[col].text_content()).strip(' `*') for line in lines[1:] if len(c:=line.xpath('./th|./td'))>col]
        else:vals=[flat(c.text_content()).split(' ')[0].strip('`:*') for c in table.xpath('./dt')[:40]]
        if re.search(r'\b(?:response (?:fields?|objects?|properties|parameters|body|attributes)|output|returned|returns|response$|response field|response name)\b',h):side='outputs'
        elif re.search(r'\b(query|input|parameters?|request|argument|param)\b',h):side='inputs'
        else:continue
        found[side]+=names(vals)
    examples=[]
    for e in doc.xpath('//pre|//code[not(ancestor::pre)]')[:130]:
        code=e.text_content().strip()
        if not 5<=len(code)<=120000:continue
        if code[:1] in '[{' or re.match('(?i)^(?:get |curl |https?://)',code):
            examples.append((header(e),code))
    return found,examples
def extract(data,m):
    d=parse(data,m['mime'].split(';')[0],m['url'])
    kind=d['kind']
    text=d['text']
    res=dict(kind=kind,heading=d['title'][:115],chars=len(text))
    if IGNORE.search(d['title']+' '+text[:300]):res['kind']='Unrelated or withdrawn';return res
    info={}
    if kind=='OpenAPI':
        ops=spec(d)
        if ops:info['operations']=ops
    elif kind in ('HTML','Text'):
        if kind=='HTML':found,blocks=fields(data)
        else:
            found=defaultdict(list)
            plain=data.decode('utf8','replace')
            blocks=[(plain[max(x.start()-180,0):x.start()].lower(),x[1].strip()) for x in re.finditer(r'(?s)```[a-zA-Z]*\s*\n(.{4,95000}?)```',plain)]
        ops={}
        for hit in re.finditer(r'(?<![a-zA-Z])GET[\s:]{0,5}((?:https?://[\w.-]+)?/[a-zA-Z0-9./:_{}?=&,%~+\-]{2,230})(?![a-zA-Z0-9_.{<])',text):
            op=endpoint(hit[1])
            if op:record(ops,op)
        for h,chunk in blocks:
            code=chunk.strip()
            # A JSON request body is not evidence for the response.
            if code[:1] in '[{' and re.search(r'\b(response|result|returns|output|returned)\b',h) and not re.search(r'\b(?:error|request body|post body)\b',h):
                try:obj=json.loads(code)
                except (RecursionError,ValueError):continue
                if isinstance(obj,dict) and {'error','errors','error_message','error_code'}&set(obj):continue
                found['outputs']+=names(response_fields(obj))
            elif len(code)<3200 and re.match(r'(?i)^(?:curl |https?://|get )',code):
                if re.search(r'(?i)(?:--(?:data|form|json|upload)| -[dFT]\b|-X\s*(?:POST|DELETE|PUT|PATCH)|--request\s+(?!GET))',code):continue
                hit=re.search(r'https?://[a-zA-Z0-9._:/\-{}?=%,+&~]{5,300}',code)
                if not hit or not related(m['url'],hit[0]):continue
                op=endpoint(hit[0])
                if not op:continue
                if re.match(r'(?i)^(?:curl |get )',code):record(ops,op)
                elif op.get('inputs') and re.search(r'\b(?:url|request|example|query|endpoint|usage|parameters?)\b',h):
                    found['inputs']+=op['inputs']
        if ops:
            info['operations']=list(ops.values())[:6]
            for op in info['operations']:op['title']=op_name(op)
        for side in ['inputs','outputs']:
            items=names(found[side])
            if len(items)>=2 or items and ops:info[side]=items
    if info:
        res['proof']=dict(status='spec' if kind=='OpenAPI' else 'docs',date=m['date'],url=m['url'],**info)
    return res
@lru_cache(None)
def read_page(u):
    m=f.get_status(u)
    if m.get('result')!='fetched':return {'kind':m.get('result','Not fetched')}
    p=ROOT/'parsed'/(m['sha256']+'.json')
    if p.exists() and (s:=load(p)).get('source')==m['url']:return s
    try:parsed=extract(gzip.decompress(f.file_for(u,'gz').read_bytes()),m)
    except Exception as e:parsed=dict(kind='Parse error',message=type(e).__name__+' '+str(e)[:60])
    parsed['source']=m['url']
    write(p,parsed)
    return parsed
def sources():
    out=defaultdict(list)
    for stem in ('seeds','linked','depth','extra'):
        path=ROOT/(stem+'.json')
        if path.is_file():
            for k,ls in load(path).items():out[k].extend(ls)
    return out
def score(p):
    return 30*(p['status']=='spec')+sum(min(4,len(p.get(s,[]))) for s in ('inputs','outputs'))+sum(3+len(op.get('inputs',[]))+len(op.get('outputs',[])) for op in p.get('operations',[])[:3])
def compile_review():
    init()
    (ROOT/'parsed').mkdir(exist_ok=True)
    a=rows()
    links=sources()
    picks={}
    nexts={}
    kinds=Counter()
    for k,us in links.items():
        options=[]
        for u in us:
            d=read_page(u)
            kinds[d['kind']]+=1
            if d.get('proof'):options.append((score(d['proof']),u,d['proof']))
        if options:
            _,u,p=max(options,key=lambda x:x[0])
            picks[k]=dict(uri=u,proof=p)
        elif not (ROOT/'depth.json').exists():
            opts=Counter()
            for u in us:
                for v,s in follow(u,'').items():
                    if v not in us and not f.file_for(v).exists() and s>=33:opts[v]=max(s,opts[v])
            if opts:nexts[k]=[v for v,_ in opts.most_common(3)]
    if nexts:write(ROOT/'depth.json',nexts)
    write(ROOT/'picks.json',picks)
    print(kinds.most_common(10),len(picks),'picks',len(nexts),'more sources')
if __name__=='__main__':compile_review()
