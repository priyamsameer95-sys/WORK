"""Community municipal data APIs in India, from the provider's documentation.

One entry per service. Keep city feeds, aliases and operations together.
Run python3 states.py to refresh this local summary after editorial review.
"""
from pathlib import Path
import gzip
import json

HOST = 'https://api.reclaim.city/'
def records():
    for anchor, title, topic, why, path, inputs, outputs, schema in [
        ('geo','Local authorities and wards in Tamil Nadu','geography',
         'Find the municipal body and police jurisdiction for a point. Chennai also has nearby road names.',
         'geo/api/lookup?lat=13.0604&lng=80.2496',
         'Required decimal lat (8 to 13.7) and lng (76.1 to 80.5).',
         'Coverage flag, local authority, police jurisdiction and nearby road when known. Check in_coverage before displaying a match.','geo'),
        ('transit-api','City bus schedules and journey planning in India','transport',
         'Plan trips in Bengaluru, Chennai, Mumbai and other cities. Live arrivals depend on the network.',
         'transit/v1/systems?query=Chennai','Optional query to filter the systems list. Use the system ID for stop and route searches.',
         'Transit systems and availability of route planning, alerts and real-time information.','transit/v1'),
        ('traffic','City traffic and road closures in India','transport',
         'Find traffic advisories and congestion near a point in cities such as Hyderabad, Bengaluru and Pune.',
         'traffic/v1/near?lat=12.9172&lon=77.6229&radius=400',
         'Required lat and lon. Optional city and radius in metres (10 to 5000, default 500).',
         'Local alerts, congestion hotspots, bus speeds and freshness details where available.','traffic/v1'),
        ('tenders','Tamil Nadu government tenders','government',
         'Look up public procurement notices and track awards, including Chennai Metro Rail tenders.',
         'tenders/v1/tenders?limit=1',
         'Optional limit for page size, q for text or tender reference, org for department and status for procurement stage.',
         'Matching tenders with their identifiers, departments and dates.','tenders/v1'),
        ('cpi','Retail food prices across India','food',
         'Compare staple prices at collection centres using Department of Consumer Affairs observations.',
         'https://cpi.reclaimchennai.city/api/meta',
         'No parameters for metadata. Use a centre ID from the response to request /api/centre/{centre_id}/history.',
         'Available food commodities, price collection centres and date range.',''),
        ('hrce','Temple collections in Tamil Nadu','culture',
         'Track changes in point-of-sale collections at temples administered by the Hindu Religious and Charitable Endowments Department.',
         'https://hrce.reclaimchennai.city/api/trend',
         'No parameters for the trend. For one temple, use its ID in /api/temple/{templeid}.',
         'Aggregate transaction totals for each recorded snapshot.',''),
        ('aqi','Chennai air quality and weather','air',
         'Compare PM2.5 observations across neighbourhood monitoring stations or chart changes over time.',
         'https://pol.reclaimchennai.city/api/history?uid=all&metric=pm25&hours=24',
         'uid for a station or all, metric such as pm25 or noise, and hours from 1 to 2160.',
         'Historical station readings for the selected measurement and time window.',''),
        ('survey','Community price observations in India','economy',
         'Explore crowdsourced prices of everyday items separately from official retail-price observations.',
         'https://cpi.reclaimchennai.city/analiz/api/explore/cards?limit=5',
         'Optional q, comma-separated source list up to 40 items, limit from 1 to 200 and offset.',
         'Paginated price series cards matching the selected sources and search text.',''),
    ]:
        docs=HOST+'docs/#'+anchor
        yield dict(id='in-reclaim-'+anchor, name=title, provider='Reclaim City Foundation',
                   url=path if path.startswith('https://') else HOST+path,
                   docs=docs, source=docs, spec=HOST+schema+'/openapi.json' if schema else '',
                   description=why, country='India', topic=topic, auth='No key', license='',
                   updated='', method='GET', inputs=inputs, outputs='JSON. '+outputs)

if __name__=='__main__':
    rows=list(records())
    for key in ('id','name','url','docs'):
        assert len({r[key] for r in rows})==len(rows)
    data=''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows)
    Path(__file__).with_suffix('.jsonl.gz').write_bytes(gzip.compress(data.encode(),mtime=0))
    print(len(rows),'community API records')
