"""Release-built catalog search shared by localhost and the hosted API.

Only matching posting lists and result pages are opened by a search request.
The immutable asset namespace binds every cursor to one build of the index.
"""
from array import array
from base64 import b64decode, b64encode, urlsafe_b64encode
from bisect import bisect_left, bisect_right
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import gzip
import lzma
from hashlib import blake2b, sha256
from heapq import merge
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unicodedata
from urllib.parse import parse_qsl
from datetime import date, datetime, timedelta, timezone
from source_health import lookup, rank_status, read_snapshot
from source_coverage import reviewed_coverage, lookup_coverage, _period_start, _period_end


MANIFEST = "catalog/search/index.json"
VERSION = 2
# Only this transition preserves every ordinal and search key except the
# access facet of UK Companies House (community-1579). Other releases expire.
PREVIOUS_RELEASE = "18d546cff24814c56ad715ed"
CORRECTED_RELEASE = "d213b9a719f462d3dd489759"
COMPANIES_HOUSE_ORDINAL = 1152
ROW_BLOCK = 1024
TERM_BUCKETS = 512
MAX_QUERY_BYTES = 4096
MAX_ASSET_TEXT = 32 * 1024 * 1024
MAX_XZ_MEMORY = 64 * 1024 * 1024
SUMMARY_FIELDS = (
    "id", "position", "title", "provider", "topic", "country", "format",
    "access", "canonicalUrl", "metadataUrl", "identifier",
)
TEXT_FIELDS = (
    "id", "identifier", "provider", "catalog", "country", "topic", "category",
    "tags", "description", "tasks", "format", "protocol", "parameters", "outputs",
    "usage", "inputNotes", "outputNotes", "modality", "language", "task",
    "license", "frequency",
)
FACETS = ("country", "topic", "provider", "format", "access")
KINDS = ("api", "dataset")
STOP_WORDS = frozenset(
    "a an and api apis are at by can dataset datasets for from how in is of on or the to use using with".split()
)
NO_KEY = re.compile(r"\b(?:no (?:api )?keys?(?: required)?|without (?:an? )?(?:api )?keys?|keyless(?![ -]index\b))\b",
                    re.I)
DATASET_ID = re.compile(r"[0-9a-f]{24}", re.I)
API_ID = re.compile(r"[a-z0-9_][a-z0-9_.:-]{1,94}", re.I)
FORMAT_DELIMITER = re.compile(r"\s*(?:[,;+|/]|\band\b)\s*", re.I)
ASCII_WORD = re.compile(r"[a-z0-9]+")
ACCESS = {
    "no api key required": "keyless",
    "no api key": "keyless",
    "no key": "keyless",
    "no key header required": "keyless",
    "open access": "open",
    "keyless index": "index",
    "keyless index only": "index",
    "api key": "key",
    "api key required": "key",
    "api key for records": "key",
    "api key required for live searches": "key",
    "api key and client id for an approved partner with citizen consent": "key",
    "free api key": "key",
    "free api key required": "key",
    "free api key in ocp apim subscription key header": "key",
    "user id and api key required": "key",
    "registered email and api key": "key",
    "api token in the token request header": "key",
    "shared key": "key",
    "account required": "account",
    "provider account required": "account",
    "provider token required": "account",
    "provider access token required": "account",
    "bearer token required": "account",
    "account and bearer token required": "account",
    "registered client required": "account",
    "registration required": "account",
    "oauth required": "account",
    "oauth 2 0 client credentials required": "account",
    "account or oauth": "account",
    "other or unconfirmed": "unknown",
    "check access": "unknown",
}


