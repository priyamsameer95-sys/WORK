"""Bounded, query-specific learning from optional feedback on returned records.

No search text or raw network address is saved. Build jobs, offline sessions
and the verification ledger have no access to this state.
"""
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import hmac
import ipaddress
import json
import logging
import os
import re
import sqlite3
import threading
import time

from catalog_limits import Window

DAY = 86400
TTL = 30 * DAY
request = ContextVar("feedback_request", default=None)
_window = Window(limit=20, seconds=60)
_log = logging.getLogger(__name__)
_token = re.compile(r"v1\.([ba])([01])\.([0-9]{9,11})\.([0-9a-f]{32})\.([0-9a-f]{24})\.([0-9a-f]{24})\.([0-9a-f]{40})")
_schema_lock = threading.Lock()
_refresh_lock = threading.Lock()
_ready = False
_state = (0., {})
_next = 0.


def config():
    secret = os.getenv("CI_FEEDBACK_SECRET", "")
    mode = os.getenv("VERCEL_ENV")
    if len(secret) < 32 or os.getenv("CI_FEEDBACK_DISABLED") == "1":
        return None
    if mode == "production":
        db = os.getenv("CI_CONTRIBUTOR_DATABASE_URL") or os.getenv("DATABASE_URL")
        return (secret.encode(), db, False) if db else None
    if mode == "preview":
        return (secret.encode(), "/tmp/ci-preview-feedback.sqlite", True)
    return None


def _tag(key, *parts, size=24):
    body = json.dumps(parts, separators=(",",":"), ensure_ascii=False, sort_keys=True)
    return hmac.digest(key, body.encode(), "sha256").hex()[:size]


@contextmanager
def interaction(address, check=False):
    try:
        ip = ipaddress.ip_address(address)
        # Keep IPv6 address rotation within a subnet from multiplying votes.
        actor = str(ip) if ip.version == 4 else str(ipaddress.ip_network((ip, 64), strict=False))
    except (ValueError, TypeError):
        actor = None
    handle = request.set((actor, bool(check)) if actor else None)
    try:
        yield
    finally:
        request.reset(handle)


@contextmanager
def transaction(cfg, initialize=False, rollback=False):
    _, dsn, lite = cfg
    if lite:
        conn = sqlite3.connect(dsn, timeout=2)
        conn.execute("BEGIN IMMEDIATE" if initialize or rollback else "BEGIN")
    else:
        import psycopg
        conn = psycopg.connect(dsn, connect_timeout=3, sslmode="require", prepare_threshold=None)
    try:
        def db(sql, params=()):
            return conn.execute(sql if lite else sql.replace("?", "%s"), params)
        if not lite:
            db("SET LOCAL statement_timeout = '1500ms'")
            db("SET LOCAL lock_timeout = '750ms'")
            if initialize:
                db("SELECT pg_advisory_xact_lock(1180431983)")
                db("CREATE SCHEMA IF NOT EXISTS ci_search_learning")
            db("SET LOCAL search_path = ci_search_learning,pg_catalog")
        if initialize:
            db("""CREATE TABLE IF NOT EXISTS listing_feedback_v1 (
                scope TEXT NOT NULL, listing TEXT NOT NULL, voter TEXT NOT NULL,
                channel TEXT NOT NULL, outcome INTEGER NOT NULL CHECK(outcome IN (-1,1)),
                stamp BIGINT NOT NULL, PRIMARY KEY(scope,listing,voter))""")
            db("CREATE INDEX IF NOT EXISTS feedback_expiry_v1 ON listing_feedback_v1(stamp)")
        yield db
        if rollback:
            conn.rollback()
        else:
            conn.commit()
    finally:
        conn.close()


def initialize(cfg):
    global _ready
    with _schema_lock:
        if not _ready:
            with transaction(cfg, initialize=True):
                pass
            _ready = True


