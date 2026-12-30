"""Smoke-test the real build, including every downloaded metadata shard."""
import gzip
import hashlib
import json
from pathlib import Path
import unittest
from urllib.parse import urlencode, urlsplit
from xml.etree import ElementTree as ET

from catalog_http import dispatch, local_catalog
from catalog_records import locator_asset, locator_bucket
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
    def listing_urls(self):
        root=ET.parse(OUT/"sitemap.xml")
        urls: dict[str, set[str]] = {"api":set(),"dataset":set()}
        for child in root.findall(".//{*}loc"):
            if not child.text:
                self.fail("Missing sitemap location")
            path=OUT/urlsplit(child.text).path[1:]
            kind=path.name.split("-")[1]
            if kind not in ("apis","datasets"):
                continue
            payload=path.read_bytes()
            if path.suffix==".gz":
                payload=gzip.decompress(payload)
            self.assertLess(len(payload),50*1024*1024)
            entries=ET.fromstring(payload).findall(".//{*}loc")
            self.assertGreater(len(entries),0)
            self.assertLessEqual(len(entries),50000)
            group=urls[kind[:-1]]
            for entry in entries:
                if not entry.text:
                    self.fail("Missing record location")
                self.assertNotIn(entry.text,group)
                group.add(entry.text)
        return urls

    def test_feeds(self):
        data=json.loads((OUT/"catalog/index.json").read_bytes())
        pages=json.loads((OUT/"catalog/pages.json").read_bytes())
        schema=json.loads((OUT/"catalog/schema.json").read_bytes())
        by_key={(item["kind"],item["id"]):item for item in pages["records"]}
        self.assertEqual(pages["count"],len(by_key))
        stats=json.loads((OUT.parent/"report.json").read_bytes())
        urls=self.listing_urls()
        self.assertEqual(pages["allCount"],sum(data["counts"].values()))
        for kind in ("api","dataset"):
            group=kind+"s"
            total=0
            ids=set()
            addresses: dict[str, tuple[int, int]] = {}
            for bucket in data["lookup"][kind]:
                for line in gzip.decompress((OUT/locator_asset(kind,bucket)).read_bytes()).decode().splitlines():
                    identity,raw_part,raw_offset=line.split("\t")
                    self.assertNotIn(identity,addresses)
                    self.assertEqual(locator_bucket(kind,identity),bucket)
                    addresses[identity]=(int(raw_part),int(raw_offset))
            for part,info in enumerate(data[group]["parts"],1):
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
                for offset,r in enumerate(records):
                    if not all(r.get(key) for key in ("id","title","source")) or r["kind"]!=kind:
                        self.fail("Missing required identity")
                    if not schema["properties"].keys() >= r.keys():
                        self.fail("Undocumented fields "+repr(r.keys()-schema["properties"].keys()))
                    if not r["source"].startswith("https://") or "localhost:" in r["interactiveUrl"]:
                        self.fail("Bad external URL at "+r["id"])
                    ids.add(r["id"])
                    self.assertEqual(addresses.pop(r["id"]),(part,offset))
                    urls[kind].remove(r["canonicalUrl"])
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
                    else:
                        self.assertEqual(r["canonicalUrl"],f'{SITE}/record/{kind}/{r["id"]}')
                        self.assertEqual(r["metadataUrl"],f'{SITE}/api/v2/records/{kind}/{r["id"]}')
                total+=len(records)
            self.assertEqual(stats[group],total)
            self.assertEqual(data["counts"][group],len(ids))
            self.assertEqual(total,len(ids))
            self.assertFalse(addresses)
            self.assertFalse(urls[kind])
        self.assertFalse(by_key)

    def test_openapi_examples(self):
        spec=json.loads((OUT/"openapi.json").read_bytes())
        catalog=local_catalog(OUT)
        agent_spec = json.loads((OUT/"agents/openapi.json").read_bytes())
        self.assertEqual(spec["paths"]["/api/v1/search"], agent_spec["paths"]["/api/v1/search"])
        for path,operations in spec["paths"].items():
            self.assertEqual(list(operations),["get"])
            for field in operations["get"].get("parameters",[]):
                if field["in"]=="path":
                    path=path.replace("{"+field["name"]+"}",str(field["example"]))
            if path == "/api/v1/search":
                operation = operations["get"]
                args = {field["name"]: field["example"] for field in operation["parameters"]
                        if field["name"] in {"q", "type", "limit", "country"}}
                status, _, body = dispatch(catalog, path, urlencode(args))
                self.assertEqual(status, 200)
                page = json.loads(body)
                schema = operation["responses"]["200"]["content"]["application/json"]["schema"]
                self.assertTrue(set(schema["required"]) <= page.keys() <= schema["properties"].keys())
                if page.get("nextCursor"):
                    status, _, following = dispatch(catalog, path, urlencode(dict(args, cursor=page["nextCursor"])))
                    self.assertEqual(status, 200)
                    self.assertTrue(json.loads(following)["results"])
                    self.assertTrue({r["id"] for r in page["results"]}.isdisjoint(
                        r["id"] for r in json.loads(following)["results"]))
                self.assertEqual(page["query"], args["q"])
                self.assertEqual(page["count"], len(page["results"]))
                self.assertLessEqual(page["count"], args["limit"])
                self.assertIn("water-001", {r["id"] for r in page["results"]})
                item_schema = schema["properties"]["results"]["items"]
                for result in page["results"]:
                    self.assertTrue(set(item_schema["required"]) <= result.keys() <= item_schema["properties"].keys())
                    self.assertEqual(result["type"], args["type"])
                    record = catalog.record(result["type"], result["id"])
                    self.assertEqual(result["url"], record["canonicalUrl"])
                continue
            if path.startswith("/api/v2/"):
                self.assertEqual(dispatch(catalog,path)[0],200,path)
                continue
            if path.startswith("/api/v1/items"):
                path="/metadata/"+("index" if path=="/api/v1/items" else path.split("/")[-1])+".json"
            self.assertTrue((OUT/path[1:]).is_file(),path)
