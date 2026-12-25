"""Maintained public reads for entries whose original source only links to docs.

IDs below are the stable community IDs, never row numbers. Match both ID and
provider name so a changed import fails closed. Listing URLs only supply
attribution, never a request target. Query and path fields are opt-in.
"""
from copy import deepcopy

# These imported "No key" labels conflict with current access requirements
# or point to a service outside the text/structured-data tester's remit.
# Treat as provider-only even when browser-only entry is available elsewhere.
community_exceptions = {
    'community-24':'The original Dog Facts URL redirects to another service. See the maintainer’s migration notice.',
    'community-41':'The Shibe.Online image lookup returned HTTP 404. No replacement has been verified.',
    'community-54':'Jikan retired its public API. The project can be self-hosted.',
    'community-1181':'The AmiiboAPI project is archived. Its example character lookup returned HTTP 404.',
    'community-2637':'The Wheelwise vehicle search returned HTTP 404. No replacement has been verified.',
    'community-381':'The price request returned HTTP 401. Check current access with CryptoCompare.',
    'community-1405':'The Pinball Map example returned HTTP 401. Check provider authentication.',
    'community-454':'The AllRatesToday example returned HTTP 401. Check provider authentication.',
    'community-43': 'xeno-canto v3 requires a member API key.',
    'community-1199': 'Comic Vine requires a personal API key.',
    'community-1414': 'REST Countries requires a key on every endpoint. See https://restcountries.com/docs',
    'community-1453': 'Census data queries require a key. See https://www.census.gov/data/developers/guidance/api-user-guide.Query_Limits.html',
    'community-1865': 'College Scorecard data requires an api.data.gov key.',
    'community-2113': 'Solar System OpenData requires a bearer token. See https://api.le-systeme-solaire.net/en/',
    'community-2122': 'Unpaywall requires a personal email in the URL. See https://unpaywall.org/api/v2',
    'community-2599': 'Git.io no longer creates short links.',
    'community-2738': 'Pirate Weather requires a subscription key. See https://docs.pirateweather.net/en/dev/API/',
}
for n in (2440,):
    community_exceptions['community-' + str(n)] = 'Image output requires a visual preview.'

_EXAMPLES = {}


def community_route(r):
    if (r.get('service_id') in community_exceptions or r.get('family') != 'community'
            or r.get('access') != 'No key' or r.get('method') not in (None, '', 'GET')
            or r.get('review') != 'Reference only'):
        return None
    example = _EXAMPLES.get((r.get('service_id'), r.get('service')))
    if not example:
        return None
    plan = deepcopy(example)
    if not plan['evidence']:
        plan['evidence'] = r['docs_url']
    return plan


def example(n, name, target, *fields, evidence=None, fmt='json'):
    key = ('community-' + str(n), name)
    if key in _EXAMPLES:
        raise ValueError('Duplicate example for ' + name)
    headers = {'User-Agent': 'CommonIndices/2.0 (public API directory, interactive preview)'}
    if fmt == 'json':
        headers['Accept'] = 'application/json'
    _EXAMPLES[key] = dict(url='https://' + target, format=fmt,
                          fields=list(fields), headers=headers, evidence=evidence)


def field(key, label, kind='text', **kwargs):
    return dict(key=key, label=label, type=kind, **kwargs)


def choice(key, label, options, **kwargs):
    return field(key, label, 'enum', values=options.split(), **kwargs)


def integer(key, label, lo, hi, **kwargs):
    return field(key, label, 'integer', min=lo, max=hi, **kwargs)


def path_id(i, name='Item ID', maximum=99999999):
    return integer('id', name, 1, maximum, path=i)


def slug(i, key, label):
    return field(key, label, 'slug', path=i)


def coords(lat='lat', lon='lon'):
    return (field(lat, 'Latitude', 'number', min=-90, max=90),
            field(lon, 'Longitude', 'number', min=-180, max=180))


def limit(key='limit', hi=10):
    return integer(key, 'Results', 1, hi)


query = field('q', 'Search')
page = integer('page', 'Page', 1, 100)
date = field('date', 'Date', 'date')

# Environment, water, and weather
example(8, 'USGS Earthquakes',
        'earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson',
        choice('feed', 'Magnitude and period', '2.5_day.geojson 4.5_day.geojson significant_week.geojson 4.5_week.geojson', path=4))
example(11, 'NASA EONET', 'eonet.gsfc.nasa.gov/api/v3/events?status=open&limit=5',
        choice('status', 'Event status', 'open closed all'), limit())
example(12, 'GBIF Occurrences', 'api.gbif.org/v1/occurrence/search?country=IN&limit=3',
        field('country', 'Country code', 'iso'), limit())
example(963, 'Danish data service Energi',
        'api.energidataservice.dk/dataset/CO2Emis?start=2022-01-01T00:00&end=2022-01-01T01:00&limit=4',
        limit())
