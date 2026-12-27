"""Restricted Google sign-in for the private complaint service."""
from contextlib import closing
from dataclasses import dataclass
from http.client import HTTPSConnection, HTTPException
import json
import logging
import re
import secrets
import time

from contributions.identity import HEADERS
from .inbox import Problem, digest

SESSION_TTL = 3600
RECHECK = 120
DENIED = "This account does not have admin access. Use the authorised Google account."
RETRY = "We couldn’t verify this sign-in. Please try again."


@dataclass(frozen=True)
class Principal:
    uid: str
    sid: str
    subject: str
    until: int


def ensure(condition, stage="session"):
    if not condition:
        logging.getLogger(__name__).info("Admin access refused at %s",stage)
        raise Problem(DENIED,403)


class GoogleAdmin:
    """Trust only server-verified Google identity and the current active provider session."""
    def __init__(self, provider, secret, address):
        self.provider = provider
        self._secret = secret
        self.recipient = address.strip().lower()
        if not re.fullmatch(r"[a-z0-9.]+@gmail\.com",self.recipient):
            raise ValueError("Set a single owner Gmail address in the private local configuration.")
        self.issuer = provider.issuer
        self.public = provider.key
        self.proxy = provider.proxy_url

    def _get(self, kind, object_id):
        ensure(kind in ("sessions","clients","users") and
               re.fullmatch(r"(?:user|client|sess)_[a-zA-Z0-9]+",object_id or ""))
        try:
            with closing(HTTPSConnection("api.clerk.com",timeout=6,context=self.provider.tls)) as conn:
                conn.request("GET",f"/v1/{kind}/{object_id}",
                             headers={**HEADERS,"Authorization":"Bearer "+self._secret})
                response = conn.getresponse()
                if response.status in (403,404):
                    raise Problem(DENIED,403)
                if response.status!=200:
                    raise Problem(RETRY,503)
                result = json.loads(response.read(1_048_576))
        except (HTTPException,OSError,ValueError):
            raise Problem(RETRY,503) from None
        ensure(isinstance(result,dict) and result.get("id")==object_id)
        return result

    def authenticate(self, authorization, origin):
        if not authorization or not authorization.startswith("Bearer "):
            raise Problem("Sign in with Google to continue.",401)
        try:
            claims = self.provider.verified_claims(authorization,origin)
        except Exception:
            raise Problem(RETRY,503) from None
        ensure(claims and not claims.get("act") and not claims.get("impersonator_id"),"signed identity")
        ensure(re.fullmatch(r"sess_[a-zA-Z0-9]+",claims.get("sid","")))
        return self.check(claims["sub"],claims["sid"],fresh=True)

    def check(self, uid, sid, *, fresh=False):
        now = int(time.time())
        session = self._get("sessions",sid)
        ensure(session.get("user_id")==uid and session.get("status")=="active"
               and not session.get("actor") and not session.get("tasks"))
        expires = session.get("expire_at")
        ensure(type(expires) is int and expires//1000>now)
        if fresh:
            created = session.get("created_at")
            ensure(type(created) is int and now-600<=created//1000<=now+5,"session freshness")
        user = self._get("users",uid)
        ensure(not user.get("banned") and not user.get("locked"))
        primary = user.get("primary_email_address_id")
        def matches(item):
            return (isinstance(item,dict) and isinstance(item.get("email_address"),str)
                    and item["email_address"].lower()==self.recipient and
                    isinstance(item.get("verification"),dict) and
                    item["verification"].get("status")=="verified")
        ensure(primary and any(matches(e) and e.get("id")==primary for e in (user.get("email_addresses") or [])),"verified owner")
        google = [e for e in (user.get("external_accounts") or [])
                  if isinstance(e,dict) and e.get("provider")=="oauth_google"]
        ensure(len(google)==1 and matches(google[0]),"verified Google identity")
        subject = google[0].get("provider_user_id")
        ensure(isinstance(subject,str) and 1<=len(subject)<=200)
        # Do not trust a linked address or a client-provided provider string. Bind the
        # provider's last strategy to this single active session on the same client.
        client = self._get("clients",session.get("client_id"))
        ensure(client.get("last_active_session_id")==sid,"client session")
        ensure(client.get("last_authentication_strategy")=="oauth_google","Google sign-in method")
        sessions = [s for s in (client.get("sessions") or [])
                    if isinstance(s,dict) and s.get("status")=="active"]
        ensure(len(sessions)==1 and sessions[0].get("id")==sid and sessions[0].get("user_id")==uid,"session owner")
        return Principal(uid,sid,digest(self.recipient+"\n"+subject),expires//1000)


class AdminSessions:
    """Server-side sessions scoped to /admin. No login tokens are persisted."""
    def __init__(self, store, authority):
        self.store = store
        self.authority = authority

    def start(self, authz, origin):
        principal = self.authority.authenticate(authz,origin)
        now = int(time.time())
        raw = secrets.token_hex(32)
        with self.store.transaction("admin") as db:
            db("DELETE FROM ci_admin_sessions WHERE expires<=?",(now,))
            db("INSERT INTO ci_admin_owner VALUES (1,?) ON CONFLICT(singleton) DO NOTHING",(principal.subject,))
            ensure(db("SELECT subject FROM ci_admin_owner WHERE singleton=1").fetchone()["subject"]==principal.subject)
            ensure(not db("SELECT 1 FROM ci_admin_sessions WHERE sid=?",(principal.sid,)).fetchone())
            db("INSERT INTO ci_admin_sessions VALUES (?,?,?,?,?,?,?)",
               (digest(raw),principal.uid,principal.sid,principal.subject,digest(self.authority.recipient),
                min(now+SESSION_TTL,principal.until),now))
        return raw

    def allowed(self, raw, *, write=False):
        if not raw:
            return False
        now = int(time.time())
        key = digest(raw)
        with self.store.transaction() as db:
            row = db("""SELECT s.* FROM ci_admin_sessions s JOIN ci_admin_owner o
                        ON s.subject=o.subject WHERE token=? AND expires>? AND address_hash=?""",
                     (key,now,digest(self.authority.recipient))).fetchone()
        if not row:
            return False
        if write or now-row["checked"]>=RECHECK:
            try:
                identity = self.authority.check(row["uid"],row["sid"])
                ensure(identity.subject==row["subject"])
            except Problem as exc:
                if exc.status==403:
                    self.end(raw)
                    return False
                raise
            with self.store.transaction("admin") as db:
                return db("UPDATE ci_admin_sessions SET checked=? WHERE token=? AND expires>?",
                          (now,key,int(time.time()))).rowcount==1
        return True

    def end(self, raw):
        if raw:
            with self.store.transaction("admin") as db:
                # Retain a tombstone until expiry to prevent token replay after sign-out.
                db("UPDATE ci_admin_sessions SET token=''||sid WHERE token=?",(digest(raw),))
