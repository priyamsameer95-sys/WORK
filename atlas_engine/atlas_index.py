"""Build an immutable fielded companion index. All derivations are traceable to catalog fields."""

import os
import re
import json
import sqlite3
import tempfile
import time
from functools import lru_cache
from pathlib import Path
from .storage import DATA, Catalog, v2, fold, key, reviewed_coverage

VERSION = "atlas-1"
# Ambiguous names are looked up only against the named publisher or collection.
NAMES = {
    "world development indicators": "WDI World Bank",
    "world bank indicators": "Worldbank",
    "global findex database": "Findex Global Financial Inclusion",
    "who": "World Health Organization",
    "world health organization": "WHO",
    "usgs": "United States Geological Survey",
    "nasa": "National Aeronautics and Space Administration",
    "noaa": "National Oceanic and Atmospheric Administration",
    "abs": "Australian Bureau of Statistics",
    "eurostat": "Statistical Office European Union",
    "national statistical office": "NSO",
    "national crime records bureau": "NCRB",
    "open government data india": "Data.gov.in OGD",
    "ministry of statistics and programme implementation": "MoSPI",
    "international monetary fund": "IMF",
    "oecd": "Organisation for Economic Co-operation and Development",
    "european central bank": "ECB",
    "food and agriculture organization": "FAO",
    "indian space research organisation": "ISRO",
    "india meteorological department": "IMD",
    "uk met office": "United Kingdom Meteorological Office",
    "reserve bank of india": "RBI",
    "hugging face": "HuggingFace",
}
WORDS = {
    "children": "child",
    "women": "woman",
    "men": "man",
    "families": "family",
    "people": "person",
    "indices": "index",
    "geographies": "geography",
    "flights": "flight",
    "flying": "flight",
    "fisheries": "fishery",
    "projected": "projection",
    "ranking": "rank",
    "rankings": "rank",
    "routes": "route",
    "routing": "route",
    "routed": "route",
    "cycling": "cycle",
    "died": "death",
    "deaths": "death",
    "dying": "death",
    "forecasting": "forecast",
    "forecasts": "forecast",
    "searching": "search",
    "predictions": "prediction",
    "predicted": "prediction",
    "predict": "prediction",
    "recorded": "record",
    "published": "publish",
    "monitoring": "monitor",
    "measured": "measure",
    "measurement": "measure",
    "measurements": "measure",
    "yearly": "annual",
    "annually": "annual",
    "historic": "historical",
    "updated": "update",
    "cities": "city",
    "currencies": "currency",
    "crises": "crisis",
    "countries": "country",
    "series": "series",
    "species": "species",
    "buses": "bus",
    "passengers": "passenger",
    "companies": "company",
    "paid": "paid",
    "prices": "price",
    "stationary": "stationary",
    "activities": "activity",
    "running": "run",
    "uses": "use",
    "lives": "live",
    "status": "status",
    "movies": "movie",
    "cases": "case",
    "places": "place",
    "services": "service",
    "addresses": "address",
    "licenses": "license",
    "licence": "license",
    "hours": "hour",
    "minutes": "minute",
    "breaches": "breach",
    "branches": "branch",
    "matches": "match",
    "boxes": "box",
}


@lru_cache(maxsize=160000 if os.getenv("ATLAS_INDEX_BUILD") else 0)
def stem(t):
    if t in WORDS:
        return WORDS[t]
    if t.isascii() and t.isalpha() and len(t) > 3:
        if t.endswith("ies") and len(t) > 4:
            return t[:-3] + "y"
        if t.endswith(("sses", "shes", "ches", "xes")):
            return t[:-2]
        if t.endswith("s") and not t.endswith(
            ("ss", "is", "us", "ics", "ness", "news", "ous", "as", "os")
        ):
            return t[:-1]
    return t


def normalize(s):
    return " ".join(stem(x) for x in fold(s).split())


