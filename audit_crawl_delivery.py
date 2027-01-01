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
CATALOG_BUNDLE = (
    "{catalog_runtime/{catalog.pack,related.json,reviewed.json,index.sqlite,atlas.sqlite,"
    "instant.sqlite,atlas-ready.json,semantic/**,rerank/**,index-policy.sqlite},atlas_engine/**,*atlas*.py,"
    "search_learning.py,source_{citations,health,coverage}_snapshot.json}"
)
ALLOWED = ("Claude-SearchBot", "Claude-User", "ChatGPT-User", "OAI-SearchBot",
           "PerplexityBot", "Perplexity-User", "Googlebot", "Google-Extended")
BLOCKED = ("GPTBot", "ClaudeBot", "Applebot-Extended", "Meta-ExternalAgent", "CCBot", "Bytespider")
OTHER = ("Bingbot", "Google-Agent", "ExaSearchBot", "Claude-Agent", "chatgpt-operator", "Applebot")
RECORDS = {"api": "community-1579", "dataset": "aa9c1df20f70bdd8d0845616"}
LISTINGS = "/(browse|browse/api/1|browse/dataset/1|directory|directory/.*|items|items/.*)"
STATIC_PAGES = (r"/(about|about\.html|agents|agents/|agents/index\.html|browse|browse/api/1|browse/dataset/1|"
                r"directory|directory/.*|items|items/.*|catalog-entry/.*\.html|discovery/.*\.html|guide/.*\.html)")
