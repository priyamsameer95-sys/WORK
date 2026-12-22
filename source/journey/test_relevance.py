"""Offline regression checks exercising the shipped query and worker programs."""
import subprocess
import unittest

from card_parts import dest, here, packed_source


def section(text, start, stop):
    i = text.index(start)
    return text[i:text.index(stop, i)] + "\n"


class RelevanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        page = (dest / 'index.html').read_text()
        controller = (dest / 'preview.js').read_text()
        cls.program = (
            'const packed=' + packed_source().decode() + ';\n'
            + section(controller, 'const physName', 'let view,')
            + section(controller, 'const cardIndex=', '// This inspection view')
            + section(page, 'const stats=', '\n')
            + section(page, 'function bytes(', 'let background;')
            + section(page, 'const pilotGuides=', 'const modes =')
            + """
(async()=>{
  const assert=require('node:assert/strict');
  const fn=await engine(packed.engine,packed.services,0);
  head=await unpack('head');
  await extendCatalog(fn);
  byID=new Map(head.map(([id],i)=>[id,i]));
  const first=q=>head[lookup(q).ids[0]]?.[0];
"""
        )

    def run_checks(self, body):
        result = subprocess.run(
            ['node','-'], cwd=here, timeout=60, text=True, capture_output=True,
            input=self.program + body + '\n})().catch(e=>{console.error(e);process.exit(1)})\n')
        self.assertEqual(result.returncode, 0, result.stderr[-1400:])

    def test_cross_catalog_and_reviewed_intents(self):
        self.run_checks("""
  for(const [term,id] of Object.entries({
    'weather':'community-0', 'weather no key':'community-0',
    'groundwatre':'water-001', 'पानी':'water-001', 'satellite':'sat-ornl',
    'food prices':'in-reclaim-cpi', 'Retail food prices across India':'in-reclaim-cpi',
    'github profile card':'community-1963', 'show my GitHub activity':'community-1963',
    'github profle card':'community-1963', 'GitHub language breakdown':'community-1963',
    'compare crop prices in Maharashtra':'api-0034',
    'air quality Maharashtra':'in-public-india-air-quality',
    'air pollution readings':'api-0057', 'air quality in India':'community-4',
  })){
    assert.equal(first(term),id,term);
    assert.ok(searchReason(id,term),term);
  }
  for(const [id,g] of Object.entries(pilotGuides))if(g.kind==='api'){
    assert.equal(first(g.stableId),id,g.stableId);
    assert.equal(first(g.title),id,g.title);
  }
  assert.equal(searchReason('d:999','land use',{id:'demo:x',title:'Land use in India'}),'Phrase in title');
  assert.equal(searchReason('d:999','land use',{id:'demo:x',title:'India'}),'Catalog metadata match');
  const gh='community-1963';
  assert.equal(apiEvidence(byID.get(gh)).retired,true);
  assert.equal(matchedTask(gh,'github language breakdown').key,'languages');
  assert.equal(matchedTask(gh,'feature this public repository on a team page').key,'pin');
  assert.equal(matchedTask(gh,'private commits in JSON'),null);
  assert.equal(matchedTask('api-0034','compare crop prices in Berlin'),null);
  assert.ok(!lookup('github profile card',false,true).ids.includes(byID.get(gh)));
  assert.equal(lookup('INDA').correction,'india');
  assert.ok(lookup('wate',true).items.length>0);
  const unrestricted=lookup('food prices').ids;
  const reversed=unrestricted.slice().reverse();
  assert.deepEqual(rankAPIHits(reversed,'food prices',0),unrestricted);
  assert.equal(new Set(unrestricted).size,unrestricted.length);
  assert.ok(unrestricted.some(i=>i>=coreCounts.apis)&&unrestricted.some(i=>i<coreCounts.apis));
  assert.ok(!lookup('crop prices no key').ids.includes(byID.get('api-0034')));
  assert.ok(!lookup('api-0034 no key').ids.includes(byID.get('api-0034')));
  for(const q of ['No API key','weather no key','air quality no key','food prices no key']){
    for(const i of lookup(q).ids){
      assert.ok(!hiddenAPIs.has(i));
      assert.match(cardIndex.api[head[i][0]][6],/^(No API key required|No key, header required)$/);
    }
  }
""")

    def test_both_dataset_workers_and_batch_permutation(self):
        self.run_checks("""
  const gzip=rows=>require('node:zlib').gzipSync(rows).toString('base64');
  function worker(core){
    let posted;
    const receive=Function('postMessage','let onmessage;'+datasetWorkerProgram(core)+';return onmessage;')(m=>posted=m);
    return async data=>{
      posted=null;
      await receive({data});
      if(posted)assert.equal(posted.error,undefined);
      return posted?.result;
    };
  }
  async function run(first,more){
    const core=worker(true),extra=worker(false);
    const tsv=first.map(r=>['0','1',r[0],r[1],'water','topic'].join('\\t')).join('\\n');
    const page=gzip(JSON.stringify(more.map(r=>[...r,'2025','publisher'])));
    const hash=require('node:crypto').createHash('sha256').update(page).digest('hex');
    await core({binary:packed.engine,source:gzip(tsv)});
    await extra({pages:[page],manifest:{offset:first.length,groups:[[first.length+more.length,'demo','global']],checksums:[hash],count:more.length}});
    const pair={query:'water',flags:0,n:1};
    const out=mergeDatasetHits(await core(pair),await extra(pair),pair);
    return Array.from(out,i=>first.concat(more)[i][0]);
  }
  const weak=['w','coastal water'],strong=['s','water'],a=['a','water levels'],b=['b','water levels'];
  const result=await run([weak,a],[strong,b]);
  assert.deepEqual(result,await run([strong,b],[weak,a]));
  assert.equal(result[0],'s');
  assert.equal(result[3],'w');
  for(const [term,id] of [['INSAT cloud mask',210040],['NDVI Patna',210024]]){
    const ids=mergeDatasetHits({ids:[14,id],scores:[1234,1]},null,lookup(term));
    assert.equal(ids[0],id);
    assert.equal(ids.filter(i=>i===id).length,1);
    assert.equal(mergeDatasetHits(null,null,lookup(term+' no key')).length,0);
    const guide=pilotGuides['d:'+id];
    assert.equal(mergeDatasetHits(null,null,lookup(guide.stableId))[0],id);
    assert.equal(mergeDatasetHits(null,null,lookup(guide.title))[0],id);
  }
""")

    def test_topic_case_archive_and_context_words(self):
        self.run_checks("""
  for (const term of ['water','art','hr','weather','inda']){
    assert.deepEqual(lookup(term).ids,lookup(term.toUpperCase()).ids,term);
    assert.equal(lookup(term).flags,lookup(term.toUpperCase()).flags);
  }
  for (const term of ['app','website','project','dashboard','lookup']){
    assert.equal(prepare(term).term,term);
    assert.ok(lookup(term).ids.length < head.length / 2,term);
  }
  const art=lookup('art').ids;
  const top=Array.from(art.slice(0,3),i=>head[i][1]);
  assert.match(top.join(' '),/Art Institute of Chicago/);
  assert.match(top.join(' '),/Harvard Art Museums/);
  assert.ok(!top.some(x=>/repository metadata/i.test(x)));
  const archive='world-v3-9d7e8e610e4166';
  assert.equal(first(archive),archive);
  assert.ok(lookup('DAIS').ids.includes(byID.get(archive)));
  assert.ok(art.includes(byID.get(archive)));
""")
