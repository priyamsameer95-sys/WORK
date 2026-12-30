"""Same-origin contributor pages and API shared by Vercel and the local preview."""
from functools import lru_cache
from html import escape
from http import HTTPStatus
import json
import logging
import os
from pathlib import Path
import re
from string import Template
from urllib.parse import parse_qsl, urlencode, urlsplit

from ci_analytics import instrument

from .botid import valid_proof
from .identity import Clerk
from .publication import TERMS_VERSION, sensitive, valid_email, valid_link, validate, validate_source
from .store import Conflict, Limited, Store

ROOT = Path(__file__).resolve().parent
BRAND = "Common Indices"
SITE = "https://commonindices.com"
NUMBER = re.compile(r"[1-9][0-9]{0,15}")
FIRST = 2**63 - 1
EDITOR = {"/contribute", "/contribute/mine"}
READ = EDITOR | {"/contribute/listings", "/contribute/terms", "/contribute/notice",
                 "/contribute/contact", "/contribute/history", "/contribute/status"}
WRITE = {"/contribute", "/contribute/check", "/contribute/hide-email",
         "/contribute/unpublish", "/contribute/report"}
FILE_TYPES = {"style.css": "text/css", "auth.js": "text/javascript", "client.js": "text/javascript"}
LOG = logging.getLogger(__name__)


def number(value):
    return int(value) if value and NUMBER.fullmatch(value) else None


def error(message, status):
    return response({"error": message}, status)


def response(data, status=200):
    if isinstance(data, str):
        return status, "text/html; charset=utf-8", data.encode()
    return status, "application/json; charset=utf-8", json.dumps(data, ensure_ascii=False).encode()


@lru_cache(maxsize=10)
def template(name):
    return (ROOT / name).read_text(encoding="utf-8")


def login_preloads(auth):
    if getattr(auth, "proxy_url", "") != SITE + "/auth":
        return ""
    return "".join(
        f'<link rel="preload" as="script" crossorigin="anonymous" href="/auth/npm/@clerk/{file}">'
        for file in ("ui@1/dist/ui.browser.js", "clerk-js@6/dist/clerk.browser.js")
    )


def page(title, body, *, citations=False, canonical="", auth=None):
    assets = '<link rel="stylesheet" href="/citations.css"><script defer src="/citations.js"></script>' if citations else ""
    reference = f'<link rel="canonical" href="{SITE}{escape(canonical, quote=True)}">' if canonical else ""
    session = ""
    header = '<header><a class="brand" href="/">Common Indices</a><a href="/contribute">Contribute</a></header>'
    if auth:
        session = (f' data-issuer="{escape(auth.issuer, quote=True)}" data-key="{escape(auth.key, quote=True)}"'
                   f' data-proxy="{escape(getattr(auth, "proxy_url", ""), quote=True)}"')
        assets += login_preloads(auth)
        assets += '<script defer src="/contribute/auth.js"></script><script defer src="/contribute/client.js"></script>'
        header = template("header.html")
        if not canonical:
            header = header.replace('href="/contribute/listings">Community listings', 'href="/contribute">Contribute')
    return f"""<!doctype html>
<html lang="en"{session}><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,follow"><title>{escape(title)} · Common Indices</title>
<link rel="stylesheet" href="/contribute/style.css">{reference}{assets}</head><body>
{header}
<main>{body}<footer><a href="/contribute/terms">Terms &amp; Conditions</a> · <a href="/contribute/notice">Privacy Policy</a> · <a href="/contribute/notice#contact">Contact</a></footer></main></body></html>"""


