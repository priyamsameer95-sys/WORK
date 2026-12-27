"""Same-origin integration for the private inbox. No test modes, cookie overrides or third-party scripts on private pages."""
import json
import logging
import re
import secrets
from html import escape
from http import HTTPStatus
from http.cookies import SimpleCookie, CookieError

from contributions.web import ContributionApp, read_form, rewrite_path, SITE
from . import views
from .admin import AdminSessions, GoogleAdmin, SESSION_TTL
from .inbox import Intake, Problem, STATES, digest

LOG = logging.getLogger(__name__)
OWNER = "__Host-ci-admin"
READER = "__Host-ci-requests"
THREAD = re.compile(r"/(admin|requests)/([1-9][0-9]{0,15})")


def read_cookie(env, key):
    jar = SimpleCookie()
    try:
        jar.load(env.get("HTTP_COOKIE",""))
    except CookieError:
        return ""
    value = jar[key].value if key in jar else ""
    return value if re.fullmatch("[0-9a-f]{64}",value) else ""


def cookie(key, token, age):
    return ("Set-Cookie",f"{key}={token}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age={age}")


def redirect(path, *headers):
    return 303, "", "text/plain", [("Location",path),*headers]


def html(body, status=200, *headers):
    return status, body, "text/html", list(headers)


def private_path(path, params):
    direct = path.rstrip("/")
    if direct=="/api/contribute" and "_ci_support" in params:
        group = params.get("_ci_support")
        section = params.get("_ci_section","")
        if group not in ("admin","requests") or not re.fullmatch("[0-9a-z-]{0,20}",section):
            raise Problem("Page unavailable.",404)
        return "/"+group+("/"+section if section else "")
    if direct.split("/")[1:2] in (["admin"],["requests"]):
        return direct
    return ""


def submission(env,origin):
    if env.get("HTTP_ORIGIN")!=origin:
        raise Problem("Return to Common Indices to continue.",403)
    if env.get("CONTENT_TYPE","").split(";")[0].strip()!="application/x-www-form-urlencoded":
        raise Problem("Use the form to continue.",415)
    try:
        length = int(env.get("CONTENT_LENGTH") or 0)
        if not 0<=length<=32768:
            raise ValueError
        return read_form(env["wsgi.input"].read(length).decode())
    except ValueError:
        raise Problem("Invalid request.")


