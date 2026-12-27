"""Server-rendered views for private requests."""
from datetime import datetime, timedelta, timezone
from html import escape as esc
from contributions.web import template
from .inbox import REASONS, STATES, ACTIONS, ref

IST = timezone(timedelta(hours=5,minutes=30))
def when(ts):
    return datetime.fromtimestamp(ts,IST).strftime("%d %b · %H:%M IST")


def frame(title, body, *, mode=""):
    links = [("/admin","Owner inbox")] if mode=="/admin" else [("/requests","My requests"),("/contribute/notice#contact","Contact")]
    nav = "".join(f'<a href="{path}"'+(' aria-current="page"' if mode==path else '')+f'>{text}</a>' for path,text in links)
    script = ''
    if mode=="/admin":
        nav+='<form action="/admin/signout" method="post"><button class="plain">Sign out</button></form>'
        script = '<script src="/contribute/cases/live.js" defer></script>'
    return f"""<!doctype html><html lang="en-IN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow">
<title>{esc(title)} · Common Indices</title><link rel="icon" href="/mark.svg">
<link rel="stylesheet" href="/contribute/cases/design.css">{script}</head>
<body><header><div class="wrap mast"><a class="brand" href="/"><img src="/mark.svg" width="23" height="25" alt="">Common Indices</a>
<nav aria-label="Private requests">{nav}</nav></div></header>
<main class="wrap">
{body}</main><footer class="wrap"><a href="/contribute/notice#contact">Contact Common Indices</a>
<a href="/contribute/notice">Privacy Policy</a><a href="/contribute/terms">Terms &amp; Conditions</a></footer></body></html>"""


def signin(auth, mode="login"):
    google = template("page.html").split('id="googleSignIn">',1)[1].split('</button>',1)[0].strip()
    google = google.replace('Continue with Google','<span id="label">Continue with Google</span>')
    button = f'<button id="google" type="button" class="google">{google}</button>'
    return f"""<!doctype html><html lang="en-IN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow,noarchive">
<title>Admin sign-in · Common Indices</title>
<link rel="icon" href="/mark.svg"><link rel="stylesheet" href="/contribute/cases/design.css">
<script src="/contribute/cases/signin.js" defer></script></head>
<body class="entry" data-admin-login="{mode}" data-issuer="{esc(auth.issuer)}" data-proxy="{esc(auth.proxy)}" data-key="{esc(auth.public)}">
<header><div class="wrap mast"><a class="brand" href="/"><img src="/mark.svg" width="23" height="25" alt="">Common Indices</a>
<span class="muted">Private access</span></div></header>
<main><div class="kicker">Private workspace</div><h1>Admin sign-in</h1>
<p>Use the authorised Google account to manage complaints and data removal requests.</p>
<p id="feedback" role="status" aria-live="polite"></p>
{button}
<noscript>Enable JavaScript to sign in with Google.</noscript>
<div class="fine">Access is restricted to the site owner. This sign-in does not give Common Indices access to your Gmail messages.</div></main>
<footer class="wrap"><a href="/contribute/notice">Privacy Policy</a><a href="/contribute/terms">Terms &amp; Conditions</a></footer>
</body></html>"""


def badge(state):
    return f'<span class="badge {state}">{STATES[state]}</span>'


def alerts(rows, address=None):
    recipient = ("Admin · "+esc(address)) if address else "To owner"
    letters = "".join(f"""<section class="mail">
<div class="row"><div class="kicker">Common Indices · {recipient}</div><time>{when(a["stamp"])}</time></div>
<h2>{esc(a["subject"])}</h2><p>Reference <strong>{ref(a)}</strong></p>
<p>Open your private inbox to review this request. Reply there to keep the conversation in one place.</p>
<a class="button" href="/admin/{a['ticket']}">Review request →</a></section>""" for a in rows)
    return frame("Owner alerts",f"""<a class="back" href="/admin">← Owner inbox</a>
<h1>Owner alerts</h1><p class="lead">A new complaint or follow-up creates one alert, even if the inbox is closed.
Alerts are saved here. Email delivery is off. Open the request for private details.</p>
<div class="letters">{letters or '<p>No alerts yet.</p>'}</div>""",mode="/admin")


def label(row):
    reason = REASONS.get(row["reason"],"General enquiry")
    return "Identity or public contact" if row["reason"]=="contact" and row["listing"] else reason


