"""Serve the production build locally with the public route aliases, on loopback only."""
import argparse
import json
import re
from io import BytesIO
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from catalog_http import dispatch, local_catalog

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
rules = json.loads((ROOT / "vercel.json").read_text())["rewrites"]
catalog = local_catalog(DIST)


def route(path):
    for rule in rules:
        pattern = re.sub(r":(\w+)", r"(?P<\1>[A-Za-z0-9_.:-]+)", rule["source"])
        match = re.fullmatch(pattern, path)
        if match:
            return re.sub(r":(\w+)", lambda m: match[m[1]], rule["destination"])
    return path


class LocalSite(SimpleHTTPRequestHandler):
    def send_contribution(self):
        url = urlsplit(self.path)
        app = getattr(self.server, "contribution", None)
        if app is None or not (url.path == "/contribute" or url.path.startswith("/contribute/")):
            return False
        length = self.headers.get("Content-Length", "0")
        if not length.isdecimal() or len(length) > 5 or int(length) > 32768:
            self.send_error(413)
            return True
        stream = BytesIO(self.rfile.read(int(length))) if self.command == "POST" else BytesIO()
        environ = {
            "REQUEST_METHOD": self.command, "PATH_INFO": url.path, "QUERY_STRING": url.query,
            "HTTP_HOST": self.headers.get("Host", ""), "HTTP_ORIGIN": self.headers.get("Origin", ""),
            "HTTP_AUTHORIZATION": self.headers.get("Authorization", ""),
            "HTTP_ACCEPT": self.headers.get("Accept", ""),
            "CONTENT_TYPE": self.headers.get("Content-Type", ""), "CONTENT_LENGTH": length,
            "wsgi.input": stream,
        }

        def respond(status, headers):
            self.send_response(int(status[:3]))
            for name, value in headers:
                self.send_header(name, value)
            self.end_headers()

        for chunk in app(environ, respond):
            self.wfile.write(chunk)
        return True

    def do_POST(self):
        if not self.send_contribution():
            self.send_error(405)

    def send_catalog(self):
        url = urlsplit(self.path)
        result = dispatch(catalog,url.path,url.query,self.command)
        if result is None:
            return False
        status,headers,body = result
        self.send_response(status)
        for key,value in headers.items():
            self.send_header(key,value)
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        if self.command!="HEAD":
            self.wfile.write(body)
        return True

    def do_GET(self):
        if not self.send_contribution() and not self.send_catalog():
            super().do_GET()

    def do_HEAD(self):
        if not self.send_contribution() and not self.send_catalog():
            super().do_HEAD()

    def send_head(self):
        path = unquote(urlsplit(self.path).path)
        if any(part in (".", "..") for part in path.split("/")) or "\x00" in path:
            return self.send_error(404)
        name = route(path) if path != "/" else "/index.html"
        target = (DIST / name.lstrip("/")).resolve()
        if not target.is_relative_to(DIST) or not target.is_file():
            return self.send_error(404)
        self.path = name
        return super().send_head()

    def end_headers(self):
        if self.path.startswith(("/catalog/","/metadata/","/api/v1/")):
            self.send_header("Access-Control-Allow-Origin","*")
            self.send_header("X-Robots-Tag","noindex")
        super().end_headers()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DIST), **kwargs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8777)
    parser.add_argument("--contributions-db", type=Path, help="Separate local SQLite test database")
    parser.add_argument("--clerk-dev-env", type=Path, help="Ignored file with the development publishable key")
    parser.add_argument("--clerk-keychain", action="store_true", help="Use the saved development key for verified email")
    args = parser.parse_args()
    if not (DIST / "index.html").is_file():
        parser.error("Build dist with python3 -B publish.py first.")
    with ThreadingHTTPServer(("127.0.0.1", args.port), LocalSite) as server:
        if args.contributions_db:
            from os import environ
            from contributions.identity import Clerk, development_secret
            from contributions.store import Store
            from contributions.web import ContributionApp
            key = environ.get("CLERK_PUBLISHABLE_KEY", "")
            if args.clerk_dev_env:
                key = args.clerk_dev_env.read_text().strip().removeprefix("CLERK_PUBLISHABLE_KEY=")
            auth = Clerk(key, environ.get("CLERK_SECRET_KEY", ""), development=True)
            if args.clerk_keychain:
                auth = Clerk(key, development_secret(auth.issuer), development=True)
            origin = f"http://localhost:{args.port}"
            local_host = f"localhost:{args.port}"
            server.contribution = ContributionApp(Store(str(args.contributions_db.resolve()), sqlite=True),
                auth, lambda req: origin if req["HTTP_HOST"] == local_host else None, preview=True)
        print(f"Common Indices at http://localhost:{args.port}/", flush=True)
        server.serve_forever()
