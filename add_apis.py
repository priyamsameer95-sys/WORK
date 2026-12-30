"""Validate a reviewed API batch offline. Only --apply updates local release inputs."""
import argparse
import csv
from datetime import date
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit

from discovery_apis import _EMAIL, _SECRET, _link
from serve_extra import DOCS_ONLY, publication_rows, reasons

ROOT = Path(__file__).resolve().parent
FIELDS = tuple("title provider country topic summary source docs endpoint method format protocol "
               "access price license caution uses steps inputs outputs tags evidence checked scope "
               "verification reviewed".split())
LISTS = {"uses", "steps", "inputs", "outputs", "tags"}
LINKS = {"source", "docs", "endpoint", "evidence"}
ACCESS = ("No API key required", "API key required", "Account required", "Open access", "Keyless index")
COLUMNS = "id kind title country provider topic docs endpoint checked scope visual use_1 use_2".split()
ARCHIVE, LISTINGS, REPORT = "intake/catalog.json.gz", "intake/listings.csv", "report.json"
# Release 56bbf530. Keep all previously approved intake records in their original order.
BASE_APIS, BASE_DATASETS, BASE_INTAKE = 13099, 1012613, 1618
BASE_DIGEST = "d2de9eed97f0a9c104c80069ffca944721d6eab22a9935c74d636d9eee4509e8"


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return result


def _read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        if path.suffix.lower() == ".json":
            rows = json.load(stream, object_pairs_hook=_unique)
        elif path.suffix.lower() == ".csv":
            reader = csv.DictReader(stream, strict=True)
            header = reader.fieldnames or []
            if len(set(header)) != len(header):
                raise ValueError("Duplicate CSV header")
            rows = list(reader)
        else:
            raise ValueError("Use a .csv or .json file")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Provide at least one reviewed API in a CSV or JSON array")
    return rows


def _safe_url(value, key):
    # Use the publisher's HTTPS rules. Allow an explicit provider port and
    # field placeholders in an endpoint path or query, never in a hostname.
    try:
        parsed = urlsplit(value)
        if parsed.netloc.endswith(":") or (parsed.hostname or "").endswith((".corp", ".private", ".intranet")):
            return False
        if parsed.port is not None:
            if not parsed.port:
                return False
            parsed = parsed._replace(netloc=parsed.netloc.rsplit(":", 1)[0])
        if key == "endpoint":
            if parsed.fragment or re.search(r"(?i)%(?:25)*7[bd]", value):
                return False
            pattern = r"\{[A-Za-z_][\w.-]*\}"
            parsed = parsed._replace(path=re.sub(pattern, "field", parsed.path),
                                     query=re.sub(pattern, "field", parsed.query))
        return value.startswith("https://") and bool(_link(parsed.geturl()))
    except ValueError:
        return False


def _text(value, key):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Missing " + key)
    value = value.strip()
    if value.casefold() in {"unknown", "tbd", "todo", "n/a", "placeholder"}:
        raise ValueError("Replace placeholder in " + key)
    if len(value) > 2048 or re.search(r"[\x00-\x1f\x7f]", value) or value[0] in "=+-@":
        raise ValueError("Invalid text in " + key)
    decoded = unquote(unquote(value))
    if (_EMAIL.search(decoded) or _SECRET.search(decoded)
            or re.search(r"(?i)\b(?:sk-[a-z0-9_-]{16,}|AKIA[A-Z0-9]{16}|eyJ[\w-]+\.[\w-]+\.[\w-]+)", decoded)):
        raise ValueError("Possible credential or email in " + key)
    if key in LINKS:
        if not _safe_url(value, key) or re.search(r"(?i)[?&#](?:access_token|sig|credential|auth|code|pwd)=", decoded):
            raise ValueError("Expected a public HTTPS URL without credentials in " + key)
    elif "://" in decoded:
        raise ValueError("Put public links in the URL columns, not " + key)
    return value


def _route(url):
    # Query values are examples. Do not create a second listing for a new city or page.
    parts = urlsplit(url)
    if not parts.hostname:
        return ""
    default = 443 if parts.scheme == "https" else 80
    port = f":{parts.port}" if parts.port and parts.port != default else ""
    return parts.hostname.lower().rstrip(".") + port + unquote(parts.path).rstrip("/")


