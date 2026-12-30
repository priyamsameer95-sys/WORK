"""Checks for catalog snapshot integration and release rollback."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from catalog_http import LazyCatalog, dispatch
import publish


class LocalCatalogIntegrationTests(unittest.TestCase):
    def test_missing_snapshot_returns_uncached_503(self):
        with tempfile.TemporaryDirectory() as tmp:
            catalog = LazyCatalog(Path(tmp) / 'missing.pack')
            for path in ('/record/api/example', '/api/v2/records/api/example', '/api/v2/search', '/browse'):
                with self.subTest(path=path):
                    status, headers, _ = dispatch(catalog, path)
                    self.assertEqual(status, 503)
                    self.assertEqual(headers['Cache-Control'], 'no-store')

    def test_failed_build_preserves_both_previous_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'dist').mkdir()
            (root/'catalog_runtime').mkdir()
            (root/'dist'/'marker').write_text('old public')
            (root/'catalog_runtime'/'catalog.pack').write_text('old private')
            with patch.object(publish, 'ROOT', root), patch.object(publish, 'OUT', root/'dist'), \
                 patch.object(publish, 'RUNTIME', root/'catalog_runtime'), \
                 patch.object(publish, 'compile_site', return_value=iter([('marker',b'new public')])), \
                 patch.object(publish, 'build_pack', side_effect=ValueError('bad catalog')):
                with self.assertRaises(ValueError): publish.write_site()
            self.assertEqual((root/'dist'/'marker').read_text(), 'old public')
            self.assertEqual((root/'catalog_runtime'/'catalog.pack').read_text(), 'old private')

    def test_failed_second_swap_restores_both_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'dist').mkdir()
            (root/'catalog_runtime').mkdir()
            (root/'dist'/'marker').write_text('old public')
            (root/'catalog_runtime'/'catalog.pack').write_text('old private')
            def make_pack(fresh, target, *, block_rows, block_codec):
                self.assertEqual((block_rows, block_codec), (128, "gzip"))
                target.parent.mkdir(parents=True)
                target.write_text('new private')
            original=Path.rename
            def rename(source, target):
                if source.name=='dist' and source.parent.name.startswith('.ci-build-'):
                    raise OSError('injected failure')
                return original(source,target)
            with patch.object(publish, 'ROOT', root), patch.object(publish, 'OUT', root/'dist'), \
                 patch.object(publish, 'RUNTIME', root/'catalog_runtime'), \
                 patch.object(publish, 'compile_site', return_value=iter([('marker',b'new public')])), \
                 patch.object(publish, 'build_pack', side_effect=make_pack), patch.object(Path, 'rename', rename):
                with self.assertRaises(OSError): publish.write_site()
            self.assertEqual((root/'dist'/'marker').read_text(), 'old public')
            self.assertEqual((root/'catalog_runtime'/'catalog.pack').read_text(), 'old private')


if __name__ == '__main__': unittest.main()
