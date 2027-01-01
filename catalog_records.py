"""Publish and resolve stable catalog records through small, immutable lookup shards."""
import gzip
import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from discovery_pages import DIRECTORY, SITE, directory_page, link, record_page, slug

PART_SIZES = {"api": 100, "dataset": 2500}
PAGE_SIZES = {"api": 100, "dataset": 500}
VALID_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,199}")


def metadata_path(kind, identity):
    if kind not in PART_SIZES or not VALID_ID.fullmatch(identity):
        raise ValueError("Invalid catalog identity")
    return f"/api/v2/records/{kind}/{identity}"


def part_asset(kind, number):
    if kind == "api":
        return f"catalog/services/{number:04d}.json"
    return f"catalog/data/{number:04d}.jsonl.gz"


def locator_bucket(kind, identity):
    # The third nibble keeps the largest (dataset) bucket around 250 records.
    width = 2 if kind == "api" else 3
    return hashlib.sha256(identity.encode("ascii")).hexdigest()[:width]


def locator_asset(kind, bucket):
    return f"catalog/lookup/{kind}/{bucket}.txt.gz"


class LocatorBuilder:
    """Only one catalog kind is buffered at a time. Lines point into bulk parts."""

    def __init__(self, kind):
        self.kind = kind
        self.buckets = {}
        self.count = 0

    def add(self, rows, part):
        for offset, row in enumerate(rows):
            identity = row["id"]
            if not VALID_ID.fullmatch(identity):
                raise ValueError("Unsafe catalog identity "+identity)
            bucket = locator_bucket(self.kind, identity)
            addresses = self.buckets.setdefault(bucket, {})
            if identity in addresses:
                raise ValueError("Duplicate catalog identity "+identity)
            addresses[identity] = (part, offset)
            self.count += 1

    def assets(self):
        for bucket in sorted(self.buckets):
            rows = self.buckets.pop(bucket)
            content = "".join(f"{identity}\t{part}\t{offset}\n"
                              for identity,(part,offset) in rows.items())
            yield locator_asset(self.kind, bucket), gzip.compress(content.encode("ascii"), compresslevel=4, mtime=0)


class Catalog:
    """A release's CDN or local directory, with bounded caches for immutable assets."""

    def __init__(self, read_asset):
        self.read_asset = read_asset
        self.manifest = lru_cache(maxsize=1)(self._manifest)
        self.addresses = lru_cache(maxsize=64)(self._addresses)
        self.rows = lru_cache(maxsize=8)(self._rows)

    def _manifest(self):
        return json.loads(self.read_asset("catalog/index.json"))

    def _addresses(self, kind, bucket):
        try:
            encoded = self.read_asset(locator_asset(kind, bucket))
        except FileNotFoundError:
            # The manifest differentiates empty buckets from unavailable assets.
            if bucket in self.manifest()["lookup"][kind]:
                raise OSError("A catalog lookup shard could not be loaded")
            return {}
        records = {}
        for line in gzip.decompress(encoded).decode("ascii").splitlines():
            key, part, offset = line.split("\t")
            records[key] = (int(part), int(offset))
        return records

    def _rows(self, kind, number):
        encoded = self.read_asset(part_asset(kind, number))
        if kind == "api":
            return json.loads(encoded)["records"]
        return [json.loads(line) for line in gzip.decompress(encoded).splitlines()]

    def record(self, kind, identity):
        if kind not in PART_SIZES or not VALID_ID.fullmatch(identity):
            return None
        address = self.addresses(kind, locator_bucket(kind, identity)).get(identity)
        if address is None:
            return None
        part, offset = address
        record = self.rows(kind, part)[offset]
        if record["id"] != identity or record["kind"] != kind:
            raise ValueError("Catalog lookup and metadata versions disagree")
        return record

    def browse(self, kind, page):
        if kind not in PART_SIZES or page < 1:
            return None
        count = self.manifest()["counts"][kind+"s"]
        size = PAGE_SIZES[kind]
        pages = (count+size-1)//size
        if page > pages:
            return None
        first = (page-1)*size
        part, offset = divmod(first, PART_SIZES[kind])
        return self.rows(kind, part+1)[offset:offset+size], first, pages, count


# Fallback for single-record rendering outside a built release. The packaged
# index uses actual directory topics and paths from the same release.
DATASET_TOPIC_HUBS = frozenset("""
agriculture ai-language air-quality animals arts-culture books-words business climate
commerce communication crypto-blockchain data-catalogs developer-tools disasters-alerts
economy education energy environment film-video finance food-drink games-comics
government health housing-land industry jobs law lifestyle maps-places music news oceans
people-society photography productivity satellite-data science security space
sports-fitness statistics transport travel water weather
""".split())