example(977, 'PVGIS',
        're.jrc.ec.europa.eu/api/v5_3/PVcalc?lat=45&lon=8&peakpower=1&loss=14&outputformat=json',
        *coords(), field('peakpower', 'Peak power (kW)', 'number', min=0.01, max=1000),
        field('loss', 'System loss (%)', 'number', min=0, max=99))
example(988, 'UK Carbon Intensity', 'api.carbonintensity.org.uk/intensity/date/2024-08-01',
        field('date', 'Date', 'date', path=2))
example(1397, 'Open Topo Data', 'api.opentopodata.org/v1/srtm90m?locations=27.17,78.04',
        choice('locations', 'Latitude, longitude', '27.17,78.04 51.50,-0.12 -33.86,151.21 35.68,139.69'))
example(2080, 'iNaturalist', 'api.inaturalist.org/v1/taxa?q=oak&per_page=5', query, limit('per_page'))
example(2117, 'Sunrise and Sunset', 'api.sunrise-sunset.org/json?lat=28.6&lng=77.2&date=2025-06-01',
        *coords(lon='lng'), date)
example(2123, 'USGS Earthquake Hazards Program',
        'earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&minmagnitude=4&limit=5',
        field('minmagnitude', 'Minimum magnitude', 'number', min=0, max=10), limit())
example(2124, 'USGS Water Services',
        'api.waterdata.usgs.gov/ogcapi/v0/collections/monitoring-locations/items?f=json&limit=5',
        limit(), evidence='https://api.waterdata.usgs.gov/docs/ogcapi/')
example(2707, '7Timer!', 'www.7timer.info/bin/api.pl?lon=77.2&lat=28.6&product=civil&output=json',
        *coords(), choice('product', 'Forecast', 'civil civillight astro meteo'),
        evidence='https://www.7timer.info/doc.php')
example(2712, 'AviationWeather', 'aviationweather.gov/api/data/metar?ids=KJFK&format=json',
        field('ids', 'Airport code (ICAO)', 'slug'), evidence='https://aviationweather.gov/data/api/')
example(2720, 'Hong Kong Observatory',
        'data.weather.gov.hk/weatherAPI/opendata/weather.php?dataType=flw&lang=en',
        choice('dataType', 'Weather report', 'flw fnd rhrread warnsum'),
        choice('lang', 'Language code', 'en tc sc'))
example(2721, 'IPMA', 'api.ipma.pt/open-data/forecast/warnings/warnings_www.json')
example(2729, 'NASA POWER',
        'power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M,PRECTOTCORR&community=AG&longitude=77.21&latitude=28.61&start=20240601&end=20240603&format=JSON',
        *coords('latitude', 'longitude'),
        choice('parameters', 'Variables', 'T2M,PRECTOTCORR T2M PRECTOTCORR RH2M'),
        field('start', 'Start (YYYYMMDD)', 'compact'), field('end', 'End (YYYYMMDD)', 'compact'))
example(2731, 'NOAA CO-OPS',
        'api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=water_level&date=latest&station=9414290&datum=MLLW&time_zone=gmt&units=metric&format=json',
        field('station', 'Station ID', 'slug'), choice('units', 'Units', 'metric english'),
        choice('time_zone', 'Time zone', 'gmt lst lst_ldt'))
example(2734, 'Open-Meteo Ensemble',
        'ensemble-api.open-meteo.com/v1/ensemble?latitude=28.6&longitude=77.2&hourly=temperature_2m&models=icon_seamless&forecast_days=1',
        *coords('latitude', 'longitude'),
        choice('hourly', 'Hourly variable', 'temperature_2m precipitation relative_humidity_2m wind_speed_10m'),
        integer('forecast_days', 'Forecast days', 1, 3))
example(2741, 'RainViewer', 'api.rainviewer.com/public/weather-maps.json')
example(2746, 'US Weather', 'api.weather.gov/gridpoints/TOP/32,81/forecast',
        choice('units', 'Units', 'us si', optional=True))
example(2754, 'wttr.in', 'wttr.in/Delhi?format=j1', slug(0, 'place', 'City (one word)'))

# Postal areas, administrative boundaries, and public transit
example(10, 'Postcodes.io', 'api.postcodes.io/postcodes/BR87RE', slug(1, 'postcode', 'UK postcode without spaces'))
for n, name in [(1317, 'adresse.data.gouv.fr'), (1877, 'French Address Search')]:
    example(n, name, 'data.geopf.fr/geocodage/search?q=Paris&limit=5',
            field('q', 'Place in France'), limit(), evidence='https://geoservices.ign.fr/services-geoplateforme-geocodage')
example(1335, 'GeoApi', 'geo.api.gouv.fr/communes?codePostal=75001&fields=nom,code,population',
        field('codePostal', 'French postal code', 'slug'))
example(1358, 'IBGE', 'servicodados.ibge.gov.br/api/v1/localidades/estados',
        choice('orderBy', 'Sort by', 'nome id', optional=True))
