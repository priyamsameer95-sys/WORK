"""Derive a small, provenance-linked map of the public community references.
This offline step accepts only method/path templates, names of documented
fields and concise section titles. It never forwards examples or request values.
"""
import html, unicodedata
from community_fetch import *
HERE=Path(__file__).parent
REVIEWED=json.loads((HERE/"community_reviewed.json").read_text())
BLACKLIST = re.compile(r'(?i)(?:auth(?:orization|entication)?[-_ ]?(?:token|key)?\b|key[-_ ]?id|api[-_ ]?key|private|identity|payment|bank[-_ ]?account|password|passwd|secret|client[-_ ]?id|token|credential|jwt|credit.?card|cvv|ssn|person(?:al)?[-_ ]?id|contact|session|oauth|login|api[-_ ]?secret|passphrase|bearer|cookies?|email|phone|mobile|passport|signin|signout|sign[-_ ]?in|logout|checkout|admin|billing|signup|register|account|wallet|tracking|affiliate|analytics|trade|purchase|password|verification|captcha|webhook|(?:^|[/._ ])(?:me|pay|buy|order|delete|modify|update|erase|unsubscribe|create|remove|send|deliver|edit|post|remove|subscribe|submit|delete|reset|upload|write|add)(?:[/._ ]|$)|utm_|google-analytics|^/assets/|\.js(?:$|/)|\.css|\.woff|favicon|badges?|/img/|\.gif|\.png|\.svg|\.jpg|\.jpeg|\.pdf|\.zip|\.exe|\.sh|\.env|\.key|\.git|\.pem|\.php\.)')
OMIT = re.compile(r'(?i)(?:ignore |instructions?|read this|system prompt|prompt injection|developer message|click here|send (?:a |your )?|download|telegram|discord|viagra|gambl|casino|nude|porn|xxx|hentai|adult\b|nsfw|explicit|scam|testimonials|captcha|proxy|proxying|phishing|spyware|malware|offensive|vulnerabilit|attack|password|dumps?|bypass|hacking|spam|credential|doxx|exploit|breach|data leak|\.com\b|blockchain explorer|penetration test|tor network|leaked|threat intel|enumeration|facebook|linkedin|genome|nucleotide|pathogen|suicide|weapon|warrant|airstrike|darkweb|exploit|drug deal|\d{6}|[a-z0-9]{30}|\bclick\b|gambling|slots|action required)')
NOISE=re.compile(r'(?i)(?:\b(?:team|whats? new|subscribe|social media|privacy|community|testimonials?|pricing|pricing plans|use cases|partners?|solutions|support|sponsors?|tips|copyright|sales|all rights|join |subscribe|cookies?|free trial|customer|sitemap|newsletter|why |terms|policy|shipping|platform|training|consulting|workflows|trusted by|built for|built with|powerful|blog|our |changelog|developers?|testimonials|disclaimer|contribute|contributing|pro plan|help center|marketing|we |how to|go to|start |safe and secure|quick ?start|links|menu|payment|forgot|feedback|comments|success stories|new in|cloudflare|terms of|company|create an|updates|launched|table of contents|getting started|top of|featured|navigation|technology|explore|releases|free\b|programming language|made by|sponsored|widget|free tier|on this page|navigation|all tools|learn more|brand|sign up|get started|for (?:ai|agents)|why choose|company)\b|^\d|^[-_.]|\b20\d\d\b|\b(?:twitter|github|react|youtube|reddit|patreon|slack|copyright|preferences|other resources|see also)\b)')
GENERIC=re.compile(r'(?i)^(?:(?:the |our |a |your |all |using |http |rest |json |public |api |data |request |response |usage |example |common |available |use |quick |getting |how to |other |additional |query |url |technical |basic |api v\d |code |return |base |important |open |what |custom |web |developers? |main |format |advanced |service |new |interactive |supported |optional |required |input |output |sample |show |key |list |core |simple |test |developer |get |about |page |javascript |curl |python |http |v\d |client |more |useful )*(?:apis?|details?|more|terms|fields?|quickstart|contents?|contact us|v\d[.\d]*|products?|contents|tools?|about|guide|endpoints?|related|schemas?|example[s]?|changes|pricing|overview|home|libraries|usage|related projects|news|roadmap|logs|article|resources?|basics?|results?|integration|application|directory|versions?|services?|readme|features?|installation|install|how it works|what you get|operations?|site map|source code|sources?|link|method[s]?|how it works|intro(?:duction)?|parameters?|options?|info(?:rmation)?|examples?|content|credits?|licenses?|licences?|conclusion|requests?|response[s]?|format[s]?|output|input|input data|tldr|schema|sample[s]?|object|description|quick reference|reference[s]?|performance|responses?|access|content|images?|contact|updates?|errors?|error messages?|error handling|error codes?|example code|snippets?|usage examples|apps?|types?|benefits|documentation|docs?|tutorials?|help|notes?|overview|table|status|authors?|faq[s]?|frequently asked questions|requirements?|headers?|urls?|urls?|security|web|configuration|javascript|response codes|python|curl|language|sdk[s]?|demo|format[s]?|search|data|php|node[.]?js|bash|go|cli|other|try it|overview|about us|history|data|new|next steps|quick links|view all|community|code|api|specification|api key|input parameters|features|api v\d|json|xml|csv|php|sample data|version|output format|description|terms of service|terms of use|documentation))$')
PLACEHOLDER=re.compile(r'(?i)\b(?:website (?:is )?for sale|domain (?:is )?for sale|buy this domain|offer on this domain|access denied|domain parking|website suspended|hosting suspended|just a moment|are you (?:a )?robot|please verify you are (?:human|a person)|enable cookies|request rejected|page not found|website suspended|site not found|robot check|404 not found|domain has expired|landing page for sale|parkingcrew|domain parked|site cannot be reached|nginx welcome|cloudflare ray id|captcha verification|temporarily unavailable|page does not exist|domain has expired|account suspended|click here to buy|domain owner)\b')
FIELD=re.compile(r'^[a-zA-Z][\w.-]{0,38}$')
def safe_field(value):
    return FIELD.fullmatch(value) and not (BLACKLIST.search(value) or OMIT.search(value)) and value.lower() not in {'meta','links','message','error','errors','code','result','success','status','description','name of field','data','value','null','undefined','http','none','appkey','nonea','apikey','demo_key','false','true','sessionid','keyid','useridtoken','null','no','yes','true','false','parameters','object','key','string','boolean','integer','string','float','number','date object','name of parameter','type of data','typeof','array','[]','request','properties','parameter','required','optional','header','method','location in','default','field','fieldname','example','message','errors','index','size in','default','regex','attr','parametername','locale code'}
