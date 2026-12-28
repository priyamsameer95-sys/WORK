"""Nonblocking origin timings plus an offline reader for Vercel's CDN request log.

vercel logs requests --environment production --since 1h --limit 10000 --json |
    python3 -B bot_telemetry.py

Use the CDN log as the visit count. Origin timings are the subset served by the
Python function, never additional visits. No IP, referrer, cookies or query terms.
"""
from datetime import datetime, timezone
import json
from queue import Full, Queue
import re
import sys
from threading import Thread
from time import perf_counter

SEARCH_BOTS = ("PerplexityBot", "Perplexity-User", "OAI-SearchBot", "ChatGPT-User",
               "Claude-SearchBot", "Claude-User", "Googlebot", "Google-Extended")
_NAMES = {name.lower(): name for name in SEARCH_BOTS}
_MATCH = re.compile(r"(?<![a-z0-9_-])(" + "|".join(SEARCH_BOTS) + r")(?![a-z0-9_-])", re.I | re.ASCII)


def bot_name(agent):
    match = _MATCH.search(agent or "")
    return _NAMES[match[1].lower()] if match else None


def event(stamp, name, path, status, cache, latency, source):
    return dict(timestamp=stamp, bot_name=name, path=path.partition("?")[0][:2048],
                status_code=int(status), cache_status=cache, latency_ms=latency, source=source)


def cdn_event(line):
    """Normalize CLI JSONL or --records-only without inventing CDN durations."""
    record = line.get("data", line)
    if line.get("type", "request") != "request" or not isinstance(record, dict):
        return None
    name = bot_name(record.get("clientUserAgent"))
    if name and record.get("httpStatus") is not None:
        return event(record["timestamp"], name, record["requestPath"], record["httpStatus"],
                     record.get("cacheResult"), record.get("durationMs"), "cdn")
    return None


_pending: Queue[dict] = Queue(maxsize=1024)


def _write():
    while True:
        item = _pending.get()
        try:
            print(json.dumps(item, ensure_ascii=True, separators=(",", ":")), flush=True)
        except (OSError, ValueError):
            pass
        finally:
            _pending.task_done()


def record_visit(name, path, status, started, *, source="origin"):
    if not name:
        return
    latency = round((perf_counter() - started) * 1000, 3)
    stamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    try:
        _pending.put_nowait(event(stamp, name, path, status, None, latency, source))
    except Full:
        # Drop under sustained log backpressure. Never stall a response.
        pass


if __name__ == "__main__":
    for line in sys.stdin:
        value = cdn_event(json.loads(line))
        if value:
            print(json.dumps(value, separators=(",", ":")))
else:
    Thread(target=_write, name="bot-telemetry", daemon=True).start()
