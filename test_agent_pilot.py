"""Exercise the private pilot through WSGI, with an isolated ledger per test.

Run with python -B -m unittest test_agent_pilot. SQLite is the default.
Set CI_TEST_DSN to a local PostgreSQL test URI to use a fresh schema instead.
"""
from datetime import datetime, timedelta
from io import BytesIO
import json
import os
import re
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

import agent_ledger
from contributions.store import Store
from contributions.web import ContributionApp, SITE


STATE = "/agents/verify/state"
REWRITE = "/api/contribute?_ci_route=pilot-state"
MATCH = [("api", "water-001")]
PILOT_START = int(datetime.fromisoformat("2027-01-04T10:00:00+05:30").timestamp())
WEEK_ONE = int(datetime.fromisoformat("2027-01-30T00:00:00+05:30").timestamp())


class TestIdentity:
    configured_for_publication = True
    issuer = "https://identity.example.org"
    key = "pk_test_fixture"
    proxy_url = ""

    def verified_claims(self, authorization, origin):
        if origin == SITE and authorization in {"Bearer alice", "Bearer bob", "Bearer admin", "Bearer pending"}:
            return {"sub": "user_" + authorization[7:]}

    def verified_email(self, uid):
        return None if uid == "user_pending" else uid + "@example.org"


