from card_parts import *
import re,subprocess,xml.etree.ElementTree as ET
page=(dest/'index.html').read_text()
assert page.count('role="search"')==1 and page.count('role="combobox"')==1
assert 'Find public APIs and datasets' in page and 'Common <em>Indices' in page
report=json.loads((dest/'report.json').read_text())
title=report['product']+' · '+report['version']
assert title=='Common Indices · v2 Alpha'
for file in (dest/'index.html',dest/'Library.html',mvp):
    with file.open(encoding='utf-8') as f:
        assert '<title>'+title+'</title>' in f.read(2048),file
assert '<h2 id="infoTitle">'+title+'</h2>' in page
assert 'common-indices-' in page
s=page.split('<script>')[-1].split('</script>')[0]
controller=(dest/'preview.js').read_text()
examples=re.findall(r'data-query="(\w+)"',page)
styles=page if '.home-art{' in page else (dest/'preview.css').read_text()
homeArt=styles.split('.home-art{',1)[1].split('}',1)[0]
svg=base64.b64decode(re.search('url\\("data:image/svg\\+xml;base64,([^"]+)',homeArt).group(1))
root=ET.fromstring(svg)
assert root.get('viewBox')=='0 0 1600 390'
svgids={elt.get("id") for elt in root.iter() if elt.get("id")}
assert set(re.findall('(?:href="#|url\\(#)([a-zA-Z0-9_-]+)',svg.decode()))<=svgids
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
let searched=[];
const search=t=>searched.push(t);
const reset=()=>{}, detail=node('detail');
const key=key=>q.listeners.keydown({key,preventDefault(){}})
"""
test="""
(async()=>{
[indexer,head,cat]=await Promise.all([engine(packed.engine,packed.services,0),unpack("head"),unpack("cats")])
byID=new Map(head.map(([id],i)=>[id,i]));ready=true;
q.focus();
form.listeners.submit({preventDefault(){}});
assert.deepEqual(suggestions.map(s=>s.label.toLowerCase()),queries);
key("ArrowDown");key("Enter");assert.equal(searched.pop().toLowerCase(),queries[0]);
key("Escape");assert(panel.hidden)
for (const btn of buttons)node('.examples').listeners.click({target:{closest:()=>btn}});
assert.deepEqual(searched,queries)
q.value='wate';
showSuggestions();
assert(suggestions.length>0);
console.log('Suggestions',suggestions.map(x=>x.label))
key('Escape');assert(panel.hidden)
q.value="भूजल";q.listeners.compositionstart();key('Enter');assert.deepEqual(searched,queries)
q.listeners.compositionend();key('Enter');assert.equal(searched.pop(),q.value)
q.value="weather no key";form.listeners.submit({preventDefault(){}});assert.equal(searched.pop(),q.value);
closeList();console.log("Form, empty search, keyboard, IME, examples, illustration OK")
})().catch(e=>{console.error(e);process.exit(1)})
"""
js='const queries='+json.dumps(examples)+';const buttons=queries.map(query=>({dataset:{query},textContent:query}));'+mock+'const packed='+packed_source().decode()+';\n'+controller[controller.index('const physName'):controller.index('let view,')]+controller[controller.index('const cardIndex='):controller.index('// This inspection view')]+s[s.index('function bytes('):s.index('const plans=')]+test
r=subprocess.run(['node','-'],input=js.encode(),stderr=subprocess.PIPE)
if r.returncode:print(r.stderr.decode()[-910:]);raise SystemExit(r.returncode)