def _record(raw, topics):
    if not isinstance(raw, dict) or set(raw).difference(FIELDS):
        raise ValueError("Unexpected fields. Check the batch against intake/api-template.csv")
    row = {}
    for key in FIELDS:
        value = raw.get(key)
        if key in LISTS:
            if key == "tags" and value in (None, "", []):
                continue
            values = value.split("|") if isinstance(value, str) else value
            if not isinstance(values, list) or not values:
                raise ValueError("Expected a list in " + key)
            row[key] = [_text(v, key) for v in values]
        else:
            row[key] = _text(value, key)
    if row.pop("reviewed").casefold() != "yes":
        raise ValueError("Set reviewed=yes only after checking the source and evidence")
    if row["scope"] not in ("docs", "tested"):
        raise ValueError("scope must be docs or tested")
    row["scope"] = DOCS_ONLY if row["scope"] == "docs" else "Endpoint response checked"
    if row["scope"] != DOCS_ONLY and "{" in row["endpoint"]:
        raise ValueError("Use a concrete tested endpoint, or choose scope=docs for a template")
    try:
        checked = date.fromisoformat(row["checked"])
    except ValueError:
        checked = None
    if not checked or checked.isoformat() != row["checked"] or checked > date.today():
        raise ValueError("checked must be YYYY-MM-DD and cannot be in the future")
    if row["method"] not in ("GET", "POST", "HEAD", "PUT", "PATCH", "DELETE"):
        raise ValueError("Expected an uppercase HTTP method")
    if row["access"] not in ACCESS:
        raise ValueError("Choose access from " + ", ".join(ACCESS))
    topic = row["topic"].casefold()
    key = next((k for k, v in topics.items() if topic in (k.casefold(), v["label"].casefold())), None)
    if key is None:
        raise ValueError("Unknown topic. Choose a topic key or label from report.json")
    operation = row["method"] + " " + _route(row["endpoint"])
    identity = "ci-" + hashlib.sha256(operation.encode()).hexdigest()[:20]
    evidence = row["evidence"]
    row.update(id=identity, kind="api", status="ready", asOf=row["checked"],
               topicKey=key, topic=topics[key]["label"], check_scope=row["verification"],
               evidence=[{"label": "Review evidence", "url": evidence}],
               visual={"type": "structure", "title": "Request and response fields",
                       "source": evidence, "note": row["verification"],
                       "items": [["Inputs", ", ".join(row["inputs"])],
                                 ["Outputs", ", ".join(row["outputs"])]]})
    errors = list(reasons(row))
    if errors:
        raise ValueError(", ".join(errors))
    return row


def _listings(records):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, COLUMNS, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    for r in records:
        writer.writerow(dict(r, scope=r.get("scope") or r["verification"], visual=r["visual"]["type"],
                             use_1=r["uses"][0], use_2=r["uses"][1]))
    return output.getvalue().encode()