class AgentPilotTests(unittest.TestCase):
    def setUp(self):
        dsn = os.environ.get("CI_TEST_DSN")
        if dsn:
            self.use_local_postgres(dsn)
            self.store = Store(dsn)
        else:
            tmp = self.enterContext(tempfile.TemporaryDirectory())
            self.store = Store(os.path.join(tmp, "pilot.sqlite"), sqlite=True)
        self.app = ContributionApp(self.store, TestIdentity(), lambda env: SITE)
        self.enterContext(patch("contributions.pilot.is_admin",
                                side_effect=lambda app, env, origin, email: email == "user_admin@example.org"))
        self.clock = self.enterContext(patch.object(agent_ledger, "now", return_value=PILOT_START))
        self.ledger = agent_ledger.Ledger(self.store.dsn, sqlite=self.store.sqlite)
        self.enterContext(patch.object(agent_ledger, "runtime_ledger", return_value=self.ledger))
        self.team = "Water " + uuid4().hex[:8]
        self.team_code = "team_" + uuid4().hex[:12]

    def use_local_postgres(self, dsn):
        # The test connection never uses an application DSN or the shared public schema.
        if not re.fullmatch(r"postgresql://[a-zA-Z0-9_]+@127[.]0[.]0[.]1:[0-9]{1,5}/ci_test", dsn):
            self.fail("CI_TEST_DSN must point to a loopback ci_test database")
        import psycopg
        from psycopg import sql
        connect = psycopg.connect
        schema = "pilot_" + uuid4().hex

        def local(uri, **kwargs):
            self.assertEqual(uri, dsn)
            kwargs.update(hostaddr="127.0.0.1", sslmode="disable", options="-csearch_path=" + schema)
            return connect(uri, **kwargs)

        control = self.enterContext(local(dsn, autocommit=True))
        name = sql.Identifier(schema)
        control.execute(sql.SQL("CREATE SCHEMA {}").format(name))
        self.addCleanup(control.execute, sql.SQL("DROP SCHEMA {} CASCADE").format(name))
        self.enterContext(patch.object(psycopg, "connect", local))
        self.enterContext(patch.object(agent_ledger, "SCHEMA", schema))

    def request(self, body=None, *, user="alice", path=STATE, origin=SITE, mime="application/json",
                reject=False):
        raw = b"" if body is None else body if isinstance(body, bytes) else json.dumps(body).encode()
        route, _, query = path.partition("?")
        env = {"REQUEST_METHOD": "GET" if body is None else "POST", "PATH_INFO": route,
               "HTTP_HOST": "commonindices.com", "QUERY_STRING": query, "wsgi.input": BytesIO(raw),
               "CONTENT_TYPE": mime, "CONTENT_LENGTH": str(len(raw))}
        if origin:
            env["HTTP_ORIGIN"] = origin
        if user:
            env["HTTP_AUTHORIZATION"] = "Bearer " + user
        response = {}

        def start(status, headers):
            response.update(status=int(status.split()[0]), headers=dict(headers))

        data = b"".join(self.app(env, start))
        headers = response["headers"]
        self.assertIn("no-store", headers["Cache-Control"])
        self.assertIn("noindex", headers["X-Robots-Tag"])
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(int(headers["Content-Length"]), len(data))
        self.assertNotIn("Access-Control-Allow-Origin", headers)
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        self.assertNotIn("google-analytics.com", headers["Content-Security-Policy"])
        self.assertTrue(headers["Content-Type"].startswith("application/json"))
        result = json.loads(data)
        if reject:
            self.assertIn(response["status"], range(400, 500))
            self.assertIn("error", result)
            self.assertNotIn("key", result)
        else:
            self.assertEqual(response["status"], 200, result.get("error"))
        return result

    def enrollment(self, *, kind="external", name="Weekly price brief"):
        return {"action": "enroll", "team": self.team, "name": name, "kind": kind, "consent": True}

    def enroll(self, *, user="alice", path=STATE, **params):
        result = self.request(self.enrollment(**params), user=user, path=path)
        self.assertTrue(result["key"])
        return result["workflowId"], result["key"]

    def review(self, run_id, *, decision="approved", user="admin", reject=False):
        return self.request({"action": "review", "id": run_id, "decision": decision,
                             "teamCode": self.team_code}, user=user, reject=reject)

    def test_auth_origin_content_and_consent(self):
        enrollment = self.enrollment()
        for who in (None, "invalid", "pending"):
            with self.subTest(who=who):
                self.request(user=who, reject=True)
                self.request(enrollment, user=who, reject=True)
        for origin in ("https://other.example.org", None):
            self.request(enrollment, origin=origin, reject=True)
        self.request(enrollment, mime="text/plain", reject=True)
        for bad in (b"{", [], {"action": "unknown"}, dict(enrollment, consent=False),
                    dict(enrollment, kind="unknown")):
            self.request(bad, reject=True)
        self.assertEqual(self.request()["workflows"], [])

    def test_rewrite_and_private_state(self):
        workflow, key = self.enroll(path=REWRITE)
        direct = self.request(origin=None)
        self.assertEqual(self.request(path=REWRITE), direct)
        self.assertFalse(direct["admin"])
        self.assertNotIn("queue", direct)
        self.assertNotIn("metrics", direct)
        self.assertEqual(direct["workflows"][0]["id"], workflow)
        self.assertNotIn(key, json.dumps(direct))
        self.assertNotIn(key, json.dumps(self.request(user="admin")))
        self.assertEqual(self.request(user="bob")["workflows"], [])
        for action in ("start", "rotate", "revoke", "delete"):
            self.request({"action": action, "id": workflow}, user="bob", reject=True)
        self.request(self.enrollment(name="WEEKLY PRICE BRIEF"), reject=True)
        self.request(self.enrollment(name=key), reject=True)
        self.assertEqual(self.request(), direct)

    def workflow(self, workflow_id, user="alice"):
        return next(w for w in self.request(user=user)["workflows"] if w["id"] == workflow_id)

    def start(self, workflow_id, user="alice"):
        self.request({"action": "start", "id": workflow_id}, user=user)
        runs = self.workflow(workflow_id, user)["runs"]
        active = [run for run in runs if run["status"] == "open"]
        self.assertEqual(len(active), 1)
        return active[0]

    @staticmethod
    def match(key):
        agent_ledger.observe(key, "search_catalog", "ok", MATCH)
        agent_ledger.observe(key, "get_api_details", "ok", MATCH)

    def connected(self, workflow_id, key, user="alice"):
        run = self.start(workflow_id, user)
        self.match(key)
        runs = self.workflow(workflow_id, user)["runs"]
        result = next(r for r in runs if r["id"] == run["id"])
        self.assertEqual(result["status"], "connected")
        self.assertTrue(result["receipt"])
        return result["id"]

    def metrics(self):
        state = self.request(user="admin")
        self.assertTrue(state["admin"])
        self.assertIsInstance(state["queue"], list)
        return state["metrics"]

    def test_errors_empty_results_and_mismatches_never_issue_receipts(self):
        workflow, key = self.enroll()
        self.start(workflow)
        self.request({"action": "start", "id": workflow}, reject=True)
        agent_ledger.observe(key, "get_api_details", "ok", MATCH)
        agent_ledger.observe(key, "search_catalog", "empty", [])
        agent_ledger.observe(key, "search_catalog", "error", [])
        agent_ledger.observe(key, "search_catalog", "ok", MATCH + MATCH)
        agent_ledger.observe(key, "get_dataset_details", "ok", [("dataset", "water-001")])
        agent_ledger.observe(key, "get_api_details", "ok", [("api", "another-id")])
        agent_ledger.observe(key, "get_api_details", "error", [])
        [run] = self.workflow(workflow)["runs"]
        self.assertEqual((run["status"], run["errors"], run["empty"]), ("open", 2, 1))
        self.assertFalse(run["receipt"])
        self.request({"action": "confirm", "id": run["id"], "proof": "file01",
                      "confirmation": "note01"}, reject=True)
        agent_ledger.observe(key, "get_api_details", "ok", MATCH)
        [complete] = self.workflow(workflow)["runs"]
        self.assertTrue(complete["receipt"])
        self.match(key)
        [repeat] = self.workflow(workflow)["runs"]
        self.assertEqual(repeat["receipt"], complete["receipt"])
        self.assertEqual(self.metrics()["activated"], 0)

    def test_expiry_does_not_carry_search_results_to_a_new_run(self):
        workflow, key = self.enroll()
        first = self.start(workflow)
        self.assertEqual(datetime.fromisoformat(first["expires"]) - datetime.fromisoformat(first["started"]),
                         timedelta(minutes=30))
        agent_ledger.observe(key, "search_catalog", "ok", MATCH)
        self.clock.return_value += 1800
        agent_ledger.observe(key, "get_api_details", "ok", MATCH)
        [expired] = self.workflow(workflow)["runs"]
        self.assertEqual(expired["status"], "expired")
        self.assertFalse(expired["receipt"])
        second = self.start(workflow)
        self.assertNotEqual(second["id"], first["id"])
        agent_ledger.observe(key, "get_api_details", "ok", MATCH)
        self.assertFalse(any(r["receipt"] for r in self.workflow(workflow)["runs"]))
        self.match(key)
        runs = self.workflow(workflow)["runs"]
        self.assertEqual([r["id"] for r in runs if r["receipt"]], [second["id"]])

    def test_key_rotation_revocation_and_workflow_deletion(self):
        workflow, old = self.enroll()
        key = self.request({"action": "rotate", "id": workflow})["key"]
        self.assertNotEqual(old, key)
        self.start(workflow)
        self.match(old)
        [run] = self.workflow(workflow)["runs"]
        self.assertEqual(run["ok"], 0)
        self.match(key)
        self.assertTrue(self.workflow(workflow)["runs"][0]["receipt"])
        self.request({"action": "revoke", "id": workflow})
        revoked = self.workflow(workflow)
        self.assertTrue(revoked["revoked"])
        self.match(key)
        self.assertEqual(self.workflow(workflow), revoked)
        self.request({"action": "start", "id": workflow}, reject=True)
        self.request({"action": "delete", "id": workflow})
        self.match(key)
        self.assertEqual(self.request()["workflows"], [])
        self.assertEqual(self.request(user="admin")["queue"], [])

    def test_confirmation_requires_two_distinct_references_owner_and_independent_reviewer(self):
        workflow, key = self.enroll()
        run = self.connected(workflow, key)
        confirm = {"action": "confirm", "id": run, "proof": "source01", "confirmation": "reply01"}
        self.request(confirm, user="bob", reject=True)
        for invalid in ("", "abc", "source01", "Source01", key, "x" * 65, "https://example.org", "person@example.org"):
            self.request(dict(confirm, confirmation=invalid), reject=True)
        self.request(confirm)
        self.review(run, user="alice", reject=True)
        self.review(run, user="bob", reject=True)
        self.assertEqual(self.metrics()["activated"], 0)
        self.review(run)
        totals = self.metrics()
        self.assertEqual((totals["teams"], totals["integrations"], totals["activated"]), (1, 1, 1))
        self.assertEqual(totals["returning"], 0)
        self.assertEqual(totals["manual"], 0)
        self.review(run, reject=True)
        self.assertEqual(len(totals["weeks"]), 4)
        self.request(confirm, reject=True)
        self.assertEqual(self.metrics(), totals)
        self.assertEqual(len(self.workflow(workflow)["runs"]), 1)

    def test_failed_and_manual_attempts_are_not_verified_mcp_usage(self):
        workflow, key = self.enroll()
        self.request({"action": "failed", "id": workflow, "proof": "issue001"})
        [failed] = self.workflow(workflow)["runs"]
        self.assertEqual(failed["status"], "failed")
        self.assertFalse(failed["receipt"])
        self.review(failed["id"], reject=True)
        classify = {"action": "classify", "id": failed["id"], "teamCode": self.team_code}
        self.request(classify, user="bob", reject=True)
        self.request(classify, user="admin")
        self.assertEqual(self.metrics()["trials"], 1)
        self.assertEqual(self.metrics()["activated"], 0)
        manual = {"action": "manual", "id": workflow, "proof": "output01", "confirmation": "reply01"}
        self.request(manual)
        witnessed = next(r for r in self.workflow(workflow)["runs"] if r["status"] == "witnessed")
        self.review(witnessed["id"])
        totals = self.metrics()
        self.assertEqual(totals["manual"], 1)
        self.assertEqual(totals["activated"], 0)
        self.assertEqual(totals["returning"], 0)
        self.request(manual, reject=True)
        self.assertEqual(self.metrics(), totals)
        self.assertEqual(len(self.workflow(workflow)["runs"]), 2)
        server = self.connected(workflow, key)
        self.request({"action": "confirm", "id": server, "proof": "output02", "confirmation": "reply02"})
        self.review(server)
        updated = self.metrics()
        self.assertEqual((updated["manual"], updated["integrations"], updated["activated"]), (0, 1, 1))

    def test_review_cannot_approve_own_work_or_non_external_traffic(self):
        for owner, kind in (("admin", "external"), ("alice", "test"), ("alice", "internal"),
                            ("bob", "monitor"), ("bob", "evaluation")):
            with self.subTest(owner=owner, kind=kind):
                workflow, key = self.enroll(user=owner, kind=kind, name="Brief " + kind)
                run = self.connected(workflow, key, owner)
                self.request({"action": "confirm", "id": run, "proof": "source_" + kind,
                              "confirmation": "note_" + kind}, user=owner)
                self.review(run, reject=True)
        self.assertEqual(self.metrics()["activated"], 0)

    def test_approved_repeat_use_counts_a_single_workflow_and_team(self):
        workflow, key = self.enroll()
        first = self.connected(workflow, key)
        self.request({"action": "confirm", "id": first, "proof": "source_first", "confirmation": "note_first"})
        self.review(first)
        self.assertEqual(self.metrics()["weeks"], [0, 0, 0, 0])
        for day in (0, 7, 14, 21):
            self.clock.return_value = WEEK_ONE + day * 86400
            run = self.connected(workflow, key)
            self.request({"action": "confirm", "id": run, "proof": "source_" + str(day),
                          "confirmation": "note_" + str(day)})
            self.review(run)
        metrics = self.metrics()
        self.assertEqual((metrics["teams"], metrics["integrations"], metrics["activated"]), (1, 1, 1))
        self.assertEqual(metrics["returning"], 1)
        self.assertEqual(metrics["weeks"], [1, 1, 1, 1])
        self.assertEqual(metrics["retained"], 1)
        self.assertEqual(len(self.workflow(workflow)["runs"]), 5)
        self.request({"action": "delete", "id": workflow})
        withdrawn = self.metrics()
        self.assertEqual(withdrawn["cohort"], 1)
        self.assertEqual(withdrawn["retained"], 0)
        self.assertEqual(withdrawn["weeks"], [0, 0, 0, 0])

    def test_search_and_detail_have_to_belong_to_the_same_workflow(self):
        a, ka = self.enroll()
        b, kb = self.enroll(user="bob")
        self.start(a)
        self.start(b, "bob")
        agent_ledger.observe(ka, "search_catalog", "ok", MATCH)
        agent_ledger.observe(kb, "get_api_details", "ok", MATCH)
        for workflow, user in ((a, "alice"), (b, "bob")):
            [run] = self.workflow(workflow, user)["runs"]
            self.assertFalse(run["receipt"])
        agent_ledger.observe(ka, "get_guidance", "ok", MATCH)
        self.assertTrue(self.workflow(a)["runs"][0]["receipt"])
        self.assertFalse(self.workflow(b, "bob")["runs"][0]["receipt"])

    def test_rejected_evidence_does_not_count(self):
        workflow, key = self.enroll()
        run = self.connected(workflow, key)
        self.request({"action": "confirm", "id": run, "proof": "file001", "confirmation": "note001"})
        self.review(run, decision="rejected")
        [reviewed] = self.workflow(workflow)["runs"]
        self.assertEqual(reviewed["review"], "rejected")
        self.assertEqual(self.metrics()["activated"], 0)
        self.assertEqual(self.metrics()["teams"], 0)

    def test_reusing_evidence_across_manual_and_server_channels_cannot_double_count(self):
        workflow, key = self.enroll()
        run = self.connected(workflow, key)
        self.request({"action": "confirm", "id": run, "proof": "file_one", "confirmation": "note_one"})
        self.review(run)
        initial = self.metrics()
        for proof, confirmation in (("file_one", "note_two"), ("file_two", "note_one"),
                                    ("note_one", "file_one")):
            self.request({"action": "manual", "id": workflow, "proof": proof,
                          "confirmation": confirmation}, reject=True)
        self.assertEqual(self.metrics(), initial)
        self.assertEqual(len(self.workflow(workflow)["runs"]), 1)

    def test_only_temporary_matching_tags_and_separate_retention_windows(self):
        workflow, key = self.enroll()
        self.start(workflow)
        agent_ledger.observe(key, "search_catalog", "ok", MATCH)
        with self.ledger.transaction(initialize=False) as db:
            row = db("SELECT credential FROM pilot_workflows").fetchone()
            self.assertTrue(row["credential"])
            self.assertNotIn(key, row["credential"])
            tags = db("SELECT tags FROM pilot_runs").fetchone()["tags"]
            self.assertTrue(tags)
            self.assertNotIn("water-001", tags)
        agent_ledger.observe(key, "get_api_details", "ok", MATCH)
        [connected] = self.workflow(workflow)["runs"]
        self.assertEqual(connected["ok"], 2)
        with self.ledger.transaction(initialize=False) as db:
            self.assertFalse(db("SELECT tags FROM pilot_runs").fetchone()["tags"])
            self.assertEqual(db("SELECT COUNT(*) n FROM pilot_events").fetchone()["n"], 2)
        self.clock.return_value += 30 * 86400
        [redacted] = self.workflow(workflow)["runs"]
        self.assertEqual(redacted["ok"], 0)
        self.assertEqual(redacted["receipt"], connected["receipt"])
        with self.ledger.transaction(initialize=False) as db:
            self.assertEqual(db("SELECT COUNT(*) n FROM pilot_events").fetchone()["n"], 0)
        self.clock.return_value += 60 * 86400
        self.assertEqual(self.request()["workflows"], [])

    def test_late_first_trial_does_not_enter_the_retention_cohort(self):
        self.clock.return_value = int(datetime.fromisoformat("2027-01-19T00:00:00+05:30").timestamp())
        workflow, key = self.enroll()
        for i, stamp in enumerate((self.clock.return_value, WEEK_ONE)):
            self.clock.return_value = stamp
            run = self.connected(workflow, key)
            self.request({"action": "confirm", "id": run, "proof": f"file_{i}", "confirmation": f"note_{i}"})
            self.review(run)
        self.assertEqual(self.metrics()["weeks"], [0, 0, 0, 0])
        self.assertEqual(self.metrics()["retained"], 0)

    def test_two_approved_integrations_controlled_by_one_team_count_one_team(self):
        for owner in ("alice", "bob"):
            workflow, key = self.enroll(user=owner, name="Brief " + owner)
            run = self.connected(workflow, key, owner)
            self.request({"action": "confirm", "id": run, "proof": "file_" + owner,
                          "confirmation": "note_" + owner}, user=owner)
            self.review(run)
        metrics = self.metrics()
        self.assertEqual((metrics["teams"], metrics["integrations"], metrics["trials"]), (1, 2, 1))
        self.assertEqual((metrics["activated"], metrics["returning"]), (1, 0))

    def test_late_success_keeps_first_failed_trial_in_activation_denominator(self):
        workflow, key = self.enroll()
        self.request({"action": "failed", "id": workflow, "proof": "error_01"})
        [failed] = self.workflow(workflow)["runs"]
        self.request({"action": "classify", "id": failed["id"], "teamCode": self.team_code}, user="admin")
        self.clock.return_value += 8 * 86400
        run = self.connected(workflow, key)
        self.request({"action": "confirm", "id": run, "proof": "file_02", "confirmation": "note_02"})
        self.review(run)
        metrics = self.metrics()
        self.assertEqual((metrics["trials"], metrics["teams"], metrics["activated"]), (1, 1, 0))
        self.assertEqual((metrics["late"], metrics["unconverted"]), (1, 0))
