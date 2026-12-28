"""Resolve the two inventories against a pinned site snapshot, then partition for review.
Run with a directory containing the source-specific evidence and deduplication reports.
The preview reads only the release file. No raw response or crosswalk is a browser asset.
"""

import argparse
import csv
import gzip
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl
from ipaddress import ip_address

if __package__:
    from .recheck import decisions
    from .review_notes import annotate, edit
else:
    from recheck import decisions
    from review_notes import annotate, edit

HERE = Path(__file__).resolve().parent
FIRST_USES = json.loads((HERE / "use_cases.json").read_text(encoding="utf-8"))
TOPICS = {
    v[0].casefold(): k
    for k, v in json.loads(
        (HERE.parent / "source/journey/topics.json").read_bytes()
    ).items()
}
REQUIRED = (
    "title",
    "provider",
    "country",
    "topic",
    "summary",
    "method",
    "format",
    "access",
    "price",
    "license",
    "asOf",
    "caution",
    "verification",
    "checked",
    "id",
    "protocol",
)


def link(s):
    if not isinstance(s, str) or re.search(r'[\x00-\x20<>"\\]', s):
        return False
    try:
        p = urlsplit(s)
        host = p.hostname or ""
        if (
            p.scheme not in ("http", "https")
            or "." not in host
            or p.username is not None
            or p.password is not None
        ):
            return False
        if host.endswith((".local", ".internal", ".localhost")) or any(
            re.search("token|api.?key|secret|password|signature", a, re.I)
            for a, b in parse_qsl(p.query)
        ):
            return False
        try:
            return ip_address(host).is_global
        except ValueError:
            return not host.replace(".", "").isdigit()
    except ValueError:
        return False


def reasons(r):
    missing = [
        k
        for k in REQUIRED
        if not isinstance(r.get(k), str)
        or r[k].strip().casefold() in {"", "n/a", "unknown", "none", "check access"}
    ]
    if missing:
        yield "Missing metadata for " + ", ".join(missing)
    if r.get("kind") not in ("api", "dataset"):
        yield "No distinct API or dataset"
    for k in ("uses", "steps", "inputs", "outputs"):
        vals = r.get(k)
        if (
            not isinstance(vals, list)
            or any(not isinstance(a, str) or not a.strip() for a in vals)
            or len(set(vals)) < (2 if k == "uses" else 1)
        ):
            yield "Incomplete " + k
    v = r.get("visual") or {}
    if not v.get("title") or not v.get("note") or not link(v.get("source")):
        yield "Missing visual attribution"
    points = v.get("points", [])
    if v.get("type") == "structure":
        if not v.get("items") or not all(
            len(p) == 2 and all(str(a).strip() for a in p) for p in v["items"]
        ):
            yield "Missing field examples"
    elif v.get("type") in ("bar", "line"):
        if (
            not v.get("unit")
            or len(points) < (2 if v["type"] == "line" else 1)
            or any(
                len(p) != 2
                or not str(p[0]).strip()
                or not isinstance(p[1], (float, int))
                or not math.isfinite(p[1])
                for p in points
            )
        ):
            yield "Invalid chart data"
    else:
        yield "Missing visualization"
    for k in ("source", "docs", "endpoint"):
        if not link(r.get(k)):
            yield "Invalid " + k + " link"
    if not r.get("evidence") or not all(
        e.get("label") and link(e.get("url")) for e in r["evidence"]
    ):
        yield "Missing evidence"


def read(path):
    return json.loads(path.read_bytes()) if path.is_file() else {}


def archive(name, data):
    raw = json.dumps(
        data, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode()
    (HERE / name).write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))


