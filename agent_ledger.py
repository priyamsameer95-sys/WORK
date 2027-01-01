"""Private, opt-in agent verification. No dependency on contributor sessions."""
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
import hmac
import json
import os
import re
import secrets
import sqlite3
import time

SCHEMA = "ci_agent_pilot"
DAY = 86400
WINDOW = 1800
KEY = re.compile(r"ci1_[A-Za-z0-9_-]{43}")
DDL = (
    """CREATE TABLE IF NOT EXISTS pilot_workflows (
         id TEXT PRIMARY KEY, actor TEXT NOT NULL, team TEXT NOT NULL, name TEXT NOT NULL,
         kind TEXT NOT NULL, consent BIGINT NOT NULL, credential TEXT UNIQUE,
         team_code TEXT NOT NULL DEFAULT '', UNIQUE(actor,name))""",
    """CREATE TABLE IF NOT EXISTS pilot_runs (
         id TEXT PRIMARY KEY, workflow TEXT NOT NULL REFERENCES pilot_workflows(id) ON DELETE CASCADE,
         started BIGINT NOT NULL, expires BIGINT NOT NULL, status TEXT NOT NULL, channel TEXT NOT NULL,
         ok INTEGER NOT NULL DEFAULT 0, empty INTEGER NOT NULL DEFAULT 0, errors INTEGER NOT NULL DEFAULT 0,
         tags TEXT NOT NULL DEFAULT '', receipt TEXT UNIQUE, matched BIGINT,
         proof TEXT NOT NULL DEFAULT '', confirmation TEXT NOT NULL DEFAULT '',
         review TEXT NOT NULL DEFAULT '', reviewed BIGINT)""",
    """CREATE UNIQUE INDEX IF NOT EXISTS one_active ON pilot_runs(workflow) WHERE status='open'""",
    """CREATE INDEX IF NOT EXISTS pilot_history ON pilot_runs(workflow,started)""",
    """CREATE TABLE IF NOT EXISTS pilot_refs (
         code TEXT PRIMARY KEY, run TEXT NOT NULL REFERENCES pilot_runs(id) ON DELETE CASCADE)""",
    """CREATE TABLE IF NOT EXISTS pilot_reviews (
         run TEXT NOT NULL REFERENCES pilot_runs(id) ON DELETE CASCADE, reviewer TEXT NOT NULL,
         decision TEXT NOT NULL, recorded BIGINT NOT NULL, team_code TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS pilot_events (
         run TEXT NOT NULL REFERENCES pilot_runs(id) ON DELETE CASCADE, recorded BIGINT NOT NULL,
         tool TEXT NOT NULL, outcome TEXT NOT NULL, results INTEGER NOT NULL, matched INTEGER NOT NULL)""",
    """CREATE INDEX IF NOT EXISTS pilot_event_age ON pilot_events(recorded)""",
    """CREATE TABLE IF NOT EXISTS pilot_cohort (
         slot INTEGER PRIMARY KEY, team_code TEXT UNIQUE)""",
)


def now():
    return int(time.time())


def new_id():
    return secrets.token_urlsafe(16)


def fingerprint(value):
    return sha256(value.encode()).hexdigest()


@dataclass
class Ledger:
    dsn: str
    sqlite: bool = False

    @contextmanager
    def transaction(self, *, initialize=True):
        if self.sqlite:
            conn = sqlite3.connect(self.dsn, timeout=3)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("BEGIN IMMEDIATE")
        else:
            import psycopg
            from psycopg.rows import dict_row
            conn = psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=3,
                                   sslmode="require", prepare_threshold=None)
        try:
            with conn:
                def db(statement, params=()):
                    return conn.execute(statement if self.sqlite else statement.replace("?", "%s"), params)
                if not self.sqlite:
                    from psycopg import sql
                    conn.execute("SET LOCAL statement_timeout = '3s'")
                    conn.execute("SET LOCAL lock_timeout = '1500ms'")
                    if initialize:
                        # Serialize setup and administrative edits across cold starts.
                        conn.execute("SELECT pg_advisory_xact_lock(1180431967)")
                        conn.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(SCHEMA)))
                    conn.execute(sql.SQL("SET LOCAL search_path = {},pg_catalog").format(sql.Identifier(SCHEMA)))
                if initialize:
                    for statement in DDL:
                        db(statement)
                    purge(db, now())
                yield db
        finally:
            conn.close()


