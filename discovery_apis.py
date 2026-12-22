"""Public API discovery records, derived from the search exporter and reviewed guides."""
import base64
import csv
import gzip
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

ROOT = Path(__file__).resolve().parent
_UNSAFE = re.compile(
    r"key|token|passw|credential|signature|session|secret|auth|cookie|callback|"
    r"redirect|bearer|email|phone|^sig$|^url$|^uri$|^user_?id$|^proxy$", re.I
)
_EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[a-z]{2,}", re.I)
_SECRET = re.compile(
    r"(?:key|token|session|password|auth|cookie|signature|secret|email|phone)\s*[:=]"
    r"|bearer\s+[\w.~-]{12,}|github_pat_|gh[pousr]_[0-9a-z]{35}", re.I
)
_DOMAIN = re.compile(r"(?:[a-z0-9][a-z0-9-]*\.)+[a-z][a-z0-9-]+", re.I)
_FIELD = re.compile(r"[\w@$\.\[\]-]{1,95}")
_FORMATS = {"json", "csv", "svg", "xml", "text", "image"}
_NO_KEY = {"No API key required", "No key"}


def _link(url):
    """Accept public HTTPS links. Never publish credentials, redirects or local URLs."""
    if not url or not url.startswith("https://") or len(url) > 2048:
        return ""
    try:
        parsed = urlsplit(url)
        host = parsed.hostname or ""
        if (not _DOMAIN.fullmatch(host) or parsed.port not in (None, 443)
                or "@" in parsed.netloc or host.endswith((
                    ".localhost", ".local", ".lan", ".internal", ".test",
                    ".invalid", ".example", ".onion", ".home", ".arpa"
                ))):
            return ""
        decoded = unquote(unquote(url))
        if (re.search(r'[\x00-\x20<>{}"\\]', url) or _EMAIL.search(decoded) or _SECRET.search(decoded)
                or re.search(r"[\x00-\x1f\\]|://.*://", decoded)
                or re.search(r"/(?:token|keys?|secret|session|password)(?:/|=)", decoded, re.I)):
            return ""
        for field in (parsed.query, parsed.fragment):
            for key, value in parse_qsl(unquote(field), keep_blank_values=True):
                if _UNSAFE.search(key) or re.match(r"(?:bearer\s|//)", value, re.I):
                    return ""
    except (ValueError, UnicodeError):
        return ""
    return url


def _lines(value):
    if value.startswith("["):
        return json.loads(value)
    return [value] if value else []


def _format(row, tester):
    if tester["Format"].lower() in _FORMATS:
        return tester["Format"].upper()
    match = re.search(r"Response format: (JSON and XML|JSON|XML)\.$", row["summary"])
    if match:
        return match[1]
    match = re.match(r"(JSON or CSV|JSON|XML|CSV|SVG|GeoJSON)\b", row["outputs"], re.I)
    if match:
        return match[1].upper() if match[1].lower() in _FORMATS else match[1]
    if row["method"] == "GET" and re.search(r"[?&]format=json(?:&|$)", row["url_or_example"]):
        return "JSON"
    return ""


def _describe_fields(value, key, korean):
    if not value or (key == "outputs" and value.lower() in _FORMATS) or _SECRET.search(value):
        return {}
    if korean:
        # Registry labels can include sample values, contact numbers and prose.
        # Keep only short field names, stripping parenthetical examples.
        labels = [part.split("(", 1)[0] for part in value.split(",")]
        labels = [s for s in labels if re.fullmatch(r"[\w .-]{1,48}", s)
                  and not re.search(r"\d{5}|^\W*\d", s)]
    elif value.startswith("["):
        labels = _lines(value)
    else:
        labels = [part.strip() for part in value.split(",")]
        if not all(_FIELD.fullmatch(s) for s in labels):
            note = "inputNotes" if key == "parameters" else "outputNotes"
            return {note: value} if len(value) <= 650 and "://" not in value and not _EMAIL.search(value) else {}
    fields = list(dict.fromkeys(s.strip() for s in labels if isinstance(s, str)
                                and 0 < len(s.strip()) <= 96 and "://" not in s and not _EMAIL.search(s)))
    if not fields:
        return {}
    # Bounded excerpts for very large source schemas, never an invented contract.
    limit = 96 if key == "parameters" else 48
    details = {key: fields[:limit]}
    if len(fields) > limit:
        details[key + "Truncated"] = True
    return details