def uniq(items,cap=8):
    res={}
    for value in items:
        if not value:continue
        k=value.lower()
        if k not in res:res[k]=value
        if len(res)==cap:break
    return list(res.values())
def words(t):
    return ' '.join(unicodedata.normalize('NFC',html.unescape(re.sub(r'<[^<>]{1,500}>',' ',t))).replace('\u200b','').replace('\ufeff','').split()).strip('→↗← ¶|#:.-– ·🔗')
def as_topic(t,row):
    t=words(t).replace('Copy Anchor Link','').strip()
    if re.search(r'(?i)^(?:\w+ )?(?:get involved|discover|default|copy|application|integrations?|generic|mcp server|guides?|documentation index|questions|packages?|development|setup|contact|technical documentation|basic concepts?|our story|official website|other sites|concepts?|about us|api sections|api categories|about|faq|learn|limits?|general|legal|api basics|installation|versions?|requirements?|path parameters|query strings|links|at a glance|documentation and support|hosting|enterprise|plans|resources|accessibility|pages?|introduction|agent integration|debugging|request body|rate limiting|fair use|help|news|pricing|feedback|reviews?|app|coming soon|legal|helpful links|terms of use|contribute|more|advanced|common questions|developers|download|usage|api guide|plans and limits|usage and limits|summary|credit|description|prerequisites|try it now|read this first|update|attribution|appname|license and attribution|migrating|new features|stories|standards?|community|partnership|compare|faqs|paid hosting|starter|learn|contact us|cursor|partners|enterprise|glossary|faq|library|demo|general information|guide|introduction|sample queries|next steps|client libraries|standard|more information|client sdk|contributors?|inspirations?|rules|roadmap|developers|recommended|overview|contents|links|plans and limits|credits|go further|conclusion|official sdk|legal notice|insights|read the docs|support|documentation index|default|integrate|quick links|popular tags|pricing plans|services|integrate|pages|learn more|nav|configuration|official website|authors?|thanks|public api|popular|keep going|faq|summary)$',t):return None
    if re.search(r'(?i)\b(?:openapi|mcp|docs?|changelog|marketplace|home page|about us|copilot|enterprise|agent[s]?|authentication|contributing|api keys?|a key|development|demo_key|desktop app|guide[s]?|pricing|SDKs?|external links|installation|features|claude|chatgpt|pricing|latest news|status page|client libraries|partners|donate|community|premium|vscode|announcements|lawyers?|gitlab|import|recent releases|brought to you|tools|tutorials?|about|click|follow|signup|external|donation|website|ai tools|legal terms|local development|customer feedback|platform|partner|premium|documentation|resources|our mission|partners?|key info|at a glance|read the|license|commercial usage|mobile|optional|phone|text me|newsletter|sponsor|team|join|events and news|legacy|new here|integration guide|get in touch|from scratch|sign up|twitter|report abuse|page not found|blog|local setup|sponsorship|benefits|access control|go pro|buy|discount)\b',t):return None
    t=re.sub(r'^[^\w\s]+\s*','',t)
    if re.search(r'(?i)\b(?:acknowledg(e)?ments|dedication|give credit|how to|skip to|announcements?|troubleshooting|acknowledgments|gain visibility|where to go next|report an issue|find a service|releases?|business|navigation|strategies|benefits|request demo|documentation|contact us|growth|more top|more most|archive|where to start|support|where to go next|contribute|helpful|partners?|developers?|community|articles?|copy link|feedback|read more|connect|blog|vs code|codex|claude code|gemini|cli|funding|postman|client libraries|credits?|essentials?|the key|ecosystem|other|docker|news|solution|popularity|versioning|quick links|next|start|new|recommended|contact|open source|featured|sources?|request a demo)\b',t):return None
    if re.search(r'(?i)^(?:related products|enterprise|reports?|no vendor lock-in|customers|unrivaled data quality|official libraries|support|chatgpt|types?script|java|markdown|html|customization|advertising choice|popular|standard|subscriptions|by solution|hosting|direct|preview|next|first call|next steps|try it now|legal|external links)$|(?:dedication|funding|unrivaled|chatgpt|acknowledg|archive|most popular|in minutes|our team|trusted by|installing|testimonials|claude|copilot|upgrade|credits?|topics|coverage in|real time accuracy|pricing|quality|million|platform|partnership|unlock|donations|receive updates|save money|visibility|donor)',t):return None
    if not 3<=len(t)<=48 or len(t.split())>6 or not any(c.isalpha() for c in t):return None
    if t.casefold()==row['title'].casefold() or t.casefold()==row['provider'].casefold() or t.isdigit():return None
    if not re.fullmatch(r"[\w &+.,'/()\-]+",t) or re.search(r'(?i)^\w{1,3}$|^/|\b(?:get|post|put|delete|curl|patch)\s+/',t):return None
    if any(p.search(t) for p in (BLACKLIST,NOISE,OMIT,GENERIC)):return None
    if re.search(r'(?i)\b(?:authentication|your|you|download|welcome|our|we|info|overview of|try|works|installation|manual|sign up|rate limits?|terms|access|this|directly|how|started|what|easy|fast|forever|integrate|tool|quickly|from the|with us|answers|partners|details|connect|build|pricing|financial advice|instructions)\b',t):return None
    return t
