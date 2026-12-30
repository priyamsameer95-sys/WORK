"""Learn from deliberate, independent feedback without retaining request data."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from threading import Barrier, Event
import unittest
from unittest.mock import patch

import search_learning as learn


def page():
    return {"results":[dict(kind="dataset", id=str(i), title=f"Source {i}", provider="Office",
        score=1.2-i*.01, matchStatus="listing", reasons=[], access="Open", description="",
        source=f"https://data.example/{i}",canonicalUrl=f"https://commonindices.com/record/dataset/{i}",
        accessClass="open", evidence={}) for i in range(3)],
        "answer":{"status":"listing","citations":["https://data.example/0"]}}


class Learning(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cfg = b"x"*32, str(Path(tmp.name)/"feedback.sqlite"), True
        for edit in (patch.object(learn, "config", return_value=self.cfg), patch.object(learn,"_ready",False),
                     patch.object(learn,"_cache",OrderedDict()),patch.object(learn,"_pending",{}),
                     patch.object(learn,"_window",learn.Window(20))):
            edit.start()
            self.addCleanup(edit.stop)
        learn.initialize(self.cfg)

    def query(self, n, *, term="synthetic test phrase", browser=True, check=False):
        result = page()
        with learn.interaction(f"192.0.2.{n}",check):
            learn.prepare(result,term,"",{},browser)
        return result

    def vote(self, n, index=1, browser=True, check=False, outcome="helpful"):
        with learn.interaction(f"192.0.2.{n}",check):
            token=self.query(n,browser=browser,check=check)["results"][index]["feedback_token"]
            return learn.submit(token,outcome,channel=None if browser else "ai")

    def test_independent_human_and_mcp_ratings_change_order_and_citation(self):
        self.vote(1)
        self.vote(1,browser=False)
        self.vote(2,browser=False)
        self.assertEqual(self.query(9)["results"][0]["id"],"0")
        self.vote(3)
        for browser in (True,False):
            data=self.query(9,browser=browser)
            self.assertEqual([r["id"] for r in data["results"]],["1","0","2"])
            self.assertIn("https://data.example/1",data["answer"]["citations"])
            self.assertIn("Source 1",data["answer"]["text"])
        self.assertEqual(self.query(9,term="a different intent")["results"][0]["id"],"0")
        with learn.transaction(self.cfg) as db:
            saved=db("SELECT * FROM listing_feedback_v1").fetchall()
            self.assertEqual(len(saved),3)
            self.assertEqual({r[3] for r in saved},{"b","a"})
            self.assertNotIn("synthetic",json.dumps(saved))
            self.assertNotIn("192.0.2.",json.dumps(saved))
            db("UPDATE listing_feedback_v1 SET stamp=0")
        with patch.object(learn.time, "monotonic", return_value=time.monotonic()+31):
            self.assertEqual(self.query(9)["results"][0]["id"],"0")
        self.vote(4)
        with learn.transaction(self.cfg) as db:
            self.assertEqual(db("SELECT COUNT(*) FROM listing_feedback_v1").fetchone()[0],1)

    def test_negative_feedback_and_disagreement(self):
        for i in range(1,4):
            self.vote(i,index=0,outcome="irrelevant")
        self.assertEqual(self.query(9)["results"][0]["id"],"1")
        with learn.transaction(self.cfg) as db:
            db("UPDATE listing_feedback_v1 SET outcome=1")
            db("UPDATE listing_feedback_v1 SET outcome=-1 WHERE voter=(SELECT MIN(voter) FROM listing_feedback_v1)")
            db("UPDATE listing_feedback_v1 SET outcome=-1 WHERE voter=(SELECT MAX(voter) FROM listing_feedback_v1)")
            # One conflicting vote below the minimum support after expiry.
            db("UPDATE listing_feedback_v1 SET stamp=0 WHERE outcome=1")
        with patch.object(learn.time, "monotonic", return_value=time.monotonic()+31):
            self.assertEqual(self.query(9)["results"][0]["id"],"0")

    def test_ranking_does_not_override_exact_evidence_type_or_filter(self):
        for change in (dict(kind="api"),dict(reasons=["Exact title"]),dict(score=3.0),
                       dict(unconfirmed=["country"]),dict(reasons=["Reviewed task"])):
            data=page()
            data["results"][0].update(change)
            learn.apply_order(data,{("dataset","1"):0.065})
            self.assertEqual(data["results"][0]["id"],"0")

    def test_check_is_rolled_back_and_invalid_feedback_is_rejected(self):
        self.assertTrue(self.vote(1,check=True)["test_only"])
        self.assertTrue(self.vote(2,check=True,browser=False)["test_only"])
        with learn.interaction("192.0.2.1"):
            token=self.query(1)["results"][0]["feedback_token"]
            for bad in ("",token+"0",token.replace("v1.b","v1.a")):
                with self.assertRaises(ValueError):
                    learn.submit(bad,"helpful")
            with self.assertRaises(ValueError):
                learn.submit(token,"helpful",channel="ai")
            with patch.object(time,"time",return_value=time.time()+1900):
                with self.assertRaises(ValueError):
                    learn.submit(token,"helpful")
        with learn.transaction(self.cfg) as db:
            self.assertEqual(db("SELECT COUNT(*) FROM listing_feedback_v1").fetchone()[0],0)

    def test_scope_diagnostic_only_on_check_requests(self):
        import catalog_atlas
        field = "feedback_scope_loaded"
        self.assertNotIn(field, self.query(1))
        data = self.query(1, check=True)
        self.assertIs(data[field], True)
        data.update(ranker="test", notes=[])
        data["answer"]["text"] = "Test"
        self.assertNotIn(field, catalog_atlas._guidance(data))
        with learn.interaction("192.0.2.1", check=True):
            self.assertIs(catalog_atlas._guidance(data)[field], True)
        with patch.object(learn, "_read_scope", return_value=None):
            unavailable = self.query(1, term="unavailable", check=True)
            self.assertIs(unavailable[field], False)
            self.assertIn("feedback_token", unavailable["results"][0])

    def test_check_fails_and_rolls_back_if_scoped_query_fails(self):
        token = self.query(1, check=True)["results"][0]["feedback_token"]
        with learn.interaction("192.0.2.1", check=True), patch.object(learn, "_WEIGHTS", "SELECT missing"), \
                self.assertLogs("search_learning"), self.assertRaises(RuntimeError):
            learn.submit(token, "helpful")
        with learn.transaction(self.cfg) as db:
            self.assertEqual(db("SELECT COUNT(*) FROM listing_feedback_v1").fetchone()[0], 0)

    def test_source_cap_no_votes_from_views(self):
        for _ in range(22):
            self.query(1)
        with learn.transaction(self.cfg) as db:
            self.assertEqual(db("SELECT COUNT(*) FROM listing_feedback_v1").fetchone()[0],0)
        for _ in range(20):
            self.vote(1)
        with self.assertRaises(OverflowError):
            self.vote(1)
        self.assertEqual(self.query(9)["results"][0]["id"],"0")

    def test_cold_and_warm_workers_read_persisted_ratings(self):
        # Worker A holds an empty scope. Worker B writes to the same database.
        self.assertEqual(self.query(7)["results"][0]["id"], "0")
        with patch.object(learn, "_cache", OrderedDict()):
            for i in (1, 2, 3):
                self.vote(i)
            self.assertEqual(self.query(7)["results"][0]["id"], "1")
        # A brand new worker gets the learned order on its first search.
        with patch.object(learn, "_cache", OrderedDict()), patch.object(learn, "_ready", False):
            self.assertEqual(self.query(7)["results"][0]["id"], "1")
        self.assertEqual(self.query(7)["results"][0]["id"], "0")
        with patch.object(learn.time, "monotonic", return_value=time.monotonic()+31):
            self.assertEqual(self.query(7)["results"][0]["id"], "1")

    def test_failure_returns_base_order_and_tokens_then_retries(self):
        for i in (1, 2, 3):
            self.vote(i)
        with patch.object(learn, "_read_scope", side_effect=TimeoutError("sensitive details")) as read, \
                self.assertLogs("search_learning") as logs:
            for _ in range(2):
                result = self.query(8)
                self.assertEqual(result["results"][0]["id"], "0")
                self.assertIn("feedback_token", result["results"][0])
            self.assertEqual(read.call_count, 1)
        self.assertNotIn("sensitive details", str(logs.output))
        with patch.object(learn.time, "monotonic", return_value=time.monotonic()+4):
            self.assertEqual(self.query(8)["results"][0]["id"], "1")

    def test_concurrent_same_scope_read_is_shared(self):
        for i in (1, 2, 3):
            self.vote(i)
        gate = Barrier(6)
        def search(i):
            gate.wait(timeout=3)
            return self.query(i)["results"][0]["id"]
        with patch.object(learn, "_read_scope", wraps=learn._read_scope) as read, \
                ThreadPoolExecutor(max_workers=6) as pool:
            self.assertEqual(list(pool.map(search, range(1,7))), ["1"]*6)
            self.assertEqual(read.call_count, 1)
        self.assertFalse(learn._pending)

    def test_write_during_read_cannot_recache_an_old_order(self):
        self.vote(1)
        self.vote(2)
        token = self.query(3)["results"][1]["feedback_token"]
        learn._cache.clear()
        started, done = Event(), Event()
        def slow_read(*args):
            started.set()
            done.wait(timeout=3)
            return {}
        with patch.object(learn, "_read_scope", side_effect=slow_read), ThreadPoolExecutor(1) as pool:
            earlier = pool.submit(self.query, 9)
            self.assertTrue(started.wait(timeout=3))
            with learn.interaction("192.0.2.3"):
                self.assertTrue(learn.submit(token, "helpful")["accepted"])
            done.set()
            earlier.result(timeout=3)
        self.assertEqual(self.query(9)["results"][0]["id"], "1")

    def test_scope_cache_is_bounded_and_contains_no_raw_terms(self):
        with patch.object(learn, "MAX_SCOPES", 2), patch.object(learn, "_read_scope", wraps=learn._read_scope) as read:
            for term in ("private-a", "private-b", "private-a", "private-c", "private-b"):
                self.query(5, term=term)
            self.assertEqual(read.call_count, 4)
            self.assertEqual(len(learn._cache), 2)
            self.assertNotIn("private", repr(learn._cache))


if __name__=="__main__":
    unittest.main()
