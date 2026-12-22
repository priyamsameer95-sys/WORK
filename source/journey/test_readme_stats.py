"""Offline regression checks for the single GitHub Readme Stats guide."""
import base64
import datetime
import json
import subprocess
import unittest

import readme_stats as stats
from request_rules import Invalid, prepare_plan, render
from serve import Problem, choose, decode


SID = 'community-1963'
REPO = 'https://github.com/anuraghazra/github-readme-stats'
HOST = 'https://github-readme-stats.vercel.app'
RECORD = dict(service_id=SID, family='community', access='No key', docs_url=REPO)
URLS = [
    HOST + '/api?username=anuraghazra&show_icons=true',
    HOST + '/api/pin/?username=anuraghazra&repo=github-readme-stats',
    HOST + '/api/top-langs/?username=anuraghazra&layout=compact',
]
TRAILER = b'\n200\timage/svg+xml; charset=utf-8'


class ReadmeStatsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plans = [prepare_plan(p) for p in stats.requests_for(RECORD)]
        cls.guide = stats.load_guide({SID: cls.plans})

    def test_only_the_reviewed_listing_gets_the_guide(self):
        self.assertEqual(stats.ID, SID)
        for field, value in [('service_id', 'community-1964'), ('family', 'directory'),
                             ('docs_url', REPO + '-fork'), ('access', 'API key')]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                stats.requests_for({**RECORD, field: value})

    def test_repository_evidence_and_case_links(self):
        guide = self.guide
        self.assertEqual(guide['title'], 'GitHub Readme Stats')
        self.assertEqual(guide['provider'], 'Anurag Hazra')
        self.assertEqual(guide['repository'], REPO)
        self.assertEqual(guide['readme'], 'readme.md')
        self.assertTrue(guide['about'].strip())
        for field in ('revision', 'readmeBlob'):
            self.assertRegex(guide[field], r'^[0-9a-f]{40}$')
        self.assertEqual([case['key'] for case in guide['cases']], ['profile', 'pin', 'languages'])
        for case, plan in zip(guide['cases'], self.plans):
            self.assertEqual(plan['label'], case['name'])
            self.assertEqual(plan['format'], 'svg')
            self.assertTrue(case['anchor'])
            self.assertEqual(plan['evidence'], REPO + '#' + case['anchor'])
            for field in ('benefit', 'place', 'details'):
                self.assertTrue(case[field].strip(), (case['key'], field))

    def test_frozen_cards_match_requests_and_pass_current_decoder(self):
        examples = self.guide['examples']
        datetime.date.fromisoformat(examples['date'])
        self.assertEqual(list(examples['cards']), URLS)
        self.assertEqual([render(plan, {}) for plan in self.plans], URLS)
        for url, marker in zip(URLS, (b'commits', b'stargazers', b'lang-items')):
            with self.subTest(url=url):
                card = examples['cards'][url]
                self.assertTrue(card.startswith('data:image/svg+xml;base64,'))
                raw = base64.b64decode(card.split(',', 1)[1], validate=True)
                self.assertIn(b'data-testid="' + marker + b'"', raw)
                self.assertEqual(decode(0, raw + TRAILER, 'svg'), (200, card))

    def test_changed_defaults_or_order_require_fresh_examples(self):
        changed = dict(self.plans[0], url=URLS[0].replace('anuraghazra', 'octocat'))
        for plans in (self.plans[::-1], [changed] + self.plans[1:], self.plans[:-1]):
            with self.assertRaises(ValueError):
                stats.load_guide({SID: plans})

    def test_edited_inputs_reach_the_expected_card_endpoint(self):
        cases = [
            (dict(username='octocat', show_icons='false', theme='dark'),
             '/api?username=octocat&show_icons=false&theme=dark'),
            (dict(username='octocat', repo='Hello-World', theme=''),
             '/api/pin/?username=octocat&repo=Hello-World'),
            (dict(username='octocat', layout='donut', theme='radical'),
             '/api/top-langs/?username=octocat&layout=donut&theme=radical'),
        ]
        for i, (params, path) in enumerate(cases):
            body = dict(id=SID, choice=i, params=params)
            self.assertEqual(choose({SID: self.plans}, body), HOST + path)
            self.assertEqual(render(self.plans[i], {}), URLS[i])

    def test_all_embed_formats_match_server_request_after_edits(self):
        edits = [dict(username='octocat', theme='dark', show_icons='false'),
                 dict(username='octocat', repo='Hello-World', theme='radical'),
                 dict(username='octocat', layout='donut', theme='')]
        web = (stats.HERE.parent/'app/web/input.js').read_text()
        esc = web[web.index('const esc ='):web.index('const paths =')]
        script = esc + (stats.HERE/'editor.js').read_text() + (stats.HERE/'readme_stats.js').read_text() + """
        const {plans, cases, edits}=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
        console.log(JSON.stringify(plans.map((p,i)=>
          statsEmbed(cases[i].key,edits[i],requestURL(p,edits[i])))));
        """
        data = dict(plans=self.plans, cases=stats.GUIDE['cases'], edits=edits)
        output = subprocess.check_output(['node','-e',script], text=True, input=json.dumps(data))
        snippets = json.loads(output)
        self.assertEqual(len(snippets), 3)
        for i, values in enumerate(snippets):
            url = render(self.plans[i], edits[i])
            target = 'https://github.com/octocat' + ('/Hello-World' if i==1 else '')
            self.assertEqual(values['URL'], url)
            self.assertEqual(values['Markdown'], f"[![{values['alt']}]({url})]({target})")
            self.assertIn(f'href="{target}"', values['HTML'])
            self.assertIn('src="'+url.replace('&','&amp;')+'"', values['HTML'])
            self.assertNotIn('anuraghazra', str(values))

    def test_server_rejects_undeclared_or_invalid_edits(self):
        for choice, params in [(0, dict(username='')), (0, dict(username='a/b')),
                               (0, dict(username='bad--name')), (0, dict(username='u'*40)),
                               (1, dict(repo='..')), (0, dict(username='_abc')),
                               (0, dict(repo='other')), (0, dict(theme='custom')),
                               (0, dict(show_icons='yes')), (1, dict(repo='owner/repo')),
                               (2, dict(layout='other')), (2, dict(token='unused')),
                               (0, dict(url='https://example.org/'))]:
            with self.subTest(choice=choice, params=params), self.assertRaises(Problem) as err:
                choose({SID: self.plans}, dict(id=SID, choice=choice, params=params))
            self.assertEqual(err.exception.status, 400)

    def test_svg_endpoint_allowlist(self):
        for base in ('https://example.org/api', HOST + '.example.org/api',
                     HOST + '/api/gist', HOST + '/api/other', HOST + '/'):
            with self.subTest(base=base), self.assertRaises(Invalid):
                prepare_plan(dict(self.plans[0], url=base + '?username=octocat&show_icons=true'))

    def test_error_cards_and_unsupported_images_are_never_successful(self):
        svg = b'<svg xmlns="http://www.w3.org/2000/svg">%s</svg>'
        ok = b'<g data-testid="main-card-body"/>'
        error = b'<text data-testid="message">Account unavailable</text>'
        invalid = [svg % error, svg % (ok + error), svg % b'', b'<svg>', b'<html/>',
                   b'<!DOCTYPE svg>' + svg % ok, svg % (ok + b' ' * 200000)]
        for content in [b'<script/>', b'<foreignObject/>', b'<image/>', b'<g onload=""/>',
                        b'<use href="https://example.org/sprite.svg#icon"/>']:
            invalid.append(svg % (ok + content))
        responses = [item + TRAILER for item in invalid]
        responses.append((svg % ok) + b'\n200\ttext/html')
        for index, response in enumerate(responses):
            with self.subTest(index=index), self.assertRaises(Problem) as err:
                decode(0, response, 'svg')
            self.assertEqual((err.exception.status, err.exception.http), (502, 200))


if __name__ == '__main__':
    unittest.main()