def inbox(rows, owner, selected, pulse):
    root = "/admin" if owner else "/requests"
    nav = ""
    live = ""
    count = sum(1 for r in rows if r["state"]=="new")
    if owner:
        tabs = {"all":"All",**STATES}
        for key,title in tabs.items():
            n = len(rows) if key=="all" else sum(1 for r in rows if r["state"]==key)
            current = ' aria-current="page"' if key==selected else ''
            nav += f'<a href="/admin?show={key}"{current}>{title} <b>{n}</b></a>'
        nav = f'<nav class="filters" aria-label="Request status">{nav}</nav>'
        live = f"""<div class="row tools"><p class="signal" id="signal" role="status" data-seq="{pulse['seq']}" data-count="{count}">Checking for new requests every 4 seconds</p>
<a href="/admin/alerts">View alerts</a></div>"""
        if selected!="all":
            rows = [r for r in rows if r["state"]==selected]
        title="Owner inbox"
        desc="New complaints and follow-ups appear here. Open a request to review its details and reply."
    else:
        title="My requests"
        desc="Only requests filed in this browser appear here. Access lasts up to 30 days after your last report. Keep this browser’s site data. Your reference alone cannot open a request."
    items = []
    for r in rows:
        detail = f'Community listing #{r["listing"]}' if r['listing'] else "General request"
        urgent = '<b class="urgent">Urgent</b> ' if r["reason"] in ("urgent","unsafe") and r["state"]!="resolved" else ""
        items.append(f"""<a class="item" href="{root}/{r['id']}">
<div><strong>{urgent}{label(r)}</strong><small>{detail} &nbsp; · &nbsp; {ref(r)}</small></div>
{badge(r['state'])}<time>{when(r['updated'])}</time><span class="arrow" aria-hidden="true">→</span></a>""")
    if not items:
        items.append('<div class="empty">No requests in this view.</div>')
    preview=""
    if owner and count:
        preview=f"""<section class="alert"><b>{count} new {'request' if count==1 else 'requests'}</b>
<p>Review the details and confirm the requester’s authority before making a change.</p>
<a href="/admin?show=new">Review new requests →</a></section>"""
    note = ('<p class="muted">This tab refreshes while open. Check back regularly. No automatic emails are sent.</p>' if owner else
            '<a class="button" href="/contribute/notice#contact">Make a request →</a>')
    return frame(title, f"""<h1>{title}</h1><p class="lead">{desc}</p>{live}{preview}{nav}
<div class="rows">{"".join(items)}</div>{note}""",mode=root)


def action_fields(r, action):
    return f"""<input type="hidden" name="version" value="{r['version']}"><input type="hidden" name="action" value="{action}">"""


def review(r, listing):
    if not listing:
        return """<h3>Review the request</h3>
<p>No community listing is linked. Check the page or record and the person’s authority. A reply does not remove data from the catalogue, an account or an external provider.</p>"""
    published = listing['status']=="Published"
    target = f'<a href="/contribute/listing/{r["listing"]}" target="_blank" rel="noopener">View public listing ↗</a>' if published else ""
    controls = ""
    if published and r['state'] in ("review","waiting"):
        options = '<option value="">Choose a change</option>'
        for key,label_text in ACTIONS.items():
            if key=="hide" and not listing["contactEmail"]:
                continue
            options+=f'<option value="{key}">{label_text}</option>'
        controls = f"""<details><summary>Change public visibility</summary>
<p>Hiding the email keeps the listing public. Unpublishing also removes the listing from public view. The private record stays in the database.</p>
<form method="post"><input type="hidden" name="version" value="{r['version']}">
<input type="hidden" name="revision" value="{listing['revision']}">
<label for="change">Listing action</label><select required name="action" id="change">{options}</select>
<label class="check"><input type="checkbox" name="checked" value="yes" required>I checked the entry and the basis for this change.</label>
<button class="secondary">Apply listing change</button></form></details>"""
    contact = "Email shown" if listing["contactEmail"] else "No public email"
    return f"""<h3>Listing #{r['listing']}</h3><strong>{esc(listing['name'])}</strong>
<p>{listing['status']} · {contact}</p>{target}{controls}"""


