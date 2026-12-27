"""Generate the lean online client after recording the last immutable version."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent


def extract(source, name):
    marker = "const " + name + (" = " if name == "packed" else "=")
    if source.count(marker) != 1:
        raise ValueError("Expected exactly one declaration for " + name)
    start = source.index(marker) + len(marker)
    body, end = json.JSONDecoder().raw_decode(source, start)
    return body, source[:start] + "@@" + name + "@@" + source[end:]


def inline(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c")


def prepare_assets(runtime, client):
    data = {}
    data["cardIndex"], runtime = extract(runtime, "cardIndex")
    for name in ("packed", "extension", "testerGaps", "plans"):
        data[name], client = extract(client, name)
    client = client.replace("const plans=@@plans@@, examples=", "const plans=@@plans@@;const examples=", 1)
    data["examples"], client = extract(client, "examples")
    with TemporaryDirectory(dir=ROOT, prefix=".ci-build-start-") as tmp:
        output = Path(tmp)
        source = output / "inputs.json"
        source.write_text(json.dumps(data, ensure_ascii=False))
        subprocess.run(["node", str(ROOT/"build_first_search.cjs"), str(source), tmp],
                       check=True, cwd=ROOT)
        for file in sorted(output.glob("*.bin")):
            yield "records/start/" + file.name, file.read_bytes()
        prepared = json.loads((output/"prepared.json").read_bytes())
    for name in ("packed", "extension", "testerGaps"):
        client = client.replace("@@" + name + "@@", inline(prepared[name]), 1)
    client = client.replace("@@plans@@", "{}", 1).replace("@@examples@@", "{}", 1)
    runtime = runtime.replace("@@cardIndex@@", inline(prepared["cardIndex"]), 1)
    return runtime, client, prepared["paths"]


def substitute(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Initial search source changed: " + old[:60])
    return text.replace(old, new, 1)


def split_client(runtime, client):
    """Preserve the existing interface, ranker, routes and detail renderer."""
    runtime, client, paths = yield from prepare_assets(runtime.decode(), client.decode())
    runtime = substitute(runtime, "let datasetSkin = atob(cardIndex.datasetCodes);", "let datasetSkin;")
    runtime = substitute(runtime, "datasetSkin.charCodeAt(index)", "datasetSkin[index]")
    # Build the topic dictionary in one pass rather than scanning for each topic.
    runtime = substitute(runtime, "topicBuckets=new Map();", """topicBuckets=new Map();
    const groups=new Map();
    head.forEach(([id],i)=>{
      const key=cardIndex.api[id]?.[0];
      if(!groups.has(key))groups.set(key,[]);
      groups.get(key).push(i);
    });""")
    runtime = substitute(runtime,
        "head.forEach(([id],i)=>{if(cardIndex.api[id]?.[0]===key)group.push(i)});",
        "group.push(...(groups.get(key)||[]));")

    def replace(old, new):
        nonlocal client
        client = substitute(client, old, new)

    def remove(start, end, replacement=""):
        i = client.index(start)
        replace(client[i:client.index(end,i)], replacement)

    remove("async function extendCatalog(", "function datasetGroup(")
    remove("function additionalService(i)", "function extensionDetails(")
    remove("function addServiceCard(", "// Short aliases augment")
    replace("?additionalService(i):", "?firstSearch.service(i):")
    replace("async function unpack(key) {", """async function unpack(key) {
  if(!packed[key]&&!packed.files[key])await firstSearch.references();""")
    replace("datasetSkin.charCodeAt(i)", "datasetSkin[i]")
    replace("function apiNames() {", """function apiNames() {
  if(!firstSearch.hasEngine())return firstSearch.names;""")
    replace("  let visible=0;\n  for(let i=0;i<d.ids.length;i++){", """  let visible=0;
  const excluded=new Uint8Array(d.ids.length);
  for(const i of hiddenData)excluded[i]=1;
  for(let i=0;i<d.ids.length;i++){""")
    replace("if(!hiddenData.has(i))d.ids[visible++]=i;", "if(!excluded[i])d.ids[visible++]=i;")
    replace("unpack('ev'+Math.floor(id/64)).catch(()=>null)])",
            "unpack('ev'+Math.floor(id/64)).catch(()=>null),firstSearch.tester()])")
    replace("function showSuggestions(offerExamples = false) {\n  if (!ready) return;", """
function showSuggestions(offerExamples = false) {
  if (!ready) return;
  if (!firstSearch.hasEngine()) {
    if (ime || document.activeElement!==q) return closeList();
    if (!q.value.trim() && !hasFilters() && !scope.guides && scope.tab==='all' && !recentTopics().length) {
      if (!offerExamples) return closeList();
      resetChoices();
      const opts=[];
      for(const button of document.querySelectorAll('.examples [data-query]'))addSuggestion(button.dataset.query,null,opts);
      return renderSuggestions(opts,'','',[]);
    }
    const revision=suggestionRevision;
    firstSearch.complete().then(()=>{
      if(revision===suggestionRevision && document.activeElement===q)showSuggestions(offerExamples);
    }).catch(()=>{ /* Submitted queries can still use the compact index. */ });
    return;
  }""")
    replace("  } else if (current.tokens.length > 1) {",
            "  } else if (current.tokens.length > 1 && firstSearch.hasEngine()) {")
    replace("  if(!term && !options.browse) return reset(true);", """
  if(!term && !options.browse) return reset(true);
  const wait=term && !options.directMatch && firstSearch.ensure(term,strict);
  if(wait){
    const ticket=++routeVersion;
    closeList();
    const status=el('searchBoot');
    status.textContent='Searching the catalog…';
    status.hidden=false;
    return wait.then(()=>{
      if(ticket!==routeVersion)return;
      status.hidden=true;
      return search(raw,strict,options);
    },()=>{
      if(ticket===routeVersion)status.textContent='Search could not load. Please try again.';
    });
  }
  el('searchBoot').hidden=true;""")
    replace("function reset(focus = false, record = true) {",
            "function reset(focus = false, record = true) {\n  el('searchBoot').hidden=true;")
    # New navigations and edits supersede a slower in-flight search.
    replace("function changed() {\n  clear.hidden", """function changed() {
  if(ready && !el('searchBoot').hidden){
    ++routeVersion;
    el('searchBoot').hidden=true;
  }
  clear.hidden""")

    common = (ROOT/"dataset_shards.js").read_text().split("// Runs in a dedicated worker.", 1)[0]
    helpers = (ROOT/"api_candidates.js").read_text()
    launch = (ROOT/"first_search.js").read_text().replace("__CATALOG_FILES__", inline(paths))
    remove("if(hostedIndex)configureHostedPlans(", "    facets = makeFacets();",
           common + helpers + "\n" + launch + """
const readyPromise = firstSearch.load()
  .then(async (interactive) => {
    if (!interactive) return;
    if (globalThis.scheduler?.yield) await scheduler.yield();
""")
    replace("    else if (q.value) showSuggestions();",
            "    else if (q.value && document.activeElement===q) showSuggestions();")
    replace("    ready = true;", """    ready = true;
    performance.mark('ci-search-ready');""")
    replace("  if(v!==routeVersion || paint!==paintNumber) return;\n  if(!pending && document.activeElement!==q)",
            """  if(v!==routeVersion || paint!==paintNumber) return;
  if(!pending && !performance.getEntriesByName('ci-results-rendered').length){
    performance.mark('ci-results-rendered');
  }
  if(!pending && document.activeElement!==q)""")
    critical = {key:paths[key] for key in ("rows","labels","metadata")}
    return runtime.encode(), client.encode(), critical
