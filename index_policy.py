"""Offline Day 1 record classification. Never fetch, rewrite or publish a URL.

Feed rows must be post-correction and keyed by (kind, id). The caller owns
publication status, canonical collisions and click protection. A raw tier is
not permission to change a public page. Editorial hubs are classified separately.
"""
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from html import unescape
from ipaddress import ip_address
import re
from unicodedata import normalize
from urllib.parse import unquote, urlsplit

from source_health import MAX_AGE_HOURS

POLICY_VERSION = "day1-v2"
URL, DESCRIPTION, ACCESS, CONTEXT, HEALTH = 16, 8, 4, 2, 1
_PLACEHOLDERS = {"", "-", "none", "n/a", "unknown", "unspecified", "not provided",
                 "unavailable", "not available", "other", "others", "all", "___", "null"}
_BAD_HOSTS = (".test", ".example", ".localhost", ".local", ".lan", ".home", ".internal",
              ".invalid", ".onion", ".arpa", ".example.com", ".example.net", ".example.org")
_DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_BAD_URL = re.compile(r'[\s<>"{}|\\^\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]|%(?![\da-fA-F]{2})')
_PRIVATE_PART = re.compile(
    r"[\x00-\x1f\x7f\\]|[?#&;](?:api[-_]?key|key|(?:access[_-]?|auth[_-]?|refresh[_-]?)?token|auth|secret|"
    r"password|passwd|signature|session|bearer|client_secret|redirect|x-amz-signature|x-goog-signature)="
    r"|/(?:token|keys?|secret|session|password)(?:/|=)", re.I)
_PLACEHOLDER_TEXT = re.compile(
    r"^(?:archived api setu contract|un indicator .+?series codes |"
    r"explore .+?\. the records include )| publishes a rest api covering |"
    r"\. eurostat lists .+? for this series\.", re.I)
_NO_KEY = {"no auth", "no authentication", "no authentication required",
           "no api key required", "no key", "no key, header required", "open access",
           "user-agent required"}
_GATED = {"api key", "api key for records", "api key required", "free api key",
          "free api key required", "key for records", "paid or approval", "paid",
          "paid access", "approval required", "restricted access", "oauth", "oauth required",
          "registration required", "account required", "provider account required",
          "shared key", "registered client required", "authorization required",
          "access ticket required", "participation required", "token required",
          "api key and client id for an approved partner, with citizen consent",
          "ondc participant onboarding and signed requests"}
_ACCESS_RULE = re.compile(
    r"(?:free )?api key required for .+|free api key in .+ header|"
    r"(?:provider |bearer |provider access |registration and access |account and bearer )token required|"
    r"oauth 2\.0 client credentials required|http basic with registered client id .+|"
    r"user id and api key required|registered email and api key|api token in the token request header|"
    r"twitch client id and access token required|token and premium required")


@dataclass(frozen=True, slots=True)
class Score:
    score: int
    tier: int
    eligible: bool
    verified_api: bool
    reasons: tuple[str, ...]
    flags: int
    provider_url: str


def _text(value) -> str:
    return " ".join(value.split()) if isinstance(value, str) else ""


@lru_cache(maxsize=4096)
def _public_host(host: str) -> bool:
    """Static syntax only. Never use this as authorization to fetch a resource."""
    if not host or "%" in host:
        return False
    try:
        if not host.isascii():
            host = host.encode("idna").decode("ascii").lower()
        if ":" in host or re.fullmatch(r"[\d.]+", host):
            address = ip_address(host)
            return address.is_global and not address.is_multicast and not address.is_reserved
    except (UnicodeError, ValueError):
        return False
    labels = host.split(".")
    return (len(host) <= 253 and len(labels) >= 2 and not ("." + host).endswith(_BAD_HOSTS)
            and bool(re.fullmatch(r"[a-z]{2,63}|xn--[a-z0-9-]+", labels[-1]))
            and all(_DNS_LABEL.fullmatch(label) for label in labels))


def safe_provider_url(value: object) -> bool:
    """Accept public HTTP(S) references without changing endpoint identity."""
    if not isinstance(value, str) or not value or _BAD_URL.search(value):
        return False
    try:
        parts = urlsplit(value)
        if (parts.scheme not in ("http", "https") or not parts.hostname or
                "@" in parts.netloc or parts.netloc.endswith(":") or parts.port == 0):
            return False
        host = parts.hostname.removesuffix(".")
        if not _public_host(host):
            return False
        if "[" in parts.netloc and (":" not in host or not re.fullmatch(
                r"\[[a-fA-F0-9:.]+\](?::[0-9]+)?", parts.netloc)):
            return False
        decoded = unquote(unquote(value)) if "%" in value else value
        return not _PRIVATE_PART.search(decoded)
    except (ValueError, UnicodeError):
        return False


def _plain(value: str) -> str:
    value = normalize("NFC", unescape(value))
    value = re.sub(r"(?is)<!--.*?-->|<(script|style)\b[^>]*>.*?</\1\s*>", " ", value)
    value = re.sub(r"</?[a-zA-Z][^<>]*>", " ", value)
    return _text(re.sub(r"[\u200b\ufeff\u00ad]", "", value))


