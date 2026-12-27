"""Offline post-build smoke test. Run python3 -B audit_crawl_delivery.py after publish.py.

This exercises the deployment WSGI app and the built files. It cannot measure
actual CDN hits, bot verification, or rules configured in Vercel's dashboard.
"""
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
from wsgiref.util import setup_testing_defaults

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
SITE = "https://commonindices.com"
PACK = "catalog_runtime/catalog.pack"
AGENTS = ("Claude-SearchBot", "Claude-User", "ChatGPT-User", "OAI-SearchBot",
          "PerplexityBot", "Perplexity-User", "Googlebot", "Bingbot",
          "GPTBot", "ClaudeBot", "Google-Agent", "ExaSearchBot", "Claude-Agent", "chatgpt-operator")
RECORDS = {"api": "community-1579", "dataset": "aa9c1df20f70bdd8d0845616"}
REWRITES = (
    ("/record/:kind/:id", "/api/catalog?_route=page&_kind=:kind&_record=:id"),
    ("/browse", "/catalog-entry/index.html"),
    ("/browse/api/1", "/catalog-entry/api.html"),
    ("/browse/dataset/1", "/catalog-entry/dataset.html"),
    ("/browse/:kind/:page", "/api/catalog?_route=browse&_kind=:kind&_record=:page"),
    ("/api/v2/records/:kind/:id", "/api/catalog?_route=metadata&_kind=:kind&_record=:id"),
    ("/api/v2/search", "/api/catalog?_route=search"),
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_deployment():
    config = json.loads((ROOT / "vercel.json").read_bytes())
    require(config["outputDirectory"] == "dist" and
            config["functions"]["api/catalog.py"]["includeFiles"] == PACK,
            "Review the deployment output and catalog bundle")
    expected = [dict(source=src, destination=dst) for src, dst in REWRITES]
    require(config["rewrites"][:len(expected)] == expected and not config.get("redirects")
            and not config.get("routes"), "Review catalog rewrites, order or conditions")
    for rule in config["rewrites"][len(expected):]:
        if rule == {"source": "/auth/:path*", "destination": "/api/auth?__ci_path=:path*"}:
            continue
        require(rule["source"].startswith(("/items", "/api/v1/", "/directory", "/contribute"))
                and "catalog.pack" not in rule["destination"], "Review additional rewrite")
    for rule in config["headers"]:
        require(rule["source"] in {"/records/(.*)", "/catalog/(.*)", "/api/v1/(.*)",
                                   "/metadata/(.*)", "/openapi.json", "/catalog/data/(.*)"},
                "Review new header rule: " + rule["source"])
    assets = [rule for rule in config["headers"] if rule["source"] == "/records/(.*)"]
    require(len(assets) == 1 and assets[0]["headers"] ==
            [{"key": "Cache-Control", "value": "public, max-age=31536000, immutable"}],
            "Hashed assets lost their immutable cache policy")
    require((ROOT / PACK).is_file() and (DIST / "robots.txt").is_file(),
            "Missing site or private snapshot. Run python3 -B publish.py first.")
    require(not DIST.is_symlink() and not any(
        path.name == "catalog.pack" or path.is_symlink() for path in DIST.rglob("*")
    ), "Private catalog or symlink found in public build")


def rewrite(url):
    path, _, query = url.partition("?")
    for src, dst in REWRITES:
        pattern = re.sub(r":(\w+)", r"(?P<\1>[^/]+)", src)
        match = re.fullmatch(pattern, path)
        if match:
            target = re.sub(r":(\w+)", lambda m: match[m[1]], dst)
            return target + ("&" + query if query else "")
    raise ValueError("Missing audited rewrite for " + url)


def request(app, url, agent="Mozilla/5.0", method="GET"):
    route = urlsplit(url)
    environ = dict(REQUEST_METHOD=method, PATH_INFO=route.path, QUERY_STRING=route.query,
                   HTTP_HOST="commonindices.com", HTTP_USER_AGENT=agent, HTTPS="on")
    setup_testing_defaults(environ)
    response = []

    def start(status, headers):
        response.append((int(status[:3]), {k.lower(): v for k, v in headers}))

    body = b"".join(app(environ, start))
    (status, headers), = response
    return status, headers, body


def public(app, url):
    # Entry pages are static rewrites. Compare them with the fallback renderer.
    target = rewrite(url)
    static = target.startswith("/catalog-entry/")
    route = url if static else target
    result = request(app, route)
    status, headers, body = result
    require(status == 200 and int(headers["content-length"]) == len(body), url + " failed")
    if static:
        require((DIST / target[1:]).read_bytes() == body, "Stale static entry: " + url)
    cache = {v.strip() for v in headers["cache-control"].split(",")}
    ttl = 3600 if url.startswith("/api/v2/search") else 86400
    require({"public", "s-maxage=" + str(ttl)} <= cache and not {"no-store", "private", "no-cache"} & cache
            and "set-cookie" not in headers and headers["x-content-type-options"] == "nosniff",
            "Unexpected shared response headers: " + url)
    for agent in AGENTS:
        require(request(app, route, agent) == result, f"{agent} received different content on {url}")
    require(request(app, route, method="HEAD") == (status, headers, b""), "HEAD mismatch: " + url)
    if url.startswith("/api/v2/"):
        require(headers["content-type"].startswith("application/json")
                and headers["access-control-allow-origin"] == "*" and headers["x-robots-tag"] == "noindex",
                "Unexpected metadata headers: " + url)
        return json.loads(body)
    from test_discovery_output import Document
    page = Document(body.decode("utf-8"))
    require(headers["content-type"].startswith("text/html") and "x-robots-tag" not in headers
            and page.canonicals == [SITE + url] and {"index", "follow"} <= page.robots
            and not {"noindex", "nofollow", "none"} & page.robots and page.schemas and page.titles,
            "HTML discovery metadata changed: " + url)
    return page


def audit():
    check_deployment()
    from api.catalog import app, store
    require(store.read_asset("catalog/index.json") == (DIST / "catalog/index.json").read_bytes(),
            "Public manifest and private snapshot differ")
    robots = RobotFileParser()
    robots.parse((DIST / "robots.txt").read_text(encoding="utf-8").splitlines())
    require(SITE + "/sitemap.xml" in (robots.site_maps() or []), "Missing robots sitemap")
    files = ["/sitemap.xml", "/llms.txt", "/llms-full.txt", "/openapi.json", "/catalog/index.json"]
    for path in files:
        require((DIST / path[1:]).is_file(), "Missing discovery file: " + path)
    search = "/api/v2/search?q=weather&limit=2"
    urls = ["/", "/browse", search] + files
    for kind, identity in RECORDS.items():
        urls.extend([f"/record/{kind}/{identity}", f"/api/v2/records/{kind}/{identity}",
                     f"/browse/{kind}/1", f"/browse/{kind}/2"])
    for agent in AGENTS:
        for path in urls:
            restricted = agent in ("GPTBot", "ClaudeBot") and path.startswith(
                ("/browse", "/record/", "/api/v2/records/", "/api/v2/search"))
            require(robots.can_fetch(agent, SITE + path) == (not restricted),
                    f"Unexpected robots.txt policy for {agent} on {path}")

    browse = public(app, "/browse")
    for kind, identity in RECORDS.items():
        first, second = f"/browse/{kind}/1", f"/browse/{kind}/2"
        require(first in browse.anchors and second in public(app, first).anchors
                and first in public(app, second).anchors, "Missing browse links for " + kind)
        html, meta = f"/record/{kind}/{identity}", f"/api/v2/records/{kind}/{identity}"
        page, row = public(app, html), public(app, meta)
        note = public(app, meta+"?include=guidance")
        require(note["canonicalUrl"] == row["canonicalUrl"] and note["id"] == identity
                and note["answer"] and "answer" not in row and "answer" in page.ids,
                "Unexpected guidance delivery on " + meta)
        require(row["id"] == identity and row["kind"] == kind and row["canonicalUrl"] == SITE + html
                and row["metadataUrl"] == SITE + meta and SITE + meta in page.alternates
                and meta in page.anchors, "Record and metadata disagree: " + html)
    require(len(public(app, search)["items"]) == 2, "Weather search failed")

    errors = [(rewrite("/record/api/does-not-exist-ci"), 404),
              (rewrite("/api/v2/records/dataset/does-not-exist-ci"), 404),
              (rewrite("/browse/dataset/0"), 404), (rewrite("/api/v2/search?limit=0"), 400),
              (rewrite("/api/v2/search?_route=page"), 400), ("/" + PACK, 404)]
    for target, expected in errors:
        status, headers, _ = request(app, target)
        require(status == expected and headers["cache-control"] == "no-store" and all(
                headers.get(key, "no-store") == "no-store" for key in ("cdn-cache-control", "vercel-cdn-cache-control"))
                and headers["x-robots-tag"] == "noindex", "Unsafe error response: " + target)


if __name__ == "__main__":
    # Block socket creation and DNS before importing the actual deployment app.
    attempts = []

    def offline(event, args):
        if event.startswith("socket."):
            attempts.append(event)
            raise RuntimeError("Unexpected network call: " + event)

    sys.addaudithook(offline)
    audit()
    require(not attempts, "Network call was attempted")
    print(f"PASS: {len(AGENTS)} agents, record HTML, metadata, browse, search, cache headers, "
          "private pack isolation and error responses. No socket activity.")
