"""Reviewed query transformations for Guided. Rules apply to concepts, never target IDs."""

import re
import unicodedata
from .storage import fold

LANGUAGE_HINTS = {
    "ou",
    "sont",
    "les",
    "quels",
    "quelles",
    "trouver",
    "donnees",
    "est",
    "comment",
    "donde",
    "como",
    "cuales",
    "buscar",
    "quiero",
    "datos",
    "puedo",
    "hay",
}
ARTICLES = {
    "les",
    "un",
    "une",
    "des",
    "la",
    "le",
    "du",
    "dans",
    "aux",
    "de",
    "et",
    "en",
    "los",
    "las",
    "el",
    "una",
    "del",
    "a",
    "al",
    "y",
    "para",
}
LINKS = {
    "iss": ["international space station"],
    "un": ["united nations"],
    "usa": ["united states"],
    "australian": ["australia"],
    "canadian": ["canada"],
    "british": ["uk", "united kingdom"],
    "american": ["usa", "united states"],
    "french": ["france"],
    "german": ["germany"],
    "brazilian": ["brazil"],
    "english": ["england"],
    "japanese": ["japan"],
    "italian": ["italy"],
    "postcode": ["postal areas", "postal area", "post code"],
    "postal": ["postcode", "post code"],
    "yearly": ["annual"],
    "forecasts": ["predictions", "prediction"],
    "forecast": ["predictions", "prediction"],
    "live": ["real time", "realtime"],
    "tide": ["tidal", "tides"],
    "tidal": ["tide", "tides"],
    "sound": ["acoustic", "audio"],
    "recording": ["recordings", "audio"],
    "precipitation": ["rainfall", "rain"],
    "sponsored": ["sponsor", "sponsors"],
    "cost": ["price", "prices", "pricing"],
    "price": ["cost", "prices"],
    "trade": ["trading", "exports", "imports"],
    "airport": ["airports", "aviation"],
    "aircraft": ["aviation", "airplane"],
    "tracking": ["track", "positions", "location", "flights"],
    "humidity": ["relative humidity"],
    "temperature": ["temperatures", "temp"],
    "hospital": ["hospitals"],
    "deaths": ["mortality", "death"],
    "births": ["birth", "natality"],
    "languages": ["language"],
    "elevation": ["altitude", "height"],
    "quake": ["earthquakes"],
    "quakeproof": ["seismic"],
}


def simplify(words):
    """Drop question framing without dropping dates, exclusions, or named places."""
    skip = {"much", "did", "please", "tell", "any", "some", "which", "about"}
    if len(LANGUAGE_HINTS.intersection(words)) >= 2:
        skip.update(ARTICLES | LANGUAGE_HINTS)
    if (
        words
        and words[0] == "who"
        and "who" not in words[1:]
        and any(w.endswith("ed") for w in words[1:])
    ):
        skip.add("who")
    return [w for w in words if w not in skip] or words


def enrich(groups):
    for g in groups:
        w = g[0]
        g.extend(v for v in LINKS.get(w, ()) if v not in g)
        if w.endswith("ed") and len(w) > 5:
            g.extend([w[:-2], w[:-1], w[:-2] + "s"])
        # Preserve script-specific spelling. For Korean, expose a particle-free variant.
        if re.fullmatch("[ᄀ-ᇿ]+", w):
            syllables = unicodedata.normalize("NFC", w)
            stem = re.sub("(에서|으로|와|과|은|는|을|를|의|에)$", "", syllables)
            if len(stem) >= 2 and stem != syllables:
                g.append(fold(stem))
    return groups


def korean_compounds(groups):
    # Consecutive nouns are often joined in Korean record titles.
    patterns = []
    for i, (a, b) in enumerate(zip(groups, groups[1:])):
        if all(re.fullmatch("[ᄀ-ᇿ]+", g[0]) for g in [a, b]):
            patterns.append(groups[:i] + [[a[-1] + b[-1]]] + groups[i + 2 :])
    return patterns[:3]


def relaxed(groups):
    """One optional descriptive qualifier at a time. Never drop places, dates, numbers or access."""
    if len(groups) < 4:
        return
    optional = {
        "metadata",
        "near",
        "nearby",
        "information",
        "historical",
        "tracking",
        "records",
        "location",
        "marks",
        "statistics",
        "report",
        "reports",
        "table",
        "series",
        "details",
        "database",
        "values",
        "위치",
    }
    optional = {fold(w) for w in optional}
    options = [i for i, g in enumerate(groups) if g[0] in optional]
    if options and len(groups) - len(options) >= 3:
        # Keep at least two thirds of requested concepts.
        if len(options) * 3 <= len(groups):
            yield [g for i, g in enumerate(groups) if i not in options], [groups[i][0] for i in options]
        for i in options[:3]:
            if len(options) > 1:
                yield groups[:i] + groups[i + 1 :], [groups[i][0]]
