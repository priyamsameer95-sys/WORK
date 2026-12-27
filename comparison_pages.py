"""Server-rendered comparisons. New pairs join by catalog ID, legacy pairs by guide ID."""
from datetime import date
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

import citations
import reach_locales
from reach_notes import NOTES
from discovery_pages import BRAND, SITE, esc, head, link, listing

ROOT = Path(__file__).resolve().parent
INDEX = "/directory/guides"
ASSETS = '<link rel="stylesheet" href="/comparison.css"><script defer src="/comparison.js"></script>'
BACK = '<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M21 12H3m7-7-7 7 7 7"/></svg>'
FORWARD = BACK.replace('aria-hidden', 'class="cmp-next" aria-hidden')
SHARE = '<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="m10 14 4-4m-8 1L4 13a5 5 0 0 0 7 7l3-3m4-4 2-2a5 5 0 0 0-7-7l-3 3"/></svg>'
SEARCH = '<svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg>'


def pilot_guides():
    guides = []
    for path in sorted((ROOT/"comparisons").glob("*.json")):
        q = json.loads(path.read_bytes())
        date.fromisoformat(q["date"])
        if (len(q["options"]) != 2 or len({o["id"] for o in q["options"]}) != 2
                or not re.fullmatch(r"[a-z0-9-]+", q["slug"]) or not q["rows"]
                or not all(len(r)==3 and all(isinstance(s,str) and s.strip() for s in r)
                           for r in q["rows"])):
            raise ValueError("Invalid comparison in "+path.name)
        for o in q["options"]:
            ref = urlsplit(o["reference"])
            if ref.scheme != "https" or not ref.hostname or ref.username is not None:
                raise ValueError("Expected HTTPS evidence link in "+path.name)
        guides.append(q)
    return guides


def resolve_guides(questions, items, records, guide_ids=None):
    """Resolve once for human pages, hub links, text guides and citations."""
    if len({q["slug"] for q in questions}) != len(questions):
        raise ValueError("Duplicate comparison URL")
    pages = []
    for guide in questions:
        if len(guide["options"]) != 2 or len({o["id"] for o in guide["options"]}) != 2:
            raise ValueError("Choose two distinct sources for " + guide["slug"])
        options = []
        for raw in guide["options"]:
            key = raw["id"]
            src = records[key] if "rows" in guide else items[key]
            catalog_id = (guide_ids or {}).get(src["canonicalUrl"], src.get("id") or key)
            row = dict(raw, catalog_key=src["kind"]+":"+catalog_id, label=raw.get("label") or src["title"],
                       country=raw.get("country") or src.get("country") or "",
                       reference=raw.get("reference") or src["source"],
                       canonical=urlsplit(src["canonicalUrl"]).path,
                       origin=src, topic=src.get("topic", ""))
            options.append(row)
        pages.append(dict(guide,options=options,topic=guide.get("topic","Field guide"),
                          basis=guide.get("basis","Saved examples")))
    return pages


def citation_feed(pages, items):
    def brief(w):
        return {k:v for k,v in w.items() if k!="formats" and v}
    entries = []
    for q in pages:
        ref = citations.work(q["title"],INDEX+"/"+q["slug"],"comparison",q.get("date"))
        entries.append(dict(brief(ref), id=q["slug"], basis=q["basis"], description=q["answer"],
                            limitation=q["caution"], sources=[
                                dict(brief(citations.source(o["origin"])), reference=o["reference"],
                                     listing=SITE+o["canonical"]) for o in q["options"]]))
    for key, item in items.items():
        ref = citations.work(item["title"],item["canonicalUrl"],"guide")
        entries.append(dict(brief(ref),id=key,description=item["outcome"],limitation=item["caveat"],
                            sources=[brief(citations.source(item))]))
    return {"name":BRAND,"scope":"Comparisons and reviewed guides","entries":entries}


