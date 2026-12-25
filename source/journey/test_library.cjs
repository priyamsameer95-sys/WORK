// Run with node source/journey/test_library.cjs. No DOM or network dependencies.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const read = name => fs.readFileSync(path.join(__dirname, name), 'utf8');
const library = read('library.js');
const normalizer = read('../app/web/index.js').split('const normalize = ')[1].split('const requestCache')[0];
const normalize = vm.runInNewContext('const normalize = '+normalizer+'normalize');
const cards = JSON.parse(read('../../preview.js').split('const cardIndex=')[1].split(';\n')[0]);
const topics = Object.keys(cards.topics);
const illustrations = topics.flatMap(key=>[1,2,3,4].map(v=>[key+'-'+v,{key,v}]));
const select = library.slice(library.indexOf('const selected=illustrations.filter'),library.indexOf('total=selected.length'));
const lookup = vm.runInNewContext('(term)=>{const k="";'+select+'return selected.map(row=>row[0])}',{
  normalize,illustrations,topicName:key=>cards.topics[key][0]
});
for(const [name] of illustrations){
  for(const suffix of ['','.svg']){
    assert.deepEqual(Array.from(lookup(normalize(name+suffix))),[name]);
  }
}
const rows=Array.from({length:45},(_,index)=>({
  id:'api-'+index,index,title:'Book '+index,by:'Museum',topic:'art',variant:1,
  access:'No API key required'
}));
const cardIndex={api:Object.fromEntries(rows.map(m=>[m.id,[]]))};
function launch(search,entry){
  let focused='';
  const location={pathname:'/',protocol:'https:',search};
  const history={
    state:entry,
    replaceState(next,_,url){this.state=structuredClone(next);location.search=url},
    pushState(next,_,url){this.previous=this.state;this.replaceState(next,_,url)}
  };
  const window={scrollY:0,scrollTo(x,y){this.scrollY=y},addEventListener(name,fn){this[name]=fn}};
  function node(id){return {id,value:'',setAttribute(){},focus(){focused=id},scrollIntoView(){},insertAdjacentHTML(){}}}
  const controls=Object.fromEntries(['catalogSwitch','artSwitch','cardQuery','cardTopic','cardState','bookGrid','showBook','previousBook','resetBook','cardCount','head'].map(key=>[key,node(key)]));
  const root={contains:()=>true,querySelector:s=>controls[s.slice(1)]||controls.head};
  const document={
    body:{replaceChildren(){}},createElement:()=>root,
    getElementById:id=>id&&(controls[id]||node(id))
  };
  vm.runInNewContext(library+';showLibrary("/",false)',{
    location,history,document,window,URLSearchParams,cardIndex,normalize,
    extension:{suppressed:{s:{42:"alias",43:"alias",44:"held"}}},hiddenAPIs:new Set([42,43,44]),topicKeys:['art','weather'],topicName:k=>k,
    modelForApi:(_,i)=>rows[i],safeScene:(k,v)=>k+'-'+v,esc:String,resultIcon:()=>'',cardMarkup:()=>'<a></a>'
  });
  controls.bookGrid.children=[];
  return {...controls,location,history,window,focus:()=>focused};
}
for(const view of ['cards','art']){
  const form=launch('?library='+view);
  for(const term of ['!!!','   ','유물','api-13']){
    form.cardQuery.value=term;
    form.cardQuery.oninput();
    assert.equal(form.resetBook.hidden,false);
    assert.equal(new URLSearchParams(form.location.search).get('find'),normalize(term)?term:null);
    form.resetBook.onclick();
    assert.equal(form.cardQuery.value,'');
    assert.equal(form.resetBook.hidden,true);
  }
}
const ui=launch('?library=cards');
ui.cardQuery.value='!!!';
ui.cardQuery.oninput();
assert.equal(ui.resetBook.hidden,false);
assert.equal(ui.location.search.includes('find='),false);
assert.match(ui.cardCount.textContent,/letters or numbers/);
ui.resetBook.onclick();
assert.equal(ui.cardQuery.value,'');
ui.cardQuery.value='Museum';
ui.cardQuery.oninput();
ui.cardTopic.value='art';
ui.cardTopic.onchange();
ui.cardState.value='anonymous';
ui.cardState.onchange();
ui.showBook.onclick();
assert.match(ui.cardCount.textContent,/24 of 42/);
assert.match(ui.bookGrid.innerHTML,/aria-label="art-1.svg · See artwork for api-17"/);
ui.window.scrollY=1820;
const filename={dataset:{art:'art-1'},id:'art-17'};
ui.bookGrid.onclick({target:{closest:()=>filename}});
assert.equal(ui.focus(),'scene-art-1');
assert.equal(ui.cardState.hidden,true);
assert.equal(ui.previousBook.hidden,false);
const prior=ui.history.previous;
ui.window.popstate({state:prior});
assert.equal(ui.focus(),'art-17');
assert.equal(ui.window.scrollY,1820);
ui.bookGrid.onclick({target:{closest:()=>filename}});
ui.resetBook.onclick();
ui.catalogSwitch.onclick();
assert.equal(ui.cardQuery.value,'Museum');
assert.equal(ui.cardTopic.value,'art');
assert.equal(ui.cardState.value,'anonymous');
assert.equal(ui.focus(),'art-17');
assert.equal(ui.window.scrollY,1820);
assert.match(ui.cardCount.textContent,/24 of 42/);
const link=Object.assign(new URL('https://example.org/#view=s&id=17'),{id:'hit-s17'});
ui.bookGrid.onclick({target:{closest:s=>s==='a.rc-next'?link:null}});
const query='?'+new URLSearchParams(link.hash.slice(1)).get('libraryReturn');
for(const view of [launch(query),launch(ui.location.search,ui.history.state)]){
  assert.equal(view.focus(),'hit-s17');
  assert.equal(view.window.scrollY,1820);
  assert.equal(view.cardQuery.value,'Museum');
  assert.equal(view.cardTopic.value,'art');
  assert.equal(view.cardState.value,'anonymous');
  assert.match(view.cardCount.textContent,/24 of 42/);
}
ui.window.scrollY=0;
ui.bookGrid.onclick({target:{closest:s=>s==='a.rc-next'?link:null}});
const first=launch('?'+new URLSearchParams(link.hash.slice(1)).get('libraryReturn'));
assert.equal(first.history.state.views.cards.y,0);
assert.equal(first.window.scrollY,0);
const archive=launch('?library=art&archive=1&find=art-1.svg');
assert.match(archive.cardCount.textContent,/1 of 1/);
assert.match(archive.bookGrid.innerHTML,/2 archived listings/);
const plate={id:'scene-art-1',dataset:{scene:'art-1'}};
archive.bookGrid.onclick({target:{closest:()=>plate}});
assert.match(archive.cardCount.textContent,/2 of 2/);
archive.previousBook.onclick();
assert.equal(archive.cardQuery.value,'art-1.svg');
assert.equal(archive.focus(),'scene-art-1');
archive.cardQuery.value='weather-1.svg';
archive.cardQuery.oninput();
assert.match(archive.bookGrid.innerHTML,/0 archived listings/);
assert.doesNotMatch(archive.bookGrid.innerHTML,/<button/);
console.log(illustrations.length+' illustration stems and filenames, filter recovery, archive, shortcut, explicit and history detail returns passed.');
