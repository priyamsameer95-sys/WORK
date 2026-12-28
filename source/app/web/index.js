// Both engines use the same Rust module. The larger dataset index lives in a worker.
const packed = JSON.parse(document.getElementById('packed').textContent);
document.getElementById('packed').remove();
function bytes(b) {
  const raw = atob(b),
    a = new Uint8Array(raw.length);
  for (let i = 0; i < a.length; i++) a[i] = raw.charCodeAt(i);
  return a;
}
function inflate(b) {
  return new Response(
    new Blob([bytes(b)]).stream().pipeThrough(new DecompressionStream('gzip')),
  ).arrayBuffer();
}
async function engine(binary, source, mode) {
  const [module, buffer] = await Promise.all([
    WebAssembly.instantiate(bytes(binary), {}),
    typeof source==='string'?inflate(source):source,
  ]);
  const w = module.instance.exports;
  function write(b) {
    const ptr = w.prepare(b.byteLength);
    new Uint8Array(w.memory.buffer, ptr, b.byteLength).set(b);
  }
  write(new Uint8Array(buffer));
  const count = w.load(mode);
  if (!count) throw new Error('Empty search index');
  const encoder = new TextEncoder();
  return (s, f = 0) => {
    write(encoder.encode(s));
    let n = w.search(f);
    return new Uint32Array(w.memory.buffer, w.ids(), n).slice();
  };
}
const cache = new Map();
async function unpack(key) {
  if (!cache.has(key)) {
    if (!packed[key] && !packed.files?.[key]) throw new Error('Missing local reference ' + key);
    if (cache.size >= 36) cache.delete(cache.keys().next().value);
    cache.set(
      key,
      (packed[key] ? inflate(packed[key]) : fetch(packed.files[key]).then(async response=>{
        if(!response.ok)throw Error('Unable to load this record.');
        return inflate(await response.text());
      })).then((b) => JSON.parse(new TextDecoder().decode(b))).catch(error=>{cache.delete(key);throw error}),
    );
  }
  return cache.get(key);
}
let worker,
  serial = 0,
  callbacks = new Map(),
  datasetsOK = true,
  ready = false,
  indexer,
  head,
  cat,
  byID;
const normalize = (s) =>
  String(s)
    .normalize('NFKD')
    .toLowerCase()
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^\p{L}\p{M}\p{N}]+/gu, ' ')
    .trim();
