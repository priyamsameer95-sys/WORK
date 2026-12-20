"""Offline invariants for the curated examples. No provider calls."""
import unittest
from urllib.parse import parse_qs, urlsplit

from audit_inputs import rows
from community_routes import _EXAMPLES, community_exceptions, community_route
from request_rules import Invalid, prepare_plan, render
from serve import check_url


class CommunityRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = {r['service_id']: r for r in rows if r.get('family') == 'community'}

    def plan(self, n):
        return prepare_plan(community_route(self.catalog['community-' + str(n)]))

    def test_membership_and_defaults(self):
        for sid, name in _EXAMPLES:
            with self.subTest(sid=sid):
                row = self.catalog[sid]
                self.assertEqual(row['service'], name)
                plan = prepare_plan(community_route(row))
                self.assertTrue(plan['evidence'].startswith('https://'))
                self.assertEqual(render(plan, {}), plan['url'])
                self.assertEqual(check_url(plan['url']), urlsplit(plan['url']).hostname)
                self.assertNotIn(sid, community_exceptions)
                for f in plan['fields']:
                    if f['type'] == 'enum':
                        self.assertGreater(len(f['values']), 1)
                        for value in f['values']:
                            url = render(plan, {f['key']: value})
                            self.assertEqual(check_url(url), check_url(plan['url']))
        for sid in community_exceptions:
            with self.subTest(sid=sid):
                self.assertEqual(self.catalog[sid]['access'], 'No key')
                self.assertIsNone(community_route(self.catalog[sid]))

    def test_import_metadata_cannot_retarget_examples(self):
        r = self.catalog['community-3']
        for key, value in [('access', 'Key required'), ('method', 'POST'),
                           ('family', 'directory'), ('service', 'Different provider'),
                           ('review', 'Failed check')]:
            self.assertIsNone(community_route({**r, key: value}))
        self.assertEqual(community_route(dict(r, docs_url='https://example.org/'))['url'],
                         community_route(r)['url'])
        one = community_route(r)
        one['fields'][0].clear()
        self.assertTrue(community_route(r)['fields'][0])

    def test_edit_query_and_protect_fixed_values(self):
        plan = self.plan(3)
        uri = urlsplit(render(plan, {'title': 'Pride and Prejudice', 'limit': '2'}))
        self.assertEqual(uri.netloc, 'openlibrary.org')
        self.assertEqual(parse_qs(uri.query), {
            'title': ['Pride and Prejudice'], 'limit': ['2'],
            'fields': ['key,title,author_name,first_publish_year']})
        for changes in [{'fields': '*'}, {'limit': '99999'}, {'callback': 'sample'}, {'title': 'q&offset=1'}]:
            with self.assertRaises(Invalid):
                render(plan, changes)

    def test_edit_path(self):
        plan = self.plan(1263)
        self.assertEqual(render(plan, {'pokemon': 'eevee'}), 'https://pokeapi.co/api/v2/pokemon/eevee')
        for value in ('../example', 'a/b', 'a%2Fb', 'b?name=c', 'a.b'):
            with self.assertRaises(Invalid):
                render(plan, {'pokemon': value})

    def test_coordinates_and_date_limits(self):
        plan = self.plan(2729)
        for changes in [{'latitude': '91'}, {'longitude': '-181'}, {'start': '20240230'},
                        {'start': '20240604'}, {'start': '20100101'}]:
            with self.assertRaises(Invalid):
                render(plan, changes)
        self.assertIn('date=2024-05-04', render(self.plan(1497), {'date': '2024-05-04'}))


if __name__ == '__main__':
    unittest.main()
