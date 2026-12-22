"""Offline checks. Never access npm while building or running tests."""
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import unquote

import package_signals as sdk


class TestSdkDownloads(unittest.TestCase):
    def test_catalog_identity_and_period(self):
        rows = sdk.validate_snapshot()
        self.assertEqual(rows['community-0']['package'], 'openmeteo')
        self.assertEqual(rows['community-1159']['package'], '@openfoodfacts/openfoodfacts-nodejs')
        self.assertEqual(rows['community-1350']['package'], '@google/earthengine')
        self.assertEqual(rows['uk-5e719a10e1d722d9']['package'], 'notifications-node-client')
        self.assertEqual(len({r['package'] for r in rows.values()}), len(rows))
        self.assertNotIn('googleapis', {r['package'] for r in rows.values()})

    def test_mismatched_source_or_period(self):
        rows = sdk.validate_snapshot()
        partial = {'community-0': rows['community-0']}
        with self.assertRaises(ValueError):
            sdk.validate_snapshot(partial)
        self.assertEqual(sdk.validate_snapshot(partial, partial=True), partial)
        for field, bad in [('url', 'https://example.com'), ('evidence', ''),
                           ('end', '2000-01-01'), ('checked', '2000-01-02')]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                sdk.validate_snapshot({**rows, 'community-0': {**rows['community-0'], field: bad}})

    def test_reject_owner_changes_and_deprecation(self):
        item = sdk.mappings()['community-0']
        metadata = {'name': 'openmeteo', 'repository': {'url': 'git+https://github.com/open-meteo/typescript.git'}}
        sdk.check_owner(item, metadata)
        for fields in [{'repository': {'url': 'https://github.com/unrelated/typescript'}},
                       {'repository': 'https://foo.example/github.com/open-meteo/typescript'},
                       {'deprecated': 'moved'}, {'name': 'unrelated'}]:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                sdk.check_owner(item, {**metadata, **fields})

    def test_exact_complete_week_and_integer_values(self):
        item = sdk.mappings()['community-0']
        today = date(2026, 1, 9)
        end = date(2026, 1, 8)
        raw = dict(package='openmeteo', start='2026-01-02', end='2026-01-08', downloads=0)
        self.assertEqual(sdk.signal(item, today, end, raw)['count'], 0)
        for field, bad in [('package', 'other'), ('start', '2026-01-01'), ('end', '2026-01-07'),
                           ('downloads', -1), ('downloads', True), ('downloads', None),
                           ('downloads', 1.5), ('downloads', 2 ** 53)]:
            with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                sdk.signal(item, today, end, {**raw, field: bad})
        for checked in [end, date(2026, 1, 12)]:
            with self.assertRaises(ValueError):
                sdk.signal(item, checked, end, raw)

    def test_failure_preserves_snapshot(self):
        previous = sdk.SNAPSHOT.read_bytes()
        with patch.object(sdk, 'read_json', side_effect=TimeoutError), self.assertRaises(TimeoutError):
            sdk.refresh()
        self.assertEqual(sdk.SNAPSHOT.read_bytes(), previous)

    def test_partial_downloads_resume_without_publishing_them(self):
        data = sdk.mappings()
        subset = {i: data[i] for i in ['community-0', 'community-801', 'community-1350']}
        repos = {x['package']: x['repository'] for x in subset.values()}
        end = datetime.now(timezone.utc).date() - timedelta(days=1)
        calls = []

        def points(pkg):
            return dict(package=pkg, start=str(end - sdk.WEEK), end=str(end), downloads=7)

        def read(url):
            if url.startswith('https://registry.npmjs.org/'):
                pkg = unquote(url.split('/')[-2])
                return dict(name=pkg, repository='https://github.com/' + repos[pkg])
            if 'last-week' in url:
                return points('openmeteo')
            calls.append(url)
            if url.endswith('/openmeteo,airtable'):
                return {k: points(k) for k in ('openmeteo', 'airtable')}
            if url.endswith('/@google/earthengine'):
                if len(calls) == 2:
                    raise TimeoutError
                return points('@google/earthengine')
            self.fail(url)

        with TemporaryDirectory() as tmp, patch.object(sdk, 'mappings', return_value=subset), \
                patch.object(sdk, 'read_json', side_effect=read), patch.object(sdk.time, 'sleep'), \
                patch.object(sdk, 'SNAPSHOT', Path(tmp) / 'sdk.json'):
            sdk.SNAPSHOT.write_text('{}')
            with self.assertRaises(TimeoutError):
                sdk.refresh()
            self.assertEqual(sdk.SNAPSHOT.read_text(), '{}')
            self.assertEqual(sdk.refresh(), json.loads(sdk.SNAPSHOT.read_text()))
            self.assertEqual(len(calls), 3)
            self.assertEqual(calls[1], calls[2])


if __name__ == '__main__':
    unittest.main()
