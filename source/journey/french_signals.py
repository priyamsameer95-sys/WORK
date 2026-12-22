"""Import public data.gouv.fr *catalog* audience metrics by exact service ID.

Run python3 -B french_signals.py --refresh for a new official export, or pass
--metadata FILE --csv FILE to reproduce a snapshot from an existing file pair.
Normal builds use the committed snapshot and require no external requests.
"""
import argparse
import base64
import csv
from datetime import datetime
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess

from card_parts import catalog

OUT = Path(__file__).with_suffix(".json")
CATALOG = "https://www.data.gouv.fr/datasets/catalogue-des-donnees-de-data-gouv-fr"
METADATA = "https://www.data.gouv.fr/api/1/datasets/catalogue-des-donnees-de-data-gouv-fr/"
RESOURCE = "322d1475-f36a-472d-97ce-d218c8f79092"
LATEST = "https://www.data.gouv.fr/api/1/datasets/r/" + RESOURCE
PREFIX = "https://www.data.gouv.fr/dataservices/"
# A few curated guides have an exact published URL but no registry code.
# Where the same service exists in fr-*, use the one registry listing only.
ADDITIONAL = {
    "api-0168": ("672cf651ab1def0132e0fc7d", "docs_url"),
    "api-0305": ("672cf655a474f2d73502b5ce", "docs_url"),
    "water-006": ("672cf69e20c9ae9747b40161", "source_url"),
    "water-007": ("672cf67955292111be09eff9", "source_url"),
}


def service_ids(packed):
    """Use stable catalog identities even if search result positions change."""
    index = {}
    for key in packed:
        if not re.fullmatch(r"s[0-9]+", key):
            continue
        for row in json.loads(gzip.decompress(base64.b64decode(packed[key]))):
            sid = row["service_id"]
            if sid.startswith("fr-") and row.get("source_key") == "fr":
                code, url = row["code"], row["source_url"]
            elif sid in ADDITIONAL:
                code, field = ADDITIONAL[sid]
                url = row.get(field, "")
            else:
                continue
            if code in index:
                raise ValueError("Duplicate data.gouv.fr service " + code)
            index[code] = (sid, url)
    return index


def export_resource(metadata):
    matches = [r for r in metadata["resources"] if r["id"] == RESOURCE]
    if len(matches) != 1:
        raise ValueError("Missing or duplicate data.gouv.fr dataservice export")
    record = matches[0]
    if (record["extras"]["csv-export:model"] != "dataservice"
            or record["format"] != "csv" or record["latest"] != LATEST
            or not re.fullmatch(r"https://static\.data\.gouv\.fr/resources/catalogue-des-donnees-de-data-gouv-fr/\d{8}-\d{6}/export-dataservice-\d{8}-\d{6}\.csv", record["url"])):
        raise ValueError("Unexpected data.gouv.fr dataservice export metadata")
    return record


def counter(value):
    # Missing, malformed and negative measurements never become synthetic zeroes.
    return int(value) if re.fullmatch(r"[0-9]{1,15}", value or "") else None


def compile_snapshot(metadata, body, services):
    resource = export_resource(metadata)
    checksum = resource["checksum"]
    if (len(body) != resource["filesize"] or checksum["type"] != "sha1"
            or hashlib.sha1(body).hexdigest() != checksum["value"]):
        raise ValueError("Export does not match the catalog metadata")
    rows = {}
    limit = csv.field_size_limit(8_000_000)
    try:
        reader = csv.DictReader(io.StringIO(body.decode("utf-8-sig"), newline=""), delimiter=";")
        for row in reader:
            code = row["id"]
            if code not in services or row["archived"].lower() != "false":
                continue
            sid, url = services[code]
            if row["url"] != url or not url.startswith(PREFIX):
                continue
            if sid in rows:
                raise ValueError("Duplicate data.gouv.fr record " + code)
            metrics = {k: counter(row["metric." + k]) for k in ("views", "reuses", "followers")}
            if any(v is not None for v in metrics.values()):
                rows[sid] = dict(id=code, source=url, **metrics)
    finally:
        csv.field_size_limit(limit)
    if not rows:
        raise ValueError("No exact data.gouv.fr matches")
    return {
        "source": CATALOG, "metadata_url": METADATA, "latest_url": LATEST,
        "export_url": resource["url"], "license": metadata["license"],
        "observed_at": datetime.fromisoformat(resource["last_modified"].replace("Z", "+00:00")).date().isoformat(),
        "sha256": hashlib.sha256(body).hexdigest(), "rows": dict(sorted(rows.items()))
    }


def fetch(url):
    return subprocess.check_output([
        "curl", "--fail", "--silent", "--show-error", "--proto", "=https",
        "--max-time", "60", "--max-filesize", "25000000", url
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", type=Path)
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    if args.refresh and not (args.metadata or args.csv):
        metadata = json.loads(fetch(METADATA))
        body = fetch(export_resource(metadata)["url"])
    elif not args.refresh and args.metadata and args.csv:
        metadata = json.loads(args.metadata.read_bytes())
        body = args.csv.read_bytes()
    else:
        parser.error("Use --refresh or supply both --metadata and --csv")
    snapshot = compile_snapshot(metadata, body, service_ids(catalog()))
    pending = OUT.with_suffix(".json.part")
    pending.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    pending.replace(OUT)
    print(snapshot["observed_at"], len(snapshot["rows"]), "data.gouv.fr services")


if __name__ == "__main__":
    main()
