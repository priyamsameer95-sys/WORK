"""Search privacy checks use synthetic markers, never real user queries."""
import json
import unittest
from unittest.mock import patch

from catalog_http import dispatch
from catalog_public import search_catalog
from bot_telemetry import event


class SearchPrivacyTests(unittest.TestCase):
    def test_compact_results_are_not_memoized_by_query(self):
        marker = 'synthetic-private-marker-123'
        with patch('catalog_public._search', return_value={'results': []}) as call:
            store = object()
            search_catalog(store, marker)
            search_catalog(store, marker)
        self.assertEqual(call.call_count, 2)

    def test_search_responses_prohibit_shared_caching(self):
        marker = 'synthetic-private-marker-123'
        with patch('catalog_public.search_http', return_value={'results': []}):
            status, headers, body = dispatch(None, '/api/v1/search', 'q='+marker)
            self.assertEqual(status, 200)
            self.assertEqual(headers['Cache-Control'], 'no-store')
            self.assertNotIn('CDN-Cache-Control', headers)
        class Store:
            read_asset = record = record_at = lambda *args: None
        with patch('catalog_search.search', return_value={'items': []}):
            status, headers, body = dispatch(Store(), '/api/v2/search', 'q='+marker)
            self.assertEqual(headers['Cache-Control'], 'no-store')

    def test_public_privacy_disclosure_is_available_without_cache(self):
        status, headers, body = dispatch(None, "/api/catalog", "_route=privacy")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        result = json.loads(body)
        self.assertIn("not been independently verified", result["platform"])
        self.assertIn("tool arguments", result["mcp"])

    def test_telemetry_excludes_query_string(self):
        marker = 'synthetic-private-marker-123'
        data = event('2026-12-28T00:00:00Z', 'bot', '/api/v1/search?q='+marker, 200, None, 1, 'origin')
        self.assertNotIn(marker, json.dumps(data))

if __name__ == '__main__':
    unittest.main()
