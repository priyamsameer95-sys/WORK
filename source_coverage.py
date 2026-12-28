"""Publisher-reviewed observation coverage, kept separate from update dates."""
from datetime import date
from functools import lru_cache
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

SNAPSHOT = Path(__file__).resolve().parent / "source_coverage_snapshot.json"
MAX_RECORDS = 100


@lru_cache(maxsize=4)
def _read(path, mtime, size):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        rows = data.get("records")
        if data.get("version") != 1 or not isinstance(rows, dict) or len(rows) > MAX_RECORDS:
            return {}
        output = {}
        for key, value in rows.items():
            if not isinstance(key, str) or not isinstance(value, dict):
                continue
            start, end, source = value.get("coverage_start"), value.get("coverage_end"), value.get("coverage_source_url")
            try:
                if not isinstance(start, str) or not isinstance(end, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", start) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", end):
                    continue
                first, last = date.fromisoformat(start), date.fromisoformat(end)
                url = urlsplit(source)
                if first > last or url.scheme != "https" or not url.hostname or url.username or url.password:
                    continue
            except (TypeError, ValueError):
                continue
            output[key] = {"coverage_start": start, "coverage_end": end, "coverage_source_url": source}
        return output
    except (OSError, ValueError, TypeError):
        return {}


def reviewed_coverage(path=SNAPSHOT):
    try:
        stat = Path(path).stat()
        return _read(str(path), stat.st_mtime_ns, stat.st_size)
    except OSError:
        return {}


def lookup_coverage(kind, identity):
    return dict(reviewed_coverage().get(f"{kind}:{identity}", {}))
