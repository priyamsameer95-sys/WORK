"""Release-bound, read-only local catalog snapshot for the hosted renderer."""
import gzip
import hashlib
import json
import lzma
from bisect import bisect_right
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import re
from threading import RLock
from zipfile import BadZipFile, ZipFile
import zlib

from catalog_records import PART_SIZES, PAGE_SIZES, VALID_ID, locator_asset, locator_bucket

MAX_MEMBER = 32 * 1024 * 1024
MEMBER = re.compile(r"catalog/(?:index\.json|lookup/(?:api|dataset)/[0-9a-f]+\.txt\.gz|search/[A-Za-z0-9_./-]+)")


class CatalogStorageError(OSError):
    """Catalog snapshot is missing, damaged, or internally inconsistent."""


class PackedCatalog:
    def __init__(self, path):
        self.path = Path(path)
        self._read_lock = RLock()
        try:
            self.archive = ZipFile(self.path, 'r')
            names = self.archive.namelist()
            if len(names) != len(set(names)):
                raise ValueError('duplicate archive member')
            self.names = frozenset(names)
            info = json.loads(self._read('pack.json'))
            self.info = info
            self.block_rows = info['blockRows']
            self.block_codec = info.get('blockCodec', 'gzip')
            if info['version'] != 1 or type(self.block_rows) is not int or not 1 <= self.block_rows <= 2500:
                raise ValueError('invalid archive version')
            if self.block_codec not in ('gzip', 'xz'):
                raise ValueError('invalid block codec')
            catalog_bytes = self._read('catalog/index.json')
            search_bytes = self._read('catalog/search/index.json')
            if hashlib.sha256(catalog_bytes).hexdigest() != info['catalogSha256'] or hashlib.sha256(search_bytes).hexdigest() != info['searchSha256']:
                raise ValueError('snapshot digest mismatch')
            catalog = json.loads(catalog_bytes)
            search = json.loads(search_bytes)
            if catalog['counts'] != info['counts'] or search['release'] != info['searchRelease']:
                raise ValueError('snapshot release mismatch')
            if search['api'] != info['counts']['apis'] or search['dataset'] != info['counts']['datasets']:
                raise ValueError('search count mismatch')
            for kind in PART_SIZES:
                parts = catalog[kind + 's']['parts']
                counts = info['blocks'][kind]
                if len(parts) != len(counts):
                    raise ValueError('part count mismatch')
                for part, count in zip(parts, counts):
                    expected = (part['count'] + self.block_rows - 1) // self.block_rows
                    if type(count) is not int or count != expected:
                        raise ValueError('block count mismatch')
                if sum(p['count'] for p in parts) != info['counts'][kind + 's']:
                    raise ValueError('record count mismatch')
            self._catalog = catalog
            self._part_ends = {}
            for kind in PART_SIZES:
                ends, count = [], 0
                for part in catalog[kind + 's']['parts']:
                    count += part['count']
                    ends.append(count)
                self._part_ends[kind] = ends
            self._addresses = lru_cache(maxsize=64)(self._load_addresses)
            self._lines = lru_cache(maxsize=32)(self._load_lines)
        except (OSError, KeyError, TypeError, ValueError, BadZipFile, EOFError, zlib.error) as exc:
            if hasattr(self, 'archive'):
                self.archive.close()
            raise CatalogStorageError('Catalog snapshot unavailable') from exc

    def _read(self, name):
        try:
            entry = self.archive.getinfo(name)
            if entry.file_size > MAX_MEMBER:
                raise ValueError('member too large')
            with self._read_lock:
                return self.archive.read(entry)
        except (OSError, KeyError, BadZipFile, EOFError, RuntimeError, zlib.error, ValueError) as exc:
            raise CatalogStorageError('Catalog snapshot unavailable') from exc

    def read_asset(self, name):
        if not isinstance(name, str) or not MEMBER.fullmatch(name) or '..' in name.split('/'):
            raise CatalogStorageError('Invalid catalog asset')
        if '/terms/' in name and name.endswith('.json.gz'):
            compressed = name[:-3] + '.xz'
            if compressed in self.names:
                return self._read(compressed)
        return self._read(name)

    def manifest(self):
        return self._catalog

    def _gunzip(self, encoded):
        try:
            with gzip.GzipFile(fileobj=BytesIO(encoded)) as stream:
                data = stream.read(MAX_MEMBER + 1)
            if len(data) > MAX_MEMBER:
                raise ValueError('member too large')
            return data
        except (OSError, EOFError, ValueError, zlib.error) as exc:
            raise CatalogStorageError('Catalog snapshot unavailable') from exc

    def _load_addresses(self, kind, bucket):
        if bucket not in self._catalog['lookup'][kind]:
            return {}
        try:
            rows = self._gunzip(self._read(locator_asset(kind, bucket))).decode('ascii').splitlines()
            result = {}
            for line in rows:
                identity, part, offset = line.split('\t')
                if identity in result or not VALID_ID.fullmatch(identity) or locator_bucket(kind, identity) != bucket:
                    raise ValueError('bad lookup')
                result[identity] = (int(part), int(offset))
            return result
        except (ValueError, UnicodeError, KeyError, TypeError) as exc:
            raise CatalogStorageError('Catalog snapshot unavailable') from exc

    def _load_lines(self, kind, part, block):
        try:
            info = self._catalog[kind + 's']['parts'][part - 1]
            blocks = self.info['blocks'][kind]
            if part < 1 or part > len(blocks) or block < 0 or block >= blocks[part - 1]:
                raise ValueError('invalid block')
            suffix = 'xz' if self.block_codec == 'xz' else 'gz'
            encoded = self._read(f'blocks/{kind}/{part:04d}/{block:04d}.jsonl.{suffix}')
            if self.block_codec == 'xz':
                stream = lzma.LZMADecompressor(memlimit=64 * 1024 * 1024)
                data = stream.decompress(encoded, max_length=MAX_MEMBER + 1)
                if len(data) > MAX_MEMBER or not stream.eof or stream.unused_data:
                    raise ValueError('invalid compressed block')
            else:
                data = self._gunzip(encoded)
            lines = data.splitlines()
            expected = min(self.block_rows, info['count'] - block * self.block_rows)
            if len(lines) != expected:
                raise ValueError('invalid block size')
            return lines
        except (ValueError, IndexError, KeyError, TypeError, EOFError, lzma.LZMAError) as exc:
            raise CatalogStorageError('Catalog snapshot unavailable') from exc

    def _row(self, kind, part, offset):
        try:
            if part < 1 or offset < 0 or offset >= self._catalog[kind + 's']['parts'][part - 1]['count']:
                raise ValueError('invalid record offset')
            block, index = divmod(offset, self.block_rows)
            row = json.loads(self._lines(kind, part, block)[index])
            if row['kind'] != kind or not VALID_ID.fullmatch(row['id']):
                raise ValueError('invalid record')
            return row
        except (ValueError, IndexError, KeyError, TypeError, UnicodeError) as exc:
            raise CatalogStorageError('Catalog snapshot unavailable') from exc

    def record(self, kind, identity):
        if kind not in PART_SIZES or not isinstance(identity, str) or not VALID_ID.fullmatch(identity):
            return None
        address = self._addresses(kind, locator_bucket(kind, identity)).get(identity)
        if address is None:
            return None
        row = self._row(kind, *address)
        if row['id'] != identity:
            raise CatalogStorageError('Catalog snapshot unavailable')
        return row

    def ordinal(self, kind, identity):
        """Resolve a stable record ID to its immutable search ordinal."""
        if kind not in PART_SIZES or not isinstance(identity, str) or not VALID_ID.fullmatch(identity):
            return None
        address = self._addresses(kind, locator_bucket(kind, identity)).get(identity)
        if address is None:
            return None
        part, offset = address
        if self._row(kind, part, offset)["id"] != identity:
            raise CatalogStorageError("Catalog snapshot unavailable")
        base = self._catalog["counts"]["apis"] if kind == "dataset" else 0
        if part > 1:
            base += self._part_ends[kind][part - 2]
        return base + offset

    def record_at(self, ordinal):
        """Read by search ordinal, which is API rows followed by dataset rows."""
        api_count = self._catalog['counts']['apis']
        total = api_count + self._catalog['counts']['datasets']
        if type(ordinal) is not int or ordinal < 0 or ordinal >= total:
            raise CatalogStorageError('Invalid catalog ordinal')
        kind = 'api' if ordinal < api_count else 'dataset'
        index = ordinal if kind == 'api' else ordinal - api_count
        ends = self._part_ends[kind]
        part = bisect_right(ends, index)
        offset = index - (ends[part - 1] if part else 0)
        return self._row(kind, part + 1, offset)

    def browse(self, kind, page):
        if kind not in PART_SIZES or not isinstance(page, int) or page < 1:
            return None
        count = self._catalog['counts'][kind + 's']
        size = PAGE_SIZES[kind]
        pages = (count + size - 1) // size
        if page > pages:
            return None
        first = (page - 1) * size
        rows = []
        for pos in range(first, min(first + size, count)):
            part, offset = divmod(pos, PART_SIZES[kind])
            rows.append(self._row(kind, part + 1, offset))
        return rows, first, pages, count

    def close(self):
        self.archive.close()


def open_catalog(pack_path):
    return PackedCatalog(pack_path)
