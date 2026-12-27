"""Private reports. New submissions attach their private thread in the same transaction."""
from hashlib import sha256
from time import time

from contributions.publication import sensitive
from contributions.store import Store

STATES = {"new": "New", "review": "In review", "waiting": "Waiting for requester", "resolved": "Resolved"}
REASONS = {
    "privacy": "Privacy or data removal", "rights": "Copyright or attribution",
    "urgent": "Urgent safety or privacy", "correction": "Correction or removal",
    "unsafe": "Unsafe link or exposure", "incorrect": "Incorrect information",
    "contact": "Contact or identity", "appeal": "Review requested",
}
ACTIONS = {"hide": "Hide public email", "unpublish": "Unpublish listing"}
def initialize_cases(db, identifier):
    db("""CREATE TABLE IF NOT EXISTS ci_cases (
        id BIGINT PRIMARY KEY REFERENCES ci_reports(id), requester TEXT, state TEXT NOT NULL,
        version BIGINT NOT NULL DEFAULT 1)""")
    db("CREATE INDEX IF NOT EXISTS ci_requester ON ci_cases(requester)")
    db(f"""CREATE TABLE IF NOT EXISTS ci_case_events (
        id {identifier}, ticket BIGINT NOT NULL REFERENCES ci_cases(id),
        stamp BIGINT NOT NULL, kind TEXT NOT NULL, message TEXT NOT NULL)""")
    db("CREATE INDEX IF NOT EXISTS ci_threads ON ci_case_events(ticket,id)")
    db(f"""CREATE TABLE IF NOT EXISTS ci_case_alerts (
        id {identifier}, ticket BIGINT NOT NULL REFERENCES ci_cases(id), stamp BIGINT NOT NULL,
        audience TEXT NOT NULL, subject TEXT NOT NULL)""")
    db("CREATE INDEX IF NOT EXISTS ci_alert_threads ON ci_case_alerts(ticket,id)")
    db("""CREATE TABLE IF NOT EXISTS ci_admin_owner (
        singleton INTEGER PRIMARY KEY CHECK(singleton=1), subject TEXT NOT NULL)""")
    db("""CREATE TABLE IF NOT EXISTS ci_admin_sessions (
        token TEXT PRIMARY KEY, uid TEXT NOT NULL, sid TEXT UNIQUE NOT NULL, subject TEXT NOT NULL,
        address_hash TEXT NOT NULL, expires BIGINT NOT NULL, checked BIGINT NOT NULL)""")
    # Reports received before private threads existed are visible only to the owner.
    # Never give access to an old report based on a matching email or reference.
    db("""INSERT INTO ci_cases(id,requester,state)
          SELECT r.id,NULL,'new' FROM ci_reports r LEFT JOIN ci_cases c ON c.id=r.id
          WHERE c.id IS NULL ON CONFLICT(id) DO NOTHING""")
    db("""INSERT INTO ci_case_events(ticket,stamp,kind,message)
          SELECT r.id,r.received,'requester',r.detail FROM ci_reports r
          JOIN ci_cases c ON c.id=r.id WHERE c.requester IS NULL AND NOT EXISTS
          (SELECT 1 FROM ci_case_events e WHERE e.ticket=r.id)""")


