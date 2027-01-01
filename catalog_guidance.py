"""The same evidence and guidance for catalog HTML, JSON and compressed bulk files."""
from html import escape
import re
from urllib.parse import parse_qsl, urlsplit

import reach_notes


LEVELS = ("editorial","detailed","reference")
SITE = "https://commonindices.com"
BLANK = {"", "check access", "other or unconfirmed", "unknown", "unspecified", "check with provider"}
CREDENTIAL = re.compile(r"(?:[?&](?:access_token|token|api[-_]?key|signature|password|session|secret|auth)=|://[^/\s]*@)", re.I)


def acceptable(value):
    return isinstance(value,str) and value.strip().lower() not in BLANK


def clean_source(value):
    if not isinstance(value,str) or not value.startswith(("https://","http://")):
        return ""
    if any(c in value for c in ("\n","\r","\t","\\","<",">",'"')) or CREDENTIAL.search(value):
        return ""
    try:
        url = urlsplit(value)
        if not url.hostname or url.username is not None or " " in url.netloc:
            return ""
    except ValueError:
        return ""
    return value


def citation_evidence(row):
    evidence = {key: row[key] for key in ("source_label", "source_note") if acceptable(row.get(key))}
    supplied = row.get("source_references")
    if isinstance(supplied, list):
        links = [{"label": ref["label"], "url": url} for ref in supplied
                 if isinstance(ref, dict) and acceptable(ref.get("label"))
                 and (url := clean_source(ref.get("url")))]
        if links:
            evidence["source_references"] = links
    return evidence


def automatic(row):
    if row["kind"] == "api":
        from scale_api import api_notes
        return api_notes(row)
    if row["kind"] == "dataset":
        from scale_dataset import dataset_notes
        return dataset_notes(row)
    raise ValueError("Unsupported catalog kind")


def explain(row):
    """Editorial content always wins. Never turn unknowns into service claims."""
    task = reach_notes.NOTES.get(row["id"]) if row["kind"] == "api" else None
    if row.get("reviewed"):
        return dict(level="editorial",rule="reviewed-guide",question=row["title"],
                    answer=row["description"],facts=[],action="Read the examples and access notes in the guide.",
                    caution=row.get("caveat") or "Saved examples describe an earlier snapshot.")
    if task:
        return dict(level="editorial",rule="written-answer",question=task[3],answer=task[4],
                    facts=[["Example",task[5]],["Fields",task[6]]],
                    action="Follow the provider reference to check the documented example.",caution=task[7])
    note = automatic(row)
    if note["level"] not in ("detailed","reference") or not re.fullmatch(r"[a-z0-9-]+",note["rule"]):
        raise ValueError("Invalid guidance rule")
    if any(not isinstance(note.get(k),str) or not note[k].strip() for k in ("question","answer","action","caution")):
        raise ValueError("Incomplete guidance for "+row["id"])
    if len(note["facts"]) > 4 or any(len(pair)!=2 or not all(isinstance(v,str) and v.strip() for v in pair)
                                     for pair in note["facts"]):
        raise ValueError("Invalid guidance fields for "+row["id"])
    return note


def entry(row, *, include_evidence=True):
    primary = row["canonicalUrl"]
    if not primary.startswith(SITE+"/") or "#" in primary or "?" in primary:
        raise ValueError("Unstable catalog link")
    note = explain(row)
    task = reach_notes.NOTES.get(row["id"]) if row["kind"] == "api" else None
    result = {"kind":row["kind"],"id":row["id"],"title":row["title"],
              "canonicalUrl":primary,"provider":row.get("provider",""),
              "source":clean_source(row.get("source")) or None, **note, **citation_evidence(row)}
    if include_evidence:
        # Import lazily because catalog_facts shares the URL sanitizers above.
        from catalog_facts import facts
        values = facts(row)
        for key in ("source_url", "auth", "format", "protocol", "license", "license_url", "reuse_status", "pricing", "updated_at",
                    "coverage_start", "coverage_end", "coverage_source_url", "published_at", "last_checked_at",
                    "last_verified_at", "source_status", "check_scope"):
            if key in values:
                result[key] = values[key]
        # Restore the public evidence and reviewed action links used by the
        # agent playground without making a provider request.
        from search_evidence import public_evidence
        result.update(public_evidence(row))
        endpoint = clean_source(row.get("endpoint"))
        example = clean_source(row.get("exampleUrl"))
        if (row["kind"] == "api" and row["id"] == "water-001"
                and endpoint == "https://nwdp.nwic.gov.in/api/3/action/datastore_search"
                and example.startswith(endpoint + "?")):
            inputs = dict(parse_qsl(urlsplit(example).query))
            if inputs.get("resource_id"):
                result["preparedRequest"] = {
                    "method": "GET", "endpoint": endpoint,
                    "inputs": {"resource_id": inputs["resource_id"], "limit": "1", "q": "Rajasthan"},
                    "output": {"exampleFields": ["Station", "District", "State", "Data Acquisition Time",
                                                  "Groundwater Level Quarterly Manual (meter)"]},
                }
    if task:
        result["reference"]=task[8]
    for key in ("license","identifier"):
        if acceptable(row.get(key)):
            result[key]=row[key]
    return result


def block(note):
    """Readable without JS. Reference records stay concise and avoid generic questions."""
    esc = escape
    items = "".join(f'<div><dt>{esc(k)}</dt><dd dir="auto">{esc(v)}</dd></div>' for k,v in note["facts"])
    facts = f'<dl>{items}</dl>' if items else ""
    label = "Source reference" if note["level"]=="reference" else "How to use this source"
    return f"""<section id="answer" class="auto-notes" aria-labelledby="usage-question">
<div class="sa-label">{label}</div>
<h2 id="usage-question" dir="auto">{esc(note["question"])}</h2>
<p dir="auto">{esc(note["answer"])}</p>{facts}
<p class="next-action"><strong>Next step</strong> {esc(note["action"])}</p>
<p class="sa-limit">{esc(note["caution"])}</p>
<div class="sa-credit">Common Indices · Generated from catalog metadata · No live verification</div>
</section>"""
