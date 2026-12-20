"""Append or update curated records without renumbering existing deep links.

The WebAssembly searcher uses a record's TSV line number as its detail ID.
The browser uses that same number to read a page of 32 APIs or 384 datasets.
Only touched detail pages are repacked. The original snapshot is left intact.
"""

import base64
import gzip
import json
import re
import unicodedata


def _raw(packed, name):
    return gzip.decompress(base64.b64decode(packed[name], validate=True))


def _store(packed, name, value):
    if not isinstance(value, bytes):
        value = json.dumps(value, ensure_ascii=False, separators=(',', ':'),
                           allow_nan=False).encode()
    packed[name] = base64.b64encode(
        gzip.compress(value, compresslevel=5, mtime=0)
    ).decode()


def _words(*values):
    # As in app/tools/pack.py, preserve Devanagari marks and remove Latin accents.
    raw = unicodedata.normalize('NFKD', ' '.join(str(v) for v in values if v).lower())
    raw = re.sub(r'[\u0300-\u036f]', '', raw)
    return re.sub(r'[^a-z0-9\u0900-\u097f\u0370-\u052f\u0600-\u06ff\u4e00-\u9fff]+',
                  ' ', raw).strip()


def _index(row, key, tags, info, other, original=None):
    # Rust weights a match in the title above a tag, then the summary, then fields.
    old = original.decode().split('\t') if original else ['140', '', '', '', '', '', '']
    rank = int(row.get('rank', old[0]))
    if len(old) != 7 or not -32768 <= rank <= 32767:
        raise ValueError(f'Invalid search record for {key}')
    title = _words(row['service'])
    fields = [str(rank), '1' if row['access'] == 'No key' else '0', _words(key), title]
    # Preserve aliases, registry terms and field names already indexed for this API.
    tags = [*tags, row.get('keywords'), old[3] if old[3] != title else '']
    for prior, extra in zip(old[4:], [tags, info, other]):
        fields.append(' '.join(dict.fromkeys(_words(prior, *extra).split())))
    return '\t'.join(fields).encode()


def _page(packed, pages, prefix, size, pos):
    name = prefix + str(pos // size)
    if name not in pages:
        pages[name] = json.loads(_raw(packed, name)) if name in packed else []
    page = pages[name]
    if len(page) == pos % size:
        page.append(None)
    return page, pos % size


def _unique(records, key):
    seen = set()
    for record in records:
        value = record[key]
        if not value or value in seen:
            raise ValueError(f'Missing or duplicate {key} in import: {value}')
        seen.add(value)
        yield value, record


def merge(packed, services, datasets):
    """Upsert by service_id and by unique, single-dataset catalogue key."""
    result, pages = packed.copy(), {}
    head = json.loads(_raw(packed, 'head'))
    ids = {h[0]: i for i, h in enumerate(head)}
    lines = _raw(packed, 'services').splitlines()
    if len(lines) != len(head) or len(ids) != len(head):
        raise ValueError('Service index and header table disagree')
    for sid, patch in _unique(services, 'service_id'):
        pos = ids.setdefault(sid, len(head))
        page, offset = _page(packed, pages, 's', 32, pos)
        if pos == len(head):
            head.append(None)
            lines.append(None)
        elif page[offset]['service_id'] != sid:
            raise ValueError(f'Service page mismatch at {pos}')
        r = {**(page[offset] or {}), **patch}
        r.setdefault('family', 'directory')
        r.setdefault('kind', 'API or feed')
        r.setdefault('op_count', len(r.get('extra_ops', [])))
        r.setdefault('review', 'Review docs')
        page[offset] = r
        name, by, area, data = r['service'], r['publisher'], r.get('area', ''), r.get('data', '')
        head[pos] = [sid, name, by, area, r['access'], r['kind'], data[:290], r['op_count'],
                     r['review'], r.get('method', '') if r.get('url') else '', r['family']]
        lines[pos] = _index(r, sid, [area, by, _words(name).replace(' ', '')],
                            [r.get('topic'), data, r.get('tags')], [r.get('fields')], lines[pos])
    _store(result, 'head', head)
    _store(result, 'services', b'\n'.join(lines))

    if datasets:
        cats = json.loads(_raw(packed, 'cats'))
        # Work on bytes: decoding this entire multilingual index quadruples memory.
        lines = _raw(packed, 'datasets').splitlines()
        changed = False
        for key, d in _unique(datasets, 'key'):
            if key in cats and 'position' not in cats[key]:
                raise ValueError(f'Import would replace an existing registry: {key}')
            pos = cats[key]['position'] if key in cats else len(lines)
            page, offset = _page(packed, pages, 'd', 384, pos)
            if key not in cats:
                lines.append(None)
            elif page[offset][0] != key:
                raise ValueError(f'Dataset page mismatch at {pos}')
            links = list(dict.fromkeys(d.get('related_service_ids', [])))
            if set(links) - ids.keys():
                raise ValueError(f'Unknown related API for {key}')
            cats[key] = dict(
                key=key, section='Datasets', position=pos, count='1', unit='Dataset',
                name=d.get('originName') or d['publisher'], area=d['area'],
                access=d.get('auth') or d['access'], headers=d.get('headers', {}),
                docs=d.get('docs_url'), raw=d.get('source_url'), rule=d.get('notes'),
                licence=d.get('licence'), format=d.get('format'), related_service_ids=links,
                resources=d.get('resources',[]), title=d['service'], code=d['code'],
                source_snapshot=d.get('snapshot') or d.get('asof'),
            )
            page[offset] = [d.get(field, '') for field in (
                'key', 'code', 'service', 'topic', 'publisher', 'asof', 'data', 'access',
                'method', 'route_role', 'url', 'source_url', 'licence', 'credential')]
            new = _index(d, d['code'], [d['area']], [d['publisher'], d.get('topic')],
                         [d['code'], d.get('data')])
            changed |= new != lines[pos]
            lines[pos] = new
        _store(result, 'cats', cats)
        if changed:
            lines.append(b'')
            _store(result, 'datasets', b'\n'.join(lines))
    for name, records in pages.items():
        _store(result, name, records)
    return result
