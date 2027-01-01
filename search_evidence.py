"""Project public search cards from catalogue rows or Atlas hits, using local evidence only."""
import re
from urllib.parse import unquote, urlsplit

from catalog_facts import facts
from catalog_guidance import acceptable, clean_source
from catalog_search import ACCESS, _fold
from source_coverage import _period_end, _period_start


# Editorial copy from the reviewed guides. The links are built from the
# current guide's task list, never from a fixed search position.
GUIDES = {
    "community-0": ("temperature", "Inspect forecast request",
                    "No key for the public noncommercial service. Request limits apply.",
                    "Forecast for the selected location and time."),
    "community-3": ("title", "Inspect book search", "Public catalogue search. Check borrowing rights separately.",
                    "Check the edition before citing a publication date."),
    "community-8": ("map", "Inspect earthquake feed", "No API key for this feed.",
                    "Rolling feed. Automatic reports may change."),
    "water-001": ("well", "Inspect Rajasthan records", "No API key for this lookup. Select a district or well.",
                  "Rajasthan is available. Five complete years have not been verified."),
    "water-004": ("turbidity", "Inspect water quality", "No API key for this lookup.",
                  "Temperature and turbidity only. Check the station, date and unit."),
    "api-0034": ("", "View key requirements", "A provider API key is required for market records.",
                 "Check market, grade, unit and arrival date."),
    "sat-ndvi:MOD13Q1": ("greenness", "Inspect vegetation request",
                         "Public subset request. Check quality flags before use.",
                         "A pixel can span multiple fields. The index alone cannot establish crop yield."),
    "sat-3simg_l2b_cmk:3SIMG_L2B_CMK": ("find", "Inspect file metadata",
                         "Public metadata only. File downloads require approved MOSDAC credentials.",
                         "Check the observation window in UTC before choosing a file."),
}

# Keep editorial advice bound to the source it describes, even if an ID moves.
_GUIDE_HOSTS = {
    "community-0": "open-meteo.com", "community-3": "openlibrary.org",
    "community-8": "earthquake.usgs.gov", "water-001": "nwdp.nwic.gov.in",
    "water-004": "nwdp.nwic.gov.in", "api-0034": "data.gov.in",
    "sat-ndvi:MOD13Q1": "daac.ornl.gov", "sat-3simg_l2b_cmk:3SIMG_L2B_CMK": "mosdac.gov.in",
}
# Recognize only explicit identifiers, never infer a license from a URL or free access.
_SPDX = {key.lower(): key for key in (
    "MIT", "Apache-2.0", "CC-BY-4.0", "CC0-1.0", "CC-BY-SA-4.0", "CC-BY-NC-4.0",
    "CC-BY-NC-SA-4.0", "CC-BY-ND-4.0", "CC-BY-NC-ND-4.0", "BSD-2-Clause", "BSD-3-Clause",
)}
_PROTOCOLS = {"OGC API Features", "ArcGIS REST", "CKAN Action API"}
_PRIVATE = re.compile(
    r'[\x00-\x1f\x7f<>"\\{}]|://.*://|/(?:token|keys?|secret|session|password)(?:/|=)|'
    r'[?&#;](?:[\w.-]*(?:key|token|auth|secret|passw\w*|signature|session|credential|cookie)|sig|redirect|callback|url)=',
    re.I)


def _auth(label):
    key = _fold(label)
    if key.startswith("free api key"):
        return "free_api_key"
    if key.startswith("oauth"):
        return "oauth"
    if key == "bearer token required":
        return "bearer"
    if key == "account required":
        return "account"
    return {"index": "metadata_only", "keyless": "none", "open": "none",
            "key": "api_key"}.get(ACCESS.get(key), "unverified")


def _dates(values):
    first, last = values.get("coverage_start"), values.get("coverage_end")
    try:
        if _period_start(first) <= _period_end(last):
            return first, last
    except ValueError:
        pass
    return None, None


