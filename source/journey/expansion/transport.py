"""Public mapping and public transit API examples. Generate with python3 transport.py.

The examples returned JSON without credentials in December 2026. A bus ETA
may be null or a list empty outside operating hours. Never substitute zero.
"""
from pathlib import Path
import gzip
import json

def item(key, name, provider, nation, docs, url, purpose, inputs, outputs, spec='', license=''):
    return dict(id=key, name=name, provider=provider, country=nation, docs=docs, source=docs,
                url=url, description=purpose, inputs=inputs, outputs=outputs, method='GET',
                updated='', license=license, spec=spec, auth='No key',
                topic='transport' if nation=='Hong Kong' else 'geography')

def records():
    yield item('geo-boundaries','Administrative boundaries by country and level','geoBoundaries','Global',
        'https://www.geoboundaries.org/api',
        'https://www.geoboundaries.org/api/current/gbOpen/IND/ADM1/',
        'Find boundary files for a choropleth map or compare administrative units across countries. The example looks up Indian states.',
        'Set the release, collection, three-letter country code and administrative level in the path. Use a numbered release to pin the data.',
        'JSON boundary metadata, source and license fields, unit count and links to geometry files.',
        license='Check boundaryLicense and attribution for each boundary.')
    yield item('photon-komoot','Photon place and address search','komoot','Global',
        'https://github.com/komoot/photon/blob/master/docs/api-v1.md',
        'https://photon.komoot.io/api/?q=Berlin&limit=1',
        'Search OpenStreetMap place names or label a point by reverse geocoding. Keep traffic light on the public demo server.',
        'Pass a place name as q and optionally cap the response with limit. Longitude and latitude can bias the search.',
        'GeoJSON feature collection with longitude and latitude, place attributes and OpenStreetMap identifiers.')
    yield item('usgs-epqs','Terrain elevation at a point','U.S. Geological Survey','United States',
        'https://epqs.nationalmap.gov/v1/docs',
        'https://epqs.nationalmap.gov/v1/json?x=-105&y=40&units=Meters&wkid=4326',
        'Estimate terrain height at a map pin or compare two sites. Values are interpolated and can differ from a ground survey.',
        'For wkid=4326 use degrees of longitude for x and latitude for y. Set units=Meters for metric elevation.',
        'JSON location, elevation value, raster ID and resolution. The example returns the value as a string.')
    yield item('us-census-geocoder','Census street address geocoder','U.S. Census Bureau','United States',
        'https://geocoding.geo.census.gov/geocoder/Geocoding_Services_API.html',
        'https://geocoding.geo.census.gov/geocoder/locations/onelineaddress?address=4600+Silver+Hill+Rd%2C+Washington%2C+DC+20233&benchmark=Public_AR_Current&format=json',
        'Find coordinates for a US street address or use geographic lookup to associate addresses with census areas.',
        'Send a one-line address, a benchmark name or ID and format=json. The example uses the current public address ranges.',
        'JSON addressMatches array with parsed address fields, x and y coordinates and TIGER line information when matched.')
    yield item('no-kartverket-adresser','Norwegian address register search','Kartverket','Norway',
        'https://api.kartverket.no/adresser/v1/',
        'https://api.kartverket.no/adresser/v1/sok?sok=Storgata&treffPerSide=1',
        'Find official street addresses in Norway or associate an address with its municipality.',
        'Use sok for the search text and treffPerSide to limit the number of matches per page.',
        'JSON metadata with the match count and an adresser list with street numbers, municipalities and address codes.',
        spec='https://api.kartverket.no/adresser/v1/openapi.json')
    yield item('hk-mtr-next','Hong Kong MTR train arrivals','MTR Corporation Limited','Hong Kong',
        'https://data.gov.hk/en-data/dataset/mtr-data2-nexttrain-data',
        'https://rt.data.gov.hk/v1/transport/mtr/getSchedule.php?line=TCL&sta=HOK',
        'Build a station departure board or show platform and destination information for upcoming trains.',
        'Use the MTR line code as line and station code as sta. TCL and HOK select Hong Kong station on the Tung Chung Line.',
        'JSON keyed by line and station, with trains grouped by direction. Check the platform, destination, time and validity fields.')
    yield item('hk-kmb-eta','Kowloon Motor Bus and Long Win Bus arrivals','Transport Department','Hong Kong',
        'https://data.gov.hk/en-data/dataset/hk-td-tis_21-etakmb',
        'https://data.etabus.gov.hk/v1/transport/kmb/eta/18492910339410B1/1/1',
        'Look up a bus route or estimate when it will reach a stop in Hong Kong.',
        'Place the stop ID, route number and service type after /eta/ in that order. The example selects route 1 and service type 1.',
        'JSON with a generation timestamp, direction, destination labels and arrival estimates. An eta can be null.')
    yield item('hk-batch-stop-eta','Citybus and New Lantao Bus stop arrivals','DATA.GOV.HK','Hong Kong',
        'https://static.data.gov.hk/ogcio/datagovhk/opendata/eta/bus-route-list-and-eta-specific-stop-api-specifications.pdf',
        'https://rt.data.gov.hk/v1/transport/batch/stop-eta/CTB/001050?lang=en',
        'Compare approaching buses across routes at one stop or list routes for a Hong Kong bus operator.',
        'Use CTB for Citybus or NLB for New Lantao Bus, followed by the operator’s stop ID. Use lang=en for English.',
        'JSON StopETA response with a timestamp and an array of arrival records. The array can be empty.')

if __name__=='__main__':
    rows=list(records())
    for k in ('id','name','docs','url'):
        assert len({x[k] for x in rows}) == len(rows)
    assert all(isinstance(v,str) for r in rows for v in r.values())
    Path(__file__).with_suffix('.jsonl.gz').write_bytes(gzip.compress(
        b''.join((json.dumps(row,ensure_ascii=False)+'\n').encode() for row in rows),mtime=0))
    print(len(rows),'services')
