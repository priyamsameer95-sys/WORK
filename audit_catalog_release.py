"""Offline comparison of a candidate catalog with a trusted public release."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
import lzma
from pathlib import Path
import random
import socket
import sqlite3
import statistics
import sys
import tempfile
import time
from unittest.mock import patch
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

from catalog_search import SUMMARY_FIELDS, search
from catalog_records import Catalog

SITE = "https://commonindices.com"
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def fail(message):
    raise ValueError(message)


def asset_path(root, url):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc != "commonindices.com" or parsed.query or parsed.fragment:
        fail("Unexpected public asset URL: " + url)
    path = (root / parsed.path.lstrip("/")).resolve()
    if not path.is_relative_to(root.resolve()):
        fail("Asset escapes baseline directory")
    return path


def read_xml(path):
    data = path.read_bytes()
    if path.name.endswith(".gz"):
        data = gzip.decompress(data)
    return ET.fromstring(data)


def file_digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def same_json(left, right):
    """Compare JSON values without conflating booleans, integers and floats."""
    return json.dumps(left, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False) == \
        json.dumps(right, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def sitemap_urls(baseline, candidate, db):
    base_index = baseline / "sitemap.xml"
    if file_digest(base_index) != file_digest(candidate / "sitemap.xml"):
        fail("Sitemap index changed")
    root = read_xml(base_index)
    if root.tag != NS + "sitemapindex":
        fail("Invalid sitemap index")
    children = [node.text for node in root.findall(NS + "sitemap/" + NS + "loc")]
    if not children or len(set(children)) != len(children):
        fail("Missing or duplicate sitemap children")
    expected_files = {urlsplit(url).path.lstrip("/") for url in children}
    if any(not name.startswith("sitemap-") or "/" in name for name in expected_files):
        fail("Invalid sitemap child path")
    actual_files = {p.name for p in candidate.glob("sitemap-*") if p.is_file()}
    if expected_files != actual_files:
        fail("Candidate sitemap child file set changed")
    counts = Counter()
    for child in children:
        src = asset_path(baseline, child)
        dst = candidate / src.name
        if file_digest(src) != file_digest(dst):
            fail("Sitemap child changed: " + src.name)
        group = src.name.split("-")[1]
        if group not in ("apis", "datasets", "pages"):
            fail("Unexpected sitemap group")
        xml = read_xml(src)
        if xml.tag != NS + "urlset":
            fail("Invalid sitemap child: " + src.name)
        entries = xml.findall(NS + "url/" + NS + "loc")
        if not 1 <= len(entries) <= 50000:
            fail("Invalid sitemap child entry count: " + src.name)
        for entry in entries:
            url = entry.text
            if not url or not url.startswith(SITE + "/"):
                fail("Invalid sitemap URL")
            db.execute("INSERT INTO urls(url,kind) VALUES (?,?)", (url, group))
        counts[group] += len(entries)
        db.commit()
    verification = "googleb8eb0fb552c3fe7f.html"
    if (baseline / verification).read_bytes() != (candidate / verification).read_bytes():
        fail("Google verification file changed")
    return counts, len(children)


def iter_public_records(root, manifest, candidate=None):
    for kind in ("api", "dataset"):
        for part, info in enumerate(manifest[kind + "s"]["parts"], 1):
            path = asset_path(root, info["url"])
            payload = path.read_bytes()
            if len(payload) != info["bytes"] or hashlib.sha256(payload).hexdigest() != info["sha256"]:
                fail("Public part checksum mismatch: " + str(path))
            if candidate is not None:
                other = candidate / path.relative_to(root)
                if other.read_bytes() != payload:
                    fail("Candidate public part changed: " + str(other))
            if kind == "api":
                rows = json.loads(payload)["records"]
            else:
                rows = (json.loads(line) for line in gzip.decompress(payload).splitlines())
            count = 0
            for row in rows:
                if row.get("kind") != kind:
                    fail("Wrong baseline kind in part " + str(path))
                count += 1
                yield kind, part, count - 1, row
            if count != info["count"]:
                fail("Public part count mismatch: " + str(path))


def search_summaries(root):
    manifest = json.loads((root / "catalog/search/index.json").read_bytes())
    prefix = root / "catalog/search" / ("v%s-%s" % (manifest["version"], manifest["release"]))
    for path in sorted((prefix / "rows").glob("*.json.gz")):
        for item in json.loads(gzip.decompress(path.read_bytes())):
            yield item


def compare_assets(baseline, candidate, reader):
    for subdir in ("catalog/lookup", "catalog/search"):
        base = baseline / subdir
        old = sorted(p.relative_to(baseline).as_posix() for p in base.rglob("*") if p.is_file())
        new = sorted(p.relative_to(candidate).as_posix() for p in (candidate / subdir).rglob("*") if p.is_file())
        if not old or old != new:
            fail("Public asset file set changed: " + subdir)
        for name in old:
            raw = (baseline / name).read_bytes()
            if raw != (candidate / name).read_bytes():
                fail("Asset mismatch: " + name)
            if "/search/" in name and "/rows/" in name:
                # Search summaries are reconstructed from the ordinal record reader.
                continue
            private = reader.read_asset(name)
            if "/search/" in name and "/terms/" in name:
                try:
                    if gzip.decompress(raw) != lzma.decompress(private):
                        fail("Private search term mismatch: " + name)
                except (OSError, EOFError, lzma.LZMAError) as exc:
                    fail("Private search term is corrupt: " + name)
            elif raw != private:
                fail("Asset mismatch: " + name)
    if ((baseline / "catalog/index.json").read_bytes() != reader.read_asset("catalog/index.json")
            or (baseline / "catalog/index.json").read_bytes() != (candidate / "catalog/index.json").read_bytes()):
        fail("Private manifest mismatch")


def compare_search(baseline, reader):
    old = Catalog(lambda name: (baseline / name).read_bytes())
    cases = ["", "q=weather", "q=weather+without+a+key", "country=India&kind=dataset&limit=50",
             "q=91fe6d440e7188c8ae194941", "q=api-0108", "format=csv", "topic=weather",
             "provider=MoSPI", "access=unknown"]
    for query in cases:
        expected = search(query, old.read_asset, old.record)
        actual = search(query, reader.read_asset, reader.record, resolve_ordinal=reader.record_at)
        if expected != actual:
            fail("Search mismatch: " + query)
        if expected["nextCursor"]:
            follow = query + ("&" if query else "") + "cursor=" + expected["nextCursor"]
            if search(follow, old.read_asset, old.record) != search(follow, reader.read_asset, reader.record, resolve_ordinal=reader.record_at):
                fail("Search cursor mismatch: " + query)


def benchmark(baseline, manifest, pack):
    """Replay distinct records locally. Byte counts model prior public self-reads."""
    from catalog_http import dispatch
    from catalog_pack import open_catalog
    rand = random.Random(20261226)
    selected = {"api": [], "dataset": []}
    required = {}
    seen = Counter()
    for kind, _, _, row in iter_public_records(baseline, manifest):
        if not urlsplit(row["canonicalUrl"]).path.startswith("/record/"):
            continue
        if row["id"] in ("91fe6d440e7188c8ae194941", "a79195851636e2465d3a9d39"):
            required[row["id"]] = row
        seen[kind] += 1
        limit = 100 if kind == "api" else 900
        sample = selected[kind]
        if len(sample) < limit:
            sample.append(row)
        else:
            position = rand.randrange(seen[kind])
            if position < limit:
                sample[position] = row
    if len(selected["api"]) != 100 or len(selected["dataset"]) != 900:
        fail("Insufficient dynamic records for benchmark")
    if len(required) != 2:
        fail("Missing incident records for benchmark")
    for row in required.values():
        if all(item["id"] != row["id"] for item in selected["dataset"]):
            # Reserve distinct slots for both required examples.
            position = 0 if row["id"].startswith("91") else 1
            selected["dataset"][position] = row
    paths = []
    for kind in ("dataset", "api"):
        sample = selected[kind]
        rand.shuffle(sample)
        metadata = 100 if kind == "dataset" else 50
        for index, row in enumerate(sample):
            paths.append(urlsplit(row["metadataUrl"] if index < metadata else row["canonicalUrl"]).path)
    rand.shuffle(paths)
    metrics = {}
    old_io = {"bytes": 0, "requests": 0}

    def old_read(name):
        data = (baseline / name).read_bytes()
        old_io["bytes"] += len(data)
        old_io["requests"] += 1
        return data

    old = Catalog(old_read)
    new = open_catalog(pack)
    with patch.object(socket.socket, "connect", side_effect=AssertionError("Unexpected network access")), \
            patch.object(socket.socket, "connect_ex", side_effect=AssertionError("Unexpected network access")), \
            patch.object(socket, "create_connection", side_effect=AssertionError("Unexpected network access")):
        for round_name in ("cold", "repeat"):
            timings = {"baseline": [], "candidate": []}
            cpu = {"baseline": 0.0, "candidate": 0.0}
            prior_bytes = old_io["bytes"]
            prior_calls = old_io["requests"]
            for path in paths:
                responses = []
                for name, catalog in (("baseline", old), ("candidate", new)):
                    started = time.perf_counter()
                    cpu_started = time.process_time()
                    response = dispatch(catalog, path)
                    cpu[name] += time.process_time() - cpu_started
                    timings[name].append((time.perf_counter() - started) * 1000)
                    responses.append(response)
                if responses[0] != responses[1]:
                    fail("Benchmark response mismatch: " + path)
            result = {}
            for name in ("baseline", "candidate"):
                values = sorted(timings[name])
                result[name] = {"mean_cpu_ms": round(cpu[name] * 1000 / len(paths), 3),
                                "median_wall_ms": round(statistics.median(values), 3),
                                "p95_wall_ms": round(values[int(0.95 * (len(values) - 1))], 3)}
            result["baseline_modeled_public_reads"] = old_io["requests"] - prior_calls
            result["baseline_modeled_bytes"] = old_io["bytes"] - prior_bytes
            result["candidate_network"] = "blocked in replay process"
            metrics[round_name] = result
    return {"requests_per_round": len(paths), "mix": "800 dataset HTML, 100 dataset JSON, 50 API HTML, 50 API JSON",
            "seed": 20261226, "python": sys.version.split()[0], "measurements": metrics}


def run(baseline, candidate, pack, evidence, expected_counts=None, expected_sitemap=None,
        do_benchmark=True):
    from catalog_pack import open_catalog
    baseline = baseline.resolve(strict=True)
    candidate = candidate.resolve(strict=True)
    pack = pack.resolve(strict=True)
    if not baseline.is_dir() or not candidate.is_dir() or not pack.is_file():
        fail("Missing local input")
    evidence.mkdir(parents=True, exist_ok=True)
    reader = open_catalog(pack)
    manifest = json.loads((baseline / "catalog/index.json").read_bytes())
    expected_counts = expected_counts or {"apis": 11865, "datasets": 1012229}
    expected_sitemap = expected_sitemap or {"apis": 11865, "datasets": 1012229, "pages": 102}
    if manifest["counts"] != expected_counts:
        fail("Baseline counts changed; establish a new independently verified baseline")
    if reader.manifest()["counts"] != manifest["counts"]:
        fail("Reader manifest counts differ")
    with tempfile.TemporaryDirectory(prefix="ci-audit-") as tmp:
        db = sqlite3.connect(str(Path(tmp) / "audit.sqlite"))
        db.execute("CREATE TABLE urls (url TEXT PRIMARY KEY, kind TEXT NOT NULL)")
        db.execute("CREATE TABLE ids (kind TEXT NOT NULL, id TEXT NOT NULL, PRIMARY KEY(kind,id))")
        counts, children = sitemap_urls(baseline, candidate, db)
        if dict(counts) != expected_sitemap:
            fail("Sitemap counts differ from the independently recorded baseline")
        if expected_sitemap["datasets"] == 1012229 and children != 105:
            fail("Sitemap child count differs from the independently recorded baseline")
        compare_assets(baseline, candidate, reader)
        baseline_search = json.loads((baseline / "catalog/search/index.json").read_bytes())
        if baseline_search["api"] != manifest["counts"]["apis"] or baseline_search["dataset"] != manifest["counts"]["datasets"]:
            fail("Search and catalog counts differ")
        summaries = iter(search_summaries(baseline))
        seen = Counter()
        for kind, part, offset, row in iter_public_records(baseline, manifest, candidate):
            identity = row["id"]
            db.execute("INSERT INTO ids(kind,id) VALUES (?,?)", (kind, identity))
            deleted = db.execute("DELETE FROM urls WHERE url=? AND kind=?", (row["canonicalUrl"], kind + "s"))
            if deleted.rowcount != 1:
                fail("Missing or duplicate canonical URL for " + kind + " " + identity)
            result = reader.record(kind, identity)
            if not same_json(result, row):
                fail("Record differs: " + kind + " " + identity)
            ordinal = seen["api"] + seen["dataset"]
            if not same_json(reader.record_at(ordinal), row):
                fail("Ordinal record differs: " + kind + " " + identity)
            summary = next(summaries, None)
            if not same_json(summary, [row.get(field) for field in SUMMARY_FIELDS]):
                fail("Search summary differs: " + kind + " " + identity)
            seen[kind] += 1
            if seen[kind] % 100000 == 0:
                print("Verified %s %d records" % (kind, seen[kind]), flush=True)
                db.commit()
        if next(summaries, None) is not None:
            fail("Extra search summaries")
        if {k + "s": seen[k] for k in ("api", "dataset")} != manifest["counts"]:
            fail("Processed counts do not match manifest")
        remaining = db.execute("SELECT kind,count(*) FROM urls GROUP BY kind").fetchall()
        if any(kind != "pages" for kind, _ in remaining):
            fail("Unmatched listing sitemap URLs")
        compare_search(baseline, reader)
    replay = benchmark(baseline, manifest, pack) if do_benchmark else None
    result = {"status": "PASS", "api_records": seen["api"], "dataset_records": seen["dataset"],
              "sitemap_groups": dict(counts), "sitemap_children": children,
              "search_release": baseline_search["release"],
              "scope": "Offline record, sitemap, lookup, search assets and representative search parity",
              "benchmark": replay,
              "not_covered": ["WSGI and loopback", "production packaging", "Vercel preview"]}
    (evidence / "catalog-parity.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "candidate", "pack", "evidence"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    try:
        run(args.baseline, args.candidate, args.pack, args.evidence)
    except (ValueError, OSError, KeyError, sqlite3.Error, ET.ParseError) as exc:
        if args.evidence.is_dir():
            (args.evidence / "catalog-parity.json").write_text(
                json.dumps({"status": "FAIL", "error": str(exc)}, indent=2) + "\n")
        print("FAIL: " + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
