#!/usr/bin/env python3
"""Read-only smoke checks for the public Common Indices production service.

Run only after deployment. All search strings are public synthetic examples.
No credentials, personal data, live provider calls or write operations are used.
"""
import json
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE = 'https://commonindices.com'
TIMEOUT = 30
MAX_BYTES = 3_000_000


def require(condition, reason):
    if not condition:
        raise AssertionError(reason)


def request(path, *, body=None, expected=200):
    headers = {'Accept': 'application/json, text/event-stream', 'User-Agent': 'CommonIndicesReleaseSmoke/1.0'}
    data = None
    if body is not None:
        data = json.dumps(body, separators=(',', ':')).encode()
        headers['Content-Type'] = 'application/json'
    query = Request(BASE + path, data=data, headers=headers)
    try:
        with urlopen(query, timeout=TIMEOUT) as response:
            status = response.status
            response_headers = dict(response.headers.items())
            payload = response.read(MAX_BYTES + 1)
    except HTTPError as exc:
        status, response_headers = exc.code, dict(exc.headers.items())
        payload = exc.read(MAX_BYTES + 1)
    except URLError as exc:
        raise AssertionError(f'Unable to reach {path}: {exc.reason}') from exc
    require(status == expected, f'{path} returned HTTP {status}, expected {expected}')
    require(len(payload) <= MAX_BYTES, f'{path} response exceeded size limit')
    return {str(k).lower(): v for k, v in response_headers.items()}, payload


def json_request(path, **kw):
    headers, data = request(path, **kw)
    require('application/json' in headers.get('content-type', '').lower(), f'{path} did not return JSON')
    return headers, json.loads(data)


def uncached(headers, path):
    require('no-store' in headers.get('cache-control', '').lower(), f'{path} did not return no-store')
    require('cdn-cache-control' not in headers and 'vercel-cdn-cache-control' not in headers,
            f'{path} has a CDN cache override')


def rpc(method, params=None):
    path = '/api/mcp'
    headers, value = json_request(path, body={'jsonrpc':'2.0','id':1,'method':method,'params':params or {}})
    uncached(headers, path)
    require(value.get('jsonrpc') == '2.0' and value.get('id') == 1 and 'result' in value,
            f'MCP {method} returned invalid JSON-RPC')
    return value['result']


def call(name, args, *, error=False):
    result = rpc('tools/call', {'name': name, 'arguments': args})
    require(result.get('isError') is error, f'MCP {name} returned an unexpected error state')
    text = result.get('content', [{}])[0].get('text')
    require(isinstance(text, str), f'MCP {name} missing text response')
    return text if error else json.loads(text)


def run():
    _, home = request('/')
    require(b'Common Indices' in home, 'Homepage did not identify Common Indices')
    print('PASS homepage responds and identifies the site')

    path = '/api/v2/privacy'
    headers, privacy = json_request(path)
    uncached(headers, path)
    require(all(x in privacy for x in ('mcp', 'application', 'platform', 'scope')),
            'Privacy response is incomplete')
    print('PASS privacy response and cache policy')

    path = '/api/v1/search?' + urlencode({'q':'groundwater','type':'api','limit':5})
    headers, compact = json_request(path)
    uncached(headers, path)
    require(compact.get('count') == len(compact.get('results', [])), 'Compact result count mismatch')
    row = next((x for x in compact['results'] if x.get('id') == 'water-001'), None)
    require(row and row.get('kind') == 'api' and row.get('type') == 'api', 'Compact handoff fields missing')
    require(bool(row.get('license')), 'Compact search lacks the reviewed water-001 licence')
    print('PASS compact search, licence and handoff fields')

    path = '/api/v2/search?' + urlencode({'q':'groundwater','country':'India','kind':'api','limit':5})
    headers, filtered = json_request(path)
    uncached(headers, path)
    row2 = next((x for x in filtered.get('items', []) if x.get('id') == 'water-001'), None)
    require(row2 and row2.get('license') == row.get('license'), 'Filtered search licence mismatch')
    print('PASS filtered search and licence consistency')

    path = '/api/v2/records/api/water-001?include=guidance'
    headers, guide = json_request(path)
    uncached(headers, path)
    require(guide.get('id') == 'water-001' and guide.get('license') == row.get('license'),
            'Guidance record or licence mismatch')
    print('PASS record guidance and licence consistency')

    path = '/api/v1/search?' + urlencode({'q':'imerg 2024','type':'dataset','limit':5})
    headers, historical = json_request(path)
    uncached(headers, path)
    dated = next((x for x in historical.get('results', []) if x.get('id') == 'cb45e90bf67afd186d289f8c'), None)
    require(dated and dated.get('coverage_end') == '2021-10-27' and dated.get('coverage_match') is False,
            'Historical observation range or year mismatch is incorrect')
    print('PASS observation period and mismatched year indication')

    _, bad = json_request('/api/v1/search?q=water&type=api&limit=0', expected=400)
    require('error' in bad, 'Invalid search did not return a structured error')
    print('PASS invalid search input is rejected')

    init = rpc('initialize', {'protocolVersion':'2025-11-25','capabilities':{},
                              'clientInfo':{'name':'release-smoke','version':'1'}})
    require(init.get('protocolVersion') == '2025-11-25', 'MCP protocol initialization failed')
    tools = rpc('tools/list').get('tools', [])
    require({'search_catalog','get_guidance','get_api_details','get_dataset_details'} <=
            {x.get('name') for x in tools}, 'MCP tools list incomplete')
    result = call('search_catalog', {'query':'groundwater','type':'api','limit':5})
    selected = next((x for x in result.get('results',[]) if x.get('id') == 'water-001'), None)
    require(selected and selected.get('type') == 'api', 'MCP search did not find the sample source')
    for alias in ('kind','type','record_type'):
        details = call('get_guidance', {'id':selected['id'],alias:'api'})
        require(details.get('id') == selected['id'] and details.get('license') == selected.get('license'),
                f'MCP guidance failed with {alias}')
    call('get_guidance', {'id':'water-001','kind':'api','type':'dataset'}, error=True)
    call('get_guidance', {'id':'../','kind':'api'}, error=True)
    print('PASS MCP initialization, search, all three handoff names and invalid arguments')
    print('PASS all production smoke checks')


if __name__ == '__main__':
    try:
        run()
    except (AssertionError, ValueError, KeyError, IndexError) as exc:
        print('FAIL', exc, file=sys.stderr)
        sys.exit(1)
