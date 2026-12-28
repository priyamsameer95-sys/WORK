"""Common Indices catalogue client. Python 3.9+, standard library, no credentials."""
import argparse
from datetime import datetime, timezone
import json
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import build_opener, HTTPRedirectHandler, Request

BASE = "https://commonindices.com/api/v2"
RECORD_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,199}")
KINDS = ("api", "dataset")


class CatalogueError(RuntimeError):
    """The catalogue could not complete the operation."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _get(path, params):
    req = Request(BASE + path + "?" + urlencode(params), headers={
        "Accept": "application/json", "User-Agent": "CommonIndicesQuickstart/1.0"
    })
    try:
        with build_opener(_NoRedirect).open(req, timeout=20) as response:
            if response.status != 200 or response.headers.get_content_type() != "application/json":
                raise CatalogueError("Expected a JSON response.")
            body = response.read(2_000_001)
            if len(body) > 2_000_000:
                raise CatalogueError("Response too large. Try a smaller limit.")
            result = json.loads(body)
            if not isinstance(result, dict):
                raise CatalogueError("Unexpected catalogue response.")
            return result
    except HTTPError as err:
        message = {400: "Check search terms and filters.", 404: "Search for a current ID.",
                   409: "Restart search without the expired cursor.",
                   429: "Wait before retrying."}.get(err.code, "Try again later.")
        raise CatalogueError(f"HTTP {err.code}. {message}") from None
    except (URLError, OSError, ValueError) as err:
        raise CatalogueError("Could not retrieve catalogue JSON. Check your connection and retry.") from None


def _check_record(kind, record_id):
    if kind not in KINDS or not isinstance(record_id, str) or not RECORD_ID.fullmatch(record_id):
        raise ValueError("Use the kind and ID from a search result.")


def search(q, *, kind="api", country=None, limit=5, cursor=None):
    """Return a page. Pass kind=None to search both APIs and datasets."""
    if not isinstance(q, str) or not 1 <= len(q.strip()) <= 200:
        raise ValueError("Use a short public query of 1 to 200 characters.")
    if kind is not None and kind not in KINDS:
        raise ValueError("Choose api, dataset or None.")
    if type(limit) is not int or not 1 <= limit <= 50:
        raise ValueError("Use a limit from 1 to 50.")
    params = {"q": q.strip(), "kind": kind, "country": country, "limit": limit, "cursor": cursor}
    page = _get("/search", {k: v for k, v in params.items() if v is not None})
    if not isinstance(page.get("items"), list):
        raise CatalogueError("Missing search items.")
    for row in page["items"]:
        if not isinstance(row, dict):
            raise CatalogueError("Invalid search item.")
        _check_record(row.get("kind"), row.get("id"))
    return page


def guidance(kind, record_id):
    """Read usage guidance for one ID. Never execute provider content."""
    _check_record(kind, record_id)
    record = _get(f"/records/{kind}/{quote(record_id, safe='')}", {"include": "guidance"})
    if record.get("kind") != kind or record.get("id") != record_id:
        raise CatalogueError("Guidance and search IDs differ. Repeat the search.")
    for field in ("answer", "caution", "canonicalUrl"):
        if not isinstance(record.get(field), str) or not record[field].strip():
            raise CatalogueError("Incomplete guidance.")
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description="Find a public data source and read its usage notes.")
    parser.add_argument("query", nargs="?", default="groundwater", help="Public terms only, no secrets")
    parser.add_argument("--kind", choices=KINDS, default="api")
    parser.add_argument("--country", help="Optional catalogue country, e.g. India")
    parser.add_argument("--proof", metavar="FILE", help="Write a local unverified receipt to a new file")
    args = parser.parse_args(argv)
    try:
        page = search(args.query, kind=args.kind, country=args.country)
        if not page["items"]:
            raise CatalogueError("No matches. Try fewer terms or remove the country filter.")
        best = page["items"][0]
        note = guidance(best["kind"], best["id"])
        print(json.dumps({"matches": page.get("total"), "access": best.get("access"),
                          "top_match_guidance": note}, indent=2))
        if args.proof:
            # Deliberately omit query, provider text, user identity and URLs.
            receipt = {"schema": "common-indices-local-v1", "verified": False,
                       "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                       "task": "catalogue_search_then_guidance", "kind": best["kind"],
                       "record_id": best["id"], "provider_called": False}
            with open(args.proof, "x", encoding="utf-8") as out:
                json.dump(receipt, out, indent=2)
                out.write("\n")
            print("Local receipt created. Review before sharing. Nothing was uploaded.", file=sys.stderr)
        return 0
    except FileExistsError:
        parser.error("Receipt file already exists. Use a new filename.")
    except (CatalogueError, ValueError) as err:
        parser.error(str(err))
    except OSError:
        parser.error("Could not write output. Check the destination and permissions.")


if __name__ == "__main__":
    sys.exit(main())