class SearchError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def _json(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()


def _tokens(text):
    if text.isascii():
        yield from ASCII_WORD.findall(text.lower())
        return
    normalized = unicodedata.normalize("NFKD", text).casefold()
    word = []
    for char in normalized:
        category = unicodedata.category(char)
        if category.startswith("M"):
            # Latin accents fold. Keep script-specific marks such as Devanagari
            # vowels as characters within a searchable word.
            if "\u0300" <= char <= "\u036f":
                continue
            if word:
                word.append(char)
        elif char.isalnum():
            word.append(char)
        elif word:
            yield "".join(word)
            word.clear()
    if word:
        yield "".join(word)


def _fold(text):
    return " ".join(_tokens(text))


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for element in value:
            if isinstance(element, str):
                yield element


def _facet_keys(row):
    for field in FACETS:
        value = row.get(field) or ""
        if field == "access":
            yield "f:access:" + ACCESS.get(_fold(value), "unknown")
        elif value:
            yield f"f:{field}:" + _fold(value)
            if field == "format":
                for part in FORMAT_DELIMITER.split(value):
                    if part != value and part:
                        yield "f:format:" + _fold(part)


def _index_keys(row):
    title = {word for word in _tokens(row["title"]) if len(word) <= 100}
    terms = title.copy()
    for field in TEXT_FIELDS:
        for value in _strings(row.get(field)):
            terms.update(word for word in _tokens(value[:1024]) if len(word) <= 100)
    date = row.get("date")
    if isinstance(date, str) and re.match(r"\d{4}-\d{2}-\d{2}$", date):
        terms.add(date[:4])
    return sorted(
        {"t:" + word for word in title}
        | {"w:" + word for word in terms - title}
        | set(_facet_keys(row))
    )


def _bucket(key):
    code = int.from_bytes(blake2b(key.encode(), digest_size=2).digest(), "big") % TERM_BUCKETS
    return f"{code:03x}"


class SearchIndexBuilder:
    """Add all API rows before dataset rows. Consume assets once after the last row."""

    def __init__(self, *, baseline_apis=None):
        self.counts = {"api": 0, "dataset": 0}
        self._baseline_apis = baseline_apis
        self._baseline_digest = None
        self._rows = []
        self._blocks = 0
        self._postings = defaultdict(lambda: array("I"))
        self._digest = sha256(f"common-indices-search-{VERSION}\n".encode())
        self._directory = TemporaryDirectory(prefix="ci-search-")
        self._finished = False

    def add(self, row):
        kind = row.get("kind")
        if self._finished or kind not in KINDS or kind == "api" and self.counts["dataset"]:
            raise ValueError("Add each API before the first dataset, before emitting assets.")
        if not all(row.get(key) for key in ("id", "title", "canonicalUrl", "metadataUrl")):
            raise ValueError("Search rows require stable IDs and both publication URLs.")
        position = self.counts["api"] + self.counts["dataset"]
        summary = tuple(row.get(key) for key in SUMMARY_FIELDS)
        keys = _index_keys(row)
        for key in keys:
            self._postings[key].append(position)
        encoded = _json((kind, summary, keys))
        # Check the prior release without building a third copy of the index.
        # Appended APIs precede all datasets in the packed release.
        if kind == "api" and self.counts["api"] == self._baseline_apis:
            self._baseline_digest = self._digest.copy()
        if kind == "dataset" and self._baseline_digest is not None:
            self._baseline_digest.update(encoded)
        self._digest.update(encoded)
        self.counts[kind] += 1
        self._rows.append(summary)
        if len(self._rows) == ROW_BLOCK:
            self._write_rows()

    def _write_rows(self):
        block = Path(self._directory.name) / f"{self._blocks:05d}.json.gz"
        block.write_bytes(gzip.compress(_json(self._rows), compresslevel=4, mtime=0))
        self._blocks += 1
        self._rows.clear()

    def assets(self):
        if self._finished:
            raise ValueError("Search assets can only be emitted once.")
        self._finished = True
        try:
            if self._rows:
                self._write_rows()
            release = self._digest.hexdigest()[:24]
            prefix = f"catalog/search/v{VERSION}-{release}"
            buckets = defaultdict(list)
            for key in self._postings:
                buckets[_bucket(key)].append(key)
            for bucket, keys in sorted(buckets.items()):
                encoded = {}
                for key in sorted(keys):
                    positions = self._postings.pop(key)
                    if sys.byteorder != "little":
                        positions.byteswap()
                    encoded[key] = b64encode(positions.tobytes()).decode("ascii")
                yield f"{prefix}/terms/{bucket}.json.gz", gzip.compress(
                    _json(encoded), compresslevel=4, mtime=0
                )
            for number in range(self._blocks):
                block = f"{number:05d}.json.gz"
                yield f"{prefix}/rows/{block}", (Path(self._directory.name) / block).read_bytes()
            yield MANIFEST, _json({
                "version": VERSION, "release": release, "api": self.counts["api"],
                "dataset": self.counts["dataset"], "termBuckets": sorted(buckets),
                "rowBlock": ROW_BLOCK,
                **({"baselineRelease": self._baseline_digest.hexdigest()[:24]}
                   if self._baseline_digest is not None else {}),
            })
        finally:
            self._directory.cleanup()


@lru_cache(maxsize=16)
def _decode_xz(data, max_output, max_memory):
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=max_memory)
    decoded = decoder.decompress(data, max_length=max_output + 1)
    if not decoder.eof or decoder.unused_data:
        raise ValueError("Truncated, oversized, or trailing search asset")
    return decoded


