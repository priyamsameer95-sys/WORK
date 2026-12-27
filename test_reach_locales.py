"""Localized task guides must work as plain HTML with the same evidence as English."""
import json
import unittest

import reach_locales as locales
from comparison_pages import pilot_guides, resolve_guides
from discovery_pages import SITE
from test_discovery_output import Document


class LocalGuides(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pilots = [q for q in pilot_guides() if q["slug"] in locales.LOCALES]
        records = {o["id"]: dict(kind="api", id=o["id"], title=o["label"], provider=o["label"],
                                  canonicalUrl=SITE + "/record/api/" + o["id"], source=o["reference"])
                   for p in pilots for o in p["options"]}
        cls.questions = resolve_guides(pilots, {}, records)
        cls.pages = dict(locales.pages(cls.questions))

    def test_canonicals_and_alternates(self):
        self.assertEqual(set(self.pages), {"/directory/guides/uk-france-company-ids-fr",
                                          "/directory/guides/brazil-argentina-place-codes-pt-br"})
        for slug, lang in locales.LOCALES.items():
            path = locales.localized_path(slug)
            english = locales.BASE + slug
            html = self.pages[path].decode()
            page = Document(html)
            self.assertEqual(page.canonicals, [SITE + path])
            self.assertIn(f'<html lang="{lang}">', html)
            self.assertIn(f'hreflang="{lang}" href="{SITE}{path}"', html)
            self.assertIn(f'hreflang="en" href="{SITE}{english}"', html)
            self.assertIn(locales.alternates(slug), html)
            self.assertIn(english, page.anchors)
            self.assertIn(path, Document(locales.language_link(slug)).anchors)
            self.assertIn("cite", page.ids)
            self.assertIn(f'name="citation_public_url" content="{SITE}{path}"', html)
            self.assertNotIn("#view=", html)

    def test_source_credit_and_language(self):
        for question in self.questions:
            path = locales.localized_path(question["slug"])
            html = self.pages[path].decode()
            page = Document(html)
            entities = {item["@type"]: item for item in json.loads(page.schemas[0])["@graph"]}
            lang = locales.LOCALES[question["slug"]]
            self.assertEqual(entities["WebPage"]["inLanguage"], lang)
            article = entities["Article"]
            self.assertEqual(article["inLanguage"], lang)
            self.assertEqual(article["author"]["@id"], SITE + "/#organization")
            self.assertEqual(article["dateModified"], question["date"])
            for source in question["options"]:
                self.assertIn(source["reference"], article["citation"])
                self.assertIn(source["reference"], page.anchors)
                self.assertIn(source["canonical"], page.anchors)
            self.assertIn(locales.COPY[lang]["review"], html)

    def test_examples_and_source_changes(self):
        fr = self.pages["/directory/guides/uk-france-company-ids-fr"].decode()
        br = self.pages["/directory/guides/brazil-argentina-place-codes-pt-br"].decode()
        for text in ("SIREN à neuf chiffres", "SIRET à quatorze chiffres", "items[].company_number",
                     "Exemple fictif", "La%20Poste&amp;per_page=2&amp;page=1"):
            self.assertIn(text, fr)
        for text in ("São Paulo", "BR-35", "AR-06", "06 em 6", "Cidade Autônoma de Buenos Aires"):
            self.assertIn(text, br)
        question = self.questions[0]
        with self.assertRaisesRegex(ValueError, "source mapping"):
            list(locales.pages([dict(question, options=question["options"][:1])]))

    def test_no_extra_pages_for_unrelated_slugs(self):
        self.assertEqual(list(locales.pages([{"slug": "unrelated"}])), [])
        self.assertEqual(locales.language_link("unrelated"), "")
        self.assertEqual(locales.alternates("unrelated"), "")


if __name__ == "__main__":
    unittest.main()
