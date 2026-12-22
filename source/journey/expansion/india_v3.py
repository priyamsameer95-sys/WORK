"""Indian additions for Common Indices.

Regenerate with python3 -B expansion/india_v3.py. Only published metadata and
no-key public sample GETs are fetched. Never call document or identity APIs.
The archived manifests are parsed in memory with Ruby's YAML.safe_load.
"""
import concurrent.futures
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
from urllib.request import urlopen, Request
import zipfile

OUT = Path(__file__).with_suffix('.jsonl.gz')
SHA = 'e047d1923a20c9c161817acb6e7edbc826159436'
REPO = 'DigitalIndiaArchiver/apisetuarchive'
ARCHIVE = f'https://codeload.github.com/{REPO}/zip/{SHA}'
DIGEST = '3bd704a1170ac3b8c6e2c987fb9200d388d7079d73be956c21795e5284365aa8'
PARTNERS = 'https://docs.apisetu.gov.in/document-central/explore-apisetu/Partners.html'
DOCS = 'https://github.com/'+REPO+'/blob/'+SHA+'/OAS/'
RAW = 'https://raw.githubusercontent.com/'+REPO+'/'+SHA+'/OAS/'
PROVIDER = 'Shrinivas Nemagoudar'
# Deliberately independent of the publisher's actual launch dates.
CHECKED = '2026-12-21'
def fetch(url, maximum=900000):
    with urlopen(Request(url,headers={'User-Agent':'CommonIndices/2.0 public API documentation'}),timeout=25) as response:
        b=response.read(maximum+1)
    if len(b)>maximum:raise ValueError('Unexpected payload size')
    return b

def topic_for(title):
    for topic,pattern in [('education','school|education|university|mahavidyalaya|college|exam|vidyapith|institut|board of technical|vidyalaya|academ|degree|marksheet|technical|polytechnic'),
                          ('finance','insur|bank|financ|pension|lic of india|accountant|treasur|pension|provident'),
                          ('food','food|civil supplies|ration card|consumer affairs'),
                          ('health','health|hospital|medic|ayush|aiims|dental'),
                          ('transport','transport|driving|vehicles|roadways'),
                          ('jobs','labour|workforce|employment|skill|training|recruitment'),
                          ('energy','petroleum|gas |electric'),
                          ('farming','agriculture|farmer')]:
        if re.search(pattern,title,re.I):return topic
    return 'government'

