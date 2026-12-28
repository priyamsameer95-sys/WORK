"""Vercel Python Function for stable catalog records and search."""
from http import HTTPStatus
from urllib.parse import parse_qs

from catalog_http import deployment_catalog, dispatch, error

store = deployment_catalog()


def app(environ, start_response):
    method = environ.get("REQUEST_METHOD","GET")
    path = environ.get("PATH_INFO", "/api/catalog")
    query = environ.get("QUERY_STRING", "")
    if path.rstrip("/") == "/api/mcp" or (
        path.rstrip("/") == "/api/catalog" and len(query) <= 4096
        and parse_qs(query, keep_blank_values=True).get("_route") == ["mcp"]
    ):
        from agent_gateway import serve_mcp
        return serve_mcp(store, environ, start_response)
    result = dispatch(store, path, query, method)
    status, headers, body = result or error(404,"This catalog route could not be found.",True)
    start_response(f"{status} {HTTPStatus(status).phrase}",
                   list(headers.items())+[("Content-Length",str(len(body)))])
    return [b"" if method == "HEAD" else body]