def _operation(row, record, sample):
    method = row["method"]
    if not method:
        return
    record["method"] = method
    url = row["url_or_example"]
    if not url:
        return
    # The export can contain query parameters that require a provider key.
    # Publish only the endpoint path unless this is a supported public read.
    endpoint = _link(url.partition("?")[0].partition("#")[0])
    if endpoint:
        record["endpoint"] = endpoint
        if (method == "GET" and row["access"] in _NO_KEY and _link(url)
                and not re.search(r"[{}]|%(?:7b|7d)", url, re.I)):
            record["exampleUrl"] = url
            # The preview has its own field constraints, separate from provider requirements.
            if sample.get("url") == url and sample.get("fields"):
                path = [unquote(x) for x in urlsplit(url).path.strip("/").split("/")]
                query = dict(parse_qsl(urlsplit(url).query, keep_blank_values=True))
                include = ("label", "type", "min", "max", "values", "optional")
                controls = []
                for field in sample["fields"]:
                    control = {k: field[k] for k in include if k in field}
                    control["name"] = field["key"]
                    # Only copy values from the already-public example. Never expose private
                    # defaults, request headers or values from a different preset.
                    index = field.get("path")
                    if isinstance(index, int) and 0 <= index < len(path):
                        control["exampleValue"] = path[index]
                    elif field["key"] in query:
                        control["exampleValue"] = query[field["key"]]
                    text = json.dumps(control, ensure_ascii=False)
                    if not (_UNSAFE.search(field["key"]) or _SECRET.search(text)
                            or _EMAIL.search(text) or "://" in text):
                        controls.append(control)
                if controls:
                    record["previewControls"] = controls


def _api(row, tester, topics, guide, extra, shared, sample):
    key = row["id"]
    position = int(row["local_details"].rsplit("&id=", 1)[1])
    if tester["Visibility"] != "Searchable" or not tester["Guide"].endswith("#q=API&view=s&id=" + str(position)):
        raise ValueError("Search catalog and tester disagree for " + key)
    source = _link(row["documentation"]) or _link(row["source"])
    topic = row["topic"]
    record = dict(id=key, position=position, title=row["title"], provider=row["provider"],
                  country=row["region"], topic=topics[topic]["label"] if topic in topics else topic,
                  description=row["summary"], access=row["access"], source=source,
                  format=_format(row, tester), reviewed=bool(guide))
    if shared:
        record["sharedDescription"] = True
    provenance = _link(row["source"])
    if provenance and provenance != source:
        record["provenance"] = provenance
    specs = list(filter(None, map(_link, _lines(row["specification"]))))
    if specs:
        record["specification"] = specs[0]
        if len(specs) > 1:
            record["specifications"] = specs
    if row["snapshot"]:
        record["snapshot"] = row["snapshot"]
    _operation(row, record, sample)
    record.update(_describe_fields(row["inputs"], "parameters", key.startswith("kr-")))
    record.update(_describe_fields(row["outputs"], "outputs", key.startswith("kr-")))
    if guide:
        if int(guide["position"]) != position:
            raise ValueError("Guide position mismatch for " + key)
        record.update(usage=guide["outcome"], caveat=guide["caveat"],
                      tasks=[task["name"] for task in guide["tasks"]])
    if extra.get("metadata_credit"):
        record["metadataCredit"] = extra["metadata_credit"]
        record["metadataSource"] = _link(extra["metadata_source"])
        record["protocol"] = extra["protocol"]
    return record


def iter_apis():
    """Yield one public record for each visible service, preserving sparse route IDs."""
    report = json.loads((ROOT / "report.json").read_bytes())
    guides = json.loads((ROOT / "pilot-catalog.v1.json").read_bytes())["items"]
    samples = json.loads((ROOT / "requests.json").read_bytes())
    encoded = json.loads((ROOT / "expansion.json").read_bytes())["services"]
    credits = {x["id"]: x for x in json.loads(gzip.decompress(base64.b64decode(encoded)))
               if x.get("metadata_credit")}
    with (ROOT / "Tester-coverage.csv").open(encoding="utf-8-sig", newline="") as stream:
        testers = {r["ID"]: r for r in csv.DictReader(stream)}
    with gzip.open(ROOT / "Searchable-APIs.csv.gz", "rt", encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    summaries = Counter(r["summary"].casefold() for r in rows)
    if len(rows) != report["apis"] or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("API export is stale or has duplicate IDs")
    for row in rows:
        key = row["id"]
        yield _api(row, testers[key], report["topics"], guides.get(key), credits.get(key, {}),
                   summaries[row["summary"].casefold()] > 1, samples.get(key, [{}])[0])


def indexable(record):
    """Require useful standalone information beyond a repeated provider template."""
    if not all(record.get(k) for k in ("title", "provider", "source", "description")):
        return False
    if record.get("reviewed"):
        return True
    description = record["description"].strip()
    if (record["id"].startswith(("in-setu-", "kr-", "world-v3-"))
            or record.get("sharedDescription") or description.endswith(("…", "...", "?"))
            or "github.com/public-apis/public-apis" in record["source"]):
        return False
    words = set(re.findall(r"\w+", description.casefold()))
    words -= set(re.findall(r"\w+", (record["title"] + " " + record["provider"]).casefold()))
    if record.get("endpoint") and record.get("method") and (
            record.get("format") or record.get("parameters") or record.get("outputs")):
        return len(description) >= 34 and len(words) >= 4
    return len(description) >= 78 and len(words) >= 9