def build_related(dist, private):
    """Ship the featured directory once, without the large public bulk feeds."""
    records = json.loads((dist / "catalog/pages.json").read_bytes())["records"]
    topics: dict[str, list[dict]] = {}
    for row in records:
        topic = slug(row["topic"])
        path = urlsplit(row["canonicalUrl"]).path
        if (row["canonicalUrl"] != SITE + path
                or not path.startswith(("/items/", DIRECTORY + "/" + row["kind"] + "s/"))
                or not (dist / "discovery/topics" / (topic + ".html")).is_file()):
            raise ValueError("Unpublished catalog alternative or topic: " + path)
        item = {key: row[key] for key in ("kind", "id", "topic", "title", "provider")}
        topics.setdefault(topic, []).append(dict(item, path=path, reviewed=path.startswith("/items/")))
    private.mkdir(parents=True, exist_ok=True)
    (private / "related.json").write_text(
        json.dumps(topics, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


@lru_cache(maxsize=1)
def _related_topics():
    path = Path(__file__).resolve().parent / "catalog_runtime" / "related.json"
    try:
        return json.loads(path.read_bytes())
    except FileNotFoundError:
        # Tests and standalone renderers can run before the first site build.
        if (path.parent / "catalog.pack").exists():
            raise
        return dict.fromkeys(DATASET_TOPIC_HUBS, ())


def related_for(row, topics):
    """Rank only same-topic catalog entries. Never link to the current source itself."""
    topic = slug(row["topic"]) if row.get("topic") else None
    if not topic or topic not in topics:
        return [], None
    words = set(re.findall(r"\w{4,}", row["title"].casefold()))

    def rank(item):
        shared = words.intersection(re.findall(r"\w{4,}", item["title"].casefold()))
        return (item["kind"] != row["kind"], -len(shared),
                item.get("country") != row.get("country"), not item.get("reviewed"),
                item["title"].casefold(), item["id"])

    alternatives = []
    seen = {row["title"].casefold()}
    for item in sorted(topics[topic], key=rank):
        title = item["title"].casefold()
        if item["path"] == row["path"] or title in seen:
            continue
        seen.add(title)
        alternatives.append(item)
        if len(alternatives) == 3:
            break
    return alternatives, DIRECTORY + "/topics/" + topic


def public_html(record, *, decision=None):
    path = urlsplit(record["canonicalUrl"]).path
    if not path.startswith("/record/"):
        return None, path
    row = dict(record, path=path, metadataPath=urlsplit(record["metadataUrl"]).path)
    related, topic_url = related_for(row, _related_topics())
    return record_page(row, related, topic_url, decision=decision), None


def browse_page(catalog, kind=None, page=1):
    counts = catalog.manifest()["counts"]
    if kind is None:
        navigation = [
            link("/browse/api/1", f'Browse {counts["apis"]:,} API listings', "primary"),
            link("/browse/dataset/1", f'Browse {counts["datasets"]:,} datasets', "primary"),
        ]
        return directory_page("/browse", "Browse the full catalog",
            "Browse all public records, open their individual pages, and follow links to the providers.",
            '<div class="actions">'+"".join(navigation)+'</div>', collection=True)
    result = catalog.browse(kind, page)
    if result is None:
        return None
    rows, start, pages, total = result
    label = "API listings" if kind=="api" else "datasets"
    path = f"/browse/{kind}/{page}"
    title = f"Browse {label} · Page {page:,}"
    summary = f"Records {start+1:,}–{start+len(rows):,} of {total:,}, with provider links and catalog metadata."
    entries = "".join(f'<li>{link(urlsplit(row["canonicalUrl"]).path,row["title"],note=row.get("provider",""))}</li>'
                      for row in rows)
    adjacent = []
    if page > 1:
        adjacent.append(link(f"/browse/{kind}/{page-1}","Previous page"))
    if page < pages:
        adjacent.append(link(f"/browse/{kind}/{page+1}","Next page"))
    step = 5
    section_start = ((page-1)//step)*step+1
    group = [link(f"/browse/{kind}/{n}", f"Page {n:,}")
             for n in range(section_start,min(pages+1,section_start+step)) if n != page]
    nav = '<nav class="actions" aria-label="Pagination">'+"".join(adjacent+group)+'</nav>'
    jumps = ''
    if page == 1:
        jumps = '<details><summary>Jump to a group of pages</summary><ul>'+''.join(
            f'<li>{link(f"/browse/{kind}/{n}", f"Pages {n:,}–{min(n+step-1,pages):,}")}</li>'
            for n in range(1,pages+1,step))+'</ul></details>'
    return directory_page(path,title,summary,nav+jumps+'<ul class="links">'+entries+'</ul>'+nav,
                          parent=("Full catalog","/browse"),collection=True)
