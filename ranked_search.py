"""Publish the compact search client without breaking immutable earlier clients."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
from time import monotonic

from first_search import inline, substitute
from build_cache import ranked_fingerprint, restore_ranked, save_ranked

ROOT = Path(__file__).resolve().parent


def ranked_client(previous, *, update_notice=True):
    source = previous
    def patch(old, new):
        nonlocal source
        source = substitute(source, old, new)

    patch("const firstSearch = (() => {", (ROOT/'ranked_search.js').read_text() +
          "\nconst firstSearch = (() => {")
    patch("const candidates = apiCandidates(paths.terms,read);",
          "const ranked=rankedCatalog(paths,read);\n  const candidates = apiCandidates(paths.terms,read);")
    patch("function complete() {", """function complete() {
    const more=ranked.expand();
    if(more)return more.then(complete);""")
    patch("    const first=route.has('view') ? null : ensure(raw,route.has('literal'));",
          """    const selected=await ranked.start(raw,route);
    if(selected){
      quick.set(key(selected.query,0),selected.candidates);
      selected.aliases.forEach((ids,name)=>names.set(name,ids));
    }
    const first=route.has('view') || selected ? null : ensure(raw,route.has('literal'));""")
    patch("read(paths.metadata), Promise.all(paths.rows.map(hash=>read(hash))),\n      read(paths.labels,'bytes'),",
          """read(paths.metadata), selected?.rows || Promise.all(paths.rows.map(hash=>read(hash))),
      selected?.encoded || read(paths.labels,'bytes'),""")
    patch("return {load,ensure,service,complete,references,tester,names,",
          "return {ranked,load,ensure,service,complete,references,tester,names,")
    # Don't expose a partial catalog to typing, unrelated routes or details.
    patch("  const wait=topic && !options.directMatch && firstSearch.ensure(topic,strict);",
          """  const wait=(!firstSearch.ranked.matches(topic,strict) && firstSearch.ranked.expand()) ||
    (topic && !options.directMatch && firstSearch.ensure(topic,strict));""")
    patch("    const [item, evidence] = kind === 's'",
          """    if(kind==='s' || id<coreCounts.datasets)await firstSearch.ranked.expand();
    if (v !== routeVersion) return;
    const [item, evidence] = kind === 's'""")
    patch("  const fast=await hostedDatasets.lookup(pair);",
          """  const ranked=await firstSearch.ranked.lookup(pair);
  if(ranked)return {ids:mergeDatasetHits(ranked,null,pair),unavailable};
  const fast=await hostedDatasets.lookup(pair);""")
    patch("    const score=useLeft?left.scores[i]:right.scores[j];",
          """    const score=useLeft?(left.scores ? left.scores[i] :
      (i<left.exact ? 63*4294967296 : 0)):right.scores[j];""")
    patch("  const row = (await unpack('d' + Math.floor(i / 384)))[i % 384];",
          """  const row = firstSearch.ranked.record(i) || (await unpack('d' + Math.floor(i / 384)))[i % 384];""")
    patch("  const row=await smallDatasetRow(id).catch(()=>null);",
          "  const row=firstSearch.ranked.record(id)||await smallDatasetRow(id).catch(()=>null);")
    # Older tabs may still request the previous asset by content hash.
    if not update_notice:
        return source
    patch("Recent suggestions use a short list of recognized topics stored on this device.",
          "We use Google Analytics for public page views, actions and time in focus. "
          "Search text and request inputs are excluded. "
          '<a href="/contribute/notice#storage">Privacy and cookies</a></p><p>'
          "Recent suggestions use a short list of recognized topics stored on this device.")
    return source


def publish_ranked(site, assets=None, cache=None):
    if assets is None:
        start = monotonic()
        fingerprint = None
        if cache is not None:
            try:
                fingerprint = ranked_fingerprint(site)
                assets = restore_ranked(site, cache, fingerprint)
            except (OSError, ValueError, subprocess.CalledProcessError) as exc:
                print('Ranked-search cache unavailable:', exc, flush=True)
        if assets is None:
            result = subprocess.run(['node', '--max-old-space-size=2304', str(ROOT/'build_ranked.cjs'), str(site.resolve())],
                                    cwd=ROOT, stdout=subprocess.PIPE, check=True)
            assets = json.loads(result.stdout)
            if cache is not None and fingerprint:
                try:
                    save_ranked(site, cache, fingerprint, assets)
                except (OSError, ValueError) as exc:
                    print('Ranked-search cache could not be saved:', exc, flush=True)
            print(f'Built ranked-search snapshots in {monotonic()-start:.2f}s', flush=True)
        else:
            print(f'Reused validated ranked-search snapshots in {monotonic()-start:.2f}s', flush=True)
    doc = (site/'index.html').read_text()
    match = re.search(r'data-search="/(records/ui/search-[0-9a-f]+\.js)"', doc)
    old = match[1]
    previous = (site/old).read_text()
    legacy = ranked_client(previous, update_notice=False).encode()
    (site/'records/ui'/('search-' + hashlib.sha256(legacy).hexdigest()[:20] + '.js')).write_bytes(legacy)
    js = ranked_client(previous).encode()
    name = 'records/ui/search-' + hashlib.sha256(js).hexdigest()[:20] + '.js'
    (site/name).write_bytes(js)
    entry = re.search(r'const assets = (\{.+\});',doc)
    config = json.loads(entry[1])
    config['scripts'] = ['/'+name if url=='/'+old else url for url in config['scripts']]
    doc = substitute(doc,entry[0],"const assets = "+inline({**config,**assets})+";")
    doc = substitute(doc, 'data-search="/'+old+'"', 'data-search="/'+name+'"')
    # Ship the same compressed styles in the first response so layout no longer
    # waits for another connection round trip. Keep the old CSS URL available.
    style = re.search(r'<link rel="stylesheet" href="/(records/ui/preview-[a-f0-9]+\.css)">',doc)
    css = (site/style[1]).read_text()
    if '</style' in css.lower():
        raise ValueError("Unexpected closing tag in stylesheet")
    doc = substitute(doc,style[0],'<style>'+css+'</style>')
    (site/'index.html').write_text(doc)
