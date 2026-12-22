"""Compile verifiable public interest indicators without collecting product events.

Only exact stable identifiers cross the build boundary. Search positions are
assigned afresh on each build. Normal builds never send provider requests.
"""
from collections import Counter
from datetime import date, datetime, timezone
import json
from pathlib import Path
from urllib.parse import urlsplit

from dataset_signals import load_dataset_signals
from french_signals import service_ids
from github_signals import projects
from package_signals import validate_snapshot

ROOT = Path(__file__).resolve().parent
HOSTS = {"stars":"github.com", "sdk":"api.npmjs.org", "reuses":"www.data.gouv.fr",
         "views":"www.data.gouv.fr", "downloads":"api.us.socrata.com"}


def load(name):
    return json.loads((ROOT / (name + '_signals.json')).read_text(encoding='utf-8'))


def add(table, key, metric, value, source, url, observed, **extra):
    """Do not interpret missing measurements as low usage."""
    if value is None:
        return
    if type(value) is not int or not 0 <= value < 2**53:
        raise ValueError('Invalid public counter')
    if not value:
        return
    host = HOSTS[metric]
    if metric == 'views' and key.startswith('d'):
        host = HOSTS['downloads']
    parts = urlsplit(url)
    if parts.scheme != 'https' or parts.netloc != host:
        raise ValueError('Unexpected public counter source')
    day = date.fromisoformat(observed)
    if observed != day.isoformat() or day > datetime.now(timezone.utc).date():
        raise ValueError('Invalid public counter date')
    entry = table.setdefault(key, {})
    if metric in entry:
        raise ValueError('Duplicate public counter')
    entry[metric] = dict(n=value, source=source, url=url, day=observed, **extra)


def build_popularity(packed, head):
    table = {}
    ids = {row[0]:'s'+str(i) for i,row in enumerate(head)}
    github = load('github')
    permitted = projects()
    seen = set()
    for sid,row in github['rows'].items():
        if permitted[sid].lower() != row['repo'].lower() or row['id'] in seen:
            raise ValueError('Unexpected or duplicated GitHub project')
        seen.add(row['id'])
        add(table, ids[sid], 'stars', row['stars'], row['repo'],
            'https://github.com/' + row['repo'], github['observed_at'])
    for sid,row in validate_snapshot().items():
        add(table, ids[sid], 'sdk', row['count'], row['package'], row['url'],
            row['checked'], start=row['start'], end=row['end'], project=row['evidence'])
    register = load('french')
    expected = service_ids(packed)
    for sid,row in register['rows'].items():
        if expected.get(row['id']) != (sid,row['source']):
            raise ValueError('Mismatched registry identifier')
        for metric in ('reuses','views'):
            add(table, ids[sid], metric, row[metric], 'data.gouv.fr',
                row['source'], register['observed_at'])
    for row in load_dataset_signals(packed):
        add(table, 'd'+str(row['index']), row['metric'], row['value'], row['source'],
            row['url'], row['observed_at'])
    metrics = Counter(k for entry in table.values() for k in entry)
    if set(metrics) != set(HOSTS):
        raise ValueError('A public source disappeared. Check the snapshots.')
    summary = dict(apis=sum(k.startswith('s') for k in table),
                   datasets=sum(k.startswith('d') for k in table),
                   measures=dict(metrics),
                   dates=sorted({v['day'] for row in table.values() for v in row.values()}))
    return table,summary