def policy_page(path, preview):
    """Serve the public documents without loading the sign-in client or accessing the database."""
    terms = path == "/contribute/terms"
    title = "Terms &amp; Conditions" if terms else "Privacy Policy"
    body = template("terms.html" if terms else "notice.html")
    headings = re.findall(r'<section id="([a-z-]+)">\s*<h2>([^<]+)</h2>', body)
    links = "".join(f'<li><a href="#{fragment}">{heading}</a></li>' for fragment, heading in headings)
    contents = f'<ol>{links}</ol>'
    policies = "".join(
        f'<a href="{href}"' + (' aria-current="page"' if path == href else '') + f'>{name}</a>'
        for href, name in (("/contribute/terms", "Terms &amp; Conditions"), ("/contribute/notice", "Privacy Policy")))
    if not terms:
        info = '<p class="test-note">Preview only. Use fictional details. This form saves a test report without sending it to the live service.</p>' if preview else ''
        body = body.replace("<!-- Contact form -->", info + report_form())
    updated, shown = (TERMS_VERSION[:10], "28 December 2026") if terms else ("2026-12-30", "30 December 2026")
    edition = "Preview draft" if preview else "Last updated"
    other = ('<a href="/contribute/notice">Read the Privacy Policy</a>' if terms else
             '<a href="/contribute/terms">Read the Terms &amp; Conditions</a>')
    return f"""<!doctype html>
<html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · Common Indices</title><meta name="robots" content="noindex,follow">
<link rel="icon" href="/mark.svg"><link rel="stylesheet" href="/contribute/style.css"></head>
<body class="policy" id="top">
<a class="skip-policy" href="#document">Skip to {title}</a>
<header><a class="brand" href="/"><img src="/mark.svg" width="25" height="27" alt="">Common Indices</a>
<a class="mobile-contact" href="/contribute/notice#contact">Contact</a>
<nav aria-label="Policies">{policies}</nav></header>
<main class="legal" id="document">
<div class="intro"><p class="version">India <span>·</span> {edition} <span>·</span> <time datetime="{updated}">{shown}</time></p>
<h1>{title}</h1></div>
<aside><nav aria-label="On this page"><strong>On this page</strong>{contents}</nav>
<a class="help" href="/contribute/notice#contact">Report a concern <span aria-hidden="true">↗</span></a></aside>
<details class="mobile-index"><summary>On this page</summary>{contents}</details>
<div class="policy-text">{body}
<footer>{other}<a href="#top">Back to top ↑</a></footer></div>
</main></body></html>"""


def report_form(identity=None):
    if identity is None:
        options = (("privacy", "Personal data, consent or account request"),
                   ("urgent", "Urgent privacy, impersonation or safety concern"),
                   ("rights", "Copyright, licence or attribution"),
                   ("correction", "Correction or removal of a catalogue entry"),
                   ("appeal", "Request a review of a decision"), ("contact", "Contact Common Indices"))
        subject = '<label for="listingRef">Listing number <span>(optional)</span></label><input id="listingRef" name="id" inputmode="numeric" maxlength="16">'
    else:
        options = (("contact", "Identity or email used without permission"),
                   ("unsafe", "Unsafe link or exposed information"), ("rights", "Copyright or other rights"),
                   ("incorrect", "Incorrect information or broken link"))
        subject = f'<input type="hidden" name="id" value="{identity}">'
    choices = "".join(f'<option value="{value}">{label}</option>' for value, label in options)
    return f"""<p>Replies appear in <a href="/requests">My requests</a> in this browser for up to 30 days. Use a private browser profile and keep its site data.</p>
<form action="/contribute/report" method="post">
{subject}<label for="reportReason">Reason</label>
<select id="reportReason" name="reason" required><option value="">Choose a reason</option>{choices}</select>
<label for="reportDetail">Details</label><textarea id="reportDetail" name="detail" required minlength="10"
maxlength="500" rows="4" placeholder="Describe the issue. Leave out credentials and private information."></textarea>
<label for="replyTo">Email for a private reply <span>(optional)</span></label>
<input id="replyTo" type="email" name="reply" maxlength="254" autocomplete="email">
<small>This address is only for your request. It never appears on a listing. <a href="/contribute/notice#contact">How we handle reports</a></small>
<div class="actions"><button class="primary">Send report</button></div></form>"""


