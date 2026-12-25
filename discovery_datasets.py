"""Stream the same public dataset records as the browser, without loading JS.

The app's positions include withdrawn rows. Do not renumber when filtering.
Country describes the source catalog. Dates are catalog dates, not observation
times. Only a small, diverse subset has enough context to merit its own page.
"""
import base64
import gzip
import hashlib
import html
import json
import mmap
import re
from collections import defaultdict
from datetime import date
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit


ROOT = Path(__file__).resolve().parent
EXTRA_NAMES = {
    "archive": "Google Dataset Search · DOI archive",
    "fr": "data.gouv.fr",
    "kr": "Korea Public Data Portal",
    "hub": "Hugging Face",
}
_BAD_URL = re.compile(r'[<>"\\{}\x00-\x1f]|[?&](?:api[-_]?key|key|token|auth|secret|password|signature|session|access_token|redirect)=', re.I)
_DOMAIN = re.compile(r"(?:[a-z0-9][a-z0-9-]*\.)+[a-z][a-z0-9-]+")
_BIDI = re.compile(r"[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]")
_EMAIL = re.compile(r"[\w.%+-]+@[\w.-]+\.[A-Za-z]{2,}")


def _decode(blob):
    return json.loads(gzip.decompress(base64.b64decode(blob, validate=True)))


def _clean(text):
    # Preserve original-language text, including joiners used in Indian scripts.
    if "&" in text:
        text = html.unescape(text)
    if "@" in text:
        text = _EMAIL.sub("[email omitted]", text)
    if "<" in text:
        # Source titles mix inline scientific formatting with angle-bracketed
        # place names. Keep the names and mathematical comparisons intact.
        text = re.sub(r"</?(?:br|sub|sup|i|b)\s*/?>", " ", text, flags=re.I)
        text = re.sub(r"<([A-Za-z][^<>]*)>", r"\1", text)
    return " ".join(_BIDI.sub(" ", text).split())


def _core_url(value):
    if not value or not value.startswith("https://") or " " in value:
        return ""
    decoded = unquote(value) if "%" in value else value
    if _BAD_URL.search(decoded) or "://" in decoded[8:] or ("@" in decoded and _EMAIL.search(decoded)):
        return ""
    try:
        parts = urlsplit(value)
        host = parts.hostname or ""
        if parts.username is not None or parts.port not in (None, 443):
            return ""
        if not _DOMAIN.fullmatch(host) or host.endswith((
                ".localhost", ".local", ".lan", ".internal", ".test",
                ".invalid", ".example", ".onion", ".home", ".arpa")):
            return ""
    except ValueError:
        return ""
    return value


def _record(key, code, title, provider, source, pos, catalog, region, topic, when):
    # Hash only the catalog namespace and its native ID. Titles, rank and
    # stream position can all change between catalog releases.
    result = {
        "id": hashlib.sha256((key + "\0" + code).encode()).hexdigest()[:24],
        "identifier": code, "catalog_key": key, "catalog": catalog,
        "title": _clean(title), "provider": _clean(provider) or catalog,
        "country": region, "topic": topic, "source": source, "position": pos,
    }
    if not result["title"] or not code:
        raise ValueError(f"Missing dataset title or ID at {pos}")
    if when:
        try:
            result["date"] = date.fromisoformat(when).isoformat()
        except ValueError:
            pass
    return result


@lru_cache(maxsize=1)
def act_metadata():
    path = ROOT/"source/journey/expansion/dataset-alias-review.json"
    return json.loads(path.read_bytes())["actEvidence"]