example(1430, 'ViaCep', 'viacep.com.br/ws/01001000/json/', slug(1, 'cep', 'Brazilian postal code'))
example(1436, 'Zippopotam.us', 'api.zippopotam.us/us/90210',
        field('country', 'Country code', 'iso', path=0), slug(1, 'postal', 'Postal code'),
        evidence='https://www.zippopotam.us/')
example(1495, 'India GI Tags', 'india-gi-tags-api.vercel.app/v1/gi?state=Maharashtra&goods=Handicraft&limit=5',
        field('state', 'State'), field('goods', 'Goods category'), limit())
example(1497, 'Indian Mandi Prices', 'mandi-api.vercel.app/v1/prices?state=Maharashtra&commodity=Onion',
        field('state', 'State'), field('commodity', 'Commodity'), field('date', 'Price date', 'date', optional=True))
example(1498, 'Indian MSP Benchmarks', 'msp-benchmarks-api.vercel.app/v1/msp/crops/wheat',
        slug(3, 'crop', 'Crop slug'))
example(1496, 'India LGD Index', 'india-lgd-index-api.vercel.app/v1/districts?state=18',
        integer('state', 'State LGD code', 1, 99))
example(2336, 'City Bikes', 'api.citybik.es/v2/networks?fields=id,name,location',
        choice('fields', 'Fields', 'id,name,location id,name id,location'))
example(2473, 'PostalPinCode', 'api.postalpincode.in/pincode/110001',
        integer('pincode', 'Indian PIN code', 100000, 999999, path=1), evidence='https://www.postalpincode.in/Api-Details')
example(2474, 'Postmon', 'api.postmon.com.br/v1/cep/01001000', slug(2, 'cep', 'Brazilian postal code'),
        evidence='https://postmon.com.br/')
example(2517, 'India EV Charging Stations',
        'ev-charging-stations-api.vercel.app/v1/stations/near?lat=12.9716&lng=77.5946&vehicle=car&current=dc&min_power_kw=50&limit=1',
        *coords(lon='lng'), choice('current', 'Current', 'dc ac'),
        integer('min_power_kw', 'Minimum power (kW)', 1, 500), limit())
example(2531, 'REFUGE Restrooms', 'www.refugerestrooms.org/api/v1/restrooms.json?per_page=5&page=1',
        limit('per_page'), page)
example(2550, 'Transport for Berlin, Germany', 'v6.vbb.transport.rest/locations?query=Berlin&results=4',
        field('query', 'Station'), limit('results'))
example(2572, 'Transport for Switzerland', 'transport.opendata.ch/v1/locations?query=Zurich',
        field('query', 'Station'))
example(2580, 'transport.rest', 'v6.db.transport.rest/locations?query=Bonn&results=4',
        field('query', 'Station'), limit('results'))
example(2587, 'Velib metropolis, Paris, France',
        'velib-metropole-opendata.smovengo.cloud/opendata/Velib_Metropole/gbfs.json')
example(2621, 'FuelEconomy', 'www.fueleconomy.gov/ws/rest/vehicle/menu/make?year=2024',
        integer('year', 'Model year', 1984, 2030))
example(2627, 'NHTSA', 'vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/toyota?format=json',
        slug(3, 'make', 'Vehicle make'))

# Open data catalogues. These search public dataset titles and metadata only.
# Keep the provider base paths in code: the respective HTML sites often differ.
for n, name, base, keyword in [
    (1455, 'City, Gdańsk', 'ckan.multimediagdansk.pl', 'transport'),
    (1462, 'City, Toronto Open Data', 'ckan0.cf.opendata.inter.prod-toronto.ca', 'water'),
    (1502, 'Istanbul (İBB) Open Data', 'data.ibb.gov.tr', 'su'),
    (1512, 'Open Government, Argentina', 'datos.gob.ar', 'agua'),
    (1513, 'Open Government, Australia', 'data.gov.au/data', 'water'),
    (1516, 'Open Government, Canada', 'open.canada.ca/data', 'water'),
    (1522, 'Open Government, Finland', 'www.avoindata.fi/data', 'vesi'),
    (1528, 'Open Government, Ireland', 'data.gov.ie', 'water'),
    (1542, 'Open Government, Queensland Government', 'www.data.qld.gov.au', 'water'),
    (1543, 'Open Government, Romania', 'data.gov.ro', 'apa'),
    (1548, 'Open Government, South Australian Government', 'data.sa.gov.au/data', 'water'),
    (1551, 'Open Government, Switzerland', 'opendata.swiss', 'wasser'),
    (1554, 'Open Government, UK', 'data.gov.uk', 'water'),
    (1557, 'Open Government, West Australia', 'catalogue.data.wa.gov.au', 'water'),
    (1631, 'Open Data NHS Scotland', 'www.opendata.nhs.scot', 'hospital'),
    (1908, 'openAFRICA', 'open.africa', 'water'),
]:
    action = '/api/action' if n == 1554 else '/api/3/action'
    example(n, name, f'{base}{action}/package_search?q={keyword}&rows=3',
            field('q', 'Dataset keyword', 'slug'), limit('rows', 5),
            evidence='https://docs.ckan.org/en/latest/api/index.html#ckan.logic.action.get.package_search')
