from card_parts import *
import re,subprocess
page=(dest/'index.html').read_text()
assert page.count('role="search"')==1 and page.count('role="combobox"')==1
assert '<span>Common Indices</span>' in page
report=json.loads((dest/'report.json').read_text())
title=report['product']+' · '+report['version']
assert title=='Common Indices · v2 Alpha'
for file in (dest/'index.html',dest/'Library.html',mvp):
    with file.open(encoding='utf-8') as f:
        assert '<title>'+title+'</title>' in f.read(2048),file
assert '<h2 id="infoTitle">Sources and coverage</h2>' in page
assert 'common-indices-' in page
s=page.split('<script>')[-1].split('</script>')[0]
controller=(dest/'preview.js').read_text()
examples=re.findall(r'data-query="([^"]+)"',page)
assert examples==['air quality in India','government spending','school enrollment']
protein_preview=re.search(r'<p class="protein-preview">(.*?)</p>',page,re.S).group(1)
assert 'Protein Index' in protein_preview and 'Coming soon' in protein_preview
assert not re.search(r'<(?:a|button)\b|\b(?:href|tabindex|data-query|data-act)=',protein_preview)
assert 'id="quickFilters"' in page and 'id="searchHelp"' in page
assert 'aria-keyshortcuts="/"' in page
home_nav=re.search(r'<nav class="home-nav"[^>]*>(.*?)</nav>',page,re.S).group(1)
assert home_nav.count('<a ') == 1 and '<button' not in home_nav and '>Contribute</a>' in home_nav
assert 'No account needed to search' in page
assert 'Browse packs' not in page and 'Open schema' not in page
styles=(dest/'preview.css').read_text()
assert 'home-art' not in page+styles and page.count('class="ci-mark"')==2
assert 'prefers-reduced-motion:reduce' in styles and 'ci-arrive' in styles
assert 'What data do you need today?' in page
assert page.count('viewBox="0 0 34 36"')==2 and 'square-land' not in styles
# Production adds the reviewed intake during publication. The standalone
# homepage contains the prior catalog until that publication step runs.
source_counts=report.get('priorCatalog',report)
for group,label in [('apis','API listings'),('datasets','datasets')]:
    assert f'data-catalog="{group}">{source_counts[group]:,} {label}</button>' in page
assert 'id="go"' in page
mock="""
const assert =require('node:assert/strict');
const items=new Map()
const node=(id)=>{ if(!items.has(id))items.set(id,{
  id,value:'',listeners:{},hidden:true,style:{},attributes:{},classList:{add(){},remove(){}},
  addEventListener(k,fn){this.listeners[k]=fn},focus(){document.activeElement=this},children:[],
  getBoundingClientRect(){return {top:48,bottom:160}},
  setAttribute(k,v){this.attributes[k]=v},removeAttribute(k){delete this.attributes[k]}
});return items.get(id) }
const innerWidth=1200, innerHeight=840;
const window=node('window'),document=node('doc')
document.getElementById=node;
document.querySelector=node;
document.querySelectorAll=()=>buttons;
const cardLive=false, plans={};
let searched=[];
const search=t=>searched.push(t);
const reset=()=>{}, detail=node('detail');
const key=key=>q.listeners.keydown({key,preventDefault(){}})
"""
test="""
(async()=>{
[indexer,head,cat]=await Promise.all([engine(packed.engine,packed.services,0),unpack("head"),unpack("cats")])
byID=new Map(head.map(([id],i)=>[id,i]));ready=true;
await extendCatalog(indexer);
facets=makeFacets();
q.focus();
form.listeners.submit({preventDefault(){}});
// Preserve query spelling.
assert.deepEqual(suggestions.map(s=>s.label),queries);
key("ArrowDown");key("Enter");assert.equal(searched.pop(),queries[0]);
key("Escape");assert(panel.hidden)
for (const btn of buttons)node('.examples').listeners.click({target:{closest:()=>btn}});
assert.deepEqual(searched,queries)
q.value='wate';
showSuggestions();
assert(suggestions.length>0);
console.log('Suggestions',suggestions.map(x=>x.label))
key('Escape');assert(panel.hidden)
q.value='Population CSV';
showSuggestions();
assert(quickOptions.some(x=>x.label==='Format · CSV' && x.removeFormat));
key('Escape');assert.equal(q.value,'Population CSV');
key('Enter');assert.equal(searched.pop(),'Population CSV');
q.value="भूजल";q.listeners.compositionstart();key('Enter');assert.deepEqual(searched,queries)
q.listeners.compositionend();key('Enter');assert.equal(searched.pop(),q.value)
q.value="weather no key";form.listeners.submit({preventDefault(){}});assert.equal(searched.pop(),q.value);
closeList();console.log("Form, empty search, keyboard, IME, examples, both catalog shortcuts OK")
})().catch(e=>{console.error(e);process.exit(1)})
"""
def section(text, start, stop):
    begin = text.index(start)
    return text[begin:text.index(stop, begin)]

js = '\n'.join([
    'const queries='+json.dumps(examples)+';const buttons=queries.map(query=>({dataset:{query},textContent:query}));',
    mock, 'const packed='+packed_source().decode()+';',
    section(controller, 'const physName', 'let view,'),
    section(controller, 'const cardIndex=', '// This inspection view'),
    section(s, 'const stats=', 'const packed ='),
    section(s, 'function bytes(', 'const plans='),
    section(s, 'const modes =', '// Repository, package and portal counts'),
    section(s, 'function resolveSearchScope', 'function search(raw'),
    test,
])
r=subprocess.run(['node','-'],input=js.encode(),stderr=subprocess.PIPE)
if r.returncode:print(r.stderr.decode()[-910:]);raise SystemExit(r.returncode)
