"""Build the public, read-only metadata feeds without bundling raw datasets."""
import gzip
import hashlib
import itertools
import json
from collections import Counter
from pathlib import Path

from catalog_records import LocatorBuilder, PART_SIZES, metadata_path, part_asset
from catalog_search import SearchIndexBuilder, MANIFEST as SEARCH_MANIFEST, CORRECTED_RELEASE
from serve_extra import publication_rows, EXTRA_PROPERTIES
from discovery_apis import indexable, iter_apis
from discovery_datasets import choose_featured, iter_datasets
from discovery_pages import DIRECTORY, SITE, SOURCES, as_json, stable_key
from source_citations import apply_correction, load_corrections

ROOT = Path(__file__).resolve().parent
CREDITS = [
    {"name":"Dateno Data Portals Registry",
     "source":"https://github.com/datenoio/dataportals-registry",
     "license":"https://creativecommons.org/licenses/by/4.0/"},
    {"name":"Google AI · Dataset Search metadata for datasets",
     "source":"https://www.kaggle.com/datasets/googleai/dataset-search-metadata-for-datasets",
     "license":"https://creativecommons.org/licenses/by/4.0/"},
]
NOTICE = ("Common Indices selects, normalizes and classifies catalog metadata. "
          "Providers retain their own terms for APIs and underlying data. "
          "Check source records for current access, permitted use and availability.")


def describe(record, kind, reviewed, featured):
    record["kind"] = kind
    view = "s" if kind == "api" else "d"
    record["interactiveUrl"]=SITE+"/#view="+view+"&id="+str(record["position"])
    guide = reviewed.get((kind,record["id"]))
    if guide:
        if record["interactiveUrl"]!=SITE+guide["interactiveUrl"]:
            raise ValueError("Refresh the interactive link for stable guide "+guide["title"])
        record["path"]=guide["canonicalUrl"]
        record["metadataPath"]=guide["metadataUrl"]
        record["reviewed"]=True
        record["title"]=guide["title"]
        record["description"]=guide["outcome"].rstrip(".")+". "+guide["audience"]
    elif featured:
        key = stable_key(record)
        record["path"]=f"{DIRECTORY}/{kind}s/{key}"
        record["metadataPath"]=f"/catalog/{kind}s/{key}.json"
    else:
        record["path"]=f'/record/{kind}/{record["id"]}'
        record["metadataPath"]=metadata_path(kind,record["id"])
    record["canonicalUrl"]=SITE+record["path"]
    record["metadataUrl"]=SITE+record["metadataPath"]
    return record


def public(record):
    return {k:v for k,v in record.items() if k not in
            ("path","metadataPath","sharedDescription") and v!="" and v is not None}


def digest(filename, data, count):
    return {"url":SITE+"/"+filename,"count":count,"bytes":len(data),
            "sha256":hashlib.sha256(data).hexdigest()}


def featured_datasets():
    # Editorial selection supplies collection leads and enriched metadata.
    # Every valid record receives a page regardless of its featured placement.
    curated=[]
    def candidates():
        for row in iter_datasets():
            if row["catalog_key"]=="public" and row.get("description") and row.get("source"):
                curated.append(row)
            else:
                yield row
    return {row["id"]:row for row in choose_featured(candidates())+curated}


