"""Grounded dataset guidance for catalog rows, with no external I/O.

Keep sparse records useful as references. A record date is never a sampling
period and the location of a catalog is never a data coverage claim.
"""
import re
from urllib.parse import unquote


_UNSAFE = re.compile(
    r"(?i)://|www\.|@|[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]|"
    r"<[/!a-z][^>]*>|\b(?:bearer\s+|(?:api[-_ ]?key|key|auth|access_token|token|secret|"
    r"password|signature|session)\s*[:=])|\b(?:sk-|hf_|ghp_)[a-z0-9_-]{16,}"
)
_DOI = re.compile(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9+]+")
_FLOW = re.compile(r"([\w.-]+),([\w.-]+),([\w.-]+)")
_WB = re.compile(r"(\d+) / ([\w.-]+)")
_MISSING = {"unknown", "check access", "other or unconfirmed", "other", "n/a",
            "license not specified", "deleted deleted", "[email omitted]"}


def _text(value, limit=150):
    if not isinstance(value, str) or not value or len(value) > limit:
        return ""
    value = value.strip()
    if value.casefold() in _MISSING or _UNSAFE.search(unquote(value) if "%" in value else value):
        return ""
    return value


def _note(rule, question, answer, action, caution, *facts, level="detailed"):
    pairs = [[name, value] for name, value in facts if value]
    return dict(question=question, answer=answer, action=action, caution=caution,
                facts=pairs[:4], rule=rule, level=level)


def _repository(row, code):
    fmt = _text(row.get("format"))
    modality = _text(row.get("modality"))
    task = _text(row.get("task"))
    license_ = _text(row.get("license"))
    if not (fmt or task or (modality and license_)):
        return None
    answer = f"Look up {code} on Hugging Face."
    if fmt:
        answer += " Listed formats include " + ", ".join(x.strip() for x in fmt.split(",")) + "."
    if modality:
        answer += " The catalog tags the content as " + ", ".join(x.strip() for x in modality.split(",")) + "."
    formats = {f.strip().lower() for f in fmt.split(",")}
    if "parquet" in formats:
        action = "Inspect the Parquet schema and select only the columns you need before loading a full split."
    elif "csv" in formats:
        action = "Inspect the CSV header, delimiter and missing values before combining files across splits."
    elif "json" in formats:
        action = "Check whether the file contains a JSON array or one object per line before choosing a parser."
    elif "imagefolder" in formats:
        action = "Inspect the folder layout and associated labels before treating a directory name as a class."
    else:
        action = "Read the dataset card for configurations and splits, then inspect one example before selecting fields."
    return _note("repository", f"What should I check before loading {code}?", answer, action,
                 "Check the repository for gated files and the terms of the revision you plan to use.",
                 ("Task tags", task), ("Language tags", _text(row.get("language"))),
                 ("Size band", _text(row.get("size"))), ("Listed license", license_))


def _formats(row, name, fmt, catalog):
    formats = {f.strip().upper() for f in fmt.split(",")}
    if "CSV" in formats:
        action = "Preview the CSV header and delimiter. Import identifiers as text to preserve leading zeros."
    elif "WFS" in formats and "WMS" in formats:
        action = "Check WFS for feature attributes and WMS for rendered map layers. Confirm the coordinate system."
    elif formats.intersection({"XLS", "XLSX"}):
        action = "Check which sheet contains observations and where the header ends before importing rows."
    elif "JSON" in formats:
        action = "Inspect the JSON structure to locate data rows before flattening nested fields."
    else:
        action = "Inspect the file listing and choose the resource that matches the period and format you need."
    return _note("catalog", f"Which file should I look for in {name}?",
                 f"{catalog} lists these resource formats for {name} — {fmt}.",
                 action, "Check the selected resource for its own date, access conditions and reuse terms.",
                 ("Publisher", _text(row.get("provider"))), ("Listed license", _text(row.get("license"))),
                 ("Update schedule", _text(row.get("frequency"))), ("Catalog ID", _text(row.get("identifier"))))