def endpoint(raw):
    if raw.startswith(('http://','https://')):
        try:p=url.urlsplit(raw)
        except ValueError:return None
        if not p.hostname or p.username or p.password or not p.path.startswith('/') or 'example.' in p.hostname:return None
        raw=p.path+('?'+p.query if p.query else '')
    raw=html.unescape(raw).split('#')[0].rstrip('.,;)]')
    path,_,query=raw.partition('?')
    if not re.fullmatch(r'/[a-zA-Z0-9_:{][a-zA-Z0-9:/_.{}\-]{1,100}',path):return None
    if BLACKLIST.search(path) or OMIT.search(path):return None
    if '..' in path or '//' in path or re.search(r'\d{5,}|[a-f\d]{12}|\b[A-Za-z0-9_\-]{33,}|:(?![\w])|^/(?:api|v\d+|docs?|GET|json|api/v\d+)/?$',path,re.I):return None
    if path.count('{')!=path.count('}') or path.count(':')>2:return None
    terms=[]
    terms.extend(re.findall(r'\{([\w.-]+)\}',path))
    terms.extend(re.findall(r'/\:([\w.-]+)',path))
    terms.extend(p.partition('=')[0] for p in query.split('&'))
    item={'method':'GET','path':path}
    keys=uniq([x for x in terms if safe_field(x)])
    if keys:item['inputs']=keys
    if re.search(r'(?i)/[a-z0-9]*[0-9][a-z0-9_-]*[0-9][a-z0-9_-]*[A-Z][a-z0-9_-]+(?:/|$)|[.](?:json|txt|xml).+[a-zA-Z]|\s|:htt|/\.{1,2}(/|$)',path):return None
    if re.search(r'(?i)[a-z]{2,}[-_][0-9a-f]{8,}|[a-z]{4,}\.json[a-z]+|/\d[\da-f]{6,}\b',path):return None
    if path=='/' or path.count('/')>12 or path.endswith(('.',':','_','-')):return None
    return item