const requestCache = new Map();
const typedFormats = {
  csv:'CSV', tsv:'TSV', json:'JSON', jsonl:'JSONL', ndjson:'JSONL', geojson:'GeoJSON', xml:'XML',
  xls:'XLS', xlsx:'XLSX', pdf:'PDF', zip:'ZIP', parquet:'Parquet', gml:'GML', kml:'KML',
  kmz:'KMZ', shapefile:'Shapefile', geopackage:'GeoPackage',
};
function formatIntent(raw) {
  const text = raw.trim();
  // Use unambiguous file labels at the end of a topic. Quoted names,
  // filenames and standalone format names can still be searched as text.
  const suffix = /\s+(?:(?:in|as|format:?)\s+)?([a-z]+)$/i.exec(text);
  if (!suffix) return null;
  const label = suffix[1].toLowerCase();
  if (!Object.hasOwn(typedFormats,label)) return null;
  const term = text.slice(0, suffix.index).trim();
  if (!normalize(term) || /^(?:in|as|format)$/i.test(term)) return null;
  return { term, type: typedFormats[label] };
}
function prepare(raw) {
  let term = normalize(raw),
    noKey = false;
  const rules = [];
  const auth =
    /\b(?:(?:no|without|does not need|doesn t need|does not require|no need for|don t need|requires no)(?: an?| any| needing)?(?: api)? (?:keys?|auth(?:entication|orization)?|tokens?|signup|sign up|login|registration|credentials?)(?: needed| required)?|keyless|noauth|keys? not required)\b/g;
  term = term.replace(auth, () => {
    noKey = true;
    return ' ';
  });
  if (noKey) rules.push({ label: 'No key' });
  const base = term.trim().replace(/\s+/g, ' ');
  term = base
    .replace(/\bground water\b/g, 'groundwater')
    .replace(/\bwater tables?\b/g, 'groundwater level')
    .replace(/\bwater depth\b/g, 'groundwater depth')
    .replace(/\b(?:pin|zip|post) codes?\b/g, 'pincode')
    .replace(/\b(?:indian govt|government of india|govt of india)\b/g, 'india government')
    .replace(/पंजाब/g, 'punjab')
    .replace(/असम/g, 'assam')
    .replace(/बिहार/g, 'bihar')
    .replace(/राजस्थान/g, 'rajasthan')
    .replace(/दिल्ली/g, 'delhi')
    .replace(/भू जल/g, 'भूजल')
    .replace(/(^|\s)(?:जल स्तर|पानी का स्तर)/g, '$1भूजल स्तर')
    .replace(/\bair quality index\b/g, 'aqi')
    .replace(
      /\b(?:show me|i need|i want|search for|give me|i m looking for|a list of|looking for|to build|related to|do you have|is there|can you)\b/g,
      ' ',
    )
    .replace(/\b(?:learning|building) (?:a )?(?:website|app)\b/g, 'test')
    .replace(/\b(?:app|website|dashboard|project|lookup)\b/g, ' ')
    .replace(/\bunited kingdom\b/g, 'uk')
    .replace(/\bunited states\b/g, 'usa')
    .replace(/\bno auth\b/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  // A query made entirely of context words still carries meaning.
  if (!term && base) term = base;
  const corrected = term
    .replace(/\binda\b/g, 'india')
    .replace(/\b(?:watre|waterr|watr|waetr|wtaer)\b/g, 'water')
    .replace(/\b(?:wethaer|wheather|wether|weahter|wetaher|wather)\b/g, 'weather')
    .replace(/\brainfal\b/g, 'rainfall')
    .replace(/\b(?:qualty|quailty|qulity)\b/g, 'quality')
    .replace(/\b(?:groudwater|groundwatre)\b/g, 'groundwater')
    .replace(/\bpopulaton\b/g, 'population');
  const literal =
    /^(?:[\w]{1,9}(?:\.[\w]{1,12}){2,})$/.test(raw.trim()) && corrected === term;
  return {
    base,
    term,
    corrected,
    flags: (noKey ? 1 : 0) | (literal ? 4 : 0),
    rules,
    tokens: term.split(' ').filter(Boolean),
  };
}
function lookup(s, typing = false, strict = false) {
  const key = JSON.stringify([s, typing, strict]);
  if (requestCache.has(key)) return requestCache.get(key);
  const a = prepare(s),
    query = strict ? a.term : a.corrected,
    flags = a.flags | (typing ? 2 : 0) | (strict ? 4 : 0);
  let ids = normalize(s) ? indexer(query, flags) : new Uint32Array();
  const items = Array.from(ids.slice(0, 8), (i) => ({
    i,
    n: head[i][1],
    host: head[i][3] || head[i][2],
  }));
  const result = {
    ...a,
    query,
    flags,
    ids,
    items,
    correction:
      !strict && a.corrected !== a.term ? a.corrected + (a.rules.length ? ' no key' : '') : '',
  };
  if (requestCache.size > 65) requestCache.clear();
  requestCache.set(key, result);
  return result;
}
let background;
function failWorker() {
  datasetsOK = false;
  worker?.terminate();
  for (const resolve of callbacks.values()) resolve(null);
  callbacks.clear();
}
let corePackFetch;
function retryDatasetSources(){
  if(!datasetsOK){
    worker?.terminate();
    background = worker = corePackFetch = undefined;
    if(packed.files?.datasets)delete packed.datasets;
    datasetsOK=true;
  }
  if(packError){
    metadataWorker?.terminate();
    metadataWorker=pagesReady=undefined;
    packError=false;
  }
}
async function coreLookup(pair) {
  if (!packed.datasets && packed.files?.datasets){
    try {
      corePackFetch ||= fetch(packed.files.datasets).then(r=>{if(!r.ok)throw Error('Missing dataset index');return r.text()});
      packed.datasets=await corePackFetch;
    } catch { failWorker(); return null; }
  }
  if (!datasetsOK) return null;
  if (!background) {
    const script = datasetWorkerProgram(true);
    try {
      const url = URL.createObjectURL(new Blob([script], { type: 'text/javascript' }));
      worker = new Worker(url);
      URL.revokeObjectURL(url);
      worker.onerror = failWorker;
      worker.onmessage = (e) => {
        const { n, result, error } = e.data;
        if (error) return failWorker();
        callbacks.get(n)?.(result);
        callbacks.delete(n);
      };
      worker.postMessage({ binary: packed.engine, source: packed.datasets, delivery: cardIndex.delivery });
      background = true;
    } catch (e) {
      failWorker();
      return null;
    }
  }
  return new Promise((resolve) => {
    const n = ++serial;
    callbacks.set(n, resolve);
    try {
      worker.postMessage({ n, query: pair.query, flags: pair.flags });
    } catch {
      failWorker();
    }
  });
}
const srec = async (i) => typeof coreCounts!=='undefined'&&i>=coreCounts.apis?additionalService(i):(await unpack('s' + Math.floor(i / 32)))[i % 32];
async function drec(i) {
  if(typeof coreCounts!=='undefined'&&i>=coreCounts.datasets)return additionalDataset(i);
  const row = (await unpack('d' + Math.floor(i / 384)))[i % 384];
  if (!row) throw Error('Dataset unavailable');
  let [
    key,
    code,
    service,
    topic,
    publisher,
    asof,
    description,
    access,
    method,
    role,
    url,
    src,
    licence,
    credential,
  ] = row;
  const origin = cat[key];
  if (key === 'ogd') {
    if (url === null)
      url =
        'https://api.data.gov.in/resource/' +
        code +
        '?api-key={your_key}&format=json&offset=0&limit=10';
    if (src === null)
      src =
        'https://api.data.gov.in/lists?format=json&filters%5Bindex_name%5D=' + code + '&limit=1';
  }
  const linked = origin.related_service_ids.map((k) => byID.get(k)).filter(Number.isInteger);
  return {
    key,
    code,
    service,
    topic,
    publisher: publisher || origin.name,
    data: description,
    area: origin.area,
    asof,
    access,
    method,
    route_role: role,
    url,
    source_url: src,
    licence: licence || origin.licence,
    credential,
    docs_url: origin.docs,
    kind: 'Dataset',
    family: 'dataset',
    originName: origin.name,
    notes: origin.rule,
    linked,
    headers: origin.headers,
    review: url ? 'Catalog template' : 'Listing only',
    auth:
      key === 'ogd'
        ? 'Generate your own API key at data.gov.in. Keep it on your server. The metadata link is separate from the keyed request.'
        : origin.access,
    format: key === 'ogd' ? 'Check the record format at the provider' : origin.format || null,
    resources: origin.resources || [],
    datasetID: i,
    parameters: origin.bulk_query_key ? 'Query parameter · ' + origin.bulk_query_key : '',
    snapshot: origin.source_snapshot,
  };
}