def message_box(r, owner):
    if owner and r["state"]=="resolved":
        return f"""<form class="composer" method="post">{action_fields(r,'start')}<button class="secondary">Reopen request</button></form>"""
    if owner and r["requester"] is None:
        return f"""<div class="composer"><h2>Earlier report</h2>
<p>This report predates private conversations. No browser can claim it. If a reply address was supplied, verify it before sharing information.</p>
<form method="post">{action_fields(r,'close')}<button>Close earlier report</button></form></div>"""
    if owner:
        title = "Reply to requester"
        prompt = "Explain what you checked, what changed and any next steps."
        button = "Send private reply"
        option = """<label for="outcome">After replying</label><select name="state" id="outcome">
<option value="review">Keep in review</option><option value="waiting">Wait for requester</option>
<option value="resolved">Resolve request</option></select>"""
        extra = """<p class="muted">The requester sees this message in their private thread. Resolving the case alone does not change any listing.</p>"""
        note = f"""<details><summary>Add a private owner note</summary>
<form method="post">{action_fields(r,'note')}<label for="note">Only the owner can see this</label>
<textarea id="note" name="message" required minlength="3" maxlength="2000" rows="3"></textarea>
<button class="secondary">Save private note</button></form></details>"""
    else:
        title = "Follow up"
        button = "Reopen and reply" if r["state"]=="resolved" else "Send follow-up"
        option = note = ""
        prompt = "Add information or ask for a review."
        extra = '<p class="muted">This goes privately to the owner. A follow-up on a resolved request reopens it.</p>'
    return f"""<div class="composer"><h2>{title}</h2>{extra}
<form method="post">{action_fields(r,'reply' if owner else 'followup')}
<label for="message">Message</label>
<textarea id="message" name="message" required minlength="3" maxlength="2000" rows="4" placeholder="{prompt}"></textarea>
<small>Leave out credentials, personal contact details and identity documents.</small>
{option}<button>{button} →</button></form>{note}</div>"""


def thread(data, owner):
    r,events,alerts,listing = data
    root = "/admin" if owner else "/requests"
    back = "Owner inbox" if owner else "My requests"
    title = label(r) if owner else ("Request received" if r["version"]==1 else "Your request")
    author = {"requester":"Requester" if owner else "You", "owner":"Your reply" if owner else "Common Indices",
              "receipt":"Automatic receipt","action":"Listing updated","status":"Status update","note":"Owner note · private"}
    stream = "".join(f"""<div class="event {e['kind']}"><div class="row"><strong>{author[e['kind']]}</strong>
<time>{when(e['stamp'])}</time></div><p dir="auto">{esc(e['message'])}</p></div>""" for e in events)
    contact = ("Email supplied · unverified" if r["reply_to"] else "No reply email · thread only")
    if owner and r['reply_to']:
        contact+=f"<small>{esc(r['reply_to'])}</small>"
    if owner:
        controls=review(r,listing)
        if r["state"]=="new":
            controls+=f"""<form method="post">{action_fields(r,'start')}<button>Start review →</button></form>"""
        controls+= '<p class="muted">Check identity and authority independently before sharing private data. An email address alone is insufficient.</p>'
    else:
        controls="""<h3>Keep this page</h3><p>Bookmark this page and return in this browser. Anyone using this browser profile could read your requests. Clearing site data or expiry of the 30-day access cookie removes access. The reference alone is not a password.</p>
<a href="/requests">View my requests →</a>"""
        if r['listing']:
            controls+=f'<p>Community listing #{r["listing"]}</p>'
    mail = ""
    for a in alerts:
        mail+=f"""<div class="letter"><small>{when(a['stamp'])}</small>
<strong>{esc(a['subject'])}</strong><p>Common Indices · {ref(r)}</p>
<a href="{root}/{r['id']}">Open private request →</a></div>"""
    if not mail:
        mail="<p>Check this private page for updates.</p>"
    pulse='' if owner else f'<div class="muted">Reload this page to check for replies. <a href="{root}/{r["id"]}">Check for updates</a></div>'
    sidebar = f'<section class="decision">{controls}</section>' if owner else ""
    reader_notice = '' if owner else f"<section>{controls}</section>"
    return frame(title, f"""<a class="back" href="{root}">← {back}</a>
<div class="row headline"><h1>{esc(title)}</h1>{badge(r['state'])}</div>
<div class="muted">{ref(r)} &nbsp; · &nbsp; Received {when(r['received'])}</div>
<div class="layout"><div class="exchange"><h2>Private conversation</h2>{pulse}<div class="timeline">{stream}</div></div>
{sidebar}{message_box(r,owner)}
<aside>{reader_notice}
<section><h3>Reply channel</h3><p>{contact}</p><small>Messages stay in the private thread. We do not send automatic emails.</small></section>
<section><h3>{'Owner alerts' if owner else 'Updates'}</h3>{mail}</section></aside></div>""",mode=root)