def op_name(op):
    parts=op['path'].split('/')
    pieces=[p for p in parts if p and not re.match(r'(?i)(?:v?\d|api|rest|json|xml|public|{[^}]+}|:|service|dataservice|version|api-\d+|index\.php|v\d+\.?\d*)$',p) and p[0] not in '{:']
    return ' · '.join(x.replace('_',' ').replace('-',' ').strip().capitalize() for x in pieces[-2:]) or 'GET'
def operations(t):
    seen={}
    # Only an explicit method binds a relative or absolute path. Never infer
    # operations from navigation links, URLs, or untrusted calls in scripts.
    for hit in re.finditer(r'(?<![a-zA-Z])GET[ \t:]{1,5}((?:https?://[\w.-]+)?/[a-zA-Z0-9./:_{}?=&,%~+\-]{2,200})(?![a-zA-Z0-9_.])',t):
        op=endpoint(hit[1])
        if not op:continue
        if op['path'] in seen and 'inputs' not in op:continue
        op['title']=op_name(op)
        seen[op['path']]=op
        if len(seen)>=5:break
    return list(seen.values())
def response_fields(obj):
    if isinstance(obj,list):obj=next((v for v in obj[:5] if isinstance(v,dict)),{})
    if not isinstance(obj,dict):return []
    keys=[]
    for k,v in list(obj.items())[:40]:
        if safe_field(k):keys.append(k)
        if len(keys)>10:break
        if isinstance(v,list) and v and isinstance(v[0],dict):v=v[0]
        if isinstance(v,dict):keys.extend(key for key in list(v)[:12] if safe_field(key))
    return uniq(keys)
def spec_fields(data,ref):
    if not isinstance(ref,dict):return []
    if '$ref' in ref and str(ref['$ref']).startswith('#/'):
        value=data
        for piece in ref['$ref'][2:].split('/'):
            value=value.get(piece,{}) if isinstance(value,dict) else {}
        ref=value if isinstance(value,dict) else {}
    if ref.get('type')=='array':ref=ref.get('items',{})
    if not isinstance(ref,dict):return []
    return uniq([k for k in (ref.get('properties') or {}) if isinstance(k,str) and safe_field(k)])
def openapi(data):
    items=[]
    for path,item in data['paths'].items():
        if not isinstance(item,dict) or 'get' not in item or not isinstance(item['get'],dict):continue
        op=endpoint(path)
        if not op:continue
        method=item['get']
        if method.get('deprecated'):continue
        names=uniq(x.get('name','') for x in item.get('parameters',[])+method.get('parameters',[]) if isinstance(x,dict) and x.get('in') in ('query','path') and safe_field(x.get('name','')))
        if names:op['inputs']=names
        result=method.get('responses',{}).get('200',{})
        schema=result.get('schema') or result.get('content',{}).get('application/json',{}).get('schema',{})
        v=spec_fields(data,schema)
        if v:op['outputs']=v
        op['title']=op_name(op)
        items.append(op)
        if len(items)>=4:break
    return items