class Problem(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def digest(s):
    return sha256(s.encode()).hexdigest()


def stamp():
    return int(time())


def ref(row):
    return "CI-" + row["fingerprint"][:12].upper()


def post(db, case, kind, message, when, alert=None):
    db("INSERT INTO ci_case_events(ticket,stamp,kind,message) VALUES (?,?,?,?)",
       (case, when, kind, message))
    if alert:
        audience, subject = alert
        # Keep the notification independent of the free-text complaint, reply and listing.
        db("INSERT INTO ci_case_alerts(ticket,stamp,audience,subject) VALUES (?,?,?,?)",
           (case, when, audience, subject))


class Intake:
    """Per request, used by the normal ContributionApp validation path."""
    def __init__(self, store, visitor):
        self.store, self.visitor, self.ticket = store, visitor, None

    def report(self, listing, reason, detail, reply_to):
        def attach(db, ticket, when):
            db("INSERT INTO ci_cases(id,requester,state) VALUES (?,?,'new')", (ticket, self.visitor))
            subject = "Urgent report received" if reason in ("urgent","unsafe") else "New request received"
            post(db, ticket, "requester", detail, when, ("owner",subject))
            post(db, ticket, "receipt", "Your request is in the private inbox. Keep this page for updates. "
                 "The team can ask you for more information here.", when,
                 ("requester","We received your request") if reply_to else None)
            self.ticket = ticket

        receipt = self.store.report(listing,reason,detail,reply_to,on_create=attach)
        if not self.ticket and receipt:
            # A repeat from the same browser returns its own original thread.
            with self.store.transaction() as db:
                row = db("""SELECT c.id FROM ci_cases c JOIN ci_reports r ON r.id=c.id
                            WHERE c.requester=? AND r.fingerprint LIKE ?""",
                         (self.visitor,receipt[3:].lower()+"%")).fetchone()
                if row:
                    self.ticket = row["id"]
        return receipt


QUERY = """SELECT r.id,r.listing,r.reason,r.reply_to,r.fingerprint,r.received,c.state,c.version,c.requester,
           (SELECT max(id) FROM ci_case_events WHERE ticket=r.id) last_id,
           (SELECT max(stamp) FROM ci_case_events WHERE ticket=r.id) updated
           FROM ci_reports r JOIN ci_cases c ON c.id=r.id"""


class Inbox(Store):
    def _additional_schema(self,db,identifier):
        initialize_cases(db,identifier)

    def inbox(self, visitor=None):
        with self.transaction() as db:
            condition,params = ("",()) if visitor is None else (" WHERE c.requester=?", (visitor,))
            rows = db(QUERY+condition+""" ORDER BY CASE WHEN state='resolved' THEN 2
                       WHEN reason IN ('urgent','unsafe') THEN 0 ELSE 1 END,last_id DESC""",params).fetchall()
            return [dict(r) for r in rows]

    def pulse(self):
        with self.transaction() as db:
            row = db("""SELECT COUNT(*) n,(SELECT COALESCE(max(id),0) FROM ci_case_events) seq
                        FROM ci_cases WHERE state='new'""").fetchone()
            return dict(row)

    def owner_alerts(self):
        with self.transaction() as db:
            rows = db("""SELECT a.stamp,a.ticket,a.subject,r.fingerprint,c.state
                         FROM ci_case_alerts a JOIN ci_cases c ON c.id=a.ticket
                         JOIN ci_reports r ON r.id=c.id WHERE a.audience='owner'
                         ORDER BY a.id DESC""").fetchall()
            return [dict(r) for r in rows]

    def thread(self, ticket, visitor=None):
        with self.transaction() as db:
            item = db(QUERY+" WHERE r.id=?", (ticket,)).fetchone()
            if not item or (visitor is not None and item["requester"]!=visitor):
                raise Problem("This browser does not have access to that request.",404)
            events = db("SELECT * FROM ci_case_events WHERE ticket=? AND (? OR kind!='note') ORDER BY id",
                        (ticket,visitor is None)).fetchall()
            alerts = db("SELECT * FROM ci_case_alerts WHERE ticket=? AND audience=? ORDER BY id DESC",
                        (ticket,"owner" if visitor is None else "requester")).fetchall()
            listing = None
            if visitor is None and item["listing"]:
                row = db("SELECT * FROM ci_listings WHERE id=?",(item["listing"],)).fetchone()
                if row:
                    listing = self.item(row,private=True)
            return dict(item),events,alerts,listing

    def update(self, ticket, visitor, form):
        with self.transaction("case") as db:
            row = db(QUERY+" WHERE r.id=?", (ticket,)).fetchone()
            if not row or (visitor is not None and row["requester"]!=visitor):
                raise Problem("This browser does not have access to that request.",404)
            if str(row["version"])!=form.get("version"):
                raise Problem("This request has changed. Read the latest update before trying again.",409)
            action = form.get("action")
            state = row["state"]
            msg = form.get("message","").strip()
            if visitor is not None and action=="followup":
                recent = db("""SELECT COUNT(*) AS n FROM ci_case_events WHERE ticket=? AND kind='requester'
                               AND stamp>=?""",(ticket,stamp()-3600)).fetchone()
                if recent["n"]>=12:
                    raise Problem("Too many follow-ups. Please try again in an hour.",429)
            now = stamp()
            if action in ("reply","note","followup"):
                if not 3<=len(msg)<=2000 or sensitive(msg):
                    raise Problem("Use 3 to 2,000 characters. Leave out email addresses, credentials and private evidence.",422)
            if visitor is not None:
                if action!="followup":
                    raise Problem("This action is only available to the owner.",403)
                state = "new"
                post(db,ticket,"requester",msg,now,("owner","The requester sent a follow-up"))
            elif action=="start" and state in ("new","resolved"):
                state = "review"
                post(db,ticket,"status","Common Indices is reviewing your request.",now)
            elif action=="note" and state!="resolved":
                post(db,ticket,"note",msg,now)
            elif action=="close" and row["requester"] is None and state!="resolved":
                state = "resolved"
                post(db,ticket,"note","Earlier report closed by the owner.",now)
            elif action=="reply" and state!="resolved" and row["requester"] is not None:
                state = form.get("state")
                if state not in ("review","waiting","resolved"):
                    raise Problem("Choose what happens next.")
                subject = "Your request was resolved" if state=="resolved" else "You have a private reply"
                post(db,ticket,"owner",msg,now,("requester",subject) if row["reply_to"] else None)
            elif action in ACTIONS and row["listing"] and state in ("review","waiting"):
                if form.get("checked")!="yes":
                    raise Problem("Check the listing and your authority before making a change.",422)
                revision = form.get("revision","")
                if not revision.isascii() or not revision.isdecimal() or len(revision)>16:
                    raise Problem("Reload this listing before making a change.",409)
                unpublish = action=="unpublish"
                result = db("""UPDATE ci_listings SET contact='',published=?,revision=revision+1,updated=?
                        WHERE id=? AND published AND revision=? AND (? OR contact!='')""",
                        (not unpublish,now,row["listing"],int(form.get("revision","0")),unpublish))
                if result.rowcount!=1:
                    raise Problem("The listing has changed. Reload it and review the request.",409)
                db("""INSERT INTO ci_publication_events(listing,actor,action,recorded,terms,contact_opt_in,content_sha256)
                      VALUES (?,?,?,?,'',FALSE,'')""",
                   (row["listing"],f"admin-case-{ticket}","unpublish" if unpublish else "hide-email",now))
                state = "review"
                label = ("Listing removed from public view. The private record remains." if unpublish else
                         "Public contact email removed from this listing.")
                post(db,ticket,"action",label,now)
            else:
                raise Problem("That action is unavailable at this stage.",409)
            db("UPDATE ci_cases SET state=?,version=version+1 WHERE id=?", (state,ticket))
