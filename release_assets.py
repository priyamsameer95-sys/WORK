"""Recreate 11622d0's immutable files for older tabs from this release's build.

Run in publish.py's staging directory after packing the current search snapshot.
This compatibility copy never touches the current manifest or the runtime pack.
The archived search client and both reconstructed outputs are pinned to their
original bytes.
"""
from array import array
from base64 import b64decode, b64encode
from bisect import bisect_left
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from sitemap_dates import LEDGER
from add_apis import BASE_APIS, BASE_DATASETS, release_additions
from intake_sitemaps import normalized_intake_maps

PREVIOUS = "v2-18d546cff24814c56ad715ed"
CURRENT = "v2-d213b9a719f462d3dd489759"
EXPANDED = "v2-56bbf530a484a9c673e29cb3"
OLD_TREE = "d4171bb8c31f3dab6fa66a2b511e416cb14427f86e80043c93221f8824a5d125"
OLD_JS = "5fefdba67e857e61f697e71002d07327158cf1fad49c2512763d0902dc82e6aa"
CATALOG_JS = "574545bde536e98028dbaa7182c5d68949156a53b7c163ae81d8c993f637544f"
NEW_JS = "f791917c595bc1b0b4a34c9d0f47834db7bfa15aeaee34b40dadd487cd9ba158"
CLIENT_ARCHIVE = Path(__file__).resolve().parent / "compat" / f"search-{NEW_JS[:20]}.js.gz"
# Zero-based half-open ranges in the pinned client. Apply from the end.
_EDITS = (
    (667, 669, b"    const term = q.value.trim();\n    search(term, false);\n    openPage(s.d.kind || 's', s.d.i);\n"),
    (1057, 1060, b""),
    (1136, 1140, b"    const data=prefix?fetch(prefix+checksum+'.txt').then(response=>{\n"),
    (1141, 1147, b"      return response.text();\n    }):loadPages().then(pages=>pages[index]);\n"
                 b"    const read=data.then(chunk=>readPage(chunk,checksum)).catch(error=>{\n"),
    (1836, 1836, b"  results.hidden=false;\n"),
    (1837, 1844, b""),
)
_FACETS = {"terms/02a.json.gz": "f:access:key", "terms/119.json.gz": "f:access:account"}


# Fingerprint of the sitemap index, 105 children, robots and Google verification
# for the original records and the 1,618 approved additions. Hash filenames and raw bytes, including gzip headers.
DISCOVERY_TREE = "0568daf4e8a45b9dd86ada295309fab7a7ca53fea2b4f5db31da5f84f4c9d80a"


# Only the reviewed crawler rules and exact ledger dates may differ.
OLD_ROBOTS = "03469e0eea2d84dfe7de8ee0c078e9c3192f4e6fc589d3e3ac2418c845aa3af0"
ROBOTS = "4279c9bb6c474509c2a8cd3c5b7b28c9efee7207e2bbef8991f7dd9bb7dcfc6c"


def verify_discovery_files(dist):
    digest = sha256()
    for path in (dist/"googleb8eb0fb552c3fe7f.html", dist/"robots.txt"):
        if not path.is_file() or path.is_symlink():
            raise ValueError("Missing or invalid site control: " + path.name)
        fingerprint = sha256(path.read_bytes()).digest()
        if path.name == "robots.txt":
            if fingerprint.hex() != ROBOTS:
                raise ValueError("Unexpected robots.txt rules")
            fingerprint = bytes.fromhex(OLD_ROBOTS)
        digest.update(path.name.encode() + b"\0" + fingerprint)
    additions = release_additions()
    for name, raw in normalized_intake_maps(dist, dist.parent / "catalog_runtime" / LEDGER, additions):
        digest.update(name.encode() + b"\0" + sha256(raw).digest())
    if digest.hexdigest() != DISCOVERY_TREE:
        raise ValueError("Sitemaps, robots or Google verification differ from the approved catalog")


def _catalog_client(current):
    if sha256(current).hexdigest() != NEW_JS:
        raise ValueError("Unexpected current search client")
    # Keep the immutable client used by tabs opened on the catalog-only release.
    catalog = current.replace(b"visit(contribution.href,'Contribute')",
                              b"visit(contribution.href,'Contribute on GitHub')", 1)
    if sha256(catalog).hexdigest() != CATALOG_JS:
        raise ValueError("Catalog search client mismatch")
    return catalog