REWRITES = (
    ("/agents/verify", "/api/contribute?_ci_route=pilot"),
    ("/agents/verify/client.js", "/api/contribute?_ci_route=pilot-js"),
    ("/agents/verify/style.css", "/api/contribute?_ci_route=pilot-css"),
    ("/agents/verify/state", "/api/contribute?_ci_route=pilot-state"),
    ("/agents", "/agents/index.html"),
    ("/about", "/about.html"),
    ("/api/mcp", "/api/catalog?_route=mcp"),
    ("/api/v2/privacy", "/api/catalog?_route=privacy"),
    ("/api/v1/search", "/api/catalog?_route=compact"),
    ("/api/v1/records/:id", "/api/catalog?_route=compact-record&_record=:id"),
    ("/record/:kind/:id", "/api/catalog?_route=page&_kind=:kind&_record=:id"),
    ("/browse", "/catalog-entry/index.html"),
    ("/browse/api/1", "/catalog-entry/api.html"),
    ("/browse/dataset/1", "/catalog-entry/dataset.html"),
    ("/browse/:kind/:page", "/api/catalog?_route=browse&_kind=:kind&_record=:page"),
    ("/api/v2/records/:kind/:id", "/api/catalog?_route=metadata&_kind=:kind&_record=:id"),
    ("/api/v2/instant", "/api/catalog?_route=instant"),
    ("/api/v2/feedback", "/api/catalog?_route=feedback"),
    ("/search/all", "/api/catalog?_route=legacy-all"),
    ("/search/apis", "/api/catalog?_route=legacy-apis"),
    ("/search/datasets", "/api/catalog?_route=legacy-datasets"),
    ("/api/v2/search", "/api/catalog?_route=search"),
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_edge(routes):
    # This rule must cover static files, dynamic requests and all HTTP methods.
    pattern = routes[0]["has"][0]["value"]
    require(routes == [{"src": "/(.*)", "mitigate": {"action": "deny"},
                        "has": [{"type": "header", "key": "user-agent", "value": pattern}]}],
            "Review pre-origin bot enforcement or additional routes")
    blocked = re.compile(pattern)
    for agent in BLOCKED + ALLOWED + OTHER + ("Mozilla",):
        for ua in (agent, agent.lower(), agent.upper(), f"Mozilla/5.0 (compatible; {agent}/1.0)"):
            require(bool(blocked.fullmatch(ua)) == (agent in BLOCKED),
                    "Incorrect edge policy for " + ua)


def check_cache(headers, url):
    vary = {field.strip().lower() for field in headers.get("vary", "").split(",")}
    require(not vary.intersection({"*", "cookie", "authorization", "user-agent"})
            and "set-cookie" not in headers and "www-authenticate" not in headers,
            "Personalized or uncacheable response: " + url)
    if (url.startswith(("/api/v1/records/", "/api/v1/search", "/api/v2/search", "/api/v2/privacy"))
            or (url.startswith("/api/v2/records/") and "include=guidance" in url)):
        require(headers.get("cache-control") == "no-store"
                and "cdn-cache-control" not in headers
                and "vercel-cdn-cache-control" not in headers,
                "Search or privacy endpoint must not be cached: " + url)
        return
    expected = {"public", "s-maxage=86400", "stale-while-revalidate=604800"}
    require("cache-control" in headers and (url.startswith("/api/") or "cdn-cache-control" in headers),
            "Missing public cache policy: " + url)
    # A CDN-specific override takes priority over Cache-Control.
    for key in ("cache-control", "cdn-cache-control", "vercel-cdn-cache-control"):
        if key not in headers:
            continue
        directives = [part.strip().lower() for part in headers[key].split(",")]
        names = [part.partition("=")[0].strip() for part in directives]
        require(expected.issubset(directives) and len(names) == len(set(names))
                and not {"no-store", "private", "no-cache"}.intersection(names),
                f"Unexpected {key} on {url}: {headers[key]}")


def check_deployment():
    config = json.loads((ROOT / "vercel.json").read_bytes())
    require(config["outputDirectory"] == "dist" and
            config["functions"]["api/catalog.py"]["includeFiles"] == CATALOG_BUNDLE,
            "Review the deployment output and catalog bundle")
    expected = [dict(source=src, destination=dst) for src, dst in REWRITES]
    check_edge(config["routes"])
    require(config.get("redirects") == [
        {"source": "/sources", "destination": "/directory/sources", "statusCode": 301},
        {"source": "/directory", "destination": "/", "statusCode": 307}
    ], "Review changes to the sources alias or additional redirects")
    require(config["rewrites"][:len(expected)] == expected,
            "Review catalog rewrites, order or conditions")
    for rule in config["rewrites"][len(expected):]:
        if rule == {"source": "/auth/:path*", "destination": "/api/auth?__ci_path=:path*"}:
            continue
        if rule["source"] in ("/admin", "/admin/:section", "/requests", "/requests/:section"):
            require(rule["destination"].startswith("/api/contribute?_ci_support="),
                    "Review support rewrite")
            continue
        require(rule["source"].startswith(("/items", "/api/v1/", "/directory", "/contribute"))
                and "catalog.pack" not in rule["destination"], "Review additional rewrite")
    styles = (r"/(directory\.css|citations\.css|citations\.js|comparison\.css|comparison\.js|"
              r"contribute/style\.css|preview\.css|artwork\.css)")
    for rule in config["headers"]:
        if rule["source"] in {STATIC_PAGES, r"/index\.html"}:
            require([h["key"] for h in rule["headers"]] == ["Content-Security-Policy-Report-Only"],
                    "Only a report-only policy belongs on static page aliases")
            continue
        require(rule["source"] in {"/", styles, LISTINGS, "/fonts/(.*)", "/records/(.*)",
                                   "/catalog/(.*)", "/api/v1/(.*)", "/metadata/(.*)", "/openapi.json",
                                   "/catalog/data/(.*)", "/agents/openapi.json", "/agents/quickstart.py"},
                "Review new header rule: " + rule["source"])
    listings = [rule for rule in config["headers"] if rule["source"] == LISTINGS]
    require(len(listings) == 1 and set(listings[0]) == {"source", "headers"},
            "Missing or conditional listing cache policy")
    headers = {h["key"].lower(): h["value"] for h in listings[0]["headers"]}
    require(len(headers) == len(listings[0]["headers"]), "Duplicate listing headers")
    check_cache(headers, LISTINGS)
    assets = [rule for rule in config["headers"] if rule["source"] == "/records/(.*)"]
    require(len(assets) == 1 and assets[0]["headers"] ==
            [{"key": "Cache-Control", "value": "public, max-age=31536000, immutable"}],
            "Hashed assets lost their immutable cache policy")


def check_build():
    require((ROOT / PACK).is_file() and (DIST / "robots.txt").is_file(),
            "Missing site or private snapshot. Run python3 -B publish.py first.")
    require(not DIST.is_symlink() and not any(
        path.name == "catalog.pack" or path.suffix == ".sqlite" or path.is_symlink()
        for path in DIST.rglob("*")
    ), "Private catalog or symlink found in public build")
    from test_discovery_output import Document
    sources = Document((DIST / "discovery/sources.html").read_text(encoding="utf-8"))
    require(sources.canonicals == [SITE + "/directory/sources"]
            and "index" in sources.robots and "noindex" not in sources.robots,
            "Sources redirect target is missing its indexable self-canonical")


def rewrite(url):
    path, _, query = url.partition("?")
    for src, dst in REWRITES:
        pattern = re.sub(r":(\w+)", r"(?P<\1>[^/]+)", src)
        match = re.fullmatch(pattern, path)
        if match:
            target = re.sub(r":(\w+)", lambda m: match[m[1]], dst)
            return target + ("&" + query if query else "")
    raise ValueError("Missing audited rewrite for " + url)


def request(app, url, agent="Mozilla/5.0", method="GET", cookie=""):
    route = urlsplit(url)
    environ = dict(REQUEST_METHOD=method, PATH_INFO=route.path, QUERY_STRING=route.query,
                   HTTP_HOST="commonindices.com", HTTP_USER_AGENT=agent, HTTPS="on")
    if cookie:
        environ["HTTP_COOKIE"] = cookie
    setup_testing_defaults(environ)
    response = []

    def start(status, headers):
        values = {k.lower(): v for k, v in headers}
        require(len(values) == len(headers), "Duplicate response headers on " + url)
        response.append((int(status[:3]), values))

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
    check_cache(headers, url)
    require(headers["x-content-type-options"] == "nosniff", "Missing nosniff: " + url)
    require(request(app, route, cookie="__session=preview") == result, "Cookie changed response: " + url)
    for agent in ALLOWED + OTHER:
        require(request(app, route, agent) == result, f"{agent} received different content on {url}")
    require(request(app, route, method="HEAD") == (status, headers, b""), "HEAD mismatch: " + url)
    if url.startswith(("/api/v2/", "/api/v1/search")):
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
    check_build()
    from api.catalog import app, store
    require(store.read_asset("catalog/index.json") == (DIST / "catalog/index.json").read_bytes(),
            "Public manifest and private snapshot differ")
    robots = RobotFileParser()
    policy = (DIST / "robots.txt").read_text(encoding="utf-8").strip()
    robots.parse(policy.splitlines())
    require(robots.site_maps() == [SITE + "/sitemap.xml"]
            and policy.endswith("Sitemap: " + SITE + "/sitemap.xml"), "Missing final robots sitemap")
    default = getattr(robots, "default_entry", None)
    if default is None:
        raise ValueError("Missing default robots policy")
    groups = {name.lower(): [(rule.path, rule.allowance) for rule in entry.rulelines]
              for entry in [*getattr(robots, "entries"), default] for name in entry.useragents}
    for agent in ALLOWED + BLOCKED + ("*",):
        require(groups.get(agent.lower()) == [("/", agent not in BLOCKED)],
                "Missing explicit robots rule for " + agent)
    files = ["/sitemap.xml", "/llms.txt", "/llms-full.txt", "/openapi.json", "/catalog/index.json"]
    for path in files:
        require((DIST / path[1:]).is_file(), "Missing discovery file: " + path)
    search = "/api/v2/search?q=weather&limit=2"
    urls = ["/", "/browse", search] + files
    for kind, identity in RECORDS.items():
        urls.extend([f"/record/{kind}/{identity}", f"/api/v2/records/{kind}/{identity}",
                     f"/browse/{kind}/1", f"/browse/{kind}/2"])
    for agent in ALLOWED + BLOCKED + OTHER:
        for path in urls:
            require(robots.can_fetch(agent, SITE + path) == (agent not in BLOCKED),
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

    compact = public(app, "/api/v1/search?q=groundwater&type=api&limit=2")
    require(compact["count"] == 2 and all(row["url"].startswith(SITE + "/") and row["source_url"]
            for row in compact["results"]), "Missing canonical compact search results")
    errors = [(rewrite("/api/v1/search?q=test&limit=26"), 400),
              (rewrite("/record/api/does-not-exist-ci"), 404),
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
    attempts: list[str] = []

    def offline(event, args):
        if event.startswith("socket."):
            attempts.append(event)
            raise RuntimeError("Unexpected network call: " + event)

    sys.addaudithook(offline)
    audit()
    require(not attempts, "Network call was attempted")
    print(f"PASS: edge policy and robots for {len(ALLOWED) + len(BLOCKED) + len(OTHER)} agents, "
          "record HTML, metadata, browse, search, cache headers, "
          "private pack isolation and error responses. No socket activity.")