class Support:
    def __init__(self,app,secret,address):
        self.app = app
        self.store = app.store
        self.sessions = None
        if self.store and app.auth and secret and address and not app.preview:
            try:
                authority = GoogleAdmin(app.auth,secret,address)
                self.sessions = AdminSessions(self.store,authority)
            except ValueError:
                LOG.warning("Admin identity configuration unavailable.")

    def intake(self,env):
        # Use the same validation, source checks and per-listing limits as the public form.
        visitor = read_cookie(env,READER) or secrets.token_hex(32)
        intake = Intake(self.store,digest(visitor))
        form_app = ContributionApp(intake,self.app.auth,self.app.origin,preview=self.app.preview)
        headers = []
        body = b"".join(form_app(env,lambda s,h:headers.extend((int(s[:3]),dict(h)))))
        status,metadata = headers
        if status!=200:
            return status,body,metadata["Content-Type"].split(";")[0],[]
        if not intake.ticket:
            raise Problem("An identical report is already on file. Use the original browser or provide more information.",409)
        receipt = cookie(READER,visitor,30*86400)
        if "text/html" in env.get("HTTP_ACCEPT",""):
            return redirect(f"/requests/{intake.ticket}",receipt)
        return 200,json.dumps({"ok":True,"request":intake.ticket}),"application/json",[receipt]

    def route(self, env, path, params, origin):
        method = env["REQUEST_METHOD"].upper()
        if method not in ("GET","POST","HEAD"):
            raise Problem("Unsupported method.",405)
        post = method=="POST"
        if not origin:
            raise Problem("Open Common Indices to continue.",403)
        if not self.store:
            raise Problem("Requests are temporarily unavailable.",503)
        if path=="/contribute/report":
            return self.intake(env)
        form = submission(env,origin) if post else {}
        if path=="/admin" or path.startswith("/admin/"):
            if origin=="https://www.commonindices.com" and not post:
                return redirect(SITE+"/admin")
            if origin!=SITE or not self.sessions:
                raise Problem("Admin access is unavailable.",403)
            owner = True
            raw = read_cookie(env,OWNER)
            if post and path=="/admin/session":
                token = self.sessions.start(env.get("HTTP_AUTHORIZATION",""),origin)
                self.sessions.end(raw)
                return 200,'{"ok":true}',"application/json",[cookie(OWNER,token,SESSION_TTL)]
            if post and path=="/admin/signout":
                self.sessions.end(raw)
                return html(views.signin(self.sessions.authority,"out"),200,cookie(OWNER,"",0))
            if not post and path in ("/admin/callback","/admin/complete"):
                return html(views.signin(self.sessions.authority,path.split("/")[-1]))
            if not self.sessions.allowed(raw,write=post):
                if not post and (path in ("/admin","/admin/alerts") or THREAD.fullmatch(path)):
                    return html(views.signin(self.sessions.authority),200 if path=="/admin" else 403)
                raise Problem("Sign in with the authorised Google account.",403)
            visitor = None
            if not post and path=="/admin/pulse":
                return 200,json.dumps(self.store.pulse()),"application/json",[]
            if not post and path=="/admin/alerts":
                return html(views.alerts(self.store.owner_alerts(),self.sessions.authority.recipient))
        elif path=="/requests" or path.startswith("/requests/"):
            owner = False
            visitor = digest(read_cookie(env,READER))
        else:
            raise Problem("Page unavailable.",404)
        if path in ("/admin","/requests") and not post:
            selected = params.get("show")
            pulse = self.store.pulse() if owner else {}
            return html(views.inbox(self.store.inbox(visitor), owner, selected if selected in STATES else "all", pulse))
        match = THREAD.fullmatch(path)
        if not match:
            raise Problem("Page unavailable.",404)
        ticket = int(match[2])
        if post:
            self.store.update(ticket, visitor, form)
            return redirect(path)
        return html(views.thread(self.store.thread(ticket,visitor),owner))

    def __call__(self, env, respond):
        path = ""
        try:
            params = read_form(env.get("QUERY_STRING",""),max_fields=32)
            uri = env.get("PATH_INFO","")
            path = private_path(uri,params)
            if not path:
                if env["REQUEST_METHOD"]!="POST" or rewrite_path(uri,params)!="/contribute/report":
                    return self.app(env,respond)
                path="/contribute/report"
            status,body,mime,extra = self.route(env,path,params,self.app.origin(env))
        except (Problem,ValueError) as exc:
            code = exc.status if isinstance(exc,Problem) else 400
            message = str(exc) if isinstance(exc,Problem) else "Invalid request."
            back = "/admin" if path.startswith("/admin") else "/requests"
            if THREAD.fullmatch(path) and code in (409,422):
                back = path
            status,body,mime,extra = html(views.frame("Request unavailable",
                f'<h1>Request unavailable</h1><p role="alert">{escape(message)}</p><a href="{back}">Return to requests →</a>'),code)
        except Exception as exc:
            LOG.warning("Private request failure: %s",type(exc).__name__)
            status,body,mime,extra = 503,"Requests are temporarily unavailable.","text/plain",[]
        data = body if isinstance(body,bytes) else body.encode()
        csp = "default-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
        if path.startswith("/admin") and mime=="text/html" and b'<body class="entry" data-admin-login=' in data:
            csp += ("; script-src 'self' https://*.protect.clerk.com https://challenges.cloudflare.com"
                    "; connect-src 'self' https://*.protect.clerk.com:* https://challenges.cloudflare.com"
                    "; style-src 'self' 'unsafe-inline'; worker-src 'self' blob:"
                    "; frame-src 'self' https://*.protect.clerk.com https://challenges.cloudflare.com")
        respond(f"{status} {HTTPStatus(status).phrase}",[
            ("Content-Type",mime+"; charset=utf-8"),("Content-Length",str(len(data))),
            ("Cache-Control","private, no-store"),("Vercel-CDN-Cache-Control","no-store"),
            ("X-Robots-Tag","noindex,nofollow,noarchive"),("Referrer-Policy","same-origin"),
            ("X-Content-Type-Options","nosniff"),("Content-Security-Policy",csp),*extra])
        return [b"" if env["REQUEST_METHOD"]=="HEAD" else data]
