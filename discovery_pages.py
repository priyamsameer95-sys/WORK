"""Server-rendered discovery pages. HTML and structured data share the same facts."""
import hashlib
import html
import json
import re
import unicodedata
from urllib.parse import urlsplit

SITE = "https://commonindices.com"
BRAND = "Common Indices"
DIRECTORY = "/directory"
MANIFEST = "/catalog/index.json"
SOURCES = "/directory/sources"
GH = "https://github.com/priyamsameer95-sys/WORK"
HOME = (BRAND+" – Search public APIs and datasets",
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


def link(url, text, cls=""):
    if not (url.startswith("/") and not url.startswith("//") or
            url.startswith(("https://","http://")) and urlsplit(url).hostname):
        return esc(text)
    return '<a href="'+esc(url)+'"'+(' class="'+cls+'"' if cls else "")+'>'+esc(text)+'</a>'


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
         website=False, collection=False, article=False, page_title=None):
    url = SITE+path
    kind = "CollectionPage" if collection else "WebPage"
    graph = [{"@type":"Organization","@id":SITE+"/#organization","name":BRAND,
              "url":SITE+"/","logo":SITE+"/mark.svg"},
             {"@type":"WebSite","@id":SITE+"/#site","url":SITE+"/","name":BRAND,
              "publisher":{"@id":SITE+"/#organization"},"inLanguage":"en"}]
    page = {"@type":kind,"@id":url+"#page","url":url,"name":title,"description":summary,
            "isPartOf":{"@id":SITE+"/#site"},"inLanguage":"en"}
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
    desc = clip(summary,185)
    tags = [
        f"<title>{esc(title_tag)}</title>",
        f'<meta name="description" content="{esc(desc)}">',
        '<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">',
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
    hook = '<nav aria-label="About Common Indices">'
    assert doc.count(hook)==1
    doc = doc.replace(hook,hook+'\n    <a class="directory-link" href="/directory">Directory</a>')
    doc = doc.replace("Read the reviewed guides without JavaScript</a>",
                      'Read the reviewed guides</a> or <a href="/directory">browse the directory without JavaScript</a>')
    return doc


def details_entity(r):
    dataset = r["kind"] == "dataset"
    row = {"@type":"Dataset" if dataset else "WebAPI","name":r["title"],
           "identifier":r.get("identifier") or r["id"],"description":r["description"]}
    if dataset:
        row["includedInDataCatalog"]={"@type":"DataCatalog","name":BRAND,"url":SITE+DIRECTORY}
        if r.get("source"):
            row["isBasedOn"]=r["source"]
        if r.get("license","").startswith(("https://","http://")):
            row["license"]=r["license"]
        if r.get("topic"):
            row["keywords"]=[r["topic"]]
    elif r.get("source"):
        row["documentation"]=r["source"]
    if r.get("provider"):
        # A provider can be an individual, a project, or an organization.
        if dataset:
            row["creditText"]=r["provider"]
        else:
            row["provider"]={"name":r["provider"]}
    return row


def guide(doc, item):
    desc = " ".join((item["outcome"].rstrip(".")+".",item["audience"],item["caveat"]))
    row = dict(item,description=desc,id=item["stableId"])
    entity = details_entity(row)
    if item["stableId"]=="community-1963":
        entity["provider"]={"@type":"Person","name":item["provider"]}
    body = enhance(doc,item["canonicalUrl"],item["title"],desc,entity=entity,
                   alternate=item["metadataUrl"],parent=("Reviewed guides","/items"))
    return body.replace("</footer>",' · <a href="/directory">Directory</a> · <a href="/directory/guides">Compare sources</a></footer>')


def listing(rows):
    return {"@type":"ItemList","numberOfItems":len(rows),"itemListElement":[
        {"@type":"ListItem","position":i,"name":name,"url":SITE+path}
        for i,(name,path) in enumerate(rows,1)]}


def directory_page(path,title,summary,content, *, parent=None, **opts):
    trail = breadcrumbs(path,title,parent)[:-1]
    meta = head(path,title,summary,parent=parent,**opts)
    nav = ' <span aria-hidden="true">/</span> '.join(link(url,name) for name,url in trail)
    return f"""<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
{meta}
<link rel="stylesheet" href="/directory.css"></head><body>
<a class="skip" href="#content">Skip to content</a>
<header><a class="brand" href="/"><img src="/mark.svg" width="28" height="30" alt="">{BRAND}</a>
<nav aria-label="Main"><a href="/items">Guides</a><a href="/">Search</a></nav></header>
<main id="content">
<nav aria-label="Breadcrumb">{nav}</nav>
<h1 dir="auto">{esc(title)}</h1><p class="summary" dir="auto">{esc(summary)}</p>
{content}
</main>
<footer><nav aria-label="More"><a href="/directory">Directory</a><a href="/directory/sources">Sources and coverage</a>
<a href="/catalog/index.json">Catalog JSON</a><a href="{GH}/issues/new" rel="noreferrer">Report an issue</a></nav></footer>
</body></html>""".encode()


def section(title,content):
    return f"\n<section>\n<h2>{esc(title)}</h2>\n{content}\n</section>\n" if content else ""


def links(rows):
    return '<ul class="rows">\n'+"".join(
        f'<li>{link(path,title)}<span dir="auto">{esc(note)}</span></li>\n'
        for title,path,note in rows)+'</ul>' if rows else ""


def record_links(records):
    return links([(x["title"],x["path"],clip(x.get("provider") or x["description"],85)) for x in records])


def record_page(r, related, topic_url):
    dataset = r["kind"]=="dataset"
    group = ("Datasets",DIRECTORY+"/datasets") if dataset else ("APIs",DIRECTORY+"/apis")
    actions = [link(r["interactiveUrl"],"Open interactive details →","primary")]
    if r.get("source"):
        actions.append(link(r["source"],"View original source"))
    actions.append(link(r["metadataPath"],"JSON metadata"))
    content = '<div class="actions">'+"".join(actions)+'</div>'
    fields = [("Published by","provider"),("Catalog","catalog"),("Topic","topic"),
              ("Catalog region" if dataset else "Coverage","country"),("Access","access"),
              ("Format","format"),("Method","method"),("Source identifier","identifier"),
              ("Reported license","license"),("Source record date","date"),("Update frequency","frequency"),
              ("Catalog snapshot","snapshot")]
    content+='<dl>'+''.join('<dt>'+label+'</dt><dd dir="auto">'+esc(r[k])+'</dd>'
                         for label,k in fields if r.get(k))+'</dl>'
    if r.get("usage") and r["usage"] != r["description"]:
        content+=section("How to use it",'<p>'+esc(r["usage"])+'</p>')
    if r.get("caveat"):
        content+=section("Before you start",'<p>'+esc(r["caveat"])+'</p>')
    if r.get("endpoint"):
        content+=section("Endpoint","<pre><code>"+esc(r["endpoint"])+"</code></pre>")
    for k,title in (("parameters","Inputs"),("outputs","Output fields")):
        note=r.get("inputNotes" if k=="parameters" else "outputNotes")
        if note:
            content+=section(title,"<p>"+esc(note)+"</p>")
        if r.get(k):
            content+=section(title if not note else "Field names","<ul class=\"fields\">"+"".join(
                "<li><code>"+esc(x)+"</code></li>" for x in r[k][:40])+"</ul>"+
                ("<p>See the source for the complete list.</p>" if len(r[k])>40 or r.get(k+"Truncated") else ""))
    more = [link(r[k],name) for k,name in (("specification","Specification"),("provenance","Catalog reference"))
            if r.get(k) and r[k]!=r.get("source")]
    content+=section("References"," · ".join(more))
    content+='<p class="note">Check the provider’s current terms before use. Access requirements can change.</p>'
    content+=section("Related sources", record_links(related))
    if topic_url:
        content+=link(topic_url,"Explore "+r["topic"])
    label = "dataset" if dataset else "API"
    title = r["title"]
    if label.casefold() not in title.casefold().split():
        title+=" · "+label
    if r["provider"] and r["provider"].casefold() not in title.casefold() and len(title)<70:
        title+=" · "+clip(r["provider"],48)
    return directory_page(r["path"],r["title"],r["description"],content,parent=group,page_title=title,
                          entity=details_entity(r),alternate=r["metadataPath"])
