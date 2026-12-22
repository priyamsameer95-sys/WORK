"""Public documentation from multilateral institutions. Rebuild with python3 international.py.
The keyless URLs are small working examples. Keyed calls need provider credentials.
"""
from pathlib import Path
import json, gzip


def record(slug, name, by, topic, description, docs, url, inputs, outputs, auth='No key', source='', spec='', method='GET'):
    return dict(id='intl-'+slug, name=name, provider=by, country='Global', topic=topic,
                description=description, docs=docs, url=url, source=source or docs, spec=spec,
                inputs=inputs, outputs=outputs, auth=auth, license='', updated='', method=method)


def records():
    yield record('unicef', 'Child and maternal welfare indicators', 'UNICEF', 'health',
        'Compare maternal health indicators or chart changes in child welfare over time using the UNICEF SDMX data warehouse.',
        'https://data.unicef.org/sdmx-api-documentation/',
        'https://sdmx.data.unicef.org/ws/public/sdmxapi/rest/data/UNICEF,GLOBAL_DATAFLOW,1.0/ALB+DZA.MNCH_INSTDEL.?format=sdmx-json',
        'Use agency, dataflow and version followed by a dimension key. ALB+DZA selects Albania and Algeria. MNCH_INSTDEL selects institutional deliveries.',
        'SDMX JSON with observations, dimension definitions and metadata. Decode numeric observation keys against the ordered dimensions.')
    yield record('wds', 'World Bank documents and reports', 'World Bank', 'books',
        'Find development project reports by keyword and build a country bibliography with publication dates.',
        'https://documents.worldbank.org/en/publication/documents-reports/api',
        'https://search.worldbank.org/api/v3/wds?format=json&qterm=wind%20turbine&fl=docdt,count&rows=1',
        'Set qterm to a search phrase, fl to requested fields, rows to page size and format to json or xml.',
        'Match count and document records. The field count means country and docdt means document date.')
    yield record('iati', 'Development aid activities and budgets', 'International Aid Transparency Initiative', 'finance',
        'Find projects in a specific sector or compare reported aid budgets across recipient countries.',
        'https://iatistandard.org/en/iati-tools-and-resources/iati-datastore/how-to-use-the-datastore-api/',
        'https://api.iatistandard.org/datastore/activity/select?q=recipient_country_code%3AKE&rows=1&wt=json',
        'Choose activity, budget or transaction. Use q for a Solr query, rows for page size, fl for fields and wt for the response format.',
        'JSON search results with matching aid records and selected fields such as activity identifiers and recipient countries.',
        'Free API key in Ocp-Apim-Subscription-Key header', source='https://developer.iatistandard.org/')
    yield record('wto', 'International trade and tariff time series', 'World Trade Organization', 'economy',
        'Compare merchandise exports over time or explore tariffs and trade in services.',
        'https://apiportal.wto.org/',
        'https://api.wto.org/timeseries/v1/data?i=ITS_MTV_AX&r=000&p=2014-2021',
        'Set i to an indicator code, r to the reporting economy and p to a year or year range. Use the WTO query builder for other dimensions.',
        'Trade indicator observations for the requested economies and periods. Frequency depends on the selected indicator.',
        'Free API key required', source='https://stats.wto.org/assets/UserGuide/UserGuide_en.pdf#page=20')
    yield record('faostat', 'FAOSTAT food and agriculture statistics', 'Food and Agriculture Organization of the United Nations', 'farming',
        'Compare crop production by area or trace changes in food supply across years.',
        'https://www.fao.org/faostat/en/docs/redoc-static.html',
        'https://faostatservices.fao.org/api/v1/{lang}/data/{domain_code}',
        'Replace lang and domain_code in the path. Filter with area, year, item and element using the code lists for that domain.',
        'Agricultural statistics for the selected dimensions. Set output_type to objects or csv.',
        'Bearer token required')


if __name__ == '__main__':
    rows=list(records())
    for key in ('id','name','docs','url'):
        assert len({r[key] for r in rows}) == len(rows)
    assert all(all(isinstance(v,str) for v in r.values()) and r['inputs'] and r['outputs']
               and r['docs'].startswith('https://') for r in rows)
    data=b''.join((json.dumps(r, ensure_ascii=False)+'\n').encode() for r in rows)
    Path(__file__).with_suffix('.jsonl.gz').write_bytes(gzip.compress(data,mtime=0))
    print(len(rows),'international services')
