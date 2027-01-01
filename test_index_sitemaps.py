"""Offline candidate checks. No deployment, API, or network access."""
import gzip
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import index_sitemaps as xml


DAY = "2025-01-01"
BASE = [
    ("apis-verified", xml.SITE + "/record/api/weather", DAY),
    ("core", xml.SITE + "/", DAY),
    ("featured", xml.SITE + "/items/sat-ndvi:MOD13Q1", DAY),
]


class CandidateTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name) / "candidate"
        self.index = self.directory / "sitemap.xml"
        self.core = self.directory / "sitemap-core.xml"

    def generate(self, rows=BASE, **kwargs):
        return xml.generate_sitemaps(iter(rows), self.directory, **kwargs)

    def read(self):
        return list(xml.iter_sitemap_entries(self.directory))

    def test_all_families_exact_inventory_and_unchanged_rebuild(self):
        result = self.generate()
        self.assertTrue(result["schema_valid"])
        self.assertEqual(result["total"], 3)
        self.assertEqual(result["missing_lastmod"], 0)
        self.assertEqual(result["counts"], {segment: 1 for segment in xml.SEGMENTS})
        self.assertEqual(self.read(), [(f"sitemap-{s}.xml", url, mod) for s, url, mod in BASE])
        self.assertEqual(set(result["files"]), {p.name for p in self.directory.iterdir()})
        for name, info in result["files"].items():
            data = (self.directory / name).read_bytes()
            self.assertEqual(len(data), info["bytes"])
            self.assertEqual(hashlib.sha256(data).hexdigest(), info["sha256"])
        second = self.directory.parent / "new"
        self.assertEqual(result, xml.generate_sitemaps(iter(BASE), second))
        changes = [*BASE[:-1], ("featured", BASE[-1][1], "2025-02-03T11:22:33+05:30")]
        changed = xml.generate_sitemaps(changes, self.directory.parent / "changed")
        differences = [k for k, v in result["files"].items() if changed["files"][k] != v]
        self.assertEqual(differences, ["sitemap-featured.xml"])

    def test_only_offline_review_can_omit_empty_families(self):
        with self.assertRaises(xml.SitemapError):
            self.generate(BASE[1:])
        with self.assertRaises(xml.SitemapError):
            self.generate([], review_only=True)
        result = self.generate(BASE[1:], review_only=True)
        self.assertTrue(result["review_only"])
        self.assertEqual(result["missing_families"], ["apis-verified"])
        self.assertEqual(result["counts"]["apis-verified"], 0)
        self.assertNotIn("apis-verified", self.index.read_text())
        self.assertEqual(len(self.read()), 2)

    def test_escaped_utf8_and_mixed_case(self):
        rows = [*BASE[:2], ("core", xml.SITE + "/climaté&data", DAY), BASE[-1]]
        self.generate(rows)
        self.assertIn("climaté&amp;data", self.core.read_text(encoding="utf-8"))
        self.assertEqual([entry[1] for entry in self.read()], [row[1] for row in rows])

    def test_unknown_dates_are_strict_by_default_and_omitted_on_review_only(self):
        rows = [(*row[:2], None) for row in BASE]
        with self.assertRaisesRegex(xml.SitemapError, "Missing evidence"):
            self.generate(rows)
        self.assertFalse(self.directory.exists())
        report = self.generate(rows, require_lastmod=False)
        self.assertEqual(report["missing_lastmod"], 3)
        self.assertFalse(any(row[2] for row in self.read()))
        self.assertNotIn(b"<lastmod>", self.core.read_bytes())
        with self.assertRaises(xml.SitemapError):
            list(xml.iter_sitemap_entries(self.directory, require_lastmod=True))

    def test_malformed_unsafe_or_future_dates(self):
        for bad in ("2025-02-29", "0000-01-01", "2100-01-01", "2025-01-02T00:00:00",
                    "2025-01-02T00:00:00+33:00", "01/02/25", "", 1):
            with self.subTest(bad=bad), self.assertRaises(xml.SitemapError):
                self.generate([(*BASE[0][:2], bad), *BASE[1:]], require_lastmod=False)
        self.assertFalse(self.directory.exists())

    def test_unsafe_hosts_fragments_queries_reserved_and_ambiguous_paths(self):
        bad_hosts = ("http://commonindices.com/", "https://commonindices.com.example.com/",
                     "https://example.org/", "https://user@commonindices.com/", "//commonindices.com/")
        bad_paths = ("/?utm_medium=crawl", "/#q=rain", "/search/all", "/record/api/abc/",
                     "/admin", "/catalog/data", "/api/v2/search", "/compare/records", "/records/file",
                     "/bad path", "/%FF", "/contains%2Fslash", "/%252e%252e", "/x//y", "/a/../b",
                     "/bad%QZ", "/path\n", "/double\\slash", "/x\x00", "/" + "x" * 2048)
        for url in (*bad_hosts, *(xml.SITE + p for p in bad_paths)):
            with self.subTest(url=url), self.assertRaises(xml.SitemapError):
                self.generate([BASE[0], ("core", url, DAY), BASE[-1]])
        self.assertFalse(self.directory.exists())

    def test_reject_empty_unknown_duplicate_and_nonordered_inputs(self):
        for rows in ([], BASE[1:], [*BASE, ("other", xml.SITE + "/foo", DAY)],
                     [BASE[1], BASE[0], BASE[2]], [*BASE, BASE[-1]],
                     [*BASE, ("featured", xml.SITE + "/alpha", DAY)],
                     [*BASE[:-1], ("featured", BASE[0][1], DAY)],
                     [*BASE[:-1], ("featured", BASE[0][1].replace("weather", "%77eather"), DAY)]):
            with self.subTest(rows=rows), self.assertRaises(xml.SitemapError):
                self.generate(rows)
            self.assertFalse(self.directory.exists())

    def test_exact_25000_and_flat_shard_on_25001(self):
        def inventory(n):
            yield BASE[0]
            for i in range(n):
                yield "core", f"{xml.SITE}/directory/topics/topic-{i:05}", DAY
            yield BASE[-1]
        exact = xml.generate_sitemaps(inventory(25000), self.directory.parent / "exact")
        self.assertEqual(exact["files"]["sitemap-core.xml"]["entries"], 25000)
        with self.assertRaisesRegex(xml.SitemapError, "shards need approval"):
            self.generate(inventory(25001))
        report = self.generate(inventory(25001), allow_shards=True)
        self.assertEqual(report["files"]["sitemap-core-2.xml"]["entries"], 1)
        self.assertEqual(report["total"], 25003)
        self.assertEqual(report["files"]["sitemap.xml"]["entries"], 4)

    def test_actual_ten_million_bytes_and_one_more(self):
        def inventory(over):
            yield BASE[0]
            # Fixed row counts, UTF-8 text and an escaped ampersand per location.
            size = len(xml.START) + len(xml.END)
            rows = 6000
            template = f"<url><loc>{xml.SITE}/é&amp;0000</loc><lastmod>{DAY}</lastmod></url>\n"
            extra, remainder = divmod(10_000_000 + over - size - rows * len(template.encode()), rows)
            for n in range(rows):
                url = f"{xml.SITE}/é&{n:04}" + "x" * (extra + (n < remainder))
                yield "core", url, DAY
            yield BASE[-1]
        exact = xml.generate_sitemaps(inventory(0), self.directory.parent / "exact")
        self.assertEqual(exact["files"]["sitemap-core.xml"]["bytes"], 10_000_000)
        with self.assertRaisesRegex(xml.SitemapError, "shards need approval"):
            self.generate(inventory(1))
        result = self.generate(inventory(1), allow_shards=True)
        self.assertEqual(result["files"]["sitemap-core-2.xml"]["entries"], 1)
        self.assertEqual(result["counts"]["core"], 6000)

    def test_missing_child_wrong_namespace_bad_xml_invalid_utf8_and_xsd(self):
        self.generate()
        data = self.core.read_bytes()
        for bad in (data[:-6], data.replace(b"schemas", b"wrong"), data.replace(b"<url>", b"<url extra='x'>"),
                    data.replace(b"</loc>", b"\xff</loc>"), data.replace(b"</loc>", b"&b</loc>"),
                    data.replace(b"<urlset", b"<!DOCTYPE urlset><urlset"), self.index.read_bytes()):
            self.core.write_bytes(bad)
            with self.assertRaises(xml.SitemapError):
                self.read()
        self.core.unlink()
        with self.assertRaises(xml.SitemapError):
            self.read()

    def test_gzip_roundtrip_crc_failure_and_inflation_limit(self):
        self.generate()
        self.index.write_bytes(self.index.read_bytes().replace(b"-core.xml", b"-core.xml.gz"))
        gz = self.core.with_suffix(".xml.gz")
        gz.write_bytes(gzip.compress(self.core.read_bytes()))
        self.core.unlink()
        self.assertEqual(self.read()[1], (gz.name, xml.SITE + "/", DAY))
        gz.write_bytes(gz.read_bytes()[:-3])
        with self.assertRaises(xml.SitemapError):
            self.read()
        gz.write_bytes(gzip.compress(b"." * 10_000_001))
        with self.assertRaisesRegex(xml.SitemapError, "byte limit"):
            self.read()

    def test_unsafe_or_duplicate_child_and_symlink(self):
        self.generate()
        data = self.index.read_bytes()
        for name in (b"../sitemap-core.xml", b"sitemap-featured.xml", b"sitemap.xml", b"bad.xml"):
            self.index.write_bytes(data.replace(b"sitemap-core.xml", name))
            with self.assertRaises(xml.SitemapError):
                self.read()
        self.index.write_bytes(data)
        self.core.unlink()
        self.core.symlink_to(self.directory / "sitemap-featured.xml")
        with self.assertRaisesRegex(xml.SitemapError, "unsafe"):
            self.read()

    def test_no_partial_publish_even_if_generation_or_verification_fails(self):
        def broken():
            yield from BASE
            raise RuntimeError("source unavailable")
        with self.assertRaises(RuntimeError):
            self.generate(broken())
        self.assertFalse(self.directory.exists())
        with patch.object(xml, "iter_sitemap_entries", return_value=iter(())):
            with self.assertRaisesRegex(xml.SitemapError, "Readback"):
                self.generate()
        self.assertFalse(self.directory.exists())
        self.directory.mkdir()
        self.generate()
        previous = self.index.read_bytes()
        with self.assertRaises(xml.SitemapError):
            self.generate()
        self.assertEqual(previous, self.index.read_bytes())