def _core(row, pos, catalog, topic, access):
    key, code, title, category, provider, when, text, auth, method, role, url, src, license_, _ = row
    if key == "ogd":
        # The app links to the public metadata search. The records endpoint
        # requires a user key and must never appear here as a download link.
        src = ("https://api.data.gov.in/lists?format=json&filters%5Bindex_name%5D="
               + quote(code, safe="") + "&limit=1")
        provider = provider.replace("|", " · ").replace("&amp · ", "& ")
    elif role in ("Indicator metadata", "Dataflow metadata") or key in ("euro", "gho", "sdg"):
        src = url
    source = _core_url(src) or _core_url(catalog.get("docs"))
    out = _record(key, code, title, provider or catalog["name"], source, pos, catalog["name"],
                  catalog["area"], topic, when)
    out["access"] = access.get(auth, "Check access")
    if catalog.get("source_snapshot"):
        out["snapshot"] = catalog["source_snapshot"]
    if license_:
        out["license"] = _clean(license_)
    if catalog.get("format"):
        out["format"] = catalog["format"]
    if category and category not in ("All", "Others"):
        path = (_clean(part) for part in category.replace("|", " · ").split(" · "))
        out["category"] = " · ".join(dict.fromkeys(x for x in path if x and x != "___"))
    if key.startswith("sat-") or key == "mospi":
        out["description"] = _clean(text)
        if len(out["description"]) < 50:
            out["description"] += f' The source identifier is {code}.'
    elif key in ("act", "mel", "bris") and text:
        fields = [x for x in _clean(text).split(", ") if not x.startswith(":@computed_region")]
        out["outputs"] = fields
        if key == "bris" and code == "bin-collection-calendar":
            out["description"] = "Check the collection day and next bin dates for a Brisbane address."
        else:
            # The municipal feeds give us column names in place of prose.
            measure = ", ".join(x.replace("_", " ") for x in fields[:3])
            out["description"] = f'Explore {out["title"]} in {out["country"].split(" – ")[-1]}. The records include {measure}.'
    elif key == "ogd":
        if text and "Collection " in text:
            out["collection"] = text.partition("Collection ")[2]
    elif key == "sdg" and text.startswith("Series codes "):
        out["description"] = f'UN indicator {code} ({category}). {_clean(text)}.'
    elif key == "euro" and text and " · " in text:
        out["description"] = f'{out.get("category", "Eurostat")}. Eurostat lists {text.split(" · ", 1)[1]} for this series.'
    elif text:
        out["notes"] = _clean(text)
    if key=="act" and (evidence := act_metadata().get(code)):
        start,end = evidence["period"]
        out["title"] = evidence["title"]
        out["notes"] = f"Published coverage period {start} to {end}. See the provider record for details."
    return out


def _extra(row, pos, group, topic):
    _, key, region, snapshot = group
    code, title, when, provider = row[:4]
    catalog = EXTRA_NAMES.get(key) or "data.europa.eu · " + key
    if key == "public":
        out = _record(key, code, title, provider, _core_url(row[6]), pos, provider, region, topic, when)
        out.update(description=_clean(row[7]), snapshot=snapshot, access=_clean(row[9]))
        from discovery_apis import provider_notes
        note=provider_notes().get(code)
        if note:
            out["providerNote"]=note
        if row[4]: out["license"]=_clean(row[4])
        if row[5]: out["format"]=_clean(row[5])
        return out
    if key == "archive":
        src = "https://doi.org/" + quote(code, safe="/")
    elif key == "hub":
        src = "https://huggingface.co/datasets/" + quote(code, safe="/")
    elif key == "fr":
        src = "https://www.data.gouv.fr/datasets/" + quote(row[8], safe="")
    elif key == "kr":
        src = "https://www.data.go.kr/data/" + quote(code, safe="") + "/fileData.do"
    else:
        src = "https://data.europa.eu/data/datasets/" + quote(code, safe="")
    out = _record(key, code, title, provider, src, pos, catalog, region, topic, when)
    out["snapshot"] = snapshot
    out["access"] = "Keyless index" if key == "hub" else "Check access"
    if key in ("fr", "kr", "hub"):
        if row[4] and row[4].lower() not in ("license not specified", "unknown", "other"):
            out["license"] = _clean(row[4])
        if row[5]:
            out["format"] = _clean(row[5]) if key == "hub" else ", ".join(row[5].upper().split(","))
        if key != "hub" and row[6] and row[6] != "unknown":
            out["frequency"] = _clean(row[6])
        if key == "hub":
            for field, value in zip(("modality", "task", "language", "size"), row[6:10]):
                if value:
                    out[field] = _clean(value)
        elif row[7]:
            out["tags"] = _clean(row[7])
    return out


