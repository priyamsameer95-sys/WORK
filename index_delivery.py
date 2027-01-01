"""Read one approved record decision from the private preview artifact.

The release builder validates ownership across the entire candidate. A serving
request checks only the release identity, the decision key and the target URL.
"""
from contextlib import closing
from dataclasses import dataclass
from os import getenv
from pathlib import Path
import sqlite3

from catalog_records import VALID_ID
from discovery_pages import SITE


def preview_enabled():
    if getenv("CI_INDEX_PREVIEW") != "1":
        return False
    env = getenv("VERCEL_ENV")
    if env is None:
        return not getenv("VERCEL")  # An unlabelled hosted request is not a local preview.
    return env in ("preview", "development")


@dataclass(frozen=True)
class Decision:
    action: str
    canonical_url: str
    allow_review: bool = False

    @property
    def robots_meta(self):
        return "noindex, follow" if self.action == "noindex" else "index, follow, max-snippet:-1"

    @property
    def robots_header(self):
        return "noindex, follow" if self.action == "noindex" else "index, follow"


def _owner_url(url, kind):
    if not isinstance(url, str):
        return False
    for prefix in (f"/record/{kind}/", f"/directory/{kind}s/", "/items/"):
        if url.startswith(SITE + prefix):
            return bool(VALID_ID.fullmatch(url[len(SITE + prefix):]))
    return False


def lookup(path: Path, catalog_sha256: str, row: dict) -> Decision | None:
    """Require an exact release match. Any invalid preview input stops delivery."""
    from index_policy import POLICY_VERSION

    kind, identity = row["kind"], row["id"]
    if row["canonicalUrl"] != f"{SITE}/record/{kind}/{identity}" or not _owner_url(row["canonicalUrl"], kind):
        raise ValueError("Unexpected standalone record URL")
    # The private file is immutable for the lifetime of a deployment. Opening
    # read-only per request also allows local builds to atomically replace it.
    uri = path.resolve().as_uri() + "?mode=ro&immutable=1"
    try:
        with closing(sqlite3.connect(uri, uri=True)) as db:
            result = db.execute("""
                SELECT d.action, d.canonical_url
                FROM decisions d
                JOIN meta version ON version.key = 'schema_version' AND version.value = '1'
                JOIN meta snapshot ON snapshot.key = 'catalog_sha256' AND snapshot.value = ?
                JOIN meta policy ON policy.key = 'policy_version' AND policy.value = ?
                WHERE d.kind = ? AND d.id = ?
            """, (catalog_sha256, POLICY_VERSION, kind, identity)).fetchmany(2)
    except sqlite3.Error as exc:
        raise OSError("Preview policy unavailable") from exc
    if len(result) != 1:
        raise ValueError("Preview policy missing or mismatched")
    action, url = result[0]
    if action not in ("keep", "index", "noindex", "canonical") or not _owner_url(url, kind):
        raise ValueError("Invalid preview policy")
    if (url != row["canonicalUrl"]) != (action == "canonical"):
        raise ValueError("Conflicting preview canonical owner")
    return None if action == "keep" else Decision(action, url)