def normalize(r, row, i, names):
    r = dict(r)
    if str(i - 568) in names:
        original = r.get("provider")
        r.update(names[str(i - 568)])
        if original:
            for k in ["uses", "steps"]:
                if k in r:
                    r[k] = [s.replace(original, r["provider"]) for s in r[k]]
        if i == 628:
            r["ownerType"] = "Private company"
    for k, x in [
        ("title", "name"),
        ("provider", "provider"),
        ("country", "geography"),
        ("topic", "topic"),
        ("source", "provider_or_resource_url"),
        ("docs", "documentation_or_terms_url"),
        ("endpoint", "api_endpoint_url"),
        ("summary", "description"),
    ]:
        r[k] = r.get(k) or row[x]
    r["row"] = i
    r["globalRow"] = i - 568 if i > 568 else None
    if r.get("registryId"):
        sid = r["registryId"]
    elif row["type"] == "Official Malaysia dataset":
        sid = "my-" + r.get("identifier", str(i))
    else:
        sid = hashlib.sha256(
            (row["name"] + "|" + row["provider_or_resource_url"]).encode()
        ).hexdigest()[:15]
    r["id"] = "ci-" + sid
    r["topicKey"] = TOPICS.get(r["topic"].casefold(), "data")
    edit(r)
    if r.get("status") == "ready":
        if r["id"] in FIRST_USES:
            r["uses"] = [FIRST_USES[r["id"]], *r["uses"][1:]]
        if r.get("protocol") == "PxWeb API v1" and r["summary"].startswith(
            "Browse 1 entries "
        ):
            r["summary"] = (
                "The table directory has one starting point, "
                + r["summary"].split("starting with ")[-1]
            )
            r["visual"]["note"] = "The provider lists one entry at this path."
        if i == 895:
            r["summary"] = (
                "Inspect the resource listed for the Moreno Valley Ledger Dataset for OE."
            )
            r["visual"]["note"] = "The query returned one matching dataset."
        r["checked"] = str(r.get("checked") or r.get("checkedAt") or "2026-12-28")[:10]
        if row["type"] == "Official Malaysia dataset":
            r["protocol"] = (
                "Malaysia OpenAPI"
                if "api.data.gov.my/" in r["endpoint"]
                else "File download"
            )
        if r.get("verification") == "Metadata received without credentials":
            r["verification"] = (
                "The catalog returned metadata without credentials. Access to the underlying data was not tested."
            )
        if r["endpoint"].startswith("http:"):
            r["caution"] += " The provider link uses HTTP. Do not send credentials."
        r["protocol"] = r.get("protocol") or (
            "HTTP API"
            if r["kind"] == "api" or r.get("apiAvailable")
            else "File or collection"
        )
        if r.get("scope") == "Catalog metadata only":
            r["price"] = (
                "No billing account was used for the index. Fees and quotas for individual resources vary by provider."
            )
            if not r.get("licences"):
                r["license"] = (
                    "No catalog-wide license confirmed. Check the terms on each linked resource before reuse."
                )
        if r.get("registryId"):
            r["evidence"].append(
                {
                    "label": "Registry metadata license · CC BY 4.0",
                    "url": "https://creativecommons.org/licenses/by/4.0/",
                }
            )
        r["inputNotes"] = " · ".join(r.get("inputs", []))
        r["outputNotes"] = " · ".join(r.get("outputs", []))
        r["description"] = r["summary"]
        r["snapshot"] = r["checked"]
        r["specification"] = r["docs"]
        r["identifier"] = r.get("identifier") or r.get("registryId") or r["id"]
        r["pricing"] = r["price"]
        r["reuse_status"] = (
            "Check resource terms" if not r.get("license_url") else "See license"
        )
        if "CC BY 4.0" in r["license"] and row["type"] == "Official Malaysia dataset":
            r["license_url"] = "https://creativecommons.org/licenses/by/4.0/"
            r["reuse_status"] = "Attribution required"
        r["parameters"] = r["inputs"]
        r["caveat"] = r["caution"]
        r["usage"] = " ".join(r["uses"])
        r["check_scope"] = r.get("verification")
        r["auth"] = r["access"]
        r["source_url"] = r["source"]
        r["documentation"] = r["docs"]
        r["last_checked_at"] = r.get("checkedAt") or r["checked"]
    return r


