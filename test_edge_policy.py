"""Check the deployment rule and preview's pre-dispatch gate without sockets or a build."""
from io import BytesIO
import unittest

from audit_crawl_delivery import ALLOWED, BLOCKED, OTHER, check_deployment
from preview_site import LocalSite


class RequestProbe(LocalSite):
    """Run the HTTP parser and real error response, stopping at handler dispatch."""

    def __init__(self, method, path, *agents):
        headers = "".join(f"User-Agent: {agent}\r\n" for agent in agents)
        self.rfile = BytesIO(f"{method} {path} HTTP/1.1\r\nHost: localhost\r\n{headers}\r\n".encode())
        self.output = BytesIO()
        self.wfile = self.output
        self.dispatched = False
        self.handle_one_request()

    def log_message(self, *args):
        pass

    def do_GET(self):
        self.dispatched = True

    do_HEAD = do_POST = do_GET


class EdgePolicyTests(unittest.TestCase):
    def test_deployment_policy(self):
        check_deployment()

    def test_pre_dispatch_policy(self):
        requests = (("GET", "/"), ("HEAD", "/browse"), ("GET", "/record/api/community-1579"),
                    ("GET", "/robots.txt"), ("POST", "/api/mcp"))
        for agent in ALLOWED + BLOCKED + OTHER:
            for ua in (agent, agent.swapcase(), f"Mozilla/5.0 (compatible; {agent}/1.0)"):
                for method, path in requests:
                    with self.subTest(ua=ua, method=method, path=path):
                        probe = RequestProbe(method, path, ua)
                        self.assertEqual(probe.dispatched, agent not in BLOCKED)
                        if agent in BLOCKED:
                            self.assertIn(b" 403 Forbidden\r\n", probe.output.getvalue())
                        else:
                            self.assertEqual(probe.output.getvalue(), b"")

    def test_repeated_headers_and_token_boundaries(self):
        for agents in (("Mozilla/5.0", "GPTBot"), ("ClaudeBot", "Mozilla/5.0")):
            probe = RequestProbe("GET", "/", *agents)
            self.assertFalse(probe.dispatched)
            self.assertIn(b" 403 Forbidden\r\n", probe.output.getvalue())
        for allowed in ((), ("Mozilla/5.0",), ("NotGPTBot",), ("ClaudeBot-Other",)):
            self.assertTrue(RequestProbe("GET", "/", *allowed).dispatched)


if __name__ == "__main__":
    unittest.main()