def field(row, *fields):
    values = (x[:1600] for k in fields for x in v2._strings(row.get(k)))
    return " ".join(dict.fromkeys(values))


@lru_cache(maxsize=65536)
def aliases(name):
    text = fold(name)
    if text in NAMES:
        return NAMES[text]
    out = []
    for term in name.split("·"):
        words = [
            w
            for w in fold(term).split()
            if w not in ("of", "the", "and", "for", "on", "in", "a", "to", "de", "la")
        ]
        if 3 <= len(words) <= 8 and all(w.isalpha() for w in words) and term.istitle():
            out.append("".join(w[0] for w in words))
    return " ".join(out)


YEAR = re.compile(
    r"\b((?:18|19|20)\d{2})\s*(?:[-–—/]|to|through|until|a)\s*((?:18|19|20)\d{2})\b", re.I
)
CADENCE = re.compile(
    r"\b(biennial|daily|annual|annually|yearly|monthly|weekly|hourly|quarterly|fortnightly|real[- ]time)\b",
    re.I,
)
UNIT = re.compile(
    r"%|\b(percent(?:age)?|years?|kilograms?|kg|tonnes?|kwh|USD|EUR|INR|dollars?|rupees?|millimet(?:er|re)s?|km)\b",
    re.I,
)
POP = re.compile(r"\b(females?|males?|women|men|girls|boys|children|households?|adults?)\b", re.I)
EU_META = "https://ec.europa.eu/eurostat/cache/metadata/EN/env_wasgt_esms.htm"


def derive(row, reviewed=None):
    title = row["title"]
    years = YEAR.search(title)
    period = ("", "", "")
    if reviewed:
        period = (reviewed["coverage_start"], reviewed["coverage_end"], "reviewed")
    elif years and years[1] <= years[2]:
        period = (years[1], years[2], "title")
    cadence, origin = row.get("frequency") or "", ""
    if cadence:
        origin = "frequency"
    elif m := CADENCE.search(title):
        cadence, origin = m[0], "title"
    # Series metadata published by Eurostat, independent of the catalog import time.
    if row.get("catalog_key") == "euro" and row.get("identifier") in (
        "ten00110",
        "env_wasgen",
        "env_wastrt",
    ):
        cadence, origin = "biennial", EU_META
    unit = " ".join(dict.fromkeys(m[0].lower() for m in UNIT.finditer(title)))
    pop = " ".join(dict.fromkeys(m[0].lower() for m in POP.finditer(title)))
    return (*period, cadence, origin, unit, pop)


def record(row, n, verified):
    attrs = derive(row, verified)
    name = row.get("provider") or ""
    catalog = row.get("catalog") or ""
    acronyms = aliases(name) + " " + aliases(catalog)
    country = row.get("country") or ""
    refs = " ".join(
        x.get("label", "") for x in (row.get("source_references") or []) if isinstance(x, dict)
    )
    labels = field(row, "identifier", "registryId")
    title = normalize(row["title"])
    meta = field(
        row,
        "topic",
        "tags",
        "task",
        "category",
        "modality",
        "language",
        "protocol",
        "format",
        "license",
    )
    body = field(
        row,
        "description",
        "summary",
        "tasks",
        "uses",
        "creator",
        "parameters",
        "outputs",
        "usage",
        "inputNotes",
        "outputNotes",
    )
    access = v2.ACCESS.get(fold(row.get("access") or ""), "unknown")
    body = normalize(body + " " + refs)
    provider = normalize(name + " " + catalog)
    extra = normalize(meta + " " + attrs[3])
    hints = normalize(acronyms)
    place = normalize(country)
    flags = "keylessrecord" if access in ("keyless", "open") else "otherrecord"
    return (n, title, provider, body, normalize(labels), extra, place, hints, flags), (
        n,
        *attrs,
        access,
    )


