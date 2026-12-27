"""Deterministic API reading notes. No remote lookup, credentials or live requests."""
import re
from urllib.parse import urlsplit


# Avoid copying raw examples, URLs, descriptions, free-form authentication text or values.
_PRIVATE = re.compile(
    r"bearer\s|(?:api[\s_-]?key|token|secret|password|signature|api[\s_-]?token|authorization)\s*[:=]"
    r"|(?:github_pat_|gh[pousr]_|AKIA[A-Z\d]|sk-[A-Za-z0-9])|[A-Za-z0-9_-]{36,}|@|://|[<>?=\\\x00-\x1f]", re.I)
_NAME = re.compile(r"[\w .\[\]$()-]{1,64}")
_CREDENTIAL = re.compile(r"(?:api.?key|token|secret|password|authorization|인증키|서비스키|인증 Key|인증키값)", re.I)
_ROUTE = re.compile(r"/[A-Za-z0-9_./{}:-]{0,138}")
_SCAFFOLD = re.compile(
    r"결과(?:코드|메[세시]지|타입|형식)|페이지|전체결과수|데이터총개수|데이터타입|응답유형|데이터형식"
    r"|^(?:numofrows|totalcount|pageno|item[s]?|body|head(?:er)?|response|results?|row|format|offset|limit|page|page_size|rows)$", re.I)
_ACCESS = {
    "No key": "No API key listed", "No API key required": "No API key listed",
    "API key": "API key", "API key required": "API key", "Free API key": "API key",
    "No key, header required": "Header required", "User-Agent required": "User-Agent header",
    "OAuth required": "OAuth", "Registration required": "Registration", "Account required": "Account",
    "Restricted access": "Restricted access", "Check eligibility": "Check eligibility",
    "Service unavailable": "Listed as unavailable", "Service paused": "Listed as paused",
    "Access varies": "Access varies", "Open access": "Listed as open",
    "API key and client ID for an approved partner, with citizen consent": "Approved partner and consent",
}
_PROTOCOLS = {
    "ckan": ("CKAN", "find a dataset file",
             "Search the catalog with q. Use rows and start to page through matches.",
             "Open the matching entry and check the resource format, license and file link.",
             "Catalog matches count entries. They do not count observations inside the files."),
    "nada": ("NADA", "check survey coverage",
             "Browse the study catalog with page and ps. Look up the survey year and population in the study description.",
             "Check the questionnaire and the access policy for the chosen study.",
             "Reading a study description does not authorize access to its microdata."),
    "geonode": ("GeoNode", "find a map layer",
                "Browse the layer catalog with page and page_size. Look for a layer covering the area of interest.",
                "Check the coordinate system, spatial extent and publisher before joining features.",
                "A catalog entry alone cannot confirm a layer’s download permissions."),
    "dataverse": ("Dataverse", "find research data",
                  "Search with q and page through the matches using per_page and start.",
                  "Follow the dataset identifier and check the version and file permissions.",
                  "A search result can describe a study whose files require permission."),
    "oai-pmh": ("OAI-PMH", "inspect repository metadata",
                "Use the verb parameter to select a metadata operation.",
                "Check the repository’s supported metadata formats before mapping author and title fields.",
                "The metadata interface describes records. It does not establish access to full texts."),
    "opendatasoft": ("OpenDataSoft", "browse dataset listings",
                     "Use limit and offset to page through the catalog.",
                     "Select a dataset, then inspect its field definitions and available exports.",
                     "Paging through dataset listings does not retrieve the rows of a chosen dataset."),
}
_EXPECTED = {"ckan": {"q", "rows", "start"}, "nada": {"page", "ps"},
             "geonode": {"page", "page_size"}, "dataverse": {"q", "per_page", "start"},
             "oai-pmh": {"verb"}, "opendatasoft": {"limit", "offset"}}


def _text(value, limit=108):
    if isinstance(value, str) and 0 < len(value) <= limit and not _PRIVATE.search(value):
        return " ".join(value.split())
    return ""


def _fields(raw):
    """Korean registry labels and documented [field, description] pairs are both common."""
    if not isinstance(raw, (list, tuple)):
        return []
    specific, other = [], []
    for value in raw:
        if isinstance(value, (list, tuple)) and value:
            value = value[0]
        name = _text(value, 64)
        if not _NAME.fullmatch(name) or _CREDENTIAL.search(name):
            continue
        group = other if _SCAFFOLD.search(name.replace(" ", "")) else specific
        if name not in group:
            group.append(name)
        if len(specific) == 4:
            break
    return specific or other[:3]


def _path(url):
    """Only print route names. Discard query strings, fragments and credential-like paths."""
    if not isinstance(url, str) or not url.startswith(("/", "https://")) or url.startswith("//"):
        return ""
    try:
        target = urlsplit(url)
        if target.username is not None or (target.scheme and not target.hostname):
            return ""
    except ValueError:
        return ""
    path = target.path
    if not _ROUTE.fullmatch(path) or _PRIVATE.search(path) or _CREDENTIAL.search(path):
        return ""
    if re.search(r"/(?:keys?|session|auth|credentials?)(?:/|$)|(?:^|/)[a-zA-Z0-9_]{24,}(?:/|$)",path,re.I):
        return ""
    return path