def approved_ids(records, report):
    """Check the original archive and reconstruct every subsequent operation."""
    base = json.dumps(records[:BASE_INTAKE], sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    if hashlib.sha256(base.encode()).hexdigest() != BASE_DIGEST:
        raise ValueError("Existing intake records changed or moved")
    ids = []
    for record in records[BASE_INTAKE:]:
        raw = {key: record.get(key) for key in FIELDS}
        raw.update(reviewed="yes", scope="docs" if record.get("scope") == DOCS_ONLY else "tested",
                   evidence=record["evidence"][0]["url"])
        if _record(raw, report["topics"]) != record:
            raise ValueError("Invalid appended API or inconsistent review evidence")
        ids.append(record["id"])
    if (len(set(ids)) != len(ids) or report["apis"] != BASE_APIS + len(ids)
            or report["datasets"] != BASE_DATASETS):
        raise ValueError("Unexpected appended API IDs or release totals")
    return ids


def release_additions(root=ROOT):
    return approved_ids(json.loads(gzip.decompress((root / ARCHIVE).read_bytes())),
                        json.loads((root / REPORT).read_bytes()))


def _replace(root, stage, originals):
    # The fixed backup directory also excludes concurrent applies. Leave it in
    # place on interrupted recovery so a human can restore the previous release.
    backup = root / "intake" / ".add-apis-backup"
    backup.mkdir()
    replaced = []
    try:
        for name, data in originals.items():
            if (root / name).read_bytes() != data:
                raise ValueError("Release changed during validation. Run again")
            shutil.copy2(root / name, backup / Path(name).name)
        for name in originals:
            os.replace(stage / Path(name).name, root / name)
            replaced.append(name)
    except BaseException:
        for name in reversed(replaced):
            os.replace(backup / Path(name).name, root / name)
        shutil.rmtree(backup)
        raise
    shutil.rmtree(backup)


def run(path, *, apply=False, root=ROOT):
    root = Path(root)
    batch = _read(Path(path))
    originals = {name: (root / name).read_bytes() for name in (ARCHIVE, LISTINGS, REPORT)}
    report = json.loads(originals[REPORT])
    records = json.loads(gzip.decompress(originals[ARCHIVE]))
    if _listings(records) != originals[LISTINGS].replace(b"\r\n", b"\n"):
        raise ValueError("intake/listings.csv does not match the release archive")
    with gzip.open(root / "Searchable-APIs.csv.gz", "rt", encoding="utf-8-sig", newline="") as stream:
        core = list(csv.DictReader(stream))
    ids = {r["id"] for r in core}
    if len(ids) != len(core) or len(core) != report["priorCatalog"]["apis"]:
        raise ValueError("Stale or duplicate core API IDs")
    routes = {(_route(r["url_or_example"] or r.get("source", "")), r.get("method", "").upper()):
              r["id"] for r in core}
    for row in records:
        if row["id"] in ids:
            raise ValueError("Duplicate release ID")
        ids.add(row["id"])
        routes[_route(row["endpoint"]), row["method"].upper()] = row["id"]
    added, errors = [], []
    for i, raw in enumerate(batch, 1):
        try:
            row = _record(raw, report["topics"])
            route = _route(row["endpoint"])
            previous = routes.get((route, row["method"])) or routes.get((route, ""))
            if previous:
                raise ValueError("Duplicate endpoint already listed as " + previous)
            if row["id"] in ids:
                raise ValueError("Duplicate ID " + row["id"])
            ids.add(row["id"])
            routes[route, row["method"]] = row["id"]
            added.append(row["id"])
            records.append(row)
        except ValueError as error:
            errors.append(f"Record {i}: {error}")
    if errors:
        raise ValueError("\n".join(errors))
    updated = dict(report, apis=report["apis"] + len(added))
    approved_ids(records, updated)
    # Keep hand-formatted historical counts and the priorCatalog offsets unchanged.
    report_bytes = re.sub(rb'("apis"\s*:\s*)\d+', lambda m: m[1] + str(updated["apis"]).encode(),
                          originals[REPORT], count=1)
    if json.loads(report_bytes) != updated:
        raise ValueError("Could not update the top-level API count safely")
    with TemporaryDirectory(dir=root if apply else None) as directory:
        stage = Path(directory)
        archive = stage / "catalog.json.gz"
        payload = json.dumps(records, ensure_ascii=False, separators=(",", ":")).encode()
        archive.write_bytes(gzip.compress(payload, mtime=0))
        publication_rows(updated, archive=archive, expansion=root / "expansion.json")
        if apply:
            (stage / "report.json").write_bytes(report_bytes)
            (stage / "listings.csv").write_bytes(_listings(records))
            _replace(root, stage, originals)
    return added


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("batch", type=Path, help="CSV or JSON array with one reviewed API per record")
    parser.add_argument("--apply", action="store_true", help="Update local release inputs after validation")
    args = parser.parse_args()
    try:
        ids = run(args.batch, apply=args.apply)
    except (OSError, ValueError, csv.Error, KeyError) as error:
        parser.exit(1, f"Import failed: {error}\n")
    print("Applied locally" if args.apply else "Dry run, no changes", f"({len(ids)} APIs)")
    print(*ids, sep="\n")


if __name__ == "__main__":
    main()
