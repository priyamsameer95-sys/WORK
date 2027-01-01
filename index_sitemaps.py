"""Offline sitemap generation and verification for an approved URL inventory.

Callers own eligibility, canonical ownership and delivery checks. This module
accepts a sorted stream, writes a separate candidate directory and reads back
each emitted byte stream. Nothing here updates a serving release or contacts
providers, Google or external schema servers.
"""
from contextlib import closing
from datetime import date, datetime, timezone
from functools import lru_cache
import gzip
import hashlib
from html import escape
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from urllib.parse import unquote
import zlib

SITE = "https://commonindices.com"
NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
SEGMENTS = ("apis-verified", "core", "featured")
MAX_URLS = 25_000
MAX_BYTES = 10_000_000
MAX_CHILDREN = 50_000
SCHEMAS = Path(__file__).resolve().parent / "sitemap_schemas"
HEADER = '<?xml version="1.0" encoding="UTF-8"?>\n'
START = (HEADER + f'<urlset xmlns="{NS}">\n').encode()
END = b'</urlset>\n'
CHILD = re.compile(r"sitemap-[a-z0-9-]+\.xml(?:\.gz)?")
ILLEGAL_PATH = re.compile(r'[\s\x00-\x1f\x7f\\?#<>"\x60{}|^]')
BAD_ESCAPE = re.compile(r"%(?![0-9A-F]{2})|%(?:2F|5C|25|2E|23|3F)")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}", re.ASCII)
TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})",
                       re.ASCII)


class SitemapError(ValueError):
    """This inventory cannot be used to produce or validate a complete release."""


def _check_url(url):
    if not isinstance(url, str) or not url.startswith(SITE + "/") or len(url) >= 2048:
        raise SitemapError("Expected an absolute HTTPS apex URL shorter than 2048 characters")
    path = url[len(SITE):]
    if "%" in path:
        if BAD_ESCAPE.search(path):
            raise SitemapError("Ambiguous or malformed URL escape")
        try:
            path = unquote(path, errors="strict")
        except UnicodeDecodeError as exc:
            raise SitemapError("Invalid UTF-8 in URL") from exc
    if (ILLEGAL_PATH.search(path) or "//" in path or (len(path) > 1 and path.endswith("/"))
            or any(part in (".", "..") for part in path.split("/"))
            or path.split("/", 2)[1].lower() in {
                "search", "admin", "auth", "api", "catalog", "metadata", "records", "requests"
            } or path == "/compare/records"):
        raise SitemapError("Expected a public canonical HTML path without parameters or fragments")
    return path


def _check_date(value, now, required=False):
    if value is None:
        if required:
            raise SitemapError("Missing evidence for lastmod")
        return
    try:
        if isinstance(value, str) and DATE.fullmatch(value):
            if date.fromisoformat(value) <= now.date():
                return
        if isinstance(value, str) and TIMESTAMP.fullmatch(value):
            if datetime.fromisoformat(value) <= now:
                return
    except (ValueError, OverflowError):
        pass
    raise SitemapError("Invalid, timezone-naive or future lastmod")


@lru_cache(maxsize=2)
def _schema(root):
    try:
        from lxml import etree
    except ImportError as exc:
        raise SitemapError("Install lxml for offline sitemap XSD validation") from exc
    name = "siteindex" if root == "sitemapindex" else "sitemap"
    parser = etree.XMLParser(no_network=True, resolve_entities=False, load_dtd=False)
    return etree, etree.XMLSchema(etree.parse(str(SCHEMAS / (name + ".xsd")), parser))


def _document(file, root):
    """Parse at most one bounded file at a time, including after decompression."""
    if file.is_symlink() or not file.is_file():
        raise SitemapError("Missing or unsafe sitemap file " + file.name)
    try:
        with (gzip.open if file.suffix == ".gz" else open)(file, "rb") as stream:
            data = stream.read(MAX_BYTES + 1)
    except (OSError, EOFError, zlib.error) as exc:
        raise SitemapError("Unreadable sitemap " + file.name) from exc
    if len(data) > MAX_BYTES:
        raise SitemapError("Uncompressed byte limit exceeded in " + file.name)
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data or b"\0" in data:
        raise SitemapError("Unsupported DTD, entity or encoding in " + file.name)
    etree, schema = _schema(root)
    try:
        parser = etree.XMLParser(no_network=True, resolve_entities=False, load_dtd=False,
                                 encoding="UTF-8", remove_comments=True, remove_pis=True)
        doc = etree.fromstring(data, parser)
        schema.assertValid(doc)
    except (etree.XMLSyntaxError, etree.DocumentInvalid) as exc:
        raise SitemapError("Invalid 0.9 sitemap " + file.name) from exc
    if len(doc) > (MAX_CHILDREN if root == "sitemapindex" else MAX_URLS):
        raise SitemapError("Entry limit exceeded in " + file.name)
    return doc