def listing_page(item, path, auth=None):
    from citations import markup, references, work

    def section(label, value):
        return f'<h2 class="topic">{label}</h2><p dir="auto">{escape(value)}</p>' if value else ""

    endpoint = ""
    if item.get("endpoint"):
        endpoint = (f'<h2 class="topic">Example request</h2><div class="operation">'
                    f'<b>{escape(item["method"])}</b><code>{escape(item["endpoint"])}</code></div>')
    creator = item.get("display", "")
    role = ("Creator or authorized representative · Self-declared" if item["role"] == "creator"
            else "Shared by a community member")
    email = item["contactEmail"]
    contact = ""
    if valid_email(email):
        contact = f'<a href="mailto:{escape(email, quote=True)}">{escape(email)}</a><small>Email verified at publication.</small>'
    source = item["url"]
    link = ""
    originals = []
    if valid_link(source):
        label = "Read documentation" if item["kind"] == "API" else "Open dataset page"
        link = f'<a class="docs" rel="nofollow ugc noreferrer" href="{escape(source, quote=True)}">{label} ↗</a>'
        originals.append(dict(author=item["provider"], title=item["name"], url=source, kind=item["kind"].lower()))
    credits = references(work(item["name"], path, "record"), originals)
    content = f"""<p id="published" class="notice">Published. You can edit, hide your email or unpublish in <a href="/contribute/mine">My listings</a>.</p>\n<article class="listingCard">
<div class="meta"><span>{escape(item['kind'])}</span><span>{escape(item['access'])}</span></div>
<h1 dir="auto">{escape(item['name'])}</h1><p class="byline">Provided by {escape(item['provider'])}</p>
{section("Who it helps", item["description"])}{section("What you could build", item["build"])}
{endpoint}{section("Dataset ID or DOI", item.get("identifier"))}
{section("Response, coverage and limits", item.get("notes"))}
<div class="actions">{link}{markup(credits, "Cite this listing")}</div>
<div class="credit"><strong>{escape(creator or role)}</strong>{'<small>'+role+'</small>' if creator else ''}
{contact}<small>Community listing · Common Indices does not verify the resource or its creator’s claims.</small></div>
</article><details class="group" id="reportPanel"><summary>Report a problem</summary>
{report_form(item['id'])}</details>
<div class="actions"><a href="/contribute">Add a listing</a><a href="/contribute/mine">Manage my listings</a></div>"""
    return page(item["name"], content, citations=True, canonical=path, auth=auth)


def listing_index(items, next_page, auth=None):
    cards = "".join(
        f'<article class="listingCard"><div class="meta">{escape(item["kind"])} · {escape(item["access"])}</div>'
        f'<h2><a href="/contribute/listing/{item["id"]}">{escape(item["name"])}</a></h2>'
        f'<div class="byline">{escape(item["provider"])}</div><p>{escape(item["description"])}</p></article>'
        for item in items
    ) or """<section class="emptyListings"><h2>No community listings yet</h2>
<p>Share an API or dataset you use. Include a public link, an example and what someone could build with it.</p>
<a class="primary" href="/contribute">Add a listing</a>
<a href="/browse">Browse the full catalog</a></section>"""
    older = f'<div class="actions"><a href="?before={next_page}">Older listings →</a></div>' if next_page else ""
    create = '<div class="actions"><a class="primary" href="/contribute">Add a listing</a></div>' if items else ""
    return page("Community listings", f"""<h1>Community listings</h1>
<p>APIs and datasets shared by creators and other contributors.</p>
{create}{cards}{older}""", auth=auth)


def release_origin(environ, settings):
    host = environ.get("HTTP_HOST", "")
    if settings.get("VERCEL_ENV") == "production":
        return "https://" + host if host in ("commonindices.com", "www.commonindices.com") else None
    allowed = (settings.get("VERCEL_URL"), settings.get("VERCEL_BRANCH_URL"))
    if settings.get("VERCEL_ENV") == "preview" and host and host in allowed:
        return "https://" + host
    return None


def anonymous_public_page(environ, path):
    # The privacy notice contains a private reporting form. The editor, inbox
    # and sign-in flow must also remain entirely outside the analytics boundary.
    if path not in ("/contribute/listings", "/contribute/terms") and not re.fullmatch(
            r"/contribute/listing/[1-9][0-9]{0,15}", path):
        return False
    if environ.get("HTTP_AUTHORIZATION"):
        return False
    for entry in environ.get("HTTP_COOKIE", "").split(";"):
        key, _, value = entry.strip().partition("=")
        if key.startswith(("__session", "__Host-ci-")) or (
                key.startswith("__client_uat") and value not in ("", "0")):
            return False
    return True


