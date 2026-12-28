"""Publisher-reviewed observation coverage, kept separate from update dates."""
from datetime import date
from calendar import monthrange
from functools import lru_cache
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

SNAPSHOT = Path(__file__).resolve().parent / "source_coverage_snapshot.json"
MAX_RECORDS = 100


def _period_start(value):
    """Validate a source date without changing the returned precision."""
    if not isinstance(value, str):
        raise ValueError("Invalid date")
    if re.fullmatch(r"\d{4}", value):
        return date(int(value), 1, 1)
    if re.fullmatch(r"\d{4}-\d{2}", value):
        return date.fromisoformat(value + "-01")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return date.fromisoformat(value)
    raise ValueError("Invalid date")


def _period_end(value):
    first = _period_start(value)
    if len(value) == 4:
        return date(first.year, 12, 31)
    if len(value) == 7:
        return date(first.year, first.month, monthrange(first.year, first.month)[1])
    return first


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
                first, last = _period_start(start), _period_end(end)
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
