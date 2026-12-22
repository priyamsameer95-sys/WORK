"""US and Canadian public service references. Rebuild with python3 america.py.
One provider-documented example per API. URLs do not imply successful live tests.
"""
import json, gzip
from pathlib import Path

def record(key, title, provider, topic, docs, url, summary, inputs, outputs, auth='', source='', spec='', method='GET'):
    return dict(id=key,name=title,provider=provider,topic=topic,docs=docs,url=url,
                description=summary,inputs=inputs,outputs=outputs,auth=auth,
                source=source or docs,spec=spec,method=method,license='',updated='',
                country='Canada' if key.startswith('ca-') else 'United States')

def records():
    yield record('ca-valet','Valet exchange rates and economic series','Bank of Canada','finance',
        'https://www.bankofcanada.ca/valet/docs',
        'https://www.bankofcanada.ca/valet/observations/FXUSDCAD/json?recent=1',
        'Track the Canadian dollar or chart changes in a published economic series.',
        'Supply the series identifier and format in the path. The recent parameter selects the number of observations.',
        'JSON series definitions and dated observations with values keyed by series identifier.',
        'No key','https://www.bankofcanada.ca/valet-api-how-to/',
        'https://www.bankofcanada.ca/valet/static/swagger/api-en.yml')
    yield record('ca-geomet','MSC GeoMet weather and water data','Environment and Climate Change Canada','weather',
        'https://api.weather.gc.ca/','https://api.weather.gc.ca/collections?f=json',
        'Discover monitoring stations, climate observations and hydrometric collections for a weather or river dashboard.',
        'Set f=json for the collection list. Follow the links for a collection to inspect its supported queries.',
        'JSON collections with identifiers, titles and links to resources. This request returns metadata.',
        'No key','https://api.weather.gc.ca/collections?lang=en','https://api.weather.gc.ca/openapi?f=json')
    yield record('ca-statcan-wds','Canadian statistics web data service','Statistics Canada','statistics',
        'https://www.statcan.gc.ca/en/developers/wds/user-guide',
        'https://www150.statcan.gc.ca/t1/wds/rest/getDataFromVectorsAndLatestNPeriods',
        'Load recent observations from Canadian statistical tables or update a time series by vector ID.',
        'Send a JSON array with vectorId and latestN for each series, such as [{"vectorId":32164132,"latestN":3}].',
        'JSON status and series objects with reference periods, values and scale information.',
        method='POST')
    yield record('us-govinfo','GovInfo federal publications','U.S. Government Publishing Office','government',
        'https://api.govinfo.gov/docs/',
        'https://api.govinfo.gov/collections/CREC/2018-10-01T00:00:00Z?pageSize=10&offsetMark=*&api_key={YOUR_KEY}',
        'Track changes to the Congressional Record or locate official federal publications by collection.',
        'Collection code, modification start time, pageSize, offsetMark and a personal api_key.',
        'JSON package metadata and a nextPage URL when more records are available.',
        'API key','https://www.govinfo.gov/developers')
    yield record('us-loc-digital','Library of Congress digital collections','Library of Congress','culture',
        'https://www.loc.gov/apis/json-and-yaml/',
        'https://www.loc.gov/search/?q=water&fo=json&c=1',
        'Search digitized maps, photographs and manuscripts or build a themed reading list.',
        'Set q to a search phrase, fo to the response format and c to the results per page.',
        'JSON search results with titles, identifiers, item links and pagination.',
        source='https://www.loc.gov/apis/json-and-yaml/requests/parameters/')
    yield record('us-cfpb-complaints','Consumer Complaint Database','Consumer Financial Protection Bureau','finance',
        'https://cfpb.github.io/api/ccdb/',
        'https://www.consumerfinance.gov/data-research/consumer-complaints/search/api/v1/?size=1',
        'Explore published complaints about financial products and compare reported issues by company.',
        'Set size to limit the number of returned complaint records.',
        'JSON search results with complaint metadata such as product, issue, company and date received.',
        'No key')

if __name__ == '__main__':
    rows=list(records())
    for key in ('id','name','docs','url'):
        assert len(set(r[key] for r in rows)) == len(rows)
    assert all(isinstance(v,str) for r in rows for v in r.values())
    assert all(r['inputs'] and r['outputs'] and r['docs'].startswith('https://') for r in rows)
    Path(__file__).with_suffix('.jsonl.gz').write_bytes(gzip.compress(
        b''.join((json.dumps(r,ensure_ascii=False)+'\n').encode() for r in rows),mtime=0))
    print(len(rows),'documented APIs')
