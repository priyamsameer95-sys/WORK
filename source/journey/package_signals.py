"""Reviewed npm SDK adoption, one package per catalog listing.

Run python3 -B package_signals.py --refresh to fetch one full UTC week.
By default this only checks the saved snapshot against the local catalog.
Counts include automated downloads and transitive dependencies. They measure
package downloads, not distinct people, production use, or API request volume.
Source https://github.com/npm/registry/blob/main/docs/download-counts.md
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re
import time
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import urlopen

from card_parts import dest

HERE = Path(__file__).resolve().parent
SNAPSHOT = HERE / 'package_signals.json'
POINT = 'https://api.npmjs.org/downloads/point/'
NAME = re.compile(r'(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*')
REPOSITORY = re.compile(r'[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+')
WEEK = timedelta(days=6)  # The point API includes both endpoints.


def mappings():
    # These identities were reviewed against the source and SDK owner. Never
    # look up a package by fuzzy title or assign a suite to all its products.
    data = json.loads((HERE / 'package_map.json').read_text(encoding='utf-8'))
    with (dest / 'Catalog.csv').open(encoding='utf-8-sig', newline='') as f:
        catalog = {row['listing_id']: row for row in csv.DictReader(f)}
    seen = set()
    for sid, item in data.items():
        if any(catalog.get(sid, {}).get(k) != item[k] for k in ('title', 'source')):
            raise ValueError(f'{sid}: review changed catalog identity')
        pkg = item['package']
        if not NAME.fullmatch(pkg) or pkg in seen or not REPOSITORY.fullmatch(item['repository']):
            raise ValueError(f'{sid}: invalid or duplicate package mapping')
        seen.add(pkg)
    return data


def read_json(url):
    for attempt in range(3):
        try:
            with urlopen(url, timeout=12) as stream:
                return json.loads(stream.read(512 * 1024))
        except (URLError, TimeoutError) as exc:
            if getattr(exc, 'code', None) == 429:
                pause = exc.headers.get('Retry-After', '')
                if attempt == 0 and pause.isdigit() and int(pause) <= 120:
                    print('npm requested a pause, waiting at least a minute', flush=True)
                    time.sleep(max(60, int(pause)))
                    continue
                raise
            if attempt == 2 or getattr(exc, 'code', None) in (400, 401, 403, 404):
                raise
            time.sleep(2 ** attempt)


def check_owner(item, metadata):
    pkg, repo = item['package'], item['repository']
    if metadata.get('name') != pkg or metadata.get('deprecated'):
        raise ValueError(f'{pkg}: package changed or deprecated')
    source = metadata.get('repository') or metadata.get('homepage') or ''
    if isinstance(source, dict):
        source = source.get('url', '')
    # Companies House lists this exact package in its official README. Its
    # npm record omits both URL fields. Keep this exception to that pair.
    if not source and (pkg, repo) == ('@companieshouse/api-sdk-node', 'companieshouse/api-sdk-node'):
        return
    owner = re.fullmatch(r'(?:git\+)?(?:git|https|ssh)://(?:git@)?github\.com/([^/#]+/[^/#]+)(?:#readme)?', source)
    if not owner or owner[1].removesuffix('.git').lower() != repo.lower():
        raise ValueError(f'{pkg}: owner or project changed, recheck the mapping')


def signal(item, checked, end, raw):
    start = end - WEEK
    pkg = item['package']
    if (raw.get('package'), raw.get('start'), raw.get('end')) != (pkg, str(start), str(end)):
        raise ValueError(f'{pkg}: wrong package or incomplete reporting window')
    n = raw.get('downloads')
    if type(n) is not int or not 0 <= n < 2 ** 53:
        raise ValueError(f'{pkg}: invalid download count')
    age = (checked - end).days
    if age not in (1, 2):
        raise ValueError(f'{pkg}: npm has not reported a recent complete week')
    return dict(package=pkg, count=n, start=str(start), end=str(end), checked=str(checked),
                url=f'{POINT}{start}:{end}/{pkg}', evidence='https://github.com/' + item['repository'])


def validate_snapshot(records=None, *, partial=False):
    if records is None:
        records = json.loads(SNAPSHOT.read_text(encoding='utf-8'))
    mapping = mappings()
    if not records or not set(records) <= set(mapping) or (not partial and set(records) != set(mapping)):
        raise ValueError('Snapshot and reviewed SDK mappings differ')
    if len({(r['end'], r['checked']) for r in records.values()}) != 1:
        raise ValueError('Inconsistent SDK reporting periods')
    for sid, row in records.items():
        item = mapping[sid]
        raw = dict(package=row['package'], start=row['start'], end=row['end'], downloads=row['count'])
        if row != signal(item, date.fromisoformat(row['checked']), date.fromisoformat(row['end']), raw):
            raise ValueError(f'{sid}: mismatched SDK or source')
    return records


def refresh():
    mapping = mappings()
    checked = datetime.now(timezone.utc).date()
    # Obtain the latest available end date, then pin every query to it.
    anchor = mapping['community-0']
    sample = read_json(POINT + 'last-week/' + anchor['package'])
    end = date.fromisoformat(sample['end'])
    signal(anchor, checked, end, sample)
    window = f'{POINT}{end-WEEK}:{end}/'

    def verify(item):
        metadata = read_json('https://registry.npmjs.org/' + quote(item['package'], safe='@') + '/latest')
        check_owner(item, metadata)
        time.sleep(0.15)

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(verify, mapping.values()))
    # npm supports batch queries for unscoped packages only. Record validated
    # progress separately in case a cooldown interrupts the scoped checks.
    temporary = SNAPSHOT.with_suffix('.json.part')
    records = {}
    if temporary.exists():
        cached = json.loads(temporary.read_text(encoding='utf-8'))
        if cached and all(r['end'] == str(end) and r['checked'] == str(checked)
                          for r in cached.values()):
            records = validate_snapshot(cached, partial=True)
    ids = [sid for sid in mapping if sid not in records]
    plain = [sid for sid in ids if not mapping[sid]['package'].startswith('@')]
    batches = [plain[i:i + 50] for i in range(0, len(plain), 50)]
    batches.extend([sid] for sid in ids if sid not in plain)
    for batch in batches:
        names = [mapping[sid]['package'] for sid in batch]
        time.sleep(1.2)
        raw = read_json(window + ','.join(names))
        reports = {names[0]: raw} if len(batch) == 1 else raw
        for sid, pkg in zip(batch, names):
            records[sid] = signal(mapping[sid], checked, end, reports[pkg])
        temporary.write_text(json.dumps(records, indent=2) + '\n', encoding='utf-8')
        print(f'{len(records)}/{len(mapping)} download totals', flush=True)
    # Never publish a partial, mixed-date, or mismatched refresh.
    records = {sid: records[sid] for sid in mapping}
    validate_snapshot(records)
    temporary.write_text(json.dumps(records, indent=2) + '\n', encoding='utf-8')
    temporary.replace(SNAPSHOT)
    return records


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--refresh', action='store_true', help='Read npm metadata and download totals')
    snapshot = refresh() if cli.parse_args().refresh else validate_snapshot()
    first = next(iter(snapshot.values()))
    print(f"{len(snapshot)} npm SDKs, {first['start']} through {first['end']} UTC")
