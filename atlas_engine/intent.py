"""Shared multilingual query interpretation. Only ordinary catalog words enter FTS."""

import re
from dataclasses import dataclass
from .atlas_index import normalize, stem
from .storage import fold, v2
from .language import simplify, enrich
from .retrieval import CONNECTORS, group_terms, concepts, spell, FILLER

FRAME = (
    (
        FILLER
        | CONNECTORS
        | set(
            """
can could would should will shall i'm i m via want like suggest give fetch show lookupable
please locate get seek offers offering lets let lets returns return provides provide provides
possible kind available about both able help have has was were had using use through across
did tell does find with inside under need obtain record records information info listings listing
source sources dataset datasets database databases file files series catalogue catalog
download access interested compare comparison stats statistics statistical details report reports
some any exists during these those their much also really related covering covers including including
into its it here this that just your our my s plan clearly point link links there looking near
give retrieve used using called named based concerning query endpoint tool service
specific results contain containing contains offering about show see each per by
they them we he she you their if whether particular specifically such whom whose
""".split()
        )
    )
    - {"who", "us", "uk", "no", "not", "without", "only", "except", "keyless"}
)

# Strong equivalences. Looser semantic associations remain retrieval hints.
CLASSES = [
    "compression|compress|compressing|compressed",
    "sharing|share|shared",
    "generation|generate|generating|gen",
    "subtitles|srt|subtitle|vtt",
    "recognition|recognize|recognise|recognizing",
    "convert|conversion|converter",
    "translation|translator|translate|translating",
    "verification|verify|validation|validate",
    "calculate|calculator|calculation",
    "summarize|summary|summarization",
    "analyze|analyse|analysis|analytics",
    "payment|pay|paying",
    "historical|history|historical data",
    "search|lookup|look up",
    "railroad|railway|train|rail",
    "transit|public transport|public transportation",
    "traffic|congestion",
    "dataset|datasets",
    "pdf|portable document format",
    "researcher|scientist",
    "scientific paper|research paper",
    "television|tv",
    "text to speech|tts",
    "speech to text|stt",
    "aircraft|airplane|aeroplane",
    "cryptocurrency|crypto",
    "movie|film|cinema",
    "repos|repository|repo",
    "vehicle|car|automobile",
    "current position|current location",
    "postcode|postal code|zip code|zipcode|post code|pincode|pin code",
    "united states|usa|us|u s|united states of america|american",
    "united kingdom|uk|british|great britain",
    "uae|united arab emirates",
    "india|indian|bharat|भारत",
    "german|germany|deutschland",
    "brazil|brazilian|brasil",
    "france|french|francais|francaise",
    "italian|italy|italia",
    "spain|spanish|espana",
    "japan|japanese",
    "australia|australian",
    "canada|canadian",
    "south korea|korean|korea",
    "dutch|netherlands",
    "european|europe",
    "nz|new zealand",
    "danish|denmark",
    "rain|rainfall|precipitation|pluie|lluvia|वर्षा|बारिश",
    "weather|meteo|météo|mausam|मौसम",
    "price|cost|prix|precio|कीमत|भाव",
    "bike|bicycle|cycle|velo|bicicleta",
    "water|eau|agua|पानी",
    "groundwater|ground water|water table|भूजल",
    "drinking|potable|boire",
    "station|stop",
    "rail|train|railway",
    "subway|metro|underground",
    "car|automobile",
    "fuel|carburant|petrol|diesel",
    "electricity|electric|electrical",
    "earthquake|quake|seismic|tremblement",
    "geo|geographic|geographical",
    "gender|sex",
    "female|woman",
    "male|man",
    "ageing|aging",
    "unbanked|no account|without an account|without account",
    "financial institution|bank",
    "unemployment|jobless",
    "climate change|global warming",
    "birth|born",
    "death|mortality|fatality",
    "disease|illness",
    "physician|doctor",
    "higher education|tertiary education",
    "co2|carbon dioxide",
    "emission|emitted",
    "gdp|gross domestic product",
    "gross national income|gni",
    "forex|foreign exchange|exchange rate",
    "dollar|usd",
    "rupee|inr",
    "temperature|temp",
    "speed|velocity",
    "aqi|air quality index",
    "particulate matter|pm",
    "lat|latitude",
    "lon|lng|longitude",
    "elevation|altitude",
    "calculation|calculate",
    "distance|far",
    "lookup|look up|search",
    "geocode|geocoding|geocoder",
    "restaurant|eatery",
    "food|alimentaire",
    "realtime|real time|live",
    "daily|each day|every day|per day",
    "annually|annual|yearly",
    "weekly|every week",
    "monthly|per month|every month",
    "morning|am",
    "f1|formula 1|formula one",
    "soccer|football",
    "league|liga",
    "book|libro|livre",
    "author|writer",
    "publication|paper",
    "hub|portal",
    "url|link",
    "picture|image|photo|photograph",
    "sound|audio|acoustic",
    "university|universite",
    "network|reseau",
    "population|populacion|जनसंख्या",
    "school|ecole|escuela",
    "waste|dechet|garbage",
    "charging|charger|recharge",
    "road|route|street",
    "location|position",
    "flight|aviation",
    "airplane|aircraft",
    "forecast|prediction",
    "food inspection|restaurant inspection",
    "year wise|by year",
    "holiday|public holiday",
    "ocean|marine",
    "world bank|worldbank",
    "hugging face|huggingface",
    "dataset|data set",
    "identification|identify",
    "language|langue|idioma",
    "sign language|signed language",
    "temperature|temperatura",
    "music|musical",
    "euro|eur",
    "tide|tidal",
    "forest|woodland",
    "currency|monetary unit",
    "timestamp|time stamp",
    "united kingdom|britain|uk|great britain",
    "england|english",
    "usa|american|united states",
    "eu|european union",
    "australian|australia",
    "dutch|netherlands",
    "china|chinese",
    "korean|korea|south korea",
    "january|jan",
    "february|feb",
    "march|mar",
    "april|apr",
    "june|jun",
    "july|jul",
    "august|aug",
    "september|sep|sept",
    "october|oct",
    "november|nov",
    "december|dec",
    "age|aged",
    "grade|grader",
    "primary|elementary",
    "schooling|education",
    "vote|voting|voted",
    "employee|worker",
    "occupation|job",
    "pay|salary|wage",
    "fund|funding",
    "spend|spending|expenditure",
    "tax|taxation",
    "supervisor|supervisory",
    "supply|supplies|supplied",
    "workplace|establishment",
    "labor|labour",
    "organisation|organization",
    "compare|comparison|compared|comparative",
    "resilience|resilient",
    "permit|permission",
    "grade|grader",
    "economic|economically",
    "rise|rising|risen",
    "develop|development",
    "produce|generate|make|render",
    "restriction|constraint",
    "monthly|month wise",
    "quarter|quarterly",
    "millimeter|millimetre|mm",
    "address|addressing",
    "postcode|postal code|post code|zip code|zipcode",
    "telecom|telecommunication",
    "browser|web browser",
    "website|site|web site",
    "webpage|web page",
    "text|textual",
    "deal|dealing|trade|trading",
    "citation|bibliographic reference",
    "image|photo|photograph|picture|imagery",
    "shortener|shortening|shorten",
    "sighting|observation",
    "marine|maritime|sea|ocean",
    "road|street|highway",
    "admission|admitted",
    "response|reply|answer",
    "purchase|buy|buying",
    "star|stellar",
    "protection|protect|protected",
    "cancer|malignancy",
    "spelling|orthography",
    "filing|filed",
    "revise|revision",
    "science|scientific",
    "first|1st",
    "second|2nd",
    "third|3rd",
    "fourth|4th",
    "fifth|5th",
    "sixth|6th",
    "seventh|7th",
    "eighth|8th",
    "ninth|9th",
    "tenth|10th",
    "eleventh|11th",
    "twelfth|12th",
    "british|uk|britain|united kingdom",
    "african|africa",
    "norwegian|norway",
    "polish|poland",
    "greek|greece",
    "mexican|mexico",
    "irish|ireland",
    "swiss|switzerland",
    "canadian|canada",
    "dane|danish|denmark",
    "new zealand|nz",
    "austrian|austria",
    "egyptian|egypt",
    "belgian|belgium",
    "scottish|scotland",
    "finnish|finland",
    "saudi|saudi arabia",
    "philippines|filipino",
    "malaysian|malaysia",
    "indonesian|indonesia",
    "turkish|turkey",
    "agriculture|agricultural",
    "economic|economically",
    "biology|biological",
    "chemical|chemistry",
    "religion|religious",
    "politics|political",
    "salary|salaried",
    "usage|use",
    "fund|funding|financing",
    "revenue|income",
    "percentage|percent|proportion|fraction|share",
    "population|people",
    "education|educational",
    "work|working|worked",
    "hire|hiring",
    "job|employment",
    "enterprise|business",
    "loss|lose|lost",
    "renewal|renew",
    "reward|rewarded",
    "shipping|shipment",
    "delivery|deliver",
    "price|pricing|cost",
    "sale|selling|sold",
    "reply|replied|answer",
    "track|tracking",
    "registration|register|registered",
    "library|libraries",
    "teaching|teacher",
    "format|formatted",
    "vehicle|vehicular",
    "pollution|pollutant",
    "height|altitude",
    "metre|meter",
    "km|kilometer|kilometre",
    "life span|lifespan",
    "adolescent|teenager",
    "infant|baby",
    "quarterly|every quarter",
    "annually|every year",
    "minute|per minute",
]
# Keep numeric words reversible. Never expand codes, dates or larger compounds by substring.
CARDINALS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
             "fourteen fifteen sixteen seventeen eighteen nineteen twenty").split()