def prepare(work, downloads, partial=False):
    with (downloads / "Common_Indices_Reddit_Data_Sources.csv").open(
        encoding="utf-8-sig"
    ) as f:
        rows = list(csv.DictReader(f))
    with (downloads / "Common_Indices_2000_Global_API_Candidates.csv").open(
        encoding="utf-8-sig"
    ) as f:
        other = list(csv.DictReader(f))
    if (
        len(rows) != 2568
        or len(other) != 2000
        or not all(
            all(rows[568 + j][k] == val for k, val in r.items())
            for j, r in enumerate(other)
        )
    ):
        raise ValueError("Intake differs from the reconciled source files")
    records = {}
    for file in (
        "global/records.json",
        "civic/records.json",
        "malaysia/records.json",
        "dedup/recovered.json",
    ):
        records.update(read(work / file))
    for key, patch in read(work / "dedup/held_updates.json").items():
        if records[key]["status"] == "hold":
            records[key].update(patch)
    for key, url in read(work / "dedup/name_sources.json").items():
        match = records.get(str(int(key) + 568))
        if match and link(url):
            match.setdefault("evidence", []).append(
                dict(label="Publisher identity", url=url)
            )
    if not partial and set(records) != set(map(str, range(1, len(rows) + 1))):
        raise ValueError("Missing source assessments")
    matches = read(work / "dedup/matches.json")
    names = read(work / "dedup/names.json")
    accepted, held = decisions(work)
    release = []
    audit = []
    endpoints = {}
    conflicts = []
    for i, row in enumerate(rows, 1):
        r = normalize(records.get(str(i), {}), row, i, names)
        m = matches[str(i)]
        if str(i) in accepted:
            if m["status"] not in ("new", "review") or r["status"] != "hold":
                raise ValueError(f"Recheck cannot replace retained record {i}")
            r = normalize(accepted[str(i)], row, i, {})
            m = {"status": "new"}
        elif str(i) in held:
            r["reason"] = held[str(i)]
        if m["status"] != "new":
            r.update(
                status="hold" if m["status"] == "review" else m["status"],
                reason=m["reason"],
                existing=m.get("existing", []),
                keep=m.get("keep"),
            )
        elif r.get("status") == "ready":
            bad = list(reasons(r))
            if bad:
                r.update(status="hold", reason=" · ".join(bad))
                conflicts.append((i, bad))
            elif r["endpoint"] in endpoints:
                keep = endpoints[r["endpoint"]]
                if r["title"] == keep["title"]:
                    r.update(
                        status="internal",
                        reason="Same title and operation.",
                        keep=keep["row"],
                    )
                else:
                    conflicts.append((i, "Shared path with " + str(keep["row"])))
        elif "status" not in r:
            r.update(status="hold", reason="Research pending")
        if r.get("status") == "ready":
            endpoints[r["endpoint"]] = r
            release.append(r)
        audit.append(r)
    order = [
        569,
        2566,
        592,
        2565,
        2564,
        1083,
        646,
        2568,
        409,
        323,
        206,
        269,
        155,
        403,
        435,
        442,
    ]
    release.sort(
        key=lambda r: order.index(r["row"]) if r["row"] in order else 100 + r["row"]
    )
    # Append changes to preserve the first review's numeric routes.
    features = [2068, 527, 762, 547, 2203, 934, 568, 1509, 132]
    release.sort(
        key=lambda r: (
            bool(r.get("recovery")),
            features.index(r["row"]) if r["row"] in features else len(features),
        )
    )
    if set(held) != {str(r["row"]) for r in audit if r["status"] == "hold"}:
        raise ValueError(f"Hold mismatch {conflicts!r}")
    assert len({r["id"] for r in release}) == len(release)
    for row in audit:
        annotate(row)
    archive("catalog.json.gz", release)
    archive("review.json.gz", [r for r in audit if r["status"] != "ready"])
    print(
        "Decisions",
        Counter(r["status"] for r in audit),
        "Kinds",
        Counter(r["kind"] for r in release),
        "Visuals",
        Counter(r["visual"]["type"] for r in release),
        "Conflicts",
        conflicts[:60],
    )
    return release, audit


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("work", type=Path)
    ap.add_argument("--downloads", type=Path, default=Path.home() / "Downloads")
    ap.add_argument("--partial", action="store_true")
    a = ap.parse_args()
    prepare(a.work, a.downloads, a.partial)
