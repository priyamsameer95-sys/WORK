"""Cover publication, privacy and authorization at the same WSGI entry point Vercel uses."""
from io import BytesIO
from hashlib import sha256
import hmac
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
from unittest import TestCase
from urllib.parse import urlencode, urlsplit

from .publication import TERMS_VERSION
from .store import Store
from .web import ContributionApp, release_origin

ORIGIN = "http://localhost:8798"


class SignedIn:
    issuer = "https://common-indices-test.clerk.accounts.dev"
    key = "development-key"
    configured_for_publication = True

    def has_signing_key(self):
        return True

    def identify(self, token, origin):
        if origin == ORIGIN:
            return {"Bearer first": "user_first", "Bearer second": "user_second"}.get(token)

    def verified_email(self, owner):
        return "creator@example.org" if owner == "user_first" else None


class ContributionIntegration(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.database = Path(temp.name) / "local.sqlite3"
        self.store = Store(str(self.database), sqlite=True)
        self.app = ContributionApp(self.store, SignedIn(), lambda e: ORIGIN,
                                   preview=True)
        self.payload = dict(kind="API", url="https://example.org/docs", role="creator",
            name="Test transit guide", provider="Transit test team",
            access="API key", endpoint="https://example.org/v1/stops/{stop_id}/arrivals",
            method="GET", description="Find the next bus departures for a public stop.",
            build="Build a departures screen with a next-arrival time.",
            notes="Check the provider for quotas and rate limits.", display="Transit test team",
            authority="yes", terms=TERMS_VERSION, contactMode="none")

    def request(self, uri, data=None, *, token="", origin=ORIGIN, method=None, accept="", proof=""):
        path = urlsplit(uri)
        body = urlencode(data).encode() if data is not None else b""
        seen = {}
        def start(status, headers):
            seen.update(status=int(status[:3]), headers=dict(headers))
        result = b"".join(self.app({
            "PATH_INFO": path.path, "QUERY_STRING": path.query, "HTTP_ACCEPT": accept,
            "HTTP_AUTHORIZATION": "Bearer " + token, "HTTP_ORIGIN": origin,
            "HTTP_X_CI_CONTRIBUTION_PROOF": proof,
            "REQUEST_METHOD": method or ("GET" if data is None else "POST"),
            "CONTENT_TYPE": "application/x-www-form-urlencoded",
            "CONTENT_LENGTH": str(len(body)), "wsgi.input": BytesIO(body),
        }, start))
        self.assertIn("no-store", seen["headers"]["Cache-Control"])
        if result and "application/json" in seen["headers"]["Content-Type"]:
            result = json.loads(result)
        else:
            result = result.decode()
        self.headers = seen["headers"]
        return seen["status"], result

    def test_production_sign_in_uses_canonical_origin_and_proxy(self):
        self.app.auth.proxy_url = "https://commonindices.com/auth"
        self.app.origin = lambda env: "https://www.commonindices.com"
        self.assertEqual(self.request("/api/contribute?_ci_route=editor&ci_auth=start&return=unused")[0], 307)
        self.assertEqual(self.headers["Location"], "https://commonindices.com/contribute?ci_auth=start")
        self.app.origin = lambda env: "https://commonindices.com"
        status, html = self.request("/contribute?ci_auth=start")
        self.assertEqual(status, 200)
        self.assertIn('data-proxy="https://commonindices.com/auth"', html)
        self.assertEqual(html.count('rel="preload" as="script" crossorigin="anonymous"'), 2)
        self.assertIn('href="/auth/npm/@clerk/clerk-js@6/dist/clerk.browser.js"', html)
        self.assertIn('href="/auth/npm/@clerk/ui@1/dist/ui.browser.js"', html)
        directives = dict(entry.split(" ", 1) for entry in self.headers["Content-Security-Policy"].split("; "))
        for field in ("script-src", "frame-src"):
            self.assertIn("https://*.protect.clerk.com", directives[field].split())
        self.assertIn("https://*.protect.clerk.com:*", directives["connect-src"].split())
        self.assertEqual(directives["worker-src"], "'self' blob:")
        self.assertNotIn("'unsafe-inline'", directives["script-src"])

    def test_directory_is_public_but_account_data_requires_sign_in(self):
        status, html = self.request("/contribute/listings")
        self.assertEqual(status, 200)
        self.assertIn("No community listings yet", html)
        self.assertIn('href="/contribute">Add a listing', html)
        self.assertIn('href="/browse"', html)
        self.assertIn('id="logout"', html)
        self.assertNotIn('id="editor"', html)
        self.assertEqual(self.request("/contribute/history")[0], 401)
        self.assertEqual(self.request("/contribute/check", {"url": self.payload["url"], "kind":"API"})[0], 401)

    def test_opted_in_publication_requires_botid_verdict_for_exact_form_and_session(self):
        secret = "de" * 32
        self.app.botid_secret = secret
        self.assertIn('data-botid="basic"', self.request("/contribute")[1])
        self.assertNotIn('data-botid="basic"', self.request("/contribute/mine")[1])
        self.assertEqual(self.request("/contribute", self.payload, token="first")[0], 403)
        self.assertEqual(self.request("/api/contribute?_ci_route=editor", self.payload, token="first")[0], 403)
        self.assertEqual(self.request("/contribute/check", {"url": self.payload["url"], "kind":"API"}, token="first")[0], 200)
        self.assertEqual(self.store.page(2**63 - 1)[0], [])

        def sign(expires):
            signed = json.dumps([
                "ci-contribution-botid-v1", expires, ORIGIN, sha256(b"Bearer first").hexdigest(),
                sha256(urlencode(self.payload).encode()).hexdigest(),
            ], separators=(",", ":")).encode()
            return f"{expires}.{hmac.new(bytes.fromhex(secret), signed, sha256).hexdigest()}"

        stale = sign(int(time()) - 10)
        proof = sign(int(time()) + 60)
        altered = dict(self.payload, name="Different content")
        self.assertEqual(self.request("/contribute", self.payload, token="first", proof=stale)[0], 403)
        self.assertEqual(self.request("/contribute", altered, token="first", proof=proof)[0], 403)
        self.assertEqual(self.request("/contribute", self.payload, token="second", proof=proof)[0], 403)
        self.assertEqual(self.request("/contribute", self.payload, token="first", proof=proof)[0], 201)
        self.assertEqual(self.request("/contribute", self.payload, token="first", proof=proof)[0], 409)

    def test_on_site_editor_and_sign_in_methods(self):
        status, html = self.request("/api/contribute?_ci_route=editor")
        self.assertEqual(status, 200)
        self.assertNotIn('/auth/npm/', html)
        for option in ("Continue with Google", "Continue with GitHub", "Continue with Microsoft", "Email me a code"):
            self.assertIn(option, html)
        self.assertIn('value="' + TERMS_VERSION + '"', html)
        self.assertNotIn("Demo contact", html)
        self.assertEqual(self.request("/contribute/status"), (200, {"ready": True}))
        self.app.auth.has_signing_key = lambda: False
        self.assertEqual(self.request("/contribute/status"), (503, {"ready": False}))
        self.assertEqual(self.request("/contribute/mine", method="HEAD"), (200, ""))

    def test_signed_out_read_only_and_ownership(self):
        self.assertEqual(self.request("/contribute", self.payload)[0], 401)
        self.assertEqual(self.request("/contribute", self.payload, token="first", origin="https://example.net")[0], 403)
        status, result = self.request("/contribute", self.payload, token="first")
        self.assertEqual(status, 201)
        identity = result["id"]
        # New worker instances see the same durable data.
        self.app.store = Store(str(self.database), sqlite=True)
        status, html = self.request(f"/api/contribute?_ci_route=listing&_ci_id={identity}")
        self.assertEqual(status, 200)
        self.assertIn("Test transit guide", html)
        self.assertIn("What you could build", html)
        self.assertIn("Cite this listing", html)
        self.assertNotIn("user_first", html)
        self.assertNotIn("creator@example.org", html)
        self.assertIn("Test transit guide", self.request("/contribute/listings")[1])
        self.assertEqual(self.request("/contribute/history", token="second")[1]["items"], [])
        self.assertEqual(self.request(f"/contribute/owned/{identity}", token="second")[0], 404)
        self.assertEqual(self.request("/contribute/unpublish", {"id": identity}, token="second")[0], 404)

    def test_verified_contact_withdrawal_and_stale_revision(self):
        opt_in = dict(self.payload, contactMode="verified", contactConsent="yes", contactAddress="creator@example.org")
        self.assertEqual(self.request("/contribute", dict(opt_in, contactAddress="wrong@example.org"), token="first")[0], 422)
        self.assertEqual(self.request("/contribute", opt_in, token="second")[0], 422)
        result = self.request("/contribute", opt_in, token="first")[1]
        identity = result["id"]
        path = "/contribute/listing/" + identity
        self.assertIn("mailto:creator@example.org", self.request(path)[1])
        self.assertEqual(self.request("/contribute/hide-email", {"id": identity}, token="first")[0], 200)
        self.assertNotIn("creator@example.org", self.request(path)[1])
        self.assertEqual(self.request("/contribute", dict(opt_in, edit=identity, revision="1"), token="first")[0], 409)
        self.assertEqual(self.request("/contribute/unpublish", {"id": identity}, token="first")[0], 200)
        self.assertEqual(self.request(path)[0], 404)
        self.assertNotIn("Test transit guide", self.request("/contribute/listings")[1])

    def test_term_version_duplicates_and_private_reports(self):
        self.assertEqual(self.request("/contribute", dict(self.payload, terms="old"), token="first")[0], 422)
        self.assertEqual(self.request("/contribute", dict(self.payload, contactMode="demo"), token="first")[0], 422)
        identity = self.request("/contribute", self.payload, token="first")[1]["id"]
        self.assertEqual(self.request("/contribute", self.payload, token="second")[0], 409)
        report = dict(id=identity, reason="rights", detail="Please check the owner attribution.", reply="reporter@example.org")
        status, html = self.request("/contribute/report", report, accept="text/html")
        self.assertEqual(status, 200)
        self.assertIn("Report received", html)
        self.assertNotIn(report["reply"], html)
        self.assertEqual(self.request("/contribute/report", report)[0], 200)
        with self.store.transaction() as db:
            saved, = db("SELECT reply_to FROM ci_reports").fetchall()
        self.assertEqual(saved["reply_to"], report["reply"])
        self.assertIn("Contact Common Indices", self.request("/contribute/notice")[1])

    def test_public_policies_without_signin_or_database(self):
        self.app.auth = self.app.store = None
        for name, title in (("terms", "Terms &amp; Conditions"), ("notice", "Privacy Policy")):
            path = "/contribute/" + name
            status, doc = self.request(path)
            self.assertEqual(status, 200)
            self.assertIn("<h1>" + title + "</h1>", doc)
            self.assertIn("never monetise", doc)
            self.assertIn("noindex,follow", doc)
            self.assertIn('href="/contribute/notice#contact"', doc)
            self.assertNotIn("<script", doc)
            self.assertNotIn("<!-- Contact form -->", doc)
            self.assertNotIn("pk_test_", doc)
            self.assertEqual(self.request(path, method="HEAD"), (200, ""))
            ids = re.findall(r' id="([^"]+)"', doc)
            self.assertEqual(len(ids), len(set(ids)))
            for anchor in re.findall(r'href="#([^"]+)"', doc):
                self.assertIn(anchor, ids)
            if name == "notice":
                self.assertEqual(doc.count('action="/contribute/report"'), 1)
                self.assertIn("Hide email", doc)
            else:
                self.assertIn("laws of India", doc)
                self.assertIn('id="liability"', doc)
                self.assertIn('id="claims"', doc)
            self.app.preview = False
            rewritten = self.request("/api/contribute?_ci_route=" + name)[1]
            self.assertIn("<h1>" + title + "</h1>", rewritten)
            self.assertNotIn("Preview draft", rewritten)
            self.assertNotIn("Use fictional details", rewritten)
            self.app.preview = True

    def test_updated_agreement_and_private_request_confirmation(self):
        self.assertEqual(self.request("/contribute", dict(self.payload, terms="2026-12-27"), token="first")[0], 422)
        invalid = dict(reason="privacy", detail="Wrong email in the entry reader@example.org")
        code, response = self.request("/contribute/report", invalid, accept="text/html")
        self.assertEqual(code, 422)
        self.assertIn("Report not sent", response)
        self.assertIn("/contribute/notice#contact", response)
        self.assertNotIn("reader@example.org", response)
        self.assertIsInstance(self.request("/contribute/report", invalid)[1], dict)
        for reason in ("urgent", "appeal", "correction", "privacy"):
            details = dict(reason=reason, detail="Please check the attribution on this entry.", reply="reader@example.org")
            status, body = self.request("/contribute/report", details, accept="text/html")
            self.assertEqual(status, 200)
            self.assertRegex(body, r"CI-[0-9A-F]{12}")
            self.assertNotIn(details["reply"], body)
            self.assertNotIn(details["detail"], body)
            self.assertIn("No live report was sent", body)
            self.assertEqual(self.request("/contribute/report", details, accept="text/html")[1], body)
        with self.store.transaction() as db:
            self.assertEqual(db("SELECT COUNT(*) FROM ci_reports").fetchone()[0], 4)

    def test_environment_or_origin_cannot_be_selected_by_request(self):
        self.assertEqual(release_origin({"HTTP_HOST": "commonindices.com"},
                                       {"VERCEL_ENV": "production"}), "https://commonindices.com")
        self.assertIsNone(release_origin({"HTTP_HOST": "example.org"},
                                         {"VERCEL_ENV": "production"}))
        self.assertIsNone(release_origin({"HTTP_HOST": "work.vercel.app"},
                                         {"VERCEL_ENV": "preview"}))
