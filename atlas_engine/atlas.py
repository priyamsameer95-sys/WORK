"""Evidence-aware multi-channel discovery for the local Common Indices catalog."""

import json
import math
import re
import time
from collections import Counter, defaultdict
from pathlib import Path
from .storage import fold, v2, ROOT
from .atlas_index import normalize
from .intent import Intent, INTERVAL, NO_KEY_RE, limits
from .translations import translated_terms
from .retrieval import parse, quoted, card, build_answer, clean_terms
from .language import korean_compounds

DEFAULTS = dict(lexical=0.30, semantic=0.25, intent=0.20, evidence=0.15, quality=0.10)
FIELDS = ("title", "provider", "body", "identifier", "category", "place", "alias")
OP_ID = re.compile(
    r"^(?:(?:api|community|water|kr|ci)-[\da-f]+|[0-9a-f]{24}|(?:in|se|fi|dk|eu|no)[- ]\d{3})$", re.I
)
SPARSE = {
    "any",
    "something",
    "anything",
    "including",
    "related",
    "about",
    "topic",
    "list",
    "more",
    "misc",
    "provide",
    "only",
    "official",
    "following",
}
GENTLE = {
    "research",
    "right",
    "help",
    "find",
    "something",
    "anything",
    "present",
    "exists",
    "information",
    "concerning",
    "still",
    "able",
    "instead",
    "describe",
    "read",
    "please",
    "display",
    "view",
    "details",
    "use",
    "check",
    "track",
    "learn",
    "explore",
    "study",
    "analyse",
    "analyze",
    "look",
    "offer",
    "tell",
    "access",
    "common",
    "provide",
    "request",
    "receive",
    "match",
    "given",
    "whether",
    "show",
    "look",
    "give",
    "locate",
    "searchable",
    "allow",
    "allows",
    "specific",
    "datum",
    "figure",
    "according",
    "between",
    "browse",
    "when",
    "distinguish",
    "data",
    "info",
    "listing",
    "know",
    "wanted",
    "including",
    "number",
    "many",
    "each",
    "available",
    "query",
    "see",
    "compare",
    "name",
    "useful",
    "need",
    "work",
    "using",
    "how",
    "much",
    "happened",
    "example",
    "stay",
    "fall",
    "detail",
    "task",
    "find",
    "give",
    "direct",
    "get",
    "return",
    "obtain",
    "having",
    "something",
    "anyone",
    "based",
    "publicly",
    "simply",
    "see",
    "ask",
    "got",
    "made",
}
GENTLE.update(
    "according between figure distinguish include contain return appear supply report chart table release provide browse when but list available seek stood shown named allow request".split()
)
SOFT_WORDS = {
    "historical",
    "total",
    "rate",
    "value",
    "long",
    "time",
    "type",
    "term",
    "map",
    "metadata",
    "result",
    "amount",
    "tracking",
    "location",
    "area",
    "code",
    "lookup",
    "open",
}


def contains(text, w):
    return " " + w + " " in text


def expression(variants):
    return "(" + " OR ".join(quoted(w) for w in variants if w) + ")"


def match_field(fields, variants):
    for k, v in fields.items():
        for w in variants:
            if contains(v, w):
                return k, w
    return None, None


def score_row(features, weights, bonus):
    return sum(features[k] * weights[k] for k in DEFAULTS) + bonus


def load_weights():
    path = ROOT / "weights.json"
    if not path.exists():
        return DEFAULTS.copy()
    obj = json.loads(path.read_text())
    values = obj["weights"]
    if (
        set(values) != set(DEFAULTS)
        or not all(0.01 <= v <= 0.8 for v in values.values())
        or abs(sum(values.values()) - 1) > 1e-4
    ):
        raise ValueError("Invalid ranking weights")
    return values


