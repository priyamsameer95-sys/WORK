"""Learn from deliberate, independent feedback without retaining request data."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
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
                     patch.object(learn,"_state",(0.,{})),patch.object(learn,"_next",0.),
                     patch.object(learn,"_window",learn.Window(20)),patch.object(learn,"refresh_if_due")):
            edit.start()
            self.addCleanup(edit.stop)
        learn.initialize(self.cfg)

    def reload(self):
        self.assertTrue(learn._refresh_lock.acquire(blocking=False))
        learn.refresh(self.cfg)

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
        self.reload()
        self.assertEqual(self.query(9)["results"][0]["id"],"0")
        self.vote(3)
        self.reload()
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
        self.reload()
        self.assertEqual(self.query(9)["results"][0]["id"],"0")
        with learn.transaction(self.cfg) as db:
            self.assertFalse(db("SELECT 1 FROM listing_feedback_v1").fetchall())

    def test_negative_feedback_and_disagreement(self):
        for i in range(1,4):
            self.vote(i,index=0,outcome="irrelevant")
        self.reload()
        self.assertEqual(self.query(9)["results"][0]["id"],"1")
        with learn.transaction(self.cfg) as db:
            db("UPDATE listing_feedback_v1 SET outcome=1")
            db("UPDATE listing_feedback_v1 SET outcome=-1 WHERE voter=(SELECT MIN(voter) FROM listing_feedback_v1)")
            db("UPDATE listing_feedback_v1 SET outcome=-1 WHERE voter=(SELECT MAX(voter) FROM listing_feedback_v1)")
            # One conflicting vote below the minimum support after expiry.
            db("UPDATE listing_feedback_v1 SET stamp=0 WHERE outcome=1")
        self.reload()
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

    def test_source_cap_no_votes_from_views(self):
        for _ in range(22):
            self.query(1)
        with learn.transaction(self.cfg) as db:
            self.assertEqual(db("SELECT COUNT(*) FROM listing_feedback_v1").fetchone()[0],0)
        for _ in range(20):
            self.vote(1)
        with self.assertRaises(OverflowError):
            self.vote(1)
        self.reload()
        self.assertEqual(self.query(9)["results"][0]["id"],"0")


if __name__=="__main__":
    unittest.main()