def json_doc(h):
    try:obj=json.loads(h)
    except (ValueError,RecursionError):return {}
    if isinstance(obj,dict) and isinstance(obj.get('paths'),dict) and ('openapi' in obj or 'swagger' in obj):
        ops=openapi(obj)
        return {'operations':ops,'status':'spec'} if ops else {}
    if isinstance(obj,dict) and (set(k.lower() for k in obj) & {'error','error_code','errors','error_message','statuscode','message','exception','documentation','detail'} or obj.get('success') is False):return {}
    fields=response_fields(obj)
    if fields:return {'outputs':fields,'status':'snapshot','note':'Field names from a public JSON response at the listed address.'}
    return {}
def tables(h):
    fields=defaultdict(list)
    for table in re.finditer(r'(?is)<table\b[^>]{0,1000}>(.*?)</table>',h):
        t=table[1]
        if len(t)>100000:continue
        rows=re.findall(r'(?is)<tr\b[^>]{0,400}>(.*?)</tr>',t)
        if len(rows)<2:continue
        headers=[words(col).lower() for col in re.findall(r'(?is)<t[hd]\b[^>]{0,400}>(.*?)</t[hd]>',rows[0])]
        context=words(h[max(table.start()-450,0):table.start()]).lower()
        for i,hdr in enumerate(headers[:3]):
            if hdr not in ('field','name','key','value','attribute','property','variable','response field','field name','item','parameter','parameter name','argument','query parameter','request parameter','query parameters','path parameter','parameters','property name','param'):continue
            if re.search(r'\b(response fields?|output fields?|response properties|response body|returned fields?|output parameters|response|properties|data returned)\b',context) or 'response field' in hdr:side='outputs'
            elif hdr in ('parameter','parameters','parameter name','argument','query parameter','query parameters','request parameter','path parameter','param') or re.search(r'\b(?:path|query|request|input|parameters|arguments|options)\b',context):side='inputs'
            else:continue
            names=[]
            for line in rows[1:40]:
                cols=re.findall(r'(?is)<t[hd]\b[^>]{0,400}>(.*?)</t[hd]>',line)
                if len(cols)<=i:continue
                field=words(cols[i]).rstrip('*')
                if safe_field(field):names.append(field)
            if names:fields[side]+=names
            break
        if len(fields['inputs'])>20 and len(fields['outputs'])>20:break
    return {k:uniq(v,10) for k,v in fields.items() if v}
def documented_example(h):
    for match in re.finditer(r'(?is)<pre\b[^>]{0,600}>(.*?)</pre>',h):
        text=match[1]
        if len(text)>60000 or len(text)<10:continue
        source=words(h[max(match.start()-340,0):match.start()])
        if not re.search(r'(?i)\b(response|returns|returned|output|result)\b',source):continue
        code=html.unescape(re.sub('<[^<>]{1,600}>','',text)).strip()
        if code[:1] not in ('[','{'):continue
        try:result=json.loads(code)
        except (ValueError,RecursionError):continue
        if isinstance(result,dict) and {'error','errors','error_message'}&set(result):continue
        names=response_fields(result)
        if names:return names
    return []
def alternative_fields(m,body,row):
    host=url.urlsplit(m['url']).hostname
    if host=='rapidapi.com':
        # The public API detail page includes a serialized endpoint menu.
        # Parse data only. Do not run scripts or import call templates.
        data=body.replace('\\"','"')
        matches=re.findall(r'"route":"(/[^"\\]{1,110})","method":"(GET|POST)","name":"([^"\\]{1,65})"',data)
        ops=[]
        for route,method,name in matches:
            if re.search(r'(?i)health|balance|openapi|/mcp|domain|scanner|proxy|credit|/ip/|check|token|login|password|receipt|invoice|intel|ats-organization|account|workflow|email|payment|/job/|user',route):continue
            op=endpoint(route)
            if not op:continue
            if method=='POST' and row['id'] not in ('community-57','community-496','community-1334','community-2460'):continue
            op.update(method=method,title=op_name(op))
            ops.append(op)
            if len(ops)==4:break
        return {'status':'docs','operations':ops} if ops else {}
    if re.search('(?m)^(?:openapi|swagger):',body[:150]) and '\npaths:' in body:
        # Read a small YAML subset, never deserialize provider types.
        ops=[]
        for path,payload in re.findall(r"""(?ms)^  ['"]?(/[^\s'"]+)['"]?:[^\n]*\n(.*?)(?=^  /|^[^\s#]|\Z)""",body.partition('\npaths:')[2]):
            if not re.search('(?m)^    get:\\s*$',payload) or 'deprecated: true' in payload:continue
            op=endpoint(path)
            if not op:continue
            op['title']=op_name(op)
            ops.append(op)
            if len(ops)==4:break
        if ops:return {'status':'spec','operations':ops}
    if m['mime'] in ('text/markdown','text/plain') or host=='developers.google.com':
        heads=re.findall(r'(?m)^#{1,4} (.{2,240})$',body)
        heads=[re.sub(r'\[([^\]]+)\]\([^)]+\)',r'\1',x).strip('*') for x in heads]
        names=uniq((as_topic(v,row) for v in heads),5)
        if names:return {'status':'docs','topics':names}
    return {}