class ContributionApp:
    def __init__(self, store, auth, origin, *, preview=False, botid_secret=None):
        self.store, self.auth, self.origin = store, auth, origin
        self.preview = preview
        self.botid_secret = botid_secret

    def _serve(self, environ, method, path, params, origin, *, analytics=False):
        if not origin:
            return error("Open Common Indices to continue.", 403)
        if method not in ("GET", "HEAD", "POST"):
            return error("Use GET or POST.", 405)
        if path == "/agents/verify" or path.startswith("/agents/verify/"):
            from .pilot import serve
            return serve(self, environ, method, path, origin)
        if method == "POST":
            return self._post(environ, path, origin)
        filename = path.removeprefix("/contribute/")
        if filename in FILE_TYPES and path.startswith("/contribute/"):
            return 200, FILE_TYPES[filename] + "; charset=utf-8", template(filename).encode()
        if path in ("/contribute/terms", "/contribute/notice"):
            html = policy_page(path, self.preview)
            return response(instrument(html) if analytics else html)
        if path == "/contribute/status":
            if self.auth and self.auth.configured_for_publication and self.store and self.auth.has_signing_key():
                with self.store.transaction() as db:
                    db("SELECT 1")
                return response({"ready": True})
            return response({"ready": False}, 503)
        if path in EDITOR:
            if self.auth is None or self.store is None:
                return response(page("Contribute", """<h1>Contribute</h1>
<p>Publishing is temporarily unavailable. Please try again later.</p>
<div class="actions"><a href="/contribute/listings">Browse community listings</a><a href="/browse">Browse the catalog</a></div>"""), 503)
            content = template("form.html").replace("$terms", TERMS_VERSION)
            html = Template(template("page.html")).substitute(
                header=template("header.html"),
                preload=login_preloads(self.auth),
                issuer=escape(self.auth.issuer, quote=True), key=escape(self.auth.key, quote=True),
                proxy=escape(getattr(self.auth, "proxy_url", ""), quote=True),
                botid=' data-botid="basic"' if path == "/contribute" and self.botid_secret else "",
                content=content, preview=('<div class="local">Test environment <span>Use fictional listing data</span></div>'
                                          if self.preview else ""))
            return response(html)
        match = re.fullmatch(r"/contribute/(listing|owned|public)/([1-9][0-9]{0,15})", path)
        if path not in READ and not match:
            return error("Page unavailable.", 404)
        if not self.store:
            return error("Community listings are temporarily unavailable.", 503)
        if match and match[1] in ("listing", "public"):
            item = self.store.one(int(match[2]))
            if match[1] == "public":
                return response({"item": item}) if item else error("This listing is unavailable.", 404)
            if not item:
                return response(page("Listing unavailable", '<h1>Listing unavailable</h1><a href="/contribute/listings">Browse community listings</a>'), 404)
            html = listing_page(item, path, self.auth)
            # Never pass the contributor, contact, request example or form fields.
            if analytics and not sensitive(item["name"]):
                html = instrument(html, item["kind"].lower(), f'ci-listing-{item["id"]}', item["name"])
            return response(html)
        before = number(params.get("before")) if "before" in params else FIRST
        if before is None:
            return error("Invalid page cursor.", 400)
        if path == "/contribute/listings":
            html = listing_index(*self.store.page(before), auth=self.auth)
            return response(instrument(html) if analytics else html)
        owner = self._identify(environ, origin)
        if not owner:
            return error("Please sign in again.", 401)
        if path == "/contribute/contact":
            return response({"email": self.auth.verified_email(owner)})
        if match:
            item = self.store.one(int(match[2]), self.owner_key(owner))
            return response({"item": item}) if item else error("This listing is unavailable.", 404)
        items, next_page = self.store.page(before, self.owner_key(owner))
        return response({"items": items, "next": next_page})

    def _identify(self, environ, origin):
        return self.auth.identify(environ.get("HTTP_AUTHORIZATION", ""), origin) if self.auth else None

    def owner_key(self, owner):
        return self.auth.issuer + ":" + owner

    def _post(self, environ, path, origin):
        if path not in WRITE:
            return error("Unknown request.", 404)
        if environ.get("HTTP_ORIGIN") != origin:
            return error("Open Common Indices to submit this form.", 403)
        if environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip() != "application/x-www-form-urlencoded":
            return error("Expected form data.", 415)
        if not self.store:
            return error("The service is temporarily unavailable.", 503)
        try:
            length = int(environ.get("CONTENT_LENGTH") or "0")
            if not 0 < length <= 32_768:
                return error("Check the form size.", 413)
            raw = environ["wsgi.input"].read(length)
            data = read_form(raw.decode("utf-8", errors="strict"))
        except (ValueError, UnicodeError):
            return error("Invalid submission.", 400)
        if path == "/contribute/report":
            return self._report(environ, data)

        owner = self._identify(environ, origin)
        if not owner:
            return error("Please sign in again.", 401)
        if path == "/contribute/check":
            issue = validate_source(data)
            return error(issue, 422) if issue else response({"ok": True})

        if path == "/contribute":
            if not (self.preview or self.auth.configured_for_publication):
                return error("Publication is temporarily unavailable.", 503)
            if self.botid_secret and not valid_proof(
                    self.botid_secret, environ.get("HTTP_X_CI_CONTRIBUTION_PROOF", ""),
                    origin, environ.get("HTTP_AUTHORIZATION", ""), raw):
                return error("Browser verification failed. Reload the page and try publishing again.", 403)
            if data.get("edit") and (not number(data["edit"]) or not number(data.get("revision"))):
                return error("Reload the listing to get its current version.", 400)
            email = self.auth.verified_email(owner) if data.get("contactMode") == "verified" else None
            issue = validate(data, email)
            if issue:
                return error(issue, 422)
            outcome, identity = self.store.publish(self.owner_key(owner), data, email)
            if outcome == "stale":
                return error("This listing changed. Open it again before publishing.", 409)
            if outcome == "missing":
                return error("This listing isn’t in your account.", 404)
            return response({"id": identity}, 201 if outcome == "created" else 200)

        identity = number(data.get("id"))
        if not identity:
            return error("Invalid listing number.", 400)
        changed = self.store.withdraw(self.owner_key(owner), identity, unpublish=path.endswith("/unpublish"))
        return response({"ok": True}) if changed else error("This listing isn’t in your account.", 404)

    def _report(self, environ, data):
        identity = number(data.get("id"))
        reason, detail, reply = data.get("reason"), data.get("detail", ""), data.get("reply", "")
        if data.get("id") and not identity:
            return error("Invalid listing number.", 400)
        if reason not in ("privacy", "rights", "contact", "urgent", "correction", "appeal", "unsafe", "incorrect") or (
                reason in ("unsafe", "incorrect") and not identity):
            return error("Choose a reason.", 422)
        if not 10 <= len(detail) <= 500 or sensitive(detail) or (reply and not valid_email(reply)):
            return error("Provide up to 500 characters without private details and a valid optional reply address.", 422)
        receipt = self.store.report(identity, reason, detail, reply)
        if not receipt:
            return error("This listing is unavailable.", 404)
        if "text/html" in environ.get("HTTP_ACCEPT", ""):
            back = f"/contribute/listing/{identity}" if identity else "/contribute/notice"
            message = ("Saved as a test in this preview. No live report was sent." if self.preview else
                       "We saved your request in our private inbox. Keep this reference for any follow-up.")
            return response(page("Report received", f'<h1>Report received</h1><p>{message}</p>'
                                 f'<p>Reference <strong>{escape(receipt)}</strong></p>'
                                 f'<a href="{back}">Return to Common Indices</a>'))
        return response({"ok": True})

    def __call__(self, environ, start_response):
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = ""
        analytics = False
        try:
            params = read_form(environ.get("QUERY_STRING", ""), max_fields=32)
            path = rewrite_path(environ.get("PATH_INFO", ""), params)
            origin = self.origin(environ)
            if origin == "https://www.commonindices.com" and method in ("GET", "HEAD") and (path in EDITOR or path == "/agents/verify"):
                # Keep OAuth, session storage and draft restoration on one origin.
                query = urlencode({k:v for k,v in params.items() if k in ("edit", "resume", "ci_auth")})
                target = "https://commonindices.com" + path + ("?" + query if query else "")
                start_response("307 Temporary Redirect", [("Location", target), ("Cache-Control", "private, no-store")])
                return [b""]
            analytics = method in ("GET", "HEAD") and anonymous_public_page(environ, path)
            status, mime, body = self._serve(environ, method, path, params, origin, analytics=analytics)
        except (ValueError, UnicodeError):
            status, mime, body = error("Invalid request.", 400)
        except Conflict:
            status, mime, body = error("A listing with this name and source is already published.", 409)
        except Limited as limit:
            status, mime, body = error(str(limit), 429)
        except Exception as problem:
            # Stop on upstream errors without leaking request or database credentials.
            LOG.warning("Contribution service error: %s", type(problem).__name__)
            status, mime, body = error("The service is temporarily unavailable. Please try again.", 503)
        if (path == "/contribute/report" and method == "POST" and status >= 400
                and mime.startswith("application/json") and "text/html" in environ.get("HTTP_ACCEPT", "")):
            # Never echo a complaint, email or rejected credential into the page.
            message = escape(json.loads(body)["error"])
            status, mime, body = response(page("Report not sent", f"""<h1>Report not sent</h1>
<p role="alert">{message}</p>
<p>If a listing is no longer public, leave the listing number blank and identify the page in the details.</p>
<a href="/contribute/notice#contact">Return to the private form</a>"""), status)
        issuer = self.auth.issuer if self.auth else ""
        external = f" {issuer}" if issuer and not getattr(self.auth, "proxy_url", "") else ""
        # Clerk Protect verifies browser registrations with a worker, a frame
        # and connections to its protection hosts on multiple TLS ports.
        protection = " https://*.protect.clerk.com"
        scripts = connections = ""
        if analytics and status == 200 and mime.startswith("text/html") and b"/ci-analytics.js" in body:
            # img-src already permits HTTPS. Keep the original CSP on all other responses.
            scripts = " https://www.googletagmanager.com"
            connections = scripts + " https://*.google-analytics.com https://*.analytics.google.com"
        csp = (f"default-src 'self'; script-src 'self'{external}{protection} https://challenges.cloudflare.com{scripts}; "
               f"style-src 'self' 'unsafe-inline'{external}; img-src 'self' data: https:; "
               f"connect-src 'self'{external}{protection}:* https://clerk-telemetry.com https://challenges.cloudflare.com{connections}; "
               f"frame-src 'self'{external}{protection} https://challenges.cloudflare.com; worker-src 'self' blob:; "
               "frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'")
        headers = [("Content-Type", mime), ("Content-Length", str(len(body))),
                   ("Cache-Control", "private, no-store"), ("X-Robots-Tag", "noindex, follow"),
                   ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "same-origin"),
                   ("Content-Security-Policy", csp)]
        if status == 405:
            headers.append(("Allow", "GET, HEAD, POST"))
        start_response(f"{status} {HTTPStatus(status).phrase}", headers)
        return [b"" if method == "HEAD" else body]


