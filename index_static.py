"""Create a private static preview overlay for explicitly approved HTML pages.

Eligibility and traffic protection belong to the policy builder. This stage
also checks the current release's routes, featured membership, canonical URL
and existing directives. It never writes to dist or changes Vercel settings.
"""
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from index_delivery import Decision
from index_sitemaps import MAX_BYTES, NS, SITE

_FIXED = {
    "/": "index.html",
    "/agents": "agents/index.html",
    "/browse": "catalog-entry/index.html",
    "/directory": "discovery/index.html",
    "/items": "guide/index.html",
    **{"/directory/" + name: "discovery/" + name + ".html"
       for name in ("sources", "topics", "countries", "guides", "apis", "datasets")},
}
_HUB = re.compile(r"/directory/(topics|countries|guides)/[a-z0-9][a-z0-9-]*")
_DETAIL = re.compile(r"/(items|directory/apis|directory/datasets)/([a-zA-Z0-9][a-zA-Z0-9_.:-]{0,199})")


def _source(dist, relative):
    path = dist / relative
    if path.resolve() != path or not path.is_file():
        raise ValueError("Missing or linked static file: " + relative)
    return path


def _hubs(dist):
    # Pilot and localized guides are intentionally omitted from this inventory.
    path = _source(dist, "sitemap-pages-1.xml")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Core inventory exceeds the reviewed size limit")
    raw = path.read_bytes()
    if b"<!DOCTYPE" in raw or b"\0" in raw:
        raise ValueError("Unexpected core inventory encoding or declaration")
    root = ElementTree.fromstring(raw.decode("utf-8"))
    if root.tag != f"{{{NS}}}urlset":
        raise ValueError("Invalid core inventory")
    return {entry.findtext(f"{{{NS}}}loc") for entry in root}


def _featured(dist):
    data = json.loads(_source(dist, "catalog/pages.json").read_bytes())
    records = data["records"]
    owners = {row["canonicalUrl"]: row["kind"] for row in records}
    if len(owners) != len(records) or len(owners) != data["count"]:
        raise ValueError("Ambiguous or incomplete featured inventory")
    return owners


class _Head(HTMLParser):
    """Locate only the actual robots element. Preserve every other source byte."""
    def __init__(self, source, url):
        super().__init__()
        self.source = source
        self.url = url
        self.in_head = self.closed = False
        self.robots = None
        self.canonical = False
        self.feed(source)
        self.close()
        if not self.closed or not self.robots or not self.canonical:
            raise ValueError("Incomplete head for " + url)

    def handle_endtag(self, tag):
        if tag == "head":
            if not self.in_head:
                raise ValueError("Unexpected head end for " + self.url)
            self.in_head, self.closed = False, True

    def handle_starttag(self, tag, attrs):
        if tag == "head":
            if self.in_head or self.closed:
                raise ValueError("Duplicate head for " + self.url)
            self.in_head = True
        if self.in_head and tag in ("body", "template", "noscript", "base"):
            raise ValueError("Ambiguous head content for " + self.url)
        if tag not in ("link", "meta"):
            return
        fields = {key: value or "" for key, value in attrs}
        if len(fields) != len(attrs):
            raise ValueError("Duplicate metadata attribute for " + self.url)
        if tag == "link" and "canonical" in fields.get("rel", "").lower().split():
            if not self.in_head or self.canonical or fields.get("href") != self.url:
                raise ValueError("Invalid canonical for " + self.url)
            self.canonical = True
        if tag != "meta":
            return
        name = fields.get("name", "").lower().strip()
        if fields.get("http-equiv", "").lower().strip() in ("refresh", "x-robots-tag"):
            raise ValueError("Redirect or conflicting metadata for " + self.url)
        if "bot" in name or name == "slurp":
            tokens = {s.strip().lower() for s in fields.get("content", "").split(",")}
            if (not self.in_head or self.robots or name != "robots"
                    or not {"index", "follow"} <= tokens
                    or tokens - {"index", "follow", "max-image-preview:large", "max-snippet:-1"}):
                raise ValueError("Restricted or ambiguous robots policy for " + self.url)
            line, column = self.getpos()
            offset = sum(len(part) + 1 for part in self.source.split("\n", line - 1)[:-1]) + column
            self.robots = (offset, offset + len(self.get_starttag_text()))

    def render(self, decision):
        first, last = self.robots
        meta = f'<meta name="robots" content="{decision.robots_meta}">'
        return self.source[:first] + meta + self.source[last:]


def stage_static(dist: Path, output: Path, urls) -> dict[str, str]:
    """Return public paths mapped to staged relative files plus a JSON header overlay."""
    dist, output = Path(dist).resolve(strict=True), Path(output)
    if output.resolve().is_relative_to(dist) or output.is_symlink():
        raise ValueError("Static overlay must be separate from the live build")
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("Static overlay needs an empty or new directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    hubs = featured = None
    staged, headers, seen = {}, {}, set()
    with TemporaryDirectory(prefix=".static-preview-", dir=output.parent) as tmp:
        stage = Path(tmp) / "files"
        stage.mkdir()
        for url in urls:
            if not isinstance(url, str) or not url.startswith(SITE + "/"):
                raise ValueError("Expected an absolute canonical URL")
            path = url.removeprefix(SITE)
            if path in _FIXED or _HUB.fullmatch(path):
                if hubs is None:
                    hubs = _hubs(dist)
                if url not in hubs:
                    raise ValueError("Unlisted collection or pilot: " + path)
                relative = _FIXED.get(path, "discovery/" + path.removeprefix("/directory/") + ".html")
            elif match := _DETAIL.fullmatch(path):
                if featured is None:
                    featured = _featured(dist)
                kind = featured.get(url)
                if kind not in ("api", "dataset") or match[1] not in ("items", "directory/" + kind + "s"):
                    raise ValueError("Unapproved featured owner: " + path)
                prefix = "guide/" if match[1] == "items" else "discovery/" + kind + "s/"
                relative = prefix + match[2] + ".html"
            else:
                raise ValueError("Unexpected static route: " + path)
            if path in staged or relative in seen:
                raise ValueError("Duplicate static owner: " + path)
            seen.add(relative)
            source = _source(dist, relative).read_bytes().decode("utf-8")
            decision = Decision("index", url)
            page = _Head(source, url).render(decision)
            dest = stage / relative
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(page.encode("utf-8"))
            staged[path] = relative
            headers[path] = {"X-Robots-Tag": decision.robots_header}
        if not staged:
            raise ValueError("No approved static pages")
        (stage / "static-headers.json").write_text(json.dumps(headers, sort_keys=True) + "\n", encoding="utf-8")
        stage.rename(output)
    return staged
