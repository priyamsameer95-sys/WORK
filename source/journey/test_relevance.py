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
            + section(page, 'const modes =', 'let matches,')
            + 'const cardLive=false;\n'
            + """
(async()=>{
  const assert=require('node:assert/strict');
  const fn=await engine(packed.engine,packed.services,0);
  head=await unpack('head');
  await extendCatalog(fn);
  byID=new Map(head.map(([id],i)=>[id,i]));
  facets=makeFacets();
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
    'air pollution readings':'api-0057', 'air quality in India':'api-0057',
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
    await core({binary:packed.engine,source:gzip(tsv),delivery:[]});
    await extra({pages:[page],manifest:{offset:first.length,groups:[[first.length+more.length,'demo','global']],checksums:[hash],count:more.length,delivery:[]}});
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
    // The vegetation dataset has a documented keyless data route. INSAT only
    // allows a keyless index query and may still require approval for files.
    assert.deepEqual([...mergeDatasetHits(null,null,lookup(term+' no key'))],id===210024?[id]:[]);
    const guide=pilotGuides['d:'+id];
    assert.equal(mergeDatasetHits(null,null,lookup(guide.stableId))[0],id);
    assert.equal(mergeDatasetHits(null,null,lookup(guide.title))[0],id);
  }
""")

    def test_keyless_dataset_access_is_shared_across_both_lanes(self):
        self.run_checks("""
  const gzip=rows=>require('node:zlib').gzipSync(rows).toString('base64');
  const base=['0\\t0\\topen core\\tweather\\twater\\t\\t',
              '0\\t1\\tindex core\\tweather\\twater\\t\\t',
              '0\\t1\\tunknown core\\tweather\\twater\\t\\t'].join('\\n');
  const offset=3, more=['open extra','no key extra','index extra','key extra','unknown extra'];
  const page=gzip(JSON.stringify(more.map(id=>[id,'weather','2025','publisher'])));
  const hash=require('node:crypto').createHash('sha256').update(page).digest('hex');
  const delivery=[[1,'Open access'],[2,'Keyless index'],[3,'Check access'],[4,'Open access'],
    [5,'No API key required'],[6,'Keyless index'],[7,'API key for records'],[8,'Check access']];
  const core=await coreDatasetIndex(packed.engine,gzip(base),delivery);
  const extra=await metadataIndex([page],{offset,groups:[[8,'demo','Global']],
    checksums:[hash],count:more.length,delivery});
  assert.equal(core('weather',0).ids.length,3);
  assert.equal(extra('weather',0).ids.length,5);
  assert.deepEqual([...core('weather',1).ids],[0]);
  assert.deepEqual([...extra('weather',1).ids].sort(),[3,4]);
  assert.equal(datasetKeyless(supplementalDatasetAccess('hub',null)),false);
  assert.equal(datasetKeyless(supplementalDatasetAccess('public',{access:'Open access'})),true);
""")

    def test_published_dataset_id_and_partial_lane_reporting(self):
        self.run_checks("""
  const id='6609437bb958c37011684ca8', calls=[];
  globalThis.hostedIndex=true;
  let status=200, recordId=id;
  globalThis.fetch=async(path,options)=>{
    calls.push(path);
    assert.equal(options.headers.Accept,'application/json');
    return {status,ok:status===200,json:async()=>({id:recordId,kind:'dataset',position:0})};
  };
  globalThis.coreLookup=async()=>{
    calls.push('core');
    return {ids:Uint32Array.of(0),scores:Float64Array.of(0)};
  };
  searchMetadata=async()=>{calls.push('supplemental');return null};
  const pair={query:id,base:id,flags:0};
  const result=await datasetLookup(pair);
  assert.deepEqual(result,{ids:Uint32Array.of(0),unavailable:[],exact:0});
  assert.deepEqual(calls,['/api/v2/records/dataset/'+id]);
  assert.equal((await datasetLookup({...pair,flags:1})).ids.length,0);
  status=404;calls.length=0;
  const fallback=await datasetLookup(pair);
  assert.deepEqual([...fallback.ids],[0]);
  assert.deepEqual(fallback.unavailable,['Supplemental dataset index']);
  assert.deepEqual(calls,['/api/v2/records/dataset/'+id,'core','supplemental']);
  status=200;recordId='wrong-id';
  globalThis.coreLookup=async()=>{throw Error('original index unavailable')};
  assert.deepEqual((await datasetLookup(pair)).unavailable,
    ['Published dataset IDs','Original dataset index','Supplemental dataset index']);
""")

    def test_direct_supplemental_shard_read_retries_and_shares_work(self):
        self.run_checks("""
  const source=require('node:fs').readFileSync('../../datasets.js','utf8').split('\\n')[1];
  const chunk=JSON.parse(source.slice(0,-1)), checksum=extension.checksums[0];
  assert.equal(require('node:crypto').createHash('sha256').update(chunk).digest('hex'),checksum);
  packed.files={extendedDatasetPrefix:'/records/'};
  let calls=0;
  globalThis.fetch=async path=>{
    assert.equal(path,'/records/'+checksum+'.txt');
    return {ok:++calls>1,text:async()=>chunk};
  };
  const id=coreCounts.datasets;
  await assert.rejects(additionalDataset(id),/Unable to load this dataset shard/);
  const records=await Promise.all([additionalDataset(id),additionalDataset(id+1)]);
  assert.equal(calls,2);
  assert.deepEqual(records.map(record=>record.datasetID),[id,id+1]);
  assert.notEqual(records[0].code,records[1].code);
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
