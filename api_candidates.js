// Exact matches and ordinary words use small posting lists. The browser's
// original WASM engines still handle prefix, missing-word and spelling searches.
// The final order is always computed by rankAPIHits, including reviewed tasks.
function apiCandidates({blocks,open,rules}, read) {
  const {slug,stem,bucket} = (typeof datasetBuckets === 'function'
    ? datasetBuckets : require('./dataset_shards.js').datasetBuckets)(rules);
  const skip = new Set(rules.skip), noKey = atob(open);
  const lists = new Map();
  async function get(key) {
    const part = blocks[bucket(key)];
    if (!part) return [];
    if (!lists.has(part)) {
      if (lists.size >= 20) lists.delete(lists.keys().next().value);
      const work = read(part).catch(error => { lists.delete(part); throw error; });
      lists.set(part,work);
    }
    return (await lists.get(part))[key] || [];
  }
  const find = async (query,flags) => {
    if (!query || flags&2) return null;
    const phrase = query.replaceAll('ground water','groundwater').replaceAll('water table','groundwater level');
    const words = [...new Set(phrase.split(/\s+/).filter(t=>t&&!skip.has(t)).slice(0,20).map(stem))];
    if (!words.length) return null;
    const choices = words.map(token=>{
      const synonyms = !(flags&4) && Object.hasOwn(rules.synonyms,token) ? rules.synonyms[token] : [];
      return [...new Set([token,...synonyms])];
    });
    const [direct,titles,groups] = await Promise.all([
      get('!'+slug(query)), get('^'+slug(query)),
      Promise.all(choices.map(group=>Promise.all(group.map(term=>get('W'+term)))))
    ]);
    const allowed = id => !(flags&1) || noKey.charCodeAt(id) === 1;
    const ids = [];
    for (const second of [false,true]) {
      const member = id => (id>=rules.offset) === second;
      const exact = direct.filter(member).at(-1);
      if (exact !== undefined && allowed(exact)) {
        ids.push(exact);
        continue;
      }
      let current;
      for (const group of groups) {
        // An absent word may trigger language-specific prefix/typo expansion.
        // Delegate to the original engine rather than approximate that behavior.
        if (!(flags&4) && !group[0].some(member)) return null;
        const matches = new Set();
        for (const list of group) {
          for (const id of list) if (member(id) && allowed(id) && (!current || current.has(id))) matches.add(id);
        }
        current = matches;
      }
      for (const id of titles) if (member(id) && allowed(id)) current.add(id);
      for (const id of current) ids.push(id);
    }
    return Uint32Array.from(ids);
  };
  find.names = term => get('='+term);
  return find;
}
if (typeof module !== 'undefined') module.exports = {apiCandidates};