class Atlas:
    def __init__(self, engine, *, window=32, observer=None):
        # Evaluation may subscribe to candidate ordinals. Production does not retain them.
        self.observer = observer
        self.window = window
        self.engine = engine
        self.store = engine.store
        self.weights = load_weights()
        self.semantic = None
        from .semantics import SemanticIndex
        model = SemanticIndex(self.store)
        if model.available:
            self.semantic = model
        from .rerank import Reranker

        reranker = Reranker()
        self.reranker = reranker if reranker.available else None
        self.caps = engine.store.counts["apis"]

    def search(self, q, kind, limit, filters, boosts, started):
        if not isinstance(q, str) or len(q) > 200 or not q.strip() or not fold(q):
            raise ValueError("Enter a query up to 200 characters.")
        alt = translated_terms(q)
        # A translated access requirement must constrain both retrieval paths.
        original = self.retrieve(
            q, kind, limit, filters, boosts, started, force_keyless=bool(NO_KEY_RE.search(alt))
        )
        if alt != q and fold(alt) and len(alt) <= 200 and original["answer"]["status"] != "listing":
            alt_run = self.retrieve(
                alt, kind, limit, filters, boosts, started, force_keyless=bool(NO_KEY_RE.search(q))
            )
            if alt_run["results"] and (
                not original["results"] or alt_run["answer"]["status"] == "listing"
            ):
                alt_run["query"] = q.strip()
                alt_run["notes"].insert(0, "Also searched for “" + alt + "”.")
                alt_run["interpretation"]["translation"] = alt
                original = alt_run
        original["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 2)
        return original

    def retrieve(self, q, kind, limit, filters, boosts, started, force_keyless=False):
        # Atlas supports longer questions while preserving the upstream facet grammar.
        if not isinstance(q, str) or len(q) > 200 or not q.strip() or not fold(q):
            raise ValueError("Enter a query up to 200 characters.")
        _, (_, _, _, _, facets, *_) = parse("query", kind, min(20, limit), filters)
        s = self.store
        intent = Intent(q, s)
        if force_keyless:
            intent.no_key = True
        notes = intent.notes
        stats = Counter()

        def complete(items):
            answer = build_answer(items)
            if items:
                first = items[0]
                if first.get("unconfirmed"):
                    answer["status"] = "partial"
                    note = "Unconfirmed requirements — " + ", ".join(first["unconfirmed"]) + "."
                    answer["text"] = "Possible source. " + answer["text"] + " " + note
                    notes.append(note)
                if first.get("scopeNote"):
                    answer["text"] += " " + first["scopeNote"]
                if first.get("evidence", {}).get("coverage_start"):
                    answer["text"] += (
                        " Coverage "
                        + first["evidence"]["coverage_start"]
                        + " to "
                        + first["evidence"]["coverage_end"]
                        + "."
                    )
            if intent.time or any(t in intent.flat.split() for t in ("realtime", "live")):
                notes.append("This search identifies sources. It does not fetch current observations.")
            if not items:
                answer["text"] = (
                    "No reliable catalog match. Check the requested scope, spelling or access requirement."
                )
            return dict(
                query=q.strip(),
                kind=kind,
                mode="atlas",
                release=s.version,
                ranker=self.engine.fingerprint[:12],
                filters=facets,
                results=items,
                answer=answer,
                notes=notes,
                interpretation=intent.describe(),
                diagnostics=dict(stats),
                semantic_enabled=self.semantic is not None,
                contextual_enabled=self.reranker is not None,
                elapsed_ms=round((time.perf_counter() - started) * 1000, 2),
            )

        def allowed(n):
            if n is None or (kind == "api" and n >= self.caps) or (kind == "dataset" and n < self.caps):
                return False
            if not intent.no_key and not facets:
                return True
            keys = set(v2._facet_keys(s.at(n)))
            return (not intent.no_key or bool({"f:access:keyless", "f:access:open"} & keys)) and all(
                "f:" + k + ":" + v in keys for k, v in facets.items()
            )

        raw = intent.text.strip()
        ids = [
            r[0]
            for r in s.db.execute("SELECT n FROM ids WHERE identifier=? ORDER BY n", (raw.casefold(),))
        ]
        public = self.engine.public.get(fold(raw), set())
        if not ids and public:
            ids = sorted(public)
        if not ids and OP_ID.fullmatch(raw):
            ids = [
                r[0]
                for r in s.db.execute(
                    "select rowid from ft where ft match ? limit 50", ("aliases:" + quoted(fold(raw)),)
                )
            ]
        if ids or OP_ID.fullmatch(raw):
            out = []
            for n in ids:
                if allowed(n):
                    item = card(s.at(n), 1, ["Exact identifier or reviewed alias"])
                    item["ordinal"] = n
                    item["matchStatus"] = "listing"
                    item["matchedFields"] = {"identifier": raw}
                    out.append(item)
                if len(out) >= limit:
                    break
            stats["exact"] = len(out)
            return complete(out)
        if not intent.usable:
            return complete([])
        exact = [
            r[0] for r in s.db.execute("SELECT n FROM doc WHERE title=? LIMIT 200", (intent.flat,))
        ]
        eligible = [n for n in exact if allowed(n)]
        if exact and not eligible and (intent.no_key or facets):
            # An unrelated single-word dataset must not block a generic API topic.
            in_scope = any(kind == "all" or (n < self.caps) == (kind == "api") for n in exact)
            freq = s.db.execute("SELECT doc FROM lexicon WHERE term=?", (intent.flat,)).fetchone()
            if in_scope and (not freq or freq[0] < 100):
                return complete([])
        groups = intent.groups
        db = s.atlas
        tasks = set()
        task_words = set(clean_terms(q))
        for n, names in self.engine.tasks:
            if task_words in names and allowed(n):
                tasks.add(n)
        pool = defaultdict(dict)
        for n in eligible:
            pool[n]["name"] = 1
        for n in tasks:
            pool[n]["task"] = 1
        # Use document frequencies for both anchor selection and field coverage.
        for g in groups:
            row = db.execute("select doc from vocab where term=?", (g.word,)).fetchone()
            g.count = row[0] if row else 0
            if not g.count and len(g.variants) > 1:
                g.count = max(
                    (
                        r[0]
                        for w in g.variants[1:]
                        for r in db.execute("select doc from vocab where term=?", (w,))
                    ),
                    default=0,
                )
            if not g.count and " " in g.word:
                g.count = 20
            g.weight = min(9.5, max(2.0, math.log((s.total + 1) / ((g.count or 300) + 1))))
            if g.word in GENTLE | SPARSE and not g.hard:
                g.weight *= 0.16
            elif g.soft:
                g.weight *= 0.68
        if all(g.word in GENTLE or g.word in SPARSE for g in groups) and not eligible and not tasks:
            return complete([])
        compact = [g for g in groups if g.word not in GENTLE | SPARSE or g.hard] or groups
        bag = [g for g in compact if g.count > 0]
        unk = [g for g in compact if not g.count]
        for g in unk:
            if not re.fullmatch("[a-z]{4,24}", g.word):
                continue
            edits = {
                g.word[:i] + g.word[i + 1] + g.word[i] + g.word[i + 2 :] for i in range(len(g.word) - 1)
            }
            hits = [
                (r[0], w) for w in edits for r in db.execute("SELECT doc FROM vocab WHERE term=?", (w,))
            ]
            if hits:
                count, best = max(hits)
                g.variants = tuple(
                    dict.fromkeys(g.variants + tuple(w for _, w in sorted(hits, reverse=True)[:3]))
                )
                notes.append("Also searched for “" + best + "”.")
                g.count = count
                bag.append(g)
        # One row per eligible type. Independent scoring distributions avoid dataset crowding.
        lexical = {}

        def fetch(table, clause, cap, channel, scale=1):
            if not clause:
                return []
            source = table
            rowid = table + ".rowid"
            predicates = [table + " MATCH ?"]
            args = [clause + (' AND flags:"keylessrecord"' if intent.no_key else "")]
            if table == "catalog":
                predicates.append(rowid + ">=" + str(self.caps))
            if facets:
                source += " CROSS JOIN docmirror.doc AS d"
                predicates.append("d.n=" + rowid)
                for field, value in facets.items():
                    if field != "format":
                        predicates.append("d." + field + "=?")
                        args.append(value)
            if facets and not any(r[1] == "docmirror" for r in db.execute("pragma database_list")):
                db.execute(
                    "ATTACH DATABASE ? AS docmirror",
                    (s.path.resolve().as_uri() + "?mode=ro&immutable=1",),
                )
            sql = (
                "SELECT "
                + rowid
                + ",bm25("
                + table
                + ",9,4,3,5,1.0,2,2.5,0) cost FROM "
                + source
                + " WHERE "
                + " AND ".join(predicates)
                + " ORDER BY cost,"
                + rowid
                + " LIMIT ?"
            )
            pairs = list(db.execute(sql, (*args, cap * (6 if "format" in facets else 1))))
            peak = max([-p[1] for p in pairs] + [1e-12])
            ret = []
            for n, cost in pairs:
                if "format" in facets and not allowed(n):
                    continue
                lexical[n] = max(lexical.get(n, 0.0), scale * (-cost / peak))
                pool[n][channel] = len(ret) + 1
                ret.append(n)
                if len(ret) >= cap:
                    break
            stats[channel] += len(ret)
            return ret

        # Preserve unstemmed technical identifiers and distinguish proper nouns from inflections.
        raw_content = list(dict.fromkeys(intent.surface.split()))
        if len(raw_content) <= 8 and any(g.count and g.count < 6000 for g in compact):
            expr = " AND ".join(quoted(x) for x in raw_content)
            low = self.caps if kind == "dataset" else 0
            high = self.caps if kind == "api" else s.total
            for (n,) in s.db.execute(
                "SELECT rowid FROM ft WHERE ft MATCH ? AND rowid>=? AND rowid<? LIMIT 32",
                ("{title provider}: (" + expr + ")", low, high),
            ):
                if allowed(n):
                    pool[n]["surface"] = 1
        rawwords = list(dict.fromkeys(normalize(intent.text).split()))
        core = [g for g in bag if g.word not in {"official", "only", "no", "except"}]
        if not core:
            core = bag
        methods = []
        if kind != "dataset":
            methods.append("services")
        if kind != "api":
            methods.append("catalog")
        variants = [expression(g.variants) for g in core]
        strict = " AND ".join(variants)
        for table in methods:
            cap = self.window
            short = "api" if table == "services" else "dataset"
            # Retrieve exact surface intersections independently of spoken-language parsing.
            if 2 <= len(rawwords) <= 11 and set(rawwords) != set(g.word for g in core):
                rawclause = " AND ".join(quoted(x) for x in rawwords)
                fetch(table, "{title provider}: (" + rawclause + ")", 18, short + "_literal")
            strict_hits = fetch(table, strict, cap, short + "_strong")
            if not strict_hits and len(core) > 1:
                for pattern in korean_compounds([list(g.variants) for g in core]):
                    if fetch(
                        table, " AND ".join(expression(g) for g in pattern), cap, short + "_compound"
                    ):
                        break
            if not strict_hits and len(core) > 1:
                # Match across fields, allowing optional words. Frequently used anchors
                # are intersected before scoring to limit cost on the full catalog.
                broad = sorted(core, key=lambda g: g.count)
                if table == "catalog":
                    broad = [g for g in broad if g.count <= 24000] or broad[:2]
                broad = broad[:10]
                terms = [expression(g.variants) for g in broad]
                if table == "catalog" and len(terms) >= 3 and sum(g.count for g in broad) > 26000:
                    a, b, *rest = terms
                    clause = (
                        "(("
                        + a
                        + " OR "
                        + b
                        + ") AND ("
                        + " OR ".join(rest)
                        + ")) OR ("
                        + a
                        + " AND "
                        + b
                        + ")"
                    )
                else:
                    clause = " OR ".join(terms)
                fetch(table, "(" + clause + ")", cap, short + "_broad", 0.84)
        vectors = {}
        if self.semantic and not (len(eligible) == 1 and len(compact) > 1):
            for n, sim in self.semantic.search(intent.original, kind=kind, limit=20, probes=64):
                n = int(n)
                if allowed(n):
                    vectors[n] = float(sim)
                    pool[n]["semantic"] = len(vectors)
            vectors.update(
                {
                    int(n): float(v)
                    for n, v in self.semantic.similarities(intent.original, list(pool)).items()
                }
            )
            stats["semantic"] = sum("semantic" in fields for fields in pool.values())
        if not pool:
            return complete([])
        stats["pool"] = len(pool)
        # All expensive feature work is bounded by the pooled candidate window.
        scored = []
        context_candidates = {}
        ids = list(pool)
        for start in range(0, len(ids), 300):
            sub = ids[start : start + 300]
            sql = (
                "select c.rowid as ord,c.*,e.* from catalog c join evidence e on e.n=c.rowid where c.rowid IN ("
                + ",".join("?" * len(sub))
                + ")"
            )
            for row in db.execute(sql, sub):
                n = row["ord"]
                if not allowed(n):
                    stats["filter"] += 1
                    continue
                context_candidates[n] = row
                vec = vectors.get(n)
                result = self.assess(
                    row, intent, pool[n], lexical.get(n, 0), vec, stats, boosts.get(n, 0)
                )
                if result:
                    scored.append(result)
        scored.sort(key=lambda x: (-x[0], x[1]))
        # Only weak or incomplete results need the extra pair model. Reassess them
        # through the same constraint gates, never through an unchecked bypass.
        if self.reranker and len(compact) >= 3 and (not scored or scored[0][4]):
            order = sorted(
                context_candidates, key=lambda n: (-(lexical.get(n, 0) + vectors.get(n, 0)), n)
            )
            shortlist = list(dict.fromkeys([x[1] for x in scored[:2]] + order))[:12]

            def passage(n):
                r = s.at(n)
                label = " ".join(
                    dict.fromkeys([r["title"], r.get("provider") or "", r.get("country") or ""])
                )
                body = r.get("description") or r.get("summary") or r.get("category") or ""
                return (label[:145] + " " + body[:170]).strip()[:192]

            pairs = self.reranker.score(intent.original, [passage(n) for n in shortlist])
            stats["context_compared"] = len(pairs)
            if pairs:
                reranked = dict(zip(shortlist, pairs))
                best = max(pairs)
                second = sorted(pairs, reverse=True)[1] if len(pairs) > 1 else best
                for n, logit in reranked.items():
                    if logit < best - 3.5:
                        continue
                    value = (logit, best, second)
                    adjusted = self.assess(
                        context_candidates[n],
                        intent,
                        pool[n],
                        lexical.get(n, 0),
                        vectors.get(n),
                        Counter(),
                        boosts.get(n, 0),
                        context=value,
                    )
                    if adjusted:
                        scored = [r for r in scored if r[1] != n]
                        scored.append(adjusted)
                        stats["context_reviewed"] += 1
                scored.sort(key=lambda x: (-x[0], x[1]))
        if self.observer is not None:
            self.observer(pool, [row[1] for row in scored])
        stats["accepted"] = len(scored)
        items = []
        seen = set()
        for value, n, features, bonus, missing, evidence, why, scope in scored:
            row = s.at(n)
            sig = (fold(row["title"]), fold(row["provider"]), row.get("source"), row["kind"])
            if sig in seen:
                continue
            seen.add(sig)
            item = card(row, value, why)
            item["ordinal"] = n
            if n in self.engine.coverage:
                item["evidence"].update(self.engine.coverage[n])
            for field in (
                "frequency",
                "freq_field",
                "period_start",
                "period_end",
                "period_field",
                "unit",
                "population",
            ):
                if evidence.get(field):
                    item["evidence"][field] = evidence[field]
            item.update(
                matchStatus="partial" if missing else "listing",
                matchedFields=evidence["matched"],
                components={k: round(v, 5) for k, v in features.items()},
                bonus=round(bonus, 5),
            )
            if missing:
                item["unconfirmed"] = missing
            if scope:
                item["scopeNote"] = " ".join(scope)
            items.append(item)
            if len(items) >= limit:
                break
        return complete(items)

    def assess(self, r, intent, channels, lexical, vec, stats, vote, context=None):
        n = r["ord"]
        is_api = n < self.caps
        groups = intent.groups
        fields = {k: " " + r[k] + " " for k in FIELDS if r[k]}
        title = fields.get("title", " ")
        alltext = " ".join(fields.values())
        exact = "name" in channels
        task = "task" in channels
        why = []
        if any(contains(alltext, normalize(w)) for w in intent.excluded):
            stats["excluded"] += 1
            return
        attrs = {
            k: r[k]
            for k in (
                "period_start",
                "period_end",
                "period_field",
                "frequency",
                "freq_field",
                "population",
                "unit",
            )
        }
        match = {}
        missing = []
        # Specific units of measure should not silently become totals.
        if re.search(r"\b(?:share|percent|percentage|proportion|fraction)\b", intent.flat) and (
            "%" not in r["unit"]
            and not any(
                contains(alltext, t)
                for t in ("percentage", "percent", "proportion", "share", "fraction", "ratio")
            )
        ):
            missing.append("proportion or percentage")
        if intent.bounds:
            document_bounds = limits(title + " " + fields.get("body", ""))
            for op, number in sorted(intent.bounds):
                if (op, number) in document_bounds:
                    match["comparison " + number] = {
                        "field": "title or description",
                        "term": op + " " + number,
                    }
                else:
                    if any(numeric == number for _, numeric in document_bounds):
                        stats["conflicting_bound"] += 1
                        return
                    missing.append("numeric condition " + op + " " + number)
        scope = []
        weight = sum(g.weight for g in groups) or 1.0
        cover = strong = title_mass = raw_mass = 0.0
        unknown = []
        required = []
        lexical_hits = 0
        for g in groups:
            field, word = match_field(fields, g.variants)
            if not field and " " in g.word and all(contains(alltext, w) for w in g.word.split()):
                field, word = "terms", g.word
            if (
                not field
                and g.word == "every"
                and any(
                    contains(alltext, x)
                    for x in ("monthly", "annual", "quarterly", "daily", "weekly", "hourly")
                )
            ):
                field, word = "frequency", "frequency expression"
            if (not field and g.word in {"percent", "percentage", "proportion", "fraction", "share"}
                    and "%" in r["unit"]):
                # A punctuation-only unit disappears from FTS. Use the original
                # title evidence, never infer a percentage from an arbitrary rate.
                field, word = "unit", "%"
            if not field and g.word == "lookup" and (" look " in alltext and " up " in alltext):
                field, word = "body", "look up"
            if not field and g.word in ("historical", "history") and r["period_field"]:
                field, word = "period", r["period_start"] + "–" + r["period_end"]
            if (
                not field
                and g.word.isnumeric()
                and len(g.word) == 4
                and r["period_field"]
                and r["period_start"][:4] <= g.word <= r["period_end"][:4]
            ):
                field, word = "period", g.word
            if not field and g.word.isdigit() and len(g.word) == 4:
                since = re.search(r"\bsince ((?:18|19|20)\d{2})\b", fields.get("body", ""))
                if since and since[1] <= g.word <= str(time.gmtime().tm_year):
                    field, word = "body", "since " + since[1]
                    scope.append("Start date stated by publisher. Individual years may have gaps.")
            if not field and any(k.endswith("_compound") for k in channels):
                if any(v in alltext for v in g.variants if len(v) >= 3):
                    field, word = "compound", g.word
            if (
                g.word in INTERVAL
                and r["frequency"]
                and normalize(r["frequency"]) in INTERVAL
                and normalize(r["frequency"]) != g.word
            ):
                stats["cadence"] += 1
                return
            if not field and task and not g.hard:
                field, word = "reviewed_task", g.word
            if not field:
                if g.hard:
                    required.append(g.word)
                if g.word not in GENTLE | SPARSE or g.hard:
                    unknown.append(g)
                continue
            lexical_hits += 1
            match[g.word] = {"field": field, "term": word}
            cover += g.weight
            if field in (
                "title",
                "provider",
                "identifier",
                "alias",
                "body",
                "period",
                "place",
                "compound",
                "reviewed_task",
            ):
                strong += g.weight
            if field == "title":
                title_mass += g.weight
            if word == g.word:
                raw_mass += g.weight
        if intent.no_key and r["access"] not in ("open", "keyless"):
            return
        if required:
            stats["constraint"] += 1
            return
        if (
            intent.periods
            and r["period_field"] == "reviewed"
            and any(
                yr < int(r["period_start"][:4]) or yr > int(r["period_end"][:4])
                for yr in intent.periods
            )
        ):
            stats["period"] += 1
            return
        share = cover / weight
        core_missing = [g for g in unknown if not g.soft]
        core_count = sum(g.word not in GENTLE | SPARSE and not g.soft for g in groups)
        semantic_help = vec is not None and vec > 0.66 and lexical_hits >= 1
        if "surface" in channels and all(
            w in alltext.split() for w in normalize(intent.surface).split()
        ):
            exact_surface = True
        else:
            exact_surface = False
        # Two independent keywords should identify a joint subject. High cosine
        # to one word alone is not sufficient for the other.
        if (
            len(groups) == 2
            and core_missing
            and lexical_hits < 2
            and not (exact or task or exact_surface)
        ):
            stats["incomplete_pair"] += 1
            return
        contextual = False
        if context:
            logit, best, runner_up = context
            contextual = (logit >= -3.5 or (logit >= -6.7 and logit - runner_up > 2.5)) and (
                lexical_hits >= 2 or (lexical_hits >= 1 and (vec or 0) > 0.28)
            )
        if not (exact or task or exact_surface or contextual):
            if (
                not lexical_hits
                or share < (0.43 if semantic_help else 0.54)
                or (core_missing and core_count <= 2 and not semantic_help)
                or (
                    len(core_missing) > max(1, core_count // 3)
                    and (not semantic_help or len(core_missing) > 1)
                )
            ):
                stats["insufficient_support"] += 1
                return
            if intent.no_key and core_missing:
                stats["access_scope"] += 1
                return
            if lexical_hits == 1 and unknown and len(groups) > 1 and not semantic_help and core_missing:
                stats["insufficient_support"] += 1
                return
        if not exact:
            missing.extend(
                g.word
                for g in unknown
                if g.word
                not in {
                    "lookup",
                    "metadata",
                    "result",
                    "area",
                    "location",
                    "type",
                    "time",
                    "amount",
                    "tracking",
                }
                or g.hard
            )
        if (
            intent.count_request
            and "%" in r["unit"]
            and not any(t in intent.flat for t in ("percent", "proportion", "share"))
        ):
            missing.append("absolute count")
            scope.append("This indicator is a percentage.")
        if intent.time:
            # Discovery can identify a documented live capability, not verify today's observation.
            if not any(
                contains(title + " " + fields.get("body", ""), x)
                for x in (
                    "live",
                    "current",
                    "realtime",
                    "real time",
                    "latest",
                    "recent",
                    "today",
                    "now",
                    "forecast",
                )
            ):
                missing.append("current observations")
            scope.append("Check the provider for the latest observation.")
        if intent.time and not is_api and not r["body"] and r["access"] == "index":
            if "current observations" not in missing:
                missing.append("current observations")
        if intent.is_question and any(
            w in intent.flat.split() for w in ("stop", "increase", "decrease", "cause", "affect")
        ):
            missing.append("study finding")
        if (
            intent.kind
            and (intent.kind == "api") != is_api
            and not exact
            and not (is_api and "dataset" in r["title"])
        ):
            missing.append("requested listing type")
        if (
            r["access"] == "index"
            and not r["body"]
            and len(groups) > 1
            and len(match) > 0
            and all(x.get("field") == "title" for x in match.values())
            and any(x["term"] != word and len(word) > 4 for word, x in match.items())
        ):
            scope.append("Matched by title only. Confirm the fields with the provider.")
        if not is_api and r["place"] and any(m["field"] == "place" for m in match.values()):
            scope.append(
                "Country refers to the source catalog. Check the underlying geographic coverage."
            )
        if r["period_field"] == "title":
            scope.append(f'The title names {r["period_start"]}–{r["period_end"]}.')
        if r["frequency"] and r["freq_field"].startswith("https"):
            scope.append("Publisher frequency — " + r["frequency"] + ".")
        # Exact words in short queries retain their discriminating role even when
        # conversational parsing also considers them optional.
        words = set(normalize(intent.original).split())
        title_words = set(r["title"].split())
        complete_title = words.issubset(title_words) and len(words) > 1
        literal = len(words & title_words) / max(1, len(words))
        cmass = title_mass / weight
        contiguous = bool(intent.normal and contains(title, intent.normal))
        compactness = min(1.0, len(words) / max(1, len(title_words)))
        quality = (
            0.60
            + (0.18 if r["access"] in ("keyless", "open") else 0)
            + (0.1 if r["period_field"] == "reviewed" else 0)
            + (0.1 if n in self.engine.health else 0)
        )
        if missing:
            quality -= 0.14
        features = dict(
            lexical=0.53 * lexical + 0.29 * cmass + 0.18 * literal,
            semantic=max(
                0.0, min(1.0, vec if vec is not None else (raw_mass * 0.35 + cover * 0.65) / weight)
            ),
            intent=share,
            evidence=strong / weight,
            quality=quality,
        )
        bonus = (
            0.12 * cmass
            + 0.055 * raw_mass / weight
            + 0.05 * compactness * cmass
            + 0.085 * contiguous
            + 0.16 * complete_title
            + 0.07 * literal
            - 0.16 * len(missing)
        )
        if contextual:
            # Reward agreement between the lexical pool, nearest neighbors and a
            # direct query/passage comparison. Missing facts still stay missing.
            confidence = 1 / (1 + math.exp(-min(20, logit) * 0.55))
            bonus += 0.16 + 0.42 * confidence + 0.08 * min(3.0, max(0, logit - runner_up))
            bonus += 0.115 * max(0, len(missing) - 1)
            why.append("Contextual match")
        if "surface" in channels:
            bonus += 0.16
            why.append("Original spelling")
        if exact:
            bonus += 0.75 if len(groups) > 1 or groups[0].count < 100 else 0.17
            why.append("Exact title")
        if task:
            bonus += 0.46
            why.append("Reviewed task")
        if not missing and share > 0.86:
            bonus += 0.085
        if intent.time and not is_api and "current observations" in missing:
            bonus -= 0.24
        if not intent.kind and (
            intent.time
            or any(
                g.word
                in INTERVAL
                | {
                    "forecast",
                    "live",
                    "realtime",
                    "lookup",
                    "route",
                    "tracking",
                    "price",
                    "position",
                    "score",
                    "weather",
                    "exchange rate",
                }
                for g in groups
            )
        ):
            if is_api and r["body"] and r["access"] in ("keyless", "key", "open"):
                bonus += 0.53 if intent.time else 0.32
                why.append("Documented service")
            elif not is_api and r["access"] == "index" and not r["body"]:
                bonus -= 0.17
        if intent.kind and (intent.kind == "api") == is_api:
            bonus += 0.12
        if "semantic" in channels:
            why.append("Semantic candidate")
        if any(x["field"] in ("provider", "alias") for x in match.values()):
            why.append("Provider match")
        if cmass:
            why.append("Title match")
        if r["period_field"] == "reviewed" and intent.periods:
            why.append("Reviewed period")
        if not why:
            why.append("Field match")
        if missing:
            why.insert(0, "Partial match")
        if not exact and vote:
            bonus += min(0.065, max(-0.065, vote * 0.1))
            why.append("Local feedback")
        return (
            score_row(features, self.weights, bonus),
            n,
            features,
            bonus,
            list(dict.fromkeys(missing)),
            dict(attrs, matched=match),
            why,
            scope,
        )
