"""Private offline reconciliation of the three release inputs: feeds, XML and GSC.

This never rewrites dist or production. Outputs include sensitive landing-page data.
Each run is bound to a fixed catalogue, inventory, health snapshot and reporting date.
"""
from collections import Counter
import csv
from datetime import datetime
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlsplit, parse_qsl

from index_policy import POLICY_VERSION, score_record
from index_sitemaps import SITE, iter_sitemap_entries

BASE = Path(__file__).resolve().parent
BATCH = 10000
PART = {'api': r'catalog/services/\d+\.json', 'dataset': r'catalog/data/\d+\.jsonl\.gz'}
TRACKING = {'ref', 'gclid', 'fbclid'}


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def load(file):
    return json.loads(file.read_bytes())


def normalize_page(url):
    """Map a known tracking variant, preserving case and all meaningful state."""
    parts = urlsplit(url)
    if parts.scheme != 'https' or parts.netloc.lower() != 'commonindices.com' or parts.fragment:
        return None
    if any(not (k.lower().startswith('utm_') or k.lower() in TRACKING)
           for k, _ in parse_qsl(parts.query, keep_blank_values=True)):
        return None
    return SITE + (parts.path or '/')


def read_clicks(files):
    clicks = {}
    for path in files:
        with path.open(encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)
            keys = {k.strip().lower(): k for k in (reader.fieldnames or ())}
            label = next((keys[k] for k in ('url', 'top pages', 'page') if k in keys), None)
            if not label or 'clicks' not in keys:
                raise ValueError('A GSC Pages export with page and clicks is required')
            for row in reader:
                value = int(row[keys['clicks']].strip().replace(',', ''))
                url = row[label].strip()
                if not url or value < 0:
                    raise ValueError('Invalid traffic row')
                key = normalize_page(url) or url
                # Multiple exports can overlap. Protect the URL without inflating totals.
                clicks[key] = max(value, clicks.get(key, 0))
    return clicks


def verified_bytes(root, part, kind):
    url = part['url']
    rel = url.removeprefix(SITE + '/')
    if url != SITE + '/' + rel or not re.fullmatch(PART[kind], rel):
        raise ValueError('Unexpected catalogue part path')
    path = (root / rel).resolve(strict=True)
    if root.resolve() not in path.parents:
        raise ValueError('Escaping feed path')
    raw = path.read_bytes()
    if len(raw) != part['bytes'] or sha256(raw).hexdigest() != part['sha256']:
        raise ValueError('Feed digest mismatch ' + rel)
    return raw


def read_part(root, part, kind):
    raw = verified_bytes(root, part, kind)
    rows = json.loads(raw)['records'] if kind == 'api' else [
        json.loads(line) for line in gzip.GzipFile(fileobj=io.BytesIO(raw))]
    if len(rows) != part['count'] or any(row.get('kind') != kind for row in rows):
        raise ValueError('Feed count or kind mismatch ' + part['url'])
    return rows


def setup(db):
    db.executescript("""
    PRAGMA temp_store=FILE;
    PRAGMA cache_size=-100000;
    PRAGMA journal_mode=WAL;
    PRAGMA synchronous=NORMAL;
    CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS inventory (
        url TEXT PRIMARY KEY, child TEXT NOT NULL, lastmod TEXT
    ) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS records (
        kind TEXT NOT NULL, id TEXT NOT NULL, url TEXT NOT NULL UNIQUE, score INTEGER NOT NULL,
        tier INTEGER NOT NULL CHECK(tier IN (2,3)), flags INTEGER NOT NULL, featured INTEGER NOT NULL,
        eligible INTEGER NOT NULL, verified_api INTEGER NOT NULL, reasons TEXT NOT NULL,
        candidate_key BLOB, resource_key BLOB, PRIMARY KEY(kind,id)
    ) WITHOUT ROWID;
    """)


def remember(db, name, value):
    db.execute('INSERT OR REPLACE INTO state VALUES(?,?)', (name, str(value)))


def checkpoint(db, name):
    value = db.execute('SELECT value FROM state WHERE key=?', (name,)).fetchone()
    return value[0] if value else None


def audit_maps(db, directory):
    if checkpoint(db, 'inventory_done'):
        return
    with db:
        db.execute('DELETE FROM inventory')
        db.executemany('INSERT INTO inventory VALUES(?,?,?)',
                       ((url, child, stamp) for child, url, stamp in iter_sitemap_entries(directory)))
        remember(db, 'inventory_done', 1)