def records():
    b=fetch(ARCHIVE,1100000)
    if hashlib.sha256(b).hexdigest()!=DIGEST:raise ValueError('Unexpected archive checksum')
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        if z.comment.decode()!=SHA or sum(i.file_size for i in z.infolist())>50000000:raise ValueError('Unexpected archive contents')
        root='apisetuarchive-'+SHA+'/'
        entries=json.loads(z.read(root+'APISetuDirectory.json'))['records']
        by_id={r['subdomainName']:r for r in entries}
        files={Path(f).stem:z.read(f).decode('utf8') for f in z.namelist() if f.startswith(root+'OAS/') and f.endswith('.yaml')}
    ruby="""require 'yaml'
require 'json'
puts JSON.generate(JSON.parse(STDIN.read).map{|k,v| begin
 [k,YAML.safe_load(v)]
rescue Psych::Exception
 [k,nil]
end }.to_h)"""
    specs=json.loads(subprocess.check_output(['ruby','-e',ruby],input=json.dumps(files).encode()))
    seen=set()
    for slug,spec in sorted(specs.items()):
        if not spec or slug not in by_id:continue
        if (spec.get('servers') or [{}])[0].get('url')!='https://apisetu.gov.in/certificate/v3/'+slug:continue
        entry=by_id[slug]
        issuer=entry['issuerId']
        if not issuer or issuer in seen:continue
        ops=[]
        for path,operation in spec['paths'].items():
            op=operation.get('post',{})
            if op.get('security')!=[{'clientId':[], 'apiKey':[]}]:continue
            schema=op['requestBody']['content']['application/json']['schema']
            if set(schema['required'])!={'txnId','format'} or not {'certificateParameters','consentArtifact'}<=set(schema['properties']):continue
            if '200' not in op['responses']:continue
            ops.append((' '.join(op['summary'].split()),path))
        if not ops:continue
        seen.add(issuer)
        provider=' '.join(entry['orgName'].split())
        name=' '.join(spec['info']['title'].split())
        state=' '.join(entry['orgState'].split())
        if state and state.casefold() not in name.casefold():name+=', '+state
        subjects=list(dict.fromkeys(n for n,p in ops))
        examples=', '.join(subjects[:3])
        rest=' and '+str(len(subjects)-3)+' more document types' if len(subjects)>3 else ''
        yield dict(id='in-setu-'+slug,name=name+' · DigiLocker documents',provider=provider,docs=DOCS+slug+'.yaml',
            url='',spec=RAW+slug+'.yaml',source=PARTNERS,country='India',license='',updated='2021-10-10',method='POST',
            auth='API key and client ID for an approved partner, with citizen consent',
            topic=topic_for(name+' '+examples),
            description='Archived API Setu contract (2021) for '+examples+rest+'. Confirm current access and routes with the issuer.',
            inputs='JSON with required txnId and format. The archived schema lists certificateParameters and consentArtifact. Confirm issuer-specific fields with the partner program. Do not enter personal data here.',
            outputs='Issuer document response. Check the archived specification for media types and error responses. Document operations include '+', '.join(title+' ('+path+')' for title,path in ops)+'.')

