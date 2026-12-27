"""Build the online search worker alongside the frozen offline and previous clients."""
import base64
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
PAGE_SIZE = 512


def worker_source(client, index):
    # Use the same input handling as the UI, including typo correction and
    # exemptions for official IDs. No browser query needs to be logged or stored.
    def section(start, stop):
        begin = client.index(start)
        return client[begin:client.index(stop, begin)]
    return "\n".join([
        '"use strict";',
        section("const normalize = (s)", "function lookup(s,"),
        section("function datasetTerms(query)", "function datasetKeyless("),
        section("function publicQuery(raw)", "function publicHits("),
        (ROOT / "dataset_shards.js").read_text(),
        "serveDatasetSearch(" + index + ");"
    ]).encode()


def build_index(core, datasets, client):
    with TemporaryDirectory(prefix=".ci-build-lookup-", dir=ROOT) as tmp:
        source = Path(tmp) / "core.txt"
        source.write_bytes(core)
        output = Path(tmp) / "blocks"
        subprocess.run(["node", "--max-old-space-size=3072", str(ROOT / "build_dataset_shards.cjs"),
                        str(output), str(source), str(datasets)], cwd=ROOT, check=True)
        index = (output / "index.json").read_text()
        for digest in sorted(set(json.loads(index)["manifest"].values())):
            raw = (output / (digest + ".bin")).read_bytes()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError("Search block failed verification")
            yield "records/lookup/" + digest + ".bin", raw
        return worker_source(client, index)


def detail_blocks(datasets, expected):
    """Preserve order and the original pages for open tabs and recovery."""
    checksums = []
    pending = []
    count = 0
    def encode(rows):
        block = json.dumps(rows, separators=(",", ":"), ensure_ascii=False).encode()
        content = base64.b64encode(gzip.compress(block, compresslevel=4, mtime=0))
        checksum = hashlib.sha256(content).hexdigest()
        checksums.append(checksum)
        return "records/" + checksum + ".txt", content

    with datasets.open("rb") as stream:
        for line in stream:
            if not line.startswith(b'"'):
                continue
            page = json.loads(gzip.decompress(base64.b64decode(line.strip()[1:-2], validate=True)))
            count += len(page)
            pending.extend(page)
            while len(pending) >= PAGE_SIZE:
                yield encode(pending[:PAGE_SIZE])
                del pending[:PAGE_SIZE]
    if count != expected:
        raise ValueError("Supplemental detail count differs from the manifest")
    if pending:
        yield encode(pending)
    return checksums


def hosted_client(client, checksums):
    """Patch only the hosted version. Reject drift in the pinned source."""
    def replace(before, after):
        nonlocal client
        if client.count(before) != 1:
            raise ValueError("Unexpected search client fragment: " + before[:60])
        client = client.replace(before, after)

    # Smaller detail blocks can fail independently. Retry against the original
    # page, which may already be in memory if the search fallback was used.
    replace("async function additionalDataset(id){", """
const detailBlocks = """ + json.dumps(checksums, separators=(",", ":")) + """;
async function additionalDataset(id){
  const row=await smallDatasetRow(id).catch(()=>null);
  return originalDataset(id,row);
}
async function smallDatasetRow(id){
  const n=id-coreCounts.datasets, size=""" + str(PAGE_SIZE) + """;
  const hash=detailBlocks[Math.floor(n/size)], key='detail:'+hash;
  if(!cache.has(key)){
    if(cache.size>=36)cache.delete(cache.keys().next().value);
    const page=fetch('/records/'+hash+'.txt').then(async response=>{
      if(!response.ok)throw Error('Missing dataset detail');
      return readPage(await response.text(),hash);
    }).catch(error=>{
      if(cache.get(key)===page)cache.delete(key);
      throw error;
    });
    cache.set(key,page);
  }
  return (await cache.get(key))[n%size];
}
async function originalDataset(id,small){""")
    replace("if(!cache.has(cacheKey)) {", "if(!small&&!cache.has(cacheKey)) {")
    replace("const row=(await cache.get(cacheKey))[n%extension.size];",
            "const row=small||(await cache.get(cacheKey))[n%extension.size];")

    marker = "  const settled=await Promise.allSettled([coreLookup(pair),searchMetadata(pair)]);"
    replace(marker, """
  const fast=await hostedDatasets.lookup(pair);
  if(fast){
    if(pair.flags&1){
      let n=0;
      const ids=new Uint32Array(fast.ids.length),scores=new Float64Array(ids.length);
      for(let i=0;i<ids.length;i++)if(datasetAccessMatches(fast.ids[i],pair.flags)){
        ids[n]=fast.ids[i]; scores[n++]=fast.scores[i];
      }
      return {ids:mergeDatasetHits({ids:ids.subarray(0,n),scores:scores.subarray(0,n)},null,pair),unavailable};
    }
    return {ids:mergeDatasetHits(fast,null,pair),unavailable};
  }
""" + marker)
    replace("const ids=await datasetLookup(lookup(typed));",
            "const {ids}=await datasetLookup(lookup(typed));")

    # Avoid creating a million boxed numbers and then allocating another copy.
    replace("ids:Uint32Array.from({length:n},(_,i)=>i)", "ids:new Uint32Array(n)")
    replace("const row=cardIndex.api[id];\n    s.topic[i]", "s.ids[i]=i;\n    const row=cardIndex.api[id];\n    s.topic[i]")
    replace("for(let i=0;i<d.ids.length;i++) d.topic[i]=datasetSkin.charCodeAt(i)>>2;",
            """let visible=0;
  for(let i=0;i<d.ids.length;i++){
    d.topic[i]=datasetSkin.charCodeAt(i)>>2;
    if(!hiddenData.has(i))d.ids[visible++]=i;
  }
  d.ids=d.ids.subarray(0,visible);""")
    replace("facets.d.ids=facets.d.ids.filter(i=>!hiddenData.has(i));", "")

    # Normalize the public reference text once, not on every keypress.
    replace("function publicHits(r,term){\n  const text=normalize(",
            """const publicText=new WeakMap();
function publicHits(r,term){
  let text=publicText.get(r);
  if(!text)text=normalize(""")
    replace("  const words=term.split(' ').filter(t=>!['the','for','in','api','apis','of','and','data'].includes(t));",
            "  publicText.set(r,text);\n  const words=term.split(' ').filter(t=>!['the','for','in','api','apis','of','and','data'].includes(t));")
    return client.encode()