def _description_ok(row: Mapping) -> bool:
    raw = row.get("description")
    if not isinstance(raw, str) or not raw or row.get("sharedDescription"):
        return False
    text = _plain(raw)
    if len(text) < 120 or _PLACEHOLDER_TEXT.search(text):
        return False
    title = _plain(_text(row.get("title")))
    if title:
        # A short title such as "US" must not erase letters inside "industry".
        pattern = re.escape(title)
        if len(title) <= 3:
            pattern = r"(?<!\w)(?:" + pattern + r")+(?!\w)"
        text = re.sub(pattern, " ", text, flags=re.I)
    text = re.sub(r"(?i)the source identifier is \S+\.?$", "", text)
    text = _text(text)
    return len(text) >= 120 and any(c.isalnum() for c in text)


def _explicit_access(row: Mapping) -> str:
    value = row.get("auth_type", row.get("access", row.get("auth")))
    if isinstance(value, dict):
        value = value.get("label")
    label = _text(value).casefold().replace("_", " ")
    if label in _NO_KEY or (label == "none" and "auth_type" in row):
        return "open"
    if label in _GATED or _ACCESS_RULE.fullmatch(label):
        return "gated"
    return ""


def _context(row: Mapping) -> bool:
    publisher = _text(row.get("publisher", row.get("provider"))).casefold()
    if publisher in _PLACEHOLDERS:
        return False
    # Some source streams insert catalog as a fallback when publisher is absent.
    if ("publisher" not in row and row.get("catalog_key") not in {"public", "intake"}
            and publisher == _text(row.get("catalog")).casefold()):
        return False
    if _text(row.get("topic")).casefold() not in _PLACEHOLDERS:
        return True
    country = _text(row.get("country")).casefold()
    if country not in _PLACEHOLDERS and country not in {"global", "multiple regions", "worldwide"}:
        return True
    return any(_text(row.get(key)).casefold() not in _PLACEHOLDERS
               for key in ("temporal_coverage", "temporalCoverage", "coverage_start", "coverage_end"))


def _utc(value) -> datetime | None:
    try:
        timestamp = datetime.fromisoformat(value) if isinstance(value, str) else value
        if isinstance(timestamp, datetime) and timestamp.utcoffset() is not None:
            return timestamp.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        pass
    return None


def _health(row, health, as_of, access, source):
    """A failed, stale, unbound or ambiguous check is never a fresh success."""
    if not isinstance(health, Mapping) or not health:
        return "missing"
    now = _utc(as_of)
    at = _utc(health.get("last_checked_at", health.get("last_checked_utc")))
    if now is None or at is None or not timedelta(0) <= now - at <= timedelta(hours=MAX_AGE_HOURS):
        return "stale"
    kind = row.get("kind")
    if (health.get("kind", kind) != kind or health.get("id", row.get("id")) != row.get("id")
            or health.get("check_scope") != {"api": "api_sample", "dataset": "dataset_sample"}.get(kind)
            or kind not in ("api", "dataset")):
        return "scope"
    # A changed query may refer to a different dataset, even on the same endpoint.
    endpoint = row.get("endpoint")
    target = row.get("exampleUrl") or endpoint or source
    if health.get("url") != target or not safe_provider_url(target):
        return "unbound"
    if endpoint and endpoint not in (target, target.partition("?")[0]):
        return "unbound"
    code = health.get("http_status", health.get("last_probe_status"))
    status = health.get("source_status")
    if status == "verified" and _utc(health.get("last_verified_at")) == at and code in (None, 200):
        return "success"
    if (status == "access_required" and code in (401, 403) and access == "gated"
            and health.get("expected_auth") is True):
        return "expected_auth"
    return "failed"


def _curated(row: Mapping) -> bool:
    if row.get("reviewed") is True:
        return True
    note = row.get("providerNote")
    if (isinstance(note, dict) and note.get("contract") != "unconfirmed"
            and safe_provider_url(note.get("source")) and isinstance(note.get("facts"), list)
            and any(_text(fact) for fact in note["facts"])):
        return True
    refs = row.get("source_references")
    return bool(_text(row.get("source_note")) and isinstance(refs, list)
                and any(isinstance(r, dict) and safe_provider_url(r.get("url")) for r in refs))


def score_record(record: Mapping, *, featured: bool = False, health: Mapping | None = None,
                 as_of: datetime | str | None = None, curated: bool = False) -> Score:
    """Return raw Day 1 points, strict eligibility and missing evidence.

    health is the latest (kind, id) snapshot row with its approved probe URL.
    as_of is fixed for an entire release. Missing times cannot award health.
    Only a validated editorial note can set curated. No current clock is read.
    """
    source = record.get("provider_url", record.get("source"))
    url = source if safe_provider_url(source) else ""
    description = _description_ok(record)
    access = _explicit_access(record)
    context = _context(record)
    featured = featured is True or record.get("reviewed") is True
    check = _health(record, health, as_of, access, url)
    success = check == "success"
    confirmed = success or check == "expected_auth"
    flags = ((URL if url else 0) | (DESCRIPTION if description else 0)
             | (ACCESS if access else 0) | (CONTEXT if context else 0)
             | (HEALTH if success else 0))
    points = (25 * bool(url) + 25 * description + 20 * bool(access) +
              15 * context + 15 * (featured or success))
    tier = 2 if featured or points >= 70 else 3
    evidence = confirmed or curated is True or _curated(record)
    reasons = []
    if not url:
        reasons.append("provider_url")
    if not description:
        reasons.append("description")
    if not access:
        reasons.append("access")
    if not context:
        reasons.append("publisher_facet")
    if not evidence:
        reasons.append("health_" + check)
    eligible = bool(tier == 2 and url and description and access and evidence)
    return Score(points, tier, eligible, eligible and record.get("kind") == "api" and confirmed,
                 tuple(reasons), flags, url)
