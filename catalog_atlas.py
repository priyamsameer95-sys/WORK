"""Optional Atlas ranking over the existing public search contract.

Only the catalog supplies public records. Atlas chooses their order and adds
source guidance. A cursor always continues with the ranker that issued it.
"""
from datetime import datetime, timezone
from hashlib import sha256
import logging
import re

from catalog_guidance import clean_source
import catalog_search as native
from search_evidence import public_evidence


# Rank a fixed window across page sizes. Counts describe this ranked set,
# never the size of an unfiltered catalog or an internal candidate pool.
WINDOW = 100
CURSOR = re.compile(r"A1_([0-9a-f]{24})_([0-9a-f]{24})_([1-9][0-9]?)")
PUBLIC_FIELDS = ("ranking", "ranker", "semantic_enabled", "contextual_enabled", "answer", "notes",
                 "feedback_scope_loaded")
RESTART = "Ranking changed. Restart this search without its previous cursor."


def _digest(value):
    return sha256(native._json(value)).hexdigest()[:24]


def _strings(values):
    return isinstance(values, list) and all(isinstance(value, str) for value in values)


def _summary(item, row, hit):
    item.update(public_evidence(row))
    for key in ("matchStatus", "scopeNote"):
        if isinstance(hit.get(key), str):
            item[key] = hit[key]
    if _strings(hit.get("unconfirmed")):
        item["unconfirmed"] = hit["unconfirmed"]
    if "feedback_token" in hit:
        item["feedback_token"] = hit["feedback_token"]
    return item


def _item(row, hit, filters, no_key, marker):
    if not row or (row["kind"], row["id"]) != (hit["kind"], hit["id"]):
        raise ValueError("Ranked record is not in the active catalog")
    facets = set(native._facet_keys(row))
    if (any(f"f:{key}:{value}" not in facets for key, value in filters.items())
            or no_key and not facets.intersection(("f:access:keyless", "f:access:open"))):
        raise ValueError("Ranked record outside search filters")
    item = native._result_row(tuple(row.get(key) for key in native.SUMMARY_FIELDS), row["kind"])
    item.update(native._enrich(row, row["kind"]))
    if marker and (evidence := native.lookup_coverage(row["kind"], row["id"])):
        if marker.isdigit():
            item["coverage_match"] = (int(evidence["coverage_start"][:4]) <= int(marker)
                                      <= int(evidence["coverage_end"][:4]))
        else:
            item["observation_freshness"] = native._coverage_freshness(evidence, datetime.now(timezone.utc).date())
    return _summary(item, row, hit)


def _guidance(result):
    answer = result["answer"]
    status = answer["status"]
    if (status not in ("listing", "partial", "abstain")
            or (status == "abstain") != (not result["results"])
            or not isinstance(answer["text"], str) or not _strings(answer["citations"])
            or not _strings(result["notes"]) or not isinstance(result["ranker"], str)):
        raise ValueError("Invalid Atlas guidance")
    diagnostic = {}
    if type(result.get("feedback_scope_loaded")) is bool:
        from search_learning import request
        ctx = request.get()
        if ctx and ctx[1]:
            diagnostic["feedback_scope_loaded"] = result["feedback_scope_loaded"]
    return {"ranking": "atlas", "ranker": result["ranker"], **diagnostic,
            "semantic_enabled": result.get("semantic_enabled") is True,
            "contextual_enabled": result.get("contextual_enabled") is True,
            "notes": result["notes"], "answer": {
                "status": status, "text": answer["text"],
                "citations": [url for url in answer["citations"] if status != "abstain" and clean_source(url)]}}


def _ranked_set(result, kind):
    keys = [(hit["kind"], hit["id"]) for hit in result["results"]]
    if (len(keys) > WINDOW or len(set(keys)) != len(keys)
            or any(k not in native.KINDS or (kind and kind != k) for k, _ in keys)):
        raise ValueError("Invalid ranked result set")
    guidance = _guidance(result)
    # Protect the continuation against index, model and ordering changes.
    version = _digest((result["release"], guidance["ranker"], guidance["semantic_enabled"],
                       guidance["contextual_enabled"], keys))
    apis = sum(k == "api" for k, _ in keys)
    return guidance, version, {"apis": apis, "datasets": len(keys) - apis}


