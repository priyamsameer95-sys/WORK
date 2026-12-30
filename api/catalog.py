"""Vercel Python Function for stable catalog records and search."""
from http import HTTPStatus
from os import getenv
from time import perf_counter
from urllib.parse import parse_qs

from bot_telemetry import bot_name, record_visit
from catalog_http import deployment_catalog, dispatch, error, original_route

store = deployment_catalog()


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
    mcp = path.rstrip("/") == "/api/mcp" or (
        path.rstrip("/") == "/api/catalog" and len(query) <= 4096
        and parse_qs(query, keep_blank_values=True).get("_route") == ["mcp"]
    )
    if bot:
        reported = path
        if mcp:
            reported = "/api/mcp"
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
