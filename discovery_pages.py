"""Server-rendered discovery pages. HTML and structured data share the same facts."""
import citations
import reach_notes
import catalog_guidance
from catalog_facts import dataset_summary, details_entity, facts
import hashlib
import html
import json
import re
import unicodedata
from collections import Counter
from urllib.parse import quote, urlsplit

SITE = "https://commonindices.com"
BRAND = "Common Indices"
DIRECTORY = "/directory"
MANIFEST = "/catalog/index.json"
SOURCES = "/directory/sources"
GH = "https://github.com/priyamsameer95-sys/WORK"
HOME = ("Public API & Dataset Search Engine | "+BRAND,
        "Find public APIs and datasets by topic, country or provider. Compare access requirements, read examples and test supported requests in your browser.")


def esc(value):
    return html.escape(str(value), quote=True)


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def as_json(value):
    return compact(value).encode("utf-8")


def clip(text, size=168):
    text = " ".join(text.split())
    if len(text) <= size:
        return text
    return (text[:size-1].rsplit(" ",1)[0] or text[:size-1]).rstrip(" ,.;") + "…"


def slug(text):
    t = unicodedata.normalize("NFKD", text).encode("ascii","ignore").decode().lower()
    return re.sub("[^a-z0-9]+", "-", t).strip("-") or hashlib.sha256(text.encode()).hexdigest()[:16]


def stable_key(record):
    key = record["id"]
    if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,90}", key):
        return key
    return slug(key)[:53].rstrip("-") + "-" + hashlib.sha256(key.encode()).hexdigest()[:12]


_HANGUL_SYLLABLES = r"[\u1100-\u11ff\u3130-\u318f\ua960-\ua97f\uac00-\ud7ff]"
_HANGUL = re.compile(_HANGUL_SYLLABLES)
_KO_RUN = re.compile(rf"{_HANGUL_SYLLABLES}+(?:[ ,·._-]+{_HANGUL_SYLLABLES}+)*")


def prose(text):
    """Keep surrounding English and literal identifiers in their original language."""
    return _KO_RUN.sub(lambda m: '<span lang="ko">'+m[0]+'</span>', esc(text))


def label_text(value):
    raw = str(value)
    if not _HANGUL.search(raw):
        return "", esc(raw)
    if any(ch.isalpha() and not _HANGUL.fullmatch(ch) for ch in raw):
        return "", prose(raw)
    return ' lang="ko"', esc(raw)


def link(url, text, cls="", *, note=None, original_source=False):
    if not (url.startswith("/") and not url.startswith("//") or
            url.startswith(("https://","http://")) and urlsplit(url).hostname):
        return esc(text)
    attrs=' class="'+cls+'"' if cls else ''
    if original_source:
        attrs+=' data-ci-action="open_original_source"'
    lang, body = label_text(text)
    if note is None:
        return '<a href="'+esc(url)+'"'+attrs+lang+'>'+body+'</a>'
    title=f'<span class="row-title" dir="auto"{lang}>{body}</span>'
    hint = ""
    if note:
        lang, body = label_text(note)
        hint = f' <span class="row-note" dir="auto"{lang}>{body}</span>'
    return f'<a href="{esc(url)}"{attrs}>{title}{hint}</a>'


def breadcrumbs(path, title, parent):
    if path == "/":
        return []
    entries = [("Home","/")]
    if path != DIRECTORY:
        entries.append(("Directory",DIRECTORY))
    if parent and parent[1] not in (path,DIRECTORY):
        entries.append(parent)
    return entries+[(title,path)]


