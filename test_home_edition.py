"""Exercise the hosted layout with fresh inputs independent of a full index build."""
import hashlib
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ci_analytics import instrument
from discovery_pages import home
from first_search import split_client
from hosted_delivery import publish_delivery
from hosted_search import hosted_client, worker_source
from home_edition import instant_source, publish_home_edition
from publish import edition_assets, publish_home, ui_path
from publish_listings import publish_listings
from ranked_search import publish_ranked

ROOT = Path(__file__).resolve().parent


def fixture_assets(runtime, client):
    # Replace only the large data packer. Run the real source transformations.
    yield from ()
    return runtime, client, {"rows": ["1" * 32], "metadata": "2" * 32, "labels": "3" * 32}


def stage(site):
    template = (ROOT / "index.html").read_text()
    prefix = home(template.split('<script id="packed"', 1)[0])
    client = template.split('<script src="/preview.js"></script><script>', 1)[1].rsplit("</script>", 1)[0]
    worker = worker_source(client, "{}")
    worker_path = ui_path("datasets", worker, "js")
    (site / "records/ui").mkdir(parents=True)
    (site / worker_path).write_bytes(worker)
    with patch("first_search.prepare_assets", fixture_assets):
        build = split_client((ROOT / "preview.js").read_bytes(), hosted_client(client, ["b" * 64]))
        try:
            next(build)
        except StopIteration as result:
            runtime, search, critical = result.value
        else:
            raise AssertionError("The small packer must not emit catalogue shards")
    for name, data in publish_home(prefix, "</body></html>", runtime, search, worker_path, critical):
        (site / name).write_bytes(instrument(data) if name == "index.html" else data)
    publish_ranked(site, {"manifest": {"custom topic": "4" * 32}, "outline": "5" * 32})
    publish_delivery(site)
    publish_listings(site)


class HomeEditionTests(unittest.TestCase):
    def test_public_assets_are_complete(self):
        entries = list(edition_assets())
        assets = dict(entries)
        self.assertEqual(len(entries), len(assets))
        self.assertEqual(sum(key.startswith("sector-art/") for key in assets), 59)
        for name, path in entries:
            self.assertEqual(path, ROOT / name)
            self.assertTrue(path.is_file() and path.stat().st_size, name)
        self.assertTrue(json.loads(assets["autocomplete.json"].read_text()))
        self.assertIn("Common Indices", assets["about.html"].read_text())

    def test_build_keeps_search_inputs_and_prior_clients(self):
        with TemporaryDirectory() as directory:
            site = Path(directory)
            stage(site)
            home_path = site / "index.html"
            original = home_path.read_text()
            prior = {path: path.read_bytes() for path in (site / "records/ui").iterdir()}
            publish_home_edition(site)
            doc = home_path.read_text()
            for path, body in prior.items():
                self.assertEqual(path.read_bytes(), body)
            for key in ("preview", "search"):
                path = re.search(rf'data-{key}="/([^"]+)"', doc)[1]
                self.assertEqual(doc.count("/" + path), 2)
                self.assertNotIn("/" + path, original)
                data = (site / path).read_bytes()
                self.assertIn(hashlib.sha256(data).hexdigest()[:20], path)
                if key == "search":
                    self.assertIn(b"b" * 64, data)
                    self.assertIn(b"mergeEditionResults", data)
                else:
                    self.assertIn(b"copyRecordMCP", data)
            assets = json.loads(re.search(r"const assets = (\{.+\});", doc)[1])
            self.assertEqual(assets["manifest"], {"custom topic": "4" * 32})
            self.assertEqual(assets["rows"], ["1" * 32])
            self.assertEqual(doc.count('src="/ci-analytics.js"'), 1)
            self.assertEqual(doc.count('href="/platform.css"'), 1)
            self.assertIn('href="/agents" data-connect-ai', doc)
            self.assertIn('href="/about"', doc)
            self.assertNotIn('id="ci-public-topics"', doc)
            self.assertIn("row.displayTitle", instant_source(doc))
            self.assertEqual(instant_source(original), (ROOT / "instant_boot.js").read_text())
            with self.assertRaises(ValueError):
                publish_home_edition(site)
            self.assertEqual(home_path.read_text(), doc)

    def test_rejects_unexpected_shell_or_late_bootstrap(self):
        with TemporaryDirectory() as directory:
            site = Path(directory)
            home_path = site / "index.html"
            for html in ('<body class="start">', '<script id="ci-public-topics"></script>'):
                with self.subTest(html=html):
                    home_path.write_text(html)
                    with self.assertRaises(ValueError):
                        publish_home_edition(site)
                    self.assertEqual(home_path.read_text(), html)