def aggregate(rows):
    """Three independent networks, majority >= 2/3, a prior, and age decay."""
    result = {}
    for scope, listing, n, total, net, mass in rows:
        if n < 3 or abs(total) * 3 < n or total * net <= 0:
            continue
        adjustment = 0.065 * float(net) / (4.0 + float(mass))
        if abs(adjustment) >= 0.008:
            result.setdefault(scope, {})[listing] = adjustment
    return result


def refresh(cfg):
    global _state, _next
    try:
        initialize(cfg)
        now = int(time.time())
        with transaction(cfg) as db:
            db("DELETE FROM listing_feedback_v1 WHERE stamp<=?", (now-TTL,))
            rows = db("""SELECT scope,listing,COUNT(*),SUM(outcome),
                         SUM(outcome*weight),SUM(weight)
                    FROM (SELECT scope,listing,outcome,
                           (CASE WHEN channel='b' THEN 1.0 ELSE 0.65 END) *
                           (CASE WHEN stamp>? THEN 1.0 WHEN stamp>? THEN 0.65 ELSE 0.35 END) AS weight
                          FROM listing_feedback_v1 WHERE stamp>?) AS votes
                    GROUP BY scope,listing HAVING COUNT(*)>=3
                    ORDER BY COUNT(*) DESC, scope, listing LIMIT 10000""",
                      (now-7*DAY, now-14*DAY, now-TTL)).fetchall()
        _state = (time.monotonic(), aggregate(rows))
        _next = time.monotonic()+30
    except Exception as exc:
        _log.warning("Feedback refresh unavailable (%s)", type(exc).__name__)
        _next = time.monotonic()+45
    finally:
        _refresh_lock.release()


def refresh_if_due(cfg, force=False):
    if (force or time.monotonic() >= _next) and _refresh_lock.acquire(blocking=False):
        try:
            # Reading the catalog never waits for a database connection. A
            # feedback write commits synchronously even when workers are frozen.
            threading.Thread(target=refresh, args=(cfg,), daemon=True).start()
        except RuntimeError:
            _refresh_lock.release()


def listing_tag(key, hit):
    return _tag(key, "listing", hit["kind"], hit["id"])


def apply_order(result, adjustments):
    """Only swap close neighbors with the same eligibility. Pin exact matches."""
    hits = result["results"]
    if not adjustments or len(hits)<2 or result.get("diagnostics", {}).get("exact"):
        return
    first = hits[0]
    def pinned(row):
        return (row.get("matchStatus") != "listing" or row.get("unconfirmed") or
                any(reason.startswith("Exact ") or reason=="Reviewed task" for reason in row.get("reasons",())))
    def score(row):
        return row["score"] + adjustments.get((row["kind"],row["id"]), 0.0)
    i=0
    while i+1<len(hits):
        a,b=hits[i:i+2]
        if (not pinned(a) and not pinned(b) and a["kind"]==b["kind"]
                and abs(a["score"]-b["score"])<=0.065 and score(b)>score(a)):
            hits[i:i+2]=[b,a]
            i+=1
        i+=1
    if first is not hits[0]:
        from atlas_engine.retrieval import build_answer
        top = hits[0]
        answer = build_answer(hits)
        if top.get("scopeNote"):
            answer["text"] += " "+top["scopeNote"]
        ev = top.get("evidence",{})
        if ev.get("coverage_start"):
            answer["text"] += " Coverage "+ev["coverage_start"]+" to "+ev["coverage_end"]+"."
        result["answer"] = answer


