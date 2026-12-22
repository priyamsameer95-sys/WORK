"""Refresh exact, allowlisted public project stars. No account or API key needed."""
import json
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'github_signals.json'


def projects():
    mapping = json.loads((ROOT / 'github_map.json').read_text())
    if len(set(v.lower() for v in mapping.values())) != len(mapping):
        raise ValueError('One repository must map to one directory listing')
    for name in mapping.values():
        if not re.fullmatch(r'[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+', name):
            raise ValueError('Bad GitHub slug')
    return mapping


def batches(names):
    parts = []
    for name in names:
        term = 'repo:' + name
        if len(parts) == 10 or len(' '.join(parts + [term])) > 250:
            yield ' '.join(parts)
            parts = []
        parts.append(term)
    if parts:
        yield ' '.join(parts)


def select(row, requested):
    repo = row['full_name']
    stars = row['stargazers_count']
    if repo.lower() not in requested or row['archived'] or row['fork'] or row.get('disabled') or row.get('private'):
        return
    if type(stars) is not int or stars < 0:
        raise ValueError('Invalid star count')
    return {'repo': repo, 'stars': stars, 'id': int(row['id'])}


def fetch_batch(query):
    url = 'https://api.github.com/search/repositories?' + urlencode({'q':query,'per_page':30})
    for attempt in range(3):
        response = subprocess.check_output([
            'curl','-q','--silent','--show-error','--max-time','25','--retry','1',
            '--user-agent','Common-Indices-catalog/2','--write-out','\n%{http_code}','--url',url])
        body, code = response.rsplit(b'\n', 1)
        if code == b'200':
            return json.loads(body)
        if code in (b'403', b'429') and attempt<2 and b'limit' in body.lower():
            print('Waiting 70 seconds for the public search allowance.',flush=True)
            time.sleep(70)
            continue
        raise RuntimeError(f'Search HTTP {code!r} {body[:250]!r}')


def refresh():
    names = {v.lower(): k for k,v in projects().items()}
    day = datetime.now(timezone.utc).date().isoformat()
    # Resume only matching batches checked on this same UTC day.
    checkpoint = OUT.with_suffix('.batches.part')
    cache = json.loads(checkpoint.read_text()) if checkpoint.is_file() else {}
    done = cache.get('done',{}) if cache.get('day')==day else {}
    result = {}
    pending = False
    for query in batches(names):
        if query in done:
            result.update(done[query])
            continue
        if pending:
            time.sleep(9)
        page = fetch_batch(query)
        pending = True
        batch = {}
        if page.get('incomplete_results') or len(page['items']) != page['total_count']:
            raise RuntimeError('Incomplete search. Retaining the previous snapshot.')
        for row in page['items']:
            entry = select(row,names)
            if entry:
                batch[names[entry['repo'].lower()]] = entry
                print(entry['repo'],entry['stars'],str(row.get('description') or '')[:95],flush=True)
        result.update(batch)
        done[query] = batch
        checkpoint.write_text(json.dumps(dict(day=day,done=done)))
    if not result or (OUT.exists() and len(result)<0.8*len(json.loads(OUT.read_text())['rows'])):
        raise RuntimeError('Unexpected coverage drop. Review before replacing the snapshot.')
    if OUT.exists():
        previous = json.loads(OUT.read_text())['rows']
        for sid, record in result.items():
            if sid in previous and previous[sid]['id'] != record['id']:
                raise ValueError('Repository identity changed. Check mapping for ' + sid)
    temp = OUT.with_suffix('.part')
    snapshot = {'observed_at': datetime.now(timezone.utc).date().isoformat(), 'rows': result}
    temp.write_text(json.dumps(snapshot,indent=2,sort_keys=True)+'\n')
    temp.replace(OUT)
    checkpoint.unlink(missing_ok=True)
    print(len(result),'verified project matches')


if __name__ == '__main__':
    refresh()
