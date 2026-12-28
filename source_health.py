"""Bounded checks of explicitly reviewed provider examples.

This module does not discover URLs, follow redirects, send credentials or call
providers during search. A reviewed manifest controls every outbound request.
"""
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from ipaddress import ip_address
import http.client
import json
from pathlib import Path
import socket
import ssl
from urllib.parse import urlsplit

MAX_REQUESTS = 100
MAX_PER_HOST = 4
MAX_BYTES = 131072
TIMEOUT = 8
MAX_AGE_HOURS = 48
SNAPSHOT = Path(__file__).resolve().parent / "source_health_snapshot.json"


def _timestamp(value):
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return None
        return parsed.astimezone(timezone.utc)
    except (AttributeError, ValueError):
        return None


@lru_cache(maxsize=4)
def _read_snapshot_cached(path, mtime_ns, size):
    try:
        obj = json.loads(Path(path).read_text(encoding="utf-8"))
        return obj if isinstance(obj, dict) and obj.get("version") == 1 else {}
    except (ValueError, OSError):
        return {}


def read_snapshot(path=SNAPSHOT):
    try:
        info = Path(path).stat()
        return _read_snapshot_cached(str(path), info.st_mtime_ns, info.st_size)
    except OSError:
        return {}


def lookup(kind, identity, snapshot=None, now=None):
    data = read_snapshot() if snapshot is None else snapshot
    rows = data.get("records", {})
    row = rows.get(f"{kind}:{identity}", {}) if isinstance(rows, dict) else {}
    keys = ("source_status", "check_scope", "last_checked_at", "last_verified_at")
    result = {k: row[k] for k in keys if isinstance(row.get(k), str)} if isinstance(row, dict) else {}
    if result.get("source_status"):
        checked = _timestamp(result.get("last_checked_at"))
        now = now or datetime.now(timezone.utc)
        if checked is None or not timedelta(0) <= now - checked <= timedelta(hours=MAX_AGE_HOURS):
            result["source_status"] = "stale"
    return result


def rank_status(row, now=None):
    """Return 0 for fresh validated samples, 2 for confirmed failure, else 1."""
    now = now or datetime.now(timezone.utc)
    checked = _timestamp(row.get("last_checked_at"))
    if not checked or not timedelta(0) <= now - checked <= timedelta(hours=MAX_AGE_HOURS):
        return 1
    if row.get("source_status") == "verified" and row.get("check_scope") == "api_sample":
        verified = _timestamp(row.get("last_verified_at"))
        if verified and verified == checked:
            return 0
    if row.get("source_status") == "unavailable_confirmed":
        return 2
    return 1


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    """Connect to the validated IP while validating TLS against the original hostname."""
    def __init__(self, host, address):
        super().__init__(host, 443, timeout=TIMEOUT, context=ssl.create_default_context())
        self.address = address

    def connect(self):
        sock = socket.create_connection((self.address, 443), timeout=TIMEOUT)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


def _request(url, expected_host):
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.hostname != expected_host
            or parsed.username or parsed.password or parsed.port not in (None, 443)
            or parsed.fragment):
        raise ValueError("Only approved HTTPS hosts and ports are allowed")
    addresses = socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)
    values = {r[4][0] for r in addresses}
    if not values or any(not ip_address(a).is_global for a in values):
        raise ValueError("Host does not resolve exclusively to public addresses")
    conn = _PinnedHTTPSConnection(parsed.hostname, sorted(values)[0])
    path = (parsed.path or "/") + (("?" + parsed.query) if parsed.query else "")
    try:
        conn.request("GET", path, headers={"Accept": "application/json", "User-Agent": "CommonIndicesSourceCheck/1.0"})
        response = conn.getresponse()
        body = response.read(MAX_BYTES + 1)
        return response.status, response.getheader("Content-Type", ""), body
    finally:
        conn.close()


def _field(value, path):
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def _has_path(value, path):
    return _field(value, path) is not None


