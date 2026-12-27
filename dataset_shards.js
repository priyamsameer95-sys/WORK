// Shared with the offline builder. Each static shard is addressed by its content
// digest. Neither the user's text nor a per-query hash goes to a search service.
function datasetBuckets(rules) {
  const encoder = new TextEncoder();
  function hash(text) {
    let value = 2166136261;
    for (let i=0; i<text.length; i++) value = Math.imul(value ^ text.charCodeAt(i), 16777619);
    return value >>> 0;
  }
  const slug = text => text.replace(/[^\p{L}\p{N}]/gu, '');
  const stem = word => word.endsWith('s') && !/(ss|us|is|ies|ics|news|nss)$/.test(word) &&
    (word.length > 3 || encoder.encode(word).length > 3) ? word.slice(0,-1) : word;
  // Keep words that are always searched together in the same file.
  const families = new Map();
  for (const list of [rules.synonyms, rules.related]) {
    for (const [key, values] of Object.entries(list)) {
      const group = new Set();
      for (const word of [key, ...values].map(stem)) {
        for (const member of families.get(word) || [word]) group.add(member);
      }
      for (const word of group) families.set(word, group);
    }
  }
  const root = new Map([...families].map(([word, group]) => [word, [...group].sort()[0]]));
  function bucket(key) {
    if (key[0] === '*') return key;
    if ('!=^'.includes(key[0])) return 'e' + (hash(slug(key.slice(1))) % rules.exact);
    const term = stem(key.slice(1));
    return 'w' + (hash(root.get(term) || term) % rules.words);
  }
  return {hash, slug, stem, bucket};
}

// Runs in a dedicated worker. C and S hold [position, ID tie-breaker] pairs.
// T holds [position, title word offsets] with a negative offset for the last
// word. Separating them allows phrase ranking even for stemmed matches.
function datasetReader(rules, manifest, load, datasetTerms) {
  const {bucket, slug, stem} = datasetBuckets(rules);
  const skipped = new Set(rules.skip);
  const dense = new Set(rules.dense);
  const cache = new Map();
  let retained = 0;
  async function read(name) {
    if (cache.has(name)) return cache.get(name).promise;
    const entry = {size:0};
    entry.promise = load(manifest[name]).then(text => {
      if (text[0] !== '\n' || !text.endsWith('\n')) throw Error('Incomplete search shard');
      entry.size = text.length;
      retained += entry.size;
      for (const [key, item] of cache) {
        if (retained <= 8000000 && cache.size <= 24) break;
        if (item.size) { cache.delete(key); retained -= item.size; }
      }
      return text;
    }).catch(error => { cache.delete(name); throw error; });
    cache.set(name,entry);
    return entry.promise;
  }
  async function postings(keys) {
    const rows = new Map();
    await Promise.all([...keys].map(async key => {
      const text = await read(manifest['@'+key] ? '@'+key : bucket(key));
      const marker = '\n'+key+'\t';
      const start = text.indexOf(marker);
      if (start < 0) return rows.set(key, []);
      const i = start + marker.length;
      rows.set(key, JSON.parse(text.slice(i, text.indexOf('\n',i))));
    }));
    return rows;
  }
  const variants = (term, table, literal) => literal || !Object.hasOwn(table,term) ?
    [term] : [...new Set([term, ...table[term]])];
  return async function find(query, flags) {
    const literal = flags & 4;
    const words = datasetTerms(query);
    const tokens = query.replaceAll('ground water','groundwater').replaceAll('water table','groundwater level')
      .split(/\s+/).filter(w => w && !skipped.has(w)).slice(0,20).map(stem);
    const core = [...new Set(tokens)].map(t => variants(t,rules.synonyms,literal).map(w => 'C'+w));
    const extra = words.map(t => variants(t,rules.related,literal).map(w => 'S'+w));
    const keys = new Set(['!'+slug(query), '='+query, '^'+query, ...core.flat(), ...extra.flat()]);
    for (const word of words) keys.add('T'+word);
    if (!core.length) keys.add('*c');
    if (!extra.length) keys.add('*s');
    for (const key of keys) {
      if (dense.has(key)) keys.add(key[0]==='C' ? '*c' : '*s');
    }
    const rows = await postings(keys);
    const codes = new Set(rows.get('='+query));
    const titles = new Set(rows.get('^'+query));
    const direct = rows.get('!'+slug(query));
    const ranks = new Uint32Array(rules.total);
    const seen = new Uint8Array(rules.total);
    const hits = [];
    function intersect(groups, all, start) {
      if (!groups.length) {
        const hashes = rows.get(all);
        for (let i=0; i<hashes.length; i++) {
          ranks[start+i] = hashes[i];
          hits.push(start+i);
        }
        return;
      }
      for (let i=0; i<groups.length; i++) {
        for (const key of groups[i]) {
          const list = rows.get(key);
          const hashes = dense.has(key) ? rows.get(all) : null;
          let previous = start;
          for (let j=0; j<list.length; j+=hashes?1:2) {
            const id = hashes ? (previous+=list[j]) : list[j];
            if (seen[id] !== i) continue;
            seen[id]++;
            if (i === groups.length-1) {
              ranks[id] = hashes ? hashes[id-start] : list[j+1];
              hits.push(id);
            }
          }
        }
      }
    }
    // The original core treats a slug match as a direct ID, last match wins.
    if (direct.length) {
      const id = direct.at(-2);
      ranks[id] = direct.at(-1);
      hits.push(id);
    } else intersect(core, '*c', 0);
    intersect(extra, '*s', rules.offset);

    const positions = words.map(word => {
      const index = new Map(), list = rows.get('T'+word);
      for (let i=0; i<list.length; i+=2) index.set(list[i], list[i+1]);
      return index;
    });
    function score(id) {
      if (query && codes.has(id)) return 64;
      if (query && titles.has(id)) return 63;
      const first = positions[0]?.get(id);
      if (first) {
        for (const start of Array.isArray(first) ? first : [first]) {
          let end = start, j = 1;
          for (; j<positions.length; j++) {
            const next = positions[j].get(id);
            const expected = Math.abs(start)+j;
            end = Array.isArray(next) ? next.find(p => Math.abs(p) === expected) : next;
            if (Math.abs(end) !== expected) break;
          }
          if (j === positions.length) return Math.abs(start) === 1 ? (end < 0 ? 62 : 61) : 60;
        }
      }
      let count = 0;
      for (const index of positions) if (index.has(id)) count++;
      return count;
    }
    const weights = new Uint8Array(rules.total);
    for (const id of hits) weights[id] = score(id);
    hits.sort((a,b) => weights[b]-weights[a] || ranks[b]-ranks[a] || a-b);
    return {ids:Uint32Array.from(hits), scores:Float64Array.from(hits,id => weights[id]*4294967296+ranks[id])};
  };
}

