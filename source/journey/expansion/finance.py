"""Official economic statistics references. Regenerate with python3 finance.py.

One record per provider service. The four open examples were read successfully.
Banxico requires a token and BEA requires a key. Never store credentials here.
"""
import gzip
import json
from pathlib import Path


def record(slug, name, provider, country, topic, description, docs, url, inputs,
           outputs, auth='No key', spec='', source=''):
    return dict(id=slug, name=name, provider=provider, country=country, topic=topic,
                description=description, docs=docs, source=source or docs, spec=spec,
                url=url, inputs=inputs, outputs=outputs, method='GET', auth=auth,
                license='', updated='')


def records():
    yield record('bis-sdmx', 'International banking and credit statistics', 'Bank for International Settlements',
        'Global', 'finance',
        'Discover BIS statistical series for comparing credit trends or tracking international banking activity.',
        'https://stats.bis.org/api-doc/v2/',
        'https://stats.bis.org/api/v2/structure/dataflow/BIS',
        'Use structure/dataflow with the agency BIS to list available dataflows. Select a flow before querying its observations.',
        'SDMX JSON metadata with data.dataflows, including identifiers, versions and descriptions. This example lists the series collections.',
        spec='https://stats.bis.org/api-doc/v2/bis-stats-api-latest.yaml',
        source='https://data.bis.org/help/tools')
    yield record('jp-boj-series', 'Japan economic and financial time series', 'Bank of Japan',
        'Japan', 'economy',
        'Chart business conditions in manufacturing or compare business sentiment across enterprise sizes.',
        'https://www.stat-search.boj.or.jp/info/api_manual_en.pdf',
        'https://www.stat-search.boj.or.jp/api/v1/getDataCode?format=json&lang=en&db=CO&startDate=202401&endDate=202504&code=TK99F1000601GCQ01000',
        'Supply db and series code. This example selects the CO database, English JSON, and monthly date bounds with startDate and endDate.',
        'RESULTSET lists the series code, name, unit, frequency and observations. Check NEXTPOSITION for another page.')
    yield record('il-boi-sdmx', 'Israeli monetary and exchange rate statistics', 'Bank of Israel',
        'Israel', 'finance',
        'Compare shekel exchange rates or retrieve recent currency observations from the Bank of Israel SDMX database.',
        'https://www.boi.org.il/media/zodneksc/extracting-series-from-the-new-series-database-representative-exchange-rates-example.pdf',
        'https://edge.boi.org.il/FusionEdgeServer/sdmx/v2/data/dataflow/BOI.STATISTICS/EXR/1.0/RER_GBP_ILS?lastNObservations=2&format=csv',
        'Select the EXR dataflow, its version and a series code such as RER_GBP_ILS. Set lastNObservations for a recent window and format for CSV or SDMX JSON.',
        'CSV rows include TIME_PERIOD, OBS_VALUE, base and counter currencies, unit, frequency and release status.')
    yield record('sg-singstat', 'Singapore official statistical tables', 'Singapore Department of Statistics',
        'Singapore', 'statistics',
        'Find economic and demographic tables or chart monthly currency in circulation.',
        'https://www.tablebuilder.singstat.gov.sg/view-api/for-developers',
        'https://tablebuilder.singstat.gov.sg/api/table/tabledata/M700001?limit=1',
        'Use the table resource ID in the path. Set limit and offset to page results or supply timeFilter for a time range.',
        'The JSON Data object contains the title, source, frequency, explanatory notes and rows of values.')
    yield record('mx-banxico-sie', 'Mexico economic and exchange rate series', 'Banco de México',
        'Mexico', 'finance',
        'Look up the latest peso exchange rate or compare observations over a historical date range.',
        'https://www.banxico.org.mx/SieAPIRest/swagger/index.html',
        'https://www.banxico.org.mx/SieAPIRest/service/v1/series/SF43718/datos/oportuno',
        'Send a Bmx-Token header and select an idSeries in the path. SF43718 identifies the peso per US dollar FIX series.',
        'JSON or XML containing series identifiers and dated values. The oportuno operation requests the latest observation.',
        auth='API key', spec='https://www.banxico.org.mx/SieAPIRest/service/v2/api-docs')
    yield record('us-bea-data', 'US national and regional economic accounts', 'Bureau of Economic Analysis',
        'United States', 'economy',
        'Find national accounts tables and discover series for regional economic comparisons.',
        'https://apps.bea.gov/api/_pdf/bea_web_service_api_user_guide.pdf',
        'https://apps.bea.gov/api/data?UserID={your_key}&method=GETDATASETLIST&ResultFormat=JSON',
        'Provide the registered UserID and method name. GETDATASETLIST lists available collections. ResultFormat selects the encoding.',
        'JSON under BEAAPI.Results.Dataset with DatasetName and DatasetDescription for each collection.',
        auth='API key')


if __name__ == '__main__':
    rows = list(records())
    for field in ('id','docs','url','name','provider'):
        assert len({r[field] for r in rows}) == len(rows)
    assert all(all(isinstance(x,str) for x in r.values()) and r['docs'].startswith('https://')
               and r['inputs'] and r['outputs'] for r in rows)
    data = b''.join((json.dumps(r,ensure_ascii=False)+'\n').encode() for r in rows)
    Path(__file__).with_suffix('.jsonl.gz').write_bytes(gzip.compress(data,mtime=0))
    print(len(rows),'economic statistics services')
