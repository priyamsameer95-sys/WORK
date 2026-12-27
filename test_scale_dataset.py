"""Offline catalog examples, including sparse records and hostile metadata."""
import unittest

from scale_dataset import dataset_notes


class DatasetNotes(unittest.TestCase):
    def get(self, key, code="", title="Study", **metadata):
        record = dict(catalog_key=key, identifier=code, title=title, **metadata)
        out = dataset_notes(record)
        self.assertEqual(out, dataset_notes(record))
        self.assertEqual(set(out), {"question", "answer", "action", "caution", "facts", "level", "rule"})
        self.assertTrue(all(out[field] and isinstance(out[field], str)
                            for field in ("question", "answer", "action", "caution")))
        self.assertLessEqual(len(out["facts"]), 4)
        self.assertTrue(all(isinstance(pair,list) and len(pair)==2 and all(isinstance(x,str) and x for x in pair)
                            for pair in out["facts"]))
        return out

    def test_source_and_indicator_stay_paired(self):
        r = self.get("wb", "2 / SP.POP.TOTL", "Population, total")
        self.assertEqual((r["rule"],r["level"]), ("world-bank","detailed"))
        self.assertIn("source 2", r["answer"])
        self.assertIn("SP.POP.TOTL",r["answer"])
        self.assertIn("Population, total",r["question"])
        self.assertEqual(self.get("wb", "SP.POP.TOTL")["level"], "reference")

    def test_access_layers(self):
        r = self.get("ogd","abc",access="API key for records", collection="xyz")
        self.assertIn("metadata", r["answer"])
        self.assertIn("requires an API key",r["answer"])
        self.assertEqual(dict(r["facts"])["Collection ID"], "xyz")
        self.assertEqual(self.get("ogd","abc")["level"],"reference")

    def test_doi_needs_a_supported_resolver_and_stays_a_reference(self):
        doi = "10.15468/4yu8ac"
        r = self.get("archive", doi, source="https://doi.org/"+doi)
        self.assertEqual((r["rule"],r["level"]), ("doi","reference"))
        self.assertIn(doi,r["answer"])
        self.assertEqual(self.get("archive",doi,source="https://doi.org/10.15468/else")["rule"],"reference")

    def test_file_guidance_uses_reported_formats(self):
        for fmt, phrase in (("JSON, CSV","delimiter"), ("WMS, WFS","coordinate system"), ("XLS","sheet")):
            with self.subTest(fmt=fmt):
                r=self.get("fr","abc",format=fmt,frequency="daily",license="CC BY")
                self.assertIn(phrase,r["action"])
                self.assertIn(fmt,r["answer"])
                self.assertEqual(dict(r["facts"])["Listed license"],"CC BY")
        self.assertEqual(self.get("fr","x",format="Other or unconfirmed")["level"],"reference")

    def test_hub_recommendation(self):
        r=self.get("hub","deepmind/code_contests", format="parquet", modality="tabular,text",
                   language="en", license="cc-by-4.0", size="10K<n<100K",access="Keyless index")
        self.assertIn("deepmind/code_contests", r["question"])
        self.assertIn("tabular, text",r["answer"])
        self.assertIn("Parquet",r["action"])
        self.assertEqual(dict(r["facts"])["Size band"],"10K<n<100K")
        self.assertNotIn("Keyless",str(r))
        self.assertEqual(self.get("hub","a/b",modality="text")["level"],"reference")

    def test_dataflow_schema_and_geography(self):
        r = self.get("oecd", "ESTAT,SEEA_AEA_A,1.4", "Air Emissions Accounts",catalog="OECD Data Explorer")
        self.assertEqual(dict(r["facts"]), {"Agency":"ESTAT","Dataflow":"SEEA_AEA_A","Version":"1.4"})
        r = self.get("mel","example",outputs=["geo_shape","property_id","roof_type"])
        self.assertIn("property_id",r["answer"])
        self.assertIn("uniqueness",r["caution"])
        self.assertEqual(self.get("amrut","amrut:bridge")["rule"],"layer")
        self.assertEqual(self.get("sdg","1.1.1")["rule"],"series")

    def test_no_inferred_coverage_or_release_date(self):
        entry=self.get("other","identifier", country="Mexico", date="2020-12-01", snapshot="2021-11-01",
                       provider="Data Center", category="Notices")
        self.assertEqual(entry["level"], "reference")
        for text in ("Mexico","2020","2021","downloadable"):
            self.assertNotIn(text,str(entry))
        self.assertEqual(dataset_notes({})["level"],"reference")

    def test_output_never_copies_urls_or_credentials(self):
        entry=self.get("hub","api_key=private",title="<script>hijack()</script>",
                       source="https://secret.test/",provider="a@secret.test",catalog="https://host.test",
                       format="Bearer my-secret",category="token%3Dpassword")
        for text in ("private","secret","test","password","<script>"):
            self.assertNotIn(text,str(entry))
        self.assertEqual(entry["level"],"reference")
