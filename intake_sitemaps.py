"""Verify a growing API sitemap against the historical discovery fingerprint."""
import gzip
from html import unescape
from itertools import chain
import re

from discovery import maps
from discovery_pages import SITE
from sitemap_dates import normalized_maps


def _api_maps(paths):
    """Reuse the publisher's sort, duplicate checks, chunking and gzip settings."""
    files = dict(maps({"apis": paths}))
    index = files.pop("sitemap.xml")
    entries = b"".join(line for line in index.splitlines(keepends=True)
                       if line.startswith(b"<sitemap>"))
    return files, entries


def normalized_intake_maps(dist, ledger, additions):
    """Yield the original byte stream for DISCOVERY_TREE without changing the site.

    The publisher sorts URLs, so new records may shift existing URLs into another
    chunk. Validate the complete current API maps before stripping the approved
    paths. Non-API chunks flow through the existing lastmod verifier unchanged.
    """
    stream = normalized_maps(dist, ledger)
    if not additions:
        yield from stream
        return

    if any(not isinstance(key, str) or not re.fullmatch(r"ci-[A-Za-z0-9_.-]{1,197}", key)
           for key in additions) or len(set(additions)) != len(additions):
        raise ValueError("Invalid or repeated intake sitemap ID")
    added = {"/record/api/" + key for key in additions}

    # normalized_maps yields sorted filenames. Only the API files come first.
    actual = {}
    paths = []
    for name, raw in stream:
        if not name.startswith("sitemap-apis-"):
            first_other = (name, raw)
            break
        actual[name] = raw
        xml = gzip.decompress(raw) if name.endswith(".gz") else raw
        paths.extend(unescape(loc.decode()).removeprefix(SITE)
                     for loc in re.findall(rb"<loc>([^<]+)</loc>", xml))
    else:
        raise ValueError("Missing sitemap index")

    if not added.issubset(paths):
        raise ValueError("Missing new API canonical in sitemaps")
    current, current_entries = _api_maps(paths)
    if current != actual:
        raise ValueError("Unexpected API sitemap bytes or chunk boundaries")
    original, old_entries = _api_maps([path for path in paths if path not in added])
    yield from sorted(original.items())

    seen_index = False
    for name, raw in chain((first_other,), stream):
        if name == "sitemap.xml":
            if raw.count(current_entries) != 1:
                raise ValueError("Unexpected API sitemap index entries")
            raw = raw.replace(current_entries, old_entries, 1)
            seen_index = True
        yield name, raw
    if not seen_index:
        raise ValueError("Missing sitemap index")
