"""Local regression tests for source-grounded API guidance."""
import unittest

from scale_api import api_notes


class ApiNotesTest(unittest.TestCase):
    def notes(self, **row):
        result = api_notes(row)
        self.assertEqual(result, api_notes(dict(reversed(list(row.items())))))
        self.assertEqual(set(result), {"question", "answer", "action", "caution", "facts", "level", "rule"})
        for key in ("question", "answer", "action", "caution"):
            self.assertTrue(result[key].strip())
        self.assertIn(result["level"], ("reference", "detailed"))
        self.assertLessEqual(len(result["facts"]), 4)
        for fact in result["facts"]:
            self.assertIsInstance(fact, list)
            self.assertEqual(len(fact), 2)
            self.assertTrue(all(isinstance(x, str) and x for x in fact))
        return result

    def test_catalog_requires_supporting_parameters(self):
        row = dict(title="Malawi portal", method="GET", protocol="ckan",
                   endpoint="https://example.org/api/3/action/package_search")
        self.assertEqual(self.notes(**row)["rule"], "api-operation")
        result = self.notes(**row, parameters=["q", "rows", "start"])
        self.assertEqual(result["rule"], "api-catalog")
        self.assertIn("Malawi", result["question"])
        self.assertIn("rows and start", result["answer"])

    def test_local_language_registry_labels_without_route(self):
        result = self.notes(title="금융통계", outputs=["페이지", "금융회사명", "기준년월", "금융회사명"],
                            parameters=["인증키", "기준년월"], format="JSON and XML")
        self.assertEqual(result["rule"], "api-fields")
        self.assertIn("금융회사명, 기준년월", result["answer"])
        self.assertNotRegex(str(result), "GET|페이지|인증키")

    def test_template_and_matching_fields(self):
        result = self.notes(method="GET", endpointTemplate="/station/{id}", endpoint="/station/1234",
                            documentedOperations={"operations": [
                                {"method": "GET", "path": "/other", "outputs": ["unrelated"]},
                                {"method": "GET", "path": "/station/{id}", "inputs": [["id", "ignored"]],
                                 "outputs": [["rainfall", "ignored"]]}]})
        self.assertEqual(result["rule"], "api-operation")
        self.assertIn("GET /station/{id}", result["answer"])
        self.assertIn("rainfall", result["action"])
        self.assertNotRegex(str(result), "unrelated|ignored|1234")

    def test_docs_only_avoid_unrelated_global_fields(self):
        result = self.notes(parameters=["elsewhere"], documentedOperations={"operations": [
            {"method": "POST", "path": "/jobs", "inputs": [["area", "ignored"]]}]})
        self.assertIn("area", result["answer"])
        self.assertIn("POST", result["caution"])
        self.assertNotIn("elsewhere", str(result))

    def test_keep_unknown_access_and_status_explicit(self):
        self.assertEqual(self.notes()["facts"], [])
        self.assertEqual(self.notes(access="Restricted access")["level"], "reference")
        self.assertIn("eligibility", self.notes(access="Check eligibility")["answer"])
        result = self.notes(method="GET", endpoint="/test", access="Service unavailable")
        self.assertEqual(result["level"], "reference")
        self.assertIn("unavailable", result["answer"])

    def test_never_echo_examples_secrets_or_query_values(self):
        for address in ("https://example.org/stations?key=private#private", "https://private@example.org/test",
                        "/keys/private", "https://[broken", "//private"):
            result = self.notes(method="GET", endpoint=address, title="<b>private</b>",
                                access="Bearer private", parameters=["token", "area", "key=private"],
                                outputs=[["count", "private"]], example="private")
            self.assertNotRegex(str(result), r"private|token|example.org|<b>")


if __name__ == "__main__":
    unittest.main()