def frame(url,title,description,main,*,entity,article=False):
    parent=("Compare sources", INDEX) if article else ("Directory","/directory")
    metadata=head(url,title,description,entity=entity,parent=parent,
                  article=article,collection=not article)
    if article:
        metadata += citations.meta(title, SITE+url) + reach_locales.alternates(url.rsplit('/',1)[1])
    return f"""<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="same-origin">
{metadata}
<link rel="stylesheet" href="/directory.css">{citations.ASSETS}{ASSETS}
</head><body class="cmp">
<a class="skip" href="#content">Skip to content</a>
<header><a class="brand" href="/"><img src="/mark.svg" width="28" height="30" alt="">{BRAND}</a>
<nav aria-label="Main"><a href="/directory">Directory</a><a href="{INDEX}" aria-current="{'location' if article else 'page'}">API answers</a><a href="/items">Guides</a><a href="/">{SEARCH}Search</a></nav></header>
<main id="content" tabindex="-1">{main}</main>
<footer><nav aria-label="More"><a href="{INDEX}">API answers</a><a href="/directory/sources">Sources and coverage</a>
<a href="/catalog/citations.json">Citations (JSON)</a></nav></footer></body></html>""".encode()


def build_form():
    fields=[]
    for n in (1,2):
        fields.append(f"""<div class="cmp-slot"><label for="cmp-{n}">Source {n}</label>
<div class="cmp-entry">{SEARCH}<input id="cmp-{n}" type="text" role="combobox" aria-controls="hits-{n}" aria-autocomplete="list" aria-expanded="false" placeholder="Find an API or dataset" maxlength="200" autocomplete="off">
<button type="button" class="cmp-clear" aria-label="Clear source {n}" hidden>×</button></div>
<div class="cmp-hits" id="hits-{n}" role="listbox" aria-label="Source {n} suggestions" hidden></div></div>""")
    return f"""<div id="cmp-builder" hidden><form id="cmp-form" role="search" aria-label="Pick two catalog sources">
{fields[0]}<button type="button" id="cmp-swap" aria-label="Swap sources" title="Swap sources">{citations.COMPARE}</button>
{fields[1]}<button type="submit" class="ci-cite ci-solid">Compare {FORWARD}</button>
</form><div id="cmp-feedback" role="status"></div><div id="cmp-output"></div></div>"""


def index_page(pages):
    title="Which data source should I use?"
    description="Choose between similar services using examples, field names and limitations from the source guides."
    answers = []
    for q in pages:
        for option in q["options"]:
            note = NOTES.get(option["id"])
            if note:
                answers.append(f'<li><a href="{esc(option["canonical"])}"><span class="cmp-category">{esc(note[0])}</span>'
                               f'<span><strong>{esc(note[3])}</strong><span class="cmp-pair">{esc(note[1])}</span></span>{FORWARD}</a></li>')
    rows=[]
    for q in pages:
        pair="  /  ".join(o["country"] or o["label"] for o in q["options"])
        tags=" ".join([q["answer"],*(o["origin"]["provider"]+" "+o["label"] for o in q["options"])])
        choices = [dict(key=o["catalog_key"], title=o["origin"]["title"], country=o["country"],
                        provider=citations.source(o["origin"])["author"])
                   for o in q["options"]]
        rows.append(f"""<li data-choices="{esc(json.dumps(choices,ensure_ascii=False))}" data-keywords="{esc(tags)}"><a href="{INDEX}/{q['slug']}">
<span class="cmp-category">{esc(q['topic'])}</span>
<span><strong>{esc(q['title'])}</strong><span class="cmp-pair">{esc(pair)}</span></span>{FORWARD}</a></li>""")
    body=f"""<h1>{title}</h1>
<p class="cmp-lede">Compare two APIs or datasets by coverage, access and format. Open a listing to cite it or credit the provider.</p>
<section id="compare" aria-label="Compare sources">{build_form()}</section>
<div class="cmp-toolbar"><h2>API answers</h2></div>
<ul class="cmp-guides sa-directory">{''.join(answers)}</ul>
<div class="cmp-toolbar"><h2>Field guides <span id="cmp-total">{len(pages)}</span></h2>
<label id="cmp-filter" hidden>{SEARCH}<input type="search" placeholder="Filter guides" aria-label="Filter guides"></label></div>
<ul class="cmp-guides">{''.join(rows)}</ul>
<p id="cmp-empty" role="status" hidden>No guide matches. Try a different place or topic.</p>"""
    return frame(INDEX,title,description,body,entity=listing([(q["title"],INDEX+"/"+q["slug"]) for q in pages]))