def record_values(row, featured, health, as_of, shared):
    kind, identity = row['kind'], row['id']
    url = row['canonicalUrl']
    key = (kind, identity)
    if key in featured and featured[key] != url:
        raise ValueError('Featured owner moved without review')
    if kind == 'api' and row.get('description') in shared and not row.get('reviewed'):
        row = dict(row, sharedDescription=True)
    if key not in featured and url != f'{SITE}/record/{kind}/{identity}':
        raise ValueError('Unexpected nonfeatured canonical path')
    scored = score_record(row, featured=key in featured, health=health.get(f'{kind}:{identity}'), as_of=as_of)
    match = edition = None
    if scored.provider_url and row.get('title'):
        # A match only creates a review group. Endpoint, edition and country
        # conflicts cannot silently redirect a click-bearing or reviewed asset.
        match = sha256(json.dumps([kind, row['title'], scored.provider_url], ensure_ascii=False).encode()).digest()
        edition = sha256(json.dumps([row.get(k) for k in ('identifier','endpoint','method','country','version',
                                                          'edition','temporal_coverage')], sort_keys=True).encode()).digest()
    return (kind, identity, url, scored.score, scored.tier, scored.flags, int(key in featured),
            int(scored.eligible), int(scored.verified_api), ','.join(scored.reasons), match, edition)


def score_parts(db, root, manifest, featured, health, as_of):
    desc = Counter(row.get('description') for part in manifest['apis']['parts']
                   for row in read_part(root, part, 'api') if row.get('description'))
    shared = {v for v, n in desc.items() if n > 1}
    for kind in PART:
        prior = int(checkpoint(db, kind) or 0)
        pending = []
        parts = manifest[kind+'s']['parts']
        for i, part in enumerate(parts, 1):
            if i <= prior:
                # API parts have already been checked in the shared description pass.
                if kind != 'api':
                    verified_bytes(root, part, kind)
                continue
            pending.extend(record_values(row, featured, health, as_of, shared)
                           for row in read_part(root, part, kind))
            if len(pending) >= BATCH or i == len(parts):
                with db:
                    db.executemany('INSERT INTO records VALUES(?,?,?,?,?,?,?,?,?,?,?,?)', pending)
                    remember(db, kind, i)
                pending.clear()
                if i % 40 == 0 or i == len(parts):
                    print(f'{kind} parts {i}/{len(parts)}', flush=True)
        if db.execute('SELECT count(*) FROM records WHERE kind=?', (kind,)).fetchone()[0] != manifest['counts'][kind+'s']:
            raise ValueError('Active count mismatch for ' + kind)
    if db.execute('SELECT count(*) FROM records WHERE featured=1 AND tier=2').fetchone()[0] != len(featured):
        raise ValueError('Missing or demoted featured record')


def begin(root, xml, as_of, db):
    if datetime.fromisoformat(as_of).utcoffset() is None:
        raise ValueError('Use an explicit timestamp with offset')
    files = [root/'catalog/index.json', root/'catalog/pages.json',
             BASE/'source_health_snapshot.json', BASE/'source_health_manifest.json',
             BASE/'index_policy.py', BASE/'index_audit.py', BASE/'index_sitemaps.py',
             *sorted(xml.glob('sitemap*.xml*'))]
    fingerprints = [(p.name, digest(p)) for p in files]
    signature = sha256(json.dumps(fingerprints+[('time', as_of), ('policy', POLICY_VERSION)]).encode()).hexdigest()
    if checkpoint(db, 'signature') not in (None, signature):
        raise ValueError('Snapshot changed. Use a new directory for a new run.')
    with db:
        db.execute("DELETE FROM state WHERE key='complete'")
        remember(db, 'signature', signature)
        remember(db, 'catalog_sha256', digest(files[0]))
        remember(db, 'as_of', as_of)
    manifest, pages = load(files[0]), load(files[1])
    featured = {(r['kind'],r['id']):r['canonicalUrl'] for r in pages['records']}
    if (pages['count'] != len(featured) or len(featured) != len(pages['records'])
            or pages['allCount'] != sum(manifest['counts'].values())):
        raise ValueError('Unreconciled featured or catalogue counts')
    health = load(files[2])['records']
    # A manifest alone cannot prove which endpoint an old observation tested.
    # Respect explicit URLs on a snapshot. Missing bindings cannot earn credit.
    audit_maps(db, xml)
    score_parts(db,root,manifest,featured,health,as_of)
    if fingerprints != [(p.name, digest(p)) for p in files]:
        raise ValueError('Snapshot drift')
    with db:
        remember(db, 'complete', signature)
    return manifest
