"""Serve an offline indexation candidate on loopback, never as a deployment.

python3 -B index_server.py --candidate /private/run/preview --dist dist --port 8781
"""
import argparse
from contextlib import closing, contextmanager
from dataclasses import replace
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler
import json
import os
from pathlib import Path
import sqlite3
from time import time
from urllib.parse import unquote, urlsplit

from api.catalog import _SEARCH_TABS, _search_redirect
from catalog_http import PAGE, LazyCatalog, dispatch
from index_delivery import Decision, lookup, preview_enabled
from index_policy import POLICY_VERSION
from index_sitemaps import CHILD, SITE, iter_sitemap_entries
from index_static import _Head
from preview_site import DIST, LocalSite, PreviewServer, route


def _file(root, name):
    path = root / name
    if not path.is_relative_to(root) or path.resolve() != path or not path.is_file():
        raise ValueError("Missing or unsafe preview file")
    return path


class ReviewCatalog(LazyCatalog):
    def __init__(self, dist, candidate):
        super().__init__(_file(dist.parent, "catalog_runtime/catalog.pack"))
        self.policy = _file(candidate, "index-policy.sqlite")

    def index_decision(self, row):
        decision = lookup(self.policy, self._catalog().info["catalogSha256"], row)
        if decision and decision.action == "noindex":
            return replace(decision, allow_review=True)
        return decision

    def flag(self, path):
        """Local review only. A retry of the same record never creates another ticket."""
        match = PAGE.fullmatch(path)
        row = self.record(*match.groups()) if match else None
        if not row or row["canonicalUrl"] != SITE + path:
            return 404
        decision = self.index_decision(row)
        if not decision or not decision.allow_review:
            return 409
        queue = self.policy.with_name("enrichment.sqlite")
        if queue.is_symlink():
            raise ValueError("Unsafe queue path")
        key = match.groups()
        with closing(sqlite3.connect(queue, timeout=2)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS flags(
                kind TEXT, id TEXT, created INTEGER NOT NULL, PRIMARY KEY(kind, id)) WITHOUT ROWID""")
            if db.execute("SELECT 1 FROM flags WHERE kind=? AND id=?", key).fetchone():
                return 200
            now = int(time())
            if db.execute("SELECT count(*) FROM flags WHERE created>?", (now - 60,)).fetchone()[0] >= 20:
                return 429
            db.execute("INSERT INTO flags VALUES (?,?,?)", (*key, now))
        return 201

    def check_release(self, dist, report):
        info = self._catalog().info
        digest = sha256(_file(dist, "catalog/index.json").read_bytes()).hexdigest()
        if sha256(self.policy.read_bytes()).hexdigest() != report["runtime_sha256"]:
            raise ValueError("Decision database digest mismatch")
        if (digest != info["catalogSha256"] or digest != report["catalog_sha256"]
                or report["policy"] != POLICY_VERSION or report["mode"] != "offline_review_only"
                or report["production_ready"] is not False):
            raise ValueError("Candidate, static catalog and pack must match")
        with closing(sqlite3.connect(self.policy.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            meta = dict(db.execute("SELECT key,value FROM meta"))
            rows = db.execute("SELECT count(*) FROM decisions").fetchone()[0]
        if (meta.get("schema_version") != "1" or meta.get("policy_version") != POLICY_VERSION
                or meta.get("catalog_sha256") != digest or rows != report["record_count"]
                or rows != sum(info["counts"].values())):
            raise ValueError("Decision coverage or catalog version mismatch")


def _overlay(dist, candidate, report):
    """Expose only verified HTML and XML, never a directory of review artifacts."""
    mapping = json.loads(_file(candidate, "static-map.json").read_bytes())
    headers = json.loads(_file(candidate, "static/static-headers.json").read_bytes())
    if not mapping or set(mapping) != set(headers) or len(mapping) != report["static_count"]:
        raise ValueError("Missing static header or route")
    files = {}
    for public, name in mapping.items():
        expected = "/index.html" if public == "/" else route(public)
        if (not public.startswith("/") or not name.endswith(".html") or expected != "/" + name
                or headers[public] != {"X-Robots-Tag": "index, follow"}):
            raise ValueError("Invalid static overlay route")
        source = _file(dist, name).read_bytes().decode("utf-8")
        url = SITE + public
        staged = _file(candidate, "static/" + name)
        if staged.read_bytes() != _Head(source, url).render(Decision("index", url)).encode():
            raise ValueError("Static overlay does not match the source HTML")
        files[public] = (staged, "text/html; charset=utf-8", headers[public])
    xml = report["xml"]
    for name, data in xml["files"].items():
        if name != "sitemap.xml" and not CHILD.fullmatch(name):
            raise ValueError("Invalid candidate sitemap path")
        path = _file(candidate, "xml/" + name)
        if sha256(path.read_bytes()).hexdigest() != data["sha256"]:
            raise ValueError("Candidate sitemap digest mismatch")
        files["/" + name] = (path, "application/xml; charset=utf-8", {})
    children = {"sitemap.xml"}
    total = 0
    for name, url, _ in iter_sitemap_entries(candidate / "xml"):
        children.add(name)
        total += 1
        if not url.startswith(SITE + "/record/") and url.removeprefix(SITE) not in mapping:
            raise ValueError("Missing static owner for submitted URL")
    if total != xml["total"] or children != set(xml["files"]):
        raise ValueError("Incomplete candidate sitemap manifest")
    return files


class ReviewSite(LocalSite):
    """Use one server-owned snapshot instead of preview_site's global paths."""
    def __init__(self, request, address, server):
        SimpleHTTPRequestHandler.__init__(self, request, address, server, directory=str(server.dist))

    def log_message(self, *args):
        # No access log with query strings or record identifiers.
        pass

    def parse_request(self):
        if not super().parse_request():
            return False
        host = self.headers.get("Host", "")
        if host not in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"):
            self.send_error(403)
            return False
        try:
            path = unquote(self.request_path, errors="strict")
        except UnicodeError:
            self.send_error(404)
            return False
        # The fallback HTTP handler decodes its path again. Never allow a
        # second decoding or a hidden query delimiter to change the target.
        if (not path.startswith("/") or "//" in path or any(c in path for c in "\\%?#")
                or any(ord(c) < 32 or ord(c) == 127 for c in path)
                or any(part.startswith(".") for part in path.split("/"))):
            self.send_error(404)
            return False
        self.public = path
        return True

    def _respond(self, status, headers):
        self.send_response(int(status[:3]))
        for key, value in headers:
            self.send_header(key, value)
        self.end_headers()

    def do_POST(self):
        if not self.public.startswith("/review/enrich/"):
            return super().do_POST()
        if self.headers.get_all("Origin") != ["http://" + self.headers["Host"]]:
            return self.send_error(403)
        if (self.path != self.public or self.headers.get_all("Content-Length") != ["0"]
                or self.headers.get("Transfer-Encoding")):
            return self.send_error(400)
        try:
            status = self.server.catalog.flag(self.public.removeprefix("/review/enrich"))
        except (ValueError, OSError, sqlite3.Error):
            status = 503
        body = {201: b"Added to the local enrichment queue.", 200: b"Already in the local enrichment queue.",
                429: b"Please retry in one minute."}.get(status, b"Unable to queue this listing.")
        self.send_response(status)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if status == 429:
            self.send_header("Retry-After", "60")
        self.end_headers()
        self.wfile.write(body)

    def send_mcp(self):
        if self.request_path.rstrip("/") != "/api/mcp":
            return False
        from agent_gateway import serve_mcp
        env = {"REQUEST_METHOD": self.command, "CONTENT_LENGTH": self.headers.get("Content-Length", ""),
               "CONTENT_TYPE": self.headers.get("Content-Type", ""), "wsgi.input": self.rfile}
        for key in ("Origin", "MCP-Protocol-Version", "MCP-Method", "MCP-Name", "Accept"):
            if key in self.headers:
                env["HTTP_" + key.replace("-", "_").upper()] = self.headers[key]
        for chunk in serve_mcp(self.server.catalog, env, self._respond):
            self.wfile.write(chunk)
        return True

    def send_catalog(self):
        query = urlsplit(self.path).query
        if self.public == "/sources":
            self._respond("301", [("Location", "/directory/sources"), ("Content-Length", "0")])
            return True
        if self.public in _SEARCH_TABS:
            _search_redirect(_SEARCH_TABS[self.public], False, query, self.command, self._respond)
            return True
        if self.public in self.server.overlay:
            target, mime, headers = self.server.overlay[self.public]
            if not target.is_file() or target.resolve() != target:
                self.send_error(503)
                return True
            self._respond("200", [("Content-Type", mime), ("Cache-Control", "no-store"),
                                  ("Content-Length", str(target.stat().st_size)), *headers.items()])
            if self.command != "HEAD":
                with target.open("rb") as stream:
                    self.copyfile(stream, self.wfile)
            return True
        if self.public.lower().startswith("/sitemap"):
            self.send_error(404)
            return True
        if self.send_mcp():
            return True
        result = dispatch(self.server.catalog, self.request_path, query, self.command,
                          client=None if self.bot else self.client_address[0])
        if result is None:
            return False
        status, headers, body = result
        self._respond(str(status), [*headers.items(), ("Content-Length", str(len(body)))])
        if self.command != "HEAD":
            self.wfile.write(body)
        return True

    def send_head(self):
        # Resolve only published assets. A candidate directory is never a static root.
        name = route(self.public) if self.public != "/" else "/index.html"
        try:
            _file(self.server.dist, name.lstrip("/"))
        except ValueError:
            return self.send_error(404)
        self.path = name
        return SimpleHTTPRequestHandler.send_head(self)


@contextmanager
def open_preview(candidate, dist=DIST, port=0):
    """In a dedicated local process, check all inputs before opening a socket."""
    dist = Path(dist).resolve(strict=True)
    candidate = Path(candidate).resolve(strict=True)
    if (os.getenv("VERCEL") or os.getenv("VERCEL_ENV") == "production"
            or candidate.is_relative_to(dist) or dist.is_relative_to(candidate)):
        raise ValueError("Use separate local build and private review directories")
    report = json.loads(_file(candidate, "report.json").read_bytes())
    catalog = ReviewCatalog(dist, candidate)
    env = {"CI_INDEX_PREVIEW": "1", "CI_FEEDBACK_DISABLED": "1"}
    before = {k: os.getenv(k) for k in env}
    try:
        catalog.check_release(dist, report)
        overlay = _overlay(dist, candidate, report)
        os.environ.update(env)
        if not preview_enabled():
            raise ValueError("Local preview unavailable")
        with PreviewServer(("127.0.0.1", port), ReviewSite) as server:
            server.dist, server.catalog, server.overlay = dist, catalog, overlay
            yield server
    finally:
        if catalog._store is not None:
            catalog._store.close()
        for key, value in before.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--dist", type=Path, default=DIST)
    parser.add_argument("--port", type=int, default=8781)
    args = parser.parse_args()
    with open_preview(args.candidate, args.dist, args.port) as preview:
        print(f"Private local review at http://127.0.0.1:{preview.server_port}/", flush=True)
        preview.serve_forever()