def search(query_string, read_asset, resolve=None, resolve_ordinal=None, resolve_identity_ordinal=None, *, instant=False):
    # Keep the public query grammar and all validation ahead of model work.
    q, terms, no_key, kind, filters, limit, cursor, _ = native._query(query_string)

    if instant:
        if cursor is not None or not terms or any(k not in ("q", "kind") for k,_ in native.parse_qsl(query_string)):
            raise native.SearchError(400, "Supply q and optionally kind.")
        limit = WINDOW

    def original(error=None):
        if error is not None:
            # Exception messages can contain search terms, credentials or paths.
            logging.getLogger(__name__).warning("Atlas unavailable during %s (%s)", phase, type(error).__name__)
            if cursor:
                # Switching engines mid-search would silently skip or repeat rows.
                raise native.SearchError(503, "Ranking unavailable. Retry or restart without a cursor.") from None
        if instant:
            raise native.SearchError(503, "Instant search is temporarily unavailable.")
        return native.search(query_string, read_asset, resolve, resolve_ordinal, resolve_identity_ordinal)

    if cursor is not None and not cursor.startswith("A1_"):
        return original()
    if not terms and cursor is None:
        return original()
    # Punctuation and letter case can matter to Atlas, including in IDs and units.
    scope = _digest((q, kind, filters))
    offset = 0
    previous = None
    if cursor:
        match = CURSOR.fullmatch(cursor)
        if not match or not terms:
            raise native.SearchError(400, "Invalid catalog search cursor.")
        if match[1] != scope:
            raise native.SearchError(400, "Use a cursor with the same search and filters.")
        previous, offset = match[2], int(match[3])

    phase = "initialization"
    try:
        from atlas_runtime import is_enabled, ranked_search
        enabled = is_enabled()
        if enabled:
            phase = "ranking"
            result = ranked_search(q, kind or "all", WINDOW, filters.copy())
            phase = "release check"
            manifest = native._asset(read_asset, native.MANIFEST)
            release = manifest["release"]
            if manifest["version"] != native.VERSION or release != result["release"].split(".", 1)[0]:
                raise ValueError("Ranked snapshot differs from active catalog")
            phase = "result validation"
            from search_learning import prepare
            prepare(result, q, kind, filters, browser=instant)
            guidance, version, counts = _ranked_set(result, kind)
    except Exception as error:
        return original(error)
    if not enabled:
        if cursor:
            raise native.SearchError(409, RESTART)
        return original()
    if cursor and previous != version:
        raise native.SearchError(409, RESTART)
    hits = result["results"]
    if cursor and offset >= len(hits):
        raise native.SearchError(400, "Invalid catalog search cursor.")

    phase = "record lookup"
    marker, _ = native._time_intent(terms)
    items = []
    try:
        for hit in hits[offset:offset + limit]:
            if instant:
                # Atlas reads these public fields from the same immutable catalog.
                # Avoid opening and decompressing up to 100 blocks a second time.
                pos = hit.get("position")
                if type(pos) is not int or pos < 0:
                    raise ValueError("Missing public position")
                link = hit["canonicalUrl"]
                if link.startswith("/") and not link.startswith("//"):
                    link = "https://commonindices.com" + link
                if not link.startswith("https://commonindices.com/"):
                    raise ValueError("Unexpected canonical host")
                row = {k: hit[k] for k in ("id", "kind", "position", "title", "provider") if k in hit}
                row["url"] = link
                # A filter can promote any hit to the first visible card.
                row.update({k: (hit.get(k) or "")[:360] for k in ("country", "topic", "access", "format", "description")})
                items.append(_summary(row, hit, hit))
                continue
            if hit.get("ordinal") is not None and resolve_ordinal and hit["id"] != q:
                row = resolve_ordinal(hit["ordinal"])
            else:
                row = resolve(hit["kind"], hit["id"])
            items.append(_item(row, hit, filters, no_key, marker))
    except Exception as error:
        return original(error)
    end = offset + len(items)
    return {"items": items, "total": len(hits), "counts": counts,
            "nextCursor": f"A1_{scope}_{version}_{end}" if end < len(hits) else None,
            "release": release, "limit": limit, **guidance}
