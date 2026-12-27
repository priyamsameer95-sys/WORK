// Prepare the browser's display rows and compact word lists once per release.
// The normalized inputs remain available to the full spelling/prefix engine.
const fs = require('node:fs');
const path = require('node:path');
const zlib = require('node:zlib');
const {createHash} = require('node:crypto');
const {settings} = require('./build_dataset_shards.cjs');
const {datasetBuckets} = require('./dataset_shards.js');

function buildTerms(sources, rules, write, names=[]) {
  const {slug,stem,bucket} = datasetBuckets(rules);
  const blocks = new Map();
  function add(key,value) {
    const name = bucket(key);
    if (!blocks.has(name)) blocks.set(name, Object.create(null));
    const data = blocks.get(name);
    (data[key] ||= []).push(value);
  }
  const open = [];
  for (const [i,text] of sources.entries()) {
    const lines = text.trimEnd().split('\n');
    if (lines.length !== (i ? rules.total-rules.offset : rules.offset)) throw Error('Unexpected API count');
    for (const [n,line] of lines.entries()) {
      const id = n + (i ? rules.offset : 0);
      const [,access,code,title,...fields] = line.split('\t');
      open.push(access === '1' ? 1 : 0);
      if (code) add('!'+slug(code),id);
      if (title) add('^'+slug(title),id);
      for (const name of new Set(names[id])) if (name) add('='+name,id);
      const terms = new Set();
      for (const raw of [title,...fields.slice(0,3)].join(' ').split(/\s+/)) {
        const word=stem(raw);
        if (word && Buffer.byteLength(word)<=72) terms.add(word);
      }
      for (const word of terms) add('W'+word,id);
    }
  }
  const blocksByName = {};
  for (const [name,block] of blocks) blocksByName[name] = write(block);
  return {blocks:blocksByName, open:Buffer.from(open).toString('base64'), rules};
}

function compile(input,output) {
  const write = (value,raw=false) => {
    const body=zlib.gzipSync(raw ? value : JSON.stringify(value),{level:7});
    const key=createHash('sha256').update(body).digest('hex').slice(0,32);
    fs.writeFileSync(path.join(output,key+'.bin'),body);
    return key;
  };
  const {packed,cardIndex,extension,plans,examples,testerGaps} = JSON.parse(fs.readFileSync(input));
  const decode = text => zlib.gunzipSync(Buffer.from(text,'base64'));
  const services=JSON.parse(decode(extension.services));
  const head=JSON.parse(decode(packed.head));
  const core=decode(packed.services).toString();
  const rules=settings(extension.stats);
  Object.assign(rules,{words:128,exact:64,offset:head.length,total:head.length+services.length});
  const paths = {};
  // Reuse the checked-in normalization and request allowlist. No downloaded
  // data is evaluated. Only these reviewed local function definitions run.
  const html=fs.readFileSync(path.join(__dirname,'index.html'),'utf8');
  const preview=fs.readFileSync(path.join(__dirname,'preview.js'),'utf8');
  const section=(text,begin,end)=>{
    const lo=text.indexOf(begin),hi=text.indexOf(end,lo);
    if (lo<0 || hi<lo) throw Error('Missing client function: '+begin);
    return text.slice(lo,hi);
  };
  const prepare=new Function('cardIndex','extension','services','plans','testerGaps','head',[
    '"use strict";',
    section(preview,'function directURL(raw)','// Validate once,'),
    section(preview,'function browserRequest(','async function hostedRead('),
    section(html,'const normalize = (s)','const requestCache'),
    section(html,'function supplementalDatasetAccess(','async function extendCatalog('),
    section(html,'function addServiceCard(','async function openExpandedLibrary('),
    'const bytes = data=>Buffer.from(data,"base64"), additionalServices=services;',
    'configureHostedPlans(plans,cardIndex.api,testerGaps);',
    section(html,'const country=[...bytes(cardIndex.geo.api)];','const fn2=await engine('),
    'return {terms, names:head.map(([id,name])=>[id,name,cardIndex.api[id][2]].map(normalize))};'
  ].join('\n'));
  const {terms:extra,names} = prepare(cardIndex,extension,services,plans,testerGaps,head);
  paths.terms = buildTerms([core,extra],rules,write,names);
  paths.engines = [write(core,true),write(extra,true)];
  paths.tester = write({plans,examples});
  const compactPlans={};
  for (const [id,options] of Object.entries(plans)) {
    if (!options.length) continue;
    const {url,method,headers,body,evidence,format}=options[0];
    compactPlans[id]=[{url,method,headers:!!headers,body:!!body,evidence:!!evidence,format}];
  }
  // Pair related titles/descriptions for efficient compression. Preserve all
  // ordinals so links, filters and the API and dataset tabs agree.
  const rows=head.map((row,i)=>[row,cardIndex.api[row[0]],!!services[i-rules.offset]?.protocol]);
  const parts=[];
  for (let i=0; i<rows.length; i+=3300) parts.push(write(rows.slice(i,i+3300)));
  paths.rows=parts;
  paths.detail=[];
  for (let i=0;i<services.length;i+=64) paths.detail.push(write(services.slice(i,i+64)));
  paths.labels = write(Buffer.concat([Buffer.from(cardIndex.datasetCodes,'base64'),
    Buffer.from(extension.labels,'base64'),decode(extension.formats.codes)]),true);
  paths.metadata=write({geo:cardIndex.geo,plans:compactPlans,publicItems:extension.publicItems,
    regional:extension.regional,coverageNotes:extension.coverageNotes});
  delete cardIndex.api;
  delete cardIndex.geo;
  delete cardIndex.datasetCodes;
  for (const key of ['services','labels','publicItems','regional','coverageNotes']) delete extension[key];
  delete extension.formats.codes;
  delete packed.head;
  delete packed.services;
  paths.files = write(packed.files);
  // Detail shards and samples are irrelevant to the first render.
  packed.files = {datasets:packed.files.datasets, extendedDatasets:packed.files.extendedDatasets,
                  extendedDatasetPrefix:packed.files.extendedDatasetPrefix};
  fs.writeFileSync(path.join(output,'prepared.json'),JSON.stringify({paths,cardIndex,extension,packed,testerGaps}));
}
if (require.main===module) compile(process.argv[2],process.argv[3]);
module.exports={buildTerms};
