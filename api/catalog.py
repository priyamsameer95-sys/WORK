"""Vercel Python Function for stable catalog records and search."""
from http import HTTPStatus

from catalog_http import deployment_catalog, dispatch, error

store = deployment_catalog()


def app(environ, start_response):
    method = environ.get("REQUEST_METHOD","GET")
    result = dispatch(store,environ.get("PATH_INFO","/api/catalog"),environ.get("QUERY_STRING",""),method)
    status, headers, body = result or error(404,"This catalog route could not be found.",True)
    start_response(f"{status} {HTTPStatus(status).phrase}",
                   list(headers.items())+[("Content-Length",str(len(body)))])
    return [b"" if method == "HEAD" else body]