def _block(snapshot, key, start, end):
    # Match only the original JSON payload. Decode one page at a time.
    marker = b'"' + key.encode() + b'":"'
    offset = snapshot.find(marker, start, end)
    a = offset + len(marker)
    b = snapshot.find(b'"', a, end)
    if offset < 0 or b < 0:
        raise ValueError(f"Missing packed dataset block {key}")
    return _decode(snapshot[a:b]), b


def iter_datasets():
    """Yield listing metadata for each non-suppressed position, in app order."""
    manifest = json.loads((ROOT / "expansion.json").read_bytes())
    stats = manifest["stats"]
    cards = json.loads((ROOT / "preview.js").read_text(encoding="utf-8").split(
        "const cardIndex=", 1)[1].split(";\n", 1)[0])
    topics = [item[0] for item in cards["topics"].values()]
    access = cards["datasetAccess"]
    core_codes = base64.b64decode(cards["datasetCodes"], validate=True)
    extra_codes = base64.b64decode(manifest["labels"], validate=True)
    del cards
    hidden = {int(k) for k in manifest["suppressed"]["d"]}
    n = stats["original"]["datasets"]
    total = stats["added"]["datasets"] + n
    if len(core_codes) != n or len(extra_codes) != total - n:
        raise ValueError("Dataset classification and catalog counts differ")
    emitted = 0
    with (ROOT / "Common-Indices-MVP.html").open("rb") as f, mmap.mmap(
            f.fileno(), length=0, access=mmap.ACCESS_READ) as snapshot:
        start = snapshot.find(b'<script id="packed" type="application/json">')
        end = snapshot.find(b"</script>", start)
        if start < 0 or end < 0:
            raise ValueError("Missing embedded catalog")
        catalogs, _ = _block(snapshot, "cats", start, end)
        for offset in range(0, n, 384):
            rows, start = _block(snapshot, "d" + str(offset // 384), start, end)
            if len(rows) != min(384, n - offset):
                raise ValueError("Short core dataset page")
            for pos, row in enumerate(rows, offset):
                if pos not in hidden:
                    yield _core(row, pos, catalogs[row[0]], topics[core_codes[pos] >> 2], access)
                    emitted += 1
    # Each quoted line is a base64 gzip member. Never execute the script.
    groups, hashes = manifest["groups"], manifest["checksums"]
    g = page = 0
    pos = n
    with (ROOT / "datasets.js").open("rb") as f:
        for line in f:
            if not line.startswith(b'"'):
                continue
            chunk = line.strip()[1:-2]
            if page >= len(hashes) or hashlib.sha256(chunk).hexdigest() != hashes[page]:
                raise ValueError(f"Invalid dataset page {page}")
            rows = _decode(chunk)
            if len(rows) != min(manifest["size"], total - pos):
                raise ValueError(f"Short dataset page {page}")
            for row in rows:
                while pos >= groups[g][0]:
                    g += 1
                yield _extra(row, pos, groups[g], topics[extra_codes[pos - n] >> 2])
                pos += 1
                emitted += 1
            page += 1
    if (page != len(hashes) or pos != total or groups[-1][0] != pos
            or emitted != stats["datasets"]):
        raise ValueError("Dataset manifest mismatch")


# Upper bounds, never a requirement to manufacture content. Keep the large
# national and research archives from crowding out smaller public catalogs.
_LIMITS = {"satellite": 18, "mospi": 33, "ogd": 95, "sdg": 55, "euro": 60,
           "mel": 25, "act": 25, "bris": 25, "fr": 32, "kr": 32}
_METRIC = re.compile(
    r"\b(?:ground ?water|pollution|air quality|water quality|water level|rainfall|"
    r"water supply|irrigation|temperature|drinking water|hospitals?|schools?|prices?|"
    r"literacy|electricity|farmers?|nutrition|solar|crops?|renewable|transport|forest cover)\b", re.I)
_RANGE = re.compile(r"\b(?:19|20)\d\d\b")


def _eligible(record, group):
    title = record["title"]
    if not record["source"] or len(title) > 165 or "[email omitted]" in title:
        return False
    if group in ("satellite", "mospi"):
        return bool(record.get("description"))
    if group == "ogd":
        return (record.get("date", "") >= "2023" and record.get("category")
                and _RANGE.search(title) and _METRIC.search(title)
                and len(record["provider"]) <= 170)
    if group in ("act", "mel", "bris"):
        fields = record.get("outputs", [])
        # Keep the published selection criteria stable across presentation changes.
        length = len("Listed fields include " + ", ".join(fields) + ".")
        return 55 <= length <= 380 and len(fields) >= 5 and record.get("date")
    if group == "sdg":
        return record.get("description") and "Series codes " in record["description"]
    if group == "euro":
        return record.get("date", "") >= "2025" and _RANGE.search(record.get("description", ""))
    if group == "fr":
        return (record.get("frequency") and record.get("license") and record.get("date")
                and 45 <= len(title) <= 135 and "CSV" in record.get("format", "").split(", ")
                and len(record["format"]) < 75 and record["topic"] != "Data catalogs")
    if group == "kr":
        return (record.get("frequency") and record.get("format") == "CSV" and len(title) >= 16
                and 35 <= len(record.get("tags", "")) <= 160)
    return False


def choose_featured(records):
    """Consume a stream once. Prefer records with evidence, across topics.

    Skip DOI-only references, version stubs and catalog-only titles. Keep
    bounded pools so the full dataset export and pages can share one pass.
    """
    groups = defaultdict(lambda: defaultdict(list))
    for record in records:
        key = record["catalog_key"]
        group = "satellite" if key.startswith("sat-") else key
        if group not in _LIMITS or not _eligible(record, group):
            continue
        # Range and geographic variants can otherwise dominate a whole topic.
        pool = groups[group][record["topic"]]
        if len(pool) < _LIMITS[group] * 3:
            pool.append(record)

    chosen = []
    seen = set()
    for group, limit in _LIMITS.items():
        pools = list(groups[group].values())
        for pool in pools:
            pool.sort(key=lambda r: (bool(_METRIC.search(r["title"])), r.get("date", ""),
                                     -abs(len(r["title"]) - 70), r["id"]))
        taken = 0
        while taken < limit and any(pools):
            for pool in pools:
                if not pool or taken == limit:
                    continue
                record = pool.pop()
                signature = re.sub(r"[\d\W_]+", "", record["title"].casefold())
                if signature in seen:
                    continue
                seen.add(signature)
                if group == "ogd":
                    record = dict(record, description=(
                        f'{record["title"]} is listed under {record["category"]} on data.gov.in. '
                        "Use the public metadata link to confirm the resource ID. Reading records requires a data.gov.in API key."))
                elif group == "fr":
                    record = dict(record, description=(
                        f'{record["provider"]} lists {record["format"]} on data.gouv.fr. '
                        f'Update frequency at import was {record["frequency"]}. '
                        f'The record cites {record["license"]}.'))
                elif group == "kr":
                    record = dict(record, description=(
                        f'The Korea Public Data Portal lists this CSV under the keywords {record["tags"]}.'))
                chosen.append(record)
                taken += 1
    return chosen
