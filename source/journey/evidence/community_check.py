"""Offline validation of extraction boundaries and released community rows."""
import unittest
from community_extract import *
class CommunityChecks(unittest.TestCase):
    def test_public_documents(self):
        for u in ('http://invalid/','https://example.com:8080/','https://user@host.org/','https://host.org/?apiKey=do-not-keep','https://127.0.0.1/'):
            with self.assertRaises(Refused):clean(u)
        self.assertTrue(disallowed('/*/*/issues/*','/x/y/issues/1'))
        self.assertFalse(disallowed('/*/*/issues/*','/x/y'))
        self.assertTrue(disallowed('/*/private$','/docs/private'))
        self.assertFalse(disallowed('/*/private$','/docs/private-example'))
    def test_request_extraction(self):
        self.assertEqual(operations(words('<td>GET</td><td>/routes</td><td>Browse</td>')),[dict(method='GET',path='/routes',title='Routes')])
        self.assertEqual(operations('POST /update'),[])
        self.assertEqual(endpoint('/books?lang=en&token=discard&topic=history')['inputs'],['lang','topic'])
        self.assertIsNone(endpoint('/private/profile'))
        self.assertFalse(json_doc('{"error":"temporarily unavailable"}'))
        self.assertEqual(json_doc('{"books":[{"title":"example"}]}')['outputs'],['books','title'])
        self.assertFalse(as_topic('Join our Newsletter',{'title':'Catalog','provider':'Publisher'}))
    def test_population(self):
        releases=json.loads((HERE/'community.json').read_text())
        self.assertEqual(set(releases),{r['id'] for r in rows()})
        for rid,e in releases.items():
            self.assertIn(e['status'],('docs','spec','catalog','snapshot','blocked','unavailable'),rid)
            self.assertNotEqual(e.get('reason'),'Pending fetch',rid)
            self.assertTrue(e['url'].startswith('https://'),rid)
            if e['status'] in ('docs','spec','snapshot'):
                self.assertTrue(any(e.get(key) for key in ('operations','inputs','outputs','sample','concepts','topics')),rid)
            else:self.assertTrue(e['reason'],rid)
            for op in e.get('operations',[]):
                self.assertIn(op['method'],('GET','POST'),rid)
                self.assertRegex(op['path'],r'^/[^?#@\s]*$',rid)
                self.assertNotIn('://',op['path'],rid)
    def test_specific_examples(self):
        official=json.loads((HERE/'community.json').read_text())
        self.assertEqual(official['community-2']['sample']['Daily Category'],'NR')
        self.assertEqual(official['community-63']['operations'][0]['path'],'/films')
        self.assertEqual(official['community-1096']['sample']['STATE'],'KARNATAKA')
if __name__=='__main__':unittest.main()
