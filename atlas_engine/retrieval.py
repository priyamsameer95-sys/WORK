"""Query parsing, release-bound identities and evidence for the Atlas ranker."""

import json
import re
import hashlib
from pathlib import Path
from urllib.parse import urlencode
from .storage import DATA, Store, facts, fold, v2, reviewed_coverage, read_snapshot

KINDS = ("all", "api", "dataset")
# Generic query scaffolding. Keep content words, numbers and geography.
FILLER = (
    set(
        """please show me my find give get search need want looking look up where could would
i we you do does data public list all which what about retrieve see provide information tell there
available obtain download look""".split()
    )
    | v2.STOP_WORDS
)
SYNONYMS = {
    "bike": ["bicycle", "cycling"],
    "bikes": ["bicycles", "bicycle", "cycling"],
    "bicycle": ["bike", "cycling"],
    "bus": ["buses"],
    "rail": ["railway", "train"],
    "car": ["automobile", "vehicle"],
    "fuel": ["petrol", "diesel"],
    "subdivision": ["sub division", "sub divisional"],
    "postcode": ["postal code", "zip code", "pincode"],
    "hotspots": ["heat detections", "active fires"],
    "wildfire": ["forest fire", "wildfires"],
    "uk": ["united kingdom"],
    "usa": ["united states"],
    "us": ["united states"],
    "indian": ["india"],
    "bharat": ["india"],
    "भारत": ["india"],
    "पानी": ["water"],
    "भूजल": ["groundwater"],
    "मौसम": ["weather"],
    "mausam": ["weather"],
    "बारिश": ["rainfall"],
    "मंडी": ["mandi"],
    "कीमत": ["price"],
    "भाव": ["price"],
    "वर्षा": ["rainfall"],
    "जनसंख्या": ["population"],
    "प्रदूषण": ["pollution"],
    "स्तर": ["level"],
    "rainfall": ["precipitation", "rain"],
    "rain": ["rainfall", "precipitation"],
    "earthquakes": ["seismic", "earthquake"],
    "quake": ["earthquake"],
    "quakes": ["earthquakes"],
    "groundwater": ["ground water", "water table"],
    "meteo": ["weather"],
    "currency": ["currencies", "exchange rate"],
    "forex": ["exchange rate", "currency"],
    "aqi": ["air quality"],
    "ndvi": ["vegetation index"],
    "cpi": ["consumer price index"],
    "gdp": ["gross domestic product"],
    "unemployment": ["jobless"],
    "zip": ["postal", "postcode"],
    "books": ["book"],
    "mandi": ["agmarknet"],
    "co2": ["carbon dioxide"],
}
PHRASES = {
    "water table": "groundwater",
    "ground water": "groundwater",
    "open meteo": "openmeteo",
    "foreign exchange": "forex",
    "air quality index": "aqi",
    "zip code": "postcode",
    "gross domestic product": "gdp",
    "consumer price index": "cpi",
}


# Quoted MATCH operands only. Untrusted queries never supply FTS operators or identifiers.
def quoted(term):
    return '"' + term.replace('"', '""') + '"'


def variants(word):
    values = [word] + SYNONYMS.get(word, [])
    if word.isascii() and word.isalpha() and len(word) > 3:
        if word.endswith("ies"):
            values.append(word[:-3] + "y")
        elif word.endswith("s") and not word.endswith(("ss", "us", "is", "ics", "news", "nss")):
            values.append(word[:-1])
        elif not word.endswith("s"):
            values.append(word + "s")
    return list(dict.fromkeys(values))


