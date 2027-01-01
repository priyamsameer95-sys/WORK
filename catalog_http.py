"""Shared production and localhost HTTP behavior for the public catalog."""
from functools import lru_cache
from http import HTTPStatus
from os import getenv
from pathlib import Path
from threading import RLock
import re
from urllib.parse import parse_qs, quote, unquote, unquote_plus

from catalog_records import browse_page, public_html
from catalog_pack import open_catalog
from ci_analytics import instrument
from platform_edition import render_browse
from record_edition import render_record
from discovery_pages import SITE, as_json
from index_delivery import lookup as lookup_index_decision, preview_enabled
from source_citations import apply_correction, load_corrections

PAGE = re.compile(r"/record/(api|dataset)/([^/]+)")
METADATA = re.compile(r"/api/v2/records/(api|dataset)/([^/]+)")
BROWSE = re.compile(r"/browse/(api|dataset)/([1-9][0-9]{0,7})")
STALE_CACHE = "public, max-age=300, s-maxage=86400, stale-while-revalidate=604800"


@lru_cache(maxsize=1)
def _corrections():
    return load_corrections()


def _reviewed(row):
    # A published pack may predate a reviewed source correction. Use the
    # same canonical-URL check as the feed builder and Atlas on both lookups.
    if row and f'{row["kind"]}:{row["id"]}' in _corrections():
        return apply_correction(row, _corrections().copy())
    return row


class LazyCatalog:
    """Open the snapshot on first use so missing data returns a controlled 503."""
    def __init__(self, path):
        self.path = Path(path)
        self._store = None
        self._lock = RLock()

    def _catalog(self):
        if self._store is None:
            with self._lock:
                if self._store is None:
                    self._store = open_catalog(self.path)
        return self._store

    def manifest(self):
        return self._catalog().manifest()

    def record(self, kind, identity):
        return _reviewed(self._catalog().record(kind, identity))

    def index_decision(self, row):
        return lookup_index_decision(self.path.with_name("index-policy.sqlite"),
                                     self._catalog().info["catalogSha256"], row)

    def record_at(self, ordinal):
        return _reviewed(self._catalog().record_at(ordinal))

    def ordinal(self, kind, identity):
        return self._catalog().ordinal(kind, identity)

    def browse(self, kind, page):
        return self._catalog().browse(kind, page)

    def read_asset(self, name):
        return self._catalog().read_asset(name)


def local_catalog(dist):
    return LazyCatalog(Path(dist).resolve().parent / "catalog_runtime" / "catalog.pack")


def deployment_catalog():
    return LazyCatalog(Path(__file__).resolve().parent / "catalog_runtime" / "catalog.pack")


def original_route(path, query):
    """The Vercel rewrite carries its matched route in reserved query fields."""
    routing, user = {}, []
    for part in query.split("&") if query else ():
        key, _, value = part.partition("=")
        key = unquote_plus(key)
        if key in ("_route","_kind","_record"):
            if key in routing:
                raise ValueError("Duplicate routing parameter")
            routing[key] = unquote_plus(value)
        else:
            user.append(part)
    if path.startswith("/api/v1/records/") and routing:
        identity = path.rstrip("/").rsplit("/", 1)[-1]
        if routing != {"_route": "compact-record", "_record": identity}:
            raise ValueError("Mismatched record rewrite")
    if path.rstrip("/") == "/api/catalog":
        action = routing.get("_route")
        kind = routing.get("_kind","")
        identity = routing.get("_record","")
        if action == "page":
            path = f"/record/{kind}/{identity}"
        elif action == "metadata":
            path = f"/api/v2/records/{kind}/{identity}"
        elif action == "compact-record":
            if set(routing) != {"_route", "_record"} or "/" in identity:
                raise ValueError("Invalid record route")
            path = f"/api/v1/records/{identity}"
        elif action == "compact":
            path = "/api/v1/search"
        elif action == "instant":
            path = "/api/v2/instant"
        elif action == "feedback":
            path = "/api/v2/feedback"
        elif action == "search":
            path = "/api/v2/search"
        elif action == "privacy":
            path = "/api/v2/privacy"
        elif action == "browse":
            path = f"/browse/{kind}/{identity}" if kind else "/browse"
    return path.rstrip("/") or "/", "&".join(user)


