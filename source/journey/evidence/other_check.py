"""Regression checks for other.json. No network or private documentation cache needed."""
import collections
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pack_evidence as pack


def check():
    rows = {r["id"]: r for r in pack.inventory()
            if not r["id"].startswith(("kr-", "world-", "community-"))}
    records = pack.load_json(pack.BASE / "other.json")
    assert set(records) == set(rows) and len(rows) == 1337
    tasks = pack.load_json(pack.BASE / "other_tasks.json")
    assert all(set(entries) <= rows.keys() for entries in tasks.values())
    modes = collections.Counter()
    statuses = collections.Counter()
    n_operations = n_issuer = n_docs = 0
    for key, source in records.items():
        assert not pack.SENSITIVE.search(json.dumps(source, ensure_ascii=False)), key
        value = pack.validate(source, rows[key])
        assert all(value.get(k) for k in ("reason", "url", "purpose")), key
        assert "protocol" not in value and "sample" not in value, key
        if value.get("date"):
            datetime.date.fromisoformat(value["date"])
        ops = value.get("operations", [])
        assert len(ops) == len(source.get("operations", [])), key
        assert ops or len(value.get("concepts", [])) >= 2, key
        n_operations += len(ops)
        if key.startswith("in-setu-"):
            assert value["status"] == "snapshot" and ops, key
            n_issuer += 1
            n_docs += len(ops)
            for op in ops:
                assert op["method"] == "POST" and op["title"], key
                assert all(field[1] == "File format" for field in op.get("outputs", [])), key
                assert {"format", "txnId"} <= {
                    v[0] if isinstance(v, list) else v for v in op["inputs"]
                }, key
        statuses[value["status"]] += 1
        modes[pack.mode(value)] += 1
    assert (n_operations, n_issuer, n_docs) == (2119, 244, 809)
    print(len(rows), "records,", n_operations, "operations,", n_docs, "issuer operations")
    print(statuses)
    print(modes)


if __name__ == "__main__":
    check()
