"""Developer practice services. Rebuild with python3 learning.py.
Read-only example responses were checked without credentials. The access
description applies to each listed example. These shared fixtures may change.
"""
from pathlib import Path
import gzip
import json


def records():
    for slug, name, provider, docs, url, description, inputs, outputs in [
        ('codewars','Codewars programming exercises','Codewars',
         'https://dev.codewars.com/#get-code-challenge',
         'https://www.codewars.com/api/v1/code-challenges/valid-braces',
         'Look up a coding kata to plan a study session or compare supported languages.',
         'Supply the challenge ID or slug in the path. This example uses valid-braces.',
         'JSON with the exercise name, description, rank, language list and tags.'),
        ('booker','Restful-booker practice reservations','Mark Winteringham',
         'https://restful-booker.herokuapp.com/apidoc/index.html',
         'https://restful-booker.herokuapp.com/booking?checkin=2025-01-01',
         'Build a reservation lookup or practice writing tests against a shared booking sandbox.',
         'The checkin query accepts a date in YYYY-MM-DD format. Omit it for all booking IDs.',
         'JSON array of bookingid objects. An empty array can be a valid result.'),
        ('brands','Automation Exercise shopping practice','Automation Exercise',
         'https://www.automationexercise.com/api_list',
         'https://automationexercise.com/api/brandsList',
         'Build a shopping filter or test handling repeated labels using a practice store.',
         'No parameters are needed for the brand list.',
         'The body contains responseCode and a brands array with id and brand. Parse the JSON text even if the server advertises HTML.'),
        ('books','Simple Books practice catalog','Valentin Despa',
         'https://github.com/vdespa/introduction-to-postman-course/blob/main/simple-books-api.md',
         'https://simple-books-api.click/books?limit=1',
         'Practice filtering books or showing an availability badge. Order operations require authentication.',
         'Optional limit from 1 to 20 and type of fiction or non-fiction.',
         'JSON array of books with id, name, type and available fields.'),
        ('challenges','API Challenges testing exercises','EvilTester',
         'https://apichallenges.eviltester.com/api/docs',
         'https://apichallenges.eviltester.com/api/challenges',
         'Build a checklist of REST exercises or pick an HTTP response code to practice.',
         'No parameters are needed for the public list. Tracking progress requires a challenger session.',
         'JSON with a challenges array. Each exercise includes an id, name and description.'),
    ]:
        yield dict(id='learn-'+slug, name=name, provider=provider, docs=docs,
                   url=url, spec='', description=description, country='Global',
                   topic='code', auth='No key', license='', source=docs, updated='',
                   method='GET', inputs=inputs, outputs=outputs)


if __name__ == '__main__':
    rows = list(records())
    for key in ('id','name','provider','docs','url'):
        assert len({r[key] for r in rows}) == len(rows)
    assert all(all(isinstance(v,str) for v in r.values()) and r['inputs'] and r['outputs'] for r in rows)
    target = Path(__file__).with_suffix('.jsonl.gz')
    target.write_bytes(gzip.compress(b''.join((json.dumps(r, ensure_ascii=False)+'\n').encode() for r in rows), mtime=0))
    print(len(rows),'distinct API records')
