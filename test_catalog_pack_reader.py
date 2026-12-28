import gzip
import hashlib
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile
from unittest.mock import patch

from catalog_pack import CatalogStorageError, open_catalog
from catalog_search import SearchIndexBuilder, search
from catalog_records import locator_asset, locator_bucket


def j(obj):
    return json.dumps(obj, separators=(',', ':')).encode()


def fixture(path, corrupt=None):
    groups = {'api': [[{'kind':'api', 'id':f'api-{i}'} for i in range(100)], [{'kind':'api', 'id':'api-100'}]],
              'dataset': [[{'kind':'dataset', 'id':f'data-{i}'} for i in range(2500)], [{'kind':'dataset', 'id':'data-2500'}]]}
    lookup = {'api':{}, 'dataset':{}}
    blocks = {'api':[], 'dataset':[]}
    members = {}
    for kind, parts in groups.items():
        for number, rows in enumerate(parts, 1):
            blocks[kind].append((len(rows)+31)//32)
            for offset, row in enumerate(rows):
                bucket = locator_bucket(kind, row['id'])
                lookup[kind].setdefault(bucket, []).append(f"{row['id']}\t{number}\t{offset}\n")
            for i in range(0, len(rows), 32):
                members[f'blocks/{kind}/{number:04d}/{i//32:04d}.jsonl.gz'] = gzip.compress(b''.join(j(row)+b'\n' for row in rows[i:i+32]), mtime=0)
    for kind, buckets in lookup.items():
        for bucket, lines in buckets.items():
            members[locator_asset(kind,bucket)] = gzip.compress(''.join(lines).encode(),mtime=0)
    manifest={'counts':{'apis':101,'datasets':2501}, 'lookup':{k:list(v) for k,v in lookup.items()},
              'apis':{'parts':[{'count':len(rows)} for rows in groups['api']]},
              'datasets':{'parts':[{'count':len(rows)} for rows in groups['dataset']]}}
    search={'api':101,'dataset':2501,'release':'test-release'}
    cat=j(manifest); sea=j(search)
    members['catalog/index.json']=cat
    members['catalog/search/index.json']=sea
    members['catalog/search/v2-test/terms/abc.json.gz']=b'example'
    meta={'version':1,'blockRows':32,'counts':manifest['counts'],'catalogSha256':hashlib.sha256(cat).hexdigest(),
          'searchSha256':hashlib.sha256(sea).hexdigest(),'searchRelease':'test-release','blocks':blocks}
    members['pack.json']=j(meta)
    if corrupt:
        corrupt(members)
    with ZipFile(path,'w',compression=ZIP_STORED) as z:
        for name,data in members.items(): z.writestr(name,data)


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'pack.zip'
        fixture(self.path)
        self.cat=open_catalog(self.path)
        self.addCleanup(self.cat.close)

    def test_cold_reads_and_adjacent_boundaries(self):
        with patch.object(self.cat.archive,'read',wraps=self.cat.archive.read) as read:
            self.assertEqual(self.cat.record('dataset','data-33')['id'],'data-33')
            self.assertEqual(read.call_count,2)
            self.assertEqual(self.cat.record('dataset','data-33')['id'],'data-33')
            self.assertEqual(read.call_count,2)
        for i in [0,31,32,63,64,2499,2500]:
            self.assertEqual(self.cat.record('dataset',f'data-{i}')['id'],f'data-{i}')
        self.assertIsNone(self.cat.record('dataset','data-does-not-exist'))
        self.assertIsNone(self.cat.record('bad','data-1'))
        self.assertIsNone(self.cat.record('dataset','../x'))

    def test_reverse_search_ordinals(self):
        for kind, identity, expected in [
            ("api", "api-0", 0), ("api", "api-100", 100),
            ("dataset", "data-0", 101), ("dataset", "data-2500", 2601)]:
            self.assertEqual(self.cat.ordinal(kind, identity), expected)
            self.assertEqual(self.cat.record_at(expected)["id"], identity)
        self.assertIsNone(self.cat.ordinal("dataset", "data-missing"))
        self.assertIsNone(self.cat.ordinal("dataset", "../unsafe"))

    def test_browse_boundaries(self):
        rows, start, pages, count=self.cat.browse('dataset',5)
        self.assertEqual((len(rows),start,pages,count),(500,2000,6,2501))
        self.assertEqual(rows[0]['id'],'data-2000')
        self.assertEqual(self.cat.browse('dataset',6)[0][0]['id'],'data-2500')
        self.assertIsNone(self.cat.browse('dataset',7))
        self.assertEqual(self.cat.browse('api',2)[0][0]['id'],'api-100')
        self.assertIsNone(self.cat.browse('api',3))

    def test_parallel_reads_and_assets(self):
        ids=[f'data-{i}' for i in range(1000)]
        with ThreadPoolExecutor(max_workers=16) as executor:
            rows=list(executor.map(lambda x:self.cat.record('dataset',x)['id'],ids))
        self.assertEqual(rows,ids)
        self.assertEqual(self.cat.read_asset('catalog/search/v2-test/terms/abc.json.gz'),b'example')
        with self.assertRaises(CatalogStorageError): self.cat.read_asset('../private')

    def test_search_with_concurrent_posting_reads(self):
        path=Path(self.tmp.name)/'search.zip'
        with ZipFile(self.path) as original:
            members={name:original.read(name) for name in original.namelist()}
        builder=SearchIndexBuilder()
        for kind, count in [('api',101), ('dataset',2501)]:
            for i in range(count):
                identity=('api-' if kind=='api' else 'data-')+str(i)
                builder.add({'kind':kind,'id':identity,'title':'Weather station '+str(i),
                             'canonicalUrl':'https://example.com/'+identity,
                             'metadataUrl':'https://example.com/json/'+identity})
        for name, content in builder.assets(): members[name]=content
        search_manifest=members['catalog/search/index.json']
        meta=json.loads(members['pack.json'])
        meta['searchSha256']=hashlib.sha256(search_manifest).hexdigest()
        meta['searchRelease']=json.loads(search_manifest)['release']
        members['pack.json']=j(meta)
        with ZipFile(path,'w',compression=ZIP_STORED) as archive:
            for name, data in members.items(): archive.writestr(name,data)
        cat=open_catalog(path)
        try:
            with ThreadPoolExecutor(max_workers=8) as executor:
                results=list(executor.map(lambda _: search('q=weather&limit=20',cat.read_asset,resolve=cat.record),range(20)))
            self.assertTrue(all(r['total']==2602 and len(r['items'])==20 for r in results))
        finally: cat.close()

    def test_missing_or_corrupt_blocks_fail_closed(self):
        for action in ('missing','corrupt','wrongid'):
            path=Path(self.tmp.name)/(action+'.zip')
            target='blocks/dataset/0001/0000.jsonl.gz'
            def damage(m):
                if action=='missing': del m[target]
                elif action=='corrupt': m[target]=b'broken'
                else: m[target]=gzip.compress(b''.join(j({'id':f'bad-{i}','kind':'dataset'})+b'\n' for i in range(32)),mtime=0)
            fixture(path,damage)
            cat=open_catalog(path)
            with self.assertRaises(CatalogStorageError): cat.record('dataset','data-0')
            cat.close()

    def test_missing_pack_and_mixed_manifest(self):
        with self.assertRaises(CatalogStorageError): open_catalog(self.path.parent/'missing')
        path=self.path.parent/'mixed.zip'
        fixture(path,lambda m:m.update({'catalog/search/index.json':b'{}'}))
        with self.assertRaises(CatalogStorageError): open_catalog(path)


if __name__=='__main__': unittest.main()
