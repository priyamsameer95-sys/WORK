"""Plain-text citations for one work, with no source lookup or inferred metadata.

CSL-JSON uses the standard one-item array and a corporate literal. Datasets use
CSL dataset and RIS DATA. Other works use webpage and ELEC, including API
documentation (the page, not a software release). BibTeX uses portable @misc,
double braces for groups and acronym case, and a verbatim URL field. RIS uses
the EndNote corporate comma convention. Plain APA omits typography, prefers an
explicit source DOI, and dates data sets by year. All three exchange formats
retain the canonical URL and omit dates when unknown.

Return values are text, not HTML. Escape at the point of HTML insertion.
"""
from datetime import date as Date
from hashlib import sha256
from ipaddress import ip_address
import json
import re
import unicodedata
from urllib.parse import unquote, urlsplit


LABELS = {"comparison": "Comparison", "guide": "Guide", "record": "Catalog record",
          "dataset": "Data set", "api": "API documentation"}
MONTHS = "January February March April May June July August September October November December".split()
TEX = str.maketrans({
    "\\": r"\textbackslash{}", "{": r"\textbraceleft{}", "}": r"\textbraceright{}",
    "$": r"\$", "&": r"\&",
    "#": r"\#", "_": r"\_", "%": r"\%", "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}", "<": r"\textless{}", ">": r"\textgreater{}",
})


def _control(char):
    # Keep joiners used in multilingual names. Discard bidirectional overrides.
    return char not in "\u200c\u200d" and unicodedata.category(char) in {"Cc", "Cf", "Cs"}


def _line(value):
    if not isinstance(value, str):
        raise ValueError("Title and corporate author are required")
    text = " ".join("".join(" " if _control(c) else c for c in value).split())
    if not text:
        raise ValueError("Title and corporate author cannot be blank")
    return text


def _check_url(url):
    """Reject unsafe or malformed reference links without rewriting valid URLs."""
    if (not isinstance(url, str) or re.search(r'[\s<>"\\{}^|]|%(?![0-9a-fA-F]{2})', url)
            or any(_control(c) for c in unquote(url))):
        raise ValueError("Invalid citation URL")
    parsed = urlsplit(url)
    if (parsed.scheme not in ("https", "http") or not parsed.hostname or parsed.username is not None
            or parsed.netloc.endswith(":") or parsed.port == 0 or "%" in parsed.netloc):
        raise ValueError("Expected an absolute HTTP(S) URL without credentials")
    if ":" in parsed.hostname:
        # urlsplit validates bracketed IPv6 but can accept text after the bracket.
        if not re.fullmatch(r"\[[0-9A-Fa-f:.]+\](?::[0-9]+)?", parsed.netloc):
            raise ValueError("Invalid URL host")
        ip_address(parsed.hostname)
    elif re.fullmatch(r"[0-9.]+", parsed.hostname):
        ip_address(parsed.hostname)
    else:
        host = parsed.hostname.encode("idna").decode("ascii").removesuffix(".")
        if len(host) > 253 or any(not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
                                  for label in host.split(".")):
            raise ValueError("Invalid URL host")


def render_citation(*, title, author, url, kind, date=None, doi=None):
    """Serialize a corporate-authored work. Supply publication date only, never a crawl date.

    A DOI must be a bare identifier belonging to the dataset or API source.
    Invalid or ambiguous inputs raise ValueError instead of fabricating a citation.
    """
    if not isinstance(kind, str) or kind not in LABELS:
        raise ValueError("Unknown citation kind")
    title, author = _line(title), _line(author)
    _check_url(url)
    if date is not None:
        if not isinstance(date, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", date):
            raise ValueError("Expected YYYY-MM-DD")
        day = Date.fromisoformat(date)
    if doi is not None and (kind not in ("dataset", "api") or not isinstance(doi, str)
                            or not re.fullmatch(r"10\.[0-9]{4,9}/[-A-Za-z0-9._;()/:+]+", doi)
                            or not re.search("[A-Za-z0-9]", doi.partition("/")[2])
                            or any(part in {".", ".."} for part in doi.split("/"))):
        raise ValueError("Expected a bare source DOI")

    label = LABELS[kind]
    dataset = kind == "dataset"
    # Derive stable, TeX-safe local keys without copying a title into the key.
    key = "ci-" + sha256(url.encode("utf-8")).hexdigest()[:16]
    item = {"id": key, "type": "dataset" if dataset else "webpage",
            "title": title, "author": [{"literal": author}], "genre": label, "URL": url}
    bib = [("author", "{" + author.translate(TEX) + "}"),
           ("title", "{" + title.translate(TEX) + "}"), ("howpublished", label)]
    organization = author.replace(",", ",,", 1) if "," in author else author + ","
    ris = ["TY  - " + ("DATA" if dataset else "ELEC"), "AU  - " + organization,
           "TI  - " + title, "M3  - " + label]
    when = "n.d."
    if date is not None:
        when = date[:4] if dataset else f"{date[:4]}, {MONTHS[day.month - 1]} {day.day}"
        item["issued"] = {"date-parts": [[day.year, day.month, day.day]]}
        bib.extend([("year", date[:4]), ("date", date)])
        ris.extend(["PY  - " + date[:4], "DA  - " + date.replace("-", "/")])
    if doi is not None:
        item["DOI"] = doi
        bib.append(("doi", doi))
        ris.append("DO  - " + doi)
    bib.append(("url", url))
    ris.extend(["UR  - " + url, "ER  - ", ""])
    source = "https://doi.org/" + doi if doi else url
    credit = author if author.endswith((".", "!", "?")) else author + "."
    fields = ",\n".join("  " + name + " = {" + value + "}" for name, value in bib)
    return {
        "apa": f"{credit} ({when}). {title} [{label}]. {source}",
        "bibtex": "@misc{" + key + ",\n" + fields + "\n}",
        "ris": "\r\n".join(ris),
        "csl": json.dumps([item], ensure_ascii=False, indent=2),
    }
