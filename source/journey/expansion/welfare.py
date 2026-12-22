"""Curated aggregate welfare services. Rebuild locally with python3 welfare.py.
Each example represents a service and is not an additional dataset.
"""
import gzip, json
from pathlib import Path

def record(key, title, provider, country, topic, docs, url, summary, inputs, outputs, auth='No key', spec=''):
    return dict(id=key,name=title,provider=provider,country=country,topic=topic,
                docs=docs,url=url,description=summary,inputs=inputs,outputs=outputs,
                source=docs,spec=spec,method='GET',auth=auth,license='',updated='')

def records():
    yield record('gb-ukhsa-dashboard','Health security dashboard indicators','UK Health Security Agency',
        'United Kingdom','health','https://ukhsa-dashboard.data.gov.uk/access-our-data/getting-started',
        'https://api.ukhsa-dashboard.data.gov.uk/themes',
        'Browse UK public health statistics by theme, then follow the links to topics and local measures.',
        'No parameters for the themes index. Follow a theme link to see its available topics.',
        'JSON array of theme names and links, including immunisation and climate and environment.')
    yield record('gb-givefood','Food bank donation requests','Give Food',
        'United Kingdom','food','https://www.givefood.org.uk/api/2/',
        'https://www.givefood.org.uk/api/2/needs/',
        'Show recent UK food bank requests. Credit Give Food, preserve the original item order and link to the shopping list where possible.',
        'No parameters for recent requests. Refresh regularly and follow the bank link to check its current list.',
        'JSON list of request identifiers, discovery timestamps, food bank names and links, and the requested items.')
    yield record('gb-stat-xplore','Benefits and social security statistics','Department for Work and Pensions',
        'United Kingdom','government','https://stat-xplore.dwp.gov.uk/webapi/online-help/Open-Data-API.html',
        'https://stat-xplore.dwp.gov.uk/webapi/rest/v1/schema',
        'Explore UK benefit statistics through Stat-Xplore. Discover available measures before building a custom table.',
        'Send the APIKey header from a server. Use field and measure identifiers from the schema to submit a separate table query.',
        'JSON catalog of accessible datasets, fields and measures. The table operation returns aggregate results.',
        auth='API key')
    yield record('us-hud-fmr','Fair market rents by area and bedroom count','US Department of Housing and Urban Development',
        'United States','housing','https://www.huduser.gov/portal/dataset/fmr-api.html',
        'https://www.huduser.gov/hudapi/public/fmr/data/5002175925?year=2017',
        'Compare rental benchmarks across US counties or metro areas. This example uses Rutland County, Vermont.',
        'Send a bearer token in the Authorization header. Use the area identifier in the path and optionally select a year.',
        'JSON with the geographic area, year and rent benchmarks by bedroom count. Some areas report ZIP code breakdowns.',
        auth='Account and bearer token required')
    yield record('global-unhcr-statistics','Refugee and displacement statistics','UNHCR',
        'Global','population','https://api.unhcr.org/docs/refugee-statistics.html',
        'https://api.unhcr.org/population/v1/countries/',
        'Compare displaced populations or asylum claims over time. Start with the official country identifiers.',
        'No parameters for the first page of countries. Use the page parameter to continue. Statistical queries can filter by year, country of origin and country of asylum.',
        'JSON with page, maxPages and country records in items. Records include UNHCR codes, ISO codes and names.')
    yield record('global-worldbank-pip','Poverty and inequality estimates by country','World Bank',
        'Global','economy','https://api.worldbank.org/pip/v1/openapi.json',
        'https://api.worldbank.org/pip/v1/pip?country=IND&year=2011&povline=3',
        'Explore poverty estimates at a chosen poverty line and compare inequality across surveys. This example retrieves estimates for India.',
        'Set country to a three-letter code, year to the reporting year and povline to the poverty threshold. Check the purchasing power basis before comparing releases.',
        'JSON with reporting year, survey coverage, poverty line, headcount ratio, poverty gap and Gini coefficient.',
        spec='https://api.worldbank.org/pip/v1/openapi.json')

if __name__=='__main__':
    rows=list(records())
    for field in ('id','name','docs','url'):
        assert len(set(r[field] for r in rows))==len(rows)
    assert all(isinstance(v,str) for r in rows for v in r.values())
    output=Path(__file__).with_suffix('.jsonl.gz')
    output.write_bytes(gzip.compress(b''.join((json.dumps(r,ensure_ascii=False)+'\n').encode() for r in rows),mtime=0))
    assert [json.loads(line) for line in gzip.open(output)]==rows
    print(len(rows),'documented welfare services')