def build(directory=DATA):
    start = time.monotonic()
    store = Catalog(directory / "catalog.pack")
    review = reviewed_coverage()
    destination = directory / "atlas.sqlite"
    with tempfile.NamedTemporaryFile(dir=directory, delete=False, suffix=".pending") as fp:
        p = Path(fp.name)
    db = sqlite3.connect(p)
    try:
        db.executescript(
            """
            PRAGMA journal_mode=OFF;
            PRAGMA synchronous=OFF;
            PRAGMA temp_store=FILE;
            PRAGMA cache_size=-125000;
            CREATE TABLE meta(k TEXT PRIMARY KEY,v TEXT);
            CREATE TABLE evidence(n INTEGER PRIMARY KEY,period_start TEXT,period_end TEXT,period_field TEXT,
                frequency TEXT,freq_field TEXT,unit TEXT,population TEXT,access TEXT);
            CREATE VIRTUAL TABLE catalog USING fts5(title,provider,body,identifier,category,place,alias,flags,
                tokenize="unicode61 categories 'L* N* M*' remove_diacritics 0");
            CREATE VIRTUAL TABLE services USING fts5(title,provider,body,identifier,category,place,alias,flags,
                content='',tokenize="unicode61 categories 'L* N* M*' remove_diacritics 0");
            """
        )
        for i in range(0, store.total, 2000):
            batch = []
            for n in range(i, min(i + 2000, store.total)):
                row = store.at(n)
                batch.append(record(row, n, review.get(key(row))))
            sql = "(rowid,title,provider,body,identifier,category,place,alias,flags) VALUES(?,?,?,?,?,?,?,?,?)"
            db.executemany("INSERT INTO catalog" + sql, (a for a, b in batch))
            db.executemany(
                "INSERT INTO services" + sql, (a for a, b in batch if a[0] < store.counts["apis"])
            )
            db.executemany("INSERT INTO evidence VALUES(?,?,?,?,?,?,?,?,?)", (b for a, b in batch))
            if not i % 100000:
                print(i, round(time.monotonic() - start, 1), flush=True)
        db.executescript(
            """
            CREATE VIRTUAL TABLE vocab USING fts5vocab(catalog, 'row');
            CREATE VIRTUAL TABLE service_vocab USING fts5vocab(services, 'row');
            CREATE INDEX by_period ON evidence(period_start,period_end) WHERE period_field != '';
            CREATE INDEX by_frequency ON evidence(frequency) WHERE frequency != '';
            CREATE INDEX by_population ON evidence(population) WHERE population != '';
            CREATE INDEX by_unit ON evidence(unit) WHERE unit != '';
            INSERT INTO catalog(catalog) VALUES('optimize');
            INSERT INTO services(services) VALUES('optimize');
            INSERT INTO catalog(catalog) VALUES('integrity-check');
            INSERT INTO services(services) VALUES('integrity-check');
        """
        )
        count, periods, freqs, populations, units = db.execute(
            """select count(*),sum(period_field!=''),
             sum(frequency!=''),sum(population!=''),sum(unit!='') from evidence"""
        ).fetchone()
        assert count == store.total == db.execute("select count(*) from catalog").fetchone()[0]
        assert store.counts["apis"] == db.execute("select count(*) from services").fetchone()[0]
        meta = dict(
            catalog=store.version,
            schema=VERSION,
            records=count,
            periods=periods,
            frequencies=freqs,
            populations=populations,
            units=units,
        )
        db.executemany("insert into meta values(?,?)", meta.items())
        db.commit()
        if db.execute("pragma quick_check").fetchone()[0] != "ok":
            raise ValueError("Broken companion index")
        db.close()
        os.replace(p, destination)
        print(
            json.dumps(
                dict(meta, seconds=round(time.monotonic() - start, 1), bytes=destination.stat().st_size)
            )
        )
    finally:
        db.close()
        p.unlink(missing_ok=True)
        store.close()


if __name__ == "__main__":
    build()
