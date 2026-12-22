"""Six separate public environment services, with one provider example per API.
Run python3 environment.py after reviewing the linked provider documentation.
Templates require the user's own credentials. Dates in examples are query dates.
"""
from pathlib import Path
import gzip
import json


def records():
    def api(slug, name, provider, country, topic, summary, docs, url, auth, inputs, outputs):
        return dict(id='env-'+slug, name=name, provider=provider, country=country,
                    topic=topic, description=summary, docs=docs, url=url, auth=auth,
                    inputs=inputs, outputs=outputs, spec='', updated='', license='',
                    source=docs, method='GET')

    yield api('bright-sky','Bright Sky weather observations in Germany',
        'Bright Sky','Germany','weather',
        'Check hourly weather for a location using German Weather Service data.',
        'https://brightsky.dev/',
        'https://api.brightsky.dev/weather?lat=52&lon=7.6&date=2020-04-21',
        'No key','Latitude (lat), longitude (lon) and calendar date (YYYY-MM-DD).',
        'JSON weather records with timestamp, temperature, precipitation and source identifier.')
    yield api('frost','Frost historical weather and climate observations',
        'Norwegian Meteorological Institute','Norway','weather',
        'Compare station measurements over time, including air temperatures in Norway.',
        'https://frost.met.no/howto.html',
        'https://frost.met.no/observations/v0.jsonld?sources=sn18700&referencetime=2010-01-01T12&elements=air_temperature',
        'HTTP Basic with registered client ID as username and empty password',
        'Specify sources (station identifiers), referencetime (timestamp or period) and elements (measurement names).',
        'JSON-LD observations including source, time, measured values and units.')
    yield api('quick-stats','Quick Stats agricultural survey and census estimates',
        'USDA National Agricultural Statistics Service','United States','farming',
        'Look up agricultural estimates by crop, year and geography. Compare reported corn production across states.',
        'https://quickstats.nass.usda.gov/api',
        'https://quickstats.nass.usda.gov/api/api_GET/?key={YOUR_KEY}&commodity_desc=CORN&year__GE=2010&state_alpha=VA',
        'API key','Use key, commodity_desc, year__GE (earliest year) and state_alpha (state code). Check get_counts before a large request.',
        'Agricultural estimates with commodity, location, year, units and reported values. JSON by default, with CSV and XML options.')
    yield api('climate-data-online','Climate Data Online',
        'NOAA National Centers for Environmental Information','Global','climate',
        'Find climate archives, check their date ranges and select stations for weather history queries.',
        'https://www.ncei.noaa.gov/cdo-web/webservices/v2',
        'https://www.ncei.noaa.gov/cdo-web/api/v2/datasets',
        'API token in the token request header',
        'The dataset list takes optional filters including locationid and stationid. Paginate with limit and offset.',
        'JSON with result metadata and dataset records including identifiers, names and coverage dates.')
    yield api('aqs','Air Quality System monitoring data',
        'US Environmental Protection Agency','United States','air',
        'Study pollutant concentrations measured by US monitoring stations. The example selects fine particles in Wake County, North Carolina.',
        'https://aqs.epa.gov/aqsweb/documents/data_api.html',
        'https://aqs.epa.gov/data/api/sampleData/byCounty?email={YOUR_EMAIL}&key={YOUR_KEY}&param=88101&bdate=20160101&edate=20160228&state=37&county=183',
        'Registered email and API key',
        'Set email and key. Supply pollutant code (param), dates (bdate and edate in YYYYMMDD), state and county codes.',
        'JSON header and monitoring records with site identifiers, measurement times, concentrations and units.')
    yield api('cimis','CIMIS irrigation weather and evapotranspiration',
        'California Department of Water Resources','United States','farming',
        'Compare weather and water demand indicators across California irrigation stations.',
        'https://et.water.ca.gov/Rest/Index',
        'https://et.water.ca.gov/api/data?appKey={YOUR_KEY}&targets=2,8,127&startDate=2010-01-01&endDate=2010-01-05',
        'API key','Set appKey, targets (station numbers in this example), startDate and endDate. Select variables with dataItems.',
        'JSON or XML reports for the requested targets and dates, including units and measurements such as reference evapotranspiration.')


if __name__ == '__main__':
    rows=list(records())
    for key in ('id','docs','url','name'):
        assert len({r[key] for r in rows})==len(rows)
    assert all(all(isinstance(val,str) for val in r.values()) for r in rows)
    target=Path(__file__).with_suffix('.jsonl.gz')
    target.write_bytes(gzip.compress(b''.join((json.dumps(row,ensure_ascii=False)+'\n').encode() for row in rows),mtime=0))
    print(len(rows), 'documented public environment APIs')