def spell(db, word):
    """Correct unknown alphabetic words using a single edit or one displaced letter."""
    if not re.fullmatch("[a-z]{5,24}", word) or word in SYNONYMS:
        return word
    if db.execute("SELECT 1 FROM lexicon WHERE term=?", (word,)).fetchone():
        return word
    edits = set()
    for i in range(len(word) + 1):
        left, right = word[:i], word[i:]
        if right:
            edits.add(left + right[1:])
        if len(right) >= 2:
            edits.add(left + right[1] + right[0] + right[2:])
        for c in "abcdefghijklmnopqrstuvwxyz":
            edits.add(left + c + right)
            edits.add(left + c + right[1:])
    # A displaced letter can span more than one adjacent transposition.
    moved = set()
    for i, c in enumerate(word):
        stem = word[:i] + word[i + 1 :]
        moved.update(stem[:j] + c + stem[j:] for j in range(len(word)))
    edits.update(moved)
    options = []
    edits = sorted(edits)
    for i in range(0, len(edits), 400):
        chunk = edits[i : i + 400]
        sql = "SELECT term,df FROM spell WHERE term IN (" + ",".join("?" * len(chunk)) + ")"
        options.extend(db.execute(sql, chunk))
    if not options and len(word) >= 8:
        names = set()
        for i in range(0, len(edits), 400):
            chunk = edits[i : i + 400]
            sql = "SELECT DISTINCT title FROM doc WHERE title IN (" + ",".join("?" * len(chunk)) + ")"
            names.update(row[0] for row in db.execute(sql, chunk))
        if len(names) == 1:
            return names.pop()
    options.sort(key=lambda a: (-a[1], a[0]))
    if not options or options[0][1] < 8 or len(options) > 1 and options[0][1] < 2 * options[1][1]:
        return word
    return options[0][0]


def group_terms(words):
    groups = []
    i = 0
    while i < len(words):
        for k in (3, 2):
            phrase = " ".join(words[i : i + k])
            if i + k <= len(words) and phrase in PHRASES:
                groups.append([phrase, PHRASES[phrase]])
                i += k
                break
        else:
            groups.append(variants(words[i]))
            i += 1
    return groups


# Curated concept variants for Guided. Preserve numbers and required qualifiers.
CONNECTORS = set("में के की का से को पर मुझे कैसे पता करें चाहिए और लिए क्या हैं है दिखाओ दिखाएं many each".split())
CONCEPTS = {
    "lat": ["latitude", "coordinates"],
    "lon": ["longitude", "coordinates"],
    "lng": ["longitude", "coordinates"],
    "latitude": ["lat", "coordinates"],
    "longitude": ["lon", "lng", "coordinates"],
    "timings": ["stop times", "timetable", "schedules", "arrival"],
    "timetable": ["schedule", "schedules"],
    "schedule": ["scheduled", "timetable"],
    "trains": ["rail", "railway", "railways"],
    "train": ["rail", "railway", "railways"],
    "people": ["population", "ridership"],
    "ride": ["ridership", "passenger"],
    "rides": ["ridership", "trips"],
    "year": ["annual", "yearly"],
    "month": ["monthly"],
    "day": ["daily"],
    "hour": ["hourly"],
    "week": ["weekly"],
    "annual": ["yearly"],
    "बैंक": ["bank"],
    "ब्रांच": ["branch"],
    "शाखा": ["branch"],
    "आज": ["daily", "today"],
    "भाव": ["prices", "rate", "rates"],
    "दाम": ["price", "prices"],
    "मौसम": ["forecast"],
    "प्रदूषण": ["air quality"],
    "जनसंख्या": ["census"],
    "बारिश": ["rain"],
    "किताब": ["book"],
    "भूकंप": ["earthquake", "earthquakes"],
}


def concepts(groups):
    for group in groups:
        term = group[0]
        group.extend(v for v in CONCEPTS.get(term, []) if v not in group)
        if re.fullmatch(r"[1-9][0-9]{3,8}", term) and not 1900 <= int(term) <= 2099:
            # A thin space used as a thousands separator is tokenized by the index.
            group.append(f"{int(term):,}".replace(",", " "))
    return groups


def parse(q, kind, limit, filters):
    if not isinstance(q, str) or not q.strip() or len(q) > 200:
        raise ValueError("Enter a search of 1–200 characters.")
    if kind not in KINDS or type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Use kind all, api or dataset and limit 1–20.")
    if set(filters) - set(v2.FACETS):
        raise ValueError("Unknown filter.")
    params = urlencode(
        dict(q=q.strip(), limit=limit, **({} if kind == "all" else {"kind": kind}), **filters)
    )
    try:
        return params, v2._query(params)
    except v2.SearchError as e:
        raise ValueError(str(e)) from e


def clean_terms(text):
    return [w for w in dict.fromkeys(fold(v2.NO_KEY.sub(" ", text)).split()) if w not in FILLER]


