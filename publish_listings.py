"""Publish only ready records as part of the normal Common Indices homepage."""

import gzip
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from first_search import inline, substitute
from discovery_pages import SITE

HERE = Path(__file__).resolve().parent / "intake"


def _intake_client(script):
    # Use the complete facet columns. The production query shortcuts are
    # intentionally pinned to the previous counts and cannot include this batch.
    edits = [
        ("const selected=await ranked.start(raw,route);", "const selected=null;"),
        (
            "const readyPromise = firstSearch.load()",
            (HERE / "client.js").read_text()
            + "\nconst readyPromise = firstSearch.load()",
        ),
        (
            "    facets = makeFacets();",
            "    await intake.install();\n    facets = makeFacets();\n    intake.fill(facets);",
        ),
        (
            "const items = Array.from(ids.slice(0, 8)",
            "ids=intake.merge('s',ids,s,flags);\n  const items = Array.from(ids.slice(0, 8)",
        ),
        (
            "cache.ids=extra.length?Uint32Array.from(new Set([...extra,...ids])):ids;",
            """cache.ids=intake.merge('d',extra.length?Uint32Array.from(new Set([...extra,...ids])):ids,topic,pair.flags);
        if(weatherForecast(pair))cache.ids=cache.ids.filter(id=>!intake.row('d',id)||weatherDataset(id));""",
        ),
        (
            "if(typeof publicQuery==='function'&&publicQuery(topic))lookupCache.ids=publicData(topic);",
            """if(intake.collection(topic))lookupCache.ids=intake.merge('d',[],topic,0);
    else if(typeof publicQuery==='function'&&publicQuery(topic))lookupCache.ids=publicData(topic);""",
        ),
        (
            "if(kind==='s')return asCard(modelForApi",
            """if(intake.row(kind,id))return asCard(intake.model(kind,id));
  if(kind==='s')return asCard(modelForApi""",
        ),
        (
            "const [item, evidence] = kind === 's'",
            """if(intake.row(kind,id)){
      await intake.open(kind,id,v);
      return;
    }
    const [item, evidence] = kind === 's'""",
        ),
        (
            "async function drec(i) {",
            """async function drec(i) {
  if(intake.row('d',i))return intake.dataset(i);""",
        ),
        (
            "const resources=typeof publicGuides==='function'?publicGuides(active,scope):'';",
            "const resources=!intake.collection(active)&&typeof publicGuides==='function'?publicGuides(active,scope):'';",
        ),
        (
            "const heading=active?(scope.guides?",
            "const heading=intake.collection(active)?(normalize(active)==='recovered sources'?'Recovered sources':'New sources'):active?(scope.guides?",
        ),
    ]
    for old, new in edits:
        script = substitute(script, old, new)
    return script


def browser_client(script, *, atlas=True):
    script = _intake_client(script)
    if not atlas:
        return script
    return atlas_client(script)


