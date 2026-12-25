"""Check retained intake evidence and replay complete source snapshots in dry-run mode."""
import argparse
from contextlib import nullcontext
import hashlib
import json
from pathlib import Path

from card_parts import catalog, dest
from .catalogue import HERE, STORE, collect, groups
from .dataset_review import load_alias_review
from .verify import decode


def batch_coverage(store, manifest):
    """Distinguish manifests, verified bytes, and missing historical inputs."""
    batches = {}
    for name, item in manifest.items():
        path = store / name
        if path.is_file():
            checksum = hashlib.sha256(path.read_bytes()).hexdigest()
            status = "verified" if checksum == item["sha256"] else "digest mismatch"
        else:
            status = "missing"
        batches[name] = dict(item, status=status)
    return batches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batches", type=Path, default=STORE, help="Directory of archived intake batches")
    parser.add_argument("--replay", action="store_true", help="Re-evaluate the complete historical selected inputs")
    parser.add_argument("--ledger", type=Path, help="Write one disposition per available input row as JSON Lines")
    args = parser.parse_args()
    if args.ledger and not args.replay:
        parser.error("--ledger requires --replay")

    manifest = json.loads((HERE / "intake.json").read_bytes())
    coverage = batch_coverage(args.batches, manifest)
    packed = catalog()
    def block(key):
        return decode(packed[key])
    baseline = json.loads((dest / "expansion.json").read_bytes())
    stats = baseline["stats"]
    original_count = stats["original"]["datasets"]
    decisions, counts = load_alias_review(block, original_count)
    dataset_count = original_count + stats["added"]["datasets"] - counts["pending"]
    selected = [v for v in coverage.values() if v["selected"]]
    unselected = [v for v in coverage.values() if not v["selected"]]
    unavailable = [name for name, b in coverage.items() if b["selected"] and b["status"] != "verified"]
    report = {
        "release": {
            "originalApis": stats["original"]["apis"], "originalDatasets": original_count,
            "storedApis": stats["original"]["apis"] + stats["added"]["apis"],
            "storedDatasets": original_count + stats["added"]["datasets"],
            "activeApis": stats["apis"], "activeDatasetsAfterAliasReview": dataset_count,
            "datasetAliasReview": counts,
        },
        "datasetIntake": {
            "selectedBatches": len(selected), "selectedCandidates": sum(b["records"] for b in selected),
            "unselectedBatches": len(unselected), "unselectedCandidates": sum(b["records"] for b in unselected),
            "verifiedSelectedBatches": len(selected) - len(unavailable),
            "unavailableSelectedBatches": unavailable,
            "historicalDatasetRejections": stats["excluded"]["datasetCandidates"],
            "exactReplayAvailable": not unavailable,
        },
        "batches": coverage,
    }
    if args.replay and not unavailable:
        with (args.ledger.open("w", encoding="utf-8") if args.ledger else nullcontext()) as ledger:
            def write_record(kind, source, native_id, status, **attributes):
                ledger.write(json.dumps(dict(kind=kind, source=source, nativeId=native_id, status=status, **attributes),
                                        ensure_ascii=False, separators=(",", ":")) + "\n")
            record = write_record if ledger else None
            candidate_groups = groups(args.batches, manifest, record, exact=True)
            replay = collect(block, block("head"), original_count, dest, dry=True,
                             source_groups=candidate_groups, record=record, review=(decisions, counts))
        report["replayBeforeWorkbookEnrichment"] = replay["stats"]
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 2 if args.replay and unavailable else 0


if __name__ == "__main__":
    raise SystemExit(main())