def _asset(read_asset, name, compressed=False):
    try:
        data = read_asset(name)
        if compressed:
            if data.startswith(b'\xfd7zXZ\0'):
                data = _decode_xz(data, MAX_ASSET_TEXT, MAX_XZ_MEMORY)
            else:
                with gzip.GzipFile(fileobj=BytesIO(data)) as stream:
                    data = stream.read(MAX_ASSET_TEXT + 1)
        if len(data) > MAX_ASSET_TEXT:
            raise ValueError("Asset exceeds the search response limit")
        return json.loads(data)
    except (OSError, EOFError, ValueError, TypeError, KeyError, lzma.LZMAError) as error:
        raise SearchError(503, "The catalog index is temporarily unavailable.") from error


def _query(query_string):
    if len(query_string) > MAX_QUERY_BYTES:
        raise SearchError(400, "The search query is too long.")
    try:
        pairs = parse_qsl(query_string, keep_blank_values=True, strict_parsing=True, max_num_fields=9,
                          errors="strict") if query_string else []
    except ValueError as error:
        raise SearchError(400, "Invalid catalog search parameters.") from error
    args = dict(pairs)
    allowed = set(FACETS) | {"q", "kind", "limit", "cursor"}
    if len(args) != len(pairs) or set(args) - allowed:
        raise SearchError(400, "Unknown or repeated catalog search parameter.")
    kind = args.get("kind", "").casefold()
    limit = args.get("limit", "20")
    q = args.get("q", "").strip()
    if (kind and kind not in KINDS) or len(q) > 200 or not re.fullmatch(r"[0-9]{1,2}", limit):
        raise SearchError(400, "Use kind=api or kind=dataset, q up to 200 characters and limit 1–50.")
    limit = int(limit)
    if not 1 <= limit <= 50:
        raise SearchError(400, "The page limit must be between 1 and 50.")
    filters = {}
    for key in FACETS:
        if key not in args:
            continue
        value = _fold(args[key])
        if not value or len(value) > 120:
            raise SearchError(400, f"Invalid {key} filter.")
        if key == "access":
            value = ACCESS.get(value, value)
            if value not in ("keyless", "open", "index", "key", "account", "unknown"):
                raise SearchError(400, "Unknown catalog access filter.")
        filters[key] = value
    no_key = bool(NO_KEY.search(q))
    terms = tuple(dict.fromkeys(_tokens(NO_KEY.sub(" ", q))))
    if len(terms) > 1:
        terms = tuple(word for word in terms if word not in STOP_WORDS) or terms
    if len(terms) > 12:
        raise SearchError(400, "Use up to 12 search terms.")
    if q and not terms and not no_key:
        raise SearchError(400, "Use letters or digits in a search query.")
    signature = sha256(_json((kind, _fold(q), terms, filters))).hexdigest()[:24]
    return q, terms, no_key, kind, filters, limit, args.get("cursor"), signature


def _cursor(value, release, signature):
    if value is None:
        return release, None
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,160}", value):
        raise SearchError(400, "Invalid catalog search cursor.")
    try:
        data = json.loads(b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True))
        version, scope, group, row = data
        if not isinstance(version, str) or not isinstance(scope, str):
            raise ValueError
        if type(group) is not int or group not in range(18) or type(row) is not int or row < 0:
            raise ValueError
    except (ValueError, TypeError, UnicodeDecodeError) as error:
        raise SearchError(400, "Invalid catalog search cursor.") from error
    if version != release and (version, release) != (PREVIOUS_RELEASE, CORRECTED_RELEASE):
        raise SearchError(409, "The catalog changed. Restart this search without its previous cursor.")
    if scope != signature:
        raise SearchError(400, "Use a cursor with the same search and filters.")
    return version, (group, row)