def atlas_client(script, *, previous=False):
    """Attach the current Atlas client, or reproduce the first Atlas release."""
    client = "compat/atlas_client-v1.js" if previous else "atlas_client.js"
    edits = [
        (
            "const readyPromise = firstSearch.load()",
            (HERE.parent / client).read_text()
            + "\nconst readyPromise = firstSearch.load()",
        ),
        (
            "const resources=!intake.collection(active)",
            "const resources=!lookupCache.atlas&&!intake.collection(active)",
        ),
        # Start local keyword lookup only if the submitted search needs it.
        # Reuse the router's existing wait, stale-response and focus handling.
        (
            "const first=route.has('view') || selected ? null : ensure(raw,route.has('literal'));",
            "const first=null;",
        ),
        (
            """  const wait=(!firstSearch.ranked.matches(topic,strict) && firstSearch.ranked.expand()) ||
    (topic && !options.directMatch && firstSearch.ensure(topic,strict));""",
            """  const wait=atlasSearch.begin(topic,strict,options) ||
    (!options.atlas && topic && !options.directMatch && firstSearch.ensure(topic,strict));""",
        ),
        (
            "    status.textContent='Searching the catalog…';",
            """    status.textContent='Searching the catalog…';
    // The initial bootstrap also hides its loader when readyPromise settles.
    readyPromise.then(()=>{if(ticket===routeVersion)status.hidden=false;});""",
        ),
        (
            "  if(lookupCache?.key!==key) {",
            """  if(options.atlas){
    const atlas=options.atlas;
    current={...prepare(topic),query:normalize(topic),ids:atlas.s};
    lookupCache={atlas,ids:atlas.d};
  }else if(lookupCache?.key!==key) {""",
        ),
        (
            "    content=groups.map(k=>groupMarkup(k,preview)).join('');",
            """    if(lookupCache.atlas?.first==='d')groups.reverse();
    content=groups.map(k=>groupMarkup(k,preview)).join('');""",
        ),
        (
            "  const status=sourceNote+failure+comparison+weather+resources;",
            """  const status=lookupCache.atlas?sourceNote+atlasSearch.notice(lookupCache.atlas):
    sourceNote+failure+comparison+weather+resources;""",
        ),
        (
            "  if(active){\n    if(scope.literal)parts.push('This search uses your terms as typed.');",
            """  if(lookupCache?.atlas){
    parts.push('Atlas ranks up to 100 matches by relevance. Filters apply to those results.');
  }else if(active){
    if(scope.literal)parts.push('This search uses your terms as typed.');""",
        ),
        (
            "Keyword search runs in your browser. Exact Common Indices dataset IDs are checked against our catalog.",
            "Submitted searches go to Common Indices. Suggestions are generated in your browser.",
        ),
        (
            "Keyword search runs in your browser. The Korean public register",
            "Common Indices handles submitted searches. The Korean public register",
        ),
    ]
    if not previous:
        edits.extend([
            # Overlap the intake summary and the larger facet columns.
            ("  async function install(){",
             """  const summary=get('summary').catch(()=>null);
  async function install(){"""),
            ("additions=await get('summary');", "additions=await summary;"),
            ("    return cardMarkup(model,routeURL(active,kind,id),true);",
             "    return atlasSearch.card(cardMarkup(model,routeURL(active,kind,id),true),kind+id);"),
            ("  return drec(id).then(r=>asCard(modelForDataset(r,id)));",
             """  const instant=atlasSearch.dataset(id);
  if(instant)return asCard(instant);
  return drec(id).then(r=>asCard(modelForDataset(r,id)));"""),
            ("    group.insertAdjacentHTML('beforeend',html.join(''));",
             """    group.insertAdjacentHTML('beforeend',html.join(''));
    for(const {kind,id} of entries){
      const item=lookupCache?.atlas?.rows.get(kind+id);
      if(item?.pending||item?.vote||item?.failed)atlasSearch.refresh(kind+id,item);
    }"""),
        ])
    for old, new in edits:
        script = substitute(script, old, new)
    return script


def instant_home(doc):
    # The instant endpoint supplies the canonical ID, not the source's key/code pair.
    doc = substitute(doc, "if (kind==='d' && /^ci-[a-zA-Z0-9_.:-]+$/.test(raw))",
                     "if (kind==='d' && /^(?:[a-f0-9]{24}|ci-[a-zA-Z0-9_.:-]+)$/.test(raw))")
    return substitute(doc, "</head>", """<style>
#results .rc-card .rc-copy{isolation:auto}
#results .ci-rating{position:relative;z-index:3;width:fit-content;display:flex;align-items:center;flex-wrap:wrap;gap:0 16px;margin-top:5px;color:var(--ci-mute);font:400 13px/1.5 var(--ci-body)}
#results .ci-rating button{color:inherit;min-height:32px;padding:0;font:inherit;background:none;border:0}
#results .ci-rating button:is(:hover,:focus-visible,[aria-pressed=true]){color:var(--ci-ink);text-decoration:underline;text-underline-offset:4px}
#results .ci-rating button[aria-disabled=true]{cursor:default}
#results .ci-rating button[aria-pressed=true]{font-weight:600}
#results .rc-card:has(.ci-rating:is(:hover,:focus-within)) h2{text-decoration:none}
@media(pointer:coarse){#results .ci-rating button{min-height:44px}}
</style></head>""")