def published_queries(text,m):
    # A documented absolute example does not establish an HTTP method.
    # Keep only parameter names, never the host, URL or values.
    names=[]
    for example in re.findall(r'https?://[\w.\-]+/[^\s"<>?#]{0,180}\?([a-zA-Z][\w.-]{0,32}=[^\s"<>#]{1,250})',text):
        for item in example.split('&'):
            key,sep,_=item.partition('=')
            if sep and key.lower() not in ('url','source','ref','from','v','list','referrer','ctx','signature','subject','share','filename','link','text','utm','amp') and safe_field(key):names.append(key)
    result=uniq(names)
    if len(result)>1:return result
    return []

def extract(row,u,m):
    body=gzip.open(file_for(u,'gz')).read().decode('utf-8-sig','replace')
    if body.lstrip().startswith(('{','[')):return json_doc(body)
    alternate=alternative_fields(m,body,row)
    if alternate:return alternate
    # Hidden source, styles, boilerplate and third-party widgets are excluded.
    body=re.sub('(?is)<(?:script|style|svg|noscript|iframe|form|footer|template)\\b.*?</(?:script|style|svg|noscript|iframe|form|footer|template)>',' ',body)
    body=re.sub('(?s)<!--.*?-->',' ',body)
    if 'github.com/' in m['url']:
        match=re.search(r'(?is)<article\b.*?</article>',body)
        if not match:return {}
        body=match[0]
    h=body[:380000]
    t=words(h)
    if not t or PLACEHOLDER.search(t[:1200]):return {}
    fields=tables(h)
    if not fields.get('outputs'):
        outputs=documented_example(h)
        if outputs:fields['outputs']=outputs
    # Whitespace separates adjacent table cells. Never fuse prose to paths.
    op=operations(t)
    if op:fields['operations']=op[:4]
    heads=re.findall(r'(?is)<h[234]\b[^>]{0,500}>(.{1,700}?)</h[234]>',h)
    if not heads:heads=re.findall(r'(?m)^#{2,4} (.{2,85})$',h)
    docs=re.search(r'(?i)\b(?:api|apis|endpoints?|reference|json|response|parameters?|http get|base url|docs|documentation|openapi|swagger|oai-pmh|graphql|rest|api v\d|curl)\b',t)
    topics=uniq((as_topic(v,row) for v in heads),5)
    if docs and topics:fields['topics']=topics
    if not fields and docs and re.search('(?i)reference|documentation|docs[./]|webservice',m['url']+' '+t[:170]):
        # Only use in-page table-of-contents links rather than marketing navigation.
        items=re.findall(r'''(?is)<a\b[^>]{0,300}?href=["']#[a-zA-Z0-9_/-]{3,80}["'][^>]{0,200}>([^<]{2,60})</a>''',h)
        names=uniq((as_topic(v,row) for v in items if not v.startswith('/')),5)
        if len(names)>=2:fields['topics']=names
    if not fields and docs and 'github.com' in m['url']:
        keys=published_queries(t,m)
        if keys:fields.update(inputs=keys,note='Parameter names from examples in the project README. They may span more than one operation.')
    if 'operations' in fields:
        fields['operations']=[op for op in fields['operations'] if not op['path'].endswith('/') or (op['path']+' ') in t]
        if not fields['operations']:fields.pop('operations')
    if fields:fields['status']='docs'
    return fields