DIGITS = {word: str(i) for i, word in enumerate(CARDINALS)}
CLASSES.extend(f"{word}|{number}" for word, number in DIGITS.items())
CLASSES.extend([
    "own|owned|owning|ownership",
    "appointment|booking",
    "conviction|convicted",
    "legislation|laws",
    "throwaway|disposable",
    "integrate|integration|integrating",
    "applicability|applicable|apply",
    "standardized|standardised",
    "patient|patients",
    "create|creating|creation",
    "edit|editing|edited",
    "run|running",
    "predict|prediction|predicting",
    "revision|version",
    "extract|extraction|extracting",
    "ecology|ecological",
    "estimate|estimated|estimation",
    "multiple|several",
    "person|people|persons",
    "color|colour",
    "liter|litre",
    "kilogram|kg",
    "kilowatt hour|kwh",
    "schedule|timetable",
    "bus|onibus|autobus",
    "producer|producteur|productor",
    "reuse|reutilisation|reutilizacion",
    "hourly|every hour|per hour",
])
SYN = {}
for row in CLASSES:
    vs = list(dict.fromkeys(normalize(x) for x in row.split("|")))
    for k in vs:
        SYN[k] = list(dict.fromkeys(SYN.get(k, []) + [v for v in vs if v != k]))

PHRASE = {x for x in SYN if " " in x} | {
    "life expectancy",
    "solar eclipse",
    "air quality",
    "sea ice",
    "high tide",
    "climate risk",
    "api key",
    "new york",
    "hong kong",
    "south africa",
    "sri lanka",
    "san francisco",
    "los angeles",
    "rio de janeiro",
    "new delhi",
    "north korea",
    "saudi arabia",
}
LANG_FRAME = set(
    "ou sont les quels quelles trouver donnees est comment donde como cuales buscar quiero datos puedo hay les un une des la le du dans aux de et en al los las una del y para el sur con por pour liste afficher quels quelles pres aux a aise del di che d l par em dos das do da aos informacoes informacion".split()
)
TIME = set("current currently latest now recent recently today present".split())
INTERVAL = set("daily monthly annual hourly weekly quarterly fortnightly biennial".split())
GEO = set(
    "india usa us uk france italy spain japan korea malaysia china canada germany pakistan australia europe london paris boston brisbane melbourne delhi seoul chicago bangalore mumbai brazil mexico venice hobart louvre dubai madrid ireland singapore denmark netherlands sweden finland norway indonesia england portugal russia africa argentina turkey poland greece austria egypt belgium switzerland iran belgium nepal bangladesh iceland israel vietnam colombia peru".split()
)
GEO.update(
    "venus mercury jupiter saturn mars uranus neptune pluto moon arctic antarctica antarctic atlantic pacific sydney auckland toronto vancouver manchester perth washington houston barcelona brussels madrid hamburg munich dublin amsterdam bali jakarta colombo johannesburg cape chile kenya nigeria algeria bolivia croatia hungary romania serbia morocco zimbabwe indonesia uganda poland tunisia taiwan thailand philippines kazakhstan jordan mauritius madagascar albania belarus dominica scotland wales".split()
)
HARD = set(
    "without no not except excluding never keyless free official paid only female male woman man girl boy child wheelchair restricted live realtime".split()
)
SOFT = set(
    "available count number counts quantity total metadata provider right statistics shape happen happened stop stay result fall find historic historical development worldwide open time tracking locations location value amount rate type long list map obtain tell latest how record access area code lookup".split()
)
NO_KEY_RE = re.compile(
    r"\b(?:no (?:api )?keys?(?: required)?|(?:without|doesn['’]?t require|does not require) (?:an? )?(?:api )?(?:keys?|token|login|authentication|registration|signup|credentials?)|key[- ]?less|no (?:auth(?:entication)?|registration|login|token|credentials?)|no signup)\b",
    re.I,
)


