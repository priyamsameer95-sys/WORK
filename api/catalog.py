"""Vercel Python Function for stable catalog records and search."""
from http import HTTPStatus
from os import getenv
import re
from time import perf_counter
from urllib.parse import parse_qs, urlencode

from bot_telemetry import bot_name, record_visit
from catalog_http import deployment_catalog, dispatch, error, original_route

store = deployment_catalog()
_SEARCH_TABS = {"/search/all": "all", "/search/apis": "apis", "/search/datasets": "datasets"}
_SEARCH_ROUTES = {"legacy-" + tab: tab for tab in _SEARCH_TABS.values()}


def _search_redirect(tab, rewritten, query, method, start_response):
    """Translate only the legacy search term into the homepage's fragment state."""
    headers = [
        ("Cache-Control", "no-store"),
        ("Referrer-Policy", "no-referrer"),
        ("X-Robots-Tag", "noindex, follow"),
        ("X-Content-Type-Options", "nosniff"),
        ("Content-Length", "0"),
    ]
    if method not in ("GET", "HEAD"):
        start_response("405 Method Not Allowed", headers + [("Allow", "GET, HEAD")])
        return [b""]
    try:
        if len(query) > 4096 or re.search(r"%(?![0-9a-fA-F]{2})", query):
            raise ValueError
        fields = parse_qs(query, strict_parsing=True, keep_blank_values=True,
                          errors="strict", max_num_fields=2)
        # Vercel can retain the public PATH_INFO while appending the rewrite
        # marker. In that form the marker must match the path exactly.
        marker = fields.pop("_route", None)
        if (rewritten or marker is not None) and marker != ["legacy-" + tab]:
            raise ValueError
        terms = fields.pop("q", [""])
        if fields or len(terms) != 1 or re.search(r"[\x00-\x1f\x7f-\x9f]", terms[0]):
            raise ValueError
        term = terms[0].strip()
        if len(term) > 200:  # Same limit as the site's search box and search API.
            raise ValueError
    except ValueError:
        start_response("400 Bad Request", headers)
        return [b""]
    params = {"q": term} if term else {}
    if tab != "all" or not term:
        params["tab"] = tab
    start_response("302 Found", headers + [("Location", "/#" + urlencode(params))])
    return [b""]


def app(environ, start_response):
    from search_learning import interaction
    env_key = "HTTP_X_REAL_IP" if getenv("VERCEL") == "1" else "REMOTE_ADDR"
    with interaction(environ.get(env_key), environ.get("HTTP_X_CI_FEEDBACK_CHECK") == "1"):
        return serve(environ, start_response)


def serve(environ, start_response):
    method = environ.get("REQUEST_METHOD","GET")
    path = environ.get("PATH_INFO", "/api/catalog")
    query = environ.get("QUERY_STRING", "")
    started = perf_counter()
    bot = bot_name(environ.get("HTTP_USER_AGENT"))
    # Trust the platform-supplied address only on Vercel. Ignore client-supplied
    # proxy headers when using this WSGI app locally.
    address = environ.get("REMOTE_ADDR", "")
    if getenv("VERCEL") == "1":
        address = environ.get("HTTP_X_REAL_IP", address)
    rewritten = path.rstrip("/") == "/api/catalog"
    routes = (parse_qs(query, keep_blank_values=True).get("_route", [])
              if rewritten and len(query) <= 4096 else [])
    mcp = path.rstrip("/") == "/api/mcp" or routes == ["mcp"]
    tab = _SEARCH_ROUTES.get(routes[0]) if len(routes) == 1 else _SEARCH_TABS.get(path)
    if bot:
        reported = path
        if mcp:
            reported = "/api/mcp"
        elif tab:
            reported = "/search/" + tab
        elif len(query) <= 4096:
            try:
                reported, _ = original_route(path, query)
            except ValueError:
                pass
        respond = start_response

        def observe(status, headers):
            result = respond(status, headers)
            record_visit(bot, reported, int(status[:3]), started)
            return result

        start_response = observe
    if tab:
        return _search_redirect(tab, rewritten, query, method, start_response)
    if method == "POST" and not mcp:
        from search_learning import feedback_http
        try:
            route, params = original_route(path, query)
        except ValueError:
            route = ""
        if route == "/api/v2/feedback":
            status, headers, body = feedback_http(environ, params)
            start_response(f"{status} {HTTPStatus(status).phrase}",list(headers.items())+[("Content-Length", str(len(body)))])
            return [body]
    if mcp:
        from agent_gateway import serve_mcp
        return serve_mcp(store, environ, start_response)
    result = dispatch(store, path, query, method, client=None if bot else address)
    status, headers, body = result or error(404,"This catalog route could not be found.",True)
    start_response(f"{status} {HTTPStatus(status).phrase}",
                   list(headers.items())+[("Content-Length",str(len(body)))])
    return [b"" if method == "HEAD" else body]