def feeds(catalog, expected, *, selected_apis=None):
    """Yield the whole public catalog and preserve richer existing page URLs."""
    # Older satellite guides have human-readable slugs distinct from the catalog ID.
    aliases={"sat-ndvi:MOD13Q1":"df8ad425e1cf87b1620dd425",
             "sat-3simg_l2b_cmk:3SIMG_L2B_CMK":"a0d3eea34d6a9b9129a65182"}
    reviewed={(r["kind"],aliases.get(key,key)):r for key,r in catalog["items"].items()}
    if len(reviewed) != len(catalog["items"]):
        raise ValueError("Duplicate reviewed catalog ID")
    prior=json.loads((ROOT/"catalog-canonicals.json").read_bytes())
    old_apis, old_datasets = set(prior["api"]), set(prior["dataset"])
    selected=featured_datasets()
    extra, expected = publication_rows(expected)
    # Preserve both immutable search releases. Apply editorial corrections to
    # the record feeds used by pages, REST and MCP after building the indexes.
    legacy=SearchIndexBuilder()
    search=SearchIndexBuilder()
    corrections=load_corrections()
    paths: dict[str, list[str]] = {"apis":[],"datasets":[]}
    records=[]
    lookup={}
    api_rows=[describe(r,"api",reviewed,r["id"] in old_apis or indexable(r)) for r in iter_apis()]
    api_rows.sort(key=lambda r: (r["topic"].casefold(),r["id"]))
    for row in api_rows:
        clean=public(row)
        legacy.add(clean)
        search.add(clean)
    api_rows=[apply_correction(row, corrections) for row in api_rows]
    # Capture only the requested comparisons, even when a source is dynamic.
    if selected_apis is not None:
        selected_apis.update({r["id"]: r for r in api_rows if r["id"] in selected_apis})
        missing = [k for k, v in selected_apis.items() if not v]
        if missing:
            raise ValueError("Missing comparison APIs: " + ", ".join(missing))
    for record in extra["api"]:
        row=describe(record, "api", reviewed, False)
        search.add(public(row))
        api_rows.append(apply_correction(row, corrections))
    api_parts=[]
    api_locator=LocatorBuilder("api")
    api_size=PART_SIZES["api"]
    for start in range(0,len(api_rows),api_size):
        group=api_rows[start:start+api_size]
        part=1+start//api_size
        name=part_asset("api",part)
        api_locator.add(group,part)
        data=as_json({"count":len(group),"attribution":SITE+SOURCES,
                      "records":[public(r) for r in group]})
        api_parts.append(dict(digest(name,data,len(group)),
                              topics=dict(Counter(r["topic"] for r in group))))
        yield name,data
        for row in group:
            paths["apis"].append(row["path"])
            if not row["path"].startswith("/record/"):
                records.append(row)
    lookup["api"]=sorted(api_locator.buckets)
    yield from api_locator.assets()

    dataset_parts: list[dict] = []
    dataset_locator=LocatorBuilder("dataset")
    iterator=itertools.chain(iter_datasets(), extra["dataset"])
    part=0
    while rows := list(itertools.islice(iterator,PART_SIZES["dataset"])):
        part+=1
        name=part_asset("dataset",part)
        group=[]
        for row in rows:
            identity=row["id"]
            row=describe(selected.get(identity,row),"dataset",reviewed,
                         identity in selected or identity in old_datasets)
            clean=public(row)
            if clean["catalog_key"] != "intake":
                legacy.add(clean)
            search.add(clean)
            corrected=apply_correction(row, corrections)
            paths["datasets"].append(row["path"])
            if not row["path"].startswith("/record/"):
                records.append(corrected)
            group.append(clean if corrected is row else public(corrected))
        dataset_locator.add(group,part)
        payload=gzip.compress(b"".join(as_json(r)+b"\n" for r in group),compresslevel=4,mtime=0)
        dataset_parts.append(dict(digest(name,payload,len(group)),
                                  catalogs=dict(Counter(r["catalog_key"] for r in group)),
                                  firstPosition=group[0]["position"],lastPosition=group[-1]["position"]))
        yield name,payload
    lookup["dataset"]=sorted(dataset_locator.buckets)
    yield from dataset_locator.assets()
    if corrections:
        raise ValueError("Missing catalog records for citation corrections: " + ", ".join(sorted(corrections)))
    for name, data in legacy.assets():
        if name == SEARCH_MANIFEST:
            if json.loads(data)["release"] != CORRECTED_RELEASE:
                raise ValueError("Legacy search release has changed")
        else:
            yield name, data
    yield from search.assets()

    if { (r["kind"],r["id"]) for r in records if r.get("reviewed") } != set(reviewed):
        raise ValueError("Missing stable ID for a reviewed guide")
    if len({r["path"] for r in records})!=len(records):
        raise ValueError("Duplicate canonical path")
    if {r["path"] for r in records if r.get("reviewed")} != {r["canonicalUrl"] for r in reviewed.values()}:
        raise ValueError("Reviewed guide missing from discovery directory")
    counts={"apis":len(api_rows),"datasets":sum(p["count"] for p in dataset_parts)}
    for kind,count in counts.items():
        if count!=expected[kind]:
            raise ValueError("Published count does not match catalog for "+kind)
        if count!=len(paths[kind]):
            raise ValueError("Canonical path count does not match catalog for "+kind)
    if counts!={"apis":api_locator.count,"datasets":dataset_locator.count}:
        raise ValueError("Catalog lookup and export counts differ")
    for r in records:
        if not r.get("reviewed"):
            yield r["metadataPath"].lstrip("/"),as_json(public(r))
    directory=[{k:r[k] for k in ("id","kind","title","provider","topic","canonicalUrl","metadataUrl")
                if r.get(k)} for r in records]
    yield "catalog/pages.json",as_json({"scope":"featured and reviewed",
            "count":len(directory),"allCount":sum(counts.values()),"records":directory})
    manifest={
        "version":"1.0","name":"Common Indices","url":SITE+"/","counts":counts,
        "notice":NOTICE,"attribution":SITE+SOURCES,"adaptedFrom":CREDITS,
        "directory":SITE+"/catalog/pages.json","reviewed":SITE+"/api/v1/items",
        "browse":SITE+"/browse","search":SITE+"/api/v2/search",
        "compactSearch":SITE+"/api/v1/search","mcp":SITE+"/api/mcp",
        "sitemap":SITE+"/sitemap.xml","lookup":lookup,
        "recordPath":SITE+"/api/v2/records/{kind}/{id}",
        "guidance":SITE+"/catalog/guidance.json",
        "schema":SITE+"/catalog/schema.json","documentation":SITE+"/llms.txt",
        "openapi":SITE+"/openapi.json",
        "apis":{"format":"JSON object with records array","parts":api_parts},
        "datasets":{"format":"gzip-compressed UTF-8 JSON Lines","parts":dataset_parts},
        "fieldNotes":{
            "id":"Stable listing identifier within its kind. Use id, not position, to join releases.",
            "source":"Provider record, documentation or metadata reference. Never assume a direct download.",
            "source_references":"Additional publisher documentation or archival evidence for this listing.",
            "country":"API scope or dataset catalog region. This does not define dataset observation coverage.",
            "interactiveUrl":"Interactive browser route for this release. Cite the record's canonicalUrl.",
            "date":"Catalog date, not the time of observation.",
            "snapshot":"Reference capture date, not a service availability guarantee.",
            "canonicalUrl":"Standalone HTML page for this record, published in the XML sitemap.",
            "access":"Credential requirements are independent of licensing and pricing."
        }}
    yield "catalog/index.json",as_json(manifest)
    yield "catalog/schema.json",as_json({
        "$schema":"https://json-schema.org/draft/2020-12/schema",
        "$id":SITE+"/catalog/schema.json","title":"Common Indices bulk catalog record",
        "type":"object","required":["id","kind","title","position","interactiveUrl"],
        "properties":{
            **EXTRA_PROPERTIES,
            **{k:{"type":"string","minLength":1} for k in
               ("id","title","topic","catalog","identifier","catalog_key","access","provider",
                "description","country","format","endpoint","method","license","snapshot","date",
                "category","collection","frequency","language","modality","notes","size","tags","task",
                "protocol","caveat","usage","metadataCredit","inputNotes","outputNotes","source_label","source_note")},
            **{k:{"type":"string","format":"uri"} for k in
               ("source","interactiveUrl","canonicalUrl","metadataUrl","specification","exampleUrl","provenance","metadataSource","license_url")},
            **{k:{"type":"array","items":{"type":"string"}} for k in
               ("parameters","outputs","tasks","specifications")},
            "kind":{"enum":["api","dataset"]},"position":{"type":"integer","minimum":0},
            "source_references":{"type":"array","items":{"type":"object","required":["label","url"],
                                "properties":{"label":{"type":"string","minLength":1},
                                              "url":{"type":"string","format":"uri"}}}},
            "listingType":{"enum":["Access reference","Documented API","Unverified request template"]},
            "providerOperations":{"type":"array","description":"Extracted field names for selected routes in the provider specification. Independent of live preview support.",
                "items":{"type":"object","required":["url","method","route","path","inputs","outputs","codes"],"properties":{
                    "url":{"type":"string","format":"uri"},"method":{"type":"string"},"route":{"type":"string"},"path":{"type":"string"},
                    "inputs":{"type":"array","items":{"type":"object","required":["name","location","type","required"]}},
                    "outputs":{"type":"array","items":{"type":"string"}},"codes":{"type":"array","items":{"type":"string"}}}}},
            "providerNote":{"type":"object","required":["status","facts","limitation","checked","title"],
                            "description":"Source review, independent of live testing.",
                            "properties":{"status":{"enum":["documentation","guidance","protocol"]},
                                "source":{"type":"string","format":"uri"},
                                "versionSource":{"type":"string","format":"uri"},
                                "title":{"type":"string"},"checked":{"type":"string","format":"date"},
                                "facts":{"type":"array","items":{"type":"string"}},
                                "rendered":{"type":"boolean"},"contract":{"enum":["unconfirmed"]},
                                "limitation":{"type":"string"}}},
            "operationCount":{"type":"integer","minimum":0,"description":"Documented operations. Zero for access references."},
            "endpointTemplate":{"type":"string","description":"Replace brace-delimited inputs before use."},
            "exampleCheck":{"type":"object","description":"A single historical public read. Does not establish current availability.",
                            "required":["at","http","valid"],"properties":{
                                "at":{"type":"string","format":"date-time"},"http":{"type":"integer"},
                                "valid":{"type":"boolean"}}},
            "previewCheck":{"type":"object","required":["result","date"],
                "description":"Result of a recorded demo check. Server means the localhost tester.",
                "properties":{
                    "result":{"enum":["passed","server","failed","unchecked","reference","withdrawn"]},
                    "date":{"type":"string","format":"date"},
                    "observedFields":{"type":"array","items":{"type":"string"}}
                }},
            "documentedOperations":{"type":"object","required":["source","operations"],
                "description":"Operations confirmed in the cited provider reference.",
                "properties":{
                    "source":{"type":"string","format":"uri"},
                    "operations":{"type":"array","items":{"type":"object","required":["method","path"],
                        "properties":{
                            "method":{"enum":["GET","POST","PUT","DELETE","PATCH","HEAD","OPTIONS"]},
                            "path":{"type":"string"},
                            "title":{"type":"string"},
                            "inputs":{"$ref":"#/$defs/documentedFields"},
                            "outputs":{"$ref":"#/$defs/documentedFields"}
                        }}}
                }},
            "reviewed":{"type":"boolean"},
            "parametersTruncated":{"type":"boolean"},
            "outputsTruncated":{"type":"boolean"},
            "previewControls":{"type":"array","description":"Editable preview controls, not the full provider contract.",
                               "items":{"type":"object","properties":{"name":{"type":"string"},
                                        "label":{"type":"string"},"type":{"type":"string"},"optional":{"type":"boolean"},
                                        "exampleValue":{"type":"string","description":"Value in the public example URL."},
                                        "min":{"type":"number"},"max":{"type":"number"},
                                        "values":{"type":"array","items":{"type":"string"}}}}}
        },
        "$defs":{"documentedFields":{"type":"array","items":{"oneOf":[
            {"type":"string"},
            {"type":"array","items":{"type":"string"},"minItems":2,"maxItems":2}
        ]}}}})
    return records,manifest,paths


