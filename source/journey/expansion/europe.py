"""Harvest published OGC APIs in the EU portal using DCAT accessService links.

Each retained service needs its own HTTPS endpoint, a publisher-supplied
GetCapabilities document, and a linked metadata record with a named contact.
Do not turn layers, operations, formats or translations into additional APIs.
Protocol references: https://www.ogc.org/standards/wfs/ and /standards/wms/.
The EU portal provides English translations. The date belongs to the linked
resource. Contact organisations may differ from the infrastructure operator.
"""
import csv
import gzip
import hashlib
import io
import json
import re
import subprocess
import time
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

PORTAL = "https://data.europa.eu/sparql"
DEST = Path(__file__).with_suffix(".jsonl.gz")
FIND = """prefix dcat:<http://www.w3.org/ns/dcat#>
SELECT DISTINCT ?s ?url WHERE {
  ?s dcat:endpointURL ?url .
  FILTER(STRSTARTS(STR(?url),"https://") && regex(str(?url),"wms|wfs","i"))
} LIMIT 40000"""
READ = """DEFINE sql:select-option "order"
prefix dcat:<http://www.w3.org/ns/dcat#> prefix dct:<http://purl.org/dc/terms/>
prefix foaf:<http://xmlns.com/foaf/0.1/> prefix prov:<http://www.w3.org/ns/prov#>
prefix geo:<urn:edp-geo-harvest:>
SELECT DISTINCT ?s ?url ?doc ?ds ?t ?d ?date ?org WHERE {
  VALUES ?s { CANDIDATES }
  ?s a dcat:DataService; dcat:endpointURL ?url; dcat:endpointDescription ?doc .
  ?dist dcat:accessService ?s .
  ?ds dcat:distribution ?dist .
  ?ds dct:title ?t .
  FILTER(langMatches(lang(?t),"en"))
  ?ds dct:description ?d .
  FILTER(lang(?t)=lang(?d))
  ?ds dct:modified ?date; prov:qualifiedAttribution/prov:agent/foaf:name ?org .
}"""


def fetch(query):
    data = subprocess.check_output(
        ["curl", "-fsSG", "--max-time", "55", "--compressed", "--retry", "1",
         PORTAL, "--data-urlencode", "query@-", "--data-urlencode", "format=text/csv"],
        input=query.encode())
    rows = csv.DictReader(io.StringIO(data.decode()))
    if not rows.fieldnames or rows.fieldnames[:2] != ["s", "url"]:
        raise ValueError(data[:180])
    return list(rows)


def candidates():
    # Prefer the dedicated service identity over secondary distribution IDs.
    urls = {}
    for row in fetch(FIND):
        s, url = row["s"], row["url"].rstrip("/?")
        if not re.fullmatch(r"urn:edp-geo-harvest:[\w-]+", s):
            continue
        if s.endswith("_ds") or url not in urls:
            urls[url] = s
    return sorted(set(urls.values()))


def clean(value):
    return " ".join(re.sub(r"<[^>]+>", " ", value).split())


def record(row):
    url, doc, ds = row["url"], row["doc"], row["ds"]
    if not ds.startswith("http://data.europa.eu/88u/dataset/"):
        return
    host = urlsplit(url).hostname
    if not host or urlsplit(doc).hostname != host:
        return
    for link in (url, doc):
        parts = urlsplit(link)
        if parts.scheme != "https" or parts.username or parts.fragment:
            return
        if re.search(r"key|token|password|secret|signature|layers|typename", parts.query, re.I):
            return
    query = {k.lower(): v.upper() for k, v in parse_qsl(urlsplit(doc).query)}
    kind = query.get("service")
    if kind not in ("WFS", "WMS") or query.get("request") != "GETCAPABILITIES":
        return
    name, summary, provider = map(clean, (row["t"], row["d"], row["org"]))
    if len(name) < 9 or len(summary) < 28 or len(provider) < 3 or "@" in provider:
        return
    if name.lower() == summary.lower() or re.search(r"\b(test|decommissioned|deprecated)\b", name, re.I):
        return
    if kind not in name.upper():
        name += " (" + kind + ")"
    country = {"de": "Germany", "nl": "Netherlands", "es": "Spain", "se": "Sweden",
               "be": "Belgium", "fr": "France", "pl": "Poland", "it": "Italy",
               "sk": "Slovakia", "ee": "Estonia", "pt": "Portugal", "at": "Austria",
               "lu": "Luxembourg", "cz": "Czechia"}.get(host.split(".")[-1], "")
    if host == "geodienste.komm.one":
        country = "Germany"
    if len(summary) > 680:
        summary = summary[:680].rsplit(" ", 1)[0].rstrip(".,") + "…"
    topic = "Web Feature Service vector features" if kind == "WFS" else "Web Map Service map images"
    output = "XML capabilities listing " + ("feature types" if kind == "WFS" else "map layers") + " and supported operations."
    source = ds.replace("http:", "https:", 1)
    return dict(id="eu-" + hashlib.sha256(url.rstrip("/?").encode()).hexdigest()[:22],
                name=name, provider=provider, docs=source, url=url, spec=doc,
                description=summary, country=country, topic="geospatial GIS OGC " + kind + " " + topic,
                auth="", license="", source=source, updated=row["date"], method="GET",
                inputs="SERVICE=" + kind + "&REQUEST=GetCapabilities", outputs=output)


def save(records):
    packed = gzip.compress(b"".join(
        (json.dumps(item, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
        for item in sorted(records, key=lambda x: x["id"])), mtime=0)
    if len(packed) > 3_800_000:
        raise ValueError("Review archive size before writing")
    part = DEST.with_suffix(".part")
    part.write_bytes(packed)
    part.replace(DEST)


def signatures(item):
    return [item["source"], item["url"].lower().rstrip("/?"), item["spec"].split("?")[0].lower(),
            (item["provider"].casefold(), re.sub(r"\W", "", item["name"].casefold()))]


def main():
    ids = candidates()
    print(len(ids), "candidate services", flush=True)
    seen = set()
    records = []
    if DEST.exists():
        with gzip.open(DEST, "rt", encoding="utf8") as current:
            for line in current:
                item = json.loads(line)
                seen.update(signatures(item))
                records.append(item)
    known = {item["source"].rsplit("/", 1)[-1] for item in records}
    ids = [s for s in ids if s.split(":")[-1].split("_")[0] not in known]
    for start in range(0, len(ids), 90):
        time.sleep(8)
        keys = " ".join("geo:" + x.split(":")[-1] for x in ids[start:start+90])
        batch = fetch(READ.replace("CANDIDATES", keys))
        for row in sorted(batch, key=lambda x: (x["ds"], x["url"], x["org"])):
            item = record(row)
            if not item:
                continue
            keys = signatures(item)
            if seen.intersection(keys):
                continue
            seen.update(keys)
            records.append(item)
        print(start, len(batch), len(records), flush=True)
        if records:
            save(records)
        if len(records) >= 6000:
            break
    print(Counter(urlsplit(x["url"]).hostname for x in records).most_common(15))


if __name__ == "__main__":
    main()
