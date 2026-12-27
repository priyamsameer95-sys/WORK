"""Serve the production build locally with the public route aliases, on loopback only."""
import argparse
import json
import re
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
        if not self.send_catalog():
            super().do_GET()

    def do_HEAD(self):
        if not self.send_catalog():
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
    args = parser.parse_args()
    if not (DIST / "index.html").is_file():
        parser.error("Build dist with python3 -B publish.py first.")
    with ThreadingHTTPServer(("127.0.0.1", args.port), LocalSite) as server:
        print(f"Common Indices at http://localhost:{args.port}/", flush=True)
        server.serve_forever()
