"""Apply reviewed corrections only to rows held in the first pass."""

import json
from pathlib import Path


def read(path: Path):
    return json.loads(path.read_bytes())


def decisions(work):
    root = work / "pass2"
    accepted = {}
    held = {}
    qa = read(root / "qa/review.json")
    for area in ("maps", "civic", "stats", "ckan"):
        held.update(read(root / area / "holds.json"))
        for key, record in read(root / area / "records.json").items():
            patch = qa.get(key, {})
            if "hold" in patch:
                held[key] = patch["hold"]
                continue
            if record.get("scope") == "Publisher directory only":
                held[key] = (
                    "The publisher directory works but contains no published datasets."
                )
                continue
            if record.get("scope") == "Publisher catalogue snapshot":
                held[key] = (
                    "A publisher snapshot exists. Direct retrieval timed out during the recheck."
                )
                continue
            if key in ("2471", "1882"):
                held[key] = (
                    "The alternative map catalog did not confirm the submitted imagery service."
                    if key == "2471"
                    else "The legacy service only returned data over unencrypted HTTP on a nonstandard port."
                )
                continue
            if "provider" in patch:
                old = record["provider"]
                for field in ("title", "summary"):
                    record[field] = record[field].replace(old, patch["provider"])
                record["provider"] = patch["provider"]
            if "source" in patch:
                record["source"] = patch["source"]
                assert record["layer"] == patch["layer"]
                record["evidence"] = [
                    e
                    for e in record["evidence"]
                    if e["label"] != "Sample item metadata"
                ]
                record["summary"] = (
                    "Browse the public map catalog for "
                    + record["provider"]
                    + ". The linked sample is “"
                    + patch["title"]
                    + "”."
                )
                record["uses"][1] = (
                    "Check the update date and service type of “"
                    + patch["title"]
                    + "” before refreshing a local map."
                )
            if patch.get("caution"):
                record["caution"] = (
                    patch["caution"]
                    + " Access to individual map layers is unconfirmed."
                )
            record["recovery"] = record.get("recovery") or (
                "Publisher table"
                if record["format"] == "HTML"
                else "Publisher resource"
            )
            accepted[key] = record
    assert len(accepted) + len(held) == 1157 and not accepted.keys() & held.keys()
    return accepted, held
