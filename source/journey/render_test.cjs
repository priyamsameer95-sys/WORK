'use strict';
// Invoked by test_cards.py. The packed catalog arrives over stdin as JSON data.
// Execute only the checked-in, browser-independent transforms. Do not start the app.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { gunzipSync } = require('node:zlib');
const { compileFunction } = require('node:vm');

const read = (...names) => fs.readFileSync(path.join(...names), 'utf8');
const dest = process.argv[2];
const shell = read(dest, 'index.html');
const controller = read(dest, 'preview.js');
const db = JSON.parse(controller.split('const cardIndex=')[1].split(';\n')[0]);
const routes = JSON.parse(read(dest, 'routes.json'));
const report = JSON.parse(read(dest, 'report.json'));
const packed = JSON.parse(fs.readFileSync(0, 'utf8'));
const decode = key => JSON.parse(gunzipSync(Buffer.from(packed[key], 'base64')));
const head = decode('head');
const cat = decode('cats');
const byID = new Map(head.map(([id], i) => [id, i]));
const codes = Buffer.from(db.datasetCodes, 'base64');
const topics = Object.keys(db.topics);
const web = path.join(__dirname, '..', 'app', 'web');
const input = read(web, 'input.js');
const index = read(web, 'index.js');
const escSource = input.slice(input.indexOf('const esc ='), input.indexOf('const paths ='));
const normalizeSource = index.slice(index.indexOf('const normalize ='), index.indexOf('const requestCache ='));
const drecSource = index.slice(index.indexOf('async function drec('));
const renderer = read(__dirname, 'result.js');
for (const part of [escSource, normalizeSource, drecSource]) {
  assert(part.length && shell.includes(part.trim()), 'Deployed client and JS source differ. Rebuild first.');
}
assert(controller.includes(renderer.trim()), 'Rebuild after changing result.js');
let lastBlock, rows;
function unpack(block) {
  if (lastBlock !== block) {
    lastBlock = block;
    rows = decode(block);
  }
  return rows;
}

const source = [escSource, normalizeSource, drecSource, renderer,
  'return {esc, drec, modelForApi, modelForDataset, cardMarkup, resultCard, safeScene, withTopicMatches, normalize};'
].join('\n');
const api = compileFunction(source, ['cardIndex','head','cat','byID','unpack'])(db,head,cat,byID,unpack);
const {esc, drec, modelForApi, modelForDataset, cardMarkup, resultCard, safeScene, withTopicMatches, normalize} = api;

