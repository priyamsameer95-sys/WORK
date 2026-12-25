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
PROMPT = 'What data do you need today?'

def swap(source, old, new):
    assert source.count(old) == 1, f'Expected exactly one home hook for {old!r}'
    return source.replace(old, new)

def markup(shell, services, datasets):
    intro = (HERE/'home.html').read_text().replace('@@API_COUNT@@',f'{services:,}').replace('@@DATA_COUNT@@',f'{datasets:,}')
    navigation, content = intro.split('<!-- lockup -->')
    intro, utilities = content.split('<!-- utilities -->')
    shell = swap(shell, '<main>', navigation.strip()+'\n<main>')
    shell = swap(shell, '</main>', '</main>\n'+utilities.strip())
    mark=(HERE/'mark.svg').read_text().strip()
    intro=intro.replace('@@MARK@@',mark)
    submit = navigation[navigation.index('<a href='):navigation.index('</a>')+4].replace('Submit an index','Submit')
    shell = shell.replace('</form>', '</form>\n<nav class="result-tools" aria-label="Page tools">'+submit+'<button id="pageMenu" type="button" data-home-panel="menu" aria-haspopup="dialog">Menu</button></nav>',1)
    icon='data:image/svg+xml;base64,'+base64.b64encode(mark.encode()).decode()
    shell=swap(shell, '</title>', '</title>\n<link rel="icon" href="'+icon+'">')
    shell = swap(shell, '<h1>Find the right <em>API.</em></h1>', intro)
    shell = swap(shell, 'Find the right API · Common Indices', TITLE)
    shell = swap(shell, '<h2 id="infoTitle">Common Indices</h2>', '<h2 id="infoTitle">Sources and coverage</h2>')
    shell = swap(shell, 'Search by name, topic, or what you want to build', PROMPT)
    shell = swap(shell, 'aria-label="Search APIs"', 'aria-label="Search APIs and datasets" aria-describedby="homeIntro" aria-keyshortcuts="/"')
    return shell.replace('</form>', '</form>\n'+(HERE/'examples.html').read_text(), 1)

def home_css():
    return (HERE/'home.css').read_text()+'\n'+(HERE/'browse.css').read_text()

