"""Smoke-test the real build, including every downloaded metadata shard."""
import gzip
import hashlib
import json
from pathlib import Path
import unittest
from urllib.parse import urlsplit

from discovery_pages import SITE, head

OUT = Path(__file__).resolve().parent / "dist"


class DiscoveryHead(unittest.TestCase):
    def test_untrusted_titles(self):
        result = head("/example","A < B",'</script><script>alert("hi")</script> & text')
        self.assertEqual(result.count("</script>"),1)
        self.assertEqual(result.count("<script"),1)
        self.assertEqual(result.count('rel="canonical"'),1)
        graph=json.loads(result.split('application/ld+json">')[1].split("</script>")[0])
        self.assertIn("</script>",graph["@graph"][-1]["description"])


@unittest.skipUnless((OUT/"catalog/index.json").exists(),"Run python3 -B publish.py first")
class FeedTests(unittest.TestCase):
    def test_feeds(self):
        data=json.loads((OUT/"catalog/index.json").read_bytes())
        pages=json.loads((OUT/"catalog/pages.json").read_bytes())
        schema=json.loads((OUT/"catalog/schema.json").read_bytes())
        by_key={(item["kind"],item["id"]):item for item in pages["records"]}
        self.assertEqual(pages["count"],len(by_key))
        stats=json.loads((OUT.parent/"report.json").read_bytes())
        for kind in ("api","dataset"):
            group=kind+"s"
            total=0
            ids=set()
            for info in data[group]["parts"]:
                self.assertTrue(info["url"].startswith(SITE+"/catalog/"))
                file=OUT/urlsplit(info["url"]).path[1:]
                payload=file.read_bytes()
                self.assertEqual(len(payload),info["bytes"])
                self.assertEqual(hashlib.sha256(payload).hexdigest(), info["sha256"])
                if kind=="api":
                    records=json.loads(payload)["records"]
                else:
                    records=[json.loads(line) for line in gzip.decompress(payload).splitlines()]
                self.assertEqual(info["count"],len(records))
                for r in records:
                    if not all(r.get(key) for key in ("id","title","source")) or r["kind"]!=kind:
                        self.fail("Missing required identity")
                    if not schema["properties"].keys() >= r.keys():
                        self.fail("Undocumented fields "+repr(r.keys()-schema["properties"].keys()))
                    if not r["source"].startswith("https://") or "localhost:" in r["interactiveUrl"]:
                        self.fail("Bad external URL at "+r["id"])
                    ids.add(r["id"])
                    entry=by_key.pop((kind,r["id"]),None)
                    if entry:
                        url=entry["metadataUrl"]
                        rel=url[len(SITE):]
                        if rel.startswith("/api/v1/items/"):
                            rel="/metadata/"+rel.rsplit("/",1)[1]+".json"
                        m=json.loads((OUT/rel[1:]).read_bytes())
                        self.assertEqual(m["position"],r["position"])
                        self.assertEqual(m["kind"],kind)
                        self.assertEqual(m["title"],entry["title"])
                        self.assertTrue(r["interactiveUrl"].endswith(m["interactiveUrl"]))
                total+=len(records)
            self.assertEqual(stats[group],total)
            self.assertEqual(data["counts"][group],len(ids))
            self.assertEqual(total,len(ids))
        self.assertFalse(by_key)

    def test_openapi_examples(self):
        spec=json.loads((OUT/"openapi.json").read_bytes())
        for path,operations in spec["paths"].items():
            self.assertEqual(list(operations),["get"])
            for field in operations["get"].get("parameters",[]):
                path=path.replace("{"+field["name"]+"}",field["example"])
            if path.startswith("/api/v1/items"):
                path="/metadata/"+("index" if path=="/api/v1/items" else path.split("/")[-1])+".json"
            self.assertTrue((OUT/path[1:]).is_file(),path)
