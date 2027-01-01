"""Read-only record and stored health lookups shared by REST and MCP."""
from urllib.parse import parse_qsl

from catalog_facts import compact, facts
from catalog_guidance import clean_source
from catalog_records import VALID_ID
from catalog_search import SearchError

PREFIX = {"api": "api_", "dataset": "ds_"}
ALIASES = ("kind", "type", "record_type")


def requested_kind(args, *, allow_all=False):
    kinds = [args[name] for name in ALIASES if name in args]
    if not kinds:
        return None
    if any(not isinstance(value, str) or (value not in PREFIX and not (allow_all and value == "all"))
           for value in kinds):
        raise SearchError(400, "Invalid record kind.")
    if len(set(kinds)) != 1:
        raise SearchError(400, "Conflicting record kinds.")
    return kinds[0]


def http_record(store, identity, query):
    try:
        pairs = parse_qsl(query, strict_parsing=True, keep_blank_values=True,
                          max_num_fields=2, errors="strict")
    except ValueError as exc:
        raise SearchError(400, "Use one optional kind parameter.") from exc
    # Vercel also forwards the named :id capture alongside the _record marker.
    # It may repeat the path's identity, but must never select another record.
    fields = dict(pairs)
    if (len(fields) != len(pairs) or fields.pop("id", identity) != identity
            or fields.keys() - {"kind"}):
        raise SearchError(400, "Supply an id and optionally kind=api or kind=dataset.")
    return read_record(store, {"id": identity, **fields})


def resolve(store, identity, kind):
    if not isinstance(identity, str) or len(identity) > 204:
        raise SearchError(400, "Use a record id returned by search.")
    for name, prefix in PREFIX.items():
        if identity.startswith(prefix):
            if kind and kind != name:
                raise SearchError(400, "Conflicting record kinds.")
            kind, identity = name, identity[len(prefix):]
            break
    if not VALID_ID.fullmatch(identity):
        raise SearchError(400, "Use a record id returned by search.")
    # No case folding or fuzzy matches. An untyped collision needs an explicit kind.
    matches = [row for name in ([kind] if kind else PREFIX) if (row := store.record(name, identity))]
    if not matches:
        raise SearchError(404, "This id does not match an active record.")
    if len(matches) > 1:
        raise SearchError(409, "Supply kind=api or kind=dataset for this id.")
    return matches[0]


def read_record(store, args, *, health_only=False):
    from search_evidence import public_evidence
    if "id" not in args or set(args).difference(("id", *ALIASES)):
        raise SearchError(400, "Supply an id and optionally the record kind.")
    row = resolve(store, args["id"], requested_kind(args))
    coverage = public_evidence(row)
    values = facts(row)
    kind = row["kind"]
    details = {"id": PREFIX[kind] + row["id"], "kind": kind,
               "health": coverage.get("health_status") or values.get("source_status") or "unverified",
               "tier": coverage.get("verification_tier") or "stub",
               "source_url": coverage.get("source_url")}
    if health_only:
        return {**details, "checked_at": values.get("last_checked_at"),
                "scope": values.get("check_scope"), "live": False}
    hit = compact(row)
    publisher = row.get("provider") or ""
    title = row["title"]
    link = details["source_url"] or hit["url"]
    citation = ". ".join(part for part in (publisher, title, link) if part)
    details.update(name=title, publisher=publisher, citation=citation, url=hit["url"],
                   auth=coverage.get("auth_type") or values.get("auth") or "unverified",
                   summary=hit["summary"], license=values.get("license"), executed=False)
    first, last = coverage.get("obs_start"), coverage.get("obs_end")
    details["obs_range"] = [first, last] if first and last else None
    for key in ("accessNote", "coverageNote", "reuseNote", "actionLabel", "actionUrl"):
        if coverage.get(key):
            details[key] = coverage[key]
    if kind == "api" and (endpoint := clean_source(row.get("endpoint"))):
        details["endpoints"] = [endpoint]
        if (row["id"] == "water-001" and endpoint == "https://nwdp.nwic.gov.in/api/3/action/datastore_search"
                and clean_source(row.get("exampleUrl")).startswith(endpoint + "?")):
            fields = dict(parse_qsl(row["exampleUrl"].split("?", 1)[1]))
            if fields.get("resource_id"):
                details["sample_params"] = {"resource_id": fields["resource_id"], "limit": "1", "q": "Rajasthan"}
                details.setdefault("coverageNote", "Rajasthan is available. Five complete years have not been verified.")
    return details


def agent_results(page):
    """Give query + kind clients the typed IDs used by the hosted agent examples."""
    picked = []
    for hit in page["results"]:
        kind = hit["kind"]
        first, last = hit.get("obs_start"), hit.get("obs_end")
        item = {"id": PREFIX[kind] + hit["id"], "kind": kind, "name": hit["title"],
                "publisher": hit.get("provider"), "summary": hit["summary"],
                "obs_range": [first, last] if first and last else None,
                "source_url": hit.get("source_url"), "url": hit["url"],
                "auth": hit.get("auth_type") or hit.get("auth") or "unverified",
                "health": hit.get("health_status") or hit.get("source_status") or "unverified",
                "tier": hit.get("verification_tier") or "stub", "license": hit.get("license")}
        for field in ("matchStatus", "scopeNote", "unconfirmed", "feedback_token"):
            if field in hit:
                item[field] = hit[field]
        picked.append(item)
    return {"count": len(picked), "total": page["total"], "results": picked}
