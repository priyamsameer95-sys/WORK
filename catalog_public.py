"""Shared, read-only catalog queries for public search and MCP."""
from copy import deepcopy
from functools import lru_cache
import re
from urllib.parse import parse_qsl, quote, urlencode

from catalog_facts import compact, facts
from catalog_guidance import SITE, acceptable, citation_evidence, clean_source, explain
from catalog_records import VALID_ID, _related_topics
from catalog_search import MAX_QUERY_BYTES, SearchError, search

DEFAULT_LIMIT = 10
KINDS = ("dataset", "api")


def search_http(store, query_string):
    """Validate the compact v1 parameters before opening the catalog."""
    try:
        if (len(query_string) > MAX_QUERY_BYTES
                or re.search(r"%(?![0-9A-Fa-f]{2})", query_string)):
            raise ValueError
        pairs = parse_qsl(query_string, keep_blank_values=True, strict_parsing=True,
                          errors="strict", max_num_fields=6)
    except ValueError as exc:
        raise SearchError(400, "Invalid catalog search parameters.") from exc
    args = dict(pairs)
    if set(args) - {"q", "type", "limit", "country", "format", "cursor"} or len(args) != len(pairs):
        raise SearchError(400, "Use q, type, limit, country, format and cursor at most once each.")
    limit = args.get("limit", str(DEFAULT_LIMIT))
    if not re.fullmatch(r"[1-9][0-9]?", limit):
        raise SearchError(400, "Use an integer limit from 1 to 25.")
    return search_catalog(store, args.get("q"), args.get("type", "all"), int(limit),
                          country=args.get("country"), format=args.get("format"), cursor=args.get("cursor"))


def search_catalog(store, query, type="all", limit=DEFAULT_LIMIT, *, country=None, format=None, cursor=None):
    if (not isinstance(query, str) or not query.strip() or len(query) > 200
            or re.search(r"[\x00-\x1f\x7f\ud800-\udfff]", query)):
        raise SearchError(400, "Use a nonempty search query of up to 200 characters.")
    if type not in ("all", *KINDS):
        raise SearchError(400, "Use type=api, dataset or all.")
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 25:
        raise SearchError(400, "Use an integer limit from 1 to 25.")
    for name, value in (("country", country), ("format", format)):
        if value is not None and (not isinstance(value, str) or not value.strip() or len(value) > 100
                                  or re.search(r"[\x00-\x1f\x7f\ud800-\udfff]", value)):
            raise SearchError(400, f"Use a nonempty {name} up to 100 characters.")
    if cursor is not None and (not isinstance(cursor, str) or not re.fullmatch(r"[A-Za-z0-9_-]{10,160}", cursor)):
        raise SearchError(400, "Invalid catalog search cursor.")
    return deepcopy(_search(store, " ".join(query.split()), type, limit, country, format, cursor))


def _search(store, query, kind, limit, country, format, cursor):
    # v2 projects each selected record into a shorter summary. Capture the full
    # rows as the index resolves them, avoiding another lookup for every result.
    rows = {}

    def remember(row):
        if row is not None:
            rows[row["kind"], row["id"]] = row
        return row

    params = {"q": query, "limit": limit}
    for key, value in (("country", country), ("format", format), ("cursor", cursor)):
        if value is not None:
            params[key] = value
    if kind != "all":
        params["kind"] = kind
    page = search(urlencode(params), store.read_asset,
                  resolve=lambda k, key: remember(store.record(k, key)),
                  resolve_ordinal=lambda n: remember(store.record_at(n)),
                  resolve_identity_ordinal=getattr(store, "ordinal", None))
    results = [{**compact(rows[item["kind"], item["id"]]),
                **{field: item[field] for field in ("coverage_match", "observation_freshness") if field in item}}
               for item in page["items"]]
    return {"query": query, "type": kind, "limit": limit, "count": len(results),
            "total": page["total"], "url": SITE + "/#q=" + quote(query, safe=""),
            "results": results,
            **{key: page[key] for key in ("nextCursor", "matchedQuery", "suggestions") if page.get(key)}}


@lru_cache(maxsize=1)
def _aliases():
    # Reviewed items can retain a historical slug distinct from the stable ID.
    # Use the release's actual directory, never a title guessed from user text.
    return {(item["kind"], item["path"].rsplit("/", 1)[-1]): item["id"]
            for entries in _related_topics().values() for item in entries}


def get_details(store, kind, slug_or_id):
    if kind not in KINDS or not isinstance(slug_or_id, str) or not VALID_ID.fullmatch(slug_or_id):
        raise SearchError(400, "Use a dataset or API slug or ID from the catalog.")
    identity = _aliases().get((kind, slug_or_id), slug_or_id)
    return deepcopy(_details(store, kind, identity))


def _details(store, kind, identity):
    row = store.record(kind, identity)
    if row is None:
        raise SearchError(404, "This slug or ID does not match an active public record.")
    detail = {**compact(row), **facts(row), **citation_evidence(row), "guidance": explain(row)}
    for key in ("country", "catalog", "identifier", "method", "inputNotes", "outputNotes"):
        if acceptable(row.get(key)):
            detail[key] = row[key]
    for key in ("specification", "endpoint", "metadataUrl"):
        if url := clean_source(row.get(key)):
            detail[key] = url
    return detail
