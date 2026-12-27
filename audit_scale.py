"""Offline parity audit. Check every bulk record, all featured pages and one page per batch."""
import gzip
from html import unescape
from itertools import zip_longest
import json
from pathlib import Path
from urllib.parse import urlsplit
from catalog_http import dispatch, local_catalog
from scale_pipeline import verify, load, MANIFEST, parts, generate, SITE
from test_discovery_output import Document
from test_comparison_pages import references


def fetch(dist, catalog, path):
    from preview_site import route
    response = dispatch(catalog, path)
    if response is not None:
        return response
    target = (dist/route(path).lstrip("/")).resolve()
    if target.is_relative_to(dist) and target.is_file() and target.suffix == ".html":
        return 200, {"Content-Type":"text/html"}, target.read_bytes()
    return 404, {}, b""


def reviewed_sources(dist):
    """Match guide credits by canonical URL, including the two satellite aliases."""
    guides = load(Path(__file__).resolve().parent/"pilot-catalog.v1.json")["items"]
    credits = [item for item in load(dist/"catalog/citations.json")["entries"] if item["kind"]=="guide"]
    by_url = {item["url"]:item for item in credits}
    origins = {}
    for key, guide in guides.items():
        canonical = SITE+guide["canonicalUrl"]
        credit = by_url.get(canonical)
        expected = dict(title=guide["title"], author=guide["provider"], url=guide["source"], kind=guide["kind"])
        if (canonical in origins or key!=guide["stableId"] or guide["canonicalUrl"]!="/items/"+key
                or load(dist/"metadata"/(key+".json"))!=guide or not credit or credit["id"]!=key
                or credit["sources"]!=[expected]):
            raise ValueError("Guide metadata or citation differs from its editorial source: "+key)
        origins[canonical] = (expected, guide["evidence"]["documentation"])
    if len(origins)!=len(credits):
        raise ValueError("Unexpected reviewed guide credits")
    return origins


def audit(dist):
    checks=verify(dist)
    if not checks["unchanged"]:
        raise ValueError("Input or output file mismatched its checksum")
    catalog=local_catalog(dist)
    public=load(dist/MANIFEST)
    origins=reviewed_sources(dist)
    distinct_docs=[]
    featured={r["canonicalUrl"] for r in load(dist/"catalog/pages.json")["records"]}
    sampled=set()
    counts=dict(entries=0,html=0,articles=0,citations=0,providerCredits=0)
    for kind,part,src,dest in parts(load(dist/"catalog/index.json")):
        source=generate(kind,(dist/src).read_bytes())
        lines=gzip.decompress((dist/dest).read_bytes()).splitlines()
        for n,(pair,line) in enumerate(zip_longest(source,lines)):
            if not pair or pair[1]!=line:
                raise ValueError("Input and exported guidance disagree in "+src+" at "+str(n))
            row=pair[0]
            counts["entries"]+=1
            canonical=row["canonicalUrl"]
            if n and canonical not in featured:
                continue
            sampled.add(canonical)
            path=urlsplit(canonical).path
            status,_,body=dispatch(catalog,"/api/v2/records/"+kind+"/"+row["id"],"include=guidance")
            if status!=200 or json.loads(body)!=row:
                raise ValueError("JSON guidance mismatch for "+path)
            status,_,body=fetch(dist,catalog,path)
            page=Document(body.decode())
            if status!=200 or page.canonicals!=[canonical]:
                raise ValueError("HTML canonical mismatch for "+path)
            listing, *providers = references(body.decode())
            if (listing["url"] != canonical or listing["author"] != "Common Indices"
                    or set(listing["formats"]) != {"apa", "bibtex", "ris", "csl"}
                    or "cite" not in page.ids or "noindex" in page.robots):
                raise ValueError("Missing or inaccurate listing credit for "+path)
            if (f'name="citation_public_url" content="{canonical}"' not in body.decode()
                    or b'name="citation_author" content="Common Indices"' not in body
                    or b'name="citation_title"' not in body):
                raise ValueError("Missing bibliographic metadata for "+path)
            counts["citations"]+=1
            if row["rule"]=="reviewed-guide":
                if canonical not in origins:
                    raise ValueError("No editorial source for "+path)
                expected, documentation=origins.pop(canonical)
                # A guide can cite a versioned manual while the catalogue points to
                # the provider's documentation root. Check both against the input.
                if (len(providers)!=1 or any(providers[0].get(k)!=v for k,v in expected.items())
                        or kind!=expected["kind"] or row["source"]!=documentation):
                    raise ValueError("Incorrect guide credit or catalog documentation for "+path)
                if expected["url"]!=documentation:
                    distinct_docs.append(dict(path=path,guideSource=expected["url"],catalogSource=documentation))
                counts["providerCredits"]+=1
                counts["articles"]+=1
                continue
            if providers:
                if providers[0]["url"] != row["source"]:
                    raise ValueError("Incorrect provider target for "+path)
                counts["providerCredits"]+=1
            graph=json.loads(page.schemas[0])["@graph"]
            block=next(i for i in graph if i["@type"]=="WebPage")["hasPart"]
            visible=unescape(body.decode().split("</head>")[-1])
            if (block["@id"]!=SITE+path+"#answer" or block["text"]!=row["answer"]
                    or block["name"]!=row["question"] or "answer" not in page.ids
                    or row["answer"] not in visible):
                raise ValueError("Answer mismatch for "+path)
            counts["html"]+=1
    if origins or featured-sampled or counts["entries"]!=public["total"]:
        raise ValueError("Incomplete coverage")
    return dict(checks,**counts,featured=len(featured),sampled=len(sampled),distinctGuideSources=distinct_docs)


if __name__=="__main__":
    print(json.dumps(audit(Path(__file__).resolve().parent/"dist"),indent=2))
