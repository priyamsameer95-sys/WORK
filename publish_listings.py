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


def browser_client(script):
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
    code = browser_client((site / previous).read_text()).encode()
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
    home.write_text(doc)
