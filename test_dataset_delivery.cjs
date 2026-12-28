// Execute the shipped search routing against a minimal history and storage fixture.
const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {createHash, webcrypto} = require('node:crypto')
const vm = require('node:vm')
const read = file => readFileSync(__dirname + '/' + file, 'utf8')
const html = read('index.html')
function section(start, end, text = html) {
  const i = text.indexOf(start), j = text.indexOf(end, i)
  assert.ok(i >= 0 && j > i, start)
  return text.slice(i, j)
}

test('release and regeneration snippets match', () => {
  for (const [file, start, end] of [
    ['source/app/web/input.js', 'function choose(', 'function setOption('],
    ['source/journey/browse.js', 'function search(raw', 'function refine('],
    ['source/journey/expansion/catalog.js','async function additionalDataset(', 'function additionalService(']
  ]) assert.equal(section(start,end),section(start,end,read(file)))
})

function app(hash = '') {
  const calls = [], entries = []
  const location = {hash}
  const history = {
    pushState(state, _, hash) { entries.push({state, hash}); this.state=state; location.hash=hash },
    replaceState(state, _, hash) { this.state=state; if (hash) location.hash=hash },
    back() { entries.pop(); const prior=entries.at(-1); this.state=prior.state; location.hash=prior.hash; ui.navigate() }
  }
  const noop = () => {}
  const ui = vm.createContext({
    URLSearchParams, location, history, calls, entries, ready:true, cardLive:true, productTitle:'Example',
    routeVersion:0, active:'', current:null, scrollY:0, clear:{}, results:{hidden:true}, detail:{hidden:true},
    document:{body:{classList:{remove:noop}}}, window:{scrollTo:noop}, el:noop,
    cancelTrial:noop, closeList:noop, placeholder:noop, rememberTopic:noop,
    q:{value:'water', removeAttribute:noop, blur:noop}, suggestions:[],
    normalize:String, lookup:query=>({query}), paintResults:(_,o)=>calls.push(o.pending?'pending':'paint'),
    coreLookup:async()=>calls.push('core'), searchMetadata:async()=>calls.push('metadata'),
    mergeDatasetHits:()=>[42]
  })
  vm.runInContext([
    section('const typedFormats =', 'function prepare(raw)'),
    section('function choose(', 'function setOption('),
    section('const modes =','function accessGroup('),
    section('async function datasetLookup(', '\n}\n') + '\n}',
    section('let matches, lookupCache', 'const tabIcons='),
    section('function navigate()', 'async function about()'),
    `facets={values:{country:['India'],topic:[],type:[],access:[]},s:{ids:[1]},d:{ids:[2]}};
    function openPage(kind,id,restore){
      if (!restore) history.pushState({parent:true},'',routeURL(active,kind,id))
      calls.push(kind+id)
    }`
  ].join('\n'), ui)
  return ui
}

test('direct API suggestion preserves filtered Back URL and defers full search until Back', async () => {
  const ui = app('#tab=all&country=India')
  ui.navigate()
  ui.calls.length=0
  ui.q.value='water'
  ui.suggestions.push({d:{i:7}})
  ui.choose(0)
  assert.deepEqual(ui.calls,['s7'])
  assert.equal(ui.results.hidden,true)
  assert.equal(ui.location.hash,'#q=water&country=India&view=s&id=7')
  ui.history.back()
  assert.equal(ui.location.hash,'#q=water&country=India')
  assert.equal(ui.results.hidden,false)
  await new Promise(resolve=>setImmediate(resolve))
  assert.deepEqual(ui.calls,['s7','core','metadata','pending','paint'])
})

test('direct dataset suggestions, deep links, API-only queries and browse skip full lookup', () => {
  const ui=app()
  ui.suggestions.push({d:{kind:'d',i:42}})
  ui.choose(0)
  assert.equal(ui.location.hash,'#q=water&view=d&id=42')
  assert.deepEqual(ui.calls,['d42'])
  for (const hash of ['#q=water&view=d&id=42','#q=water&tab=apis','#tab=datasets','#tab=all','#q=water&try=1']) {
    const ui=app(hash)
    ui.navigate()
    assert.deepEqual(ui.calls,[hash.includes('view=d')?'d42':'paint'])
  }
})

test('switching from APIs to datasets and submitting a normal suggestion still search both indexes', () => {
  const ui=app('#q=water&tab=apis')
  ui.navigate()
  ui.switchTab('datasets')
  assert.deepEqual(ui.calls,['paint','core','metadata','pending'])
  const other=app()
  other.suggestions.push({label:'weather'})
  other.choose(0)
  assert.deepEqual(other.calls,['core','metadata','pending'])
})

test('typed CSV is applied while preserving the original search and supports an explicit filter', () => {
  const ui=app()
  ui.search('population CSV')
  assert.equal(ui.location.hash,'#q=population+CSV')
  assert.equal(vm.runInContext('scope.type',ui),'CSV')
  assert.equal(vm.runInContext('scope.inferredType',ui),true)
  assert.equal(vm.runInContext('current.query',ui),'population')
  ui.refine({type:'CSV'})
  assert.equal(ui.location.hash,'#q=population&type=CSV')
  assert.equal(vm.runInContext('scope.type',ui),'CSV')
  assert.equal(vm.runInContext('scope.inferredType',ui),false)
})

test('supplemental details reuse verified loaded pages and fall back to a single shard', async () => {
  const body=JSON.stringify([['an-id','Example']])
  const digest=createHash('sha256').update(body).digest('hex')
  for (const [pages,requests] of [[null,1],[[body],0],[['stale'],1]]) {
    const calls=[]
    const ui=vm.createContext({
      crypto:webcrypto, TextEncoder, coreCounts:{datasets:10}, extension:{size:10,checksums:[digest]},
      cache:new Map(), packed:{files:{extendedDatasetPrefix:'/records/'}}, pagesReady:!!pages, ciPages:pages,
      unpackJSON:JSON.parse, datasetGroup:()=>[11,'archive'], supplementalDatasetAccess:()=>'', packError:false,
      fetch:async url=>{calls.push(url); return {ok:true,text:async()=>body}}
    })
    vm.runInContext(section('async function readPage(', 'function additionalService('),ui)
    assert.equal((await ui.additionalDataset(10)).service,'Example')
    assert.deepEqual(calls,requests?['/records/'+digest+'.txt']:[])
  }
})
