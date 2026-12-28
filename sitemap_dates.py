"""Publish only observed changes to canonical catalog content, in bounded batches."""
from contextlib import closing
from datetime import date, datetime, timezone
import gzip
from html import unescape
import re
import sqlite3

LEDGER = "sitemap.sqlite"
_LOCATION = re.compile(rb"<loc>([^<]+)</loc>")
_LASTMOD = re.compile(rb"<lastmod>\d{4}-\d\d-\d\d</lastmod>")


def sitemap_bytes(name, xml):
    if len(xml) > 52428800:
        raise ValueError("Uncompressed sitemap exceeds 50 MiB: " + name)
    if not name.endswith(".gz"):
        return xml
    # The pinned live maps use gzip OS=Unix, including on newer Python versions.
    raw = gzip.compress(xml, compresslevel=5, mtime=0)
    return raw[:9] + b"\x03" + raw[10:]


def apply_lastmod(dist, private, previous):
    """Date additions and changes observed by the transactional guidance diff.

    A cold build has no evidence of a modification, even though the baseline
    report counts every record as new. Its ci_changes table is deliberately
    empty. A provider snapshot or resource date is not the page revision date.
    """
    from scale_pipeline import STATE

    path = private / LEDGER
    path.touch(mode=0o600, exist_ok=False)
    with closing(sqlite3.connect(path, uri=True)) as db, db:
        db.execute("ATTACH ? AS current", ((private / STATE).resolve().as_uri() + "?mode=ro",))
        db.execute("CREATE TABLE dates(url TEXT PRIMARY KEY, modified TEXT NOT NULL) WITHOUT ROWID")
        if (previous / LEDGER).is_file() and (previous / STATE).is_file():
            db.execute("ATTACH ? AS old", ((previous / LEDGER).resolve().as_uri() + "?mode=ro",))
            db.execute("""
                INSERT INTO dates SELECT d.url, d.modified FROM old.dates AS d
                WHERE EXISTS (SELECT 1 FROM current.ci_snapshot WHERE url=d.url)
            """)
        db.execute("""
            INSERT OR REPLACE INTO dates
            SELECT url, date('now') FROM current.ci_changes WHERE change IN ('added','changed')
        """)
    for _ in normalized_maps(dist, path, write=True):
        pass


def normalized_maps(dist, ledger, *, write=False):
    """Check dated XML against the ledger and return bytes for the original release pin."""
    paths = sorted(dist.glob("sitemap*"))
    uri = ledger.resolve().as_uri() + "?mode=ro" if ledger.exists() else ":memory:"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        count = db.execute("SELECT count(*) FROM dates").fetchone()[0] if ledger.exists() else 0
        today = datetime.now(timezone.utc).date()
        dated = 0
        for path in paths:
            if not path.is_file() or path.is_symlink():
                raise ValueError("Invalid sitemap: " + path.name)
            raw = path.read_bytes()
            if not count or path.name == "sitemap.xml":
                yield path.name, raw
                continue
            xml = gzip.decompress(raw) if path.suffix == ".gz" else raw
            plain = _LASTMOD.sub(b"", xml)
            # Each group is sorted by canonical path. Read only the date range
            # of this chunk, even if the entire catalog has changed.
            locations = _LOCATION.findall(plain)
            bounds = (unescape(locations[0].decode()), unescape(locations[-1].decode()))
            dates = dict(db.execute("SELECT url, modified FROM dates WHERE url BETWEEN ? AND ?", bounds))

            def annotate(match):
                nonlocal dated
                value = dates.get(unescape(match[1].decode()))
                if value is None:
                    return match[0]
                day = date.fromisoformat(value)
                if day > today or day.isoformat() != value:
                    raise ValueError("Invalid sitemap modification date")
                dated += 1
                return match[0] + b"<lastmod>" + value.encode() + b"</lastmod>"

            expected = _LOCATION.sub(annotate, plain) if dates else plain
            if write:
                if plain != xml:
                    raise ValueError("Expected undated staging sitemap: " + path.name)
                if expected != plain:
                    path.write_bytes(sitemap_bytes(path.name, expected))
            elif expected != xml or (plain != xml and sitemap_bytes(path.name, xml) != raw):
                raise ValueError("Unexpected dated sitemap: " + path.name)
            yield path.name, raw if plain == xml else sitemap_bytes(path.name, plain)
        if dated != count:
            raise ValueError("Missing dated canonical in sitemaps")
