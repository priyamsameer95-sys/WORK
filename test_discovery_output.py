"""Offline public-route checks. Run python3 -B publish.py before this suite."""
import json
import re
import unittest
from collections import deque
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
SITE = "https://commonindices.com"
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
RULES = json.loads((ROOT / "vercel.json").read_bytes())["rewrites"]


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
        self.robots = set()
        self.capture = None
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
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
    @classmethod
    def setUpClass(cls):
        resolve.cache_clear()
        cls.urls = {}
        files = set()
        root = ET.parse(resolve("/sitemap.xml")).getroot()
        if root.tag != NS + "sitemapindex" or not len(root):
            raise ValueError("Missing sitemap index")
        for item in root:
            loc = item.findtext(NS + "loc")
            path = cls.public_path(loc)
            urls = ET.parse(resolve(path)).getroot()
            if urls.tag != NS + "urlset" or not 1 <= len(urls) <= 50000:
                raise ValueError("Invalid sitemap: " + loc)
            for entry in urls:
                url = entry.findtext(NS + "loc")
                file = resolve(cls.public_path(url))
                if url in cls.urls or file in files or file.suffix != ".html":
                    raise ValueError("Duplicate or non-HTML sitemap target: " + url)
                files.add(file)
                cls.urls[url] = Document(file.read_text(encoding="utf-8"))

    @staticmethod
    def public_path(url):
        path = urlsplit(url).path
        if url != SITE + path or not path.startswith("/") or re.search(r"\s", url):
            raise ValueError("Expected a clean absolute public URL: " + repr(url))
        return path

    def test_metadata(self):
        for url, page in self.urls.items():
            with self.subTest(url=url):
                self.assertEqual(page.canonicals, [url])
                self.assertFalse(page.robots & {"noindex", "nofollow", "none"})
                for fields in (page.titles, page.descriptions):
                    self.assertEqual(len(fields), 1)
                    self.assertTrue(fields[0].strip())
                pages = []
                for schema in page.schemas:
                    data = json.loads(schema)
                    self.assertEqual(data["@context"], "https://schema.org")
                    pages.extend(n for n in data["@graph"] if n["@type"] in ("WebPage", "CollectionPage"))
                self.assertEqual([n["url"] for n in pages], [url])
                self.assertTrue(pages[0]["description"].strip())

    def test_internal_links_and_reachability(self):
        edges = {}
        for url, page in self.urls.items():
            edges[url] = set()
            for href in page.anchors | page.assets:
                dest = urlsplit(urljoin(url, href))
                if dest.hostname != "commonindices.com":
                    continue
                self.assertEqual(dest.scheme, "https", (url, href))
                try:
                    target = resolve(dest.path or "/")
                except ValueError as err:
                    self.fail(f"Broken link from {url}: {err}")
                if href in page.anchors and target.suffix == ".html":
                    target_url = SITE + (dest.path or "/")
                    self.assertTrue(target_url in self.urls, f"Unlisted page from {url}: {target_url}")
                    edges[url].add(target_url)
        start = SITE + "/"
        self.assertIn(SITE + "/directory", edges[start])
        queue, reached = deque([start]), {start}
        while queue:
            new = edges[queue.popleft()] - reached
            reached.update(new)
            queue.extend(new)
        missing = sorted(set(self.urls) - reached)
        self.assertFalse(missing, f"{len(missing)} orphan pages: {missing[:8]}")

    def test_record_and_guide_links(self):
        catalog = json.loads(resolve("/catalog/pages.json").read_bytes())
        self.assertEqual(catalog["count"], len(catalog["records"]))
        seen = set()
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
                self.assertIn(target, links)
        pages = {u for u in self.urls if u.startswith((
            SITE + "/items/", SITE + "/directory/apis/", SITE + "/directory/datasets/"))}
        self.assertTrue(pages)
        self.assertEqual(pages, seen)
        guides = json.loads(resolve("/api/v1/items").read_bytes())["items"]
        self.assertEqual({SITE + "/items/" + key for key in guides},
                         {p for p in pages if p.startswith(SITE + "/items/")})

    def test_crawler_entry_points(self):
        token = "googleb8eb0fb552c3fe7f.html"
        self.assertEqual(resolve("/" + token).read_bytes(), ("google-site-verification: " + token).encode())
        robots = resolve("/robots.txt").read_text(encoding="utf-8")
        self.assertIn("Sitemap: " + SITE + "/sitemap.xml", robots.splitlines())


if __name__ == "__main__":
    if not DIST.is_dir():
        raise SystemExit("Run python3 -B publish.py first")
    unittest.main()
