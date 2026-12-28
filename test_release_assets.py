"""Offline tests of the legacy search URL restoration in a staging directory."""
import base64
import gzip
from hashlib import sha256
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import release_assets as assets


def packed(value):
    return gzip.compress(json.dumps(value).encode(), compresslevel=4, mtime=0)


def postings(*ordinals):
    return base64.b64encode(struct.pack(f"<{len(ordinals)}I", *ordinals)).decode()


class LegacyAssetTests(unittest.TestCase):
    def test_archived_production_client_matches_its_pinned_hash(self):
        current = gzip.decompress(assets.CLIENT_ARCHIVE.read_bytes())
        self.assertEqual(sha256(current).hexdigest(), assets.NEW_JS)
        self.assertEqual(sha256(assets._catalog_client(current)).hexdigest(), assets.CATALOG_JS)
        self.assertEqual(sha256(assets._client(current)).hexdigest(), assets.OLD_JS)

    def test_sitemap_matches_production_gzip_header(self):
        from discovery import maps
        group = {"datasets": [f"/record/dataset/{i:05}" for i in range(10001)]}
        raw = dict(maps(group))["sitemap-datasets-2.xml.gz"]
        self.assertEqual(raw[9], 3)
        self.assertIn(b"/record/dataset/10000</loc>", gzip.decompress(raw))

    @unittest.skipUnless((Path(__file__).parent / "dist").is_dir(), "Build the site first")
    def test_pinned_discovery_files(self):
        assets.verify_discovery_files(Path(__file__).parent / "dist")

    def test_facet_moves_only_one_record(self):
        for path, key, before, after in (
            ("terms/02a.json.gz", "f:access:key", (1, 1152, 1200), (1, 1200)),
            ("terms/119.json.gz", "f:access:account", (1, 1200), (1, 1152, 1200)),
        ):
            raw = packed({key: postings(*before), "unrelated": "unchanged"})
            result = assets._legacy_block(path, raw)
            self.assertEqual(json.loads(gzip.decompress(result)),
                             {key: postings(*after), "unrelated": "unchanged"})
            with self.assertRaises(ValueError):
                assets._legacy_block(path, result)

    def test_summary_requires_the_expected_record(self):
        rows = [None] * 128 + [["community-1579", 1, 2, 3, 4, 5, 6, "API key required"]]
        result = assets._legacy_block("rows/00001.json.gz", packed(rows))
        rows[128][7] = "OAuth required"
        self.assertEqual(json.loads(gzip.decompress(result)), rows)
        rows[128][0] = "another-api"
        with self.assertRaises(ValueError):
            assets._legacy_block("rows/00001.json.gz", packed(rows))

    def test_refuses_unrecognized_inputs(self):
        with self.assertRaisesRegex(ValueError, "current search client"):
            assets._client(b"changed")
        with TemporaryDirectory() as tmp:
            search = Path(tmp) / "catalog/search"
            search.mkdir(parents=True)
            (search / "index.json").write_text('{"version":2,"release":"future"}')
            with self.assertRaisesRegex(ValueError, "version"):
                assets.restore_assets(Path(tmp))
            self.assertFalse((search / assets.PREVIOUS).exists())

    def test_staged_files_and_hash_guard(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            ui = root / "records/ui"
            ui.mkdir(parents=True)
            script = b"current\n"
            digest = sha256(script).hexdigest()
            (ui / f"search-{digest[:20]}.js").write_bytes(script)
            search = root / "catalog/search"
            current = search / assets.CURRENT
            (current / "rows").mkdir(parents=True)
            manifest = json.dumps({"version": 2, "release": assets.CURRENT.split("-")[1]})
            (search / "index.json").write_text(manifest)
            name = "rows/00000.json.gz"
            raw = packed([1])
            (current / name).write_bytes(raw)
            historical = raw[:9] + b"\xff" + raw[10:]
            self.assertEqual(assets._historical_header(raw[:9] + b"\x03" + raw[10:]), historical)
            tree = sha256(name.encode() + b"\0" + sha256(historical).digest()).hexdigest()
            old = sha256(b"previous\n").hexdigest()
            with patch.multiple(assets, NEW_JS=digest, CATALOG_JS=digest, OLD_JS=old, OLD_TREE=tree,
                                _EDITS=((0, 1, b"previous\n"),)):
                assets.restore_assets(root)
                self.assertEqual((search / assets.PREVIOUS / name).read_bytes(), historical)
                self.assertEqual((ui / f"search-{old[:20]}.js").read_bytes(), b"previous\n")
                self.assertEqual((current / name).read_bytes(), raw)
                self.assertEqual((search / "index.json").read_text(), manifest)
                with self.assertRaises(FileExistsError):
                    assets.restore_assets(root)
                (current / name).write_bytes(packed([2]))
                with patch.object(assets, "PREVIOUS", "another-staging-target"):
                    with self.assertRaisesRegex(ValueError, "files differ"):
                        assets.restore_assets(root)

    def test_missing_production_client_uses_only_the_validated_archive(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            ui = root / "records/ui"
            ui.mkdir(parents=True)
            script = b"current\n"
            digest = sha256(script).hexdigest()
            archive = root / "client.js.gz"
            archive.write_bytes(gzip.compress(script, mtime=0))
            search = root / "catalog/search"
            current = search / assets.CURRENT
            (current / "rows").mkdir(parents=True)
            (search / "index.json").write_text(json.dumps(
                {"version": 2, "release": assets.CURRENT.split("-")[1]}))
            name = "rows/00000.json.gz"
            raw = packed([1])
            (current / name).write_bytes(raw)
            historical = assets._historical_header(raw)
            tree = sha256(name.encode() + b"\0" + sha256(historical).digest()).hexdigest()
            old = sha256(b"previous\n").hexdigest()
            with patch.multiple(assets, CLIENT_ARCHIVE=archive, NEW_JS=digest,
                                CATALOG_JS=digest, OLD_JS=old, OLD_TREE=tree,
                                _EDITS=((0, 1, b"previous\n"),)):
                assets.restore_assets(root)
                self.assertEqual((ui / f"search-{digest[:20]}.js").read_bytes(), script)
                self.assertEqual((ui / f"search-{old[:20]}.js").read_bytes(), b"previous\n")

            (ui / f"search-{digest[:20]}.js").unlink()
            archive.write_bytes(gzip.compress(b"changed", mtime=0))
            with patch.multiple(assets, CLIENT_ARCHIVE=archive, NEW_JS=digest):
                with self.assertRaisesRegex(ValueError, "current search client"):
                    assets.restore_assets(root)
                self.assertFalse((ui / f"search-{digest[:20]}.js").exists())


if __name__ == "__main__":
    unittest.main()
