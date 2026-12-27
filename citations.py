"""Source and editorial references shared by the HTML, exports and public manifest."""
import html
import json
import re
from urllib.parse import quote, urlsplit, unquote

from citation_formats import render_citation

ASSETS = '<link rel="stylesheet" href="/citations.css"><script defer src="/citations.js"></script>'
QUOTE = ('<svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="currentColor">'
         '<path d="M3 17V9h7v7l-4 5H3l3-4H3zm11 0V9h7v7l-4 5h-3l3-4h-3z" transform="translate(0 -3)"/></svg>')
COMPARE = ('<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" '
           'stroke="currentColor" stroke-width="1.8"><path d="M3 7h17l-4-4M21 17H4l4 4"/></svg>')
esc = html.escape


def work(title, url, kind, date=None):
    from discovery_pages import BRAND, SITE
    return dict(title=title, url=SITE+url if url.startswith("/") else url,
                author=BRAND, kind=kind, date=date)


def meta(title, url):
    """Expose the editorial work for bibliographic tools separately from its sources."""
    from discovery_pages import BRAND
    return (f'<meta name="citation_title" content="{esc(title)}">'
            f'<meta name="citation_author" content="{esc(BRAND)}">'
            f'<meta name="citation_public_url" content="{esc(url)}">')


def source(row):
    url = row.get("source")
    if not url or not row.get("provider"):
        return None
    author = {"developer.company-information.service.gov.uk":"Companies House",
              "servicodados.ibge.gov.br":"Instituto Brasileiro de Geografia e Estatística"}.get(
                  row["provider"], row["provider"])
    ref = dict(title=row["title"], author=author, url=url, kind=row["kind"])
    # Record and snapshot dates in the catalog are not publication dates.
    if row.get("catalog_key") == "archive":
        doi = row.get("identifier","")
        if (re.fullmatch(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", doi)
                and unquote(url) == "https://doi.org/" + doi):
            ref["doi"] = doi
    return ref


def bundle(ref):
    fields = {k: " ".join(v.split()) if isinstance(v,str) else v for k,v in ref.items() if v}
    return {**fields, "formats":render_citation(**fields)}


def references(editorial, originals):
    refs = [bundle(editorial)]
    for orig in originals:
        if orig:
            try:
                refs.append(bundle(orig))
            except ValueError:
                # External catalog data may lack usable attribution or a safe
                # reference. Never break the record or guess missing authors.
                continue
    return refs


def markup(refs, label, *, primary=False):
    """A readable disclosure without JS. The client upgrades it to an export dialog."""
    items = "".join(
        '<p><strong>'+esc("Common Indices" if i==0 else "Original source")+
        '</strong><br>'+esc(ref["formats"]["apa"])+'</p>' for i,ref in enumerate(refs))
    data = json.dumps(refs,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c").replace(">",r"\u003e").replace("&",r"\u0026")
    style = "ci-cite ci-solid" if primary else "ci-cite"
    return (f'<details id="cite" class="ci-ref"><summary class="{style}">{QUOTE}{esc(label)}</summary>'
            f'<div class="ci-plain">{items}</div></details>'
            f'<script id="ci-references" type="application/json">{data}</script>')


def record_controls(row, *, guide=False, compare=True):
    page = row.get("canonicalUrl") or row["path"]
    editorial = work(row["title"],page,"guide" if guide else "record")
    refs = references(editorial,[source(row)])
    key = row.get("id") or row.get("stableId")
    link = ""
    if key and compare:
        link = (f'<a class="ci-cite" href="/directory/guides#build={row["kind"]}:{quote(key,safe=":")}">'
                f'{COMPARE}Compare</a>')
    return ('<div class="ci-controls">' +
            markup(refs,"Cite this guide" if guide else "Cite this listing") + link + '</div>')