def send_json(status, payload, cache="no-store"):
    return status, {
        "Content-Type":"application/json; charset=utf-8",
        "Cache-Control":cache,
        "Access-Control-Allow-Origin":"*",
        "X-Robots-Tag":"noindex",
        "X-Content-Type-Options":"nosniff",
    }, as_json(payload)


# The interactive homepage uses a worker, WebAssembly and hashed boot scripts.
# It intentionally connects to the public provider selected by the visitor.
PUBLIC_SCRIPT_POLICY = (
    "script-src 'self' 'wasm-unsafe-eval' https://www.googletagmanager.com; "
    "script-src-attr 'none'; worker-src 'self' blob:; object-src 'none'; "
    "base-uri 'none'; frame-ancestors 'none'; form-action 'self'; report-to ci-browser"
)
PUBLIC_PAGE_RULES = (
    "default-src 'none'; script-src 'self' https://www.googletagmanager.com; "
    "script-src-attr 'none'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: https://www.googletagmanager.com https://*.google-analytics.com "
    "https://*.analytics.google.com; font-src 'self'; "
    "connect-src 'self' https://www.googletagmanager.com https://*.google-analytics.com "
    "https://*.analytics.google.com; object-src 'none'; base-uri 'none'; "
    "frame-ancestors 'none'; form-action 'self'"
)
# Observe production violations locally. The group has no reporting endpoint.
PUBLIC_PAGE_REPORT_POLICY = PUBLIC_PAGE_RULES + "; report-to ci-browser"


def send_html(status, body, cache="no-store"):
    headers = {"Content-Type":"text/html; charset=utf-8", "Cache-Control":cache,
               "X-Content-Type-Options":"nosniff"}
    if getenv("VERCEL_ENV") == "preview":
        headers["Content-Security-Policy"] = PUBLIC_PAGE_RULES
    else:
        headers["Content-Security-Policy-Report-Only"] = PUBLIC_PAGE_REPORT_POLICY
    if status == 200 and cache == STALE_CACHE:
        headers["CDN-Cache-Control"] = "public, s-maxage=86400, stale-while-revalidate=604800"
    if status >= 400:
        headers["X-Robots-Tag"] = "noindex"
    return status, headers, body


def error(status, message, machine):
    if machine:
        return send_json(status, {"error":message})
    title = HTTPStatus(status).phrase
    # Callers supply fixed HTML text. Query errors go through send_json.
    return send_html(status, (f'<!doctype html><html lang="en"><meta charset="utf-8">'
                              f'<title>{title} · Common Indices</title><h1>{title}</h1>'
                              f'<p>{message}</p><a href="/browse">Browse the catalog</a></html>').encode())


