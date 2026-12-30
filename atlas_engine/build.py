"""Build a disposable, version-checked retrieval index from an immutable Common Indices pack."""

from collections import Counter
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
from .storage import Catalog, DATA, SCHEMA, fold, v2, key, clean_source


def strings(record, fields):
    return " ".join(s[:1024] for k in fields for s in v2._strings(record.get(k)))


def index_row(row, ordinal):
    title = fold(row["title"])
    provider = fold(row.get("provider") or "")
    topic = fold(row.get("topic") or "")
    country = fold(row.get("country") or "")
    fmt = fold(row.get("format") or "")
    access = v2.ACCESS.get(fold(row.get("access") or ""), "unknown")
    desc = fold(strings(row, ("description", "summary", "tasks", "tags", "uses", "task")))
    other = fold(
        strings(
            row,
            (
                "catalog",
                "category",
                "parameters",
                "outputs",
                "usage",
                "protocol",
                "inputNotes",
                "outputNotes",
                "modality",
                "language",
                "license",
                "frequency",
            ),
        )
    )
    ids = {s.strip().casefold() for s in strings_list(row) if s.strip()}
    # Preserve case-folded punctuation in identifiers. Never decompose opaque IDs into search terms.
    alias = fold(strings(row, ("identifier", "registryId")))
    if row["kind"] == "api":
        alias += " " + fold(row["id"])
    flags = "nokey" if access in ("keyless", "open") else "other"
    date = row.get("date") or ""
    details = " ".join((other, fmt, date[:4] if date[:4].isdigit() else ""))
    return (
        (ordinal, title, provider, desc, alias, topic, country, details, flags),
        (
            ordinal,
            title,
            provider,
            topic,
            country,
            fmt,
            access,
            int(bool(clean_source(row.get("source")))),
            int(bool(row.get("reviewed"))),
            int(bool(row.get("exampleUrl"))),
            int(bool(row.get("license"))),
        ),
        [(s, ordinal) for s in sorted(ids)],
    )


def strings_list(row):
    return (row.get(k) or "" for k in ("id", "identifier", "registryId"))


def batch(db, items):
    db.executemany(
        "INSERT INTO ft(rowid,title,provider,summary,aliases,topic,place,details,flags) VALUES(?,?,?,?,?,?,?,?,?)",
        (r[0] for r in items),
    )
    db.executemany("INSERT INTO doc VALUES(?,?,?,?,?,?,?,?,?,?,?)", (r[1] for r in items))
    db.executemany("INSERT INTO ids VALUES(?,?)", (pair for r in items for pair in r[2]))


def build(directory=DATA):
    start = time.monotonic()
    cat = Catalog(directory / "catalog.pack")
    destination = directory / "index.sqlite"
    scratch = tempfile.NamedTemporaryFile(dir=directory, suffix=".building", delete=False)
    scratch.close()
    db = sqlite3.connect(scratch.name)
    try:
        db.executescript("""
        PRAGMA journal_mode=OFF;
        PRAGMA synchronous=OFF;
        PRAGMA cache_size=-160000;
        PRAGMA temp_store=FILE;
        CREATE TABLE meta(name TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE doc(n INTEGER PRIMARY KEY,title TEXT,provider TEXT,topic TEXT,country TEXT,
                         fmt TEXT,access TEXT,source INTEGER,reviewed INTEGER,example INTEGER,licensed INTEGER);
        CREATE TABLE ids(identifier TEXT, n INTEGER);
        CREATE VIRTUAL TABLE ft USING fts5(title,provider,summary,aliases,topic,place,details,flags,
                          content='', tokenize="unicode61 categories 'L* N* M*' remove_diacritics 0");
        """)
        seen = Counter()
        edits = set()
        for i in range(0, cat.total, 2500):
            items = []
            for n in range(i, min(i + 2500, cat.total)):
                row = cat.at(n)
                seen[row["kind"] + "s"] += 1
                if key(row) in cat.edits:
                    edits.add(key(row))
                items.append(index_row(row, n))
            batch(db, items)
            if i % 100000 == 0:
                print(f"{i:,} listings in {time.monotonic() - start:.1f}s", flush=True)
        if seen != cat.counts:
            raise ValueError("Incomplete catalog")
        db.executescript("""
        CREATE UNIQUE INDEX by_id ON ids(identifier,n);
        CREATE INDEX by_name ON doc(title);
        CREATE VIRTUAL TABLE lexicon USING fts5vocab(ft,'row');
        CREATE TABLE spell(term TEXT PRIMARY KEY,df INTEGER) WITHOUT ROWID;
        INSERT INTO spell SELECT term,doc FROM lexicon WHERE length(term) BETWEEN 4 AND 32
                            AND doc>=3 AND term NOT GLOB '*[^a-z]*';
        INSERT INTO ft(ft) VALUES('optimize');
        INSERT INTO ft(ft) VALUES('integrity-check');
        """)
        meta = dict(
            catalog=cat.version,
            schema=SCHEMA,
            listings=cat.total,
            corrections=len(edits),
            elapsed_s=round(time.monotonic() - start, 2),
            terms=db.execute("select count(*) from lexicon").fetchone()[0],
        )
        db.executemany("INSERT INTO meta VALUES(?,?)", meta.items())
        db.commit()
        if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Index verification failed")
        db.close()
        os.replace(scratch.name, destination)
        print(
            json.dumps(
                dict(meta, bytes=destination.stat().st_size, total_s=round(time.monotonic() - start, 2))
            )
        )
    finally:
        db.close()
        Path(scratch.name).unlink(missing_ok=True)
        cat.close()


if __name__ == "__main__":
    build()
