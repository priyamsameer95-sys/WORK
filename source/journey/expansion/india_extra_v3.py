"""Curated Indian public feeds. One catalog per producer, never per layer.

Reproduce with python3 -B expansion/india_extra_v3.py. Recheck the exact
public GET examples with --check. Only this public metadata is keyless.
"""
import argparse
import gzip
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

OUT = Path(__file__).with_suffix('.jsonl.gz')
MAPS = [
    ('up', 'onemapup.nic.in/server', 'OneMap Uttar Pradesh',
     'National Informatics Centre, Uttar Pradesh',
     'Find GIS services for Noida, Greater Noida and public works in Uttar Pradesh.'),
    ('tg', 'tgrac.telangana.gov.in/arcgis', 'Telangana geospatial services',
     'Telangana Remote Sensing Applications Centre',
     'Find mapping services for administrative areas, agriculture and land use in Telangana.'),
    ('br', 'gis.fmiscwrdbihar.gov.in/arcgis', 'Bihar water resources maps',
     'Water Resources Department, Government of Bihar',
     'Find flood management, rainfall atlas and river mapping services in Bihar.'),
]


def records():
    for code, path, name, owner, description in MAPS:
        base = 'https://' + path + '/rest/services'
        yield dict(
            id='in-gis-' + code, name=name + ' directory', provider=owner,
            country='India', topic='water' if code == 'br' else 'geography',
            description=description + ' The directory is public. Individual layers may require permission.',
            docs=base + '/', source=base + '/', spec='', url=base+'?f=pjson',
            updated='2026-12-21', license='', auth='No key', method='GET',
            inputs='f selects the response format. Choose pjson for readable JSON or json for compact JSON.',
            outputs='ArcGIS server version, folder names and a list of services with their names and types.'
        )
    base = 'https://shm.kerala.gov.in/'
    yield dict(
        id='in-kerala-shm', name='Kerala horticulture announcements',
        provider='State Horticulture Mission, Government of Kerala',
        country='India', topic='farming',
        description='Browse published notices and workshop announcements from Kerala’s horticulture mission in English and Malayalam.',
        docs='https://developer.wordpress.org/rest-api/reference/posts/', source=base,
        spec='', url=base+'wp-json/wp/v2/posts?per_page=2&page=1&_fields=id,date,link,title',
        updated='2026-12-21', license='', auth='No key', method='GET',
        inputs='page starts at 1. per_page sets the number of posts, from 1 to 100. _fields is a comma-separated list of fields.',
        outputs='A list of posts. Each sample record has an ID, local publication date, article URL and title.rendered.'
    )


def check(row):
    with urlopen(row['url'], timeout=22) as response:
        payload = json.loads(response.read(400000))
    if row['id'] == 'in-kerala-shm':
        valid = payload and all('rendered' in item['title'] and item['link'] for item in payload)
    else:
        valid = payload.get('currentVersion') and payload.get('folders') and 'services' in payload
    if not valid:
        raise ValueError(row['id'])
    print(row['id'], 'OK')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    rows = list(records())
    if parser.parse_args().check:
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(check, rows))
    data = ''.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) + '\n' for r in rows)
    OUT.write_bytes(gzip.compress(data.encode(), mtime=0))
