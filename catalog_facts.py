"""Source facts shared by the rendered catalog, public search and MCP."""
from datetime import date, datetime, timezone
from functools import lru_cache
import json
from pathlib import Path
import re
from typing import Any

from catalog_guidance import acceptable, clean_source, SITE

# Only these adapters read a source modification field (lastModified,
# last_modified, modified or dct:modified). Other dates can describe coverage,
# publication, or a catalog snapshot rather than a modification.
_MODIFIED_SOURCES = {
    "hub", "archive", "fr", "data-gov-uk", "datos-gob-es", "govdata", "gdi-de",
    "data-gv-at", "dati-gov-it", "geocatalogue-fr",
    "plateforme-ouverte-des-donnees-publiques-francaises", "data-gov-ua",
    "nkod-opendata-cz", "zenodo", "idee",
}


_ROOT = Path(__file__).resolve().parent


def _guide_terms() -> dict[str, dict[str, str]]:
    items = json.loads((_ROOT / "pilot-catalog.v1.json").read_bytes())["items"]
    terms = {}
    for item in items.values():
        access = item["access"]
        fields = {"license": item.get("license") or access.get("licence"),
                  "pricing": access.get("cost")}
        supplied = {key: value for key, value in fields.items() if acceptable(value)}
        if supplied:
            terms[item["canonicalUrl"]] = supplied
    return terms