def detail(q):
    url=INDEX+"/"+q["slug"]
    options=q["options"]
    refs=citations.references(citations.work(q["title"],url,"comparison",q.get("date")),
                              [citations.source(o["origin"]) for o in options])
    if len(refs)!=3:
        raise ValueError("Each comparison needs two attributable sources: "+url)
    rows=q.get("rows") or [
        ["Best for",*(o["when"] for o in options)],
        ["Access",*(o["origin"].get("access",{}).get("label") or "Check with provider" for o in options)],
        ["Coverage",*(o["origin"].get("coverage") or "See provider" for o in options)]]
    # The guide is about these services. Its publisher is distinct from their providers.
    entity={"@type":"Article","headline":q["title"],"description":q["answer"],
            "author":{"@id":SITE+"/#organization"},"publisher":{"@id":SITE+"/#organization"},
            "citation":list(dict.fromkeys(o["reference"] for o in options)),
            "about":[{"@id":SITE+o["canonical"]+"#entity","name":o["label"]} for o in options]}
    stamp=""
    if q.get("date"):
        day=date.fromisoformat(q["date"])
        stamp=f'<span>Updated <time datetime="{day.isoformat()}">{day.day} {day.strftime("%b %Y")}</time></span>'
        entity["dateModified"]=day.isoformat()
    cols,steps=[],[]
    for i,o in enumerate(options,1):
        sub=o["country"] or ("API" if o["origin"]["kind"]=="api" else "Dataset")
        label=esc(o["label"])
        cols.append(f'<th scope="col"><span>{esc(sub)}</span>{label}</th>')
        example=""
        if o.get("sample"):
            example=f'<pre><code>{esc(o["sample"])}</code></pre><p class="cmp-note">{esc(o["note"])}</p>'
        steps.append(f"""<section><h3>{label}</h3><p>{esc(o["when"])}</p><p>{esc(o["how"])}</p>
{example}<div class="cmp-links">{link(o["canonical"], "View "+o.get("subject",o["label"])+" →","primary")}
{link(o["reference"],"Source reference ↗")}</div></section>""")
    table="".join(f'<tr><th scope="row">{esc(k)}</th><td>{esc(a)}</td><td>{esc(b)}</td></tr>' for k,a,b in rows)
    credits="".join(f'<td><button hidden type="button" data-cite="{i}" class="ci-cite" aria-label="Cite {esc(o["label"])}">{citations.QUOTE}Cite source</button></td>' for i,o in enumerate(options,1))
    basis = "Based on documentation" if q["basis"]=="Documentation" else q["basis"]
    main=f"""<div class="cmp-trail"><a href="{INDEX}">{BACK}All answers</a><span>/</span>{esc(q['topic'])} {reach_locales.language_link(q['slug'])}</div>
<h1>{esc(q["title"])}</h1><p class="cmp-answer">{esc(q["answer"])}</p>
<div class="cmp-by"><div><strong>{BRAND}</strong>{stamp}<span>{esc(basis)}</span></div>
<div class="ci-controls">{citations.markup(refs,"Cite this comparison",primary=True)}
<button type="button" class="ci-cite" data-share hidden>{SHARE}Copy link</button></div></div>
<div class="cmp-sheet" id="comparison"><table aria-label="Side by side comparison">
<thead><tr><th scope="col">At a glance</th>{''.join(cols)}</tr></thead><tbody>{table}</tbody>
<tfoot><tr><th scope="row">Original sources</th>{credits}</tr></tfoot></table></div>
<aside class="cmp-warning" id="limitations"><h2>What to check</h2><p>{esc(q["caution"])}</p></aside>
<h2 id="sources">Working with the sources</h2><div class="cmp-methods">{''.join(steps)}</div>
<div class="cmp-end"><a href="{INDEX}">{BACK}Compare other sources</a>
<button type="button" class="ci-cite" data-cite="0" hidden>{citations.QUOTE}Cite this comparison</button></div>"""
    return frame(url,q["title"],q["answer"],main,entity=entity,article=True)
