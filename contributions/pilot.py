"""Private operator register and human review. No account data crosses into MCP."""
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from html import escape
import json
import os
import re
import secrets
from string import Template

import agent_ledger as ledger
from .publication import sensitive
from .web import error, response, template

IST = timezone(timedelta(hours=5, minutes=30))
FIRST_WEEK = date(2027, 1, 30)
LAST_TRIAL = date(2027, 1, 18)
FREEZE = date(2027, 1, 26)
ROOT = "/agents/verify"
ROUTES = {"pilot": ROOT, "pilot-js": ROOT+"/client.js", "pilot-css": ROOT+"/style.css",
          "pilot-state": ROOT+"/state"}


class Invalid(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def require(ok, message, status=400):
    if not ok:
        raise Invalid(message, status)


def is_admin(app, environ, origin, email):
    from .cases.admin import GoogleAdmin, Problem
    address = os.getenv("CI_ADMIN_EMAIL", "").strip().lower()
    secret = os.getenv("CLERK_SECRET_KEY")
    if not address or not secret or email.strip().lower() != address:
        return False
    try:
        admin = GoogleAdmin(app.auth, secret, address)
        principal = admin.authenticate(environ["HTTP_AUTHORIZATION"], origin)
        with app.store.transaction("common-indices:pilot-owner") as db:
            db("INSERT INTO ci_admin_owner VALUES (1,?) ON CONFLICT(singleton) DO NOTHING",
               (principal.subject,))
            return db("SELECT subject FROM ci_admin_owner WHERE singleton=1").fetchone()["subject"] == principal.subject
    except (Problem, ValueError):
        return False


def landing(app):
    session = scripts = ""
    auth = app.auth
    if auth and auth.configured_for_publication and app.store:
        key, issuer, proxy = (escape(x, quote=True) for x in (auth.key, auth.issuer, auth.proxy_url))
        session = f' data-issuer="{issuer}" data-key="{key}" data-proxy="{proxy}"'
        src = (proxy or issuer) + "/npm/@clerk/"
        attr = f' data-clerk-proxy-url="{proxy}"' if proxy else ""
        scripts = (f'<script defer crossorigin="anonymous" src="{src}ui@1/dist/ui.browser.js"></script>'
                   f'<script defer crossorigin="anonymous" data-clerk-publishable-key="{key}"{attr}'
                   f' src="{src}clerk-js@6/dist/clerk.browser.js"></script>')
    return response(Template(template("pilot.html")).substitute(session=session, auth_assets=scripts))


def label(value):
    require(isinstance(value, str) and 2 <= len(value.strip()) <= 72 and value.isprintable()
            and not sensitive(value) and not re.search(r"(?:ci1_|@|://|www[.])", value, re.I),
            "Use a short, non-sensitive team or workflow label, without links or credentials.")
    return " ".join(value.split())


def code(value):
    require(isinstance(value, str) and re.fullmatch("[A-Za-z0-9_-]{4,64}", value)
            and "ci1_" not in value.lower() and not sensitive(value),
            "Use a private reference code of 4–64 letters, numbers, underscores or dashes.")
    return value


def evidence(db, run, data, failed=False):
    proof = code(data.get("proof"))
    confirmation = "" if failed else code(data.get("confirmation"))
    require(proof.lower() != confirmation.lower(), "Give separate output and confirmation references.")
    for item in (proof, confirmation):
        if item:
            used = db("INSERT INTO pilot_refs(code,run) VALUES(?,?) ON CONFLICT(code) DO NOTHING",
                      (item.lower(), run))
            require(used.rowcount == 1, "Use new evidence codes for each attempt.", 409)
    db("UPDATE pilot_runs SET proof=?,confirmation=?,review=? WHERE id=?",
       (proof, confirmation, "" if failed else "pending", run))


def review(db, data, actor, admin, stamp):
    require(admin, "Reviewer access is required.", 403)
    run = db("""SELECT r.*,w.team_code,w.kind,w.actor FROM pilot_runs r
                JOIN pilot_workflows w ON r.workflow=w.id WHERE r.id=?""", (data["id"],)).fetchone()
    require(run, "Unknown run.", 404)
    require(run["actor"] != actor and run["kind"] == "external", "This run is ineligible.", 403)
    shared = code(data.get("teamCode")).lower()
    require(not run["team_code"] or shared == run["team_code"],
            "Use the existing team code for this workflow.", 409)
    if data["action"] == "classify":
        decision = "trial"
        require(not run["team_code"], "This workflow already belongs to a team.", 409)
    else:
        decision = data.get("decision")
        require(decision in ("approved", "rejected") and run["proof"] and run["confirmation"]
                and ((run["status"] == "connected" and run["receipt"]) or run["status"] == "witnessed"),
                "An output and operator confirmation are required.")
        require(run["review"] != decision, "This decision is already recorded.", 409)
        db("UPDATE pilot_runs SET review=?,reviewed=? WHERE id=?", (decision, stamp, run["id"]))
    if decision != "rejected":
        db("UPDATE pilot_workflows SET team_code=? WHERE id=?", (shared, run["workflow"]))
    db("INSERT INTO pilot_reviews(run,reviewer,decision,recorded,team_code) VALUES(?,?,?,?,?)",
       (run["id"], actor, decision, stamp, shared))


def change(db, actor, admin, data, stamp):
    action = data.get("action")
    key = None
    if action == "enroll":
        require(data.get("consent") is True, "Confirm control and consent first.")
        team, name, kind = label(data.get("team")), label(data.get("name")), data.get("kind")
        require(kind in ("external", "test", "internal", "monitor", "evaluation"), "Select a workflow type.")
        existing = db("SELECT name FROM pilot_workflows WHERE actor=?", (actor,)).fetchall()
        require(len(existing) < 50, "Workflow limit reached.", 429)
        require(all(x["name"].casefold() != name.casefold() for x in existing),
                "That workflow is already registered.", 409)
        wid, key = ledger.new_id(), "ci1_" + secrets.token_urlsafe(32)
        db("""INSERT INTO pilot_workflows(id,actor,team,name,kind,consent,credential)
              VALUES(?,?,?,?,?,?,?)""", (wid, actor, team, name, kind, stamp, ledger.fingerprint(key)))
        return {"workflowId": wid, "key": key}
    identity = data.get("id")
    require(isinstance(identity, str) and len(identity) <= 64, "Select a run or workflow.")
    if action in ("review", "classify"):
        review(db, data, actor, admin, stamp)
        return {}
    if action == "confirm":
        run = db("""SELECT r.* FROM pilot_runs r JOIN pilot_workflows w ON r.workflow=w.id
                    WHERE r.id=? AND w.actor=?""", (identity, actor)).fetchone()
        require(run and run["status"] == "connected" and run["receipt"] and not run["proof"],
                "Choose a connected run with no existing confirmation.", 409)
        evidence(db, identity, data)
        return {}
    item = db("SELECT * FROM pilot_workflows WHERE id=? AND actor=?", (identity, actor)).fetchone()
    require(item, "Unknown workflow.", 404)
    if action == "delete":
        db("DELETE FROM pilot_workflows WHERE id=?", (identity,))
        ledger.release_slots(db)
    elif action in ("rotate", "revoke"):
        if action == "rotate":
            key = "ci1_" + secrets.token_urlsafe(32)
        db("UPDATE pilot_workflows SET credential=? WHERE id=?",
           (ledger.fingerprint(key) if key else None, identity))
        db("UPDATE pilot_runs SET status='expired',tags='' WHERE workflow=? AND status='open'", (identity,))
    elif action in ("start", "manual", "failed"):
        count = db("SELECT COUNT(*) AS n FROM pilot_runs WHERE workflow=? AND started>?",
                   (identity, stamp-ledger.DAY)).fetchone()["n"]
        require(count < 48, "Daily pilot limit reached. Anonymous MCP is still available.", 429)
        if action == "start":
            require(item["credential"], "Rotate the revoked key first.", 409)
            require(not db("SELECT id FROM pilot_runs WHERE workflow=? AND status='open'", (identity,)).fetchone(),
                    "Finish the active run first.", 409)
        run = ledger.new_id()
        status = {"start":"open", "manual":"witnessed", "failed":"failed"}[action]
        db("""INSERT INTO pilot_runs(id,workflow,started,expires,status,channel) VALUES(?,?,?,?,?,?)""",
           (run, identity, stamp, stamp+ledger.WINDOW if action=="start" else stamp,
            status, "server" if action=="start" else "manual"))
        if action != "start":
            evidence(db, run, data, failed=action=="failed")
    else:
        raise Invalid("Unknown action.")
    return {"key":key, "workflowId":identity} if key else {}


def local_day(stamp):
    return datetime.fromtimestamp(stamp, IST).date()


def summarize(db, rows, stamp):
    first, eligible = {}, {}
    outputs = defaultdict(list)
    connected, manual, verified = set(), set(), set()
    for r in rows:
        team, wid = r["team_code"], r["workflow"]
        if r["receipt"]:
            connected.add(wid)
        if r["kind"] != "external" or not team:
            continue
        first[team] = min(first.get(team, stamp), r["started"])
        if r["review"] != "approved":
            continue
        if r["channel"] == "manual":
            manual.add(wid)
        elif r["status"] == "connected" and r["receipt"]:
            verified.add(wid)
            outputs[team].append(r["started"])
            if local_day(r["reviewed"]) < FREEZE:
                eligible[team] = min(eligible.get(team, stamp), r["started"])

    def within(team, use):
        return (local_day(use)-local_day(first[team])).days in range(7)

    activated = {team for team, uses in outputs.items() if within(team, min(uses))}
    candidates = sorted((use, team) for team, use in eligible.items()
                        if local_day(first[team]) <= LAST_TRIAL and within(team, use))[:25]
    slots = db("SELECT slot,team_code FROM pilot_cohort ORDER BY slot").fetchall()
    if not slots and local_day(stamp) >= FREEZE:
        # Slot zero seals even an empty cohort. Preserve its denominator on withdrawals.
        db("INSERT INTO pilot_cohort(slot,team_code) VALUES(0,NULL)")
        for i, (_, team) in enumerate(candidates, 1):
            db("INSERT INTO pilot_cohort(slot,team_code) VALUES(?,?)", (i, team))
    if slots:
        cohort = {row["team_code"] for row in slots if row["team_code"]} & {t for _, t in candidates}
        size = len(slots)-1
    else:
        cohort = {t for _, t in candidates}
        size = len(cohort)
    weeks = [set() for _ in range(4)]
    counts = [0]*4
    for team in cohort:
        for use in outputs[team]:
            week = (local_day(use)-FIRST_WEEK).days // 7
            if 0 <= week < 4:
                weeks[week].add(team)
                counts[week] += 1
    returning = sum(len({local_day(use).isocalendar()[:2] for use in uses}) > 1
                    for uses in outputs.values())
    pending = sum(t not in outputs and within(t, stamp) for t in first)
    return dict(trials=len(first), teams=len(outputs), integrations=len(verified), connected=len(connected),
                activated=len(activated), pending=pending, late=len(outputs)-len(activated),
                unconverted=len(first)-len(outputs)-pending, returning=returning, manual=len(manual-verified),
                cohort=size, weeks=list(map(len, weeks)), weeklyOutputs=counts,
                retained=len(set.intersection(*weeks)))


def history(db, actor, admin, stamp):
    workflows = {w["id"]: dict(id=w["id"], name=w["name"], team=w["team"], kind=w["kind"],
                               revoked=not w["credential"], runs=[])
                 for w in db("SELECT * FROM pilot_workflows WHERE actor=? ORDER BY consent DESC,id",
                             (actor,)).fetchall()}
    results = dict(admin=admin, workflows=list(workflows.values()))
    sql = """SELECT r.*,w.team,w.name,w.team_code,w.kind FROM pilot_runs r
             JOIN pilot_workflows w ON r.workflow=w.id """
    rows = db(sql + ("" if admin else "WHERE w.actor=? ") + "ORDER BY r.started DESC,r.id",
              () if admin else (actor,)).fetchall()
    queue = []
    for r in rows:
        item = {k:r[k] for k in ("id","status","channel","ok","empty","errors","proof","confirmation","review")}
        item["receipt"] = r["receipt"] or ""
        for key in ("started","expires"):
            item[key] = datetime.fromtimestamp(r[key], timezone.utc).isoformat()
        if r["workflow"] in workflows:
            workflows[r["workflow"]]["runs"].append(item)
        if admin:
            queue.append(dict(item, workflowId=r["workflow"], kind=r["kind"], team=r["team"],
                              name=r["name"], teamCode=r["team_code"]))
    if admin:
        results.update(queue=queue, metrics=summarize(db, rows, stamp))
    return results


def serve(app, environ, method, path, origin):
    if path != ROOT+"/state":
        if method == "POST":
            return error("Use the private state endpoint.", 405)
        if path == ROOT:
            return landing(app)
        if path == ROOT+"/client.js":
            return 200, "text/javascript; charset=utf-8", template("pilot.js").encode()
        if path == ROOT+"/style.css":
            return 200, "text/css; charset=utf-8", template("pilot.css").encode()
        return error("Page not found.", 404)
    if method == "POST" and environ.get("HTTP_ORIGIN") != origin:
        return error("Use the same site for verification.", 403)
    authorization = environ.get("HTTP_AUTHORIZATION", "")
    if not authorization:
        return error("Sign in to see your workflows.", 401)
    if not app.auth or not app.store or not app.auth.configured_for_publication:
        return error("Verification is unavailable on this deployment.", 503)
    claims = app.auth.verified_claims(authorization, origin)
    if not claims or claims.get("act") or claims.get("impersonator_id"):
        return error("Sign in again to continue.", 401)
    email = app.auth.verified_email(claims["sub"])
    if not email:
        return error("Verify your primary email and try again.", 403)
    actor = ledger.fingerprint(app.owner_key(claims["sub"]))
    admin = is_admin(app, environ, origin, email)
    data = None
    if method == "POST":
        size = int(environ.get("CONTENT_LENGTH") or "0")
        if not 0 < size <= 4096 or environ.get("CONTENT_TYPE","").split(";")[0].lower() != "application/json":
            return error("Send a small JSON request.", 400)
        try:
            data = json.loads(environ["wsgi.input"].read(size))
        except (ValueError, RecursionError):
            return error("Invalid request.", 400)
        if not isinstance(data,dict):
            return error("Expected an object.", 400)
    store = ledger.Ledger(app.store.dsn, sqlite=app.store.sqlite)
    try:
        with store.transaction() as db:
            stamp = ledger.now()
            if local_day(stamp) >= FREEZE and not db("SELECT slot FROM pilot_cohort WHERE slot=0").fetchone():
                # Seal before the first post-cutoff edit, even if it's a withdrawal.
                history(db, actor, True, stamp)
            extra = change(db, actor, admin, data, stamp) if data is not None else {}
            return response({**history(db, actor, admin, stamp), **extra})
    except Invalid as exc:
        return error(str(exc), exc.status)