async function loadDatasetShard(digest) {
  if (!/^[a-f0-9]{64}$/.test(digest)) throw Error('Invalid shard reference');
  const response = await fetch('/records/lookup/'+digest+'.bin', {signal:AbortSignal.timeout(12000)});
  if (!response.ok) throw Error('Missing search shard');
  const bytes = await response.arrayBuffer();
  if (globalThis.crypto?.subtle) {
    const hash = await crypto.subtle.digest('SHA-256',bytes);
    const actual = Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2,'0')).join('');
    if (actual !== digest) throw Error('Search shard does not match this release');
  }
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Response(stream).text();
}

function serveDatasetSearch({rules,manifest}) {
  const find = datasetReader(rules,manifest,loadDatasetShard,datasetTerms);
  let warm;
  self.onmessage = async ({data}) => {
    const {n,query,flags} = data;
    try {
      if (data.raw) {
        const term = prepare(data.raw);
        if (term.corrected && !/^[a-f0-9]{24}$/.test(term.corrected) && !publicQuery(term.base)) {
          const result = find(term.corrected,term.flags);
          warm = {query:term.corrected, flags:term.flags, result};
          result.catch(() => { if (warm?.result === result) warm = null; });
        }
        return;
      }
      const reuse = warm && warm.query === query && warm.flags === flags;
      const task = reuse ? warm.result : find(query,flags);
      warm = null;
      const result = await task;
      self.postMessage({n,result}, [result.ids.buffer,result.scores.buffer]);
    } catch {
      if (n) self.postMessage({n,error:true});
    }
  };
}

if (typeof module !== 'undefined') module.exports = {datasetBuckets,datasetReader,loadDatasetShard};