# Each tuple names a different service. Other operations stay grouped under it.
OPEN=[
 ('india-air-quality','Air quality monitoring stations in India','air','stations?state=Karnataka&limit=3',
  'Find stations and their coordinates before querying air quality measurements.', 'state name and limit on returned stations','station ID, name, city, state, latitude and longitude'),
 ('india-census-2011','India 2011 census demographics','population','districts?tru=total&sort_by=population&order=desc&limit=3',
  'Compare districts using 2011 population and literacy indicators.', 'tru selects total, rural or urban rows. sort_by, order and limit select the ranking','district identifiers, state names and census statistics'),
 ('india-criminal-law-crosswalk','Indian criminal code section crosswalk','law','crosswalk?pair=ipc-bns&change=new&limit=3',
  'Look up references between older and newer codes. Confirm matches against official legislation.', 'pair identifies the codes. change filters by change type and limit caps the page size','section references, subject, change type and summary'),
 ('india-disaster-alerts','India disaster alert mirror','hazards','alerts/active?severity=Moderate&limit=3',
  'Explore a community mirror of SACHET alerts. Follow official emergency channels for warnings.', 'severity label and limit on alert records','sender, date sent, alert status, type and reference codes. The list can be empty'),
 ('india-fssai-additives','Food additive identifiers in India','food','additives?ins=211&limit=3',
  'Look up food additives by INS code and inspect category references.', 'ins matches part of an additive code. limit is 1 to 100','INS code, additive name, aliases, groups and provision count'),
 ('india-isro-missions','ISRO spacecraft and launch history','space','launches?outcome=successful&limit=3',
  'Compare Indian launch vehicles and mission outcomes.', 'outcome filters the launch status and limit caps the results','mission title, launch date, year, vehicle and family'),
 ('india-monuments','Protected monuments in India','culture','monuments?state=Karnataka&type=national&limit=3',
  'Find monuments from Wikidata records with an Archaeological Survey of India identifier.', 'state name, protection type and limit','monument name, ASI identifier, Wikidata ID and protection type'),
 ('india-nic-2025','Indian industry classification codes','industry','nic2025?q=wheat&level=6&limit=3',
  'Match business activities to NIC 2025 classifications and compare earlier revisions.', 'q is search text, level selects the hierarchy depth and limit caps the results','industry code, level, description, section and division'),
 ('india-nlem-2022','India essential medicines directory (2022)','health','medicines?level=P&section=1&limit=3',
  'Browse the 2022 essential medicines list by section and care level. For reference only.', 'level is the care-level code, section selects a numbered group and limit caps the results','serial number, medicine name, care levels, listed forms and section'),
 ('india-nppa','Scheduled formulation price ceilings in India','health','formulations?priced=true&limit=3',
  'Explore NPPA price list references by category. Check official notifications for current ceilings.', 'priced is true or false and limit is 1 to 500','formulation ID, category, formulation description and listed price information'),
 ('india-nsqf','Skills qualifications in India','education','qualifications?sector=Hydrocarbon&level=3&limit=3',
  'Find vocational qualifications by sector and NSQF level.', 'sector name, qualification level and result limit','qualification code, title, description and slug'),
 ('india-petroleum','Indian fuel price history','energy','prices?city=delhi&from=2026-12-12&to=2026-12-18',
  'Compare petrol and diesel price series by city and date.', 'city slug and from and to dates in YYYY-MM-DD format','dates with petrol and diesel values grouped by city'),
 ('india-protected-areas','National parks and wildlife sanctuaries in India','environment','areas?type=national_park&limit=3',
  'Explore India’s protected areas by designation.', 'type selects a designation such as national_park or wildlife_sanctuary. limit is 1 to 700','area IDs, Wildlife Institute codes, names and designations'),
 ('india-railway-stations','Indian railway station codes and coordinates','transport','stations?zone=SWR&has_coordinates=true&limit=3',
  'Find railway stations by zone for route maps and station search.', 'zone is a railway-zone code, has_coordinates filters mapped stations and limit caps the page size','station code, name, state, address and coordinates when available'),
 ('india-supreme-court-judgments','Supreme Court of India judgment references','law','judgments?year=2024&language=ENG&limit=3',
  'Find decisions by year and language, then consult the official court record.', 'year, language code and limit','case identifier, citation, year and decision date'),
 ('indian-address-parser','Indian address parser','geography','parse?q=MG%20Road%2C%20Bengaluru%20560001',
  'Try parsing a public place into postal fields. Use public landmarks or synthetic addresses only.', 'q is a public place, street, locality or postal code','parsed location fields and confidence values'),
 ('rto-directory','India regional transport office directory','transport','rto/states/MH?plate_only=true&limit=3',
  'Find transport office codes by state or union territory.', 'state code in the path, plate_only flag and limit','office codes, aliases, VAHAN identifiers and state codes'),
]
def open_record(row):
    slug,title,topic,path,description,inputs,outputs=row
    root='https://'+slug+'-api.vercel.app'
    return dict(id='in-public-'+slug,name=title,provider=PROVIDER,docs=root+'/docs',url=root+'/v1/'+path,
      source=root+'/about',spec='',country='India',topic=topic,description=description+' Independent public data service.',
      license='',updated=CHECKED,auth='No key',method='GET',inputs='Edit '+inputs+'.',outputs='JSON with '+outputs+'.')
def check(row):
    result=json.loads(fetch(row['url']))
    if result.get('success') is not True or 'data' not in result:raise ValueError(row['id'])
if __name__=='__main__':
    import sys
    providers=list(records())
    independent=list(map(open_record,OPEN))
    if '--check' in sys.argv:
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(check,independent))
    all_rows=providers+independent
    for k in ('id','name','docs'):
        if len({r[k] for r in all_rows})!=len(all_rows):raise ValueError('Duplicate '+k)
    if len(providers)<230 or len(independent)!=17:raise ValueError('Incomplete import')
    blob=gzip.compress(b''.join((json.dumps(r,separators=(',',':'),ensure_ascii=False)+'\n').encode() for r in all_rows),mtime=0)
    if len(blob)>512000:raise ValueError('Unexpected output size')
    OUT.write_bytes(blob)
    print(len(providers),'archived issuer contracts and',len(independent),'keyless public data APIs')