def publish_listings(site):
    records = json.loads(gzip.decompress((HERE / "catalog.json.gz").read_bytes()))
    starts = json.loads((HERE.parent / "expansion.json").read_bytes())["stats"]
    offset = {
        k: starts["original"][k] + starts["added"][k] for k in ("apis", "datasets")
    }
    config = json.loads((HERE.parent / "report.json").read_bytes())
    output = site / "intake"
    output.mkdir(exist_ok=True)
    summary = []
    for r in records:
        if r["status"] != "ready" or not re.fullmatch(r"ci-[a-zA-Z0-9_.-]+", r["id"]):
            raise ValueError("Invalid publication input")
        kind = r["kind"] + "s"
        pos = offset[kind]
        offset[kind] += 1
        short = {
            k: r.get(k)
            for k in (
                "id",
                "kind",
                "title",
                "summary",
                "provider",
                "country",
                "topic",
                "topicKey",
                "access",
                "format",
                "protocol",
                "identifier",
                "recovery",
            )
        }
        short["index"] = pos
        short["keywords"] = " ".join(
            [
                *r.get("tags", []),
                *r["uses"],
                *r["outputs"],
                urlsplit(r["endpoint"]).hostname or "",
            ]
        )[:820]
        summary.append(short)

        path = r["kind"] + "/" + r["id"]
        view = "s" if kind == "apis" else "d"
        for key in ("row", "globalRow", "reason"):
            r.pop(key, None)
        r.update(
            position=pos,
            canonicalUrl=SITE + "/record/" + path,
            metadataUrl=SITE + "/api/v2/records/" + path,
            interactiveUrl=SITE + "/#view=" + view + "&id=" + str(pos),
        )
        (output / (r["id"] + ".json")).write_text(inline(r), encoding="utf8")
    (output / "summary.json").write_text(inline(summary), encoding="utf8")
    home = site / "index.html"
    doc = home.read_text()
    match = re.search(r'data-search="/(records/ui/search-[0-9a-f]+[.]js)"', doc)
    previous = match[1]
    # An idle homepage opened before this deployment still needs the
    # previous content-addressed script when the visitor starts searching.
    source = _intake_client((site / previous).read_text())
    for version in (source, atlas_client(source, previous=True), atlas_client(source)):
        code = version.encode()
        asset = "records/ui/search-" + hashlib.sha256(code).hexdigest()[:20] + ".js"
        (site / asset).write_bytes(code)
    if doc.count("/" + previous) != 2:
        raise ValueError("Unexpected homepage asset references")
    doc = doc.replace("/" + previous, "/" + asset)
    doc = substitute(
        doc,
        "async function identity(kind, raw) {",
        """async function identity(kind, raw) {
    if (kind==='d' && /^ci-[a-zA-Z0-9_.:-]+$/.test(raw))return 'dataset:'+raw;""",
    )
    doc = substitute(
        doc,
        "</head>",
        "<style>" + (HERE / "detail.css").read_text() + "</style></head>",
    )
    footer_nav = '<nav aria-label="About Common Indices">'
    doc = substitute(
        doc,
        footer_nav,
        footer_nav + '<a class="directory-link" href="/#q=new+sources">New sources</a>',
    )
    for key, base in config["priorCatalog"].items():
        doc = doc.replace(f"{base:,}", f"{config[key]:,}")
    home.write_text(instant_home(doc))
