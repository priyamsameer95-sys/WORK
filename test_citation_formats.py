"""Run offline with python3 -B -m unittest test_citation_formats."""
import json
import unittest

from citation_formats import render_citation


def render(**changes):
    entry = dict(title="Water data", author="Common Indices",
                 url="https://commonindices.com/directory/guides/water", kind="guide")
    return render_citation(**{**entry, **changes})


class CiteTests(unittest.TestCase):
    def test_plain_strings_and_missing_dates(self):
        result = render()
        self.assertEqual(set(result), {"apa", "bibtex", "ris", "csl"})
        self.assertTrue(all(isinstance(value, str) for value in result.values()))
        self.assertEqual(result, render())
        self.assertEqual(result["apa"], "Common Indices. (n.d.). Water data [Guide]. "
                         "https://commonindices.com/directory/guides/water")
        self.assertIn("author = {{Common Indices}}", result["bibtex"])
        self.assertNotIn("year =", result["bibtex"])
        self.assertNotIn("date =", result["bibtex"])
        self.assertIn("AU  - Common Indices,\r\n", result["ris"])
        self.assertNotRegex(result["ris"], r"(PY|DA|DO)  - ")
        self.assertIn("\n  {", result["csl"])
        item, = json.loads(result["csl"])
        self.assertNotIn("issued", item)
        self.assertNotIn("DOI", item)
        self.assertEqual(item["author"], [{"literal": "Common Indices"}])
        self.assertIn("@misc{" + item["id"] + ",", result["bibtex"])
        self.assertNotEqual(item["id"], json.loads(render(url="https://example.org")["csl"])[0]["id"])

    def test_page_types_and_dates(self):
        for kind, genre in [("api", "API documentation"), ("comparison", "Comparison"),
                            ("record", "Catalog record"), ("guide", "Guide")]:
            with self.subTest(kind=kind):
                result = render(kind=kind, date="2024-02-09")
                self.assertIn(f"(2024, February 9). Water data [{genre}].", result["apa"])
                item, = json.loads(result["csl"])
                self.assertEqual(item["type"], "webpage")
                self.assertEqual(item["genre"], genre)
                self.assertEqual(item["issued"], {"date-parts": [[2024, 2, 9]]})
                self.assertTrue(result["ris"].startswith("TY  - ELEC\r\n"))
                self.assertIn("DA  - 2024/02/09\r\n", result["ris"])
                self.assertIn("year = {2024}", result["bibtex"])

    def test_dataset_doi_keeps_original_link_in_exchange_formats(self):
        url = "https://example.org/data/rainfall?part=A%20B&date=2024#table_2"
        doi = "10.5555/Data.7_(R1)/v1"
        result = render(kind="dataset", author="Water Board, Inc.", title="Rainfall",
                        date="2024-02-29", doi=doi, url=url)
        self.assertEqual(result["apa"], "Water Board, Inc. (2024). Rainfall [Data set]. "
                         "https://doi.org/" + doi)
        self.assertIn("doi = {" + doi + "}", result["bibtex"])
        self.assertIn("url = {" + url + "}", result["bibtex"])
        self.assertIn("TY  - DATA\r\nAU  - Water Board,, Inc.\r\n", result["ris"])
        self.assertIn("DO  - " + doi + "\r\nUR  - " + url, result["ris"])
        item, = json.loads(result["csl"])
        self.assertEqual((item["type"], item["DOI"], item["URL"]), ("dataset", doi, url))
        self.assertEqual(item["issued"]["date-parts"], [[2024, 2, 29]])

    def test_multilingual_and_tex_literals(self):
        author = "서울시 & São Paulo"
        title = "بيانات காற்று · 風 #1_$5 25% {A} ~^"
        url = "https://例え.テスト/자료"
        result = render(author=author, title=title, url=url)
        item, = json.loads(result["csl"])
        self.assertEqual((item["author"][0]["literal"], item["title"], item["URL"]), (author, title, url))
        self.assertIn(author + ". (n.d.). " + title, result["apa"])
        self.assertIn("TI  - " + title, result["ris"])
        self.assertIn(r"서울시 \& São Paulo", result["bibtex"])
        self.assertIn(r"風 \#1\_\$5 25\% \textbraceleft{}A\textbraceright{}", result["bibtex"])
        self.assertIn(r"\textasciitilde{}\textasciicircum{}", result["bibtex"])

    def test_untrusted_newlines_and_commands_do_not_create_fields(self):
        result = render(author="City\x00\r\nDO  - injected",
                        title="A\u2028ER  -\nTY  - DATA\u202e" + r"}\input{fake}^^5C")
        bib = result["bibtex"]
        self.assertNotIn(r"\input", bib)
        self.assertNotIn("^^", bib)
        self.assertEqual(bib.count("{"), bib.count("}"))
        self.assertNotIn("\nTY", bib)
        self.assertTrue(all("\x00" not in text and "\u202e" not in text for text in result.values()))
        self.assertEqual([line[:2] for line in result["ris"].splitlines()],
                         ["TY", "AU", "TI", "M3", "UR", "ER"])

    def test_unsafe_links_raise_instead_of_rewriting(self):
        for url in [None, "", "/local", "//example.org", "javascript:alert(1)", "file:///test",
                    "https://", "https://example.org:99999", "https://user:pass@example.org/",
                    "https://a..org", "https://999.1.1.1", "https://bad host/path", "https://bad\n.org",
                    "https://example.org/a%0d%0aTY", r"https://example.org/}\input{fake}",
                    "https://example.org/%xx", "https://example.org/\u202eabc"]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                render(url=url)

    def test_invalid_metadata_and_editorial_doi(self):
        for changes in [{"author": " \n\t"}, {"title": None}, {"kind": "unknown"},
                        {"date": "2024"}, {"date": "2024-04-31"}, {"date": "20240215"},
                        {"doi": "10.1234/demo"}, {"kind": "record", "doi": "10.1234/demo"},
                        {"kind": "dataset", "doi": "https://doi.org/10.1234/demo"},
                        {"kind": "api", "doi": "10.1234/demo\nER  - "},
                        {"kind": "dataset", "doi": "10.1234/../demo"}]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                render(**changes)


if __name__ == "__main__":
    unittest.main()
