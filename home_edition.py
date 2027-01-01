"""Build the hosted search edition from the release's generated catalogue.

The source fragments in home_edition/ are the public Common Indices UI recovered
from the deployed homepage and its two unminified clients. Replace only named UI
sections of the prior client. The publisher still owns all embedded records,
indices, search shards, source corrections, analytics and content-addressed URLs.
"""
import hashlib
import json
from pathlib import Path
import re

from first_search import inline, substitute
from platform_edition import ASSETS, HEADER

ROOT = Path(__file__).resolve().parent
EDITION = ROOT / "home_edition"


def _read(name):
    return (EDITION / name).read_text(encoding="utf-8")


def instant_source(html):
    """Use the matching early renderer for Atlas and local bootstrap fixtures."""
    if '<body class="start ci-app">' in html:
        return _read("instant_boot.js")
    return (ROOT / "instant_boot.js").read_text(encoding="utf-8")


def _section(text, start, stop, replacement):
    """Refuse ambiguous or moved boundaries instead of dropping adjacent data."""
    if text.count(start) != 1 or (stop and text.count(stop) != 1):
        raise ValueError(f"Unrecognized homepage section: {start} ... {stop}")
    first = text.index(start)
    last = text.index(stop, first + len(start)) if stop else len(text)
    return text[:first] + replacement + text[last:]


def _client(text, sections):
    for names, start, stop in sections:
        block = "\n".join(_read(name + ".js") for name in names.split())
        # Keep the blank line separating top-level modules, if present.
        if text[:text.index(stop) if stop else None].endswith("\n\n"):
            block += "\n"
        text = _section(text, start, stop, block)
    return text


def search_client(text):
    text = _client(text, [
        ("suggestions", "function showSuggestions(", "function quickPriority("),
        ("suggestion_keys", "function changed() {", "quickDock.addEventListener('click',"),
        ("query", "function readScope(", "function refine(patch,"),
        ("views", "function switchTab(", "function moveIndicator("),
        ("filters", "function filterMarkup(", "function amount("),
        ("result_list", "function groupMarkup(", "// Interleave countries"),
        ("empty", "function emptyResults(", "function datasetCount("),
        ("results", "async function paintResults(", "function filterPlaces("),
        ("controls", "// Results receive focus", "const productTitle ="),
        ("intake", "function showIntake(", "// Only submitted searches"),
        ("atlas", "const atlasSearch=(", "const readyPromise = firstSearch.load()"),
        ("menu", "function coveragePanel()", None),
    ])
    text = _section(text, "function placeholder() {", "\nplaceholder();",
                    "function placeholder() {\n  q.placeholder = 'Search APIs and datasets';\n}")
    text = substitute(text, "(guides.length<=2?' open':'')", "''")
    text = substitute(text, "const freshScope = () => ({tab:'all',guides:false,",
                      "const freshScope = () => ({tab:'all',guides:false,tier:'',period:'',license:'',auth:'',health:'',")
    text = substitute(text, "  lookupCache = matches = null;", """  const all=document.querySelector('[name=searchScope][value=all]');
  if(all)all.checked=true;
  lookupCache = matches = null;""")
    text = substitute(text, "alt + out('https://github.com/priyamsameer95-sys/WORK/issues/new?title=Request%20a%20dataset', 'Request a dataset on GitHub') +", "alt +")
    return substitute(text, "path.startsWith('/record/')?'record':'directory';",
                      "path.startsWith('/record/')?'record':'source page';")


