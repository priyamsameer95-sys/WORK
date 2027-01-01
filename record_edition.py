"""Render the shared record layout around the catalogue's server-generated content.

The existing renderers own provider filtering, indexation decisions, language
markup, citation payloads and schema. In particular, never reintroduce a source
URL that the renderer has excluded from a preview.
"""
from html import escape, unescape
import json
import re
from urllib.parse import quote, urlsplit

import citations
from catalog_facts import facts
from catalog_guidance import clean_source
from platform_edition import ASSETS, render_browse, render_platform
from search_evidence import GUIDES as _GUIDES


_STYLE = '<link rel="stylesheet" href="/record-edition.css">'
_PLUG = ('<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" '
         'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
         '<path d="M8 3v5m8-5v5M6 8h12v4a6 6 0 0 1-12 0V8m6 10v1a3 3 0 0 1-3 3H7"/></svg>')
_UNKNOWN = "Unverified · check publisher"


def _notes(row, values, note):
    access = values.get("auth") or "Check access with the provider"
    period = "Observation period unconfirmed."
    if values.get("coverage_start") and values.get("coverage_end"):
        period = values["coverage_start"] + " – " + values["coverage_end"]
    license_name = values.get("license")
    reuse = "Listed license · " + license_name if license_name else "Check the source for reuse terms."
    if note:
        access, period = note[2:]
        reuse = license_name or "Check reuse terms with the provider."
    elif row.get("maintenance") == "unmaintained":
        access = "This service is no longer maintained. Check the source before use."
    elif row.get("catalog_key") == "archive":
        access = "The DOI leads to the source record. Check file access there."
        period = "Confirm the edition and observation dates on the source record."
    elif row.get("catalog_key") == "hub":
        access = "Public listing. Check the repository for file access."
        period = "Check the dataset card for collection dates and splits."
    if not access.endswith((".", "!", "?")):
        access += "."
    details = "".join(f'<dt>{label}</dt><dd dir="auto">{escape(text)}</dd>'
                      for label, text in (("Access", access), ("Coverage", period), ("Reuse", reuse)))
    return (f'<p class="ci-record-restriction">{escape(access)}</p>'
            '<details class="decision-notes"><summary>Access, dates and reuse notes</summary>'
            f'<dl class="record-notes">{details}</dl></details>')


def _ai_link(row):
    title = row["title"]
    return (f'<a class="ci-record-ai" href="/agents?source={quote(title, safe="")}" data-use-ai '
            f'data-ai-title="{escape(title)}" data-ai-provider="{escape(row.get("provider") or "")}" '
            f'data-ai-id="{escape(row["id"])}">{_PLUG}Use with AI</a>')


def _link(href, label, action, primary=False):
    style = ' class="primary"' if primary else ""
    return f'<a href="{escape(href)}"{style} data-ci-action="{action}">{escape(label)}</a>'


def _actions(row, tools, note, guide):
    """Use only links already approved by the page generator."""
    interactive = re.search(r'href="(/#view=[^"]+)"', tools)
    source = re.search(r'href="(https?://[^"]+)"', tools)
    provider = clean_source(unescape(source[1])) if source else ""
    base = unescape(interactive[1]) if interactive else ""
    primary, label = provider, "Open API reference" if row["kind"] == "api" else "Open dataset"
    secondary = "Open interactive guide" if guide else "View dataset details"
    if guide and note:
        task, label = note[:2]
        if task and any(x["key"] == task for x in guide["tasks"]):
            primary = base.replace("&from=", "&task=" + quote(task, safe="") + "&from=")
    elif row.get("maintenance") == "unmaintained":
        label = "Open repository"
    elif row["kind"] == "api":
        secondary = "View request details" if row.get("endpoint") else "View API details"
        keyless = (guide or {}).get("access", {}).get("label") if guide else row.get("access")
        if row.get("previewControls") or (row.get("endpoint") and keyless in ("No API key required", "No key")):
            primary = base.replace("&from=", "&section=request&from=")
            label = "Edit preview inputs" if row.get("previewControls") else "Inspect request"
    elif row.get("catalog_key") == "archive":
        label = "Follow DOI"
    elif row.get("catalog_key") == "hub":
        label, secondary = "Open on Hugging Face", "View file details"
    elif row.get("catalog_key") == "bris":
        label = "Open API explorer"
    if "Open provider page" in tools:
        primary, label = provider, "Open provider page"
    if not primary:
        primary, label = base, "Open interactive details"
    original = "open_original_source"
    action = original if primary == provider else "open_interactive"
    main = _link(primary, label, action, True) if primary else ""
    source_link = ""
    if provider and provider != primary:
        publisher = note or row.get("specification") or row.get("id") == "in-reclaim-cpi"
        source_link = _link(provider, "Open publisher source ↗" if publisher else "Open source ↗", original)
    elif not provider and "Provider link unavailable." in tools:
        source_link = '<span class="note">Provider link unavailable.</span>'
    more = _link(base, secondary, "open_interactive") if base and base != primary else ""
    metadata = re.search(r'<a href="[^"]+">JSON metadata</a>', tools)
    return main, source_link, more, metadata[0] if metadata else "", provider


