"""Apply reviewed changes to legacy dataset visibility without moving rows."""
import json
from collections import Counter
from pathlib import Path


REVIEW = Path(__file__).with_name("dataset-alias-review.json")


def load_alias_review(block, original_count, path=REVIEW):
    """Check reviewed positions against the original provider identifiers."""
    review = json.loads(path.read_bytes())
    if review["originalDatasets"] != original_count:
        raise ValueError("Original positions changed. Recheck the dataset alias review.")
    decisions = {}
    pages = {}
    counts = Counter()
    for reason, rows in review["groups"].items():
        if not rows:
            continue
        restore = review["reasons"][reason]["restore"]
        for position, target, catalog, code, target_code in rows:
            if position in decisions or not 0 <= target < position < original_count:
                raise ValueError(f"Invalid dataset alias at position {position}")
            for number, expected_id in ((position, code), (target, target_code)):
                page, offset = divmod(number, 384)
                if page not in pages:
                    pages[page] = block("d" + str(page))
                actual = pages[page][offset][:2]
                if tuple(actual) != (catalog, expected_id):
                    raise ValueError(f"Dataset alias evidence mismatches position {number}")
            decisions[position] = (target, restore, reason)
            counts["restored" if restore else "pending"] += 1
    if any(target in decisions for target, _, _ in decisions.values()):
        raise ValueError("Legacy dataset alias targets must be canonical original positions")
    if sum(counts.values()) != review["reviewedAliases"]:
        raise ValueError("Legacy dataset alias review is incomplete")
    return decisions, dict(counts)


def reconcile_aliases(meta, decisions, counts):
    """Apply reviewed visibility and return whether the manifest changed."""
    aliases = meta["suppressed"]["d"]
    if set(aliases) - {str(position) for position in decisions}:
        raise ValueError("Found a legacy dataset alias without a review entry")
    changed = False
    for position, (target, restore, _) in decisions.items():
        key = str(position)
        previous = aliases.get(key)
        if previous is not None and previous != target:
            raise ValueError(f"Legacy dataset alias changed at position {position}")
        if restore and previous is not None:
            del aliases[key]
            changed = True
        elif not restore and previous is None:
            aliases[key] = target
            changed = True
    stats = meta["stats"]
    active = stats["original"]["datasets"] + stats["added"]["datasets"] - len(aliases)
    changed |= stats["datasets"] != active or stats["excluded"]["coreDatasets"] != len(aliases)
    stats["datasets"] = active
    stats["excluded"]["coreDatasets"] = len(aliases)
    if stats.get("datasetAliasReview") != counts:
        stats["datasetAliasReview"] = counts
        changed = True
    return changed
