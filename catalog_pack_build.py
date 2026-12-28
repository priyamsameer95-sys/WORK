"""Build a private, locally readable snapshot of a published catalog."""
import gzip
import hashlib
import json
import lzma
import os
from pathlib import Path
import re
import sqlite3
import tempfile
from urllib.parse import urlsplit
import zipfile

from catalog_records import locator_bucket


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _json(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def build_pack(dist, output, *, block_rows=512, block_codec="xz"):
    """Validate public feeds and atomically build a deterministic private ZIP."""
    dist = Path(dist).resolve(strict=True)
    output = Path(output).resolve()
    if dist == output or dist in output.parents:
        raise ValueError("Private pack must be outside the published directory")
    if type(block_rows) is not int or not 1 <= block_rows <= 2500:
        raise ValueError("Invalid record block size")
    if block_codec not in ("gzip", "xz"):
        raise ValueError("Invalid record block compression")
    output.parent.mkdir(parents=True, exist_ok=True)

    def read(name):
        if not re.fullmatch(r"[A-Za-z0-9._/-]+", name) or any(p in ("", ".", "..") for p in name.split("/")):
            raise ValueError("Invalid catalog path")
        p = (dist / name).resolve(strict=True)
        if dist not in p.parents or not p.is_file():
            raise ValueError("Catalog path escapes publication directory")
        return p.read_bytes()

    catalog_bytes = read("catalog/index.json")
    search_bytes = read("catalog/search/index.json")
    catalog = json.loads(catalog_bytes)
    search = json.loads(search_bytes)
    counts = catalog["counts"]
    if (set(counts) != {"apis", "datasets"} or
        any(type(counts[k]) is not int or counts[k] < 0 for k in counts) or
        search["api"] != counts["apis"] or search["dataset"] != counts["datasets"]):
        raise ValueError("Catalog and search counts disagree")
    release = search["release"]
    if not re.fullmatch(r"[0-9a-f]{24}", release) or search["version"] != 2:
        raise ValueError("Invalid search release")
    if type(search["rowBlock"]) is not int or search["rowBlock"] < 1:
        raise ValueError("Invalid search row block")
    if len(set(search["termBuckets"])) != len(search["termBuckets"]):
        raise ValueError("Duplicate search bucket")

    pack_manifest = {"version": 1, "blockRows": block_rows, "blockCodec": block_codec, "counts": counts,
                     "catalogSha256": _sha(catalog_bytes), "searchSha256": _sha(search_bytes),
                     "searchRelease": release, "blocks": {"api": [], "dataset": []}}
    tmpname = None
    with tempfile.TemporaryDirectory(prefix="ci-pack-index-") as tmpdir:
        db = sqlite3.connect(str(Path(tmpdir) / "addresses.sqlite"))
        db.execute("CREATE TABLE addresses (kind TEXT, identity TEXT, part INTEGER, offset INTEGER, PRIMARY KEY(kind,identity), UNIQUE(kind,part,offset)) WITHOUT ROWID")
        try:
            with tempfile.NamedTemporaryFile(prefix=".catalog-pack-", dir=str(output.parent), delete=False) as tmp:
                tmpname = tmp.name
            names = set()
            with zipfile.ZipFile(tmpname, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as archive:
                def write(name, data):
                    if name in names:
                        raise ValueError("Duplicate archive member: " + name)
                    names.add(name)
                    info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                    info.compress_type = zipfile.ZIP_STORED
                    info.external_attr = 0o100644 << 16
                    archive.writestr(info, data)

                write("catalog/index.json", catalog_bytes)
                write("catalog/search/index.json", search_bytes)
                prefix = "catalog/search/v%d-%s" % (search["version"], release)
                for bucket in sorted(search["termBuckets"]):
                    if not re.fullmatch(r"[0-9a-f]{3}", bucket):
                        raise ValueError("Invalid search bucket")
                    name = prefix + "/terms/" + bucket + ".json.gz"
                    data = read(name)
                    raw = gzip.decompress(data)
                    json.loads(raw)
                    write(name[:-3] + ".xz", lzma.compress(raw, preset=6))
                total = counts["apis"] + counts["datasets"]
                for number in range((total + search["rowBlock"] - 1) // search["rowBlock"]):
                    name = prefix + "/rows/%05d.json.gz" % number
                    data = read(name)
                    rows = json.loads(gzip.decompress(data))
                    expected = min(search["rowBlock"], total - number * search["rowBlock"])
                    if not isinstance(rows, list) or len(rows) != expected:
                        raise ValueError("Search summary row count mismatch")
                    # The same summary fields are derived from the record blocks.
                for kind in ("api", "dataset"):
                    buckets = catalog["lookup"][kind]
                    if len(set(buckets)) != len(buckets):
                        raise ValueError("Duplicate lookup bucket")
                    for bucket in sorted(buckets):
                        if not re.fullmatch(r"[0-9a-f]{%d}" % (2 if kind == "api" else 3), bucket):
                            raise ValueError("Invalid lookup bucket")
                        name = "catalog/lookup/%s/%s.txt.gz" % (kind, bucket)
                        data = read(name)
                        write(name, data)
                        for line in gzip.decompress(data).decode("ascii").splitlines():
                            identity, part, offset = line.split("\t")
                            if locator_bucket(kind, identity) != bucket or int(part) < 1 or int(offset) < 0:
                                raise ValueError("Invalid lookup address")
                            db.execute("INSERT INTO addresses VALUES (?, ?, ?, ?)", (kind, identity, int(part), int(offset)))
                    db.commit()
                    seen_count = 0
                    for part, meta in enumerate(catalog[kind + "s"]["parts"], 1):
                        parsed = urlsplit(meta["url"])
                        expected_path = ("/catalog/services/%04d.json" if kind == "api" else "/catalog/data/%04d.jsonl.gz") % part
                        if parsed.scheme != "https" or parsed.netloc != "commonindices.com" or parsed.path != expected_path or parsed.query or parsed.fragment:
                            raise ValueError("Unexpected catalog part URL")
                        data = read(expected_path[1:])
                        if len(data) != meta["bytes"] or _sha(data) != meta["sha256"]:
                            raise ValueError("Public part checksum mismatch")
                        rows = json.loads(data)["records"] if kind == "api" else [json.loads(line) for line in gzip.decompress(data).splitlines()]
                        if not isinstance(rows, list) or len(rows) != meta["count"]:
                            raise ValueError("Public part count mismatch")
                        for offset, row in enumerate(rows):
                            if row.get("kind") != kind or not isinstance(row.get("id"), str):
                                raise ValueError("Invalid record")
                            cur = db.execute("DELETE FROM addresses WHERE kind=? AND identity=? AND part=? AND offset=?", (kind, row["id"], part, offset))
                            if cur.rowcount != 1:
                                raise ValueError("Record and lookup disagree or duplicate")
                        seen_count += len(rows)
                        block_count = 0
                        for start in range(0, len(rows), block_rows):
                            raw = b"".join(_json(row) + b"\n" for row in rows[start:start + block_rows])
                            encoded = lzma.compress(raw, preset=6) if block_codec == "xz" else gzip.compress(raw, compresslevel=4, mtime=0)
                            ext = "xz" if block_codec == "xz" else "gz"
                            write("blocks/%s/%04d/%04d.jsonl.%s" % (kind, part, block_count, ext), encoded)
                            block_count += 1
                        pack_manifest["blocks"][kind].append(block_count)
                    if seen_count != counts[kind + "s"] or db.execute("SELECT 1 FROM addresses WHERE kind=? LIMIT 1", (kind,)).fetchone():
                        raise ValueError("Catalog lookup count mismatch")
                    db.commit()
                write("pack.json", _json(pack_manifest))
            with zipfile.ZipFile(tmpname, "r") as archive:
                if len(archive.namelist()) != len(names) or archive.testzip() is not None:
                    raise ValueError("Pack integrity check failed")
                if json.loads(archive.read("pack.json")) != pack_manifest:
                    raise ValueError("Pack manifest mismatch")
            os.replace(tmpname, output)
            tmpname = None
        finally:
            db.close()
            if tmpname is not None:
                os.unlink(tmpname)
    return pack_manifest
