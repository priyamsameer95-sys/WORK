"""Shared production and localhost HTTP behavior for the public catalog."""
from http import HTTPStatus
import os
from pathlib import PurePosixPath
import re
from urllib.error import HTTPError
from urllib.parse import unquote, unquote_plus
from urllib.request import HTTPRedirectHandler, Request, build_opener

from catalog_records import Catalog, browse_page, public_html
from discovery_pages import SITE, as_json

PAGE = re.compile(r"/record/(api|dataset)/([^/]+)")
METADATA = re.compile(r"/api/v2/records/(api|dataset)/([^/]+)")
BROWSE = re.compile(r"/browse/(api|dataset)/([1-9][0-9]{0,7})")
STALE_CACHE = "public, max-age=0, s-maxage=86400, stale-while-revalidate=3600"


def local_catalog(dist):
    return Catalog(lambda name: (dist / name).read_bytes())


class StaticAssetRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def deployment_catalog():
    host = os.environ.get("VERCEL_URL", "")
    trusted_host = re.fullmatch(r"[a-z0-9][a-z0-9-]{0,120}\.vercel\.app", host)
    homes = [f"https://{host}"] if trusted_host else []
    if not homes or os.environ.get("VERCEL_ENV") == "production":
        homes.append(SITE)
    opener = build_opener(StaticAssetRedirect)
    home_index = 0

    def read(name):
        nonlocal home_index
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts or not re.fullmatch(r"[A-Za-z0-9._/-]+", name):
            raise ValueError("Invalid catalog asset")
        for index in range(home_index,len(homes)):
            home = homes[index]
            request = Request(home+"/"+name, headers={"Accept-Encoding":"identity",
                                                      "User-Agent":"Common Indices catalog renderer"})
            try:
                with opener.open(request, timeout=8) as response:
                    home_index = max(index,home_index)
                    return response.read()
            except HTTPError as exc:
                if exc.code == 404:
                    raise FileNotFoundError(name) from exc
                # Standard Vercel protection can protect deployment URLs while
                # the production custom domain remains publicly readable.
                if exc.code not in (302,307,401,403) or index == len(homes)-1:
                    raise
        raise OSError("Could not load the deployment's catalog")

    return Catalog(read)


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
    if path.rstrip("/") == "/api/catalog":
        action = routing.get("_route")
        kind = routing.get("_kind","")
        identity = routing.get("_record","")
        if action == "page":
            path = f"/record/{kind}/{identity}"
        elif action == "metadata":
            path = f"/api/v2/records/{kind}/{identity}"
        elif action == "search":
            path = "/api/v2/search"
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


def send_html(status, body, cache="no-store"):
    headers = {"Content-Type":"text/html; charset=utf-8", "Cache-Control":cache,
               "X-Content-Type-Options":"nosniff"}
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


def dispatch(catalog, path, query="", method="GET"):
    """Return an HTTP response or None when the static server owns the path."""
    if not (path.rstrip("/") in ("/api/catalog","/browse")
            or path.startswith(("/record/","/browse/","/api/v2/"))):
        return None
    machine = path.startswith("/api/")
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
        if path == "/api/v2/search":
            from catalog_search import SearchError, search
            try:
                result = search(query,catalog.read_asset,resolve=catalog.record)
            except SearchError as exc:
                return send_json(exc.status,{"error":str(exc)})
            return send_json(200,result,"public, max-age=0, s-maxage=60")
        match = (METADATA if machine else PAGE).fullmatch(path)
        if match:
            record = catalog.record(*match.groups())
            if record is None:
                return error(404,"This ID does not match an active public record.",machine)
            if machine:
                return send_json(200,record,STALE_CACHE)
            body, canonical = public_html(record)
            if canonical:
                return 308, {"Location":canonical,"Cache-Control":STALE_CACHE}, b""
            return send_html(200,body,STALE_CACHE)
        if path == "/browse":
            return send_html(200,browse_page(catalog),STALE_CACHE)
        match = BROWSE.fullmatch(path)
        if match:
            kind,page = match.groups()
            body = browse_page(catalog,kind,int(page))
            if body is not None:
                return send_html(200,body,STALE_CACHE)
    except (OSError, ValueError, LookupError) as exc:
        print(f"Catalog asset error at {path[:200]}: {exc}")
        return error(503,"The catalog is temporarily unavailable. Try again shortly.",machine)
    return error(404,"This catalog page could not be found.",machine)