def check_one(config, prior, now=None, request=_request):
    """Validate one approved example, retaining the last successful check on errors."""
    now = now or datetime.now(timezone.utc)
    stamp = now.isoformat(timespec="seconds").replace("+00:00", "Z")
    row = {"last_checked_at": stamp, "check_scope": "api_sample",
           "source_status": "unknown"}
    if isinstance(prior.get("last_verified_at"), str):
        row["last_verified_at"] = prior["last_verified_at"]
    try:
        status, content_type, body = request(config["url"], config["host"])
        if status in (401, 403):
            row["source_status"] = "access_required"
        elif status in (404, 410):
            previous_check = _timestamp(prior.get("last_checked_at"))
            confirmed = (prior.get("source_status") in ("unavailable_once", "unavailable_confirmed")
                         and previous_check and now - previous_check >= timedelta(hours=12))
            row["source_status"] = "unavailable_confirmed" if confirmed else "unavailable_once"
        elif status == 429:
            row["source_status"] = "rate_limited"
        elif status >= 500:
            row["source_status"] = "temporary_error"
        elif status == 200 and "json" in content_type.lower() and len(body) <= MAX_BYTES:
            data = json.loads(body)
            fields = config.get("required_fields", [])
            expected_values = config.get("expected_values", {})
            expected_types = config.get("expected_types", {})
            types = {"object": dict, "array": list, "string": str, "boolean": bool, "number": (int, float)}
            correct_types = all(name in types and isinstance(_field(data, field), types[name])
                                for field, name in expected_types.items())
            correct_values = all(_field(data, field) == value for field, value in expected_values.items())
            if fields and all(_has_path(data, field) for field in fields) and correct_types and correct_values:
                row.update(source_status="verified", last_verified_at=stamp)
            else:
                row["source_status"] = "mismatch_once"
        else:
            row["source_status"] = "mismatch_once"
        if row["source_status"] == "mismatch_once":
            previous_check = _timestamp(prior.get("last_checked_at"))
            if (prior.get("source_status") in ("mismatch_once", "unavailable_confirmed")
                    and previous_check and now - previous_check >= timedelta(hours=12)):
                row["source_status"] = "unavailable_confirmed"
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError, http.client.HTTPException):
        row["source_status"] = "temporary_error"
    return row


def run_checks(manifest, previous, now=None, request=_request):
    """Run up to 100 approved GETs, with no retries and at most four per host."""
    entries = manifest.get("checks", [])
    if not isinstance(entries, list) or len(entries) > MAX_REQUESTS:
        raise ValueError("Invalid or oversized check manifest")
    now = now or datetime.now(timezone.utc)
    records = dict(previous.get("records", {}))
    seen_hosts = {}
    stopped_hosts = set()
    seen_ids = set()
    for item in entries:
        kind, identity, host = item.get("kind"), item.get("id"), item.get("host")
        key = f"{kind}:{identity}"
        if kind not in ("api", "dataset") or not isinstance(identity, str) or not identity or not isinstance(host, str):
            raise ValueError("Invalid reviewed source")
        if key in seen_ids:
            raise ValueError("Duplicate source check")
        seen_ids.add(key)
        seen_hosts[host] = seen_hosts.get(host, 0) + 1
        if seen_hosts[host] > MAX_PER_HOST:
            raise ValueError("Per-host request budget exceeded")
        if host in stopped_hosts:
            continue
        records[key] = check_one(item, records.get(key, {}), now, request)
        if records[key].get("source_status") == "rate_limited":
            stopped_hosts.add(host)
    return {"version": 1, "generated_at": now.isoformat(timespec="seconds").replace("+00:00", "Z"), "records": records}


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="Check reviewed public source examples.")
    p.add_argument("manifest")
    p.add_argument("output")
    args = p.parse_args()
    manifest = json.loads(Path(args.manifest).read_text())
    result = run_checks(manifest, read_snapshot(args.output))
    Path(args.output).write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
