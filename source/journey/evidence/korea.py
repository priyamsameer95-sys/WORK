"""Extract bilingual, per-service field guides from the Korean register.

Run with python3 korea.py. The input is the normalized government publication
in expansion/asia.jsonl.gz. Labels are pooled across service operations and
may not equal parameter names on the wire. English glosses are editorial.
No machine translation, live execution, fabricated examples or key handling.
"""
import gzip
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'expansion' / 'asia.jsonl.gz'
OUT = HERE / 'korea.json'
REG = 'https://www.data.go.kr/data/15121937/fileData.do'

def clean(label):
    return re.sub(r'\s', '', label).casefold()

def glossary(suffix):
    lookup = {}
    for line in (HERE / ('korea_'+suffix+'.tsv')).read_text().splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        keys, meaning = line.split('\t')
        for key in keys.split('|'):
            if clean(key) in lookup:
                raise ValueError('Duplicate glossary key: '+key)
            lookup[clean(key)] = meaning
    return lookup

FIELDS = glossary('fields')
TOPICS = glossary('topics')
COHORTS = glossary('cohorts')
# Prefer the specific subject over a generic geographic, time or status term.
GENERIC = set('통계 행정 지역별 연도별 연보 현황 기관 시설 시험 위생 사업 운영 허가 사용자 분류 자료실 자격 내용 거래 임대 현장 국가별 시설물 예보 건강 환자 식품 기록 통계연보'.split())
TRANSPORT = {'Service key', 'Page number', 'Results per page', 'Page count', 'Starting page',
             'Last page', 'Data standard', 'Display format', 'JSON request', 'XML request', 'Response limit',
             'Total results', 'Response header', 'Response body', 'Results returned', 'Item',
             'Items', 'Result code', 'Result message', 'Data format', 'Type'}
def subjects(r):
    # Conceptual glosses of provider-supplied titles and keywords. No MT.
    name = r['name'].removeprefix(r['provider']).strip() or r['name']
    name = clean(re.sub(r'통계연보|\s|API|GW|조회|제공|정보|현황|서비스|_', '', name))
    tags = {clean(tag) for tag in r['topic'].split(',')}
    terms = sorted([(k in name,k not in GENERIC,len(k),-name.find(k),k) for k in TOPICS if k in name or k in tags],reverse=True)
    result, used = [], []
    for *_, word in terms:
        if any(word in t or t in word for t in used):
            continue
        if TOPICS[word] not in result:
            result.append(TOPICS[word])
            used.append(word)
    if r['provider']=='국립암센터' and '라이브러리' in r['name']:
        subject,subgroup=r['name'].removeprefix('국립암센터 ').split('라이브러리')
        return [TOPICS[clean(subject)],COHORTS[clean(subgroup)]]
    return result

def labels(text):
    # Do not split groups such as "(xml,json)" or documented categories.
    depth = 0
    start = 0
    items = []
    # These two documented enumerations would otherwise become seven fields.
    if text.startswith('(개폐업휴업구분) 전체:0, 개업:1, 폐업:2, 휴업:3,(요양기관구분) 전체:0, 병원:1, 약국:2,'):
        items=['(개폐업휴업구분) 전체:0, 개업:1, 폐업:2, 휴업:3','(요양기관구분) 전체:0, 병원:1, 약국:2']
        text=text.split(',',7)[-1]
    for i,c in enumerate(text):
        if c in '(（[':
            depth += 1
        elif c in ')）]':
            depth = max(0,depth-1)
        elif c==',' and depth==0:
            items.append(text[start:i].strip())
            start = i+1
    items.append(text[start:].strip())
    items=[s.split('(')[0].strip() if len(s)>90 and '(' in s else s for s in items]
    # Skip examples which look like credential values, contacts or addresses.
    return list(dict.fromkeys(s for s in items if len(s)<=90 and s.casefold()!='null'
                             and re.search('[가-힣a-zA-Z]',s)
                             and not re.search(r'[\x00-\x1f<>@{}]|https?://|www\.|\d{2,4}-\d{3,4}-\d{4}|[a-zA-Z\d+/]{25,}',s)
                             and not re.search(r'(?i)(key|secret|token|인증키)\s*[:=]\s*[a-z0-9%+_-]{5}',s)))

def meaning(s):
    plain = clean(s)
    if plain in FIELDS:
        return FIELDS[plain]
    # Only strip parentheticals that denote formats, units or a page default.
    bare = re.sub(r'[(（](?:default|xml|json|기본|max|yyyy|단위|km|m|%|명|천원|원|건)[^)]*[)）](?:default:xml)?$','',plain)
    if bare in FIELDS:
        return FIELDS[bare]
    if re.fullmatch(r'(?:[01]?\d|2[0-3])시(?:평균통행속도|교통량)?',plain):
        h,kind=plain.split('시')
        return {'':'Hour','평균통행속도':'Average travel speed at','교통량':'Traffic volume at'}[kind]+' '+h.zfill(2)+':00'
    return TOPICS.get(plain, '')