def _evidence(row, values, provider, note):
    status, time = values.get("source_status"), values.get("last_checked_at")
    health = ""
    check = "No current check recorded"
    if time and status:
        scope = values.get("check_scope", "source").replace("_", " ")
        check = f"{scope} · {status} · {time}"
        health = ("Check expired" if status == "stale" else status.replace("_", " ").capitalize()) + " · " + time[:10]
    evidence = "Unverified"
    if values.get("last_verified_at"):
        evidence = "Observed"
    elif clean_source(row.get("specification")):
        evidence = "Spec-backed"
    details = [("Provider", row.get("provider")), ("Coverage", row.get("country")),
               ("Identifier", row.get("identifier") or row["id"]), ("Evidence", evidence), ("Health", health)]
    fields = "".join(f'<div><dt>{key}</dt><dd dir="auto">{escape(value)}</dd></div>'
                     for key, value in details if value)
    category = "Dataset" if row["kind"] == "dataset" else "API"
    host = urlsplit(provider).hostname or ""
    name = row.get("catalog") if category == "Dataset" else host
    if row.get("catalog_key") == "hub" or host == "github.com":
        credit = ["Repository", category, "Hosted on " + (name or host)]
    elif note or row.get("id") == "in-reclaim-cpi" or row.get("catalog_key") in ("act", "bris") or (
            row.get("provider") == "MoSPI" and host == "esankhyiki.mospi.gov.in"):
        credit = ["Original publisher", category, name if name != row.get("provider") else ""]
    else:
        credit = ["Catalog listing", category, "Listed in " + name if name else ""]
    if row.get("catalog_key") == "archive" and row.get("identifier"):
        credit.append("DOI " + row["identifier"])
    access = {"No API key required": "Keyless public", "No key": "Keyless public",
              "Keyless index": "Keyless metadata", "Free API key": "API key",
              "API key required": "API key"}.get(values.get("auth"), values.get("auth"))
    dates = [values[key] for key in ("coverage_start", "coverage_end") if key in values]
    license_name = values.get("license")
    if license_name == "CC BY 4.0":
        license_name = "CC-BY-4.0"
    rows = [("Publisher", row.get("provider")), ("Observations", " – ".join(dates)),
            ("License", license_name), ("Access", access), ("Source health", health)]
    strip = ""
    for key, value in rows:
        text = escape(value or _UNKNOWN)
        badge = f"<small>{evidence}</small>" if key == "Publisher" else ""
        strip += f'<div><dt>{key}</dt><dd title="{text}" dir="auto">{text}</dd>{badge}</div>'
    label = escape(" · ".join(filter(None, credit)))
    if row.get("maintenance") == "unmaintained":
        label += ' · <strong class="retired">Unmaintained</strong>'
    if values.get("format"):
        label += " · " + escape(values["format"].upper())
    code = ""
    if row.get("catalog_key") == "hub" and row.get("identifier"):
        code = f'<code dir="ltr" class="record-id">{escape(row["identifier"])}</code>'
    return (fields, f'<details class="ci-record-more-facts"><summary>Evidence and attribution</summary>'
            f'<p class="record-credit">{label}</p>{code}<dl class="decision-strip">{strip}</dl></details>',
            f'<dt>Last source check</dt><dd dir="auto">{escape(check)}</dd>')