def prepare(result, q, kind, filters, browser=False):
    """Issue scoped receipts only for an actual hosted search, never in a build."""
    ctx = request.get()
    cfg = config() if ctx else None
    if not cfg or not result["results"]:
        return
    key = cfg[0]
    address, check = ctx
    scope = _tag(key,"scope"," ".join(q.split()),kind or "all",filters,size=32)
    voter = _tag(key,"voter",scope,address)
    refresh_if_due(cfg)
    stamp, weights = _state
    changes = weights.get(scope,{}) if time.monotonic()-stamp < 300 else {}
    # All eligible results have already passed the same filters and evidence checks.
    if changes:
        apply_order(result, {(h["kind"],h["id"]): changes.get(listing_tag(key,h),0)
                             for h in result["results"]})
    issued = int(time.time())//300*300
    prefix = f"v1.{'b' if browser else 'a'}{int(check)}.{issued}.{scope}"
    for hit in result["results"]:
        listing = listing_tag(key,hit)
        body = f"{prefix}.{listing}.{voter}"
        hit["feedback_token"] = body+"."+_tag(key,"receipt",body,size=40)


def submit(token, outcome, channel=None):
    cfg = config()
    ctx = request.get()
    if not cfg:
        raise RuntimeError("Feedback unavailable")
    if not ctx or not isinstance(token,str) or outcome not in ("helpful","irrelevant"):
        raise ValueError("Invalid feedback")
    match = _token.fullmatch(token)
    if not match:
        raise ValueError("Invalid receipt")
    source, check, issued, scope, listing, voter, signature = match.groups()
    key = cfg[0]
    now = int(time.time())
    if (not hmac.compare_digest(signature, _tag(key,"receipt",token.rsplit(".",1)[0],size=40))
            or not 0 <= now-int(issued) <= 1800 or channel=="ai" and source!="a"):
        raise ValueError("Invalid receipt")
    if _window.retry_after(ctx[0].split("/")[0]):
        raise OverflowError("Rate limit")
    try:
        initialize(cfg)
        with transaction(cfg, rollback=check=="1") as db:
            # One contribution per network, listing and query across channels.
            # Retries and additional searches do not add more weight.
            db("""INSERT INTO listing_feedback_v1(scope,listing,voter,channel,outcome,stamp)
                  VALUES(?,?,?,?,?,?) ON CONFLICT(scope,listing,voter) DO NOTHING""",
               (scope,listing,voter,source,1 if outcome=="helpful" else -1,now))
            if check=="1":
                if not db("SELECT 1 FROM listing_feedback_v1 WHERE scope=? AND listing=? AND voter=?",
                          (scope,listing,voter)).fetchone():
                    raise RuntimeError("Feedback transaction failed")
        if check!="1":
            refresh_if_due(cfg, force=True)
        return {"accepted":True, **({"test_only":True} if check=="1" else {})}
    except Exception as exc:
        _log.warning("Feedback write unavailable (%s)",type(exc).__name__)
        raise RuntimeError("Feedback unavailable") from None


def feedback_http(env, params):
    from catalog_http import send_json
    def fail(status, why):
        return send_json(status, {"error":why})
    if params:
        return fail(400,"Pass the receipt only in a JSON body.")
    if env.get("CONTENT_TYPE","").split(";")[0].strip().lower()!="application/json":
        return fail(415,"Use application/json.")
    allowed = {"https://commonindices.com","https://www.commonindices.com"}
    if os.getenv("VERCEL_ENV")=="preview" and os.getenv("VERCEL_URL"):
        allowed.add("https://"+os.environ["VERCEL_URL"])
    if env.get("HTTP_ORIGIN") and env["HTTP_ORIGIN"] not in allowed:
        return fail(403,"Send feedback from the catalog or a backend.")
    try:
        size = int(env.get("CONTENT_LENGTH") or "0")
        if not 1 <= size <= 2048:
            raise ValueError
        event = json.loads(env["wsgi.input"].read(size))
        if not isinstance(event,dict) or set(event)!={"token","outcome"}:
            raise ValueError
        return send_json(200, submit(**event))
    except (ValueError, TypeError, RecursionError):
        return fail(400,"Invalid or expired feedback.")
    except OverflowError:
        return fail(429,"Too many requests.")
    except RuntimeError:
        return fail(503,"Feedback unavailable.")