def select(text,limit):
    preferred, raw, envelope = [], [], []
    for field in labels(text):
        gloss = meaning(field)
        if gloss:
            (envelope if gloss in TRANSPORT else preferred).append([field,gloss])
        else:
            raw.append(field)
    # Prioritize business fields, preserving at least one gloss on sparse APIs.
    if not preferred and envelope:
        selected=(envelope[:1]+raw+envelope[1:])[:limit]
    else:
        selected=(preferred+raw+envelope)[:limit]
    return selected,[v[1] for v in selected if isinstance(v,list)]

def purpose_for(r,topics,incoming,fields):
    subject=topics[0]
    if r['id']=='kr-15051043':
        return 'Check which hospitals or pharmacies opened, closed or paused operations. Compare the month, region and facility status.'
    if r['id']=='kr-15052669':
        return 'Explore Ulsan city bus stops and dedicated bus lanes. Start with a route number or ID.'
    if r['provider']=='국립암센터' and '라이브러리' in r['name']:
        return 'Explore '+topics[1]+' in '+subject+' statistics. Check which population each count covers.'
    if 'Latitude' in fields and 'Longitude' in fields:
        return 'Build a map for '+subject+' using the latitude and longitude fields.'
    if 'Operating status' in fields and 'Permit date' in fields:
        return 'Track permits for '+subject+'. Compare the permit date with the operating status.'
    if 'Race number' in fields and 'Race date' in fields:
        return 'Find '+subject+' by matching the race date and number.'
    if 'Franchisor record number' in fields and 'Franchise reference year' in fields:
        return 'Compare '+subject+' by franchise year and franchisor record number.'
    if 'Reference year' in fields and '통계연보' in r['name']:
        return 'Compare yearbook records about '+subject+' by reference year.'
    if 'Start date' in incoming and 'End date' in incoming:
        return 'Explore '+subject+'. Look up the start and end date fields to narrow the period.'
    if 'Start year and month' in incoming and 'End year and month' in incoming:
        return 'Explore '+subject+'. Check the start and end months for a time-based comparison.'
    if 'Start month' in incoming and 'End month' in incoming:
        return 'Explore '+subject+'. Compare records within a range of months.'
    wrapper={'Remarks','Content','Type','Category','Serial number','Record number','Order','Number',
             'Unique number','Other details','View count','Search criteria','Search term','Search scope',
             'Line count','Update type','Publishing local authority code','Results returned','Data standard',
             'Response limit','Application name','Keyword, K for Korean','Representative','Category identifier',
             'Starting page','Data reference date','Search result count','Phone number','Contact','Fax number',
             'Operating system, iOS option','Usage status','Last update','Result','Registration time','Value',
             'Classification','Name','Value','Title','Organization phone','Organization code','Grade code'}
    wrapper.update(TRANSPORT)
    chosen=list(dict.fromkeys(s.lower().replace(' id',' ID') for s in fields if s not in wrapper))
    if len(chosen)>1:
        return 'Explore '+subject+'. Look for '+chosen[0]+' and '+chosen[1]+' in the results.'
    if chosen:
        return 'Explore '+subject+'. Look for the '+chosen[0]+' field.'
    inputs=[s.lower() for s in incoming if s not in wrapper]
    if inputs:
        return 'Explore '+subject+'. Check the '+inputs[0]+' input in the manual.'
    if 'Search term' in incoming:
        return 'Find records about '+subject+' using the search term input.'
    if 'Results per page' in incoming:
        return 'Browse records about '+subject+'. Use the page size field to plan a small first request.'
    if 'Total results' in fields:
        return 'Explore '+subject+'. Use the total results field to check the size of a response.'
    if 'Service key' in incoming:
        return 'Explore '+subject+'. Check how to request a service key before connecting.'
    return 'Explore '+subject+'. Check the available fields in the service manual.'

def build(r):
    assert r['source']==REG and r['id'].startswith('kr-')
    assert r['docs']=='https://www.data.go.kr/data/'+r['id'][3:]+'/openapi.do'
    ins,params=select(r['inputs'],12)
    outs,results=select(r['outputs'],20)
    topics=subjects(r)
    assert topics, r['id']
    purpose=purpose_for(r,topics,params,results)
    fmt=r['description'].split('Response format: ')[-1].rstrip('.')
    return {'status':'registry','url':REG,'extra':r['docs'],'date':r['updated'],
        'reason':'Korean public data portal · service-level fields',
        'purpose':purpose,'topics':topics[:4],'inputs':ins,'outputs':outs,
        'note':fmt+'. Selected labels can span multiple operations. Check the service manual for exact parameter names.'}

def main():
    with gzip.open(SOURCE,'rt') as f:
        sources=[json.loads(row) for row in f]
    items={r['id']:build(r) for r in sources}
    assert len(items)==len(sources)==6592
    assert all(x['inputs'] and x['outputs'] for x in items.values())
    for r in items.values():
        for section in ('inputs','outputs'):
            assert any(isinstance(t,list) for t in r[section]),(r['extra'],section)
    result=json.dumps(items,ensure_ascii=False,separators=(',',':'))
    dest=OUT.with_suffix('.tmp')
    dest.write_text(result+'\n')
    dest.replace(OUT)
    for key in ('inputs','outputs'):
        print(key,sum(any(isinstance(p,list) for p in r[key]) for r in items.values()),'with an English gloss')
    print('Built',len(items),len(result.encode('utf8')),'bytes')

if __name__=='__main__':
    main()
