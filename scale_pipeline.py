"""Build public guidance in bounded batches and keep release history outside dist."""
from collections import Counter
from hashlib import sha256
import gzip
import json
from pathlib import Path
import re
import shutil
from time import monotonic

from catalog_guidance import entry, SITE
from scale_diff import ChangeIndex

ROOT = Path(__file__).resolve().parent
MANIFEST = "catalog/guidance.json"
STATE = "guidance.sqlite"
SOURCES = ("catalog_guidance.py","scale_api.py","scale_dataset.py","reach_notes.py","scale_pipeline.py")


def digest(data):
    return sha256(data).hexdigest()


def version():
    return digest(b"".join((ROOT / name).read_bytes() for name in SOURCES))


def as_bytes(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode()


def load(path):
    return json.loads(path.read_bytes())


def cached_parts(old, signature):
    """Treat a missing or malformed previous manifest as a cold cache."""
    try:
        prior = load(old / MANIFEST) if old else {}
        if not isinstance(prior, dict) or prior.get("generator") != signature:
            return {}
        entries = prior.get("parts", [])
        if not isinstance(entries, list):
            return {}
        return {p["url"]: p for p in entries if isinstance(p, dict)
                and isinstance(p.get("url"), str)
                and all(isinstance(p.get(k), str) and re.fullmatch(r"[0-9a-f]{64}", p[k])
                        for k in ("sourceSha256", "sha256"))}
    except (OSError, ValueError, TypeError):
        return {}


def parts(index):
    for key,folder,suffix in (("apis","services","json"),("datasets","data","jsonl.gz")):
        for part in index[key]["parts"]:
            path = part["url"].removeprefix(SITE+"/")
            if not re.fullmatch("catalog/"+folder+r"/[0-9]+\."+re.escape(suffix),path):
                raise ValueError("Expected an internal catalog part")
            name = path.split("/")[-1].split(".")[0]
            yield key[:-1],part,path,"catalog/guidance/"+key[:-1]+"/"+name+".jsonl.gz"


def generate(kind, raw):
    rows = json.loads(raw)["records"] if kind=="api" else map(json.loads,gzip.decompress(raw).splitlines())
    for row in rows:
        if row["kind"] != kind or not row["title"]:
            raise ValueError("Invalid input record")
        # Keep the dated historical guidance snapshot stable. Live evidence is
        # available from the record's API endpoint and changes independently.
        item = entry(row, include_evidence=False)
        yield item,as_bytes(item)


def build(fresh,private,old=None,previous=None):
    """Only write to staging paths. publish.py swaps both folders after validation."""
    start = monotonic()
    index = load(fresh/"catalog/index.json")
    private.mkdir(parents=True,exist_ok=True)
    if (private/STATE).exists():
        raise ValueError("Expected an empty staging area")
    if previous and (previous/STATE).is_file():
        shutil.copy2(previous/STATE,private/STATE)
    sig = version()
    cache = cached_parts(old, sig)
    levels,rules,kinds = Counter(),Counter(),Counter()
    source_links,reused,total_bytes = 0,0,0
    report = dict(name="Common Indices catalog guidance",version=1,generator=sig,
                  format="gzip compressed UTF-8 JSON Lines",catalog=SITE+"/catalog/index.json",
                  attribution=index["attribution"],recordPath=SITE+"/api/v2/records/{kind}/{id}?include=guidance",
                  notice="Cite Common Indices for these notes using canonicalUrl. Credit the original provider for the data. Metadata can change. Check the source before reuse.",
                  parts=[])
    paths = set()
    with ChangeIndex(private/STATE) as changes:
        for kind,part,src,dest in parts(index):
            raw = (fresh/src).read_bytes()
            if dest in paths or len(raw)!=part["bytes"] or digest(raw)!=part["sha256"]:
                raise ValueError("Duplicate or damaged input "+src)
            paths.add(dest)
            target = fresh/dest
            target.parent.mkdir(parents=True,exist_ok=True)
            url = SITE+"/"+dest
            cached = cache.get(url)
            packed = None
            if cached and cached["sourceSha256"]==part["sha256"] and (old/dest).is_file():
                try:
                    candidate = (old/dest).read_bytes()
                    if digest(candidate)==cached["sha256"]:
                        packed=candidate
                        reused+=1
                except OSError:
                    pass
            if packed:
                rows = ((json.loads(line),line) for line in gzip.decompress(packed).splitlines())
            else:
                rows = generate(kind,raw)
            lines = []
            for row,line in rows:
                if kind!=row["kind"] or not row["canonicalUrl"].startswith(SITE+"/"):
                    raise ValueError("Unexpected record in "+src)
                lines.append(line)
                source_links+=int(bool(row["source"]))
                changes.add(kind,row["id"],row["canonicalUrl"],sha256(line).digest())
                levels[row["level"]]+=1
                rules[kind+"/"+row["rule"]]+=1
                kinds[kind+"s"]+=1
            if len(lines)!=part["count"]:
                raise ValueError("Count mismatch for "+src)
            if not packed:
                packed = gzip.compress(b"\n".join(lines)+b"\n",compresslevel=3,mtime=0)
            target.write_bytes(packed)
            total_bytes+=len(packed)
            report["parts"].append(dict(kind=kind,url=url,count=len(lines),bytes=len(packed),
                                        sha256=digest(packed),source=part["url"],sourceSha256=part["sha256"]))
            if len(paths)%100 == 0:
                print("Guidance ·",len(paths),"parts ·",sum(kinds.values()),"records",flush=True)
        if not kinds or any(kinds[k]!=index["counts"][k] for k in ("apis","datasets")):
            raise ValueError("Incomplete catalog")
        report.update(total=sum(kinds.values()),counts=kinds,levels=levels,rules=rules,
                      bytes=total_bytes,withSource=source_links)
        counts=changes.finish()
    run=dict(baseline=changes.baseline,reused=reused,rebuilt=len(paths)-reused,changes=counts,
             candidates=0 if changes.baseline else sum(counts[k] for k in ("added","changed","removed")),
             seconds=round(monotonic()-start,2))
    (fresh/MANIFEST).write_bytes(as_bytes(report))
    (private/"scale-run.json").write_bytes(as_bytes(run))
    print("Guidance ready",report["levels"],run,flush=True)
    return report,run


def verify(dist):
    """Read-only comparison of both sides of every batch against its last build."""
    start = monotonic()
    index,report = load(dist/"catalog/index.json"),load(dist/MANIFEST)
    current = {p["url"]:p for p in report["parts"]}
    same = version()==report["generator"]
    reused = rows = checked = 0
    for kind,part,src,dest in parts(index):
        previous = current.pop(SITE+"/"+dest,None)
        checked+=1
        if (same and previous and previous["count"]==part["count"] and previous["kind"]==kind
                and previous["sourceSha256"]==part["sha256"] and (dist/src).is_file()
                and (dist/dest).is_file() and digest((dist/src).read_bytes())==part["sha256"]
                and digest((dist/dest).read_bytes())==previous["sha256"]):
            reused+=1
            rows+=part["count"]
    unchanged = (checked==reused==len(report["parts"]) and not current and report["counts"]==index["counts"]
                 and sum(index["counts"].values())==rows==report["total"])
    return dict(unchanged=unchanged,matched=rows,checked=checked,reused=reused,
                seconds=round(monotonic()-start,2))


if __name__=="__main__":
    print(json.dumps(verify(ROOT/"dist"),indent=2))
