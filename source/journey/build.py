"""Build a separate UX preview from the frozen, offline MVP and optional new samples."""
import json, gzip, base64, re
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl, urlencode, quote
from serve import check_url

p=Path(__file__).resolve().parent
base=p.parent/'app'
web=base/'web'
from card_parts import catalog,css,renderer,out,dest,mvp,packed_source,portable
from scenes import library

HERE = Path(__file__).resolve().parent
PRODUCT = 'Common Indices'
VERSION = 'v2 Alpha'
TITLE = f'{PRODUCT} · {VERSION}'
PROMPT = 'Search by topic, place or provider'

def swap(source, old, new):
    assert source.count(old) == 1, f'Expected exactly one home hook for {old!r}'
    return source.replace(old, new)

def markup(shell, services, datasets):
    intro = (HERE/'home.html').read_text().replace('@@API_COUNT@@',f'{services:,}').replace('@@DATA_COUNT@@',f'{datasets:,}')
    shell = swap(shell, '<h1>Find the right <em>API.</em></h1>', intro)
    shell = swap(shell, 'Find the right API · Common Indices', TITLE)
    shell = swap(shell, '<h2 id="infoTitle">Common Indices</h2>', f'<h2 id="infoTitle">{TITLE}</h2>')
    shell = swap(shell, 'Search by name, topic, or what you want to build', PROMPT)
    start = '<button id="go" class="icon" type="submit" aria-label="Search">'
    shell = swap(shell, 'aria-label="Search APIs"', 'aria-label="Search APIs and datasets" aria-describedby="homeIntro"')
    shell = swap(shell, start, start + '<span class="go-label">Search</span>')
    shell = swap(shell,'<body class="start">','<body class="start"><div class="home-art" aria-hidden="true"></div>')
    return shell.replace('</form>', '</form>\n'+(HERE/'examples.html').read_text(), 1)

def home_css():
    image = 'data:image/svg+xml;base64,'+base64.b64encode((HERE/'atlas.svg').read_bytes()).decode()
    return swap((HERE/'home.css').read_text(),'@@ATLAS@@',image)

def behavior(js):
    js = js.replace("'Search APIs'", "'Search a topic'").replace("'Search by topic or API'", "'Search a topic or place'")
    js = swap(js, 'Search by name, topic, or what you want to build', PROMPT)
    js = swap(js, "if (!n || ime || document.activeElement !== q)", "if ((!n && !offerExamples) || ime || document.activeElement !== q)")
    js = swap(js, 'function showSuggestions() {', 'function showSuggestions(offerExamples = false) {')
    js = swap(js, 'const hits = lookup(typed, true),', 'const hits = n ? lookup(typed, true) : {items: [],rules: []},')
    js = swap(js, 'if (!hits.rules.length) {', '''if (!n) {
    for (const button of document.querySelectorAll('.examples [data-query]')) addSuggestion(button.textContent.trim(), null, opts);
  } else if (!hits.rules.length) {''')
    js = swap(js, 'if (panel.hidden) showSuggestions();', 'if (panel.hidden) showSuggestions(true);')
    js = swap(js, 'else search(q.value);','else submitQuery();')
    js = swap(js, 'if (!ime) search(q.value);','if (!ime) submitQuery();')
    return js + """
function submitQuery() {
  if (q.value.trim()) return search(q.value);
  q.focus();
  showSuggestions(true);
}
document.querySelector('.examples').addEventListener('click', event => {
  const example = event.target.closest('[data-query]');
  if (example) search(example.dataset.query);
});
"""

from labels import build_labels
from merge import merge
import satellite
original=catalog()
packed=merge(original,satellite.services,satellite.datasets)
packed_bytes=json.dumps(packed,ensure_ascii=False,separators=(',',':')).encode()
if packed!=original and '--offline' not in __import__('sys').argv:
    raise SystemExit('Source records changed. Use build.py --offline to update the shared Rust index.')