def build_reviewed(private: Path) -> None:
    """Bundle the few documented terms missing from the bulk catalog."""
    private.mkdir(parents=True, exist_ok=True)
    (private / "reviewed.json").write_text(
        json.dumps(_guide_terms(), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    _reviewed_terms.cache_clear()


@lru_cache(maxsize=1)
def _reviewed_terms() -> dict[str, dict[str, str]]:
    path = _ROOT / "catalog_runtime" / "reviewed.json"
    if path.is_file():
        return json.loads(path.read_bytes())
    # The full guide catalog is available in an unbuilt development checkout.
    return _guide_terms()


def modified(record: dict) -> str | None:
    if record["kind"] != "dataset" or record.get("catalog_key") not in _MODIFIED_SOURCES:
        return None
    try:
        when = date.fromisoformat(record.get("date", ""))
        snapshot = date.fromisoformat(record.get("snapshot", ""))
    except (ValueError, TypeError):
        return None
    return when.isoformat() if when <= snapshot <= datetime.now(timezone.utc).date() else None


def evidence_date(value: object, *, timestamp: bool = False) -> str | None:
    """Keep only explicit valid source dates, retaining the supplied precision."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    try:
        if re.fullmatch(r"\d{4}", value):
            date(int(value), 1, 1)
        elif re.fullmatch(r"\d{4}-\d{2}", value):
            date.fromisoformat(value + "-01")
        elif re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            date.fromisoformat(value)
        elif timestamp:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                return None
        else:
            return None
    except (TypeError, ValueError, OverflowError):
        return None
    return value


def facts(record: dict, *, health: dict | None = None) -> dict[str, str]:
    from source_health import lookup
    access = record.get("access")
    reviewed = access if isinstance(access, dict) else {}
    path = record.get("canonicalUrl", "").removeprefix(SITE)
    terms = _reviewed_terms().get(path, {}) if not reviewed and path.startswith("/items/") else {}
    if health is None:
        health = lookup(record["kind"], record["id"])
    from source_coverage import lookup_coverage
    coverage = lookup_coverage(record["kind"], record["id"])
    # A free key or keyless catalog index says nothing about usage fees.
    fields = {
        "source_url": clean_source(record.get("source")),
        "auth": reviewed.get("label", access),
        "pricing": reviewed.get("cost") or terms.get("pricing"),
        "license": record.get("license") or reviewed.get("licence") or terms.get("license"),
        "license_url": clean_source(record.get("license_url")),
        "reuse_status": record.get("reuse_status"),
        "coverage_start": evidence_date(coverage.get("coverage_start") or record.get("coverage_start")),
        "coverage_end": evidence_date(coverage.get("coverage_end") or record.get("coverage_end")),
        "coverage_source_url": clean_source(coverage.get("coverage_source_url")),
        "published_at": evidence_date(record.get("published_at")),
        "last_checked_at": evidence_date(health.get("last_checked_at"), timestamp=True),
        "last_verified_at": evidence_date(health.get("last_verified_at"), timestamp=True),
        "source_status": health.get("source_status"),
        "check_scope": health.get("check_scope"),
        "format": record.get("format"),
        "protocol": record.get("protocol"),
        "updated_at": modified(record),
        "provider": record.get("provider"),
        "topic": record.get("topic"),
        "record_date": record.get("date"),
        "snapshot": record.get("snapshot"),
        "verified": record.get("verified"),
        "status": record.get("maintenance"),
    }
    if fields["updated_at"]:
        fields.pop("record_date")
    result = {key: value.strip() for key, value in fields.items() if acceptable(value)}
    # Do not infer reuse rights from free access or an absent license.
    if "reuse_status" not in result:
        result["reuse_status"] = "unknown"
    return result


def details_entity(record: dict) -> dict[str, Any]:
    dataset = record["kind"] == "dataset"
    values = facts(record)
    row: dict[str, Any] = {
        "@type": "Dataset" if dataset else "WebAPI",
        "name": record["title"],
        "identifier": record.get("identifier") or record["id"],
        "description": summary(record),
    }
    if dataset:
        row["includedInDataCatalog"] = {"@type": "DataCatalog", "name": "Common Indices", "url": SITE + "/directory"}
        if "source_url" in values:
            row["isBasedOn"] = values["source_url"]
        if "license" in values:
            license_name = values["license"]
            row["license"] = values.get("license_url") or clean_source(license_name) or {
                "@type": "CreativeWork", "name": license_name,
            }
        if "updated_at" in values:
            row["dateModified"] = values["updated_at"]
        if "provider" in values:
            # Provider may be the hosting catalog, not the dataset's author.
            row["creditText"] = values["provider"]
        if acceptable(record.get("creator")):
            row["creator"] = {"name": record["creator"]}
        keywords = [values["topic"]] if "topic" in values else []
        for key in ("tags", "task", "modality"):
            keywords.extend(t.strip() for t in (record.get(key) or "").split(",") if acceptable(t))
        if keywords:
            row["keywords"] = list(dict.fromkeys(keywords))
        if "format" in values:
            row["encodingFormat"] = values["format"]
            # The current adapters supply formats, not verified file URLs.
            # Keep the format on Dataset instead of advertising an incomplete
            # DataDownload. A provider landing page or metadata API is not a
            # contentUrl; add distribution only when an adapter supplies an
            # actual downloadable resource with its source evidence.
    else:
        if "source_url" in values:
            row["documentation"] = values["source_url"]
        if "provider" in values:
            row["provider"] = {"name": values["provider"]}
        if "topic" in values:
            row["category"] = values["topic"]
        if "license" in values:
            row["termsOfService"] = values["license"]
        if values.get("pricing") == "Free":
            row["offers"] = {"@type": "Offer", "price": 0}
        elif "pricing" in values:
            row["termsOfService"] = " · ".join(filter(None, [row.get("termsOfService"), values["pricing"]]))
    return row


def compact(record: dict) -> dict[str, str]:
    url = record["canonicalUrl"]
    if url.startswith("/") and not url.startswith("//"):
        url = SITE + url
    if not url.startswith(SITE + "/"):
        raise ValueError("Expected a Common Indices record URL")
    values = facts(record)
    text = " ".join(summary(record).split())
    if len(text) > 320:
        text = (text[:319].rsplit(" ", 1)[0] or text[:319]).rstrip(" ,.;") + "…"
    return {"id": record["id"], "type": record["kind"], "kind": record["kind"], "title": record["title"],
            "summary": text, "url": url,
            **{key: values[key] for key in ("source_url", "format", "protocol", "auth", "license",
                                            "pricing", "updated_at", "license_url", "reuse_status",
                                            "coverage_start", "coverage_end", "coverage_source_url", "published_at",
                                            "last_checked_at", "last_verified_at", "source_status",
                                            "check_scope") if key in values}}


def summary(record: dict) -> str:
    if record.get("description"):
        return record["description"]
    if record["kind"] == "dataset":
        return dataset_summary(record)
    return f'API reference from {record["provider"]}.'


def dataset_summary(r: dict) -> str:
    """Summarize supplied metadata without inferring coverage, rights or availability."""
    title = f'“{r["title"]}”'
    provider = r["provider"]
    catalog = r.get("catalog")
    if r.get("catalog_key") == "archive":
        intro = f'The Google Dataset Search archive credits {provider} for {title}.'
    elif catalog and catalog != provider and not catalog.startswith("data.europa.eu · "):
        intro = f'{catalog} lists {title} from {provider}.'
    else:
        intro = f'{title} is a dataset from {provider}.'

    # Prefer details that help readers decide whether to follow the source.
    facts = [intro]
    if r.get("format") not in (None, "", "Check access", "Other or unconfirmed"):
        formats = re.sub(r",(?=\S)", ", ", r["format"])
        facts.append(f"Reported formats include {formats}.")
    if r.get("task"):
        tasks = re.sub(r",(?=\S)", ", ", r["task"].replace("-", " ").replace("_", " "))
        facts.append(f'The source tags this dataset for {tasks}.')
    elif r.get("access") == "API key for records":
        facts.append("You need an API key to retrieve records.")
    elif r.get("catalog_key") == "archive" and r.get("identifier"):
        facts.append(f'Find the source using DOI {r["identifier"]}.')
    elif r.get("catalog_key") == "wb" and r.get("identifier"):
        # The source identifier can include the database number before the code.
        code = r["identifier"].rsplit(" / ", 1)[-1]
        facts.append(f'Use indicator code {code} to look up the series.')
    elif r.get("topic") and len(facts) == 1:
        facts.append(f'Common Indices groups it under {r["topic"]}.')
    return " ".join(facts)
