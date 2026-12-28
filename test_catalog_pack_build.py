import gzip
import hashlib
import json
import lzma
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from catalog_pack_build import build_pack
from catalog_records import LocatorBuilder
from catalog_search import SearchIndexBuilder
from catalog_pack import CatalogStorageError, open_catalog
from catalog_search import search


def serial(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()


def fixture(root):
    dist = root / "dist"
    dist.mkdir()
    def put(path, data):
        target = dist / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    counts = {"apis": 3, "datasets": 3}
    manifest = {"counts": counts, "lookup": {}, "apis": {"parts": []}, "datasets": {"parts": []}}
    search = SearchIndexBuilder()
    for kind in ("api", "dataset"):
        locator = LocatorBuilder(kind)
        for part, nrows in ((1, 2), (2, 1)):
            rows = [{"id": "%s-%d-%d" % (kind, part, n), "kind": kind, "title": "Café %s" % n,
                     "position": n + 100, "canonicalUrl": "https://commonindices.com/%s/%d/%d" % (kind, part, n),
                     "metadataUrl": "https://commonindices.com/meta/%s/%d/%d" % (kind, part, n), "nullable": None}
                    for n in range(nrows)]
            locator.add(rows, part)
            for row in rows:
                search.add(row)
            name = ("catalog/services/%04d.json" if kind == "api" else "catalog/data/%04d.jsonl.gz") % part
            payload = serial({"records": rows}) if kind == "api" else gzip.compress(b"".join(serial(row) + b"\n" for row in rows), mtime=0)
            put(name, payload)
            manifest[kind + "s"]["parts"].append({"url": "https://commonindices.com/" + name,
                "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest(), "count": nrows})
        manifest["lookup"][kind] = sorted(locator.buckets)
        for name, payload in locator.assets():
            put(name, payload)
    for name, payload in search.assets():
        put(name, payload)
    put("catalog/index.json", serial(manifest))
    return dist


class PackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.dist = fixture(self.root)
        self.output = self.root / "private" / "catalog.pack"

    def tearDown(self):
        self.tmp.cleanup()

    def test_parts_and_determinism(self):
        manifest = build_pack(self.dist, self.output, block_rows=1, block_codec="gzip")
        original = self.output.read_bytes()
        self.assertEqual(manifest["blocks"], {"api": [2, 1], "dataset": [2, 1]})
        with zipfile.ZipFile(self.output) as z:
            names = z.namelist()
            self.assertEqual(len(names), len(set(names)))
            first = json.loads(gzip.decompress(z.read("blocks/dataset/0001/0000.jsonl.gz")))
            last = json.loads(gzip.decompress(z.read("blocks/dataset/0002/0000.jsonl.gz")))
            self.assertEqual(first["id"], "dataset-1-0")
            self.assertEqual(last["id"], "dataset-2-0")
            self.assertIsNone(first["nullable"])
            for name in names:
                if name.startswith("catalog/"):
                    if name.endswith(".json.xz"):
                        self.assertEqual(lzma.decompress(z.read(name)), gzip.decompress((self.dist / (name[:-3] + ".gz")).read_bytes()))
                    else:
                        self.assertEqual(z.read(name), (self.dist / name).read_bytes())
            self.assertFalse(any("/rows/" in name for name in names))
        build_pack(self.dist, self.output, block_rows=1, block_codec="gzip")
        self.assertEqual(original, self.output.read_bytes())

    def test_search_parity_without_summary_copies(self):
        build_pack(self.dist, self.output, block_rows=1)
        catalog = open_catalog(self.output)
        read = lambda name: (self.dist / name).read_bytes()
        try:
            for query in ("", "q=cafe", "q=caf%C3%A9", "kind=dataset&limit=2",
                          "q=dataset-1-0", "q=missing"):
                expected = search(query, read, resolve=catalog.record)
                actual = search(query, catalog.read_asset, resolve=catalog.record,
                                resolve_ordinal=catalog.record_at)
                self.assertEqual(actual, expected)
                if expected["nextCursor"]:
                    next_query = query + ("&" if query else "") + "cursor=" + expected["nextCursor"]
                    self.assertEqual(search(next_query, read, resolve=catalog.record),
                                     search(next_query, catalog.read_asset, resolve=catalog.record,
                                            resolve_ordinal=catalog.record_at))
        finally:
            catalog.close()

    def test_xz_pack_is_deterministic_and_rejects_corrupt_block(self):
        manifest = build_pack(self.dist, self.output, block_rows=2, block_codec="xz")
        original = self.output.read_bytes()
        self.assertEqual(manifest["blockCodec"], "xz")
        catalog = open_catalog(self.output)
        self.assertEqual(catalog.record("dataset", "dataset-1-0")["id"], "dataset-1-0")
        catalog.close()
        build_pack(self.dist, self.output, block_rows=2, block_codec="xz")
        self.assertEqual(original, self.output.read_bytes())
        with zipfile.ZipFile(self.output) as z:
            contents = {n: z.read(n) for n in z.namelist()}
        target = "blocks/dataset/0001/0000.jsonl.xz"
        contents[target] = contents[target][:12]
        with zipfile.ZipFile(self.output, "w", compression=zipfile.ZIP_STORED) as z:
            for name, data in contents.items():
                z.writestr(name, data)
        catalog = open_catalog(self.output)
        with self.assertRaises(CatalogStorageError):
            catalog.record("dataset", "dataset-1-0")
        catalog.close()

    def test_partial_block(self):
        result = build_pack(self.dist, self.output, block_rows=32)
        self.assertEqual(result["blocks"]["dataset"], [1, 1])

    def test_missing_and_corrupt_inputs_keep_previous_output(self):
        build_pack(self.dist, self.output)
        old = self.output.read_bytes()
        part = self.dist / "catalog/data/0001.jsonl.gz"
        original = part.read_bytes()
        part.write_bytes(original[:12])
        with self.assertRaises((ValueError, EOFError, OSError)):
            build_pack(self.dist, self.output)
        self.assertEqual(old, self.output.read_bytes())
        part.write_bytes(original)
        next((self.dist / "catalog/search").glob("v*/rows/*.gz")).unlink()
        with self.assertRaises(FileNotFoundError):
            build_pack(self.dist, self.output)
        self.assertEqual(old, self.output.read_bytes())

    def test_bad_url_and_pack_in_public_directory(self):
        file = self.dist / "catalog/index.json"
        obj = json.loads(file.read_bytes())
        obj["apis"]["parts"][0]["url"] = "https://other.example/catalog/services/0001.json"
        file.write_bytes(serial(obj))
        with self.assertRaises(ValueError):
            build_pack(self.dist, self.output)
        with self.assertRaises(ValueError):
            build_pack(self.dist, self.dist / "bad.pack")

    def test_failed_replace_keeps_prior(self):
        build_pack(self.dist, self.output)
        old = self.output.read_bytes()
        with patch("catalog_pack_build.os.replace", side_effect=OSError("fixture interruption")):
            with self.assertRaises(OSError):
                build_pack(self.dist, self.output)
        self.assertEqual(old, self.output.read_bytes())
        self.assertEqual(list(self.output.parent.glob(".catalog-pack-*")), [])

    def test_wrong_kind_is_rejected_even_with_updated_digest(self):
        manifest_path = self.dist / "catalog/index.json"
        manifest = json.loads(manifest_path.read_bytes())
        part = self.dist / "catalog/services/0001.json"
        obj = json.loads(part.read_bytes())
        obj["records"][0]["kind"] = "dataset"
        payload = serial(obj)
        part.write_bytes(payload)
        manifest["apis"]["parts"][0].update(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())
        manifest_path.write_bytes(serial(manifest))
        with self.assertRaisesRegex(ValueError, "Invalid record"):
            build_pack(self.dist, self.output)

    def test_duplicate_lookup_is_rejected(self):
        file = next((self.dist / "catalog/lookup/dataset").glob("*.gz"))
        original = gzip.decompress(file.read_bytes())
        file.write_bytes(gzip.compress(original + original, mtime=0))
        with self.assertRaises(Exception):
            build_pack(self.dist, self.output)

    def test_truncated_gzip_with_matching_checksum_is_rejected(self):
        manifest_path = self.dist / "catalog/index.json"
        manifest = json.loads(manifest_path.read_bytes())
        part = self.dist / "catalog/data/0001.jsonl.gz"
        payload = part.read_bytes()[:-5]
        part.write_bytes(payload)
        manifest["datasets"]["parts"][0].update(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())
        manifest_path.write_bytes(serial(manifest))
        with self.assertRaises((ValueError, EOFError, OSError)):
            build_pack(self.dist, self.output)


if __name__ == "__main__":
    unittest.main()