def openapi(records):
    def example(kind):
        return stable_key(next(r for r in records if r["kind"]==kind and not r.get("reviewed")))
    paths={}
    def add(path, operation, summary, example=None, compressed=False):
        media="application/gzip" if compressed else "application/json"
        schema={"type":"string","format":"binary"} if compressed else {"type":"object"}
        entry={"operationId":operation, "summary":summary,
               "responses":{"200":{"description":summary,"content":{media:{"schema":schema}}}}}
        if example:
            param="part" if "{part}" in path else "id"
            entry["parameters"]=[{"name":param,"in":"path","required":True,
                                  "schema":{"type":"string","pattern":"^[0-9]{4}$" if param=="part"
                                            else "^[a-zA-Z0-9_:-]+$"},
                                  "example":example}]
            entry["responses"]["404"]={"description":"No such published record or part"}
        paths[path]={"get":entry}
    add("/catalog/index.json","getManifest","Read the full catalog counts, available parts, attribution and checksums")
    add("/catalog/guidance.json","getGuidanceIndex","Download the index of compressed catalog guidance with attribution")
    add("/catalog/answers.json","getAnswers","Read documented examples and permanent source links")
    add("/catalog/citations.json","getCitations","Read comparison and guide citations with original provider references")
    add("/catalog/pages.json","getDirectory","List the featured and reviewed collection with HTML and JSON links")
    add("/catalog/schema.json","getSchema","Read the schema for a bulk record")
    add("/catalog/services/{part}.json","getApiPart","Read one page of API metadata listed in the manifest","0001")
    add("/catalog/data/{part}.jsonl.gz","getDatasetPart","Download one compressed group of dataset metadata rows","0001",True)
    add("/catalog/apis/{id}.json","getApiMetadata","Read a documented API using metadataUrl in the directory",example("api"))
    add("/catalog/datasets/{id}.json","getDatasetMetadata","Read a documented dataset using metadataUrl in the directory",example("dataset"))
    add("/api/v1/items","getReviewedGuides","Read the reviewed guide catalog with examples and tasks")
    add("/api/v1/items/{id}","getReviewedGuide","Read a reviewed guide using its stableId","water-001")
    add("/api/v2/records/{kind}/{id}","getCatalogRecord","Read any active record using kind and its stable catalog ID")
    record=paths["/api/v2/records/{kind}/{id}"]["get"]
    record["parameters"]=[
        {"name":"include","in":"query","description":"Return usage guidance and attribution instead of the full metadata.",
         "schema":{"type":"string","enum":["guidance"]}},
        {"name":"kind","in":"path","required":True,"schema":{"enum":["api","dataset"]},"example":"dataset"},
        {"name":"id","in":"path","required":True,
         "schema":{"type":"string","pattern":"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,199}$"},"example":example("dataset")},
    ]
    record["responses"]["404"]={"description":"Unknown or inactive catalog ID"}
    record["responses"]["503"]={"description":"Catalog data temporarily unavailable"}
    # Share one compact search contract with the agent import document.
    agent_spec = json.loads((ROOT / "agents" / "openapi.json").read_bytes())
    paths["/api/v1/records/{id}"] = agent_spec["paths"]["/api/v1/records/{id}"]
    paths["/api/v1/search"] = agent_spec["paths"]["/api/v1/search"]
    add("/api/v2/search","searchCatalog","Search the complete catalog with facet filters and cursor pagination")
    query=paths["/api/v2/search"]["get"]
    agent_response = agent_spec["paths"]["/api/v2/search"]["get"]["responses"]["200"]
    query["responses"]["200"]["description"] = agent_response["description"]
    shared = agent_response["content"]["application/json"]["schema"]["properties"]
    query["parameters"]=[
        {"name":name,"in":"query","schema":schema,"example":example_value}
        for name,schema,example_value in (
            ("q",{"type":"string","maxLength":200},"weather"),
            ("kind",{"enum":["api","dataset"]},"dataset"),
            ("country",{"type":"string"},"India"),
            ("topic",{"type":"string"},"Weather"),
            ("provider",{"type":"string"},"MoSPI"),
            ("format",{"type":"string"},"CSV"),
            ("access",{"enum":["keyless","open","index","key","account","unknown"]},"open"),
            ("limit",{"type":"integer","minimum":1,"maximum":50,"default":20},20),
        )
    ]
    query["parameters"].append({"name":"cursor","in":"query","schema":{"type":"string"},
                               "description":"The nextCursor from the previous response with the same search and filters."})
    query["responses"]["200"]["content"]["application/json"]["schema"]={
        "type":"object","required":["items","total","counts","nextCursor","release","limit"],
        "properties":{**shared,"items":{"type":"array","items":{"type":"object",
            "required":["kind","id","position","title","canonicalUrl","metadataUrl"],
            "properties":{**shared["items"]["items"]["properties"],"kind":{"enum":["api","dataset"]},"id":{"type":"string"},
                "position":{"type":"integer","minimum":0},"title":{"type":"string"},
                "canonicalUrl":{"type":"string","format":"uri"},"metadataUrl":{"type":"string","format":"uri"}}}},
            "total":{"type":"integer","minimum":0},
            "counts":{"type":"object","required":["apis","datasets"],"properties":{
                "apis":{"type":"integer","minimum":0},"datasets":{"type":"integer","minimum":0}}},
            "nextCursor":{"type":["string","null"]},"release":{"type":"string"},"limit":{"type":"integer"}}
    }
    query["responses"].update({"400":{"description":"Invalid query or cursor"},
        "409":{"description":"Cursor belongs to an older catalog release"},
        "503":{"description":"Search index temporarily unavailable"}})
    # The agent import document stays read-only. Website search and the
    # explicit feedback write are documented only in the full public spec.
    fields = shared["items"]["items"]["properties"]
    search_fields = query["responses"]["200"]["content"]["application/json"]["schema"]["properties"]
    add("/api/v2/instant", "instantCatalogSearch", "Get compact Atlas matches for the interactive website")
    instant = paths["/api/v2/instant"]["get"]
    instant["parameters"] = [
        {"name":"q", "in":"query", "required":True, "example":"weather",
         "schema":{"type":"string", "minLength":1, "maxLength":200}},
        {"name":"kind", "in":"query", "example":"api", "schema":fields["kind"]}]
    instant["responses"]["200"]["content"]["application/json"]["schema"] = {
        "type":"object", "required":["ranking","items","answer","notes","total"],
        "properties":{
            **{key:search_fields[key] for key in ("ranking","answer","notes","semantic_enabled","contextual_enabled",
                                                  "counts","ranker","nextCursor","release","limit")},
            "total":{"type":"integer", "minimum":0, "maximum":100},
            "items":{"type":"array", "maxItems":100, "items":{
                "type":"object", "required":["kind","id","position"],
                "properties":{
                    **{key:fields[key] for key in ("kind","id","position","feedback_token")},
                    "url":{"type":"string","format":"uri"},
                    **{key:{"type":"string"} for key in ("title","provider","description","country","topic","access","format")}}}}}}
    instant_fields = instant["responses"]["200"]["content"]["application/json"]["schema"]["properties"]["items"]["items"]["properties"]
    for name in ("verification_tier", "health_status", "auth_type", "obs_start", "obs_end", "spdx",
                 "source_url", "sourceHost", "sourceRole", "originalPublisher", "originalUrl", "edition",
                 "displayTitle", "relatedQuery", "actionLabel", "actionUrl", "accessNote", "coverageNote",
                 "reuseNote", "matchStatus", "scopeNote", "unconfirmed"):
        instant_fields[name] = fields[name]
    instant["responses"].update({"400":{"description":"Invalid search terms or kind"},
                                 "503":{"description":"Atlas search unavailable"}})
    paths["/api/v2/feedback"] = {"post":{
        "operationId":"reportSearchFeedback",
        "summary":"Submit optional feedback on one selected search result",
        "description":"Only after explicit user opt-in and evaluation for a real task. Use the selected row’s "
                      "feedback_token. Keep it out of URLs and logs. Never rate test or preview searches.",
        "requestBody":{"required":True, "content":{"application/json":{"schema":{
            "type":"object", "required":["token","outcome"], "additionalProperties":False,
            "properties":{
                "token":{**fields["feedback_token"], "description":"The opaque feedback_token on the evaluated listing."},
                "outcome":{"type":"string","enum":["helpful","irrelevant"]}}}}}},
        "responses":{
            "200":{"description":"Feedback accepted", "content":{"application/json":{"schema":{
                "type":"object", "required":["accepted"], "properties":{
                    "accepted":{"type":"boolean","const":True},
                    "test_only":{"type":"boolean","description":"The service rolled back this check."}}}}}},
            "400":{"description":"Invalid request or expired feedback token"},
            "403":{"description":"Origin is not allowed"},
            "415":{"description":"Use application/json"},
            "429":{"description":"Feedback rate limit reached"},
            "503":{"description":"Feedback temporarily unavailable"}}}}
    return as_json({"openapi":"3.1.0","info":{"title":"Common Indices catalog","version":"1.0.0",
          "description":"Read catalog metadata and optionally submit feedback about a selected search result. These endpoints make no provider requests."},
          "servers":[{"url":SITE}], "paths":paths})