@dataclass
class Group:
    word: str
    variants: tuple
    hard: bool
    soft: bool
    count: int = 0
    weight: float = 1.0


def terms_for(text):
    a = fold(text).split()
    if not a:
        return []
    if sum(w in LANG_FRAME for w in a) >= 2 and any(
        w in a
        for w in (
            "ou",
            "les",
            "la",
            "el",
            "por",
            "datos",
            "donde",
            "des",
            "dans",
            "pour",
            "quels",
            "en",
            "de",
            "una",
            "du",
            "le",
            "las",
            "donnees",
            "informacoes",
            "et",
            "par",
        )
    ):
        a = [w for w in a if w not in LANG_FRAME] or a
    # Keep idioms together during scoring. Individual words can still recall candidates.
    a = simplify(a)
    parts = []
    i = 0
    while i < len(a):
        for size in (4, 3, 2):
            if len(a) - i < size:
                continue
            p = " ".join(a[i : i + size])
            if p in PHRASE or normalize(p) in PHRASE:
                parts.append(p)
                i += size
                break
        else:
            if a[i] not in FRAME and a[i] not in TIME:
                parts.append(a[i])
            i += 1
    return list(dict.fromkeys(parts or [w for w in a if w not in FILLER] or a))


def limits(text):
    """Require direction as well as the numeral, e.g. under 5 vs 5 and above."""
    text = " ".join(DIGITS.get(t, t) for t in fold(text).split())
    text = text.replace("no less than ", "at least ").replace("no more than ", "at most ")
    text = re.sub(r"\b(\d+)k\b", lambda m: str(1000 * int(m[1])), text)
    tests = [
        ("lt", r"(?:less than|younger than|under|below|before|fewer than) (\d+)"),
        ("gt", r"(?:greater than|older than|more than|after|above|over) (\d+)"),
        ("ge", r"(?:at least|minimum of|no less than) (\d+)"),
        ("le", r"(?:at most|up to|maximum of|no more than) (\d+)"),
        ("ge", r"(\d+) (?:years? |months? )?(?:and|or) (?:over|more|above|older)"),
        ("le", r"(\d+) (?:years? |months? )?(?:and|or) (?:under|less|below|younger)"),
    ]
    return {
        (op, number) for op, pattern in tests for number in re.findall(r"\b" + pattern + r"\b", text)
    }