for n, name, domain in [
    (1460, 'City, New York Open Data', 'data.cityofnewyork.us'),
    (1464, 'Colorado Information Marketplace', 'data.colorado.gov'),
    (1511, 'Open Government, ACT', 'www.data.act.gov.au'),
]:
    example(n, name, f'api.us.socrata.com/api/catalog/v1?domains={domain}&q=water&limit=5',
            query, limit(), evidence='https://dev.socrata.com/docs/other/discovery.html')
example(1541, 'Open Government, Portugal', 'dados.gov.pt/api/1/datasets/?q=agua&page_size=5',
        query, limit('page_size'))
example(1549, 'Open Government, Spain', 'datos.gob.es/apidata/catalog/dataset.json?_pageSize=3',
        limit('_pageSize', 5))

# Public records, dates, and economic series
example(277, 'Hebrew Calendar', 'www.hebcal.com/converter?cfg=json&date=2024-04-15&g2h=1', date,
        evidence='https://www.hebcal.com/home/219/hebrew-date-converter-rest-api')
example(287, 'Nager.Date', 'date.nager.at/api/v3/PublicHolidays/2026/GB',
        integer('year', 'Year', 1900, 2100, path=3), field('country', 'Country code', 'iso', path=4))
example(297, 'UK Bank Holidays', 'www.gov.uk/bank-holidays.json')
example(458, 'Central Bank of Uzbekistan', 'cbu.uz/en/arkhiv-kursov-valyut/json/USD/',
        field('currency', 'Currency code', 'iso', path=3))
example(460, 'Currency-api', 'cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/usd.json',
        choice('currency', 'Currency file', 'usd.json inr.json eur.json cad.json jpy.json gbp.json', path=5))
example(464, 'Czech National Bank',
        'www.cnb.cz/cs/financni_trhy/devizovy_trh/kurzy_devizoveho_trhu/denni_kurz.xml', fmt='xml')
example(467, 'Economia.Awesome', 'economia.awesomeapi.com.br/json/last/USD-BRL',
        choice('pair', 'Currency pair', 'USD-BRL EUR-BRL GBP-BRL JPY-BRL', path=2))
example(470, 'Frankfurter', 'api.frankfurter.dev/v1/latest?base=USD&symbols=INR',
        field('base', 'From currency', 'iso'), field('symbols', 'To currency', 'iso'),
        evidence='https://frankfurter.dev/v1/')
example(475, 'National Bank of Poland', 'api.nbp.pl/api/exchangerates/rates/a/usd/?format=json',
        field('currency', 'Currency code', 'iso', path=4), evidence='https://api.nbp.pl/en.html')
example(1063, 'Indian Mutual Fund', 'api.mfapi.in/mf/search?q=liquid', field('q', 'Fund name'))
example(1096, 'Razorpay IFSC', 'ifsc.razorpay.com/YESB0DNB002', slug(0, 'ifsc', 'Bank branch IFSC'))
example(1445, 'Boletín Oficial del Estado (BOE)', 'www.boe.es/datosabiertos/api/boe/sumario/20250102',
        field('date', 'Issue date (YYYYMMDD)', 'compact', path=4))
example(1446, 'Brazil', 'brasilapi.com.br/api/feriados/v1/2026', integer('year', 'Year', 1900, 2099, path=3))
example(1449, 'Brazilian Chamber of Deputies Open Data', 'dadosabertos.camara.leg.br/api/v2/partidos?itens=5',
        limit('itens'))
example(1450, 'Bureau of Labor Statistics', 'api.bls.gov/publicAPI/v1/timeseries/data/CUUR0000SA0',
        slug(4, 'series', 'Series ID'))
example(1469, 'Data USA',
        'api.datausa.io/tesseract/data.jsonrecords?cube=acs_yg_total_population_5&drilldowns=State,Year&measures=Population&include=Year:2023&limit=5,0',
        choice('include', 'Population year', 'Year:2020 Year:2021 Year:2022 Year:2023'),
        choice('limit', 'Rows, offset', '5,0 10,0 25,0 50,0'))
example(1487, 'Federal Register', 'www.federalregister.gov/api/v1/documents.json?per_page=5&page=1',
        limit('per_page'), page)
example(1583, 'USAspending.gov', 'api.usaspending.gov/api/v2/references/toptier_agencies/')
example(1605, 'COVID-ID', 'data.covid19.go.id/public/api/prov.json')
example(1866, 'ConsumerSun Recalls', 'consumersun.com/data/recalls.json')
# Closed archive. The former "current" route returns 404.
example(1594, 'Covid Tracking Project', 'api.covidtracking.com/v2/us/daily/2021-01-02.json',
        evidence='https://covidtracking.com/data/api/version-2/')

