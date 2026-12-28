"""Serve the review locally or export a separate branch preview."""

import argparse
import gzip
import json
import re
from urllib.parse import urlsplit
from collections import Counter
from preview_site import ROOT, DIST, LocalSite, PreviewServer
from intake.prepare import HERE, reasons
from first_search import substitute
from intake.local_records import routes, page, suggestions


def inline(value):
    return json.dumps(
        value, allow_nan=False, ensure_ascii=False, separators=(",", ":")
    ).replace("<", "\\u003c")


def read(name):
    return json.loads(gzip.decompress((HERE / name).read_bytes()))


def browser_client(script):
    # Use the complete local facet columns. The production query shortcuts are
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


def noindex(doc):
    doc = re.sub(r'<meta name="robots" content="[^"]*">', "", doc)
    return doc.replace("</head>", '<meta name="robots" content="noindex,nofollow"></head>')


def build(*, hosted=False):
    ready = read("catalog.json.gz")
    for item in ready:
        if item["status"] != "ready" or list(reasons(item)):
            raise ValueError("Incomplete preview record " + item["id"])
    manifest = json.loads((DIST / "catalog/index.json").read_bytes())["counts"]
    ext = json.loads((ROOT / "expansion.json").read_bytes())["stats"]
    starts = {k: ext["original"][k] + ext["added"][k] for k in ("apis", "datasets")}
    if any(ext[k] != manifest[k] for k in starts):
        raise ValueError("The base catalog has changed")
    doc = (DIST / "index.html").read_text()
    path = re.search(r'data-search="(/records/ui/search-[0-9a-f]+\.js)"', doc)[1]
    script = browser_client((DIST / path.lstrip("/")).read_text())
    doc = doc.replace(path, "/intake/search.js").replace(
        '<script defer src="/ci-analytics.js"></script>', ""
    )
    doc = substitute(
        doc,
        "async function identity(kind, raw) {",
        """async function identity(kind, raw) {
    if (kind==='d' && /^ci-[a-zA-Z0-9_.:-]+$/.test(raw))return 'dataset:'+raw;""",
    )
    doc = noindex(doc).replace(
        "</head>",
        "<style>"
        + (HERE / "detail.css").read_text()
        + "</style></head>",
    )
    footer_nav = '<nav aria-label="About Common Indices">'
    doc = substitute(
        doc,
        footer_nav,
        footer_nav + '<a class="directory-link" href="/#q=new+sources">New sources</a>',
    )
    if not hosted and (HERE / "review.json.gz").exists():
        doc = doc.replace(
            'href="/contribute">Contribute</a>', 'href="/review">Import review</a>'
        )
    if hosted:
        doc = substitute(
            doc,
            "add('Cite', '/record/' + key.replace(':','/') + '#cite');",
            """add('Cite', /^(api|dataset):ci-[a-zA-Z0-9_.-]+$/.test(key)
            ? '/intake/'+key.split(':')[1]+'.html#cite'
            : '/record/' + key.replace(':','/') + '#cite');""",
        )
    kinds = Counter(i["kind"] for i in ready)
    for key in starts:
        doc = doc.replace(f"{manifest[key]:,}", f"{manifest[key] + kinds[key[:-1]]:,}")
    out = {
        "/": ("text/html", doc),
        "/index.html": ("text/html", doc),
        "/intake/search.js": ("text/javascript", script),
    }
    compare = (DIST / "comparison.js").read_text()
    compare = substitute(
        compare,
        "const data = await getJSON('/api/v2/search?' + params, signal);",
        """const [data,local] = await Promise.all([getJSON('/api/v2/search?' + params, signal),
          getJSON('/intake/suggestions?' + params, signal)]);
          data.items=[...local,...data.items].slice(0,10);""",
    )
    if hosted:
        compare = substitute(
            compare,
            "getJSON('/intake/suggestions?' + params, signal)",
            "reviewSuggestions(params,signal)",
        )
        compare = substitute(
            compare,
            "const row = await getJSON('/api/v2/records/' + key.replace(':','/'));",
            """const added=/^(api|dataset):ci-[a-zA-Z0-9_.-]+$/.test(key);
        const row = await getJSON(added ? '/intake/'+key.split(':')[1]+'.json' : '/api/v2/records/' + key.replace(':','/'));""",
        )
        compare = substitute(
            compare,
            "return {...row, path:url.pathname};",
            "return {...row, path:added?'/intake/'+row.id+'.html':url.pathname};",
        )
        compare = substitute(
            compare,
            "const records = new Map();",
            r"""
        let reviewRows;
        async function reviewSuggestions(params,signal){
          reviewRows ||= await getJSON('/intake/summary.json',signal);
          const text=params.get('q').toLowerCase().trim();
          const terms=text.split(/\s+/);
          return reviewRows.filter(r=>(!params.get('kind')||params.get('kind')===r.kind)
            && (text==='new sources'||(text==='recovered sources'&&r.recovery)||
               terms.every(t=>[r.title,r.provider,r.country,r.id,r.identifier].join(' ').toLowerCase().includes(t)))).slice(0,10);
        }
        const records = new Map();""",
        )
    out["/comparison.js"] = ("text/javascript", compare)
    out["/ci-analytics.js"] = (
        "text/javascript",
        "// No telemetry in this local preview.",
    )
    summary = []
    for r in ready:
        kind = r["kind"] + "s"
        view = "s" if kind == "apis" else "d"
        pos = starts[kind]
        starts[kind] += 1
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
        record = routes(r, view, pos)
        out["/intake/" + r["id"] + ".json"] = out[record["metadataPath"]] = (
            "application/json",
            inline(record),
        )
        out[record["path"]] = ("text/html", noindex(page(record).decode()))
        if hosted:
            listing = out[record["path"]][1].replace(
                record["metadataPath"], "/intake/" + r["id"] + ".json"
            )
            out["/intake/" + r["id"] + ".html"] = ("text/html", listing)
        query = "recovered+sources" if r.get("recovery") else "new+sources"
        r["preview"] = f"/#q={query}&view={view}&id={pos}"
    out["/intake/summary.json"] = ("application/json", inline(summary))
    if hosted:
        return {
            p: (m, b.encode())
            for p, (m, b) in out.items()
            if p in ("/index.html", "/comparison.js") or p.startswith("/intake/")
        }
    review = []
    for row in sorted(
        ready + (read("review.json.gz") if (HERE / "review.json.gz").exists() else []),
        key=lambda r: r["row"],
    ):
        data = {
            k: row.get(k) or ""
            for k in (
                "row",
                "id",
                "title",
                "provider",
                "topic",
                "country",
                "kind",
                "status",
                "reason",
                "recovery",
                "preview",
                "docs",
                "source",
                "endpoint",
                "summary",
            )
        }
        data.update(
            uses=row.get("uses") or [],
            existing=row.get("existing") or [],
            globalRow=row.get("globalRow"),
            keep=row.get("keep"),
            visualType=(row.get("visual") or {}).get("type", ""),
        )
        if row["status"] == "hold" and row.get("protocol") and row.get("visual"):
            data["diagram"] = row["visual"].get("items", [])
        review.append(data)
    report = substitute(
        (HERE / "review.html").read_text(), "__REVIEW_JSON__", inline(review)
    )
    out["/review"] = ("text/html", report)
    return {path: (mime, body.encode()) for path, (mime, body) in out.items()}


