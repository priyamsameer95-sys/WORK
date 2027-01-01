"""Offline public-route checks. Run python3 -B publish.py before this suite."""
import html
import json
import re
import unittest
from collections import deque
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, ClassVar
from urllib.parse import quote, unquote, urljoin, urlsplit
from urllib.robotparser import RobotFileParser
from xml.etree import ElementTree as ET

from catalog_http import LazyCatalog, dispatch, local_catalog

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
SITE = "https://commonindices.com"
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
RULES = json.loads((ROOT / "vercel.json").read_bytes())["rewrites"]
PUBLIC_CONTRIBUTION_ROUTES = {"/contribute", "/contribute/notice", "/contribute/terms"}


SEARCH = ("PerplexityBot", "Perplexity-User", "OAI-SearchBot", "ChatGPT-User",
          "Claude-SearchBot", "Claude-User", "Googlebot", "Google-Extended")
TRAINING = ("GPTBot", "ClaudeBot", "Applebot-Extended", "Meta-ExternalAgent", "CCBot", "Bytespider")


class CrawlerRules(unittest.TestCase):
    def test_explicit_groups_and_default(self):
        from discovery import robots_txt
        robots = robots_txt().decode()
        *groups, sitemap = robots.strip().split("\n\n")
        self.assertEqual(sitemap, "Sitemap: " + SITE + "/sitemap.xml")
        expected = [f"User-agent: {agent}\nAllow: /" for agent in SEARCH + ("*",)]
        expected += [f"User-agent: {agent}\nDisallow: /" for agent in TRAINING]
        self.assertCountEqual(groups, expected)
        rules = RobotFileParser()
        rules.parse(robots.splitlines())
        for agent in SEARCH + TRAINING + ("OtherCrawler",):
            for path in ("/", "/record/api/api-0108", "/api/v1/search?q=weather", "/sitemap.xml"):
                self.assertEqual(rules.can_fetch(agent + "/1.0", SITE + path), agent not in TRAINING)


@lru_cache(maxsize=None)
def resolve(path):
    """Resolve the actual static files and named-path rewrites from vercel.json."""
    path = unquote(path)
    if not path.startswith("/") or ".." in path.split("/") or path.startswith("//"):
        raise ValueError("Invalid local path: " + path)
    targets = [DIST / (path[1:] or "index.html")]
    for rule in RULES:
        pattern = re.sub(r":(\w+)", lambda m: "(?P<" + m[1] + ">[^/]+)", rule["source"])
        match = re.fullmatch(pattern, path)
        if match:
            destination = re.sub(r":(\w+)", lambda m: match[m[1]], rule["destination"])
            targets.append(DIST / destination[1:])
    found = [target for target in targets if target.is_file()]
    if len(found) != 1:
        raise ValueError(f"{path} resolves to {len(found)} files: {found}")
    return found[0]


class Document(HTMLParser):
    """Read server HTML only. Script strings and structured data cannot create links."""

    def __init__(self, source):
        super().__init__()
        self.titles, self.descriptions, self.canonicals, self.schemas = [], [], [], []
        self.anchors, self.assets, self.alternates = set(), set(), set()
        self.ids, self.robots = set(), set()
        self.capture = None
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get('id'):
            self.ids.add(a['id'])
        if tag == "title":
            self.capture = self.titles
            self.capture.append("")
        elif tag == "script" and a.get("type") == "application/ld+json":
            self.capture = self.schemas
            self.capture.append("")
        elif tag == "link" and "href" in a:
            self.assets.add(a["href"])
            if a.get("rel") == "canonical":
                self.canonicals.append(a["href"])
            elif a.get("rel") == "alternate" and a.get("type") == "application/json":
                self.alternates.add(a["href"])
        elif tag == "meta" and a.get("name") == "description":
            self.descriptions.append(a.get("content", ""))
        elif tag == "meta" and a.get("name") in ("robots", "googlebot"):
            self.robots.update(re.split(r"[\s,]+", a.get("content", "").lower()))
        elif tag == "a" and "href" in a:
            self.anchors.add(a["href"])
        elif tag in ("img", "script") and "src" in a:
            self.assets.add(a["src"])

    def handle_data(self, text):
        if self.capture is not None:
            self.capture[-1] += text

    def handle_endtag(self, tag):
        if tag in ("title", "script"):
            self.capture = None