def _copy_controls(row, cite):
    identity = ("api_" if row["kind"] == "api" else "ds_") + row["id"]
    rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
           "params": {"name": "get_record_details", "arguments": {"id": identity}}}
    payload = escape(json.dumps(rpc, separators=(",", ":")))
    target = "1" if "<strong>Original source</strong>" in cite else "0"
    button = f'<button class="ci-cite" type="button" data-cite="{target}"'
    buttons = (f'<button type="button" class="ci-cite" data-copy-mcp="{payload}" hidden>Copy MCP call</button>'
               f'{button} hidden>{citations.QUOTE}Copy citation</button>' + cite)
    help_text = ('<details class="cite-help"><summary>Citation formats</summary>'
                 '<p>Choose the original source for the data or the Common Indices listing for discovery. '
                 'Check the publisher’s attribution requirements before sharing.</p>'
                 f'{button} data-prefer="markdown" hidden>Markdown</button> '
                 f'{button} data-prefer="bibtex" hidden>BibTeX</button></details>')
    return buttons, help_text


def render_record(body: bytes, record: dict, guide=None) -> bytes:
    """Compose only complete, instrumented HTML. Keep the base template usable on layout drift."""
    if b'ci-record-hero' in body or b'<div class="ci-controls">' not in body:
        return body
    if guide:
        body = render_platform("guide/" + guide["stableId"] + ".html", body)
    else:
        body = render_browse(body)
    text = body.decode("utf-8")
    start = text.find("<h1")
    end = text.find("</main>", start)
    if start < 0 or end < 0:
        return body
    content = text[start:end]
    controls = re.search(r'<div class="ci-controls">(.+?</script>)(.*?)</div>', content, re.S)
    if not controls:
        return body
    cite, compare = controls.groups()
    content = content[:controls.start()] + content[controls.end():]
    tools = re.search(r'<div class="(?:actions|tools)">(.*?)</div>', content, re.S)
    if not tools:
        return body
    before, after = content[:tools.start()], content[tools.end():]
    row = {**record, **(guide or {})}
    note = _GUIDES.get(guide["stableId"]) if guide else None
    values = facts(row)
    label = "API" if row["kind"] == "api" else "Dataset"
    provider = row.get("provider") or ""
    context = [label, provider if provider.casefold() != row["title"].casefold() else row.get("country")]
    if row.get("identifier"):
        context.append(row["identifier"])
    title = before.strip()
    paragraphs = ""
    if guide:
        heading, _, rest = before.partition("</h1>")
        outcome, _, rest = rest.partition("</h2>")
        title = heading + "</h1><p>" + outcome.rsplit("<h2>", 1)[-1] + "</p>"
        paragraphs, _, fields = rest.partition('<dl class="catalog-facts">')
        fields = '<dl class="catalog-facts">' + fields
        extra = after
    else:
        fields = after.rstrip()
        extra = "<h2>Catalogue entry</h2>"
    primary, source, more, metadata, href = _actions(row, tools[1], note, guide)
    info, strip, check = _evidence(row, values, href, note)
    fields = fields.replace("</dl>", check + "</dl>", 1)
    hero = (f'<header class="ci-record-hero" data-art-topic="{escape(row.get("topic") or "")}">'
            f'<p class="ci-record-meta" dir="auto">{escape(" · ".join(filter(None, context)))}</p>'
            + title + _notes(row, values, note) + '<div class="actions ci-record-actions">'
            + primary + _ai_link(row) + '</div></header>' + paragraphs)
    buttons, help_text = _copy_controls(row, cite)
    panel = ('<aside class="ci-record-source" aria-labelledby="record-source-heading">'
             '<h2 id="record-source-heading">Source details</h2><dl class="ci-record-facts">' + info
             + '</dl><div class="actions record-open">' + source + buttons + '</div>'
             + '<div class="actions record-more">' + more + compare + metadata + '</div>'
             + help_text + strip + '</aside>')
    detail = '<details class="ci-record-fields"><summary>Record fields and references</summary>' + fields + '</details>'
    if row["kind"] == "dataset" and not guide:
        layout = '<div class="ci-record-evidence ci-record-metadata">' + panel + detail + '</div>'
    else:
        layout = '<div class="ci-record-evidence"><section class="ci-record-main">' + extra + detail + '</section>' + panel + '</div>'
    head = text[:start]
    if guide:
        head = head.replace("<style>", '<link rel="stylesheet" href="/directory.css"><style>', 1)
        head = head.replace("<style>\n.catalog-facts", _STYLE + "<style>\n.catalog-facts", 1)
    else:
        head = head.replace(ASSETS, ASSETS + _STYLE, 1)
    return (head + hero + ('\n' if not guide else '') + '<div class="record-decision">' + layout
            + '</div>' + ('' if guide else '\n') + text[end:]).encode("utf-8")
