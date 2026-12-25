"""Public GET plans are compiled once. Only scalar declared values can change at runtime."""
from post_reads import reviewed_post
from datetime import date, datetime
from urllib.parse import parse_qsl, urlsplit, unquote, unquote_plus, quote
import re, math

FORMATS={'json','csv','text','xml','image','svg'}
FIXED_HEADERS={'accept','user-agent','x-v','x-min-v','digitraffic-user','pagesize','pagenumber','accept-language'}
RESERVED=re.compile(r'(?i)(?:password|token|secret|^auth|(?:^|[_-])session|signature|credential|apikey|api[_-]key|^key$|callback|webhook|(?:url|uri)$|^redirect|^proxy|^host$|^endpoint$|^sql$|^sparql$|^headers?$|^__|^constructor$|^prototype$)')
KINDS={'integer','number','date','text','enum','slug','month','year','iso','country','modis','compact','bbox','range','identifier'}
class Invalid(ValueError):pass

def valid(field,value):
    label=field['label']
    kind=field['type']
    if type(value) is not str or len(value)>180 or re.search(r'[\x00-\x1f\x7f]',value):
        raise Invalid('Invalid value for '+label+'.')
    if not value and field.get('optional'):return
    if not value or value!=value.strip():raise Invalid('Enter a value for '+label+'.')
    if 'path' in field and (not re.fullmatch(r'[A-Za-z0-9_.;-]+',value) or '..' in value or value=='.'):
        raise Invalid('Invalid path value for '+label+'.')
    if kind=='enum':
        if value not in field['values']:raise Invalid('Choose a listed value for '+label+'.')
        return
    if kind in ('number','integer','year'):
        pattern=r'-?\d{1,14}(?:\.\d{1,12})?' if kind=='number' else r'-?\d{1,14}'
        if not re.fullmatch(pattern,value,re.ASCII):raise Invalid('Enter a valid '+kind+' for '+label+'.')
        lo,hi=field.get('min',-10**12),field.get('max',10**12)
        if not lo<=float(value)<=hi:raise Invalid(f'{label} must be between {lo} and {hi}.')
        return
    if kind in ('date','month','modis','compact','range'):
        try:
            if kind=='range':
                start,end=value.split('/')
                ds=[datetime.strptime(v,'%Y-%m-%dT%H:%M:%SZ') for v in (start,end)]
                if ds[0]>ds[1] or (ds[1]-ds[0]).days>366: raise ValueError
                return
            fmt={'date':'%Y-%m-%d','month':'%Y-%m','modis':'A%Y%j','compact':'%Y%m%d'}[kind]
            dt=datetime.strptime(value,fmt)
            if dt.strftime(fmt)!=value:raise ValueError
        except ValueError:raise Invalid('Enter a valid date for '+label+'.')
        return
    if kind=='bbox':
        bits=value.split(',')
        if len(bits)==5 and bits[-1]=='EPSG:4326':bits.pop()
        if len(bits)!=4 or not all(re.fullmatch(r'-?[0-9]{1,3}(?:\.[0-9]{1,9})?',x) for x in bits):
            raise Invalid('Enter four decimal coordinates separated by commas.')
        a,b,c,d=map(float,bits)
        if field.get('latFirst'):a,b,c,d=b,a,d,c
        if not (-180<=a<c<=180 and -90<=b<d<=90):raise Invalid('Check the order and range of your coordinates.')
        return
    if kind=='iso' and not re.fullmatch('[a-zA-Z]{2,3}',value):raise Invalid('Use a two or three letter country code.')
    if kind=='country' and not re.fullmatch('[A-Za-z]{3}(;[A-Za-z]{3}){0,4}',value):raise Invalid('Use three-letter country codes separated by semicolons.')
    if kind=='slug' and not re.fullmatch('[A-Za-z0-9_-]{1,100}',value):raise Invalid('Use letters, digits, underscores or dashes for '+label+'.')
    if kind=='identifier' and not re.fullmatch(r'[A-Za-z0-9_.-]{1,75}',value):raise Invalid('Check the identifier for '+label+'.')
    if kind not in KINDS or re.search(r'[<>{}\\&=?#%|\x60]|://|(?:^|\s)//|\.\.',value):
        raise Invalid('Use plain text for '+label+'.')

# Both values of a pair use the same format, including ordinal dates.
DATE_PAIRS = {'startDate':'endDate', 'start':'end', 'startPeriod':'endPeriod',
              'fromdate':'todate', 'from':'to'}

def date_constraints(fields):
    by_key = {f['key']: f['type'] for f in fields}
    for start, end in DATE_PAIRS.items():
        kind = by_key.get(start)
        if kind in ('date','compact','modis') and kind == by_key.get(end):
            pair = {'start':start, 'end':end}
            if kind in ('compact','modis'):
                pair['maxDays'] = 366
            yield pair