@unittest.skipUnless(DIST.is_dir(), "Build dist with python3 -B publish.py first")
class PublishedDiscovery(unittest.TestCase):
    urls: ClassVar[dict[str, Document]]
    unlisted: ClassVar[set[str]]
    catalog: ClassVar[LazyCatalog]

    @classmethod
    def setUpClass(cls):
        resolve.cache_clear()
        cls.urls = {}
        cls.catalog=local_catalog(DIST)
        files = set()
        root = ET.parse(resolve("/sitemap.xml")).getroot()
        if root.tag != NS + "sitemapindex" or not len(root):
            raise ValueError("Missing sitemap index")
        for item in root:
            loc = item.findtext(NS + "loc")
            if not loc:
                raise ValueError("Missing sitemap location in index")
            path = cls.public_path(loc)
            # The complete dynamic catalog is checked against every bulk row in
            # test_catalog_feeds. This suite checks the curated HTML and links.
            if path.endswith(".gz"):
                continue
            urls = ET.parse(resolve(path)).getroot()
            if urls.tag != NS + "urlset" or not 1 <= len(urls) <= 50000:
                raise ValueError("Invalid sitemap: " + loc)
            for entry in urls:
                url = entry.findtext(NS + "loc")
                if not url:
                    raise ValueError("Missing URL in sitemap: " + loc)
                target = cls.public_path(url)
                if target.startswith("/record/"):
                    continue
                if target=="/browse":
                    status,_,body=dispatch(cls.catalog,target)
                    if status!=200 or url in cls.urls:
                        raise ValueError("Invalid full catalog navigation")
                    cls.urls[url]=Document(body.decode())
                    continue
                file = resolve(target)
                if url in cls.urls or file in files or file.suffix != ".html":
                    raise ValueError("Duplicate or non-HTML sitemap target: " + url)
                files.add(file)
                cls.urls[url] = Document(file.read_text(encoding="utf-8"))

        # Include these pages in the same link, schema and reachability checks
        # as the original directory, while enforcing the sitemap boundary.
        from comparison_pages import INDEX, pilot_guides
        from reach_locales import LOCALES, localized_path
        new_paths = [INDEX + "/" + q["slug"] for q in pilot_guides()]
        new_paths.extend(localized_path(slug) for slug in LOCALES)
        cls.unlisted = {SITE + path for path in new_paths}
        if len(cls.unlisted) != 10 or cls.unlisted.intersection(cls.urls):
            raise ValueError("Unexpected change to unlisted guides or existing sitemap")
        for path in new_paths:
            cls.urls[SITE+path] = Document(resolve(path).read_text(encoding="utf-8"))

    @staticmethod
    def public_path(url):
        path = urlsplit(url).path
        if url != SITE + path or not path.startswith("/") or re.search(r"\s", url):
            raise ValueError("Expected a clean absolute public URL: " + repr(url))
        return path

    def test_script_free_home_routes(self):
        text = resolve("/").read_text(encoding="utf-8")
        fallback = text.split("<noscript>", 1)[1].split("</noscript>", 1)[0]
        self.assertIn("body.start :is(main,.home-footer,.home-nav){display:none}", fallback)
        self.assertNotIn("<button", fallback)
        anchors = Document(fallback).anchors
        self.assertTrue({"/browse", "/directory/sources", "/catalog/schema.json",
                         "/catalog/index.json", *PUBLIC_CONTRIBUTION_ROUTES}.issubset(anchors))
        self.assertFalse({"/directory", "/items", "/directory/guides", "/directory/guides#compare"} & anchors)
        for link in anchors:
            if link.startswith("/") and link not in PUBLIC_CONTRIBUTION_ROUTES:
                self.assertTrue(resolve(link).is_file(), link)

    def test_metadata(self):
        for url, page in self.urls.items():
            with self.subTest(url=url):
                self.assertEqual(page.canonicals, [url])
                if url in self.unlisted:
                    self.assertTrue({"noindex", "follow"} <= page.robots)
                    self.assertFalse(page.robots & {"index", "nofollow", "none"})
                else:
                    self.assertFalse(page.robots & {"noindex", "nofollow", "none"})
                for fields in (page.titles, page.descriptions):
                    self.assertEqual(len(fields), 1)
                    self.assertTrue(fields[0].strip())
                pages: list[dict[str, Any]] = []
                for schema in page.schemas:
                    data = json.loads(schema)
                    self.assertEqual(data["@context"], "https://schema.org")
                    pages.extend(n for n in data["@graph"] if n["@type"] in ("WebPage", "CollectionPage"))
                self.assertEqual([n["url"] for n in pages], [url])
                self.assertTrue(pages[0]["description"].strip())

    def test_colliding_api_and_dataset_descriptions_are_distinct(self):
        pairs = [
            ("/directory/apis/api-0004", "/directory/datasets/e8aad11c0b9a711273c89d9c"),
            ("/directory/apis/api-0019", "/directory/datasets/8bda4b87f13faaab8163f80d"),
            ("/directory/datasets/07548863eb5c44849179f852", "/directory/datasets/9f2b18ea393af5defffb9b36"),
        ]
        for left, right in pairs:
            with self.subTest(left=left, right=right):
                left_page, right_page = self.urls[SITE+left], self.urls[SITE+right]
                self.assertNotEqual(left_page.descriptions, right_page.descriptions)
                self.assertTrue(left_page.descriptions[0])
                self.assertTrue(right_page.descriptions[0])

    def test_agent_and_climate_landing_pages_are_discoverable(self):
        agent_url = SITE + "/agents"
        self.assertIn(agent_url, self.urls, "The agent page should be in the sitemap")
        agent = self.urls[agent_url]
        self.assertIn("MCP Server for Public Data", agent.titles[0])
        self.assertTrue({"/directory/apis", "/directory/datasets", "/directory/topics/climate"}
                        <= agent.anchors)
        for path in ("/directory/apis", "/directory/datasets"):
            self.assertIn("/agents", self.urls[SITE + path].anchors)
        climate = self.urls[SITE + "/directory/topics/climate"]
        self.assertTrue({"/agents", "/directory/apis/env-climate-data-online", "/items/community-0"}
                        <= climate.anchors)
        source = resolve("/directory/topics/climate").read_text(encoding="utf-8")
        self.assertIn("San Francisco Bay Area", source)
        self.assertIn("historical station observations", source)

    def test_directory_redirect_and_localized_guides(self):
        from reach_locales import BASE, LOCALES, localized_path
        config = json.loads((ROOT / "vercel.json").read_bytes())
        self.assertNotIn(SITE + "/directory", self.urls)
        self.assertIn({"source": "/directory", "destination": "/", "statusCode": 307},
                      config["redirects"])
        for slug, language in LOCALES.items():
            page = self.urls[SITE + localized_path(slug)]
            self.assertIn(BASE + slug, page.anchors)
            self.assertIn("/agents", page.anchors)
            self.assertNotIn("/directory", page.anchors)
            label = {"fr": "Connecter une IA", "pt-BR": "Conectar IA"}[language]
            self.assertIn(label, resolve(localized_path(slug)).read_text(encoding="utf-8"))

    def test_documented_api_operations_are_visible_in_static_html(self):
        source = resolve("/directory/apis/community-1868").read_text(encoding="utf-8")
        self.assertIn("Documented operations", source)
        self.assertIn("GET /v1/search", source)
        self.assertIn("GET /v1/substances/de/1085", source)
        self.assertIn("GET /v1/crops/fr/Vigne", source)
        self.assertIn("GET /v1/changes", source)
        self.assertIn("https://cropauth-api.axolo6.workers.dev/", source)
        self.assertNotIn("No public example is listed", source)
        noaa = resolve("/directory/apis/community-2731").read_text(encoding="utf-8")
        self.assertIn("GET /api/prod/datagetter", noaa)

    def test_cross_page_api_and_dataset_links_name_the_type(self):
        cases = [
            ("/directory/topics/business", "/directory/datasets/e8aad11c0b9a711273c89d9c", "Dataset"),
            ("/directory/apis/api-0019", "/directory/apis/api-0066", "API"),
            ("/directory/apis/api-0024", "/directory/apis/api-0003", "API"),
        ]
        for page, target, label in cases:
            with self.subTest(page=page, target=target):
                source = resolve(page).read_text(encoding="utf-8")
                match = re.search(r'<a href="'+re.escape(target)+r'"[^>]*>(.*?)</a>', source, re.S)
                if match is None:
                    self.fail(f"Missing link to {target} on {page}")
                text = html.unescape(re.sub(r"<[^>]+>", "", match[1]))
                self.assertIn(" · "+label, text)
                self.assertIn(label+" MoSPI", text)

    def test_internal_links_and_reachability(self):
        edges: dict[str, set[str]] = {}
        identifiers = {r["canonicalUrl"]:r["kind"]+":"+r["id"]
                       for r in json.loads(resolve("/catalog/pages.json").read_bytes())["records"]}
        agents = Document(resolve("/agents").read_text(encoding="utf-8"))
        self.assertEqual(agents.canonicals, [SITE + "/agents"])
        about = Document(resolve("/about").read_text(encoding="utf-8"))
        self.assertEqual(about.canonicals, [SITE + "/about"])
        pages = {**self.urls, SITE + "/agents": agents, SITE + "/about": about}
        for url, page in pages.items():
            edges[url] = set()
            for href in page.anchors | page.assets:
                dest = urlsplit(urljoin(url, href))
                if dest.hostname != "commonindices.com":
                    continue
                self.assertEqual(dest.scheme, "https", (url, href))
                if dest.path in PUBLIC_CONTRIBUTION_ROUTES or dest.path == "/agents/verify":
                    self.assertTrue(any(re.fullmatch(rule["source"].replace(":path(", "("), dest.path)
                                        for rule in RULES if rule["destination"].startswith("/api/contribute?")))
                    continue
                if dest.path == "/api/v1/search" or dest.path.startswith((
                        "/browse/", "/api/v1/records/", "/api/v2/", "/record/")):
                    response = dispatch(self.catalog, dest.path, dest.query)
                    self.assertIsNotNone(response, (url, href))
                    self.assertEqual(response[0], 200, (url, href))
                    continue
                if dest.path=="/browse":
                    edges[url].add(SITE+"/browse")
                    continue
                try:
                    target = resolve(dest.path or "/")
                except ValueError as err:
                    self.fail(f"Broken link from {url}: {err}")
                if href in page.anchors and target.suffix == ".html":
                    target_url = SITE + (dest.path or "/")
                    self.assertTrue(target_url in pages, f"Unlisted page from {url}: {target_url}")
                    if dest.path == "/directory/guides" and dest.fragment.startswith("build="):
                        self.assertIn("cmp-builder", pages[target_url].ids)
                        self.assertEqual(unquote(dest.fragment), "build=" + identifiers[url], href)
                    elif dest.fragment and dest.path != "/":
                        self.assertIn(unquote(dest.fragment), pages[target_url].ids, (url, href))
                    edges[url].add(target_url)
        start = SITE + "/"
        self.assertIn(SITE + "/directory/sources", edges[start])
        self.assertIn(SITE + "/about", edges[start])
        collections = {SITE + path for path in ("/directory/topics", "/directory/countries",
                       "/directory/apis", "/directory/datasets", "/items", "/directory/guides")}
        self.assertTrue(collections <= edges[SITE + "/directory/sources"])
        queue, reached = deque([start]), {start}
        while queue:
            new = edges[queue.popleft()] - reached
            reached.update(new)
            queue.extend(new)
        missing = sorted(set(pages) - reached)
        self.assertFalse(missing, f"{len(missing)} orphan pages: {missing[:8]}")

    def test_record_and_guide_links(self):
        catalog = json.loads(resolve("/catalog/pages.json").read_bytes())
        self.assertEqual(catalog["count"], len(catalog["records"]))
        seen: set[str] = set()
        for row in catalog["records"]:
            url, metadata = row["canonicalUrl"], row["metadataUrl"]
            with self.subTest(url=url):
                self.assertNotIn(url, seen)
                seen.add(url)
                page = self.urls[url]
                self.assertEqual(page.alternates, {metadata})
                links = {urljoin(url, href) for href in page.anchors}
                self.assertIn(metadata, links)
                record = json.loads(resolve(self.public_path(metadata)).read_bytes())
                self.assertEqual(urljoin(url, record["canonicalUrl"]), url)
                self.assertEqual(urljoin(url, record["metadataUrl"]), metadata)
                self.assertEqual(record["kind"], row["kind"])
                view = {"api": "s", "dataset": "d"}[row["kind"]]
                target = f"{SITE}/#view={view}&id={int(record['position'])}"
                self.assertEqual(urljoin(url, record["interactiveUrl"]), target)
                self.assertIn(target + "&from=" + quote(urlsplit(url).path, safe=""), links)
        pages = {u for u in self.urls if u.startswith((
            SITE + "/items/", SITE + "/directory/apis/", SITE + "/directory/datasets/"))}
        self.assertTrue(pages)
        self.assertEqual(pages, seen)
        guides = json.loads(resolve("/api/v1/items").read_bytes())["items"]
        self.assertEqual({SITE + "/items/" + key for key in guides},
                         {p for p in pages if p.startswith(SITE + "/items/")})

    def test_directory_content_and_jumps(self):
        for url,page in self.urls.items():
            path = self.public_path(url)
            if not path.startswith("/directory/"):
                continue
            with self.subTest(url=url):
                source = resolve(path).read_text(encoding="utf-8")
                if path.startswith(("/directory/topics/", "/directory/countries/")):
                    spans = re.findall(
                        r'<span class="row-title" [^>]*>(.*?)(?:</span>\s*<span class="row-note"|</span></a>)',
                        source,
                    )
                    titles = [html.unescape(re.sub(r"<[^>]+>", "", content)) for content in spans]
                    self.assertEqual(len(titles),len({x.casefold() for x in titles}))
                    self.assertEqual(len([a for a in page.anchors if a.startswith("/#")]), 1)
                    if "/#q=" in source:
                        self.assertIn("for the words", source)
                    if path == "/directory/countries/india":
                        self.assertIn("/#tab=all&country=India",page.anchors)
                if path in ("/directory/apis", "/directory/datasets"):
                    for a in page.anchors:
                        if a.startswith("/directory/topics/"):
                            self.assertEqual(urlsplit(a).fragment,path.split("/")[-1])
                if not path.startswith(("/directory/apis/","/directory/datasets/")):
                    continue
                for key in ("Access","Format"):
                    self.assertIn("<dt>"+key+"</dt>",source)
                self.assertIn('<div class="actions"><a href="/directory/topics/',source)
                metadata = next(iter(page.alternates))
                record = json.loads(resolve(self.public_path(metadata)).read_bytes())
                if re.search(r"[가-힣]",record["title"]):
                    heading_match = re.search(r'(<h1 [^>]*>)(.*?)</h1>', source)
                    if heading_match is None:
                        self.fail(f"Missing title heading on {path}")
                    element, heading = heading_match.groups()
                    self.assertEqual(html.unescape(re.sub(r"<[^>]+>","",heading)),record["title"])
                    if re.search(r"[A-Za-z]",record["title"]):
                        self.assertNotIn('lang="ko"',element)
                        self.assertIn('<span lang="ko">',heading)
                        self.assertNotRegex(re.sub(r'<span lang="ko">.*?</span>',"",heading),r"[가-힣]")
                    else:
                        self.assertIn('lang="ko"',element)
                if record.get("exampleUrl"):
                    self.assertIn(html.escape(record["exampleUrl"]),source)
                if record.get("previewControls"):
                    self.assertIn("Edit preview inputs",source)
                    optional = sum(bool(c.get("optional")) for c in record["previewControls"])
                    if optional:
                        self.assertIn(f"<summary>Optional inputs ({optional})</summary>",source)
                if record.get("identifier") == "bin-collection-calendar":
                    self.assertIn("Check the collection day and next bin dates for a Brisbane address.",source)
                    self.assertIn("<code>property_id</code>",source)

    def test_crawler_entry_points(self):
        token = "googleb8eb0fb552c3fe7f.html"
        self.assertEqual(resolve("/" + token).read_bytes(), ("google-site-verification: " + token).encode())
        robots = resolve("/robots.txt").read_text(encoding="utf-8")
        from discovery import robots_txt
        self.assertEqual(robots, robots_txt().decode())
        rules = RobotFileParser()
        rules.parse(robots.splitlines())
        urls = ["/", "/robots.txt", "/sitemap.xml", "/record/api/api-0108",
                "/record/dataset/91fe6d440e7188c8ae194941", "/browse", "/browse/dataset/2",
                "/api/v2/records/dataset/123", "/api/v2/search?q=weather", "/api/v1/search?q=weather",
                "/api/mcp", "/catalog/data/0001.jsonl.gz", "/catalog/services/0001.json",
                "/catalog/lookup/dataset/57c.txt.gz", "/catalog/search/index.json",
                "/googleb8eb0fb552c3fe7f.html", "/items/community-0", "/directory",
                "/directory/apis/community-1868", "/catalog/index.json", "/catalog/pages.json",
                "/records/asset.txt", "/llms.txt", "/openapi.json"]
        urls.extend("/" + path.name for path in sorted(DIST.glob("sitemap-*.xml*")))
        for agent in TRAINING + SEARCH + ("Bingbot", "OtherCrawler", "Googlebot-Image",
                                         "GoogleOther", "Google-InspectionTool", "Claude-Agent"):
            for path in urls:
                with self.subTest(agent=agent, path=path):
                    self.assertEqual(rules.can_fetch(agent, SITE + path), agent not in TRAINING)

    def test_comparisons_from_relevant_topics_and_machine_guides(self):
        from discovery_pages import slug
        questions = json.loads((ROOT / "discovery_guides.json").read_bytes())
        rows = json.loads(resolve("/catalog/pages.json").read_bytes())["records"]
        topics = {r["canonicalUrl"]: slug(r["topic"]) for r in rows if "/items/" in r["canonicalUrl"]}
        brief, full = [resolve(path).read_text(encoding="utf-8") for path in ("/llms.txt", "/llms-full.txt")]
        for q in questions:
            path = "/directory/guides/"+q["slug"]
            self.assertTrue(resolve(path).is_file())
            for guide in (brief, full):
                self.assertIn(SITE+path, guide)
                self.assertIn(q["answer"], guide)
            self.assertIn(q["caution"], full)
            for option in q["options"]:
                self.assertIn(option["how"], full)
                hub = "/directory/topics/"+topics[SITE+"/items/"+option["id"]]
                self.assertIn(path, Document(resolve(hub).read_text(encoding="utf-8")).anchors)


if __name__ == "__main__":
    if not DIST.is_dir():
        raise SystemExit("Run python3 -B publish.py first")
    unittest.main()