def preview_client(text):
    text = _client(text, [
        ("endpoint", "function ledgerEndpoint(", "function ledgerAccess("),
        ("cards", "function cardMarkup(", "function resultCard("),
        ("detail evidence", "function mountDetailFlow(", "// Profiles enrich"),
        ("chart", "function flowPreview(", "function flowRate("),
    ])
    text = substitute(text, "    if(r.variants)Object.assign(old,view.displayValues);",
                      """    if(r.variants)Object.assign(old,view.displayValues);
    if(provider==='water-001'&&old.q==='Rajasthan'){
      old.q=e.target.value;
      view.taskDefaults={...old};
    }""")
    model = "return {id,index,type:'d',topic,variant,title,rawTitle:r.service"
    if text.count(model) != 2:
        raise ValueError("Expected local and extended dataset card models")
    text = text.replace(model, model.replace("title,", "title,listing:r,"))
    text = substitute(text, "{...task.params,forecast_hours:'24'}:task.params||{};",
                      """{...task.params,forecast_hours:'24'}:
        g.stableId==='water-001'&&task.key==='well'&&preset===1?{...task.params,q:'Rajasthan'}:task.params||{};""")
    text = substitute(text, "const source=href(guide?.source)||href(r.docs_url)||href(r.source_url);",
                      "const source=model.evidence?catalogSource(model.evidence.source_url):href(guide?.source)||href(r.docs_url)||href(r.source_url);")
    return substitute(text, "  const profile=detailProfile(r);", """  const hit=lookupCache?.atlas?.rows?.get(model.type+index)?.row;
  model.evidence=hit||localEvidence(model,guide,r);
  if(hit?.displayTitle)model.title=hit.displayTitle;
  const profile=detailProfile(r);""")


def _styles(doc):
    analytics = '<script defer src="/ci-analytics.js"></script>'
    tags = ASSETS + '<link rel="stylesheet" href="/record-edition.css"><link rel="stylesheet" href="/home-footer-v2.css">'
    return substitute(doc, analytics, tags + analytics)


def _shell(doc):
    doc = _styles(doc)
    header = substitute(HEADER, 'class="ci-platform-brand"', 'class="ci-platform-brand" data-act="home"')
    doc = _section(doc, '<body class="start">', '<noscript>',
                   '<body class="start ci-app">\n' + header + "\n")
    doc = substitute(doc, "  <p>Search public APIs and datasets</p>\n", "")
    doc = substitute(doc, 'placeholder="What data do you need today?"', 'placeholder="Search APIs and datasets"')
    doc = substitute(doc, '<kbd class="field-key" aria-hidden="true">/</kbd>\n', "")
    doc = substitute(doc, 'aria-label="Search"><span>Search</span>', 'aria-label="Search">')
    doc = _section(doc, '<div class="home-discovery">', '<nav class="result-tools"',
                   '<div class="home-discovery" id="homeIntro" hidden><div class="examples"></div></div>\n\n')
    doc = substitute(doc, 'aria-label="Page tools"><a href="/contribute">Contribute</a>', 'aria-label="Page tools">')
    doc = _section(doc, '<footer class="home-footer">', '<dialog id="homePanel"', _read("footer.html"))
    doc = _section(doc, "    if (!early && !route.has('view')", "  }\n  return {start,read,snapshot,", "")
    return _section(doc, "// Keep plain visits light.", "// Bridge the existing interactive search",
                    _read("startup.js") + "\n")


def publish_home_edition(site: Path):
    """Apply after publish_listings, before optional Atlas topic injection."""
    home = site / "index.html"
    original = home.read_text(encoding="utf-8")
    if 'id="ci-public-topics"' in original:
        raise ValueError("Build the homepage edition before the Atlas bootstrap")
    doc = _shell(original)
    entry = re.search(r'const assets = (\{.+\});', doc)
    if not entry:
        raise ValueError("Missing homepage asset manifest")
    assets = json.loads(entry[1])
    # The previous navigation added example-only shortcuts to build_ranked.
    # Retain the underlying immutable snapshots for old, already-open clients.
    for query in re.findall(r'data-query="([^"]+)"', original):
        assets["manifest"].pop(" ".join(query.lower().split()), None)

    outputs = {}
    for kind, transform in (("preview", preview_client), ("search", search_client)):
        match = re.search(rf'data-{kind}="/(records/ui/{kind}-[0-9a-f]{{20}}\.js)"', doc)
        if not match:
            raise ValueError("Missing generated " + kind + " client")
        previous = match[1]
        body = transform((site / previous).read_text(encoding="utf-8")).encode()
        name = f"records/ui/{kind}-{hashlib.sha256(body).hexdigest()[:20]}.js"
        outputs[site / name] = body
        doc = substitute(doc, match[0], f'data-{kind}="/{name}"')
        assets["scripts"][assets["scripts"].index("/" + previous)] = "/" + name

    doc = substitute(doc, entry[0], "const assets = " + inline(assets) + ";")
    for path, body in outputs.items():
        path.write_bytes(body)
    home.write_text(doc, encoding="utf-8")
