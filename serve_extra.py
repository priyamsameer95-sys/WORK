"""Translate the approved intake release into discovery_feeds input rows.

The public feed, ordinal search, record locators and private catalog pack must
all consume these same rows. Append APIs *after* the standard sort, then chain
the datasets after the existing iterator. Keep the within-kind order used by
the interactive client. The release path never points at the review archive.
"""

import gzip
import json
import re
from pathlib import Path

from catalog_records import VALID_ID
import math
from ipaddress import ip_address
from urllib.parse import urlsplit, parse_qsl

DOCS_ONLY = "Provider documentation only"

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


def _access(label):
    """Short filter labels. The original details remain in auth and accessNotes."""
    if label.startswith(("Keyless catalogue", "Public GovInfo directory")):
        return "Keyless index"
    if label.startswith(
        ("API key required", "Developer key required", "Congress.gov API key required")
    ):
        return "API key required"
    if "approval required" in label:
        return "Account required"
    if label.startswith(
        (
            "No API key",
            "No token required",
            "No credentials required",
            "No registration or subscription",
            "Public GET without a key",
            "Public sample returned data without an API key",
            "15 requests per minute anonymously",
        )
    ):
        return "No API key required"
    if label.startswith(
        (
            "Public ZIP",
            "Public file download",
            "Public download,",
            "Public website, no sign-in required",
        )
    ):
        return "Open access"
    return label


def publication_rows(expected, *, archive=None, expansion=None):
    """Return rows grouped by kind and updated totals without mutating the base report."""
    if archive is None:
        archive = Path(__file__).resolve().parent / "intake" / "catalog.json.gz"
    released = json.loads(gzip.decompress(Path(archive).read_bytes()))
    if not isinstance(released, list) or not released:
        raise ValueError("Missing intake release")
    if expansion is None:
        expansion = Path(__file__).parent / "expansion.json"
    starts = json.loads(Path(expansion).read_bytes())["stats"]
    positions = {
        k: starts["original"][k] + starts["added"][k] for k in ("apis", "datasets")
    }
    counts = dict(expected["priorCatalog"])
    extra = {"api": [], "dataset": []}
    seen = set()
    for record in released:
        identity = record["id"]
        kind = record["kind"]
        if (
            record.get("status") != "ready"
            or not VALID_ID.fullmatch(identity)
            or not identity.startswith("ci-")
            or identity in seen
        ):
            raise ValueError("Invalid intake record " + identity)
        errors = list(reasons(record))
        if errors:
            raise ValueError(identity + " — " + ", ".join(errors))
        seen.add(identity)
        row = {
            key: value
            for key, value in record.items()
            if key not in {"row", "globalRow", "reason", "status", "topicKey"}
        }
        row["position"] = positions[kind + "s"]
        positions[kind + "s"] += 1
        if row["source"].startswith("http:"):
            # Cite the registry for the directory description. Keep the exact
            # HTTP URL and warning on the read-only reference, never a live tester.
            row["source"] = next(
                e["url"]
                for e in row["evidence"]
                if e["url"] == "https://github.com/datenoio/dataportals-registry"
            )
            row["notes"] = (
                "Registry metadata for "
                + row["registryId"]
                + ". Original endpoint uses HTTP."
            )
            row["listingType"] = "Access reference"
        counts[kind + "s"] += 1
        row["accessNotes"] = row["auth"] = record["access"]
        row["access"] = _access(record["access"])
        row["description"] = record["summary"]
        row["usage"] = " ".join(record["uses"])
        row["caveat"] = record["caution"]
        row["snapshot"] = record["checked"]
        row["specification"] = record["docs"]
        row["parameters"] = record["inputs"]
        if record.get("tags"):
            row["tags"] = ", ".join(record["tags"])
        if record.get("languages"):
            row["language"] = ", ".join(record["languages"])
        if record.get("discovery"):
            row["metadataCredit"] = record["discovery"]
        if kind == "dataset":
            row.update(
                catalog_key="intake",
                catalog=record["provider"],
                category=record["topic"],
            )
        if (
            record["endpoint"].startswith("https://")
            and record["method"] == "GET"
            and record.get("scope") != DOCS_ONLY
            and row["access"] in {"Open access", "Keyless index", "No API key required"}
            and not re.search(r"[{}]", record["endpoint"])
        ):
            row["exampleUrl"] = record["endpoint"]
        extra[kind].append(row)
    if any(counts[k] != expected[k] for k in counts):
        raise ValueError("Unexpected catalog totals")
    return extra, counts


# Expand inside the properties of catalog/schema.json in discovery_feeds.py.
EXTRA_PROPERTIES = {
    **{
        key: {"type": "string"}
        for key in (
            "accessNotes",
            "asOf",
            "auth",
            "caution",
            "check_scope",
            "checked",
            "checkedAt",
            "discovery",
            "last_checked_at",
            "legislativeMapId",
            "ownerType",
            "price",
            "pricing",
            "recovery",
            "region",
            "registryId",
            "reuse_status",
            "scope",
            "snapshotHash",
            "summary",
            "verification",
            "version",
        )
    },
    **{
        key: {"type": "string", "format": "uri"}
        for key in (
            "docs",
            "documentation",
            "layer",
            "license_url",
            "source_url",
        )
    },
    **{
        key: {"type": "array", "items": {"type": "string"}}
        for key in (
            "inputs",
            "languages",
            "licences",
            "steps",
            "uses",
        )
    },
    "apiAvailable": {"type": "boolean"},
    "apiDocumented": {"type": "boolean"},
    "extent": {"type": "integer"},
    "requestBody": {"type": "object"},
    "sample": {"type": "array"},
    "visual": {
        "type": "object",
        "required": ["title", "source", "note", "type"],
        "properties": {
            "type": {"enum": ["bar", "line", "structure"]},
            "source": {"type": "string", "format": "uri"},
        },
    },
    "evidence": {
        "type": "array",
        "items": {"type": "object", "required": ["label", "url"]},
    },
}