# These read-only feeds require fixed dates and pagination, including for
# their first page. Never accept a filter expression supplied by a visitor.
NSW_PLANS = {'https://api.apps1.nsw.gov.au/eplanning/data/v0/'+name for name in ('OnlineCDC','OnlineDA')}
NSW_HEADERS = {'PageSize':'1','PageNumber':'1',
               'filters':'{"filters":{"LodgementDateFrom":"2026-10-01","LodgementDateTo":"2026-10-20"}}'}

def prepare_plan(raw):
    p=dict(raw)
    parts=urlsplit(p['url'])
    if not p['url'].isascii() or len(p['url'])>4096 or parts.scheme!='https' or parts.fragment or not parts.hostname:
        raise Invalid('Expected a concrete public URL.')
    if p.get('method','GET')!='GET' or 'body' in p:
        if not reviewed_post(p):raise Invalid('Unrecognized read-only operation.')
        p['fields']=[]
        return p
    headers=p.get('headers') or {}
    if p['url'] in NSW_PLANS:
        if headers!=NSW_HEADERS or p.get('fields'):raise Invalid('Invalid planning feed defaults.')
    elif not isinstance(headers,dict) or any(k.lower() not in FIXED_HEADERS or not isinstance(v,str) or not re.fullmatch(r'[\x20-\x7e]{1,196}',v) for k,v in headers.items()):
        raise Invalid('Unrecognized fixed header.')
    if p.get('format','json') not in FORMATS:raise Invalid('Unknown response format.')
    if p.get('format')=='svg' and (parts.netloc!='github-readme-stats.vercel.app' or
            parts.path not in ('/api','/api/top-langs/','/api/pin/')):
        raise Invalid('Unreviewed card endpoint.')
    fields=[]; seen=set()
    pairs=parse_qsl(parts.query,keep_blank_values=True)
    path=parts.path[1:].split('/')
    for spec in p.get('fields',[]):
        f=dict(spec)
        k=f['key']
        if k in seen or RESERVED.search(k) or not re.fullmatch(r'[\w.$\[\]:-]{1,80}',k) or f['type'] not in KINDS:
            raise Invalid('Unsupported parameter '+k)
        seen.add(k)
        if f.get('type')=='enum':f['values']=[str(x) for x in f['values']]
        if 'path' in f:
            if type(f['path']) is not int or f['path']<0 or f['path']>=len(path) or f.get('optional'):raise Invalid('Invalid path template')
            value=unquote(path[f['path']])
        else:
            matches=[v for key,v in pairs if k==key]
            if len(matches)>1 or (not matches and not f.get('optional')):raise Invalid('Check URL parameter '+k)
            value=matches[0] if matches else ''
        f['default']=value
        valid(f,value)
        fields.append(f)
    p['fields']=fields
    constraints = list(date_constraints(fields))
    if constraints:
        p['dateRanges'] = constraints
    return p

def encode(v):
    return quote(v,safe="~()*!.'-_")

def render(plan,params):
    if type(params) is not dict:raise Invalid('Expected named parameters.')
    fields={f['key']:f for f in plan.get('fields',[])}
    if not params.keys()<=fields.keys():raise Invalid('Only listed parameters can be changed.')
    changed={}
    vals={}
    for k,f in fields.items():
        v=params.get(k,f['default'])
        valid(f,v)
        vals[k]=v
        if v!=f['default']:changed[k]=v
    if plan.get('format')=='svg':
        if not re.fullmatch(r'[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)*',vals.get('username','')) or len(vals['username'])>39:
            raise Invalid('Enter a GitHub username without @ or a profile URL.')
        if vals.get('repo') in ('.','..'):raise Invalid('Enter the repository name.')
    if not changed:return plan['url']
    for pair in date_constraints(fields.values()):
        start,end=pair['start'],pair['end']
        if not vals[start] or not vals[end]:continue
        if vals[end] < vals[start]:
            raise Invalid('Choose an end date on or after the start date.')
        if 'maxDays' in pair:
            fmt = 'A%Y%j' if fields[start]['type']=='modis' else '%Y%m%d'
            if (datetime.strptime(vals[end],fmt)-datetime.strptime(vals[start],fmt)).days>pair['maxDays']:
                raise Invalid('Choose an end date within 366 days of the start date.')
    url=plan['url']
    base,_,query=url.partition('?')
    root,_,path=base[8:].partition('/')
    chunks=path.split('/')
    for k,v in list(changed.items()):
        if 'path' in fields[k]:
            chunks[fields[k]['path']]=encode(v)
            del changed[k]
    pairs=[]
    for pair in (query.split('&') if query else []):
        k=unquote_plus(pair.split('=',1)[0])
        if k not in changed:pairs.append(pair)
        else:
            value=changed.pop(k)
            if value:pairs.append(encode(k)+'='+encode(value))
    for k in fields:
        if changed.get(k):pairs.append(encode(k)+'='+encode(changed[k]))
    result='https://'+root+'/'+ '/'.join(chunks)+('?'+'&'.join(pairs) if pairs else '')
    if len(result)>4096 or urlsplit(result).netloc!=urlsplit(plan['url']).netloc:
        raise Invalid('Request exceeds the preview limits.')
    return result

