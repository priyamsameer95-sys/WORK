// Convert the existing normalized catalog into a browser index at publish time.
// The legacy client and its source data stay available to open tabs and offline builds.
const fs = require('node:fs');
const path = require('node:path');
const zlib = require('node:zlib');
const crypto = require('node:crypto');
const {datasetBuckets} = require('./dataset_shards.js');

function settings(stats) {
  // Read the dictionary from the Rust source used for the shipped WASM engine.
  const code = fs.readFileSync(path.join(__dirname, 'source/app/src/lib.rs'), 'utf8');
  const skip = code.match(/const SKIP:&str="([^"]+)"/)[1].trim().split(/\s+/);
  const table = code.slice(code.indexOf('fn synonyms('),code.indexOf('impl Engine'));
  const synonyms = Object.create(null);
  const entries = [...table.matchAll(/((?:"[^"]+"\s*\|?\s*)+)=>\s*\{?\s*"([^"]+)"/g)];
  if (entries.length < 35 || entries.length !== table.split('=>').length-2)
    throw Error('Unexpected core synonym dictionary');
  for (const [,group,values] of entries) {
    for (const [,key] of group.matchAll(/"([^"]+)"/g)) synonyms[key] = values.split(' ');
  }
  const related = {water:['groundwater','hydrology','eau'],rainfall:['precipitation'],india:['indian','भारत'],
    groundwater:['aquifer','भूजल'],'पानी':['water','groundwater'],'जल':['water','groundwater']};
  const offset = stats.original.datasets;
  return {skip,synonyms,related,offset,total:offset+stats.added.datasets,words:1024,exact:512};
}
const normalize = text => String(text).normalize('NFKD').toLowerCase().replace(/[\u0300-\u036f]/g,'')
  .replace(/[^\p{L}\p{M}\p{N}]+/gu,' ').trim();
function supplementary(row,group) {
  const [,source,place] = group;
  const [id,title,date,by] = row;
  const more = source==='public' ? row.slice(7).join(' ') : source==='hub' ? row.slice(4,9).join(' ') : source==='kr' ? row[7] : '';
  const terms = [source==='hub'?'hugging face huggingface':source==='archive'?'doi':source,
    place==='United Kingdom'?'uk united kingdom':place,by,date?.slice(0,4),more];
  const code = normalize(id), name = normalize(title);
  return [code,name,new Set((code+' '+name+' '+normalize(terms.join(' '))).split(' '))];
}

function build(output, source, data, extension) {
  const rules = settings(extension.stats);
  rules.dense = [];
  const {hash,stem,slug,bucket} = datasetBuckets(rules);
  const manifest = Object.create(null);
  const buffers = new Map();
  const tmp = path.join(output,'parts');
  fs.mkdirSync(tmp, {recursive:true});
  // Spool independently so peak memory depends on a bucket, not the vocabulary.
  function flush(name) {
    const lines = buffers.get(name);
    if (lines) fs.appendFileSync(path.join(tmp,name),lines);
    buffers.set(name,'');
  }
  function emit(key, value) {
    const name = bucket(key);
    const text = (buffers.get(name)||'') + key + '\t' + value + '\n';
    buffers.set(name,text);
    if (text.length > 32768) flush(name);
  }
  let count = 0;
  function add(code,title,terms) {
    const id = count++, core = id < rules.offset;
    const rank = hash(code), pair = id+','+rank;
    emit(core?'*c':'*s',rank);
    if (core && code) emit('!'+slug(code),pair);
    if (code) emit('='+code,id);
    if (title) emit('^'+title,id);
    for (const word of terms) if (word) emit((core?'C':'S')+word,pair);
    const positions = new Map();
    const words = title.split(' ');
    for (let i=0; i<words.length; i++) {
      const word = words[i];
      if (!word) continue;
      const p = (i+1===words.length ? -1 : 1)*(i+1);
      if (positions.has(word)) positions.get(word).push(p);
      else positions.set(word,[p]);
    }
    for (const [word,values] of positions) emit('T'+word,id+','+(values.length===1?values[0]:JSON.stringify(values)));
  }
  const core = zlib.gunzipSync(Buffer.from(source,'base64')).toString('utf8');
  for (const line of core.trimEnd().split('\n')) {
    const [,,code,title,...fields] = line.split('\t');
    const words = new Set();
    for (const raw of [title,...fields.slice(0,3)].join(' ').split(/\s+/)) {
      const word = stem(raw);
      if (word && Buffer.byteLength(word)<=72) words.add(word);
    }
    add(code,title,words);
  }
  if (count !== rules.offset) throw Error('Core count differs from the index');
  let group = 0;
  for (const line of fs.readFileSync(data,'utf8').split('\n')) {
    if (!line.startsWith('"')) continue;
    const page = JSON.parse(zlib.gunzipSync(Buffer.from(line.trim().slice(1,-2),'base64')));
    for (const row of page) {
      while (count>=extension.groups[group][0]) group++;
      add(...supplementary(row,extension.groups[group]));
    }
  }
  if (count !== rules.total) throw Error('Supplemental count differs from the index');
  for (const name of buffers.keys()) flush(name);
  function save(name,content) {
    const bytes = zlib.gzipSync(content,{level:3});
    const digest = crypto.createHash('sha256').update(bytes).digest('hex');
    fs.writeFileSync(path.join(output,digest+'.bin'),bytes);
    manifest[name] = digest;
  }
  for (const name of buffers.keys()) {
    const file = path.join(tmp,name);
    const input = fs.readFileSync(file,'utf8');
    fs.unlinkSync(file);
    const groups = new Map();
    for (let start=0; start<input.length;) {
      const tab = input.indexOf('\t',start), end = input.indexOf('\n',tab);
      const key = input.slice(start,tab), value = input.slice(tab+1,end);
      start = end+1;
      if (groups.has(key)) groups.get(key).push(value);
      else groups.set(key,[value]);
    }
    let content = '\n';
    for (const [key,values] of groups) {
      // A term covering much of one catalog can share its ranking array with
      // other terms. Store just the gaps between consecutive matching IDs.
      if ((key[0]==='C' && values.length>rules.offset/3) ||
          (key[0]==='S' && values.length>(rules.total-rules.offset)/2)) {
        rules.dense.push(key);
        let previous = key[0]==='C' ? 0 : rules.offset;
        for (let i=0; i<values.length; i++) {
          const id = parseInt(values[i],10);
          values[i] = id-previous;
          previous = id;
        }
      }
      const line = key+'\t['+values.join(',')+']\n';
      // Common words such as "global" must not inflate unrelated searches.
      if (line.length > 350000 && !key.startsWith('*')) save('@'+key,'\n'+line);
      else content += line;
    }
    save(name,content);
  }
  fs.rmdirSync(tmp);
  for (const [type,count] of [['w',rules.words],['e',rules.exact]])
    for (let n=0;n<count;n++) if (!manifest[type+n]) save(type+n,'\n');
  fs.writeFileSync(path.join(output,'index.json'),JSON.stringify({rules,manifest}));
}
if (require.main===module) {
  const [output,core,data] = process.argv.slice(2);
  build(output,fs.readFileSync(core,'ascii'),data || path.join(__dirname,'datasets.js'),
    JSON.parse(fs.readFileSync(path.join(__dirname,'expansion.json'))));
}
module.exports = {settings,build};