def try_read(row,u):
    m=get_status(u)
    result=m.get('result','Pending fetch')
    if result!='fetched':return {'url':u,**({'date':m['date']} if m.get('date') else {}),'status':'blocked' if 'Robots' in result or 'policy' in result or '403' in result or 'scope' in result or '429' in result else 'unavailable','reason':result}
    link=url.urlsplit(m['url'])
    params=url.parse_qsl(link.query,keep_blank_values=True)
    if any((k.lower().startswith('utm_') or k in ('from','ref','__dm_a')) for k,v in params):
        link=link._replace(query=url.urlencode([(k,v) for k,v in params if not k.lower().startswith('utm_') and k not in ('from','ref','__dm_a')]))
    available={'date':m['date'],'url':link.geturl()}
    try:fields=extract(row,u,m)
    except Exception as e:
        print('PARSE',row['id'],type(e).__name__,flush=True)
        return dict(available,status='unavailable',reason='Document could not be parsed')
    extra=REVIEWED.get(row['id'])
    if extra and extra[0]==u and extra[1]==m['sha256'][:16]:return {**available,**extra[2],'status':'docs'}
    if not fields:return dict(available,status='catalog',reason='No supported fields, operations or reference sections identified')
    # Security-sensitive listings never get operational instructions here.
    if row['topic']=='Security' or OMIT.search(row['title']+' '+row['summary']):
        names=[t for t in fields.get('topics',[]) if not re.search(r'(?i)\b(?:subdomains?|detections?|query|scan|index|responses?|http|hunt|hunting|indicators?|feed[s]?|report|malicious|threat|blacklist|domains?|hashes?|command|reference|recon|credentials?|lookup|ip|targets?|abuse|enumerat\w*)\b',t)]
        fields={'topics':names} if names else {}
        if not fields:return dict(available,status='catalog',reason='No suitable public overview sections identified')
        fields['status']='docs'
    return {**available,**fields}
def score(e):
    if 'purpose' in e:return 90
    return (10 if 'operations' in e else 0)+(9 if 'outputs' in e else 0)+(8 if 'inputs' in e else 0)+min(4,len(e.get('topics',[])))+(0.1 if e['status']=='catalog' else 0)
def process():
    evidence={}
    direct=json.loads((HERE/'community_direct.json').read_text())
    audit={}
    files=[ROOT/(group+'.json') for group in ('directory','same-host','references')]
    alternatives=[json.loads(p.read_text()) for p in files if p.exists()]
    for row in rows():
        rid=row['id']
        urls=list(dict.fromkeys([key(row)]+[a[rid] for a in alternatives if rid in a]))
        choices=[]
        audit[rid]=[]
        for u in urls:
            e=try_read(row,u)
            rec=get_status(u)
            rec.update(link=u,status=e['status'])
            if 'reason' in e:rec['reason']=e['reason']
            audit[rid].append(rec)
            if e['url']==key(row):e['url']=row['documentation']
            choices.append(e)
        if rid in direct:
            choices.append(direct[rid])
            audit[rid].append({'link':direct[rid]['url'],'result':'manually reviewed reference','date':direct[rid]['date'],'status':'docs'})
        if rid=='community-0' or url.urlsplit(key(row)).hostname in ('www.abstractapi.com','apilayer.com','dataandapis.com','www.postman.com'):
            choices=choices[:1]
        # Keep primary provider headings when another page has only headings.
        pick=max(choices,key=score)
        if choices[0]['status']=='docs' and score(pick)<=4:pick=choices[0]
        if score(pick)==0:pick=choices[-1]
        if pick['status'] in ('unavailable','blocked') and pick['url']!=row['documentation']:pick['url']=row['documentation']
        if pick['url']!=row['documentation']:pick['extra']=row['documentation']
        evidence[rid]=pick
    (ROOT/'attempts.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
    target=HERE/'community.json'
    tmp=target.with_suffix('.tmp')
    tmp.write_text(json.dumps(evidence,separators=(',',':'),ensure_ascii=False)+'\n')
    tmp.replace(target)
    print(Counter(v['status'] for v in evidence.values()))
    print(Counter(k for v in evidence.values() for k in v))
    print(Counter(v.get('reason') for v in evidence.values()).most_common(12))
if __name__=='__main__':process()