# Books, language and art
example(3, 'Open Library', 'openlibrary.org/search.json?title=water&limit=5&fields=key,title,author_name,first_publish_year',
        field('title', 'Book title'), limit(), evidence='https://openlibrary.org/dev/docs/api/search')
example(17, 'The Met Collection', 'collectionapi.metmuseum.org/public/collection/v1/objects/436535',
        path_id(4, 'Object ID'))
example(63, 'Studio Ghibli', 'ghibliapi.vercel.app/films?limit=3', limit())
example(87, 'Art Institute of Chicago', 'api.artic.edu/api/v1/artworks/search?q=water&limit=5', query, limit())
example(96, 'EmojiHub', 'emojihub.yurace.pro/api/random')
example(104, 'Iconify', 'api.iconify.design/search?query=weather&limit=32',
        field('query', 'Icon name'), integer('limit', 'Results', 32, 64))
example(119, 'The Color API', 'www.thecolorapi.com/id?hex=006B59', field('hex', 'Hex color without #', 'slug'))
example(164, 'Bible-api', 'bible-api.com/john%203:16?translation=web',
        choice('translation', 'Translation', 'web kjv bbe asv'))
example(174, 'Gutendex', 'gutendex.com/books/?search=water', field('search', 'Title or author'))
example(179, 'PoetryDB', 'poetrydb.org/linecount/10/title,author', integer('lines', 'Lines', 1, 200, path=1))
example(181, 'Quran Cloud', 'api.alquran.cloud/v1/surah/1', path_id(2, 'Surah', 114))
example(183, 'QuranEnc', 'quranenc.com/api/v1/translation/sura/english_saheeh/1', path_id(5, 'Surah', 114))
example(194, 'Wizard World', 'wizard-world-api.herokuapp.com/Houses')
example(195, 'Wolne Lektury', 'wolnelektury.pl/api/books/lalka/', slug(2, 'book', 'Book slug'))
example(783, 'Free Dictionary', 'api.dictionaryapi.dev/api/v2/entries/en/water', slug(4, 'word', 'English word'))
example(1784, 'iTunes Search', 'itunes.apple.com/search?term=jazz&media=music&limit=5',
        field('term', 'Search'), choice('media', 'Media', 'music movie podcast audiobook ebook'), limit(), fmt='text')
example(1848, 'Archive.org', 'archive.org/metadata/opensource/metadata', slug(1, 'item', 'Item ID'))
for n, name, domain in [(795, 'Wiktionary', 'en.wiktionary.org'), (1955, 'Wikipedia', 'en.wikipedia.org')]:
    example(n, name, domain + '/w/api.php?action=query&prop=info&inprop=url&titles=Water&format=json',
            field('titles', 'Page title'), evidence='https://www.mediawiki.org/wiki/API:Info')
example(1959, 'Datamuse', 'api.datamuse.com/words?ml=water&max=5',
        field('ml', 'Similar in meaning to'), limit('max'))
example(2036, 'Lorem Picsum', 'picsum.photos/v2/list?page=1&limit=5', page, limit())

# Academic publications and public science feeds
example(13, 'Crossref', 'api.crossref.org/works?query=water&rows=5', field('query', 'Topic'), limit('rows'))
example(1836, 'Spaceflight News', 'api.spaceflightnewsapi.net/v4/articles/?limit=4&search=moon',
        field('search', 'Topic'), limit())
example(1903, 'Nobel Prize', 'api.nobelprize.org/2.1/nobelPrizes?nobelPrizeYear=2022&limit=5',
        integer('nobelPrizeYear', 'Award year', 1901, 2100), limit())
example(2067, 'arXiv', 'export.arxiv.org/api/query?search_query=all:astronomy&max_results=3',
        choice('search_query', 'Topic', 'all:astronomy all:water all:energy all:education'), limit('max_results'), fmt='xml')
example(2076, 'DataCite', 'api.datacite.org/dois?query=astronomy&page%5Bsize%5D=1',
        field('query', 'Topic', 'slug'), limit('page[size]', 5))
example(2078, 'Europe PMC', 'www.ebi.ac.uk/europepmc/webservices/rest/search?query=water&format=json&pageSize=5',
        field('query', 'Keyword', 'slug'), limit('pageSize'))
example(2081, 'inspirehep.net', 'inspirehep.net/api/literature?q=astronomy&size=3',
        field('q', 'Keyword', 'slug'), limit('size', 5))
example(2082, 'isEven (humor)', 'api.isevenapi.xyz/api/iseven/42/', integer('n', 'Number', 0, 999999, path=2))
example(2083, 'ISRO', 'isro.vercel.app/api/spacecrafts',
        choice('collection', 'Collection', 'spacecrafts launchers customer_satellites centres', path=1))
example(2104, 'OpenAlex', 'api.openalex.org/works?search=water&per_page=3&select=id,title,publication_year',
        field('search', 'Topic', 'slug'), limit('per_page'), evidence='https://help.openalex.org/api/authentication/')