def _restore_previous_access(postings, access):
    """Restore a request-local posting list before counting, ranking and validating the cursor."""
    if access not in ("account", "key"):
        return
    rows = postings.get("f:access:" + access)
    if rows is None:
        raise SearchError(503, "The catalog access index is unavailable.")
    index = bisect_left(rows, COMPANIES_HOUSE_ORDINAL)
    present = index < len(rows) and rows[index] == COMPANIES_HOUSE_ORDINAL
    if present != (access == "key"):
        raise SearchError(503, "The catalog access index does not match this release.")
    if present:
        del rows[index]
    else:
        rows.insert(index, COMPANIES_HOUSE_ORDINAL)


def _parallel(function, keys):
    keys = tuple(dict.fromkeys(keys))
    if len(keys) < 2:
        return {key: function(key) for key in keys}
    with ThreadPoolExecutor(max_workers=min(len(keys), 8)) as executor:
        return dict(zip(keys, executor.map(function, keys)))


def _load_postings(read_asset, prefix, available, keys):
    grouped = defaultdict(list)
    for key in keys:
        bucket = _bucket(key)
        if bucket in available:
            grouped[bucket].append(key)

    def read(bucket):
        data = _asset(read_asset, f"{prefix}/terms/{bucket}.json.gz", compressed=True)
        rows = {}
        for key in grouped[bucket]:
            encoded = data.get(key)
            if encoded:
                items = array("I")
                items.frombytes(b64decode(encoded))
                if sys.byteorder != "little":
                    items.byteswap()
                rows[key] = items
        return rows

    return {key: values for bucket in _parallel(read, grouped).values() for key, values in bucket.items()}


def _overlap(lists, start, end):
    if not lists:
        return range(start, end)
    bounded = [rows[bisect_left(rows, start):bisect_left(rows, end)] for rows in lists]
    bounded.sort(key=len)
    result = bounded[0]
    for other in bounded[1:]:
        if not result:
            break
        values = array("I")
        lower = 0
        for row in result:
            lower = bisect_left(other, row, lower)
            if lower == len(other):
                break
            if other[lower] == row:
                values.append(row)
                lower += 1
        result = values
    return result


_REQUEST = re.compile(
    r"^(?:please\s+)?(?:(?:could|can|would)\s+you\s+)?"
    r"(?:(?:find|show|give|get)(?:\s+me)?|search\s+for|i\s+(?:need|want)|i\s+am\s+looking\s+for)\s+",
    re.I,
)
# These are alternative searches only. A different word can change the
# scientific meaning of a request, so its rows must never enter exact results.
_RELATED = {
    "rainfall": "precipitation", "precipitation": "rainfall",
    "rain": "rainfall", "flood": "flooding", "flooding": "flood", "floods": "flood",
    "earthquake": "earthquakes", "earthquakes": "earthquake",
    "pincode": "postal", "zipcode": "postal",
}


def _word_rows(postings, word):
    # Title and secondary postings are disjoint. Preserve the separate title
    # list for ranking after calculating the ordered union.
    body, title = postings.get("w:" + word, ()), postings.get("t:" + word, ())
    return array("I", merge(body, title)) if body and title else body or title


def _retries(terms, rows, constraints, no_key, start, end, related):
    """Only suggest nonempty queries. At most one extra word lookup per miss."""
    if not terms or any(word in {"no", "not", "never", "except", "exclude", "excluding", "without",
                                 "free", "paid", "open", "only", "private", "key", "keys", "token",
                                 "latest", "recent", "current"} or word.isdigit() for word in terms):
        return []
    choices = []

    def offer(words, reason, drop_country=False):
        if len(choices) >= 3 or not words or all(word in STOP_WORDS for word in words):
            return
        query = " ".join(words) + (" without an API key" if no_key else "")
        if len(query) > 200 or any(s["q"] == query for s in choices):
            return
        required = [value for key, value in constraints.items() if not (drop_country and key == "country")]
        total = len(_overlap(required + [rows[w] for w in words], start, end))
        if total:
            suggestion = {"q": query, "total": total, "reason": reason}
            if drop_country:
                suggestion["removeFilter"] = "country"
            choices.append(suggestion)

    for word in terms:
        other = _RELATED.get(word)
        if other and other not in terms:
            try:
                rows[other] = related(other)
            except SearchError:
                # Optional alternatives cannot invalidate an exact answer.
                break
            offer([other if w == word else w for w in terms], "related terms")
            break
    if 2 <= len(terms) <= 4:
        for i in reversed(range(len(terms))):
            offer(terms[:i] + terms[i + 1:], "fewer terms")
    if "country" in constraints:
        offer(terms, "all countries", drop_country=True)
    return choices