def match_count(text, groups):
    padded = " " + text + " "
    return sum(any(" " + v + " " in padded for v in g) for g in groups)


def build_answer(results):
    if not results:
        return {
            "status": "abstain",
            "text": "No matching listing found. Try a provider name, fewer terms or a different filter.",
            "citations": [],
        }
    first = results[0]
    text = first["title"]
    if first["provider"] and first["provider"] != first["title"]:
        text += " — " + first["provider"]
    text += ". " + (first["access"] or "Access unconfirmed").rstrip(".") + "."
    if first["description"] and len(first["description"]) <= 260:
        text += " " + first["description"].strip().rstrip(".") + "."
    if first["accessClass"] == "index":
        text += " This covers the catalog only. Record access may require credentials."
    elif first["accessClass"] in ("keyless", "open"):
        text += " Check provider terms before reuse."
    if first.get("source_note"):
        text += " " + first["source_note"]
    return {
        "status": "listing",
        "text": text,
        "citations": list(
            dict.fromkeys(url for url in (first["canonicalUrl"], first["source"]) if url)
        ),
    }


def card(row, score, reasons):
    info = facts(row)
    result = {
        k: row.get(k) or ""
        for k in (
            "id",
            "kind",
            "title",
            "provider",
            "description",
            "access",
            "country",
            "topic",
            "format",
            "canonicalUrl",
            "metadataUrl",
            "identifier",
            "source_note",
        )
    }
    result.update(
        position=row.get("position"),
        source=info.get("source_url", ""),
        evidence=info,
        accessClass=v2.ACCESS.get(fold(result["access"]), "unknown"),
        score=round(score, 6),
        reasons=reasons,
    )
    # Instant search needs to know whether the record has an editable request.
    # Only the record page needs the actual definitions and defaults.
    if row["kind"] == "api" and row.get("previewControls"):
        result["hasPreviewControls"] = True
    return result


def ranking_version():
    # The code revision and the catalog release are independent cursor inputs.
    root = Path(__file__).resolve().parent
    names = ("atlas", "atlas_index", "build", "intent", "language", "translations",
             "retrieval", "semantics", "rerank", "storage")
    h = hashlib.sha256()
    h.update((root.parent/"fast_atlas.py").read_bytes())
    for path in [root/(n+".py") for n in names]+[root/"data"/n for n in ("public.json","tasks.json")]:
        h.update(path.read_bytes())
    for path in (root/"weights.json", DATA/"semantic"/"index.json"):
        if path.exists():
            h.update(path.read_bytes())
    return h.hexdigest()


class Engine:
    def __init__(self, store=None):
        self.store = s = store or Store()
        marker = DATA / "atlas-ready.json"
        if marker.is_file():
            meta = json.loads(marker.read_bytes())
            if meta["release"] != s.version:
                raise ValueError("Alias metadata is stale")
            self.fingerprint = meta["ranker"]
            refs = meta["refs"]
            self.tasks = [(n, list(map(set, phrases))) for n, phrases in refs["tasks"]]
            self.public = refs["public"]
            self.coverage = {int(n): data for n,data in refs["coverage"].items()}
            self.health = set(refs["health"])
            return
        self.fingerprint = ranking_version()
        self.tasks = []
        for ident, phrases in json.loads((Path(__file__).parent / "data/tasks.json").read_text()).items():
            n = s.raw.ordinal("api", ident)
            if n is None and ":" in ident:
                source, token = ident.split(":", 1)
                for row in s.db.execute("SELECT n FROM ids WHERE identifier=?", (token.casefold(),)):
                    if s.at(row[0]).get("catalog_key") == source:
                        n = row[0]
                        break
            if n is not None:
                self.tasks.append((n, [set(clean_terms(a)) for a in phrases]))
        self.public = {}
        for item in json.loads((Path(__file__).parent / "data/public.json").read_text()):
            n = s.raw.ordinal(item["kind"], item["id"])
            if n is not None:
                for a in [item["ref"], *item["aliases"]]:
                    self.public.setdefault(fold(a), set()).add(n)
        self.coverage = {s.raw.ordinal(*k.split(":", 1)): ev for k, ev in reviewed_coverage().items()}
        self.health = {
            s.raw.ordinal(*k.split(":", 1)): ev for k, ev in read_snapshot().get("records", {}).items()
        }
