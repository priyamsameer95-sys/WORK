"""Shared search navigation for the public directory, browse and guide renderers.

The catalogue and guide generators own the content. This module applies one
layout to generated HTML at publication time and to on-demand browse pages.
"""
from html import escape
import json
import re


ASSETS = "".join(
    f'<link rel="stylesheet" href="/{name}.css">'
    for name in ("platform", "ai_setup", "results-ux", "sector-results")
) + "".join(
    f'<script defer src="/{name}.js"></script>'
    for name in ("home-hints", "sector-art", "ai_setup")
)

HEADER = """<header class="ci-platform-header"><div class="ci-platform-inner">
<a class="ci-platform-brand" href="/" aria-label="Common Indices"><img src="/mark.svg" width="22" height="23" alt=""><span>Common Indices</span></a>
<nav class="ci-platform-nav" aria-label="Main">
<a class="ci-platform-connect" href="/agents" data-connect-ai><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8.6 7V2.8m6.8 4.2V2.8M5 7h14m-12.5 0v3.7a5.5 5.5 0 0 0 11 0V7M12 16.2v1A3.8 3.8 0 0 1 8.2 21H6"/></svg>Connect AI</a>
</nav></div></header>"""

_SOURCES = ("/directory/sources", "Sources and coverage")
_METHOD = ("/about", "Methodology")
_GUIDES = ("/items", "Reviewed guides")
_COMPARE = ("/directory/guides", "Compare sources")


def _links(*entries):
    return "".join(f'<a href="{escape(path)}">{escape(label)}</a>' for path, label in entries)


def _footer(*entries):
    return '<footer class="ci-platform-footer"><nav aria-label="More">' + _links(*entries) + '</nav></footer>'


FOOTER = _footer(_SOURCES, _METHOD, ("/catalog/index.json", "Catalog JSON"),
                 ("https://github.com/priyamsameer95-sys/WORK/issues/new", "Report an issue"))
_GUIDE_FOOTER = _footer(_GUIDES, _COMPARE, _SOURCES)
_COMPARE_FOOTER = _footer(_COMPARE, _GUIDES, _SOURCES, ("/catalog/citations.json", "Citations (JSON)"))
_COLLECTIONS = (
    '<section>\n<h2>Browse and compare</h2>\n<nav class="actions" aria-label="Catalog collections">'
    + _links(("/directory/topics", "Topics"), ("/directory/countries", "Countries and regions"),
             ("/directory/apis", "APIs by topic"), ("/directory/datasets", "Datasets by topic"),
             _GUIDES, _COMPARE)
    + '</nav>\n</section>\n\n'
)
_SCHEMA = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)
_CRUMB = '<nav aria-label="Breadcrumb"><a href="/">'
_DIRECTORY = ' <span aria-hidden="true">/</span> <a href="/directory">Directory</a>'
_LOCAL_NAV = {"fr": ("Navigation", "Connecter une IA"), "pt-BR": ("Navegação", "Conectar IA")}


def _search_trail(match):
    """Use the search homepage for the catalog and its breadcrumb root."""
    schema = json.loads(match[2])
    for node in schema.get("@graph", []):
        catalog = node.get("includedInDataCatalog")
        if (node.get("@type") == "Dataset" and isinstance(catalog, dict)
                and catalog.get("name") == "Common Indices"
                and catalog.get("url") == "https://commonindices.com/directory"):
            catalog["url"] = "https://commonindices.com/"
        if node.get("@type") != "BreadcrumbList":
            continue
        items = node["itemListElement"]
        if not items or items[0]["item"] != "https://commonindices.com/":
            continue
        items[0]["name"] = "Search"
        if len(items) > 2 and items[1]["item"] == "https://commonindices.com/directory":
            del items[1]
        for position, item in enumerate(items, 1):
            item["position"] = position
    # Match the serializer in discovery_pages.head, including its script escaping.
    raw = json.dumps(schema, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    raw = raw.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return match[1] + raw + match[3]


def _translated_guide(page, language):
    """Keep the local source links and the return path to the corresponding English guide."""
    label, action = _LOCAL_NAV[language]
    header = HEADER.replace('aria-label="Main"', f'aria-label="{label}"').replace("Connect AI", action)
    english = re.search(r'<a lang="en" hreflang="en" href="/directory/guides/[a-z0-9-]+">English</a>', page)
    if english:
        page = re.sub(r'<div class="cmp-trail"><a href="/directory">[^<]+</a><span>/</span>([^<]+)</div>',
                      lambda m: f'<div class="cmp-trail"><span>{m[1]}</span>{english[0]}</div>',
                      page, count=1)
    page = re.sub(r"<header>.*?</header>", header, page, count=1, flags=re.S)
    return page.replace("<footer>", '<footer class="ci-platform-footer">', 1)


def _layout(body: bytes, name: str) -> bytes:
    if b'<header class="ci-platform-header">' in body or b'<header>' not in body:
        return body
    head, end, page = body.decode("utf-8").partition("</head>")
    if not end:
        return body
    head = _SCHEMA.sub(_search_trail, head)
    # Comparison pages keep a newline immediately before the analytics tag.
    before, tag, after = head.partition('<script defer src="/ci-analytics.js"')
    pos = len(before.rstrip("\n"))
    head = before[:pos] + ASSETS + before[pos:] + tag + after
    if name.startswith("discovery/guides/"):
        language = re.search(r'<html lang="([^"]+)">', head)
        if language and language[1] in _LOCAL_NAV:
            return (head + end + _translated_guide(page, language[1])).encode("utf-8")
    page = re.sub(r"<header>.*?</header>", HEADER, page, count=1, flags=re.S)
    page = page.replace(_CRUMB + 'Home</a>' + _DIRECTORY, _CRUMB + 'Search</a>', 1)
    page = page.replace(_CRUMB + 'Home</a>', _CRUMB + 'Search</a>', 1)
    footer = FOOTER
    if name == "guide/index.html":
        page = page.replace('aria-label="More ways to browse"', 'aria-label="Catalog tools"', 1)
        page = page.replace('<a href="/directory">Browse by topic and region</a>',
                            '<a href="/">Search all APIs and datasets</a>', 1)
        page = page.replace('</main>', '</main>' + _footer(_SOURCES, _METHOD), 1)
    else:
        if name.startswith("guide/"):
            footer = _GUIDE_FOOTER
        elif name == "discovery/guides.html" or name.startswith("discovery/guides/"):
            footer = _COMPARE_FOOTER
            page = page.replace('<h2>Field guides <span id="cmp-total">',
                                '<h2 aria-live="polite" aria-atomic="true">Field guides <span id="cmp-total">', 1)
        elif name == "discovery/sources.html":
            page = page.replace("</main>", _COLLECTIONS + "</main>", 1)
        page = re.sub(r"<footer>.*?</footer>", footer, page, count=1, flags=re.S)
    result = head + end + page
    if name == "discovery/countries.html":
        result = result.replace("Browse the directory by API coverage", "Browse by API coverage")
    return result.encode("utf-8")


def render_browse(body: bytes) -> bytes:
    """Apply the same template to a dynamic browse page as a prebuilt entry."""
    return _layout(body, "catalog-entry/index.html")


def render_platform(name: str, body: bytes) -> bytes:
    """Accept only public HTML generated by the directory, catalog and guide templates."""
    if name.endswith(".html") and name.startswith(("discovery/", "catalog-entry/", "guide/", "record/")):
        return _layout(body, name)
    return body