def _operation(row):
    method = row.get("method")
    route = _path(row.get("endpointTemplate")) or _path(row.get("endpoint"))
    inputs, outputs = _fields(row.get("parameters")), _fields(row.get("outputs"))
    docs = row.get("documentedOperations")
    ops = docs.get("operations") if isinstance(docs, dict) else None
    for op in ops if isinstance(ops, list) else ():
        if not isinstance(op, dict) or op.get("method") not in ("GET","POST"):
            continue
        candidate = _path(op.get("path"))
        if not candidate:
            continue
        if route and (route != candidate or method != op["method"]):
            continue  # Never attach another operation's fields to an endpoint.
        if not route:
            inputs, outputs = [], []
        return (op["method"], candidate, _fields(op.get("inputs")) or inputs,
                _fields(op.get("outputs")) or outputs)
    return (method if method in ("GET","POST","WebSocket") else "", route, inputs, outputs)


def api_notes(row):
    """Build a compact reading aid using only catalog fields and documented operations."""
    name = _text(row.get("title")) or _text(row.get("provider")) or "this API"
    access = _ACCESS.get(_text(row.get("access")), "")
    fmt = _text(row.get("format"),40)
    fmt = fmt if re.fullmatch(r"[A-Za-z][A-Za-z0-9 +,()./-]{0,39}", fmt) else ""
    method, route, inputs, outputs = _operation(row)
    provider = _text(row.get("provider"), 85) or name
    op = f"{method} {route}" if method and route else ""
    facts = []

    def note(rule, question, answer, action, caution):
        for label, value in (("Access",access),("Format",fmt)):
            if value:
                facts.append([label,value])
        return dict(question=question,answer=answer,action=action,caution=caution,
                    facts=facts[:4],rule=rule,level="reference" if rule=="api-reference" else "detailed")

    protocol = row.get("protocol")
    if (isinstance(protocol, str) and protocol in _PROTOCOLS and op and method=="GET"
            and _EXPECTED[protocol].issubset(set(_fields_exact(row.get("parameters"))))):
        kind, task, detail, action, caution = _PROTOCOLS[protocol]
        facts.extend([["Operation",op],["Protocol",kind]])
        return note("api-catalog",f"How can I {task} in {name.split(' · ')[0]}?",
                    f"The {kind} route listed for {provider} is {route}. {detail}", action, caution)

    if op:
        facts.append(["Example route" if "{" not in route else "Route template", op])
    if inputs:
        facts.append(["Input labels",", ".join(inputs)])
    if outputs:
        facts.append(["Output labels",", ".join(outputs)])

    if access in ("Listed as unavailable", "Listed as paused"):
        return note("api-reference",f"Is {name} available?",
                    f"The catalog flags this service as {access.removeprefix('Listed as ')}.",
                    "Check the provider’s current status or migration notice before building an integration.",
                    "This is a catalog status, not a live service check.")

    if op:
        answer = f"The catalog lists {op} for {name}."
        if outputs:
            answer += " Output labels include " + ", ".join(outputs[:3]) + "."
        elif inputs:
            answer += " Input labels include " + ", ".join(inputs[:3]) + "."
        elif fmt:
            answer += f" The listed format is {fmt}."
        if outputs and inputs:
            action = f"Check how {inputs[0]} is supplied and locate {outputs[0]} in the provider’s response example."
        elif inputs:
            action = f"Check the expected values for {inputs[0]} and identify any other required inputs."
        elif outputs:
            action = f"Locate {outputs[0]} in a sample response and verify its type before importing it."
        else:
            action = "Check the provider’s request schema and response example before writing a client."
        if method == "POST":
            caution = "Review the request body and potential side effects before sending a POST."
        elif "{" in route:
            caution = "Braces mark placeholders. Check the identifier format with the provider."
        elif access == "API key":
            caution = "Check how the provider requires the key to be supplied. Keep credentials private."
        else:
            caution = "This route is a reference. Confirm the current server address, permissions and limits."
        return note("api-operation", f"Which operation is listed for {name}?",answer,action,caution)

    if outputs or inputs:
        main = outputs or inputs
        side = "output" if outputs else "input"
        detail = f"For {name}, the {side} labels include " + ", ".join(main[:3]) + "."
        if fmt:
            detail += f" The listed response format is {fmt}."
        return note("api-fields", f"Which {side} fields are listed for {name}?", detail,
                    f"Find {main[0]} in the provider’s field dictionary and confirm the corresponding parameter or response key.",
                    "These are selected registry labels. Their spelling may differ from the keys used in a request or response.")

    if access == "Approved partner and consent":
        detail = f"The listed requirements for {provider} include partner approval, a client ID, an API key and citizen consent."
        action = "Check eligibility and the current consent process with the issuer."
    elif access == "API key":
        detail = f"The listing for {name} indicates that an API key is required."
        action = "Check how the provider issues the key, where to supply it and which quotas apply."
    elif access == "No API key listed":
        detail = f"The catalog lists {name} as usable without an API key."
        action = "Check whether the provider requires a client header or limits the number of requests."
    elif access == "Check eligibility":
        detail = f"The listing for {name} advises checking eligibility before requesting access."
        action = f"Confirm the intended use and registration process with {provider}."
    elif access:
        detail = f"The access details for {name} are listed as “{access}”."
        action = "Confirm the current authorization process and usage limits in the provider’s documentation."
    else:
        detail = f"The catalog has incomplete information about how to access {name}."
        action = "Check the provider’s eligibility, credentials and usage terms before choosing it."
    return note("api-reference", f"What should I check before using {name}?", detail, action,
                "A directory entry alone cannot confirm current service availability or reuse rights.")


def _fields_exact(values):
    return [v for v in values if isinstance(v, str)] if isinstance(values,list) else []
