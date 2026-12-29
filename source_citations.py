"""Apply reviewed citation corrections after the catalog assigns stable URLs."""

import json
from pathlib import Path
from urllib.parse import urlsplit

from catalog_guidance import clean_source


SNAPSHOT = Path(__file__).resolve().parent / "source_citations_snapshot.json"
TEXT_FIELDS = {"access", "description", "license", "reuse_status", "source_label", "source_note"}
URL_FIELDS = {"license_url", "source"}


def _check_url(value):
    if not clean_source(value) or not value.startswith("https://"):
        raise ValueError("Expected a public HTTPS citation")
    if urlsplit(value).port not in (None, 443):
        raise ValueError("Unexpected citation port")


def load_corrections():
    corrections = json.loads(SNAPSHOT.read_bytes())
    for identity, entry in corrections.items():
        canonical = entry.get("canonical")
        if (not isinstance(canonical, str) or not canonical.startswith("https://commonindices.com/")
                or set(entry) - (TEXT_FIELDS | URL_FIELDS | {"canonical", "source_references"})):
            raise ValueError(f"Invalid citation correction for {identity}")
        for field in TEXT_FIELDS & entry.keys():
            if not isinstance(entry[field], str) or not entry[field].strip():
                raise ValueError(f"Empty citation field {field} for {identity}")
        for field in URL_FIELDS & entry.keys():
            _check_url(entry[field])
        references = entry.get("source_references", [])
        if not isinstance(references, list) or len(references) > 3:
            raise ValueError(f"Invalid citation references for {identity}")
        for reference in references:
            if (not isinstance(reference, dict) or set(reference) != {"label", "url"}
                    or not isinstance(reference["label"], str) or not reference["label"].strip()):
                raise ValueError(f"Invalid citation reference for {identity}")
            _check_url(reference["url"])
    return corrections


def apply_correction(row, corrections):
    identity = f'{row["kind"]}:{row["id"]}'
    entry = corrections.pop(identity, None)
    if entry is None:
        return row
    if row["canonicalUrl"] != entry["canonical"]:
        raise ValueError(f"Citation correction would change the canonical URL for {identity}")
    return {**row, **{key: value for key, value in entry.items() if key != "canonical"}}