def _client(current):
    lines = _catalog_client(current).splitlines(keepends=True)
    for start, end, original in reversed(_EDITS):
        lines[start:end] = [original]
    prior = b"".join(lines)
    if sha256(prior).hexdigest() != OLD_JS:
        raise ValueError("Previous search client mismatch")
    return prior


def _legacy_block(name, raw):
    """Restore only community-1579 in the old namespace at zero-based ordinal 1152."""
    if name not in _FACETS and name != "rows/00001.json.gz":
        return raw
    data = json.loads(gzip.decompress(raw))
    if name in _FACETS:
        key = _FACETS[name]
        ids = array("I")
        ids.frombytes(b64decode(data[key], validate=True))
        if sys.byteorder != "little":
            ids.byteswap()
        idx = bisect_left(ids, 1152)
        if key == "f:access:key":
            if idx == len(ids) or ids[idx] != 1152:
                raise ValueError("Unexpected Companies House key facet")
            del ids[idx]
        else:
            if idx < len(ids) and ids[idx] == 1152:
                raise ValueError("Unexpected Companies House account facet")
            ids.insert(idx, 1152)
        if sys.byteorder != "little":
            ids.byteswap()
        data[key] = b64encode(ids.tobytes()).decode("ascii")
    else:
        row = data[128]
        if row[0] != "community-1579" or row[7] != "API key required":
            raise ValueError("Unexpected Companies House summary")
        row[7] = "OAuth required"
    packed = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    return gzip.compress(packed, compresslevel=4, mtime=0)


def _historical_header(raw):
    # Python 3.11–3.12 can emit the host OS byte instead of 255 with mtime=0.
    # Only normalize this byte in the historical copy. The tree hash still
    # rejects any differences in the compressed payload or other fields.
    if raw.startswith(b"\x1f\x8b\x08\x00") and raw[9:10] != b"\xff":
        return raw[:9] + b"\xff" + raw[10:]
    return raw


def _approved_search(manifest, additions):
    """Allow only an exact historic edition or its verified API-only extension."""
    version = f'v{manifest["version"]}-{manifest["release"]}'
    if (manifest.get("api"), manifest.get("dataset")) != (BASE_APIS + len(additions), BASE_DATASETS):
        return False
    if not additions:
        return version == EXPANDED
    return (manifest["version"] == 2 and version != EXPANDED
            and re.fullmatch(r"v2-[0-9a-f]{24}", version) is not None
            and manifest.get("baselineRelease") == EXPANDED[3:])


def restore_assets(dist: Path):
    """Write the retired URLs in a fresh staging directory. Fail before the swap."""
    search = dist / "catalog/search"
    manifest = json.loads((search / "index.json").read_bytes())
    version = f'v{manifest["version"]}-{manifest["release"]}'
    if version != CURRENT:
        # The augmented release emits and validates CURRENT separately.
        if not (search / CURRENT).is_dir() or not _approved_search(manifest, release_additions()):
            raise ValueError("Unexpected search version for legacy asset restoration")
    ui = dist / "records/ui"
    current_path = ui / f"search-{NEW_JS[:20]}.js"
    current = (current_path.read_bytes() if current_path.is_file()
               else gzip.decompress(CLIENT_ARCHIVE.read_bytes()))
    prior = _client(current)
    if not current_path.exists():
        with current_path.open("xb") as target:
            target.write(current)
    if CATALOG_JS != NEW_JS:
        with (ui / f"search-{CATALOG_JS[:20]}.js").open("xb") as target:
            target.write(_catalog_client(current))
    old = search / PREVIOUS
    old.mkdir()
    for name in ("terms", "rows"):
        (old / name).mkdir()
    # Hash relative file names and their SHA-256 digests in sorted order.
    tree = sha256()
    src = search / CURRENT
    for file in sorted(src.rglob("*")):
        if not file.is_file():
            continue
        name = file.relative_to(src).as_posix()
        block = _historical_header(_legacy_block(name, file.read_bytes()))
        tree.update(name.encode() + b"\0" + sha256(block).digest())
        (old / name).write_bytes(block)
    if tree.hexdigest() != OLD_TREE:
        raise ValueError("Previous search files differ from 11622d0")
    with (ui / f"search-{OLD_JS[:20]}.js").open("xb") as target:
        target.write(prior)
