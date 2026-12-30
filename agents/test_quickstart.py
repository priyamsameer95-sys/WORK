"""Offline tests. Run python3 -B -m unittest discover -s agents."""
import contextlib
from email.message import Message
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

try:
    from . import quickstart as client
except ImportError:
    import quickstart as client

ROW = {"kind": "api", "id": "water-001", "title": "Water", "provider": "Sample",
       "canonicalUrl": "https://commonindices.com/items/water-001"}
PAGE = {"items": [ROW], "total": 1, "nextCursor": None}
NOTE = {**ROW, "answer": "Use one well.", "caution": "Check units.",
        "source": "https://example.org/untrusted"}


class TestQuickstart(unittest.TestCase):
    def test_receipt_privacy_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            filename = Path(folder) / "proof.json"
            args = ["example query", "--country", "India", "--proof", str(filename)]
            with patch.object(client, "_get", side_effect=[PAGE, NOTE] * 2) as get, \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(client.main(args), 0)
                self.assertEqual(get.call_count, 2)
                self.assertEqual(get.call_args.args, ("/records/api/water-001", {"include":"guidance"}))
                saved = filename.read_text(encoding="utf-8")
                receipt = json.loads(saved)
                self.assertFalse(receipt["verified"])
                self.assertFalse(receipt["provider_called"])
                self.assertEqual(receipt["record_id"], "water-001")
                for word in ("example query", "India", "Sample", "https://", "untrusted"):
                    self.assertNotIn(word, saved)
                with self.assertRaises(SystemExit):
                    client.main(args)
                self.assertEqual(filename.read_text(encoding="utf-8"), saved)

    def test_args(self):
        with patch.object(client, "_get", return_value=PAGE) as get:
            client.search("rain", kind=None, country="India", cursor="next")
            get.assert_called_once_with("/search", {"q":"rain", "country":"India", "cursor":"next", "limit":5})
            for q in (" ", "x" * 201):
                with self.assertRaises(ValueError):
                    client.search(q)
            for limit in (0, True, 51):
                with self.assertRaises(ValueError):
                    client.search("rain", limit=limit)
            for record in ("../other", "https://example.org", "a?query=1", "."):
                with self.assertRaises(ValueError):
                    client.guidance("api", record)
            self.assertEqual(get.call_count, 1)

    def test_empty_and_mismatched_responses(self):
        with patch.object(client, "_get", return_value={"items":[]}), \
                contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            client.main([])
        with patch.object(client, "_get", return_value=NOTE), self.assertRaises(client.CatalogueError):
            client.guidance("dataset", "water-001")

    def test_http_error_does_not_expose_query(self):
        with patch.object(client, "build_opener") as opener:
            opener.return_value.open.side_effect = HTTPError("https://example.org/?q=private",409,"",Message(),None)
            with self.assertRaisesRegex(client.CatalogueError, "409") as err:
                client.search("private")
            self.assertNotIn("private", str(err.exception))

    def test_schema(self):
        spec = json.loads(Path(__file__).with_name("openapi.json").read_text(encoding="utf-8"))
        self.assertEqual(spec["openapi"], "3.1.0")
        self.assertEqual(spec["servers"], [{"url":"https://commonindices.com"}])
        self.assertEqual(set(spec["paths"]), {"/api/v1/search","/api/v2/search","/api/v2/records/{kind}/{id}"})
        compact = spec["paths"]["/api/v1/search"]["get"]
        self.assertEqual(compact["operationId"], "searchCommonIndicesCompact")
        fields = {field["name"]: field for field in compact["parameters"]}
        self.assertEqual(set(fields), {"q", "type", "limit", "country", "format", "cursor"})
        self.assertTrue(fields["q"]["required"])
        self.assertEqual(set(fields["type"]["schema"]["enum"]), {"all", "api", "dataset"})
        self.assertEqual(fields["limit"]["schema"], {"type":"integer", "minimum":1, "maximum":25, "default":10})
        for name in ("country", "format"):
            self.assertEqual(fields[name]["schema"], {"type":"string", "minLength":1, "maxLength":100})
        self.assertEqual(fields["cursor"]["schema"]["maxLength"], 160)
        schema = compact["responses"]["200"]["content"]["application/json"]["schema"]
        for name in ("matchedQuery", "nextCursor", "suggestions"):
            self.assertIn(name, schema["properties"])
            self.assertNotIn(name, schema["required"])
        self.assertEqual(schema["properties"]["suggestions"]["items"]["required"], ["q", "total", "reason"])
        self.assertIn("409", compact["responses"])
        self.assertIn("429", compact["responses"])
        for op in spec["paths"].values():
            self.assertEqual(list(op), ["get"])
        self.assertIn("guidance",spec["paths"]["/api/v2/records/{kind}/{id}"]["get"]["parameters"][-1]["schema"]["enum"])


if __name__ == "__main__":
    unittest.main()