example(2086, 'Launch Library 2', 'll.thespacedevs.com/2.3.0/launches/upcoming/?limit=3', limit())
example(2111, 'Semantic Scholar', 'api.semanticscholar.org/graph/v1/paper/search?query=astronomy&limit=3',
        field('query', 'Topic'), limit())
example(2114, 'SpaceX', 'api.spacexdata.com/v4/launches/latest')
example(2120, 'TLE', 'tle.ivanstanojevic.me/api/tle/25544', path_id(2, 'Satellite catalog number', 999999))

# Developer discovery and synthetic demo data
example(523, 'APIs.guru', 'api.apis.guru/v2/providers.json')
example(535, 'Bored', 'bored-api.appbrewery.com/random')
example(540, 'CDNJS', 'api.cdnjs.com/libraries?search=react&limit=3', field('search', 'Library'), limit())
example(552, 'Common Crawl', 'index.commoncrawl.org/collinfo.json')
example(565, 'DigitalOcean Status', 'status.digitalocean.com/api/v2/status.json')
example(573, 'DuckDuckGo', 'api.duckduckgo.com/?q=astronomy&format=json&no_html=1&no_redirect=1', query)
example(574, 'EndOfLife.date', 'endoflife.date/api/python.json',
        choice('product', 'Product file', 'python.json nodejs.json ubuntu.json php.json', path=1))
example(604, 'Homebrew Formulae', 'formulae.brew.sh/api/formula/wget.json',
        choice('formula', 'Formula file', 'wget.json curl.json git.json jq.json', path=2))
example(611, 'Httpbin', 'httpbin.org/json')
example(612, 'Hipsum', 'hipsum.co/api/?type=hipster-centric&paras=2',
        choice('type', 'Style', 'hipster-centric hipster-latin'), integer('paras', 'Paragraphs', 1, 5))
example(630, 'jsDelivr', 'data.jsdelivr.com/v1/package/npm/react', slug(3, 'package', 'Package name'))
example(661, 'npm Registry', 'registry.npmjs.org/react/latest', slug(0, 'package', 'Package name'))
example(662, 'NuGet', 'api.nuget.org/v3-flatcontainer/newtonsoft.json/index.json',
        field('package', 'Lowercase package name', 'identifier', path=1))
example(666, 'Open VSX', 'open-vsx.org/api/-/search?query=rust&size=3', field('query', 'Extension'), limit('size'))
example(674, 'Packagist', 'packagist.org/search.json?q=cache&page=1', query, page)
example(706, 'RubyGems', 'rubygems.org/api/v1/gems/rails.json',
        choice('gem', 'Gem file', 'rails.json rake.json rspec.json sinatra.json', path=3))
example(2271, 'HackerNews', 'hacker-news.firebaseio.com/v0/topstories.json',
        choice('feed', 'Feed', 'topstories.json newstories.json beststories.json askstories.json showstories.json', path=1))
example(2409, 'Bacon Ipsum', 'baconipsum.com/api/?type=meat-and-filler&paras=2',
        choice('type', 'Style', 'meat-and-filler all-meat'), integer('paras', 'Paragraphs', 1, 5))
example(2412, 'DummyJSON', 'dummyjson.com/products/search?q=phone&limit=5', field('q', 'Product'), limit())
example(2413, 'English Random Words', 'random-words-api.vercel.app/word')
example(2415, 'FakerAPI', 'fakerapi.it/api/v2/books?_quantity=3', limit('_quantity'))
example(2416, 'FakeStoreAPI', 'fakestoreapi.com/products?limit=5&sort=asc',
        limit(), choice('sort', 'Order', 'asc desc'))
example(2420, 'ItsThisForThat', 'itsthisforthat.com/api.php?json')
example(2423, 'Loripsum', 'loripsum.net/api/2/short/plaintext',
        integer('paragraphs', 'Paragraphs', 1, 5, path=1), fmt='text', evidence='https://loripsum.net/')
example(2443, 'UUID Generator', 'www.uuidtools.com/api/generate/v4/count/3',
        integer('count', 'Count', 1, 5, path=4))
example(2432, 'RandomUser', 'randomuser.me/api/?results=2&inc=nat,gender&seed=example',
        limit('results'), field('seed', 'Sample seed', 'slug'))
example(2433, 'restful-api', 'api.restful-api.dev/objects/1', path_id(1, 'Example product ID', 13))
example(2446, 'Yes No', 'yesno.wtf/api')

# Food, animals and daily facts
example(21, 'Cat Facts', 'catfact.ninja/facts?limit=3', limit())
example(26, 'Dogs', 'dog.ceo/api/breeds/image/random/3', integer('count', 'Images', 1, 10, path=4))
example(32, 'MeowFacts', 'meowfacts.herokuapp.com/?count=2', limit('count'))
example(37, 'RandomDog', 'random.dog/woof.json')
example(38, 'RandomDuck', 'random-d.uk/api/v2/random')
example(39, 'RandomFox', 'randomfox.ca/floof/')
example(295, 'The Calendar', 'the-calendar.net/api/holidays/us-federal/2026.json',
        choice('year', 'Calendar file', '2025.json 2026.json 2027.json 2028.json', path=3))