def dataset_notes(row):
    """Return plain text strings. The host renderer escapes these for its output format."""
    key = row.get("catalog_key") or ""
    code = _text(row.get("identifier"), 210)
    title = _text(row.get("title"), 105)
    name = f"“{title}”" if title else "this dataset"
    catalog = _text(row.get("catalog")) or "The source catalog"
    if key == "hub" and code:
        note = _repository(row, code)
        if note:
            return note

    if key == "archive" and code and _DOI.fullmatch(code):
        source = row.get("source")
        if isinstance(source, str) and unquote(source) == "https://doi.org/" + code:
            return _note("doi", f"Which DOI identifies {name}?",
                         f"The archive lists {code} for {name}. Use this identifier to locate the deposited record.",
                         "Compare the landing page’s title and version with the files you used. Copy the depositor’s preferred citation.",
                         "The archive entry alone cannot establish the authors, reuse terms or current file access.",
                         ("DOI", code), ("Listed provider", _text(row.get("provider"))), level="reference")

    if key == "ogd" and code and row.get("access") == "API key for records":
        return _note("india-ogd", f"How do I retrieve records for {name}?",
                     f"Find resource {code} in India’s Open Government Data catalog. The public lookup returns metadata. Retrieving records requires an API key.",
                     "Check the resource title and publisher, then use the resource ID in the records request with your own key.",
                     "Keep keys private. A collection can include multiple resources with different periods or units.",
                     ("Resource ID", code), ("Publisher", _text(row.get("provider"))),
                     ("Collection ID", _text(row.get("collection"))), ("Category", _text(row.get("category"))))

    if key == "wb" and (match := _WB.fullmatch(code)):
        database, indicator = match.groups()
        return _note("world-bank", f"Which World Bank indicator should I use for {name}?",
                     f"Use {indicator} with World Bank source {database}. Keep both identifiers together when joining series.",
                     "Select an economy and date range for the observations. Match by economy code and period.",
                     "The indicator definition does not contain observations. Confirm the unit and check for missing years.",
                     ("Indicator", indicator), ("Source number", database),
                     ("Source name", _text(row.get("provider"))))

    if key in ("oecd", "ilo", "abs", "imf") and (match := _FLOW.fullmatch(code)):
        agency, flow, version = match.groups()
        return _note("dataflow", f"How do I request observations for {name}?",
                     f"In {catalog}, look up dataflow {flow} under agency {agency}, version {version}.",
                     "Read the data structure for this version and use its dimension order to assemble a series key.",
                     "A dataflow identifies a collection. Check the measure, unit and frequency before comparing observations.",
                     ("Agency", agency), ("Dataflow", flow), ("Version", version))

    outputs = row.get("outputs")
    if isinstance(outputs, (tuple, list)):
        columns = [field for x in outputs[:12] if (field := _text(x, 64))]
        if columns:
            return _note("columns", f"Which fields are listed for {name}?",
                         f"{catalog} lists these fields for {name} — " + ", ".join(columns[:5]) + ".",
                         "Check the header of a current export and inspect a few rows before choosing a join key.",
                         "Field names alone cannot establish uniqueness, data type or the meaning of missing values.",
                         ("Source ID", code), ("Listed license", _text(row.get("license"))),
                         ("Access", _text(row.get("access"))))

    if key in ("gho", "sdg", "euro") and code:
        return _note("series", f"How can I locate the series for {name}?",
                     f"Use the identifier {code} in {catalog} to find the definition and available breakdowns.",
                     "Choose a geography and period, then check the unit and population group before extracting values.",
                     "A published series can have gaps. A missing observation must stay distinct from a reported zero.",
                     ("Series reference", code), ("Publisher", _text(row.get("provider"))),
                     ("Classification", _text(row.get("category"))))

    if key == "amrut" and code:
        return _note("layer", f"Which map layer corresponds to {name}?",
                     f"The {catalog} listing identifies the layer as {code}. Preserve its namespace when selecting the layer.",
                     "Check the advertised map extent and coordinate reference system before overlaying other geometry.",
                     "A listed layer does not establish that the service can currently render it.",
                     ("Layer name", code), ("Category", _text(row.get("category"))))

    if key != "hub" and (fmt := _text(row.get("format"))):
        return _formats(row, name, fmt, catalog)

    provider = _text(row.get("provider"))
    detail = f" Search for identifier {code}." if code else ""
    return _note("reference", f"Where can I check the source for {name}?",
                 f"Start with the entry for {name} in {catalog}." + detail,
                 "Match the publisher and title, then check the original listing for files and coverage.",
                 "Confirm access and reuse terms with the provider before relying on this entry.",
                 ("Listed provider", provider), ("Source ID", code),
                 ("Category", _text(row.get("category"))), level="reference")