def purge(db, stamp):
    db("UPDATE pilot_runs SET status='expired',tags='' WHERE status='open' AND expires<=?", (stamp,))
    db("DELETE FROM pilot_events WHERE recorded<=?", (stamp - 30 * DAY,))
    db("""UPDATE pilot_runs SET ok=0,empty=0,errors=0 WHERE started<=?
          AND (ok<>0 OR empty<>0 OR errors<>0)""", (stamp - 30 * DAY,))
    db("DELETE FROM pilot_runs WHERE started<=?", (stamp - 90 * DAY,))
    db("""DELETE FROM pilot_workflows WHERE consent<=? AND NOT EXISTS
          (SELECT 1 FROM pilot_runs WHERE workflow=pilot_workflows.id)""", (stamp - 90 * DAY,))
    release_slots(db)


def release_slots(db):
    # Keep empty slots after withdrawal. A later team cannot take the place.
    db("""UPDATE pilot_cohort SET team_code=NULL WHERE slot>0 AND team_code IS NOT NULL
          AND NOT EXISTS (SELECT 1 FROM pilot_workflows WHERE team_code=pilot_cohort.team_code)""")


def runtime_ledger():
    url = os.getenv("CI_CONTRIBUTOR_DATABASE_URL") or os.getenv("DATABASE_URL")
    if os.getenv("VERCEL_ENV") == "production" and url:
        return Ledger(url)
    return None


def observe(key, tool, outcome, records):
    """Called only after a real tool response. One locked run can issue one receipt."""
    if not KEY.fullmatch(key) or tool not in (
            "search_catalog", "get_guidance", "get_api_details", "get_dataset_details", "get_record_details"):
        return
    ledger = runtime_ledger()
    if not ledger:
        return
    with ledger.transaction(initialize=False) as db:
        lock = "" if ledger.sqlite else " FOR UPDATE OF w,r"
        row = db("""SELECT r.* FROM pilot_workflows w JOIN pilot_runs r ON w.id=r.workflow
                    WHERE w.credential=? AND r.status='open'""" + lock, (fingerprint(key),)).fetchone()
        if not row:
            return
        stamp = now()
        if not row["started"] <= stamp < row["expires"]:
            db("UPDATE pilot_runs SET status='expired',tags='' WHERE id=?", (row["id"],))
            return
        good = outcome == "ok" and bool(records)
        outcome = "ok" if good else ("empty" if outcome == "empty" else "error")
        tags = set(row["tags"].split())
        matched = False
        if good:
            # The key and run bind even identical record IDs to one attempt.
            found = {hmac.digest(key.encode(), json.dumps([row["id"], kind, rid]).encode(),
                                 "sha256").hex() for kind, rid in records if kind in ("api","dataset") and rid}
            if tool == "search_catalog":
                # Bound temporary state even when a client repeats searches.
                tags = found | set(sorted(tags - found)[:max(0, 512-len(found))])
            else:
                matched = bool(tags & found)
        db("""INSERT INTO pilot_events(run,recorded,tool,outcome,results,matched)
              VALUES(?,?,?,?,?,?)""", (row["id"], stamp, tool, outcome, len(records), int(matched)))
        db("""UPDATE pilot_runs SET ok=ok+?,empty=empty+?,errors=errors+?,
              tags=?,status=?,receipt=?,matched=? WHERE id=? AND status='open'""",
           (int(good), int(outcome=="empty"), int(outcome=="error"),
            "" if matched else " ".join(sorted(tags)), "connected" if matched else "open",
            new_id() if matched else None, stamp if matched else None, row["id"]))
