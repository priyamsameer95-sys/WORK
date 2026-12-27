"""End-to-end WSGI checks using three independent cookie jars and disposable SQLite fixtures."""
from http.cookies import SimpleCookie
from io import BytesIO
from pathlib import Path
import json
import tempfile
import unittest
from urllib.parse import urlencode

from .service import Support, OWNER
from .inbox import Inbox
from ..web import ContributionApp, release_origin
from ..publication import TERMS_VERSION
from unittest.mock import Mock
from time import time

BASE = "https://commonindices.com"
REPORT = "/contribute/report"
DETAIL = "Please remove my public contact email from this listing."


class CaseTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.db = Inbox(str(self.path/"cases.sqlite3"),sqlite=True)
        for title, email in (("Harbour weather API","harbour@example.org"),("City bicycle stations","bikes@example.org")):
            data = dict(kind="API",url="https://example.org/"+email.split("@")[0],endpoint="https://example.org/api",
                        method="GET",name=title,provider="Example Data Lab",role="creator",display="Example Data Lab",
                        description="Look up current readings.",build="Build a dashboard.",
                        notes="Independent test fixture.",access="Open access",contactMode="verified",terms=TERMS_VERSION)
            self.db.publish("user-"+title,data,email)
        self.sdk = Mock(key="pk_live_fixture",issuer="https://clerk.commonindices.com",proxy_url=BASE+"/auth")
        origin = lambda env: release_origin(env,{"VERCEL_ENV":"production"})
        self.app = Support(ContributionApp(self.db,self.sdk,origin),"sk_live_fixture","owner.fixture@gmail.com")
        self.gate = self.app.sessions.authority
        self.sample()
        self.gate._get = lambda resource, identity: self.fixtures[resource]
        self.owner, self.reader, self.other = {}, {}, {}

    def req(self, jar, path, data=None, expected=200, *, origin=BASE, host="commonindices.com",auth=""):
        route, _, query = path.partition("?")
        encoded = urlencode(data or {}).encode()
        env = {"REQUEST_METHOD":"POST" if data is not None else "GET",
               "HTTP_AUTHORIZATION":auth,"HTTP_ORIGIN":origin, "HTTP_HOST":host, "HTTP_ACCEPT":"text/html",
               "PATH_INFO":route, "QUERY_STRING":query,
               "HTTP_COOKIE":"; ".join(f"{k}={v}" for k,v in jar.items()),
               "CONTENT_TYPE":"application/x-www-form-urlencoded", "CONTENT_LENGTH":str(len(encoded)),
               "wsgi.input":BytesIO(encoded)}
        resp = []
        payload = b"".join(self.app(env,lambda s,h:resp.extend((int(s[:3]),dict(h))))).decode()
        status, heads = resp
        self.assertEqual(expected,status,payload[-420:])
        self.assertIn("no-store",heads["Cache-Control"])
        if "Set-Cookie" in heads:
            self.assertIn("HttpOnly",heads["Set-Cookie"])
            self.assertIn("Secure",heads["Set-Cookie"])
            self.assertIn("SameSite=Strict",heads["Set-Cookie"])
            jar.update({k:v.value for k,v in SimpleCookie(heads["Set-Cookie"]).items()})
        return heads.get("Location",payload)

    def sample(self, sid="sess_1"):
        now = int(time()*1000)
        self.sdk.verified_claims.return_value = dict(sub="user_1",sid=sid)
        email = {"email_address":"owner.fixture@gmail.com","verification":dict(status="verified")}
        self.fixtures = {
            "users":dict(id="user_1",primary_email_address_id="id_1",email_addresses=[dict(email,id="id_1")],
                         external_accounts=[dict(email,provider="oauth_google",provider_user_id="google-1")]),
            "sessions":dict(id=sid,client_id="client_1",user_id="user_1",status="active",
                            expire_at=now+7200000,created_at=now),
            "clients":dict(id="client_1",last_active_session_id=sid,last_authentication_strategy="oauth_google",
                           sessions=[dict(id=sid,status="active",user_id="user_1")])}

    def unlock(self):
        self.req(self.owner,"/admin/pulse",expected=403)
        self.req(self.owner,"/admin/session",{},auth="Bearer valid")
        self.assertTrue(self.owner[OWNER])

    def test_private_google_only_route_and_no_pairing(self):
        self.report()
        page = self.req(self.other,"/admin")
        self.assertIn("Continue with Google",page)
        self.assertNotIn("owner.fixture@gmail.com",page)
        self.assertNotIn(DETAIL,page)
        self.req(self.other,"/desk",expected=404)
        self.req(self.other,"/admin/pair",{},403)
        self.req(self.other,"/desk/1",expected=404)
        locked = self.req({"ci_owner_demo_8942":"f"*64},"/admin/1",expected=403)
        self.assertIn("Continue with Google",locked)
        self.assertNotIn(DETAIL,locked)
        self.req(self.other,"/admin/session",dict(email=self.gate.recipient),401)
        self.req(self.other,"/admin/session",{},403,origin="https://example.org",auth="Bearer valid")
        self.sdk.verified_claims.return_value = None
        self.req(self.other,"/admin/session",{},403,auth="Bearer invalid")
        self.sdk.verified_claims.assert_called_with("Bearer invalid",BASE)
        self.assertFalse(self.other)

    def test_provider_must_prove_exact_verified_address_and_active_google_login(self):
        for name,update in [
            ("users",dict(banned=True)), ("users",dict(locked=True)),
            ("users",dict(primary_email_address_id="other")),
            ("users",dict(external_accounts=[])),
            ("users",dict(email_addresses=[dict(id="id_1",email_address=self.gate.recipient,verification=dict(status="unverified"))])),
            ("clients",dict(last_authentication_strategy="oauth_github")),
            ("clients",dict(last_authentication_strategy="email_code")),
            ("clients",dict(last_authentication_strategy=None)),
            ("clients",dict(last_active_session_id="sess_other")),
            ("clients",dict(sessions=[])),
            ("sessions",dict(actor={"sub":"user_2"})),
            ("sessions",dict(status="revoked")),("sessions",dict(created_at=1)),
            ("sessions",dict(expire_at=1)),("sessions",dict(user_id="user_wrong"))]:
            self.sample()
            self.fixtures[name].update(update)
            self.req(self.other,"/admin/session",{},403,auth="Bearer valid")
        for address in ("other@gmail.com","ownerfixture@gmail.com","owner.fixture+test@gmail.com","owner.fixture@gmail.com.example.org"):
            self.sample()
            for attr in ("email_addresses","external_accounts"):
                self.fixtures["users"][attr][0]["email_address"]=address
            self.req(self.other,"/admin/session",{},403,auth="Bearer valid")
        self.sample()
        self.fixtures["users"]["external_accounts"][0]["email_address"]="different@gmail.com"
        self.req(self.other,"/admin/session",{},403,auth="Bearer valid")
        self.assertFalse(self.other)

    def test_denied_then_correct_in_same_browser(self):
        self.report()
        self.fixtures["users"]["email_addresses"][0]["email_address"]="other@gmail.com"
        self.fixtures["users"]["external_accounts"][0]["email_address"]="other@gmail.com"
        self.req(self.owner,"/admin/session",{},403,auth="Bearer wrong")
        self.assertNotIn(OWNER,self.owner)
        self.assertNotIn(DETAIL,self.req(self.owner,"/admin/1",expected=403))
        self.sample("sess_right")
        self.unlock()
        self.assertIn(DETAIL,self.req(self.owner,"/admin/1"))
        self.assertIn(self.gate.recipient,self.req(self.owner,"/admin/alerts"))
        self.req(self.owner,"/admin/signout",{})
        self.assertNotIn(DETAIL,self.req(self.owner,"/admin/1",expected=403))
        self.assertNotIn(self.gate.recipient,self.req(self.owner,"/admin/alerts",expected=403))
        self.sample("sess_return")
        self.unlock()
        self.assertIn(DETAIL,self.req(self.owner,"/admin/1"))

    def test_writes_recheck_identity_and_reject_changed_google_subject(self):
        self.unlock()
        self.report()
        self.fixtures["users"]["external_accounts"][0]["provider_user_id"]="new-subject"
        self.req(self.owner,"/admin/1",dict(action="start",version=1),403)
        self.req(self.owner,"/admin/pulse",expected=403)
        self.assertEqual(self.db.pulse()["n"],1)
        self.sample("sess_new")
        self.fixtures["users"]["external_accounts"][0]["provider_user_id"]="new-subject"
        self.req(self.other,"/admin/session",{},403,auth="Bearer valid")

    def report(self,params=None):
        self.report_data = dict(id="1",reason="contact",detail=DETAIL,reply="reader@example.org")
        self.report_data.update(params or {})
        return self.req(self.reader,REPORT,self.report_data,303)

    def test_notification_access_replies_and_reopening(self):
        self.unlock()
        self.assertEqual(self.report(),"/requests/1")
        self.assertEqual(json.loads(self.req(self.owner,"/admin/pulse")),dict(n=1,seq=2))
        home = self.req(self.owner,"/admin")
        self.assertIn("1 new request",home)
        self.assertNotIn("reader@example.org",home)
        self.assertNotIn(DETAIL,home)
        self.assertIn("reader@example.org",self.req(self.owner,"/admin/1"))
        self.assertIn("We received your request",self.req(self.reader,"/requests/1"))
        self.req(self.owner,"/admin/1",dict(action="note",message="Private check required.",version=1),303)
        self.assertIn("Private check required.",self.req(self.owner,"/admin/1"))
        self.assertNotIn("Private check required.",self.req(self.reader,"/requests/1"))
        self.req(self.owner,"/admin/1",dict(action="reply",state="waiting",message="Which field should be hidden?",version=2),303)
        self.assertIn("Waiting for requester",self.req(self.reader,"/requests/1"))
        self.req(self.reader,"/requests/1",dict(action="followup",message="Only the contact field.",version=3),303)
        self.assertIn("Only the contact field.",self.req(self.owner,"/admin/1"))
        self.req(self.owner,"/admin/1",dict(action="reply",state="resolved",message="Review complete.",version=4),303)
        self.assertIn("Review complete.",self.req(self.reader,"/requests/1"))
        self.assertIn("Your request was resolved",self.req(self.reader,"/requests/1"))
        self.assertIn("harbour@example.org",self.req(self.other,"/contribute/listing/1"))
        self.assertNotIn("Review complete.",self.req(self.other,"/contribute/listing/1"))
        self.req(self.reader,"/requests/1",dict(action="followup",message="My email is still visible.",version=5),303)
        self.assertIn("The requester sent a follow-up",self.req(self.owner,"/admin/1"))
        self.assertEqual(self.db.pulse()["n"],1)
        self.assertNotIn("CI-",self.req(self.owner,"/admin?show=resolved"))
        self.assertIn("CI-",self.req(self.owner,"/admin?show=new"))

    def test_cookie_separation_and_duplicate_reports(self):
        self.unlock()
        first = self.report()
        self.assertEqual(first,self.req(self.reader,REPORT,self.report_data,303))
        self.req(self.other,REPORT,self.report_data,409)
        self.assertFalse(self.other)
        self.assertEqual(len(self.db.inbox()),1)
        self.assertNotIn("CI-",self.req(self.other,"/requests"))
        self.assertNotIn(DETAIL,self.req(self.other,first,expected=404))
        self.req(self.reader,"/admin/1",expected=403)
        self.req(self.other,"/admin/pulse",expected=403)
        self.req(self.other,first,dict(action="followup",message="Should never appear.",version=1),404)
        self.req(self.reader,first,dict(action="start",version=1),403)
        self.assertNotIn(DETAIL,self.req(self.reader,"/admin"))
        self.assertNotIn(DETAIL,self.req(self.owner,first,expected=404))
        urgent = self.req(self.other,REPORT,dict(reason="urgent",detail="Someone is impersonating a creator."),303)
        self.req(self.other,first,expected=404)
        self.req(self.reader,urgent,expected=404)
        self.assertIn("Someone is impersonating",self.req(self.other,urgent))
        self.assertIn("Urgent report received",self.req(self.owner,urgent.replace("/requests/","/admin/")))

    def test_removal_requires_action_confirmation_and_fresh_version(self):
        self.unlock()
        self.report()
        change = dict(action="hide",checked="yes",revision=1,version=1)
        self.req(self.owner,"/admin/1",change,409)
        self.req(self.owner,"/admin/1",dict(action="start",version=1),303)
        self.req(self.owner,"/admin/1",change,409)
        change.update(version=2)
        self.req(self.owner,"/admin/1",dict(change,checked=""),422)
        self.req(self.owner,"/admin/1",dict(change,revision=999),409)
        self.req(self.reader,"/requests/1",change,403)
        self.assertIn("harbour@example.org",self.req(self.other,"/contribute/public/1"))
        self.req(self.owner,"/admin/1",change,303)
        for path in ("/contribute/listing/1","/contribute/public/1","/contribute/listings"):
            self.assertNotIn("harbour@example.org",self.req(self.other,path))
        self.assertIn("Public contact email removed",self.req(self.reader,"/requests/1"))
        self.assertIn("Harbour weather API",self.req(self.other,"/contribute/listing/1"))
        self.req(self.owner,"/admin/1",dict(change,action="unpublish",version=3,revision=2),303)
        self.req(self.other,"/contribute/listing/1",expected=404)
        self.req(self.other,"/contribute/public/1",expected=404)
        self.assertNotIn("Harbour weather API",self.req(self.other,"/contribute/listings"))
        self.assertIn("City bicycle stations",self.req(self.other,"/contribute/listings"))
        self.assertIn("private record remains",self.req(self.reader,"/requests/1"))
        self.assertIn("Unpublished",self.req(self.owner,"/admin/1"))

    def test_no_email_and_no_listing(self):
        self.unlock()
        self.report(dict(id="",reason="privacy",reply=""))
        self.assertIn("Check this private page",self.req(self.reader,"/requests/1"))
        self.assertIn("No community listing is linked",self.req(self.owner,"/admin/1"))
        self.req(self.owner,"/admin/1",dict(version=1,action="start"),303)
        self.req(self.owner,"/admin/1",dict(action="unpublish",checked="yes",revision=1,version=2),409)
        self.req(self.owner,"/admin/1",dict(version=2,action="reply",state="waiting",message="Which public page?"),303)
        page = self.req(self.reader,"/requests/1")
        self.assertIn("Which public page?",page)
        self.assertIn("Check this private page",page)
        self.assertNotIn("You have a private reply",page)
        self.assertEqual(len(self.db.thread(1)[2]),1)

    def test_origin_validation_expiry_and_lock(self):
        self.req(self.other,"/admin",expected=403,host="other.example.org")
        self.req(self.owner,"/admin/pair",{},403,origin="http://localhost:5000")
        self.req(self.reader,REPORT,dict(reason="privacy",detail=DETAIL),403,origin="null")
        self.req(self.reader,REPORT,dict(reason="privacy",detail="short"),422)
        self.req(self.reader,REPORT,dict(reason="privacy",detail=DETAIL,id="77"),404)
        self.assertEqual(self.db.pulse()["n"],0)
        self.unlock()
        stolen = self.owner.copy()
        self.req(self.owner,"/admin/signout",{},200)
        self.req(stolen,"/admin/pulse",expected=403)
        self.req(self.other,"/admin/session",{},403,auth="Bearer valid")
        self.sample("sess_2")
        self.unlock()
        with self.db.transaction() as db:
            db("UPDATE ci_admin_sessions SET expires=0")
        self.req(self.owner,"/admin/pulse",expected=403)

    def test_rewritten_paths(self):
        root="/api/contribute?_ci_support="
        self.assertIn("Continue with Google",self.req({},root+"admin"))
        self.assertIn('data-proxy="https://commonindices.com/auth"',self.req({},root+"admin"))
        self.req({},root+"admin&_ci_section=pulse",expected=403)
        self.req({},root+"admin&_ci_section=../pulse",expected=404)
        self.req({},root+"admin&_ci_section=pulse&_ci_section=alerts",expected=400)
        self.assertEqual(self.req(self.reader,"/api/contribute?_ci_route=report",dict(reason="privacy",detail=DETAIL),303),"/requests/1")
        self.assertIn(DETAIL,self.req(self.reader,root+"requests&_ci_section=1"))
        self.req(self.other,root+"requests&_ci_section=1",expected=404)
        self.unlock()
        self.assertIn(DETAIL,self.req(self.owner,root+"admin&_ci_section=1"))
        self.assertIn("Owner alerts",self.req(self.owner,root+"admin&_ci_section=alerts"))
        self.assertIn("Common Indices",self.req({},"/api/contribute?_ci_route=terms"))
        self.assertIn("My requests",self.req({},"/api/contribute?_ci_route=notice"))

    def test_older_private_reports_are_not_claimable(self):
        self.db.report(None,"privacy",DETAIL)
        self.db._ready=False
        self.unlock()
        self.assertIn("Earlier report",self.req(self.owner,"/admin/1"))
        self.req(self.reader,REPORT,dict(reason="privacy",detail=DETAIL),409)
        self.req(self.reader,"/requests/1",expected=404)
        self.req(self.owner,"/admin/1",dict(version=1,action="close"),303)
        self.assertIn("Resolved",self.req(self.owner,"/admin/1"))

    def test_atomic_creation(self):
        def broken(*args):
            raise RuntimeError("No private thread")
        with self.assertRaises(RuntimeError):
            self.db.report(None,"privacy",DETAIL,on_create=broken)
        with self.db.transaction() as db:
            self.assertEqual(db("SELECT COUNT(*) n FROM ci_reports").fetchone()["n"],0)
        self.report()
        self.assertEqual(self.db.pulse()["n"],1)

    def test_owner_alerts_omit_request_content_and_addresses(self):
        self.report()
        self.req(self.reader,"/admin/alerts",expected=403)
        self.unlock()
        page = self.req(self.owner,"/admin/alerts")
        self.assertIn("New request received",page)
        self.assertIn("CI-",page)
        self.assertIn('href="/admin/1"',page)
        self.assertNotIn("reader@example.org",page)
        self.assertNotIn(DETAIL,page)
        self.assertNotIn("Harbour weather",page)

if __name__=="__main__":
    unittest.main()