example(479, 'Quotelinks Exchange Rates', 'api.quotelinks.com/v1/fx/latest?base=USD',
        field('base', 'Base currency', 'iso'))
for n in (944, 1239):
    example(n, 'JokeAPI', 'v2.jokeapi.dev/joke/Programming?safe-mode&amount=2',
            choice('category', 'Category', 'Programming Pun Misc Christmas', path=1), limit('amount'))
example(951, 'Random Useless Facts', 'uselessfacts.jsph.pl/api/v2/facts/random?language=en',
        choice('language', 'Language', 'en de'))
example(1150, 'Foodish', 'foodish-api.com/api/')
example(1151, 'Fruityvice', 'www.fruityvice.com/api/fruit/apple', slug(2, 'fruit', 'Fruit'))
example(1153, 'IndiaRestros', 'indiarestros.com/api/v1/dishes?q=masala+dosa&city=bengaluru&max_price=120',
        field('q', 'Dish'), field('city', 'City'), integer('max_price', 'Maximum price (INR)', 1, 5000))
example(1158, 'Open Brewery DB', 'api.openbrewerydb.org/v1/breweries?by_city=san_diego&per_page=3',
        field('by_city', 'City'), limit('per_page'))
example(1159, 'Open Food Facts', 'world.openfoodfacts.org/api/v2/product/3017620422003.json?fields=product_name,brands,quantity',
        choice('fields', 'Fields', 'product_name,brands,quantity product_name,ingredients_text product_name,categories'))
example(1974, 'Advice Slip', 'api.adviceslip.com/advice/2', path_id(1, 'Slip number', 224),
        evidence='https://api.adviceslip.com/')
example(1983, 'icanhazdadjoke', 'icanhazdadjoke.com/search?term=water&limit=3', field('term', 'Search'), limit())
example(2001, 'Zen Quotes', 'zenquotes.io/api/today')

# Games, sport and film
example(950, 'PotterDB', 'api.potterdb.com/v1/books')
example(1194, 'CheapShark', 'www.cheapshark.com/api/1.0/games?title=portal&limit=3',
        field('title', 'Game title'), limit())
example(1195, 'Chess.com', 'api.chess.com/pub/puzzle')
example(1205, 'Digimon Information', 'digimon-api.vercel.app/api/digimon/name/agumon', slug(3, 'name', 'Name'))
example(1207, 'Disney', 'api.disneyapi.dev/character?pageSize=5&page=1', limit('pageSize'), page)
example(1210, 'Dungeons and Dragons', 'www.dnd5eapi.co/api/2014/classes/wizard',
        slug(3, 'class', 'Class name'))
example(1218, 'FreeToGame', 'www.freetogame.com/api/game?id=452', integer('id', 'Game ID', 1, 99999))
example(1221, 'GamerPower', 'www.gamerpower.com/api/giveaways?platform=steam',
        choice('platform', 'Platform', 'steam gog epic-games-store xbox-one ps4'))
example(1259, 'Open Trivia', 'opentdb.com/api.php?amount=5&difficulty=easy',
        limit('amount'), choice('difficulty', 'Difficulty', 'easy medium hard'))
example(1263, 'Pokéapi', 'pokeapi.co/api/v2/pokemon/pikachu', slug(3, 'pokemon', 'Pokémon name or ID'))
example(1265, 'Pokémon TCG', 'api.pokemontcg.io/v2/cards?pageSize=3&page=1', limit('pageSize'), page)
example(1275, 'Rick and Morty', 'rickandmortyapi.com/api/character/1', path_id(2, 'Character ID'))
example(1281, 'Scryfall', 'api.scryfall.com/cards/named?fuzzy=lightning%20bolt', field('fuzzy', 'Card name'))
example(1308, 'xkcd', 'xkcd.com/614/info.0.json', path_id(0, 'Comic number'))
example(1309, 'Yu-Gi-Oh!', 'db.ygoprodeck.com/api/v7/cardinfo.php?num=5&offset=0',
        limit('num'), integer('offset', 'Skip cards', 0, 10000))
example(2371, 'OpenF1', 'api.openf1.org/v1/sessions?year=2024', integer('year', 'Season', 2023, 2030))
example(2373, 'OpenLigaDB', 'api.openligadb.de/getmatchdata/bl1/2024/1',
        integer('season', 'Season', 2005, 2030, path=2), integer('day', 'Match day', 1, 34, path=3))
example(2395, 'Squiggle', 'api.squiggle.com.au/?q=teams&year=2024', integer('year', 'Season', 1897, 2030))
example(2639, 'An API of Ice And Fire', 'anapioficeandfire.com/api/books?pageSize=5&page=1', limit('pageSize'), page)
example(2641, "Bob's Burgers", 'bobsburgers-api.herokuapp.com/characters/1', path_id(1, 'Character ID'))
example(2652, 'Galaxy Movies', 'galaxymovies.app/api/streaming-changes?provider=netflix',
        field('provider', 'Streaming provider', 'slug'))
