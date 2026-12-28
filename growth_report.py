"""Compare two complete Monday–Sunday UTC weeks offline.

python3 -B growth_report.py --week 2026-12-21 --metrics weekly.csv --cdn requests.jsonl
Add --complete-cdn only for one complete, unfiltered, nonoverlapping export
covering both weeks. Supply raw Vercel requests or bot_telemetry.py output once.

CSV has one row per week_start (Monday, YYYY-MM-DD) and any of these columns:
human_users,active_users,returning_users,search_successes,publisher_actions,
referral_sessions,chat_referral_sessions,share_clicks,confirmed_chat_starts,
press_mentions. Use weekly distinct users from production analytics, never
sums of daily uniques. Count successful searches using a documented outcome,
publisher actions using the same qualifying events both weeks, and verified
press mentions once per publication. Chat referrals measure attributed sessions.
Only a first-party chat-start event can populate confirmed_chat_starts.
Leave unavailable cells blank. A recorded zero means measured and absent.
"""
import argparse
import csv
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re

from bot_telemetry import SEARCH_BOTS, cdn_event

WEEK = timedelta(days=7)
GROUPS = {
    "Human activity": ("human_users", "active_users", "returning_users",
                       "search_successes", "publisher_actions"),
    "Bot discovery": ("bot_requests", "bot_2xx", "bot_4xx_5xx", *SEARCH_BOTS),
    "Chat": ("chat_referral_sessions", "confirmed_chat_starts"),
    "Publicity": ("referral_sessions", "share_clicks", "press_mentions"),
}
COLUMNS = {k for group, keys in GROUPS.items() if group != "Bot discovery" for k in keys}


def monday(text):
    day = date.fromisoformat(text)
    if day.weekday() or day.isoformat() != text:
        raise ValueError("Expected a Monday in YYYY-MM-DD format")
    return day


def aggregates(lines):
    reader = csv.DictReader(lines)
    names = reader.fieldnames or []
    if ("week_start" not in names or len(set(names)) != len(names)
            or set(names) - COLUMNS - {"week_start"}):
        raise ValueError("Use week_start and unique supported aggregate columns only")
    results = {}
    for row in reader:
        if None in row or None in row.values():
            raise ValueError(f"Incorrect column count on CSV line {reader.line_num}")
        day = monday(row.pop("week_start").strip())
        if day in results:
            raise ValueError(f"Duplicate week {day}")
        values = {}
        for field, value in row.items():
            if value.strip():
                if not re.fullmatch("[0-9]+", value.strip()):
                    raise ValueError(f"Invalid count for {field} on {day}")
                values[field] = int(value)
        if "human_users" in values and any(values.get(k, 0) > values["human_users"]
                                           for k in ("active_users", "returning_users")):
            raise ValueError(f"User subset exceeds total on {day}")
        results[day] = values
    return results


def utc_day(stamp):
    if type(stamp) in (float, int) or (isinstance(stamp, str) and stamp.isdigit()):
        value = float(stamp)
        return datetime.fromtimestamp(value / 1000 if value >= 1e11 else value,
                                      timezone.utc).date()
    moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("Missing timestamp offset")
    return moment.astimezone(timezone.utc).date()


def bot_totals(lines, week):
    totals = {day: dict.fromkeys(GROUPS["Bot discovery"], 0) for day in (week-WEEK, week)}
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            if row.get("source") == "origin" or row.get("source") == "local":
                continue
            event = row if row.get("source") == "cdn" and "bot_name" in row else cdn_event(row)
            if not event or event["bot_name"] not in SEARCH_BOTS:
                continue
            day = utc_day(event["timestamp"])
            status = int(event["status_code"])
            if not 100 <= status < 600:
                raise ValueError()
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError, OSError):
            raise ValueError(f"Invalid CDN data on JSONL line {n}") from None
        counts = totals.get(day - timedelta(days=day.weekday()))
        if counts is not None:
            counts["bot_requests"] += 1
            counts[event["bot_name"]] += 1
            counts["bot_2xx"] += int(200 <= status < 300)
            counts["bot_4xx_5xx"] += int(status >= 400)
    return totals


def report(week, metrics=None, cdn=None, complete=False):
    if complete and cdn is None:
        raise ValueError("--complete-cdn requires --cdn")
    values = aggregates(metrics) if metrics is not None else {}
    logs = bot_totals(cdn, week) if cdn is not None else {}
    if complete:
        for day, counts in logs.items():
            values.setdefault(day, {}).update(counts)
    rows = {}
    for keys in GROUPS.values():
        for key in keys:
            prior, current = (values.get(day, {}).get(key) for day in (week-WEEK, week))
            change = None if None in (prior, current) else current - prior
            pct = round(change * 100 / prior, 2) if prior and change is not None else None
            rows[key] = dict(previous=prior, current=current, change=change, change_pct=pct)
    return dict(week_start=str(week), previous_start=str(week-WEEK), metrics=rows,
                cdn_coverage="complete" if complete else "partial" if logs else "unknown",
                partial_observations={} if complete else
                {str(day): counts["bot_requests"] for day, counts in logs.items()})


def markdown(data):
    lines = ["# Common Indices weekly growth",
             f"UTC weeks starting {data['previous_start']} and {data['week_start']}.",
             "Unknown indicates unavailable data. Percentage change requires a positive baseline.",
             "Bots are identified by user agent. Requests and chat referrals do not establish chat starts.",
             "Audience segments can overlap. Avoid adding them together."]
    if data["partial_observations"]:
        lines.append("Partial CDN export. Observed requests only, excluded from growth.")
        lines.extend(f"- {day} · {count:,}" for day, count in data["partial_observations"].items())
    for title, keys in GROUPS.items():
        lines.extend(["", "## " + title, "", "| Metric | Previous | Current | Change | Change % |",
                      "|---|---:|---:|---:|---:|"])
        for key in keys:
            row = data["metrics"][key]
            label = key if key in SEARCH_BOTS else key.replace("_", " ").capitalize()
            cells = ["Unknown" if n is None else f"{n:,}" for n in
                     (row["previous"], row["current"], row["change"])]
            pct = row["change_pct"]
            lines.append("| " + " | ".join([label, *cells, "—" if pct is None else f"{pct:+.2f}%"]) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    from contextlib import ExitStack
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--week", type=monday, required=True)
    parser.add_argument("--metrics", type=Path)
    parser.add_argument("--cdn", type=Path)
    parser.add_argument("--complete-cdn", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.week + WEEK > datetime.now(timezone.utc).date():
        parser.error("Choose a completed UTC week")
    try:
        with ExitStack() as stack:
            def stream(path):
                return stack.enter_context(path.open(encoding="utf-8-sig", newline="")) if path else None
            result = report(args.week, stream(args.metrics), stream(args.cdn), args.complete_cdn)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2) if args.json else markdown(result))
