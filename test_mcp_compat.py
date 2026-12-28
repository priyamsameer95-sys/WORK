import json
import unittest
from unittest.mock import patch

from agent_gateway import TOOLS, rpc


class GuidanceCompatibilityTests(unittest.TestCase):
    def call(self, args):
        status, response = rpc(None, {
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "get_guidance", "arguments": args},
        }, {})
        self.assertEqual(status, 200)
        return response["result"]

    def test_schema_and_handler_accept_search_aliases(self):
        schema = next(t for t in TOOLS if t["name"] == "get_guidance")["inputSchema"]
        self.assertEqual(schema["required"], ["id"])
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual({choice["required"][0] for choice in schema["anyOf"]},
                         {"kind", "type", "record_type"})
        for kind in ("api", "dataset"):
            for alias in ("kind", "type", "record_type"):
                with self.subTest(kind=kind, alias=alias), patch("agent_gateway.dispatch") as dispatch:
                    args = {"id": "water-001", alias: kind}
                    self.assertIn(kind, schema["properties"][alias]["enum"])
                    dispatch.return_value = (200, {}, json.dumps({"kind": kind, "id": "water-001"}).encode())
                    result = self.call(args)
                    self.assertFalse(result["isError"])
                    self.assertEqual(json.loads(result["content"][0]["text"]), {"kind": kind, "id": "water-001"})
                    self.assertEqual(dispatch.call_args.args[1:], (f"/api/v2/records/{kind}/water-001", "include=guidance"))

    def test_equal_aliases_are_accepted_and_conflicts_are_rejected(self):
        with patch("agent_gateway.dispatch", return_value=(200, {}, b"{}")) as dispatch:
            result = self.call({"kind": "api", "type": "api", "record_type": "api", "id": "water-001"})
            self.assertFalse(result["isError"])
            result = self.call({"kind": "api", "record_type": "dataset", "id": "water-001"})
            self.assertTrue(result["isError"])
            self.assertIn("Conflicting", result["content"][0]["text"])
            self.assertEqual(dispatch.call_count, 1)

    def test_invalid_arguments_do_not_reach_catalogue(self):
        bad = [{"id": "water-001"}, {"kind": "api"}, {"kind": "oops", "id": "water-001"},
               {"type": [], "id": "water-001"}, {"type": "api", "id": "../bad"},
               {"kind": "api", "id": "water-001", "extra": "ignored"}]
        with patch("agent_gateway.dispatch") as dispatch:
            for args in bad:
                with self.subTest(args=args):
                    self.assertTrue(self.call(args)["isError"])
            dispatch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