assert b'</script' not in packed_bytes.lower()
del original
def block(k):return json.loads(gzip.decompress(base64.b64decode(packed[k])))
def js(x):return json.dumps(x,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
head=block('head')
statistics=json.loads((base/'build/stats.json').read_text())
statistics['services']=len(head)
statistics['datasets']=sum(int(v['count']) for k,v in block('cats').items() if k not in ('fr','uk','hub','cdr'))
approved=json.loads((p/'approved-routes.json').read_text())
routes={}
choices={}
saved={}
for start in range(0,len(head),32):
    for r in block('s'+str(start//32)):
        sid=r["service_id"]
        if sid not in approved:continue
        u=r.get('url','')
        if not (r.get('method')=='GET' and u.startswith('https://') and r['access']=='No key'
            and r['review'] in ('Sample passed','Illustrative request') and 'json' in r.get('format','').lower()
            and not r.get('headers') and '{' not in u):continue
        cfg=[]
        def add(url,label='',n=None):
            check_url(url)
            cfg.append(dict(url=url,label=label,n=n))
        if sid in satellite.play:
            for ix,label in satellite.play[sid]:
                addr=satellite.links[ix]
                add(addr,label)
                saved[addr]=json.loads((p/'samples'/f'{ix}.json').read_text())
        elif r.get('variants'):
            variants=[(v['label'],v['url']) for v in r['variants']]
            if sid=='water-004':
                extra=[]
                for name in ('Maharashtra','Karnataka','Tamil Nadu','Gujarat'):
                    receipt=json.loads((p/(name+'.json')).read_text())
                    extra.append((name,receipt['url']))
                    saved[receipt['url']]=receipt['data']
                variants=extra+variants
            for label,addr in variants:
                for n in [3,1,5,10]:
                    add(re.sub(r'([?&]limit=)\d+',lambda m:m.group(1)+str(n),addr),label,n)
        elif sid=='community-0':
            for city,lat,lng in [('New Delhi','28.61','77.21'),('Mumbai','19.08','72.88'),('Bengaluru','12.97','77.59')]:
                for n in [6,12,24]:
                    add('https://api.open-meteo.com/v1/forecast?'+urlencode(dict(latitude=lat,longitude=lng,hourly='temperature_2m',timezone='Asia/Kolkata',forecast_hours=n)),city,n)
        elif sid=='community-7':
            for n in (1,2,3):
                add('https://jsonplaceholder.typicode.com/posts/'+str(n),'Post '+str(n))
        elif sid=='community-1':
            for nation,code in [('India','IND'),('Brazil','BRA'),('Kenya','KEN')]:
                for year in [2022,2021,2020]:
                    add('https://api.worldbank.org/v2/country/'+code+'/indicator/SP.POP.TOTL?format=json&date='+str(year),nation,year)
        else:
            add(u)
        routes[sid]=[v['url'] for v in cfg]
        assert routes[sid]==approved[sid], 'Provider request changed for '+sid
        choices[sid]=cfg

assert set(routes)==set(approved), 'A reviewed request is no longer eligible'
from tester import compile_requests
gaps={}
coverage=compile_requests(block,head,choices,dest,gaps)
routes={sid:[v['url'] for v in group] for sid,group in choices.items()}
(p/'routes.json').write_text(json.dumps(routes,indent=2))
print(len(routes),'listings,',sum(map(len,routes.values())),'preset requests')
shell=(web/'shell.html').read_text().replace('@@CSS@@',(web/'detail.css').read_text()).replace('@@STATS@@',js(statistics))
shell=shell.replace('</head>','<link rel="stylesheet" href="/preview.css">\n</head>')
shell=shell.replace('<script>','<script src="/preview.js"></script><script>')
app=(web/'app.js').read_text().replace('renderDetail(r, sources);','mountView(r, sources);')
app=swap(app, 'document.title = r.service +', 'document.title = pageName(r) +')
# Replace the two listing templates, leave dataset loading and Rust pagination intact.
app=app[:app.index('function headItem(i) {')] + """function headItem(i) {
  return resultCard(head[i],i,cardLive && Boolean(plans[head[i][0]]?.length));
}
""" + app[app.index('function moreSources'):]
a=app.index('      return (',app.index('async function moreData'))
b=app.index('    }),',a)
app=app[:a]+'      return cardMarkup(modelForDataset(r,id));\n'+app[b:]

for hook in ['function reset(focus = false, record = true) {','function search(raw, strict = false, chosen = undefined, restore = false) {','async function openPage(kind, id, restore = false) {']:
    assert hook in app
    app=app.replace(hook,hook+'\n  cancelTrial();')
app=swap(app, '  summaryStatus();\n  moreSources();','  summaryStatus();\n  moreSources();\n  offerTesterFilter();')
app=app.replace('const readyPromise = Promise.all([',"""const readyPromise = new URLSearchParams(location.search).has('library') ?
  (showLibrary(location.pathname,cardLive),Promise.resolve()) : Promise.all([""")
app=app.replace("    '<p>Search runs locally", """    '<p><a href="?library=cards">Browse the card library</a></p>'+
    (cardLive?'<p><a href="?library=cards&access=live">'+count(Object.keys(plans).length)+' listings have prepared requests</a>. Try now filters the current results. Other public listings may need a URL from the provider. A prepared request can fail if access or availability changes.</p>':'')+
    '<p>Search runs locally""")
assert 'mountView(r, sources)' in app
detail=(web/'detail.js').read_text()
detail=detail.replace("action('open:s:' + i, head[i][1])","action('open:s:' + i, recordName(head[i]))")
input_js=behavior((web/'input.js').read_text())
app=app.replace('and 2,787 earlier community listings','2,787 community listings and four additional satellite services and feeds')
input_js=input_js.replace("  'satellite',","  'satellite', 'satellite imagery', 'NDVI Patna', 'Sentinel-2', 'INSAT rainfall', 'wildfires',")
shell=markup(shell,len(head),statistics['datasets'])
index=(web/'index.js').read_text().replace('n: head[i][1],',"n: head[i][0]==='water-004' ? physName : recordName(head[i]),")
index=index.replace('  const items = Array.from(ids.slice(0, 8)',"""  if (!typing && !strict) ids=withTopicMatches(ids,query,flags);
  if(flags&1) ids=ids.filter(i=>cardIndex.api[head[i][0]][6]!=='Check access');
  const items = Array.from(ids.slice(0, 8)""")
scripts='\n'.join([index,input_js,'const testerGaps='+js(gaps)+';','const plans='+js(choices)+', examples='+js(saved)+';',app,detail])
assert '</script' not in scripts.lower()
shell=shell.replace('@@JS@@',scripts)
assert shell.count('@@PACK@@')==1
dest.mkdir(exist_ok=True,parents=True)
library(dest/'artwork')
db,report=build_labels(packed,dest,choices)
report['tester']=coverage
report['product']=PRODUCT
report['version']=VERSION
assert len(db['api'])==len(head)
assert len(db['topics'])*4<=256
import hashlib
report['satellite']={'source':satellite.source,'source_sha256':satellite.sha256,'unique_links':len(set(satellite.links.values())),'services':[r['service_id'] for r in satellite.services], 'datasets':[d['key'] for d in satellite.datasets]}
# A small review sheet maps the reference to service and dataset deep links.
import csv
with (dest/'Satellite.csv').open('w',encoding='utf-8-sig',newline='') as f:
    sheet=csv.writer(f)
    sheet.writerow(['type','stable_id','title','publisher','access','output','example_or_source','details'])
    for r in satellite.services:
        sid=r['service_id']
        row=db['api'][sid]
        ix=next(i for i,h in enumerate(head) if h[0]==sid)
        detail_row=block('s'+str(ix//32))[ix%32]
        sheet.writerow(['API or feed',sid,row[2],row[3],row[6],detail_row.get('format'),detail_row.get('url') or detail_row['docs_url'],f'http://localhost:8766/#q=satellite&view=s&id={ix}'])
    for d in satellite.datasets:
        ix=block('cats')[d['key']]['position']
        sheet.writerow(['Dataset',d['code'],d['service'],d['publisher'],db['datasetAccess'][d['access']],d['route_role'],d['url'] or d['docs_url'],f'http://localhost:8766/#q=satellite&view=d&id={ix}'])
report['asset_count']=len(db['topics'])*4
report['edits']=len(json.loads((p/'overrides.json').read_text()))
report['rust_snapshot_sha256']=hashlib.sha256(packed_bytes).hexdigest()
report['artwork']={f.stem:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted((dest/'artwork').glob('*.svg'))}
report['dataset_scope']='One byte for each dataset in the source snapshot, ordered by dataset ID.'
report['reference_ids']=['water-004','api-0034','community-0','community-6','community-7']

controller=(p/'readings.js').read_text()+'\n'+(p/'editor.js').read_text()+'\n'+(p/'direct.js').read_text()+'\n'+(p/'preview.js').read_text()+'\n'+renderer(db)+'\n'+(p/'library.js').read_text()
style=css(True)+'\n'+(p/'preview.css').read_text()+'\n'+(p/'library.css').read_text()+'\n'+home_css()
assert '</script' not in controller.lower() and '</style' not in style.lower()
# A standalone file has no request handler. It must not advertise live execution.
def client(live):return 'const cardLive='+('true' if live else 'false')+';\n'+controller
from shutil import copyfile
for key in ('routes.json','request_rules.py','serve.py','test_serve.py'):
    copyfile(p/key,dest/key)
(dest/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
(dest/'index.html').write_text(shell)
(dest/'preview.js').write_text(client(True))
(dest/'preview.css').write_text(style)
library_doc=shell.split('</head>')[0].replace('href="/preview.css"','href="preview.css"')+'''</head><body><script src="preview.js"></script><script>
'''+input_js.split('const paths =')[0]+'''
const normalize=s=>String(s).normalize("NFKD").toLowerCase().replace(/[^\\p{L}\\p{N}]+/gu,' ').trim();
showLibrary('@@MVP@@',false);
</script></body></html>'''
(dest/'Library.html').write_text(library_doc.replace('@@MVP@@',('' if mvp.parent==dest else '../')+mvp.name))
if '--offline' in __import__('sys').argv:
    # Atomic replacement preserves the embedded search catalog byte-for-byte.
    offline=shell.replace('<link rel="stylesheet" href="/preview.css">','<style>'+style+'</style>').replace('<script src="/preview.js"></script>','<script>'+client(False)+'</script>')
    a,b=offline.split('@@PACK@@')
    new=mvp.with_suffix('.html.part')

    with new.open('wb') as f:
        f.write(a.encode())
        f.write(packed_bytes)
        f.write(b.encode())
    assert new.stat().st_size==len(a.encode())+len(b.encode())+len(packed_bytes)
    new.replace(mvp)
if (p/'DESIGN.md').is_file():copyfile(p/'DESIGN.md',dest/'DESIGN.md')
if not portable:
    # Ship the generators alongside the generated catalog.
    for name in ['journey','app/web','app/build','app/src']:
        (dest/'source'/name).mkdir(exist_ok=True,parents=True)
    (dest/'source/journey/art').mkdir(exist_ok=True)
    (dest/'source/journey/samples').mkdir(exist_ok=True)
    for sample in (p/'samples').glob('*.json'):copyfile(sample,dest/'source/journey/samples'/sample.name)
    for a in ['build.py','DESIGN.md','merge.py','test_merge.py','test_home.py','test_search.py','satellite.py','satellite-links.json','test_satellite.py','home.css','home.html','examples.html','atlas.svg','test_design.rb','landscape.py','labels.py','classify.py','scenes.py','card_parts.py','aquifer.svg','topics.json','overrides.json',
      'audit_inputs.py','editor.js','direct.js','request_rules.py','tester.py','community_routes.py','registry_routes.py','directory_routes.py',
      'test_tester.py','test_community_routes.py','test_registry_routes.py','test_directory_routes.py',
      'approved-routes.json','result.css','result.js','preview.js','readings.js','test_readings.cjs','preview.css','library.css','library.js','test_serve.py','serve.py',
      'Maharashtra.json','Karnataka.json','Tamil Nadu.json','Gujarat.json','test_cards.py','render_test.cjs','reference.json']:
        if (p/a).is_file():copyfile(p/a,dest/'source/journey'/a)
    for src in [*(p/'art').glob('*.py'),*(base/'web').glob('*'),*(base/'src').glob('*.rs'),base/'Cargo.toml',base/'Cargo.lock',base/'build/stats.json']:
        if src.is_file():copyfile(src,dest/'source'/src.relative_to(p.parent))
    (dest/'source/app/build/stats.json').write_text(json.dumps(statistics,indent=2))
print('Cards compiled to',dest)