def export_review(target):
    """Materialize the approved preview only. Never export private disposition data."""
    for route, (_, body) in build(hosted=True).items():
        # Keep the two existing home-page bootstrap policies and the public
        # search assets byte-for-byte intact. The review has its own entry.
        if route == "/index.html":
            route = "/intake/preview.html"
        if route.endswith(".html"):
            body = body.replace(
                b'href="/#q=new+sources', b'href="/intake/preview.html#q=new+sources'
            )
        path = target / route.lstrip("/")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)


class Intake(LocalSite):
    def send_catalog(self):
        if urlsplit(self.path).path in self.server.preview:
            return False
        return super().send_catalog()

    def send_head(self):
        path = urlsplit(self.path).path
        if path in ("/", "/index.html", "/review"):
            stamp = max(p.stat().st_mtime_ns for p in HERE.iterdir() if p.is_file())
            if stamp > self.server.modified:
                self.server.preview = build()
                self.server.modified = stamp
        if path in self.server.preview or path == "/intake/suggestions":
            if path == "/intake/suggestions":
                index = json.loads(self.server.preview["/intake/summary.json"][1])
                mime, body = (
                    "application/json",
                    inline(suggestions(index, urlsplit(self.path).query)).encode(),
                )
            else:
                mime, body = self.server.preview[path]
            self.send_response(200)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
            return
        return super().send_head()

    def end_headers(self):
        self.send_header("X-Robots-Tag", "noindex, nofollow")
        super().end_headers()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", type=int, default=8796)
    ap.add_argument("--report", type=str)
    args = ap.parse_args()
    assets = build()
    if args.report:
        from pathlib import Path

        Path(args.report).write_bytes(assets["/review"][1])
    with PreviewServer(("127.0.0.1", args.port), Intake) as server:
        server.preview = assets
        server.modified = max(
            p.stat().st_mtime_ns for p in HERE.iterdir() if p.is_file()
        )
        print(
            f"Local intake preview at http://127.0.0.1:{args.port}/#q=new+sources",
            flush=True,
        )
        server.serve_forever()
