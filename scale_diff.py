"""Keep one private catalog snapshot and the last completed change set on disk.

Each run must supply the full catalog. Call finish only after validating the
expected row count. The caller chooses a stable digest of public content.
The first snapshot counts all records as added but exposes no outbound batch.
This module performs no network requests.
"""
from contextlib import closing
from pathlib import Path
import sqlite3


class ChangeIndex:
    """Atomic full-snapshot diff by (kind, identity), independent of input order."""

    def __init__(self, path):
        path = Path(path)
        if not path.exists():
            path.touch(mode=0o600)
        self._db = db = sqlite3.connect(str(path), isolation_level=None)
        self._size = 0
        try:
            # One transaction per release. A rowid table keeps the two unique
            # indexes small, even when the content digest or canonical is long.
            db.execute("PRAGMA cache_size=-196608")
            db.execute("BEGIN IMMEDIATE")
            tables = {r[0] for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            if tables and tables != {"ci_snapshot", "ci_changes"}:
                raise ValueError("Expected a dedicated catalog change database")
            self.baseline = not tables
            db.execute("""
                CREATE TABLE ci_incoming (
                    kind TEXT NOT NULL, id TEXT NOT NULL, url TEXT NOT NULL,
                    digest BLOB NOT NULL, UNIQUE(kind,id), UNIQUE(url)
                )""")
            self._writer = db.cursor()
        except BaseException:
            self.close()
            raise

    def add(self, kind, identity, url, digest):
        """Any validation or uniqueness failure abandons the entire new snapshot."""
        if self._db is None:
            raise RuntimeError("ChangeIndex is closed")
        try:
            if (not isinstance(kind, str) or not isinstance(identity, str)
                    or not isinstance(url, str) or not isinstance(digest, (str, bytes))
                    or not (kind and identity and url and digest)):
                raise ValueError("Expected nonempty kind, ID, URL and digest")
            if isinstance(digest, str):
                digest = digest.encode("utf-8")
            self._writer.execute("INSERT INTO ci_incoming VALUES (?,?,?,?)",
                                 (kind, identity, url, digest))
            self._size += 1
        except sqlite3.IntegrityError as exc:
            self.close()
            field = "canonical URL" if "ci_incoming.url" in str(exc) else "identity"
            raise ValueError(f"Duplicate {field} for {kind}/{identity}") from exc
        except BaseException:
            self.close()
            raise

    def finish(self):
        """Commit the snapshot and delta together, then return record counts."""
        db = self._db
        if db is None:
            raise RuntimeError("ChangeIndex is closed")
        try:
            counts = dict(added=self._size, changed=0, unchanged=0, removed=0)
            db.execute("DROP TABLE IF EXISTS ci_changes")
            db.execute("""
                CREATE TABLE ci_changes (
                    kind TEXT, id TEXT, url TEXT, previous_url TEXT, change TEXT,
                    PRIMARY KEY(kind,id)
                ) WITHOUT ROWID""")
            if not self.baseline:
                db.execute("""
                    INSERT INTO ci_changes
                    SELECT n.kind, n.id, n.url, p.url,
                           CASE WHEN p.id IS NULL THEN 'added' ELSE 'changed' END
                    FROM ci_incoming AS n
                    LEFT JOIN ci_snapshot AS p USING(kind,id)
                    WHERE p.id IS NULL OR n.url != p.url OR n.digest != p.digest""")
                db.execute("""
                    INSERT INTO ci_changes
                    SELECT p.kind, p.id, p.url, p.url, 'removed'
                    FROM ci_snapshot AS p
                    LEFT JOIN ci_incoming AS n USING(kind,id)
                    WHERE n.id IS NULL""")
                counts["added"] = 0
                counts.update(db.execute(
                    "SELECT change, count(*) FROM ci_changes GROUP BY change"))
                counts["unchanged"] = self._size - counts["added"] - counts["changed"]
                db.execute("DROP TABLE ci_snapshot")
            db.execute("ALTER TABLE ci_incoming RENAME TO ci_snapshot")
            db.commit()
            return counts
        finally:
            self.close()

    def close(self):
        """Safe in finally blocks. Never commit an interrupted scan."""
        db, self._db = self._db, None
        if db is not None:
            try:
                db.rollback()
            finally:
                db.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.close()


def iter_changes(path, limit=None):
    """Stream committed changes in stable ID order. Removals retain the old URL."""
    if limit is not None and (type(limit) is not int or limit < 0):
        raise ValueError("limit must be a nonnegative integer or None")
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        cursor = db.execute("""
            SELECT kind, id, url, previous_url, change
            FROM ci_changes ORDER BY kind, id LIMIT ?""", (-1 if limit is None else limit,))
        for row in cursor:
            yield dict(row)