example(2680, 'SWAPI', 'swapi.dev/api/planets/1/', path_id(2, 'Planet ID'))
example(2681, 'SWAPI', 'www.swapi.tech/api/planets/1', path_id(2, 'Planet ID'))
example(2695, 'TVMaze', 'api.tvmaze.com/search/shows?q=earth', field('q', 'Show title'),
        evidence='https://www.tvmaze.com/api')

# Public reads checked with the direct browser transport on 2026-12-23.
# Keep the lookup key tied to the catalog title and the target to the tested host.
example(94, 'DummyImage', 'dummyimage.com/320x160/000/fff.png',
        choice('dimensions', 'Image dimensions', '320x160 160x160 480x240', path=0),
        fmt='image', evidence='https://dummyimage.com/')
example(380, 'Crypto Vision', 'cryptocurrency.cv/api/news',
        evidence='https://cryptocurrency.cv/api-reference')
example(567, 'Discord Timestamp Generator',
        'discordtimestampgen.com/api/timestamp?datetime=2025-12-25T09%3A00%3A00-05%3A00&format=F',
        choice('format', 'Timestamp style', 'F f t T d D R'),
        evidence='https://discordtimestampgen.com/developers')
example(941, 'GiggleTime', 'www.giggletime.app/embed/today?lang=en',
        choice('lang', 'Language (en English, es Spanish)', 'en es'),
        evidence='https://www.giggletime.app/en/widget')
example(1196, 'Chuck Norris Database', 'api.chucknorris.io/jokes/categories',
        evidence='https://api.chucknorris.io/')
example(1444, 'Bidledger', 'jaydemks.github.io/bidledger/api/c/ITA.json',
        evidence='https://jaydemks.github.io/bidledger/api.html')
example(1503, 'Kurtaxe', 'keyset.cloud/kurtaxe/v1/binz.json',
        evidence='https://keyset.cloud/kurtaxe/api/')
example(1739, 'Modelfax', 'bytebrujo.github.io/modelfax/data/anthropic.json',
        evidence='https://bytebrujo.github.io/modelfax/')
example(1782, 'Genrenator', 'binaryjazz.us/wp-json/genrenator/v1/genre/3',
        integer('count', 'Number of genres', 1, 5, path=4),
        evidence='https://binaryjazz.us/genrenator-api/')
example(1985, 'kanye.rest', 'api.kanye.rest/',
        evidence='https://github.com/ajzbc/kanye.rest/blob/master/README.md')
example(2044, 'Profile Photo Specs', 'narkis.ai/api/profile-photo-specs',
        evidence='https://narkis.ai/developer-resources')
example(2338, 'Clutch', 'clutchledger.com/data/tonight.json',
        evidence='https://clutchledger.com/data/')
example(1049, 'Futures Clock', 'futuresclock.com/data/contracts.json',
        evidence='https://futuresclock.com/en/data/')
example(1191, 'CagePixel', 'cagepixel.com/api/daily.json',
        evidence='https://cagepixel.com/api/')
example(1307, 'Worth the Rip', 'worththerip.com/ev-snapshot.json',
        evidence='https://worththerip.com/api/')
example(1310, 'Zenless Zone Zero Codes', 'zenlesscodes.com/api/codes',
        evidence='https://zenlesscodes.com/about/')
example(1686, 'TryHired', 'tryhired.co/api/v1/careers/search?q=nurse',
        field('q', 'Occupation'), evidence='https://tryhired.co/data/')
example(1901, 'Namedesk', 'api.namedesk.app/v1/stats/tlds/com/months?limit=3',
        choice('tld', 'Domain extension', 'com net org', path=3),
        integer('limit', 'Months per page', 1, 12),
        evidence='https://namedesk.app/openapi.json')

# These providers returned usable data through the existing loopback tester.
# configureHostedPlans removes these options from the direct-browser edition.
example(389, 'Dudelytics', 'dudelytics.com/data/dpmi/current.json',
        evidence='https://dudelytics.com/en/dpmi/data/')
example(509, '24 Pull Requests', '24pullrequests.com/pull_requests/meta.json',
        evidence='https://24pullrequests.com/api')
example(1178, 'WhiskyHunter', 'whiskyhunter.net/api/auctions_data/',
        evidence='https://whiskyhunter.net/api/')
example(1286, 'Sudoku100', 'www.sudoku100.com/sudoku-img?width=320&format=png',
        integer('width', 'Width in pixels', 300, 600), fmt='image',
        evidence='https://www.sudoku100.com/api')
example(1798, 'Openwhyd', 'openwhyd.org/hot?format=json&limit=3',
        integer('limit', 'Tracks', 1, 10), evidence='https://openwhyd.github.io/openwhyd/API')
