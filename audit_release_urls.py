"""Offline URL freeze guard for the saved 11622d0 build.

This checks generated files and catalog addresses. It never fetches a URL,
contacts a search engine or infers live route behavior from local files.
"""
import argparse
from collections import Counter
import csv
import gzip
from hashlib import sha256
from html.parser import HTMLParser
from itertools import zip_longest
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET

SITE = "https://commonindices.com"
N = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
BASELINE = "11622d0e87c83ec365e24f2ba8180deaeba8a6bb"
# Sorted lines of: relative POSIX path, one space, SHA-256 of the exact file, LF.
TREE = "28ec2425fe727ecc4d1bce8fc2d7d1913178fc824ce475de12966576ef1cddb7"
CONTROLS = ("robots.txt", "googleb8eb0fb552c3fe7f.html")
EXPECTED = {"api": 11865, "dataset": 1012229}
ADDRESSES = ("canonicalUrl", "metadataUrl", "interactiveUrl")


def inventory(root):
    result = {}
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Symlink in public files: {path.relative_to(root)}")
        if path.is_file():
            digest = sha256()
            with path.open("rb") as f:
                for block in iter(lambda: f.read(1024 * 1024), b""):
                    digest.update(block)
            result[path.relative_to(root).as_posix()] = digest.hexdigest()
    return result


def fingerprint(files):
    h = sha256()
    for name, digest in sorted(files.items()):
        h.update(f"{name} {digest}\n".encode())
    return h.hexdigest()