def _page(groups, after, limit):
    if after:
        group, row = after
        if group >= len(groups):
            raise SearchError(400, "This cursor does not reference a matching catalog record.")
        offset = bisect_left(groups[group], row)
        if offset >= len(groups[group]) or groups[group][offset] != row:
            raise SearchError(400, "This cursor does not reference a matching catalog record.")
        offset += 1
    else:
        group, offset = 0, 0
    selected = []
    for i in range(group, len(groups)):
        take = limit - len(selected)
        for row in groups[i][offset:offset + take]:
            selected.append((i, row))
        if len(selected) == limit:
            return selected, offset + take < len(groups[i]) or any(groups[i + 1:])
        offset = 0
    return selected, False


def _result_row(summary, kind):
    return {"kind": kind, **{field: value for field, value in zip(SUMMARY_FIELDS, summary)
                             if value is not None and value != ""}}


def _enrich(record, kind):
    from catalog_facts import facts
    values = facts(record, health=lookup(kind, record["id"]))
    keys = ("license", "license_url", "reuse_status", "coverage_start", "coverage_end",
            "coverage_source_url", "published_at", "updated_at", "last_checked_at", "last_verified_at",
            "source_status", "check_scope")
    return {key: values[key] for key in keys if key in values}


def _time_intent(terms):
    """Interpret one unambiguous temporal qualifier without changing titles."""
    recent = [term for term in terms if term in ("latest", "recent", "current")]
    years = [term for term in terms if re.fullmatch(r"(?:19|20)[0-9]{2}", term)]
    if len(recent) + len(years) != 1:
        return None, terms
    marker = (recent or years)[0]
    core = tuple(term for term in terms if term != marker)
    return (marker, core) if core else (None, terms)


def _coverage_freshness(evidence, today):
    """Preserve uncertainty when the publisher supplies only a year or month."""
    earliest = _period_start(evidence["coverage_end"])
    latest = _period_end(evidence["coverage_end"])
    boundary = today - timedelta(days=365)
    if latest < boundary:
        return "older_than_365_days"
    if earliest >= boundary and latest <= today:
        return "within_365_days"
    return "unknown"


def _coverage_candidates(terms, filters_keys, no_key, resolve, resolve_identity_ordinal):
    marker, core = _time_intent(terms)
    if not marker or not resolve or not resolve_identity_ordinal:
        return marker, terms, {}
    candidates = {}
    for key, evidence in reviewed_coverage().items():
        kind, _, identity = key.partition(":")
        if kind not in KINDS or not identity:
            continue
        row = resolve(kind, identity)
        if not row:
            continue
        keys = set(_index_keys(row))
        if not set(filters_keys) <= keys:
            continue
        if no_key and not {"f:access:keyless", "f:access:open"}.intersection(keys):
            continue
        if any("w:" + term not in keys and "t:" + term not in keys for term in core):
            continue
        ordinal = resolve_identity_ordinal(kind, identity)
        if ordinal is not None:
            candidates[ordinal] = evidence
    return (marker, core, candidates) if candidates else (None, terms, {})