function checkMarkup(m, html, expectedLive, library = false) {
  const ref = 'hit-' + m.type + m.index;
  const action = m.type === 'd' ? 'View dataset' : expectedLive ? 'Try API' : 'View details';
  const scene = m.topic + '-' + m.variant;
  assert(Object.hasOwn(report.artwork, scene), ref);
  assert(m.title && m.by && m.summary && m.info && m.access, ref);
  assert.equal(m.live, expectedLive, ref);
  assert.equal(html.includes(' rc-playable'), expectedLive, ref);
  assert(html.includes('data-scene="' + scene + '"'), ref);
  assert(html.includes('data-listing="' + esc(m.id) + '"'), ref);
  assert(html.includes('class="rc-topic">' + esc(db.topics[m.topic][0]) + '</span>'), ref);
  assert(html.includes('id="' + ref + '-cta">' + action + '</span>'), ref);
  assert(html.includes('id="' + ref + '-title" title="' + esc(m.title) + '">' + esc(m.title)), ref);
  assert(html.includes('id="' + ref + '-desc">' + esc(m.summary)), ref);
  assert(html.includes('id="' + ref + '-by"') && html.includes('id="' + ref + '-access"'), ref);
  assert(html.includes('>' + esc(m.access) + '</span>') && html.includes('>' + esc(m.info) + '</span>'), ref);
  assert(html.includes('aria-labelledby="' + ref + '-cta ' + ref + '-title"'), ref);
  assert(html.includes('aria-describedby="' + ref + '-by ' + ref + '-desc ' + ref + '-access"'), ref);
  assert.equal((html.match(/<(?:a|button|input|select|textarea)\b/g) || []).length, 1, ref);
  assert(html.includes((library ? '<a ' : '<button ') + 'class="choose rc-next" id="' + ref + '"'), ref);
  if (!library) assert(html.includes('data-act="open:' + m.type + ':' + m.index + '"'), ref);
  assert(!/<(?:script|frame|iframe|object|embed|form|img|style)\b|<(?:[^>"]|"[^"]*")*\son\w+\s*=/i.test(html), ref);
}

function edgeCases() {
  for (const bad of [0, 5, 2.5, '1', null, undefined]) assert.equal(safeScene('water', bad), 'data-1');
  assert.equal(safeScene('missing', 1), 'data-1');
  const attack = '<img src="bad" onerror="boom">&\'';
  const encoded = '&lt;img src=&quot;bad&quot; onerror=&quot;boom&quot;&gt;&amp;&#39;';
  assert.equal(esc(attack), encoded);
  const fake = [attack, attack, attack, attack, '', '', attack];
  const model = modelForApi(fake, 0, true);
  assert.equal(model.access, 'Check access');
  assert.equal(model.live, false);
  for (const link of ['', '/?q=' + attack]) {
    const html = cardMarkup(model, link);
    assert(!html.includes('<img') && html.includes(encoded));
    if (link) assert(html.includes('href="/?q=' + encoded + '"'));
    checkMarkup(model, html, false, !!link);
  }
  for (const id of ['missing', 'constructor', '__proto__']) {
    const missing = modelForApi([id], 0, true);
    assert(!missing.live && missing.topic === 'data');
  }
  for (const pos of [-1, codes.length]) {
    const missing = modelForDataset({key:'future',code:'unknown',service:'unknown'}, pos);
    assert(!missing.live && missing.topic === 'data');
  }
  const row = id => modelForApi(head[byID.get(id)], byID.get(id), true);
  const water = row('water-004');
  assert(water.live && water.topic === 'water' && water.variant === 1 && water.region === 'India');
  assert.match(water.title, /groundwater/i);
  assert.match(water.title, /turbidity/i);
  const ondc = row('community-6');
  assert(!ondc.live && ondc.topic === 'commerce');
  assert.match(ondc.title, /ONDC/i);
  assert.match(ondc.access, /participation/i);
  assert(!row('api-0034').live);
  assert.equal(row('community-0').topic,'weather');
  assert(row('community-0').live);
  const ranked = Uint32Array.from([byID.get('water-004')]);
  for (const q of ['Water', 'पानी']) {
    const expanded = Array.from(withTopicMatches(ranked, normalize(q), 0));
    assert.equal(expanded[0], ranked[0]);
    assert.equal(expanded.length, report.topics.water.apis);
    assert.equal(new Set(expanded).size, expanded.length);
    assert.deepEqual(withTopicMatches(ranked, normalize(q), 4), ranked);
    const keyless = withTopicMatches(ranked, normalize(q), 1);
    assert(keyless.every(i => db.api[head[i][0]][6] === 'No API key required'));
  }
}

async function main() {
  edgeCases();
  let live = 0;
  for (let i = 0; i < head.length; i++) {
    const row = head[i], id = row[0], allowed = Object.hasOwn(routes, id);
    if (allowed) live++;
    for (const online of [true, false]) {
      const available = allowed && online;
      const model = modelForApi(row, i, available);
      // A generic online flag can never override a listing's access policy.
      assert.equal(modelForApi(row, i, online).live, available, id);
      assert.equal(model.id, id);
      checkMarkup(model, resultCard(row, i, available), available);
      checkMarkup(model, cardMarkup(model, '/#q=api&view=s&id=' + i), available, true);
    }
  }
  assert.equal(live, report.coreLive);
  assert.equal(Object.keys(routes).length,report.live);
  console.log('Rendered ' + head.length + ' APIs in local and offline modes, including the library and ' + live + ' live paths.');
  let n = 0;
  for (; n < codes.length; n++) {
    const record = await drec(n);
    const model = modelForDataset(record, n);
    assert.equal(model.id, record.key + ':' + record.code, String(n));
    assert.equal(model.topic, topics[codes[n] >>> 2], String(n));
    assert.equal(model.variant, codes[n] % 4 + 1, String(n));
    assert.equal(model.access, db.datasetAccess[record.access], String(n));
    checkMarkup(model, cardMarkup(model), false);
  }
  const extension = JSON.parse(read(dest,'expansion.json'));
  assert.equal(n, extension.stats.original.datasets);
  assert.equal(head.length, extension.stats.original.apis);
  const extSource=read(__dirname,'expansion','catalog.js');
  assert(shell.includes(extSource.trim()));
  const pages=read(dest,'datasets.js').split('\n').filter(line=>line.startsWith('"')).map(line=>line.slice(1,-2));
  const extra=compileFunction([escSource,renderer,extSource,
    'const cache=new Map(); pagesReady=Promise.resolve(pages); datasetSkin+=atob(extension.labels);',
    'return {modelForApi,modelForDataset,addServiceCard,additionalDataset};'
  ].join('\n'),['extension','cardIndex','pages','plans','inflate','packed'])(
    extension,db,pages,JSON.parse(read(dest,'requests.json')),async encoded=>gunzipSync(Buffer.from(encoded,'base64')),packed);
  const additions=JSON.parse(gunzipSync(Buffer.from(extension.services,'base64')));
  for(let i=0;i<additions.length;i++){
    const row=extra.addServiceCard(additions[i],i);
    const model=extra.modelForApi(row,i+head.length,true);
    const ready=Object.hasOwn(routes,additions[i].id);
    const service=additions[i];
    if(service.lane==='public_sources')assert.equal(ready,Boolean(service.url),service.id);
    else assert.equal(ready,service.auth==='No key'&&service.id!=='world-v3-b00f1b9bf19e74',service.id);
    checkMarkup(model,cardMarkup(model),ready);
    assert.equal(extra.modelForApi(row,i+head.length,false).live,false);
  }
  assert.equal(head.length+additions.length-Object.keys(extension.suppressed.s).length,report.apis);
  for(let i=0;i<extension.stats.added.datasets;i++){
    const record=await extra.additionalDataset(n);
    const model=extra.modelForDataset(record,n++);
    assert(record.docs_url.startsWith('https://'));
    checkMarkup(model,cardMarkup(model),false);
  }
  assert.equal(n-Object.keys(extension.suppressed.d).length,report.datasets);
  console.log('Validated '+additions.length+' additional API cards and '+pages.length+' compressed dataset pages.');
  console.log('Rendered ' + n + ' dataset cards with matching source IDs, artwork and one action each.');
}
main().catch(error => { console.error(error); process.exitCode = 1; });