def table(path, header, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def compare_files(old, new, output, report, fail):
    changes = []
    totals = Counter()
    for name in sorted(old.keys() | new.keys()):
        before, after = old.get(name), new.get(name)
        action = "retained" if before == after else "added" if not before else "removed" if not after else "modified"
        totals[action] += 1
        if action != "retained":
            changes.append((name, action, before, after))
    table(output / "file-changes.csv", ("path", "status", "baseline_sha256", "candidate_sha256"), changes)
    report["files"] = {"baseline": len(old), "candidate": len(new),
                       **{k: totals[k] for k in ("retained", "modified", "added", "removed")}}
    removed = sorted(old.keys() - new.keys())
    if removed:
        fail(f"{len(removed)} missing public paths, including {removed[0]}")
    report["controls"] = {}
    for name in CONTROLS:
        identical = name in old and old[name] == new.get(name)
        report["controls"][name] = dict(identical=identical, baseline=old.get(name), candidate=new.get(name))
        if not identical:
            fail(f"Changed or missing site control: {name}")
    report["immutable"] = {}
    for prefix in ("records/", "catalog/search/v2-"):
        paths = [k for k in old if k.startswith(prefix)]
        changed = sorted(k for k in paths if old[k] != new.get(k))
        report["immutable"][prefix] = dict(checked=len(paths), identical=len(paths)-len(changed))
        if changed:
            fail(f"{len(changed)} immutable {prefix} paths removed or changed, including {changed[0]}")


def compare_maps(root, old, new, output, report, fail):
    index = ET.parse(root / "sitemap.xml").getroot()
    children = [entry.findtext(N+"loc", "") for entry in index]
    if (index.tag != N+"sitemapindex" or len(children) != 105 or len(set(children)) != 105
            or any(not re.fullmatch(re.escape(SITE)+r"/sitemap-(?:apis|datasets|pages)-\d+\.xml(?:\.gz)?", loc)
                   for loc in children)):
        raise ValueError("Invalid reference sitemap index")
    expected = {"sitemap.xml", *(loc[len(SITE)+1:] for loc in children)}
    actual = {key for key in new if key.startswith(("sitemap-", "sitemap.xml"))}
    names = sorted(expected | actual)
    rows, changed = [], []
    counts = Counter()
    for name in names:
        same = name in expected and name in old and old[name] == new.get(name)
        if not same:
            changed.append(name)
        count = None
        if name == "sitemap.xml":
            count = len(children)
        elif name in expected:
            opener = gzip.open if name.endswith(".gz") else open
            with opener(root / name, "rb") as stream:
                count = sum(1 for _, element in ET.iterparse(stream) if element.tag == N+"url")
            counts[name.split("-")[1]] += count
        rows.append((name, count, old.get(name), new.get(name), same))
    table(output / "sitemap-hashes.csv",
          ("path", "baseline_entries", "baseline_sha256", "candidate_sha256", "identical"), rows)
    report["sitemaps"] = dict(expected=len(expected), found=len(actual), identical=len(names)-len(changed),
                              changed=changed, baselineEntries=dict(counts), totalEntries=sum(counts.values()))
    if changed:
        fail("Sitemap file set or bytes changed: "+", ".join(changed[:5]))


class Signals(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.canonicals, self.robots, self.anchors = [], [], Counter()
        self.titles, self.snippets, self.in_title = [], [], False
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_data(self, data):
        if self.in_title:
            self.titles[-1] += data

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag == "title":
            self.in_title = True
            self.titles.append("")
        if tag == "meta" and a.get("name", "").lower() == "description":
            self.snippets.append(a.get("content", ""))
        if tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonicals.append(a.get("href"))
        if tag == "meta" and a.get("name", "").lower() in ("robots", "googlebot", "bingbot"):
            self.robots.append((a["name"].lower(), a.get("content", "")))
        if a.get("id"):
            self.anchors[a["id"]] += 1
        if tag == "a" and a.get("name") and a["name"] != a.get("id"):
            self.anchors[a["name"]] += 1


def compare_html(base, candidate, old, new, report, fail):
    counts = Counter(checked=0, canonicalChanges=0, robotsChanges=0, anchorChanges=0, titleChanges=0, descriptionChanges=0)
    for name in sorted(old):
        if not name.endswith(".html") or name not in new:
            continue
        counts["checked"] += 1
        if old[name] == new[name]:
            continue
        a, b = Signals(base / name), Signals(candidate / name)
        if a.titles != b.titles:
            counts["titleChanges"] += 1
            fail("Changed title: "+name)
        if a.snippets != b.snippets:
            counts["descriptionChanges"] += 1
            fail("Changed description: "+name)
        if a.canonicals != b.canonicals:
            counts["canonicalChanges"] += 1
            fail("Changed canonical: "+name)
        if a.robots != b.robots:
            counts["robotsChanges"] += 1
            fail("Changed robots metadata: "+name)
        if any(b.anchors[key] != count for key, count in a.anchors.items()):
            counts["anchorChanges"] += 1
            fail("Existing anchor missing or duplicated: "+name)
    report["staticHtml"] = dict(counts)


def records(root):
    manifest = json.loads((root / "catalog/index.json").read_bytes())
    counts = Counter()
    for kind, pattern in (("api", r"catalog/services/\d+\.json"), ("dataset", r"catalog/data/\d+\.jsonl\.gz")):
        for part in manifest[kind+"s"]["parts"]:
            url = part["url"]
            if not re.fullmatch(re.escape(SITE)+"/"+pattern, url):
                raise ValueError("Invalid feed part URL")
            data = (root / url[len(SITE)+1:]).read_bytes()
            if len(data) != part["bytes"] or sha256(data).hexdigest() != part["sha256"]:
                raise ValueError("Feed part checksum failed: "+url)
            rows = (json.loads(data)["records"] if kind == "api"
                    else map(json.loads, gzip.decompress(data).splitlines()))
            n = 0
            for row in rows:
                if row["kind"] != kind or not row["id"]:
                    raise ValueError("Invalid record identity in "+url)
                n += 1
                yield row
            if n != part["count"]:
                raise ValueError("Unexpected feed part count: "+url)
            counts[kind] += n
        if counts[kind] != manifest["counts"][kind+"s"]:
            raise ValueError("Incorrect manifest record count: "+kind)


def compare_records(base, candidate, report, fail):
    counts, matches = Counter(), Counter()
    # Matching ordinals also protects the position-based interactive URLs and search ordering.
    for i, (before, after) in enumerate(zip_longest(records(base), records(candidate))):
        if (before is None or after is None or before["kind"] != after["kind"] or before["id"] != after["id"]):
            raise ValueError(f"Catalog roster or order changed at ordinal {i}")
        counts[before["kind"]] += 1
        for key in ADDRESSES:
            if before[key] == after[key]:
                matches[key] += 1
            else:
                fail(f"{key} changed for {before['kind']}/{before['id']}")
    report["catalog"] = dict(counts=dict(counts), checked=sum(counts.values()), identical=dict(matches))
    if counts != EXPECTED:
        fail(f"Unexpected catalog counts: {dict(counts)}")


def audit(baseline, candidate, evidence):
    base, target, output = (Path(p).resolve() for p in (baseline, candidate, evidence))
    if (not base.is_dir() or not target.is_dir() or base == target
            or output.is_relative_to(base) or output.is_relative_to(target)):
        raise ValueError("Use two distinct dist trees and an evidence folder outside both")
    output.mkdir(parents=True, exist_ok=True)
    report = {"status": "FAIL", "baselineCommit": BASELINE, "errors": [], "failureCount": 0}

    def fail(message):
        report["failureCount"] += 1
        if len(report["errors"]) < 20:
            report["errors"].append(message)

    try:
        old, new = inventory(base), inventory(target)
        report.update(baselineTree=fingerprint(old), candidateTree=fingerprint(new))
        if report["baselineTree"] != TREE:
            raise ValueError("Reference is not the locked 11622d0 local rebuild. Check the toolchain and inputs.")
        compare_files(old, new, output, report, fail)
        compare_maps(base, old, new, output, report, fail)
        compare_html(base, target, old, new, report, fail)
        compare_records(base, target, report, fail)
    except (OSError, ValueError, TypeError, KeyError, ET.ParseError, EOFError) as error:
        fail(str(error))
    if not report["failureCount"]:
        report["status"] = "PASS"
    (output / "release-urls.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("baseline", "candidate", "evidence"):
        parser.add_argument("--"+key, type=Path, required=True)
    try:
        report = audit(**vars(parser.parse_args()))
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return int(report["status"] != "PASS")


if __name__ == "__main__":
    sys.exit(main())
