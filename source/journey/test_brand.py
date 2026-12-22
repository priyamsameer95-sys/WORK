"""Cross-check the 2027 tokens against the deployed app, font files and guide routes."""
import base64
import re
import subprocess
import unittest
from unittest.mock import patch

import serve
from card_parts import dest, here, mvp
from test_serve import handler


class RegisterBrand(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.css=(dest/'preview.css').read_text()
        cls.page=(dest/'index.html').read_text()
        with mvp.open('rb') as f:
            cls.offline_head=f.read(2600000).decode(errors='ignore').split('<script id="packed"')[0]

    def test_fonts_work_without_a_third_party(self):
        with patch.object(serve,'ROOT',dest):
            for name in ['space-grotesk','inter','jetbrains-mono']:
                rel='fonts/'+name+'.woff2'
                data=(dest/rel).read_bytes()
                self.assertEqual(data[:4],b'wOF2')
                self.assertEqual(int.from_bytes(data[8:12],'big'),len(data))
                self.assertIn('OPEN FONT LICENSE',(dest/'fonts'/(name+'-LICENSE.txt')).read_text().upper())
                self.assertIn(rel,self.css)
                self.assertIn('/'+rel,serve._GUIDE_STYLE)
                self.assertIn('data:font/woff2;base64,'+base64.b64encode(data).decode(),self.offline_head)
                h=handler()
                h.command='GET'
                h.path='/'+rel
                h.do_GET()
                self.assertEqual(h.send_bytes.call_args.args,(200,data,'font/woff2'))
        self.assertNotIn('fonts.googleapis.com',self.css)
        self.assertNotIn('url("fonts/',self.offline_head)

    def test_palette_and_interactions(self):
        palette=dict(paper='FFFFFF',mist='F3F5F7',ink='0B0D10',mute='48505B',hair='D8DDE3')
        palette.update({'ink-2':'2C323B','signal-get':'03543F','signal-post':'1035A6',
                        'signal-patch':'78350F','signal-del':'8E1B12'})
        for token,rgb in palette.items():
            self.assertIn('--ci-'+token+':#'+rgb,self.css)
        self.assertIn('--ci-radius:0px',self.css)
        self.assertIn('--ci-tap-min:44px',self.css)
        self.assertIn('prefers-reduced-motion:reduce',self.css)
        self.assertIn('[dir=rtl] .ci-mark',self.css)
        self.assertIn('What data do you need today?',self.page)
        self.assertIn('What data do you need today?',self.offline_head)
        self.assertEqual(self.css.count('{'),self.css.count('}'))
        for old in ('#f35c2a','#a73510','#fbfaf7','square-land'):
            self.assertNotIn(old,self.css.lower())
        mark=(here/'mark.svg').read_text().strip()
        self.assertEqual(mark.count('<rect '),4)
        self.assertEqual(self.page.count(mark),2)
        self.assertIn('viewBox="0 0 34 36"',mark)

    def test_artwork_is_separate(self):
        self.assertNotIn('--scene:url(',self.css)
        self.assertEqual((dest/'artwork.css').read_text().count('--scene:url('),184)
        self.assertIn('artwork.css',(dest/'preview.js').read_text())
        self.assertIn('--scene:url(',self.offline_head)

    def test_access_is_independent_of_live_status(self):
        js=(here/'result.js').read_text()
        program=js[js.index('function accessSignal'):js.index('function modelForApi')]+"""
const assert=require('node:assert/strict');
assert.equal(accessSignal('No API key required'),'get');
assert.equal(accessSignal('Check access'),'');
assert.equal(accessSignal('Keyless index'),'patch');
assert.equal(accessSignal('Free API key'),'patch');
for(const [verb,signal] of Object.entries({GET:'get',POST:'post',PUT:'patch',PATCH:'patch',DELETE:'del'}))
  assert.equal(methodSignal(verb),signal);
"""
        subprocess.run(['node','-'],input=program,text=True,check=True)
