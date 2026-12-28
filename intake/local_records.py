"""Read-only local routes for the preview's existing comparison and citation tools."""

from html import escape
from urllib.parse import parse_qs
import re
import citations
from discovery_pages import directory_page, link, section, SITE


def routes(r, view, pos):
    path = "/record/" + r["kind"] + "/" + r["id"]
    meta = "/api/v2/records/" + r["kind"] + "/" + r["id"]
    target = f"/#q=new+sources&view={view}&id={pos}"
    return dict(
        r,
        canonicalUrl=SITE + path,
        metadataUrl=SITE + meta,
        interactiveUrl=SITE + target,
        path=path,
        metadataPath=meta,
        position=pos,
    )


def page(r):
    intro = (
        '<div class="actions">'
        + link(
            r["interactiveUrl"].removeprefix(SITE),
            "Open interactive details →",
            "primary",
        )
        + link(r["docs"], "Documentation")
        + link(r["source"], "Original source")
        + link(r["metadataPath"], "JSON metadata")
        + "</div>"
    )
    uses = "<ul>" + "".join("<li>" + escape(s) + "</li>" for s in r["uses"]) + "</ul>"
    fields = [
        ("Provider", r["provider"]),
        ("Country", r["country"]),
        ("Format", r["format"]),
        ("Access", r["access"]),
        ("Price and limits", r["price"]),
        ("License", r["license"]),
        ("Evidence", r["verification"]),
        ("Checked", r["checked"]),
    ]
    facts = (
        "<dl>"
        + "".join(
            "<dt>" + escape(k) + "</dt><dd>" + escape(v) + "</dd>" for k, v in fields
        )
        + "</dl>"
    )
    content = (
        intro
        + citations.record_controls(r)
        + section("Use cases", uses)
        + facts
        + section("Limitations", "<p>" + escape(r["caution"]) + "</p>")
    )
    return directory_page(r["path"], r["title"], r["summary"], content)


def suggestions(index, query):
    # Only the comparison picker's first page uses this route. Preserve the
    # normal public API's cursor, ranking, page size and query validation.
    args = parse_qs(query)
    text = args.get("q", [""])[0].casefold()
    if not (2 <= len(text) <= 200):
        return []
    terms = re.findall(r"\w+", text)
    kind = args.get("kind", [""])[0]
    hits = [r for r in index if not kind or r["kind"] == kind]
    if text != "new sources":
        hits = [
            r
            for r in hits
            if terms
            and all(
                t
                in " ".join(
                    str(r[k])
                    for k in (
                        "title",
                        "provider",
                        "country",
                        "id",
                        "identifier",
                        "topic",
                    )
                ).casefold()
                for t in terms
            )
        ]
        hits.sort(
            key=lambda r: (
                r["title"].casefold() != text,
                text not in r["title"].casefold(),
            )
        )
    return hits[:10]