def iter_sitemap_entries(directory, *, require_lastmod=False):
    """Yield (child filename, URL, lastmod or None) from a local staged release.

    Exhaust the iterator before accepting. Each document is XSD-validated.
    The temporary on-disk unique key catches collisions even between families.
    """
    directory = Path(directory)
    now = datetime.now(timezone.utc)
    master = _document(directory / "sitemap.xml", "sitemapindex")
    children = set()
    with closing(sqlite3.connect("")) as db:
        db.execute("CREATE TABLE seen (path TEXT PRIMARY KEY) WITHOUT ROWID")
        for child in master:
            loc = child.findtext(f"{{{NS}}}loc")
            _check_date(child.findtext(f"{{{NS}}}lastmod"), now)
            name = loc.removeprefix(SITE + "/")
            if not loc.startswith(SITE + "/") or not CHILD.fullmatch(name) or name in children:
                raise SitemapError("Unsafe or duplicate child sitemap location")
            children.add(name)
            previous = ""
            for entry in _document(directory / name, "urlset"):
                url = entry.findtext(f"{{{NS}}}loc")
                lastmod = entry.findtext(f"{{{NS}}}lastmod")
                path = _check_url(url)
                _check_date(lastmod, now, require_lastmod)
                if url <= previous:
                    raise SitemapError("Unsorted or duplicate locations in " + name)
                previous = url
                try:
                    db.execute("INSERT INTO seen VALUES (?)", (path,))
                except sqlite3.IntegrityError as exc:
                    raise SitemapError("Duplicate canonical across sitemap files") from exc
                yield name, url, lastmod


def _digest_update(digest, filename, url, lastmod):
    digest.update((filename + "\0" + url + "\0" + (lastmod or "") + "\n").encode())


def _generate(rows, stage, allow_shards, require_lastmod, review_only):
    counts = dict.fromkeys(SEGMENTS, 0)
    files = {}
    now = datetime.now(timezone.utc)
    expected = hashlib.sha256()
    missing = 0

    def save(name, data, size):
        if len(data) > MAX_BYTES:
            raise SitemapError("Uncompressed byte limit exceeded in " + name)
        (stage / name).write_bytes(data)
        files[name] = {"entries": size, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

    current = None
    name = ""
    size = 0
    body = bytearray(START)
    for segment, url, lastmod in rows:
        if segment not in SEGMENTS:
            raise SitemapError("Unknown segment")
        if current != segment:
            if current is not None:
                if segment <= current:
                    raise SitemapError("Sort rows lexically by segment, then canonical URL")
                save(name, body + END, size)
            current = segment
            part, size, previous = 1, 0, ""
            body = bytearray(START)
            name = f"sitemap-{segment}.xml"
        _check_url(url)
        _check_date(lastmod, now, require_lastmod)
        if url <= previous:
            raise SitemapError("Unsorted or duplicate canonical within " + segment)
        previous = url
        if lastmod is None:
            missing += 1
        mod = f"<lastmod>{lastmod}</lastmod>" if lastmod is not None else ""
        row = f"<url><loc>{escape(url)}</loc>{mod}</url>\n".encode()
        if len(START) + len(row) + len(END) > MAX_BYTES:
            raise SitemapError("Single location exceeds byte limit")
        if size >= MAX_URLS or len(body) + len(row) + len(END) > MAX_BYTES:
            if not allow_shards:
                raise SitemapError("Flat overflow shards need approval for " + segment)
            save(name, body + END, size)
            part += 1
            name = f"sitemap-{segment}-{part}.xml"
            size = 0
            body = bytearray(START)
        body.extend(row)
        _digest_update(expected, name, url, lastmod)
        counts[segment] += 1
        size += 1
    missing_families = [k for k, v in counts.items() if not v]
    if current is None or (missing_families and not review_only):
        raise SitemapError("Empty required family: " + ", ".join(missing_families))
    save(name, body + END, size)
    if len(files) > MAX_CHILDREN:
        raise SitemapError("Too many child sitemaps")
    children = "".join(f"<sitemap><loc>{SITE}/{file}</loc></sitemap>\n" for file in files)
    index = HEADER + f'<sitemapindex xmlns="{NS}">\n' + children + "</sitemapindex>\n"
    save("sitemap.xml", index.encode(), len(files))

    observed = hashlib.sha256()
    for record in iter_sitemap_entries(stage, require_lastmod=require_lastmod):
        _digest_update(observed, *record)
    if observed.digest() != expected.digest():
        raise SitemapError("Readback differs from approved inventory")
    return {"total": sum(counts.values()), "counts": counts, "missing_lastmod": missing,
            "files": files, "schema_valid": True, "missing_families": missing_families,
            "review_only": bool(review_only or missing)}


def generate_sitemaps(rows, output_dir, *, allow_shards=False, require_lastmod=True, review_only=False):
    """Write a new, fully validated candidate from (segment, URL, lastmod) rows.

    Inputs must be ordered by segment and URL. A missing date can only be
    omitted explicitly for offline review. Only review_only permits absent
    families. An entirely empty inventory always fails. Never replace a release.
    """
    target = Path(output_dir)
    if target.is_symlink() or (target.exists() and (not target.is_dir() or any(target.iterdir()))):
        raise SitemapError("Use an empty or new directory for the candidate")
    target.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(prefix=".sitemap-stage-", dir=target.parent) as temp:
        stage = Path(temp) / "artifacts"
        stage.mkdir()
        report = _generate(rows, stage, allow_shards, require_lastmod, review_only)
        stage.rename(target)
    return report