def behavior(js):
    js = swap(js, 'Search by name, topic, or what you want to build', PROMPT)
    js = swap(js, "if (!n || ime || document.activeElement !== q)", "if ((!n && !offerExamples) || ime || document.activeElement !== q)")
    js = swap(js, 'function showSuggestions() {', 'function showSuggestions(offerExamples = false) {')
    js = swap(js, 'const hits = lookup(typed, true),', 'const hits = n ? lookup(typed, true) : {items: [],rules: []},')
    js = swap(js, 'if (!hits.rules.length) {', '''if (!n) {
    for (const button of document.querySelectorAll('.examples [data-query]')) addSuggestion(button.dataset.query, null, opts);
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
  if (example) { rememberTopic(example.dataset.query); search(example.dataset.query); }
});
"""

from labels import build_labels
from merge import merge
import satellite
original=catalog()
packed=merge(original,satellite.services,satellite.datasets)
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
from expansion.catalogue import _build as build_extension, format_table, enough
import public_sources
extension=build_extension(dest,block,head,statistics['datasets'],'--refresh' in __import__('sys').argv,'--refresh-apis' in __import__('sys').argv)
public_items=public_sources.sync(extension,head)
extension['formats']=format_table(dest,extension['stats']['added']['datasets'])
extension['publicItems']={r['id']:r for r in public_items}
extension['regional']=public_sources.listing_updates()
review_checks=json.loads((p/'evidence'/'followup.json').read_text())['checks']
revision=json.loads((p/'evidence'/'second.json').read_text())
review_checks.update(revision['checks'])
extension['localOnly']=sorted(key for key,check in review_checks.items() if check['demo']=='server')
extension['unavailableDefaults']=sorted(key for key,check in review_checks.items() if check['demo']=='failed')
request_updates={key:extension['regional'][key] for key in revision['proof'] if key in extension['regional']}
additional=json.loads(gzip.decompress(base64.b64decode(extension['services'])))
from tester import compile_requests
# Sweden's catalog also exposes a reviewed GET query, independent of
# the original POST reference. Persist its access on the same stable ID.
from merge import _store
for row in public_items:
    if row['id']=='api-0319':
        i=next(i for i,h in enumerate(head) if h[0]==row['id'])
        name='s'+str(i//32)
        batch=block(name)
        assert row['access']=='No API key required' and row['operations'][0]['method']=='GET' and row['check']['valid']
        batch[i%32].update(access='No key',method='GET',url=row['checkedURL'],docs_url=row['url'])
        _store(packed,name,batch)
        head[i][4]='No key'
        head[i][9]='GET'
        _store(packed,'head',head)
gaps={}
coverage=compile_requests(block,head,choices,dest,gaps,additional,extension["suppressed"]["s"],
                          updates=request_updates)
from expansion.export import export_operations
export_operations(public_sources.export(extension,block,public_items))
from pack_evidence import pack as pack_evidence, inventory
evidence_keys=[row[0] for row in head]+[r['id'] for r in additional]
if set(evidence_keys[i] for i in range(len(evidence_keys)) if str(i) not in extension['suppressed']['s'] and i not in extension['suppressed']['s'])!={r['id'] for r in inventory()}:
    raise ValueError('Evidence must cover exactly the searchable catalog.')
evidence_report=pack_evidence(packed,evidence_keys)
extension['coverageNotes']=evidence_report.pop('coverageNotes')
if packed!=original and '--offline' not in __import__('sys').argv:
    raise SystemExit('Catalog or evidence changed. Use build.py --offline to update the shared index.')
packed_bytes=json.dumps(packed,ensure_ascii=False,separators=(',',':')).encode()
assert b'</script' not in packed_bytes.lower()
del original
routes={sid:[v['url'] for v in group] for sid,group in choices.items()}
(dest/'routes.json').write_text(json.dumps(routes,indent=2))
print(len(routes),'listings,',sum(map(len,routes.values())),'preset requests')
shell=(web/'shell.html').read_text().replace('@@CSS@@',(web/'detail.css').read_text()).replace('@@STATS@@',js(statistics))
# Preserve the layout rules in one layer. The 2027 tokens and components override
# the old visual defaults without competing with selector specificity.
shell=shell.replace('<style>', '<style>@layer layout {',1).replace('</style>', '}</style>',1)
shell=shell.replace('</head>','<link rel="stylesheet" href="/preview.css">\n</head>')
shell=shell.replace('<script>','<script src="/preview.js"></script><script>')
app=(web/'app.js').read_text().replace('renderDetail(r, sources);','mountView(r, sources);')
app=swap(app, 'document.title = r.service +', 'document.title = pageName(r) +')
app=app.replace('const readyPromise = Promise.all([',"""const readyPromise = new URLSearchParams(location.search).has('library') ?
  (openExpandedLibrary(location.pathname,cardLive),Promise.resolve()) : Promise.all([""")
assert 'mountView(r, sources)' in app
detail=(web/'detail.js').read_text()
detail=detail.replace("action('open:s:' + i, head[i][1])","action('open:s:' + i, recordName(head[i]))")
input_js=behavior((web/'input.js').read_text())
app=app.replace('and 2,787 earlier community listings','2,787 community listings and four additional satellite services and feeds')
input_js=input_js.replace("  'satellite',","  'satellite', 'satellite imagery', 'NDVI Patna', 'Sentinel-2', 'INSAT rainfall', 'wildfires',")
total=extension['stats']
visible_testers=sum(1 for i,h in enumerate(head)
    if i not in extension['suppressed']['s'] and str(i) not in extension['suppressed']['s'] and h[0] in choices)+sum(r['id'] in choices for r in additional)
print('Expanded catalog',total)
shell=markup(shell,total['apis'],total['datasets'])
index=(web/'index.js').read_text().replace('n: head[i][1],',"n: head[i][0]==='water-004' ? physName : recordName(head[i]),")
index=index.replace('  const items = Array.from(ids.slice(0, 8)',"""  if (!typing && !strict) ids=withTopicMatches(ids,query,flags);
  if(typeof rankAPIHits==='function') ids=rankAPIHits(ids,query,flags,s);
  if(typeof publicMatches==='function') ids=publicMatches(ids,a.term,flags);
  if(flags&1) ids=ids.filter(i=>cardIndex.api[head[i][0]][6]!=='Check access');
  const items = Array.from(ids.slice(0, 8)""")
extra_js='const pilotGuides=@@PILOTS@@;\nconst extension='+js(extension)+';\n'+(p/'relevance.js').read_text()+'\n'+(p/'expansion/catalog.js').read_text()+'\n'+(p/'public_search.js').read_text()+'\n'+(p/'expansion/search.js').read_text()
library(dest/'artwork')
# Inline only the small set of header scenes. The image library stays on demand.
topics = re.findall(r"""/,'([a-z]+)'\]""",(p/'home.js').read_text())
topic_art = {key:'data:image/svg+xml;base64,'+base64.b64encode((dest/'artwork'/(key+'-1.svg')).read_bytes()).decode() for key in topics}
assert 'weather' in topic_art
scripts='\n'.join([index,input_js,extra_js,'const testerGaps='+js(gaps)+';','const plans='+js(choices)+', examples='+js(saved)+';',(p/'facets.js').read_text(),(p/'popularity.js').read_text(),(p/'explore.js').read_text(),(p/'browse.js').read_text(),app,detail,'const topicArt='+js(topic_art)+';',(p/'home.js').read_text()])
assert '</script' not in scripts.lower()
shell=shell.replace('@@JS@@',scripts)
assert shell.count('@@PACK@@')==1
dest.mkdir(exist_ok=True,parents=True)
core_ids={h[0] for h in head}
db,report=build_labels(packed,dest,{k:v for k,v in choices.items() if k in core_ids})
report['coreLive']=report['live']
report['live']=len(choices)
report['presets']=sum(map(len,choices.values()))
from popularity import build_popularity
db['popularity'],report['popularity']=build_popularity(packed,head)
import pilot_catalog
guides=pilot_catalog.generate(dest,block,head,additional,extension,choices,db)
assert '</script' not in js(guides).lower()
shell=shell.replace('@@PILOTS@@',js(guides))
report['reviewedGuides']={'count':len(guides),'ids':[g['stableId'] for g in guides.values()]}
report['activeMeasurements']={
    name:sum(key.startswith(kind) and str(key[1:]) not in set(map(str,extension['suppressed'][kind])) for key in db['popularity'])
    for name,kind in [('apis','s'),('datasets','d')]}
print('Public measurements',report['popularity'])
report['expansion']=total
report['availableTesterListings']=visible_testers+coverage['active'].get('Browser POST',0)
report['apis']=total['apis']
report['datasets']=total['datasets']
from expansion.coverage import summarize
coverage.update(summarize(dest,db,extension,additional))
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
import readme_stats
report['edits']=len(set(json.loads((p/'overrides.json').read_text()))|{readme_stats.ID})
report['detail_evidence']=evidence_report
report['rust_snapshot_sha256']=hashlib.sha256(packed_bytes).hexdigest()
report['artwork']={f.stem:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted((dest/'artwork').glob('*.svg'))}
report['dataset_scope']='One byte for each dataset in the source snapshot, ordered by dataset ID.'
report['reference_ids']=['water-004','api-0034','community-0','community-6','community-7']

controller=(p/'readings.js').read_text()+'\n'+(p/'editor.js').read_text()+'\n'+(p/'direct.js').read_text()+'\n'+(p/'post_trial.js').read_text()+'\n'+(p/'preview.js').read_text()+'\n'+(p/'record_copy.js').read_text()+'\n'+renderer(db)+'\n'+(p/'library.js').read_text()
# Keep the illustration archive out of normal searches. Only the library loads it.
base_cards=(p/'result.css').read_text()
artwork=css(True)[len(base_cards):]
(dest/'artwork.css').write_text(artwork)
style=base_cards+'\n'+(p/'preview.css').read_text()+'\n'+(p/'library.css').read_text()+'\n'+home_css()
controller+='\nconst readmeStatsGuide='+js(readme_stats.load_guide(choices))+';\n'+(p/'readme_stats.js').read_text()
controller+='\n'+(p/'guide.js').read_text()+'\n'+(p/'specimen.js').read_text()
controller+='\nconst detailProfiles='+js(json.loads((p/'detail_profiles.json').read_text()))+';\n'+'\n'.join((p/name).read_text() for name in ('detail_flow.js','detail_charts.js','detail_visuals.js','evidence_ui.js','public_cards.js'))
style+='\n'+(p/'readme_stats.css').read_text()+'\n'+(p/'guide.css').read_text()+'\n'+(p/'system.css').read_text()
style='@layer layout {\n'+style+'\n}\n'+(p/'register.css').read_text()
for surface in ('frontdoor','autocomplete','ledger','specimen','detail_flow','evidence_ui','public_cards'):
    style+='\n'+(p/(surface+'.css')).read_text()
assert '</script' not in controller.lower() and '</style' not in style.lower()
# A standalone file has no request handler. It must not advertise live execution.
def client(live):
    # Load the two public-domain works only on the museum page. Embed them
    # when exporting the standalone file so it remains entirely offline.
    code=controller
    if not live:
        for image in (p/'artwork_samples').glob('*.jpg'):
            code=code.replace('/illustrations/'+image.name,'data:image/jpeg;base64,'+base64.b64encode(image.read_bytes()).decode())
    return 'const cardLive='+('true' if live else 'false')+';\n'+code
from shutil import copyfile
(dest/'fonts').mkdir(exist_ok=True)
for face in (p/'fonts').iterdir():
    if face.is_file() and face.suffix in ('.woff2','.txt','.md'):
        copyfile(face,dest/'fonts'/face.name)
for key in ('post_reads.py','request_rules.py','serve.py','test_serve.py'):
    copyfile(p/key,dest/key)
(dest/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
(dest/'index.html').write_text(shell.replace('<main>','<noscript><style>body.start :is(main,.home-footer,.home-nav){display:none}</style><p class="noJS">Common Indices uses JavaScript for search. <a href="/items">Read the reviewed guides without JavaScript</a>.</p><nav class="noJS" aria-label="Catalog resources"><a href="/directory/sources">Sources and coverage</a> · <a href="/catalog/index.json">Catalog manifest (JSON)</a> · <a href="/catalog/schema.json">Record schema (JSON)</a> · <a href="https://github.com/priyamsameer95-sys/WORK/issues/new">Submit on GitHub</a></nav></noscript><main>').replace('</head>','<link rel="alternate" type="application/json" href="/api/v1/items" title="Reviewed guides"></head>'))
(dest/'preview.js').write_text(client(True).rstrip()+'\n')
(dest/'preview.css').write_text(style.rstrip()+'\n')
library_doc=shell.split('</head>')[0].replace('href="/preview.css"','href="preview.css"')+'''</head><body><script src="preview.js"></script><script>
'''+input_js.split('const paths =')[0]+'''
const normalize=s=>String(s).normalize("NFKD").toLowerCase().replace(/[^\\p{L}\\p{N}]+/gu,' ').trim();
const extension='''+js({key:extension[key] for key in ('stats','suppressed','services')})+''';
'''+index[index.index('function bytes('):index.index('async function engine(')]+(p/'expansion/catalog.js').read_text()+'''
openExpandedLibrary('@@MVP@@',false);
</script></body></html>'''
(dest/'Library.html').write_text(library_doc.replace('@@MVP@@',('' if mvp.parent==dest else '../')+mvp.name))
if '--offline' in __import__('sys').argv:
    # Atomic replacement preserves the embedded search catalog byte-for-byte.
    offline_style=style+'\n'+artwork
    for face in (p/'fonts').glob('*.woff2'):
        uri='data:font/woff2;base64,'+base64.b64encode(face.read_bytes()).decode()
        offline_style=offline_style.replace('fonts/'+face.name,uri)
    offline=shell.replace('<link rel="stylesheet" href="/preview.css">','<style>'+offline_style+'</style>').replace('<script src="/preview.js"></script>','<script>'+client(False)+'</script>')
    a,b=offline.split('@@PACK@@')

    from offline_pack import publish
    publish(mvp,a.encode(),packed_bytes,b.encode())
if (p/'DESIGN.md').is_file():copyfile(p/'DESIGN.md',dest/'DESIGN.md')
if not portable:
    # Ship the generators alongside the generated catalog.
    for name in ['journey','app/web','app/build','app/src']:
        (dest/'source'/name).mkdir(exist_ok=True,parents=True)
    (dest/'source/journey/artwork_samples').mkdir(exist_ok=True)
    for image in (p/'artwork_samples').glob('*.jpg'):
        copyfile(image,dest/'source/journey/artwork_samples'/image.name)
    (dest/'source/journey/art').mkdir(exist_ok=True)
    (dest/'source/journey/samples').mkdir(exist_ok=True)
    (dest/'source/journey/fonts').mkdir(exist_ok=True)
    for face in (p/'fonts').iterdir():
        if face.is_file() and face.suffix in ('.woff2','.txt','.md'):
            copyfile(face,dest/'source/journey/fonts'/face.name)
    for sample in (p/'samples').glob('*.json'):copyfile(sample,dest/'source/journey/samples'/sample.name)
    (dest/'source/journey/evidence').mkdir(exist_ok=True)
    for src in (p/'evidence').iterdir():
        if src.is_file() and src.suffix in ('.py','.json','.tsv','.md','.html'):copyfile(src,dest/'source/journey/evidence'/src.name)
    (dest/'source/journey/intake').mkdir(exist_ok=True)
    for src in (p/'intake').iterdir():
        if src.is_file() and src.suffix in ('.json','.html','.md'):copyfile(src,dest/'source/journey/intake'/src.name)
    for a in ['public_sources.py','public_search.js','public_cards.css','public_cards.js','public_report.py','check_public.py','test_public_sources.py','pack_evidence.py' ,'evidence_ui.js','evidence_ui.css','test_evidence.py','evidence_test.js','evidence_test.py','evidence_report.py','relevance.js','test_relevance.py','pilot_catalog.py','test_pilot_catalog.py','pilot_guides.json','test_pilot_content.py','guide.js','guide.css','system.css','register.css','home.js','frontdoor.css','autocomplete.css','ledger.css','specimen.js','specimen.css','detail_charts.js','detail_visuals.js','detail_flow.js','detail_flow.css','detail_profiles.json','test_detail_flow.py','test_specimen.py','test_autocomplete.py','test_ledger.py','test_brand.py','test_spreadsheet.py','test_guides.py',
      'readme_stats.py','readme_stats.json','readme_stats_samples.json','readme_stats.js','readme_stats.css','test_readme_stats.py',
      'build.py','offline_pack.py','post_reads.py','post_trial.js','DESIGN.md','merge.py','test_merge.py','test_home.py','test_search.py','satellite.py','satellite-links.json','test_satellite.py','home.css','home.html','examples.html','mark.svg',
      'explore.js','test_explore.py','test_json_default.py','guide_excerpts.json','popularity.js','popularity.py','test_popularity.py','github_map.json','github_signals.json','github_signals.py',
      'dataset_signals.py','dataset_signals.json','test_dataset_signals.py','package_map.json','package_signals.py',
      'package_signals.json','test_package_signals.py','french_signals.py','french_signals.json','test_french_signals.py','facets.js','browse.js','browse.css','test_browse.py','geography.py','test_geography.py','test_design.rb','landscape.py','labels.py','classify.py','scenes.py','card_parts.py','aquifer.svg','topics.json','overrides.json',
      'audit_inputs.py','record_copy.js','test_editor_repair.py','test_ui_release.py','test_library.cjs','editor.js','direct.js','request_rules.py','tester.py','community_routes.py','registry_routes.py','directory_routes.py',
      'test_tester.py','test_community_routes.py','test_registry_routes.py','test_directory_routes.py',
      'approved-routes.json','result.css','result.js','preview.js','readings.js','test_readings.cjs','preview.css','library.css','library.js','test_serve.py','serve.py',
      'Maharashtra.json','Karnataka.json','Tamil Nadu.json','Gujarat.json','test_cards.py','render_test.cjs','reference.json']:
        if (p/a).is_file():copyfile(p/a,dest/'source/journey'/a)
    for src in [*(p/'art').glob('*.py'),*(base/'web').glob('*'),*(base/'src').glob('*.rs'),base/'Cargo.toml',base/'Cargo.lock',base/'build/stats.json']:
        if src.is_file():copyfile(src,dest/'source'/src.relative_to(p.parent))
    (dest/'source/app/build/stats.json').write_text(json.dumps(statistics,indent=2))
print('Cards compiled to',dest)