def _actions(row, host, result, license_name):
    source = result["source_url"]
    identity = row["id"]
    api = row["kind"] == "api"
    position = row.get("position")
    local = ""
    if type(position) is int and position >= 0:
        local = f"/#view={'s' if api else 'd'}&id={position}"
    guide = GUIDES.get(identity) if _GUIDE_HOSTS.get(identity) == host else None
    if guide or host in ("open-meteo.com", "nhpgw.wb.gov.in"):
        result.update(sourceRole="publisher", originalUrl=source)
        publisher = "Open-Meteo" if host == "open-meteo.com" else row.get("provider")
        if acceptable(publisher):
            result["originalPublisher"] = publisher
    elif host in ("github.com", "huggingface.co"):
        result["sourceRole"] = "repository"
    else:
        result["sourceRole"] = "listing"

    label, target = ("Open API reference" if api else "View file listing"), source
    if guide:
        task, action, access, coverage = guide
        result.update(accessNote=access, coverageNote=coverage,
                      reuseNote=license_name or "Check reuse terms with the provider.")
        if task and local:
            label, target = action, local + "&task=" + task
        elif not task:
            label = action
    elif host == "github.com":
        label = "Open repository"
    elif not api and host == "huggingface.co":
        label = "Open on Hugging Face"
        result.update(accessNote="Public listing. Check the repository for file access.",
                      coverageNote="Check the dataset card for collection dates and splits.")
    elif not api and host == "doi.org":
        label = "Follow DOI"
        result.update(accessNote="The DOI leads to the source record. Check file access there.",
                      coverageNote="Confirm the edition and observation dates on the source record.")
    elif result["auth_type"] in ("api_key", "free_api_key", "account", "oauth", "bearer"):
        label = "View access requirements"
    elif api and local and result["auth_type"] == "metadata_only" and result["verification_tier"] == "spec_backed":
        label, target = "Inspect metadata request", local + "&section=request"
    elif api and local and (row.get("previewControls") or row.get("hasPreviewControls") is True):
        label, target = "Edit preview inputs", local + "&section=request"
    result.update(actionLabel=label, actionUrl=target)


def public_evidence(row):
    """Return public notes and filters only. No packed-record reads or live checks.

    Atlas cards retain a small evidence dictionary. Feed rows can instead have
    a list of citations in that field. Recheck the age of stored health evidence
    at request time, including for hits from the immutable topic snapshots.
    """
    evidence = row.get("evidence")
    fields = ("license", "protocol", "coverage_start", "coverage_end", "source_url")
    nested = {key: evidence[key] for key in fields if key in evidence} if isinstance(evidence, dict) else {}
    source = row.get("source") or row.get("source_url") or nested.get("source_url")
    if not clean_source(source) or _PRIVATE.search(unquote(unquote(source))):
        source = ""
    values = facts({**nested, **row, "source": source})
    first, last = _dates(values)
    tier = "stub"
    if values.get("check_scope") == "api_sample" and values.get("last_verified_at"):
        tier = "observed"
    elif source and row["kind"] == "api" and values.get("protocol") in _PROTOCOLS:
        tier = "spec_backed"
    auth = values.get("auth", "")
    auth_type = _auth(auth)
    access = auth.rstrip(".") + "." if auth else "Confirm access with the provider."
    if auth_type == "metadata_only":
        access = "The index is public. Individual resources may require credentials."
    elif auth_type == "api_key" and row["kind"] == "api":
        access = "A provider API key is required."
    license_name = values.get("license", "")
    result = {"verification_tier": tier, "health_status": values.get("source_status", "unverified"),
              "auth_type": auth_type, "accessNote": access, "spdx": _SPDX.get(license_name.lower()),
              "obs_start": first, "obs_end": last}
    if license_name:
        result["reuseNote"] = license_name if row["kind"] == "api" else "Listed license · " + license_name
    if source:
        host = urlsplit(source).hostname
        result.update(source_url=source, sourceHost=host)
        _actions(row, host, result, license_name)
    return result