def head(path, title, summary, *, entity=None, parent=None, alternate=None,
         website=False, collection=False, article=False, page_title=None,
         meta_description=None, language="en", guidance=None,
         robots="index,follow,max-image-preview:large,max-snippet:-1"):
    url = SITE+path
    kind = "CollectionPage" if collection else "WebPage"
    graph = [{"@type":"Organization","@id":SITE+"/#organization","name":BRAND,
              "url":SITE+"/","logo":SITE+"/mark.svg"},
             {"@type":"WebSite","@id":SITE+"/#site","url":SITE+"/","name":BRAND,
              "publisher":{"@id":SITE+"/#organization"},"inLanguage":"en"}]
    page = {"@type":kind,"@id":url+"#page","url":url,"name":title,"description":summary,
            "isPartOf":{"@id":SITE+"/#site"},"inLanguage":language}
    note = reach_notes.NOTES.get(entity.get("identifier")) if entity and entity.get("@type")=="WebAPI" else None
    if note and path.startswith(("/record/api/","/directory/apis/")):
        page["hasPart"] = {"@type":"WebPageElement", "@id":url+"#answer", "name":note[3],
                           "text":note[4], "isBasedOn":note[8],
                           "author":{"@id":SITE+"/#organization"}}
    elif guidance:
        page["hasPart"] = {"@type":"WebPageElement", "@id":url+"#answer", "name":guidance["question"],
                           "text":guidance["answer"], "author":{"@id":SITE+"/#organization"}}
        if guidance.get("source"):
            page["hasPart"]["isBasedOn"] = guidance["source"]
    if entity:
        graph.append(dict(entity, **{"@id":url+"#entity","url":url}))
        page["mainEntity"]={"@id":url+"#entity"}
    crumbs = breadcrumbs(path,title,parent)
    if crumbs:
        graph.append({"@type":"BreadcrumbList","@id":url+"#breadcrumbs","itemListElement":[
            {"@type":"ListItem","position":i,"name":label,"item":SITE+loc}
            for i,(label,loc) in enumerate(crumbs,1)]})
        page["breadcrumb"]={"@id":url+"#breadcrumbs"}
    graph.append(page)
    # Escaping only the JSON delimiters with HTML entities breaks JSON parsers.
    schema = compact({"@context":"https://schema.org","@graph":graph}).replace(
        "<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    title_tag = title if website else (page_title or title)+" · "+BRAND
    desc = clip(meta_description if meta_description is not None else summary,185)
    tags = [
        f"<title>{esc(title_tag)}</title>",
        f'<meta name="description" content="{esc(desc)}">',
        f'<meta name="robots" content="{esc(robots)}">',
        f'<link rel="canonical" href="{esc(url)}">',
        '<link rel="icon" type="image/svg+xml" href="/mark.svg">',
        '<link rel="service-desc" type="application/json" href="/openapi.json">',
        '<link rel="sitemap" type="application/xml" href="/sitemap.xml">',
        '<link rel="collection" type="application/json" href="'+MANIFEST+'">',
        '<meta property="og:type" content="'+("article" if article else "website")+'">',
        f'<meta property="og:site_name" content="{BRAND}">',
        f'<meta property="og:title" content="{esc(title_tag)}">',
        f'<meta property="og:url" content="{esc(url)}">',
        f'<meta property="og:description" content="{esc(desc)}">',
        '<meta name="twitter:card" content="summary">',
        f'<meta name="twitter:title" content="{esc(title_tag)}">',
        f'<meta name="twitter:description" content="{esc(desc)}">',
        f'<script type="application/ld+json">{schema}</script>',
    ]
    if alternate:
        tags.append(f'<link rel="alternate" type="application/json" href="{esc(SITE+alternate)}">')
    return "\n".join(tags)


def enhance(doc, path, title, summary, **kwargs):
    """Keep existing interactive markup and canonicalize the original guides."""
    header, rest = doc.split("</head>",1)
    header,n = re.subn(r"<title>[^<]*</title>", "", header, count=1)
    assert n == 1
    header = re.sub(r'<link rel="(?:canonical|icon|alternate)"[^>]*>', "", header)
    header += head(path,title,summary,**kwargs)
    return header+"</head>"+rest


def home(doc):
    doc = enhance(doc,"/",*HOME,website=True,alternate=MANIFEST,
                  entity={"@type":"DataCatalog","name":BRAND,
                          "description":HOME[1],"provider":{"@id":SITE+"/#organization"}})
    # Compare belongs with the results. Keep the starting screen for search.
    start = doc.index('<nav class="result-tools" aria-label="Page tools">')
    end = doc.index('</a>', start) + 4
    doc = doc[:end] + '<a class="compare-entry" href="/directory/guides#compare">Compare</a>' + doc[end:]
    doc = doc.replace('class="home-nav" aria-label="Contributions"', 'class="home-nav" aria-label="Main"')
    doc = doc.replace('<nav aria-label="About Common Indices">',
                      '<nav aria-label="About Common Indices">'
                      '<a class="directory-link" href="/directory/apis">API directory</a>'
                      '<a class="directory-link" href="/directory/datasets">Dataset search</a>', 1)
    doc = doc.replace('</head>', """<style>
.home-footer .policy-link{display:inline-flex;align-items:center;justify-content:center;min-height:44px;color:inherit;text-decoration:none}
.home-footer .policy-link:focus-visible{text-decoration:underline;text-underline-offset:4px}
@media(max-width:560px){body.start .home-footer nav{grid-template-columns:auto auto;column-gap:18px;justify-items:center}}
@media(max-width:365px){body.start #q::placeholder{font-size:14px}}
.source-actions{position:relative;z-index:3;display:inline-flex;align-items:center;gap:16px;flex:none}
.source-actions a{display:inline-flex;align-items:center;color:var(--ci-ink);min-height:42px;font:550 14px/1.35 var(--ci-body);text-decoration:underline;text-underline-offset:4px;text-decoration-color:#a1a8ad}
.source-actions a:hover,.source-actions a:focus-visible{text-decoration-color:currentColor}
#results .rc-foot:has(.source-actions){flex-wrap:wrap}
#detail .above:has(.source-actions){flex-wrap:wrap;gap:6px 18px}
@media(max-width:720px){.source-actions{gap:12px}.source-actions a{font-size:13px}}
</style></head>""", 1)
    return doc


def fact_block(record, related, topic_url):
    values = facts(record)
    rows = []

    def add(label, markup):
        if markup:
            rows.append(f'<dt>{label}</dt><dd dir="auto">{markup}</dd>')

    source = values.get("source_url")
    provider = values.get("provider")
    citation = catalog_guidance.citation_evidence(record)
    if source:
        add("Source", link(source, citation.get("source_label") or provider or urlsplit(source).hostname,
                           original_source=True))
    elif provider:
        add("Published by", prose(provider))
    evidence = [link(ref["url"], ref["label"]) for ref in citation.get("source_references", [])]
    if note := citation.get("source_note"):
        evidence.append(prose(note))
    if evidence:
        add("Source evidence", "<br>".join(evidence))
    topic = values.get("topic")
    if topic:
        add("Topic", link(topic_url, topic) if topic_url else prose(topic))
    for label, key in (("Status", "status"), ("Last updated", "updated_at"),
                       ("Source record date", "record_date"), ("Catalog snapshot", "snapshot"),
                       ("Example verified", "verified")):
        if key in values:
            add(label, esc(values[key]))
        elif key == "updated_at":
            add(label, "Not reported")
    add("Access", prose(values.get("auth", "Check with the provider")))
    add("Pricing", prose(values.get("pricing", "Check with the provider")))
    add("Format", prose(values.get("format", "Check with the provider")))
    if "protocol" in values:
        add("Protocol", prose(values["protocol"]))
    license_name = values.get("license", "Not reported")
    license_link = values.get("license_url") or catalog_guidance.clean_source(license_name)
    add("Reported license", link(license_link, license_name) if license_link else prose(license_name))
    alternatives = []
    for other in related[:2]:
        kind = "API" if other["kind"] == "api" else "Dataset"
        label = clip(other["title"], 70) + " · " + kind
        if other.get("provider"):
            label += " " + clip(other["provider"], 45)
        alternatives.append(link(other["path"], label))
    add("Related sources", "<br>".join(alternatives))
    return '<dl class="catalog-facts">' + "".join(rows) + "</dl>"


_GUIDE_FACT_STYLE = """<style>
.catalog-facts{display:grid;grid-template-columns:minmax(8rem,28%) minmax(0,1fr);font-size:.9375rem}
.catalog-facts dt,.catalog-facts dd{margin:0;padding:.3rem 0;border-top:1px solid var(--ci-hair)}
.catalog-facts dt{color:var(--ci-mute)}
@media(max-width:540px){.catalog-facts{display:block}.catalog-facts dd{border:0;padding-top:0}}
</style>"""


def guide(doc, item, *, record_id=None, record=None, related=(), topic_url=None):
    desc = " ".join((item["outcome"].rstrip(".")+".",item["audience"],item["caveat"]))
    row = {**(record or {}), **item, "description": desc, "id": item["stableId"]}
    entity = details_entity(row)
    if item["stableId"]=="community-1963":
        entity["provider"]={"@type":"Person","name":item["provider"]}
    body = enhance(doc,item["canonicalUrl"],item["title"],desc,entity=entity,
                   alternate=item["metadataUrl"],parent=("Reviewed guides","/items"))
    body = body.replace('<div class="tools">', fact_block(row, related, topic_url)+'<div class="tools">', 1)
    body = body.replace("</head>",_GUIDE_FACT_STYLE+citations.ASSETS+citations.meta(item["title"],SITE+item["canonicalUrl"])+"</head>",1)
    body = body.replace("</h1>", "</h1>" + citations.record_controls(dict(row,id=record_id or row["id"]),guide=True), 1)
    return body.replace("</footer>",'<a href="/directory">Directory</a><a href="/directory/guides">Compare sources</a></footer>')


def listing(rows):
    return {"@type":"ItemList","numberOfItems":len(rows),"itemListElement":[
        {"@type":"ListItem","position":i,"name":name,"url":SITE+path}
        for i,(name,path) in enumerate(rows,1)]}


def directory_page(path,title,summary,content, *, parent=None, decision=None, **opts):
    if decision:
        opts["robots"] = decision.robots_meta
    trail = breadcrumbs(path,title,parent)[:-1]
    meta = head(path,title,summary,parent=parent,**opts)
    nav = ' <span aria-hidden="true">/</span> '.join(link(url,name) for name,url in trail)
    notice = ""
    if decision:
        nav += ' <span aria-hidden="true">/</span> <span aria-current="page" dir="auto">'+prose(title)+'</span>'
        if decision.action == "noindex":
            notice = ('<aside aria-label="Record status" class="metadata-notice" '
                      'style="box-sizing:border-box;min-height:44px;padding:10px 14px;background:#fff3cb;color:#322803;'
                      'font-size:14px;border-left:3px solid #805e00">'
                      '<strong>Metadata only.</strong> Verify availability and access with the provider.</aside>')
            if decision.allow_review:
                notice = notice.removesuffix('</aside>') + (
                    f' <form method="post" action="/review/enrich{esc(path)}" style="display:inline">'
                    '<button type="submit">Flag for enrichment</button></form></aside>')
    if 'id="ci-references"' in content:
        # Bibliographic tools should cite this catalog entry. Keep the
        # provider as the creator of the underlying Dataset or WebAPI.
        meta += citations.ASSETS + citations.meta(title+" [Catalog record]", SITE+path)
    title_lang, title_body = label_text(title)
    return f"""<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="same-origin">
{meta}
<link rel="stylesheet" href="/directory.css"></head><body>
<a class="skip" href="#content">Skip to content</a>
<header><a class="brand" href="/"><img src="/mark.svg" width="28" height="30" alt="">{BRAND}</a>
<nav aria-label="Main"><a href="/directory/guides">API answers</a><a href="/items">Guides</a><a href="/">Search</a></nav></header>
<main id="content" tabindex="-1">
<nav aria-label="Breadcrumb">{nav}</nav>{notice}
<h1 dir="auto"{title_lang}>{title_body}</h1><p class="summary" dir="auto">{prose(summary)}</p>
{content}
</main>
<footer><nav aria-label="More"><a href="/directory">Directory</a><a href="/directory/sources">Sources and coverage</a>
<a href="/catalog/index.json">Catalog JSON</a><a href="{GH}/issues/new" rel="noreferrer">Report an issue</a></nav></footer>
</body></html>""".encode()


def section(title,content,anchor=""):
    attrs = f' id="{esc(anchor)}" tabindex="-1"' if anchor else ""
    return f"\n<section>\n<h2{attrs}>{esc(title)}</h2>\n{content}\n</section>\n" if content else ""


def links(rows):
    return '<ul class="rows">\n'+"".join(
        '<li>'+link(path,title,"row",note=note or "")+'</li>\n'
        for title,path,note in rows)+'</ul>' if rows else ""


def record_links(records, context=None, ambiguous_titles=frozenset()):
    """Name each link independently, including collisions across API and dataset sections."""
    group = context or records
    titles = Counter(r["title"].casefold() for r in group)
    providers = Counter((r["title"].casefold(),r.get("provider")) for r in group)
    kinds = Counter((r["title"].casefold(),r.get("provider"),r["kind"]) for r in group)
    rows = []
    for r in records:
        title, provider = r["title"], r.get("provider")
        key = title.casefold()
        kind_shown = False
        note = clip(provider or r.get("description", ""),85)
        if titles[key]>1:
            if provider and provider.casefold() not in key:
                title+=" · "+provider
            if providers[key,provider]>1 or not provider:
                title+=" · "+("API" if r["kind"]=="api" else "Dataset")
                kind_shown = True
            if kinds[key,provider,r["kind"]]>1:
                title+=" · "+r["id"]
            note=""
        elif provider and provider.casefold() in key:
            note=""
        if (key,(provider or "").casefold()) in ambiguous_titles and not kind_shown:
            title+=" · "+("API" if r["kind"]=="api" else "Dataset")
        rows.append((title,r["path"],note))
    return links(rows)


def preview_fields(controls):
    def field(control):
        label = control.get("label") or control["name"]
        term = esc(label)
        if label != control["name"]:
            term += '<code>'+esc(control["name"])+'</code>'
        facts = []
        if "exampleValue" in control:
            value = esc(control["exampleValue"])
            facts.append('Example <code>'+value+'</code>' if value else 'Empty in the example')
        else:
            facts.append('Omitted in the example')
        if "min" in control and "max" in control:
            facts.append(f'Range {esc(control["min"])} to {esc(control["max"])}')
        elif "min" in control:
            facts.append('Minimum '+esc(control["min"]))
        elif "max" in control:
            facts.append('Maximum '+esc(control["max"]))
        if control.get("values"):
            facts.append('Options '+', '.join('<code>'+esc(x)+'</code>' for x in control["values"]))
        return '<dt>'+term+'</dt><dd>'+' · '.join(facts)+'</dd>'
    required = [x for x in controls if not x.get("optional")]
    optional = [x for x in controls if x.get("optional")]
    body = '<p class="note">These limits apply to the interactive preview. The provider may accept other values.</p>'
    if required:
        body+='<h3>Required for this preview</h3><dl>'+''.join(map(field,required))+'</dl>'
    if optional:
        body+=f'<details><summary>Optional inputs ({len(optional)})</summary><dl>'+''.join(map(field,optional))+'</dl></details>'
    return body


def documented_operations(r):
    """Show sourced operation summaries without making requests or inventing examples."""
    evidence = r.get("documentedOperations") or {}
    operations = [(op, evidence.get("source")) for op in evidence.get("operations", [])]
    operations += [(op, op.get("url")) for op in r.get("providerOperations", []) if isinstance(op, dict)]
    rows, sources, seen = [], {}, set()

    def names(values):
        if not isinstance(values, list):
            return []
        result = []
        for value in values:
            if isinstance(value, dict):
                value = value.get("name")
            elif isinstance(value, list):
                value = value[0] if value else None
            if isinstance(value, str) and 0 < len(value) <= 96 and not re.search(r"[<>\r\n]", value):
                result.append(value)
        return list(dict.fromkeys(result))[:20]

    for operation, source in operations:
        if not isinstance(operation, dict) or not isinstance(source, str):
            continue
        method = operation.get("method", "")
        path = operation.get("route") or operation.get("path") or ""
        if (not isinstance(method, str)
                or method not in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
                or not isinstance(path, str) or not path.startswith("/") or path.startswith("//")
                or len(path) > 600 or re.search(r"[?\r\n<>]", path)):
            continue
        if not (source.startswith("https://") and urlsplit(source).hostname):
            continue
        key = (method, path, source)
        if key in seen:
            continue
        seen.add(key)
        title = operation.get("title")
        detail = ' — '+prose(title) if isinstance(title, str) and title else ""
        for field, label in (("inputs", "Inputs"), ("outputs", "Output fields")):
            fields = names(operation.get(field))
            if fields:
                detail += '<br>'+label+': '+', '.join('<code>'+esc(name)+'</code>' for name in fields)
        rows.append('<li><code>'+esc(method+' '+path)+'</code>'+detail+'</li>')
        sources[source] = "Provider documentation"
    if not rows:
        return ""
    body = '<p class="note">From provider documentation. Check the source for current access and complete requests.</p>'
    body += '<ul class="fields">'+''.join(rows)+'</ul>'
    body += '<p>'+(' · '.join(link(url, name) for url, name in sources.items()))+'</p>'
    return section("Documented operations", body)


def request_details(r):
    content = ""
    example = r.get("exampleUrl")
    endpoint = r.get("endpoint")
    operations = documented_operations(r)
    if endpoint:
        if example:
            # Retain query order, repeated parameters and empty values verbatim.
            content+=section("Example request", "<pre><code>"+esc(example)+"</code></pre>"
                             '<p class="note">This is a saved URL. Check the provider for current availability.</p>')
        else:
            content+=section("Base endpoint", "<pre><code>"+esc(endpoint)+"</code></pre>"
                             '<p class="note">No public example is listed. Check the provider for a complete request.</p>')
    elif r.get("endpointTemplate"):
        content+=section("Endpoint template", "<pre><code>"+esc(r["endpointTemplate"])+"</code></pre>")
    elif r.get("listingType")=="Access reference":
        content+=section("Access reference","<p>Follow the provider’s participation process. No public request is available here.</p>")
    elif r["kind"]=="api" and not operations:
        content+=section("Request",'<p>No public example is listed. See the source for request details.</p>')
    content += operations
    controls = r.get("previewControls",[])
    for key,title in (("parameters","Inputs"),("outputs","Output fields")):
        body = ""
        names = r.get(key,[])
        if key=="parameters" and controls:
            body+=preview_fields(controls)
            used = {x["name"] for x in controls}
            names = [name for name in names if name not in used]
            if names:
                body+='<h3>Other documented fields</h3>'
        note=r.get("inputNotes" if key=="parameters" else "outputNotes")
        if note:
            body+='<p>'+prose(note)+'</p>'
        if names:
            body+='<ul class="fields">'+''.join('<li><code>'+esc(x)+'</code></li>' for x in names[:40])+'</ul>'
        if len(names)>40 or r.get(key+"Truncated"):
            body+='<p>See the source for the complete list.</p>'
        content+=section(title,body)
    return content


def specifications(r):
    urls = list(dict.fromkeys(r.get("specifications") or [r.get("specification")]))
    result = {}
    for i,url in enumerate(filter(None,urls),1):
        name = "Specification"
        if len(urls)>1:
            path = urlsplit(url).path.rstrip("/")
            version = re.search(r"[-/](v[0-9]+)$",path)
            if path.startswith("/auth/"):
                name="Authentication specification"
            elif path.startswith("/cat/"):
                name="Catalog specification"
            elif version:
                name="Specification "+version[1]
            else:
                name="Specification "+str(i)
        result[url]=name
    return result


def _preview_record(record, decision):
    """Filter outbound references on a copy. Keep search, MCP and JSON unchanged."""
    from index_policy import safe_provider_url
    r = dict(record, canonicalUrl=decision.canonical_url, path=decision.canonical_url.removeprefix(SITE),
             provider=record.get("provider") or "")
    for key in ("source", "specification", "provenance", "license_url"):
        if key in r and not safe_provider_url(r[key]):
            r.pop(key)
    if catalog_guidance.clean_source(r.get("license")) and not safe_provider_url(r["license"]):
        r.pop("license")
    if r.get("specifications"):
        r["specifications"] = [url for url in r["specifications"] if safe_provider_url(url)]
    for key in ("providerOperations", "source_references"):
        if r.get(key):
            r[key] = [item for item in r[key] if isinstance(item, dict) and safe_provider_url(item.get("url"))]
    if r.get("documentedOperations") and not safe_provider_url(r["documentedOperations"].get("source")):
        r.pop("documentedOperations")
    if r.get("providerNote"):
        r["providerNote"] = {key: value for key, value in r["providerNote"].items()
                             if key not in ("source", "versionSource") or safe_provider_url(value)}
    return r


def record_page(r, related, topic_url, *, ambiguous_titles=frozenset(), meta_description=None,
                decision=None):
    dataset = r["kind"]=="dataset"
    stub = decision and decision.action == "noindex"
    if decision:
        r = _preview_record(r, decision)
        if not r.get("description") and not r["provider"]:
            r["description"] = "The catalog has no publisher or description for this listing."
    task = reach_notes.NOTES.get(r["id"]) if not dataset else None
    guidance = None if task else dict(catalog_guidance.explain(r),source=catalog_guidance.clean_source(r.get("source")))
    if not r.get("description"):
        kind_label = "Dataset" if dataset else "API reference"
        summary = f'{kind_label} from {r["provider"]}'
        if r.get("catalog") and r["catalog"] != r["provider"]:
            summary += f' in {r["catalog"]}'
        summary += "."
        if r.get("identifier"):
            summary += f' Source identifier {r["identifier"]}.'
        r = dict(r, description=summary)
        if dataset:
            meta_description = meta_description or summary
            r = dict(r, description=dataset_summary(r))
    group = ("Datasets",DIRECTORY+"/datasets") if dataset else ("APIs",DIRECTORY+"/apis")
    if decision and topic_url:
        group = (r["topic"], topic_url)
    destination=r["interactiveUrl"].removeprefix(SITE)+"&from="+quote(r["path"],safe="")
    label="Edit preview inputs →" if r.get("previewControls") else "Open interactive details →"
    actions = [link(destination,label,"primary")]
    refs=specifications(r)
    if catalog_guidance.clean_source(r.get("source")):
        label=refs.pop(r["source"],"View original source")
        source_label = "Open provider page" if decision else r.get("source_label") or label
        actions.append(link(r["source"],source_label,original_source=True))
    elif decision:
        actions.append('<span class="note">Provider link unavailable.</span>')
    actions.append(link(r["metadataPath"],"JSON metadata"))
    intro = reach_notes.answer_block(task) if task else catalog_guidance.block(guidance)
    # Visitors often arrive directly on a record. Show the next actions before
    # the long metadata table so they can inspect the source or interactive view.
    content='<div class="actions">'+"".join(actions)+'</div>'+fact_block(r, related, topic_url)+intro+citations.record_controls(r, compare=not task)
    fields = [("Catalog","catalog"),("Catalog region" if dataset else "Coverage","country"),
              ("Method","method"),("Source identifier","identifier"),
              ("Update frequency","frequency"),("Subject terms","tags"),
              ("Language","language"),("Dataset size","size"),("Dataset task","task")]
    extra = ""
    for label,key in fields:
        value=r.get(key)
        if not value:
            continue
        if key=="frequency":
            value={"수시":"As needed","연간":"Annually"}.get(value,value)
        lang, body = ("", esc(value)) if key=="identifier" else label_text(value)
        extra+=f'<dt>{label}</dt><dd dir="auto"{lang}>{body}</dd>'
    if extra:
        content+='<dl>'+extra+'</dl>'
    if dataset and r.get("notes") and r["notes"] != r["description"]:
        content+=section("Source notes",'<p>'+prose(r["notes"])+'</p>')
    if r.get("catalog_key")=="hub":
        content+=section("Repository access",'<p>The catalog recorded a publicly listed repository. '
                         'Check the source for access and reuse terms for individual files.</p>')
    if r.get("usage") and r["usage"] != r["description"]:
        content+=section("How to use it",'<p>'+prose(r["usage"])+'</p>')
    if r.get("caveat"):
        content+=section("Before you start",'<p>'+prose(r["caveat"])+'</p>')
    note=r.get("providerNote")
    if note:
        heading={"guidance":"Provider guidance","documentation":"Documentation notes","protocol":"Shared protocol guide"}[note["status"]]
        detail='<ul>'+''.join('<li>'+prose(f)+'</li>' for f in note["facts"])+'</ul><p>'+prose(note["limitation"])+'</p>'
        if note.get("source"):
            detail+=link(note["source"],note["title"])
        if note.get("versionSource"):
            detail+=' · '+link(note["versionSource"],"Version changes")
        content+=section(heading,detail)
    content+=request_details(r)
    if r.get("provenance") and r["provenance"]!=r.get("source"):
        refs.setdefault(r["provenance"],"Catalog reference")
    if refs:
        content+=section("References",'<div class="actions">'+''.join(link(url,name) for url,name in refs.items())+'</div>')
    content+='<p class="note">Check the provider’s current terms before use. Access requirements can change.</p>'
    content+=section("Related sources", record_links(related, ambiguous_titles=ambiguous_titles))
    if topic_url:
        content+='<div class="actions">'+link(topic_url,"Explore "+r["topic"])+'</div>'
    label = "dataset" if dataset else "API"
    title = r["title"]
    if label.casefold() not in title.casefold().split():
        title+=" · "+label
    if r["provider"] and r["provider"].casefold() not in title.casefold() and len(title)<70:
        title+=" · "+clip(r["provider"],48)
    return directory_page(r["path"],r["title"],r["description"],content,parent=group,page_title=title,
                          entity=None if stub else details_entity(r),alternate=r["metadataPath"],guidance=guidance,
                          meta_description=meta_description,decision=decision)