def dispatch(catalog, path, query="", method="GET", *, client=None):
    """Return an HTTP response or None when the static server owns the path."""
    if not (path.rstrip("/") in ("/api/catalog","/browse","/api/v1/search")
            or path.startswith(("/record/","/browse/","/api/v2/","/api/v1/records/"))):
        return None
    machine = path.startswith("/api/")
    trailing_record = path.startswith("/record/") and path.endswith("/")
    if len(query)>4096:
        return error(400, "Query string is too long.", machine)
    try:
        path, query = original_route(unquote(path), query)
    except ValueError:
        return error(400, "Invalid routing parameters.", machine)
    machine = path.startswith("/api/")
    if method not in ("GET","HEAD"):
        status, headers, body = error(405,"Use GET or HEAD.",machine)
        return status, {**headers,"Allow":"GET, HEAD"}, body

    try:
        if path == "/api/v2/privacy":
            return send_json(200, {
                "mcp": "The server receives tool arguments, including search terms. Avoid sending secrets or confidential information.",
                "learning": "Optional Helpful or Not relevant ratings from the browser, API or MCP can adjust nearby results on the same search. A separate store retains keyed search, listing and network tags, interface, rating and time. Votes expire after 30 days and are removed on the next rating. No raw search text, IP, account ID or prompts are stored there. Network tags limit repeat votes.",
                "application": "The application does not intentionally log request bodies or retain search query-result caches. Search responses are no-store.",
                "outcomes": "Production MCP outcome logs contain only the event label, method category, known tool name, outcome, HTTP status and whether a correctly formatted verification header is present. Hosting log retention applies.",
                "verification": "Verification is optional. Enrolled operators can send X-CI-Integration-Key in a request header to link tool outcomes to their workflow. Keep it out of URLs, prompts and arguments. Anonymous search and MCP require no key.",
                "verification_privacy": "A verification run matches searches to record reads for up to 30 minutes. Run counters expire after 30 days and review evidence after 90 days. Expired records are removed on the next authenticated pilot visit. The ledger excludes raw keys, record IDs, search text, tool arguments and response bodies.",
                "platform": "Hosting, clients, browsers and network services may retain request metadata. URL-based REST searches include query terms in the URL. Platform log retention and request body handling have not been independently verified.",
                "scope": "This describes the catalogue service, not a host assistant or upstream data provider.",
            })
        if path.startswith("/api/v1/records/"):
            from catalog_search import SearchError
            from compact_records import http_record
            try:
                return send_json(200, http_record(catalog, path.removeprefix("/api/v1/records/"), query))
            except SearchError as exc:
                return error(exc.status, str(exc), True)
        if path == "/api/v1/search":
            from catalog_limits import search_limit
            from catalog_public import search_http
            from catalog_search import SearchError
            if client is not None and (retry := search_limit.retry_after(client)):
                status, headers, body = send_json(429, {"error": "Search rate limit reached."})
                return status, {**headers, "Retry-After": str(retry)}, body
            try:
                data = search_http(catalog, query)
            except SearchError as exc:
                return send_json(exc.status, {"error": str(exc)})
            return send_json(200, data, "no-store")
        if path in ("/api/v2/search","/api/v2/instant"):
            from catalog_atlas import search
            from catalog_search import SearchError
            try:
                result = search(query,catalog.read_asset,resolve=catalog.record,
                                resolve_ordinal=getattr(catalog, 'record_at', None),
                                resolve_identity_ordinal=getattr(catalog, 'ordinal', None), instant=path.endswith('/instant'))
            except SearchError as exc:
                return send_json(exc.status,{"error":str(exc)})
            # Search uses only the immutable snapshot bundled in this deployment.
            return send_json(200,result,"no-store")
        match = (METADATA if machine else PAGE).fullmatch(path)
        if match:
            record = catalog.record(*match.groups())
            if record is None:
                return error(404,"This ID does not match an active public record.",machine)
            if machine:
                if query and parse_qs(query,keep_blank_values=True).get("include") == ["guidance"]:
                    from catalog_guidance import entry
                    return send_json(200,entry(record),"no-store")
                return send_json(200,record,STALE_CACHE)
            decision = None
            if preview_enabled() and record["canonicalUrl"].startswith(SITE + "/record/"):
                if not callable(getattr(catalog, "index_decision", None)):
                    raise OSError("Preview requires a release-bound catalog")
                decision = catalog.index_decision(record)
                if decision and trailing_record:
                    # Only redirect a proven alias, keeping attribution on the
                    # original visit and never deriving the host from headers.
                    target = decision.canonical_url.removeprefix(SITE)
                    if query:
                        target += "?" + quote(query, safe="=&%+")
                    return 308, {"Location": target, "Cache-Control": "no-store"}, b""
            body, canonical = public_html(record, decision=decision)
            if canonical:
                return 308, {"Location":canonical,"Cache-Control":STALE_CACHE}, b""
            body = instrument(body, record["kind"], record["id"], record["title"])
            body = render_record(body, record)
            if decision:
                status, headers, body = send_html(200, body, "no-store")
                headers["X-Robots-Tag"] = decision.robots_header
                return status, headers, body
            return send_html(200,body,STALE_CACHE)
        if path == "/browse":
            return send_html(200,render_browse(instrument(browse_page(catalog))),STALE_CACHE)
        match = BROWSE.fullmatch(path)
        if match:
            kind,page = match.groups()
            body = browse_page(catalog,kind,int(page))
            if body is not None:
                return send_html(200,render_browse(instrument(body)),STALE_CACHE)
    except (OSError, ValueError, LookupError):
        print("Catalog asset error")
        return error(503,"The catalog is temporarily unavailable. Try again shortly.",machine)
    return error(404,"This catalog page could not be found.",machine)