class Intent:
    def __init__(self, q, store):
        self.raw = q.strip()
        self.no_key = bool(NO_KEY_RE.search(q))
        self.text = NO_KEY_RE.sub(" ", q).strip()
        self.flat = fold(self.text)
        self.original = self.text
        self.surface = self.flat
        if "right now" in self.flat:
            self.flat = self.flat.replace("right now", "now")
            self.text = self.flat
        self.notes = []
        tokens = self.flat.split()
        self.time = next((x for x in tokens if x in TIME), None)
        self.kind = (
            "dataset"
            if {"datasets", "dataset"} & set(tokens)
            else ("api" if {"api", "apis"} & set(tokens) else None)
        )
        self.count_request = bool(
            re.search(r"\b(?:how many|headcount|total number of|number of)\b", self.flat)
        )
        self.paired_sexes = any(
            b.issubset(set(tokens)) for b in ({"men", "women"}, {"male", "female"}, {"boys", "girls"})
        )
        self.groups = []
        self.excluded = []
        self.usable = True
        if self.no_key:
            self.notes.append("Only listings with open or keyless record access qualify.")
        match = re.search(r"\b(?:excluding|except(?: for)?|but not|without|not)\s+(.+)$", self.flat)
        rest = self.text
        if match and match.start() > 0 and not match[1].split()[0].endswith(("ed", "ing")):
            self.excluded = terms_for(match[1])
            rest = self.flat[: match.start()]
        terms = terms_for(rest)
        if limits(rest):
            terms = [
                t
                for t in terms
                if t
                not in {
                    "no",
                    "up",
                    "less",
                    "than",
                    "under",
                    "over",
                    "below",
                    "older",
                    "younger",
                    "before",
                    "at",
                    "above",
                    "least",
                    "after",
                    "fewer",
                    "more",
                    "greater",
                    "most",
                    "minimum",
                    "maximum",
                    "or",
                }
            ]
        words = []
        for term in terms:
            w = term
            if term not in SYN and len(term) >= 5 and term not in HARD and term not in SOFT:
                w = spell(store.db, term)
            if w != term:
                self.notes.append(f"Corrected “{term}” to “{w}”.")
            words.append(w)
        self.words = words
        self.normal = " ".join(map(normalize, words))
        self.named = {fold(t) for t in self.text.split() if t.isupper() and len(t) > 1}
        # A route with two endpoints needs evidence for both.
        route = re.search(r"\bfrom ([A-Z][a-z]+) to ([A-Z][a-z]+)\b", self.original)
        if route:
            self.named.update(map(normalize, route.groups()))
        self.bounds = limits(self.flat)
        self.time_words = set(tokens).intersection(TIME)
        self.periods = [int(t) for t in tokens if re.fullmatch(r"(?:18|19|20)\d\d", t)]
        self.is_question = bool(re.match(r"^(?:did|will|are|has|have|whether)\b", self.flat))
        groups = enrich(concepts(group_terms(words)))
        for g in groups:
            name = normalize(g[0])
            variants = [name] + SYN.get(name, []) + [normalize(w) for w in g[1:]]
            if self.paired_sexes and name in ("man", "woman", "male", "female", "boy", "girl"):
                variants += ["by sex", "by gender", "broken down by sex", "sex disaggregated"]
            if name.isdigit() and int(name) > 0 and int(name) % 1000 == 0:
                variants.append(str(int(name) // 1000) + "k")
            if name in ("historical", "historic"):
                variants += ["history", "time series"]
            if name == "fuel":
                variants += ["gasoline"]
            if name == "api":
                continue
            if (
                name == "who"
                and "who" not in self.named
                and len(words) > 1
                and self.flat.startswith("who ")
            ):
                continue
            if name == "stop" and self.is_question:
                continue
            vs = tuple(dict.fromkeys(x for x in variants if x))
            if not vs or any(a.word == name for a in self.groups):
                continue
            geographic = any(t in GEO for t in vs) or name in (
                "new york",
                "san francisco",
                "hong kong",
                "south africa",
                "los angeles",
                "new zealand",
                "south korea",
            )
            hard = bool(
                geographic
                or name in INTERVAL | HARD
                or any(t.isdigit() for t in name.split())
                or name in self.named
                or any(DIGITS.get(name) == number for _, number in self.bounds)
            )
            soft = not hard and name in SOFT and len(words) > 1
            self.groups.append(Group(name, vs, hard, soft))
        if not self.groups and tokens:
            self.groups = [Group(w, (w,), False, False) for w in tokens[:5]]
        if len(self.groups) > 24:
            raise ValueError("Please use at most 24 search concepts.")
        if not self.groups:
            self.usable = False

    def describe(self):
        return dict(
            concepts=[g.word for g in self.groups],
            required=[g.word for g in self.groups if g.hard],
            excluded=self.excluded,
            bounds=sorted(self.bounds),
            kind_hint=self.kind,
            recency=self.time,
            record_keyless=self.no_key,
        )