def search(query_string, read_asset, resolve=None, resolve_ordinal=None, resolve_identity_ordinal=None):
    """Return JSON-ready results over one release's metadata index.

    read_asset(relative_path) returns raw asset bytes and may run concurrently.
    resolve(kind, stable_id) optionally returns one public record for an ID.
    """
    q, terms, no_key, kind, filters, limit, cursor, signature = _query(query_string)
    manifest = _asset(read_asset, MANIFEST)
    release = manifest["release"]
    if manifest["version"] != VERSION or not re.fullmatch(r"[0-9a-f]{24}", release):
        raise SearchError(503, "The catalog index formats do not match.")
    snapshot = read_snapshot()
    now = datetime.now(timezone.utc)
    ranking = {}
    if resolve_identity_ordinal:
        rows = snapshot.get("records", {})
        for key, row in rows.items() if isinstance(rows, dict) else ():
            if not isinstance(key, str) or ":" not in key or not isinstance(row, dict):
                continue
            source_kind, identity = key.split(":", 1)
            if source_kind not in KINDS:
                continue
            tier = rank_status(row, now)
            if tier == 1:
                continue
            ordinal = resolve_identity_ordinal(source_kind, identity)
            if ordinal is not None:
                ranking[ordinal] = tier
    filters_keys = [f"f:{key}:{value}" for key, value in filters.items()]
    original_terms = terms
    marker, terms, coverage = _coverage_candidates(terms, filters_keys, no_key, resolve, resolve_identity_ordinal)
    if kind:
        coverage = {ordinal: item for ordinal, item in coverage.items()
                    if (ordinal < manifest["api"]) == (kind == "api")}
        if not coverage:
            marker, terms = None, original_terms
    if coverage:
        if marker.isdigit():
            requested_year = int(marker)
            date_ranking = {ordinal: (0 if int(item["coverage_start"][:4]) <= requested_year
                                       <= int(item["coverage_end"][:4]) else 2)
                            for ordinal, item in coverage.items()}
        else:
            # A known observation from the last year is eligible for a boost.
            # Unknown sources remain ahead of known older observations. An
            # ending date in the future does not prove an observation exists.
            date_ranking = {
                ordinal: {"within_365_days": 0, "unknown": 1, "older_than_365_days": 2}[
                    _coverage_freshness(item, now.date())]
                for ordinal, item in coverage.items()
            }
    else:
        date_ranking = {}
    if ranking or date_ranking:
        effective_release = sha256(_json((release, "runtime-ranking-v2",
                                          sorted(ranking.items()), sorted(date_ranking.items())))).hexdigest()[:24]
    else:
        effective_release = release
    cursor_release, after = _cursor(cursor, effective_release, signature)
    n_api = manifest["api"]
    n_dataset = manifest["dataset"]
    start = n_api if kind == "dataset" else 0
    end = n_api if kind == "api" else n_api + n_dataset
    prefix = f"catalog/search/v{VERSION}-{release}"
    output = {"items": [], "total": 0, "counts": {"apis": 0, "datasets": 0}, "nextCursor": None,
              "release": cursor_release, "limit": limit}

    direct_kind = None
    if kind != "api" and DATASET_ID.fullmatch(q):
        direct_kind = "dataset"
    elif kind != "dataset" and "-" in q and API_ID.fullmatch(q):
        direct_kind = "api"
    direct = resolve(direct_kind, q if direct_kind == "api" else q.lower()) if resolve and direct_kind else None
    if not direct and resolve and kind != "api" and q.startswith("ci-") and API_ID.fullmatch(q):
        direct_kind = "dataset"
        direct = resolve(direct_kind, q)
    if direct:
        if after:
            raise SearchError(400, "Exact record lookups have only one page.")
        facets = set(_facet_keys(direct))
        if set(filters_keys) <= facets and (not no_key or {"f:access:keyless", "f:access:open"} & facets):
            summary = tuple(direct.get(key) for key in SUMMARY_FIELDS)
            item = _result_row(summary, direct_kind)
            if cursor_release != PREVIOUS_RELEASE:
                item.update(_enrich(direct, direct_kind))
            output["items"] = [item]
            output["total"] = 1
            output["counts"][direct_kind + "s"] = 1
        return output

    words = ["w:" + term for term in terms]
    titles = ["t:" + term for term in terms]
    original_titles = ["t:" + term for term in original_terms] if coverage else titles
    keyless = ["f:access:keyless", "f:access:open"] if no_key else []
    postings = _load_postings(read_asset, prefix, set(manifest["termBuckets"]),
                              words + titles + original_titles + filters_keys + keyless)
    if cursor_release != effective_release:
        _restore_previous_access(postings, filters.get("access"))
    constraints = {key: postings.get(f"f:{key}:{value}", ()) for key, value in filters.items()}
    if no_key:
        constraints["no_key"] = array("I", merge(*(postings.get(key, ()) for key in keyless)))
    word_rows = {word: _word_rows(postings, word) for word in terms}
    matching = _overlap([*constraints.values(), *word_rows.values()], start, end)
    if not matching and not marker and not q.startswith("ci-"):
        # Retry a conversational prefix only after literal search fails. Do
        # not drop content words, dates, or filters. Reuse the loaded index.
        shorter = _REQUEST.sub("", q, count=1).strip()
        if shorter and shorter != q:
            core = tuple(dict.fromkeys(_tokens(NO_KEY.sub(" ", shorter))))
            core = tuple(w for w in core if w not in STOP_WORDS) or core
            if core and core != terms and set(core) <= word_rows.keys():
                terms = core
                titles = original_titles = ["t:" + word for word in core]
                matching = _overlap([*constraints.values(), *(word_rows[w] for w in core)], start, end)
                if matching:
                    output["matchedQuery"] = shorter
        if not matching and not after:
            def related(word):
                extra = _load_postings(read_asset, prefix, set(manifest["termBuckets"]),
                                       ["w:" + word, "t:" + word])
                return _word_rows(extra, word)

            suggestions = _retries(terms, word_rows, constraints, no_key, start, end, related)
            if suggestions:
                output["suggestions"] = suggestions
    total = len(matching)
    api_count = bisect_left(matching, n_api)
    output.update(total=total, counts={"apis": api_count, "datasets": total - api_count})
    if terms:
        title_hits = _overlap([matching, *(postings.get(key, ()) for key in original_titles)], start, end)
        if not title_hits and original_titles != titles:
            title_hits = _overlap([matching, *(postings.get(key, ()) for key in titles)], start, end)
        if 0 < len(title_hits) < total:
            skip = set(title_hits)
            other_hits = array("I", (row for row in matching if row not in skip))
        else:
            other_hits = matching if not title_hits else ()
        groups = (title_hits, other_hits)
    else:
        groups = (matching, ())
    if ranking or date_ranking:
        buckets = [array("I") for _ in range(18)]
        for relevance, group in enumerate(groups):
            for ordinal in group:
                index = date_ranking.get(ordinal, 1) * 6 + ranking.get(ordinal, 1) * 2 + relevance
                buckets[index].append(ordinal)
        groups = tuple(buckets)
    selected, more = _page(groups, after, limit)
    if resolve_ordinal:
        output["items"] = []
        for _, ordinal in selected:
            record = resolve_ordinal(ordinal)
            record_kind = "api" if ordinal < n_api else "dataset"
            item = _result_row(tuple(record.get(field) for field in SUMMARY_FIELDS), record_kind)
            if cursor_release != PREVIOUS_RELEASE:
                item.update(_enrich(record, record_kind))
            output["items"].append(item)
    else:
        block_size = manifest["rowBlock"]
        blocks = _parallel(
            lambda number: _asset(read_asset, f"{prefix}/rows/{number:05d}.json.gz", compressed=True),
            (row // block_size for _, row in selected),
        )
        output["items"] = [_result_row(blocks[row // block_size][row % block_size],
                                       "api" if row < n_api else "dataset") for _, row in selected]
        if resolve and cursor_release != PREVIOUS_RELEASE:
            for item in output["items"]:
                record = resolve(item["kind"], item["id"])
                if record is not None:
                    item.update(_enrich(record, item["kind"]))
    if marker:
        for item in output["items"]:
            evidence = lookup_coverage(item["kind"], item["id"])
            if not evidence:
                continue
            if marker.isdigit():
                requested_year = int(marker)
                item["coverage_match"] = (int(evidence["coverage_start"][:4]) <= requested_year
                                          <= int(evidence["coverage_end"][:4]))
            else:
                item["observation_freshness"] = _coverage_freshness(evidence, now.date())
    if cursor_release != effective_release:
        for item in output["items"]:
            if item["kind"] == "api" and item["id"] == "community-1579":
                item["access"] = "OAuth required"
    if more:
        output["nextCursor"] = urlsafe_b64encode(_json((cursor_release, signature, *selected[-1]))).decode().rstrip("=")
    return output
