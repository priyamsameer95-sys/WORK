"""Public dataset use signals for Common Indices.

Run "python3 -B dataset_signals.py --refresh" to refresh the frozen snapshot.
The application and its regular build never contact providers for ranking.
One catalog-wide Socrata API request covers all ACT datasets. Downloads and
page views are separate portal counters. Neither measures successful API calls
or unique visitors. Missing and zero observations never enter the ranking.
"""

import argparse
import base64
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
import gzip
import json
from pathlib import Path
import re
import subprocess


HERE = Path(__file__).resolve().parent
SNAPSHOT = HERE / "dataset_signals.json"
DOMAIN = "www.data.act.gov.au"
CATALOG = "https://api.us.socrata.com/api/catalog/v1?domains=" + DOMAIN
BULK_URL = CATALOG + "&only=datasets&limit=1000"
PUBLIC_ID = re.compile(r"[a-z0-9]{4}-[a-z0-9]{4}")
METRICS = ("downloads", "views")


def _positions(packed):
    """Bind source IDs to this build, regardless of row ordering."""
    codes = {}
    for block in range(sum(bool(re.fullmatch(r"d[0-9]+", k)) for k in packed)):
        rows = json.loads(gzip.decompress(base64.b64decode(packed[f"d{block}"])))
        for offset, row in enumerate(rows):
            if row[0] != "act":
                continue
            code = row[1]
            if not PUBLIC_ID.fullmatch(code) or code in codes:
                raise ValueError("Missing or ambiguous ACT source ID")
            if row[11] != f"https://{DOMAIN}/d/{code}":
                raise ValueError("ACT source URL does not match the record ID")
            codes[code] = 384 * block + offset
    return codes


def _check_date(day):
    d = date.fromisoformat(day)
    if d > datetime.now(timezone.utc).date() or d.isoformat() != day:
        raise ValueError("Invalid snapshot date")
    return day


def _counts(values):
    if not isinstance(values, list) or len(values) != len(METRICS):
        raise ValueError("Missing dataset metrics")
    if any(type(n) is not int or not 0 <= n < 2**53 for n in values):
        raise ValueError("Bad dataset counter")
    return values


def build_snapshot(catalog, positions, day):
    entries = catalog["results"]
    if not entries or len(entries) != catalog["resultSetSize"]:
        raise ValueError("Incomplete ACT catalog, keeping the previous snapshot")
    records = {}
    for entry in entries:
        resource = entry["resource"]
        code = resource["id"]
        if entry["metadata"]["domain"] != DOMAIN or resource["type"] != "dataset":
            raise ValueError("Unexpected resource origin or type")
        if code not in positions:
            continue
        if code in records:
            raise ValueError("Duplicate resource ID in the provider response")
        records[code] = _counts([
            resource["download_count"], resource["page_views"]["page_views_total"]
        ])
    if not records or len(records) < 0.90 * len(positions):
        raise ValueError("Unexpectedly low overlap, review ACT dataset IDs before refreshing")
    return {"source": BULK_URL, "observed_at": _check_date(day),
            "metrics": list(METRICS), "records": records}


def _expand(snapshot, positions):
    if snapshot.get("source") != BULK_URL or snapshot.get("metrics") != list(METRICS):
        raise ValueError("Unrecognized dataset signal source or schema")
    day = _check_date(snapshot["observed_at"])
    rows = []
    for code, values in sorted(snapshot["records"].items()):
        if not PUBLIC_ID.fullmatch(code):
            raise ValueError("Invalid ACT dataset identifier")
        if code not in positions:
            continue
        for metric, value in zip(METRICS, _counts(values)):
            if value:
                rows.append(dict(id="act:" + code, index=positions[code],
                                 source="ACT Open Data", metric=metric, value=value,
                                 observed_at=day, period="lifetime", url=CATALOG + "&ids=" + code))
    return rows


def load_dataset_signals(packed):
    return _expand(json.loads(SNAPSHOT.read_text(encoding="utf-8")), _positions(packed))


def refresh(packed):
    # Require a complete provider response and date. Never date cached bytes
    # with today's build time. curl -q avoids loading a user's .curlrc.
    data = subprocess.run(
        ["curl", "-q", "--fail", "--silent", "--show-error", "--include",
         "--max-time", "60", "--max-filesize", "12582912", BULK_URL],
        check=True, stdout=subprocess.PIPE).stdout
    header, body = data.split(b"\r\n\r\n", 1)
    while body.startswith(b"HTTP/"):
        header, body = body.split(b"\r\n\r\n", 1)
    stamp = next(s[5:].strip() for s in header.decode("latin-1").splitlines()
                 if s.lower().startswith("date:"))
    day = parsedate_to_datetime(stamp).astimezone(timezone.utc).date().isoformat()
    positions = _positions(packed)
    snapshot = build_snapshot(json.loads(body), positions, day)
    rows = _expand(snapshot, positions)
    part = SNAPSHOT.with_suffix(".json.part")
    part.write_text(json.dumps(snapshot, sort_keys=True, separators=(",", ":")) + "\n",
                    encoding="utf-8")
    part.replace(SNAPSHOT)
    print(f"ACT Open Data, {day}: {len(snapshot['records'])}/{len(positions)} datasets, "
          f"{len(rows)} positive observations")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", required=True)
    parser.parse_args()
    from card_parts import catalog
    refresh(catalog())
