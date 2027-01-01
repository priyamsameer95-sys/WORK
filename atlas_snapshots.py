"""Atlas release snapshots for public navigation topics, never visitor requests."""
import json
import re
import sqlite3
import threading
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "catalog_runtime"
PATH = DATA / "instant.sqlite"
_readers = threading.local()


def public_topics(site):
    html = (site / "index.html").read_text()
    assets = json.loads(re.search(r'const assets = (\{.+\});', html)[1])
    topics = set(assets["manifest"])
    topics.update(re.findall(r'data-query="([^"]+)"', html))
    topics.update(("weather", "groundwater", "air quality", "rainfall", "water quality",
                   "climate change", "population", "education", "exchange rates", "health"))
    return sorted(topics)


def build(site=ROOT / "dist", path=PATH):
    from atlas_runtime import _load
    import time
    from catalog_search import _query, SearchError
    from urllib.parse import urlencode
    now = time.monotonic()
    atlas = _load()
    rows = []
    for topic in public_topics(site):
        try:
            _, terms, *_ = _query(urlencode({"q": topic}))
        except SearchError:
            continue
        if not terms:
            continue
        for kind in ("all", "api", "dataset"):
            r = atlas.search(topic, kind, 100, {}, {}, time.perf_counter())
            # Keep only public fields needed for the order, answer and instant response.
            for hit in r["results"]:
                for key in ("components","matchedFields","bonus","metadataUrl","identifier"):
                    hit.pop(key, None)
                hit["evidence"] = {k:v for k,v in hit["evidence"].items()
                                   if k in ("coverage_start","coverage_end","license","protocol")}
            for k in ("query", "diagnostics", "interpretation", "elapsed_ms"):
                r.pop(k, None)
            packed = zlib.compress(json.dumps(r, ensure_ascii=False, separators=(",",":")).encode(), 3)
            rows.append((topic, kind, packed))
        if len(rows) % 150 == 0:
            print("Public Atlas snapshots", len(rows), flush=True)
    tmp = path.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    try:
        db.execute("CREATE TABLE snapshots(q TEXT, kind TEXT, payload BLOB, PRIMARY KEY(q,kind)) WITHOUT ROWID")
        db.executemany("INSERT INTO snapshots VALUES(?,?,?)", rows)
        db.commit()
        if not db.execute("SELECT 1 FROM snapshots WHERE q='weather' AND kind='all'").fetchone():
            raise RuntimeError("Missing public search example")
        if db.execute("pragma quick_check").fetchone()[0] != "ok":
            raise RuntimeError("Invalid public search snapshots")
    finally:
        db.close()
    tmp.replace(path)
    print("Verified", len(rows), "Atlas snapshots in", round(time.monotonic()-now,2), "seconds",flush=True)


def lookup(q, kind, filters):
    if filters or not PATH.is_file():
        return None
    if not hasattr(_readers, "conn"):
        _readers.conn = sqlite3.connect(PATH.resolve().as_uri()+"?mode=ro&immutable=1", uri=True)
        _readers.version = json.loads((DATA/"atlas-ready.json").read_bytes())
    row = _readers.conn.execute("SELECT payload FROM snapshots WHERE q=? AND kind=?", (q,kind)).fetchone()
    if row:
        result = json.loads(zlib.decompress(row[0]))
        if result["release"] == _readers.version["release"] and result["ranker"] == _readers.version["ranker"][:12]:
            return result
    return None



def bootstrap(html, path=PATH):
    """Embed a small set of real listing links for public navigation topics."""
    topics = {}
    db = sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)
    try:
        for q, raw in db.execute("SELECT q,payload FROM snapshots WHERE kind='all' ORDER BY q"):
            entries = json.loads(zlib.decompress(raw))["results"]
            if entries:
                topics[q] = [[r["title"],r["provider"],r["kind"],r["canonicalUrl"]] for r in entries[:4]]
    finally:
        db.close()
    data = json.dumps(topics, ensure_ascii=False, separators=(",",":")).replace("<",r"\u003c")
    mark = '<section id="results"'
    target = "// Keep plain visits"
    if html.count(mark)!=1 or html.count(target)!=1:
        raise RuntimeError("Unrecognized search shell")
    html = html.replace(mark, '<section id="ci-early" aria-label="First matches" aria-live="polite" hidden></section>'+mark)
    style = """<style>
#ci-early{margin:30px auto 40px;overflow-wrap:anywhere}
#ci-early h1{font-size:clamp(22px,4vw,32px);line-height:1.2;letter-spacing:-.04em;margin:0 0 24px}
#ci-early a{display:block;text-decoration:none;border-top:1px solid var(--stroke);padding:18px 0;color:inherit}
#ci-early a:hover strong,#ci-early a:focus-visible strong{text-decoration:underline}
#ci-early strong{display:block;font-size:19px;line-height:1.35;font-weight:600}
#ci-early span{display:block;color:var(--copy);font-size:15px;line-height:1.4;margin-top:4px}
</style>"""
    html = html.replace("</head>", style+'<script type="application/json" id="ci-public-topics">'+data+'</script></head>')
    from home_edition import instant_source
    return html.replace(target, instant_source(html)+"\n"+target)