def read_form(raw, max_fields=24):
    if not raw:
        return {}
    if len(raw) > 32768:
        raise ValueError("Request too large")
    fields = parse_qsl(raw, strict_parsing=True, max_num_fields=max_fields,
                       keep_blank_values=True, errors="strict")
    values = {key: value.strip() for key, value in fields}
    if len(values) != len(fields):
        raise ValueError("Duplicate field")
    return values


def rewrite_path(path, params):
    if path.rstrip("/") == "/api/contribute":
        route = params.pop("_ci_route", "")
        identity = params.pop("_ci_id", "")
        if route in ("listing", "owned", "public") and number(identity):
            return f"/contribute/{route}/{identity}"
        if route.startswith("pilot") and not identity:
            from .pilot import ROUTES
            return ROUTES.get(route, "")
        if route == "editor" and not identity:
            return "/contribute"
        if not identity and re.fullmatch(r"[a-z-]+", route):
            return "/contribute/" + route
        return ""
    return path.rstrip("/")


@lru_cache(maxsize=1)
def deployment_app():
    mode = os.getenv("VERCEL_ENV", "")
    key = os.getenv("CLERK_PUBLISHABLE_KEY") or os.getenv("NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY", "")
    secret = os.getenv("CLERK_SECRET_KEY", "")
    dsn = os.getenv("CI_CONTRIBUTOR_DATABASE_URL") or os.getenv("DATABASE_URL", "")
    auth = None
    if key:
        try:
            auth = Clerk(key, secret, development=mode != "production")
        except ValueError:
            LOG.warning("Contributor sign-in is misconfigured")
    uri = urlsplit(dsn) if dsn else None
    from .cases.inbox import Inbox
    from .cases.service import Support
    store = Inbox(dsn) if uri and uri.scheme in ("postgres", "postgresql") and uri.hostname else None
    botid_secret = os.getenv("CI_CONTRIBUTOR_BOTID_SECRET") if mode in ("preview", "production") else None
    app = ContributionApp(store, auth, lambda env: release_origin(env, os.environ),
                          preview=mode == "preview", botid_secret=botid_secret)
    return Support(app, secret, os.getenv("CI_ADMIN_EMAIL",""))
