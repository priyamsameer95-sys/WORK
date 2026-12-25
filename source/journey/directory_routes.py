"""Reviewed, anonymous GET examples for the imported public directory.

A row needs an exact source match below. Imported text, spec servers, headers
and new catalog entries cannot independently create a preview target. Only
specific documented scalar inputs are editable. Request transport, validation,
response limits and rendering are shared with the other route families.
"""

from urllib.parse import parse_qsl, quote, urlsplit


# A documented read may still require an agreement, a binary decoder or a
# request body. Do not turn POSTs into GETs, or send administrative credentials.
_SKIP = {
    108: "The provider returns binary GTFS Realtime data.",
    141: "This is a service definition, not a confirmed data request.",
    173: "This endpoint exports the entire transport catalogue.",
    198: "Procurement party records can include personal contact details.",
    218: "MET Norway requires acceptance of its terms and an identifying contact.",
    222: "MET Norway requires acceptance of its terms and an identifying contact.",
    225: "The business extract can contain personal details.",
    231: "This operation requires a taxpayer identifier.",
    237: "The provider publishes a bulk registry download.",
    238: "The provider publishes a bulk registry download.",
    239: "The provider publishes a bulk registry download.",
    327: "The provider requires an API key or OAuth for this registry.",
    370: "The provider returns binary GTFS Realtime data.",
    382: "This operation requires a SQL expression.",
}


def directory_reason(r):
    """Explain a known gap without treating a keyless label as permission."""
    if r.get("review") == "Failed check":
        return "The catalogue's example failed its last check."
    if r.get("method") != "GET":
        return "This example requires a request body. Only read-only GET requests are supported."
    return _SKIP.get(_id(r), "A reviewed public GET example is needed.")


def _id(row):
    sid = row.get("service_id", "")
    if sid.startswith("api-") and len(sid) == 8 and sid[4:].isascii() and sid[4:].isdigit():
        return int(sid[4:])


# The original catalogue URLs were reviewed together with the access notes.
# Keep these independent of the data importer. Review changes before replacing
# a URL here, including its method, authorization, input constraints and size.
_REVIEWED = {
    32: "https://sachet.ndma.gov.in/cap_public_website/FetchXMLFile?identifier={identifier}",
    69: "https://api.catalogue.iudx.org.in/iudx/cat/v1/search?q=water&limit=1&offset=0",
    88: "https://data-api.ecb.europa.eu/service/data/EXR/M.NOK.EUR.SP00.A",
    97: "https://dataset.api.hub.geosphere.at/v1/datasets",
    98: "https://data.bka.gv.at/ris/api/v2.6/Bundesrecht?Applikation=BrKons&Suchworte=Parlament",
    99: "https://www.wienerlinien.at/ogd_realtime/monitor?stopId=147&activateTrafficInfo=stoerungkurz&activateTrafficInfo=stoerunglang&activateTrafficInfo=aufzugsinfo",
    101: "https://cbar.az/currencies/18.12.2026.xml",
    103: "https://api.nbrb.by/exrates/rates?periodicity=0",
    104: "https://opendata.infrabel.be/api/explore/v2.1/catalog/datasets/ruwe-gegevens-van-stiptheid-d-1/records?limit=3",
    105: "https://bestat.statbel.fgov.be/bestat/api/views/c42c9c16-9330-437b-9608-13781b795ec1/result/JSON",
    106: "https://open.ejn.gov.ba/AdministrativeUnits?$top=1",
    107: "https://www.nsi.bg/ddb2.1/download_data.php?agency=ESTAT&dataflow=NA_MAIN_T0101_A&dsdagency=ESTAT&dsdid=NA_MAIN&dsdversion=1.7&l=en&version=1.0",
    109: "https://data.gov.hr/ckan/en/api/3/action/datastore_search?resource_id=a949d7d2-c975-4b96-b9bd-dc8e8c36d607&limit=5",
    110: "https://data.gov.hr/ckan/api/3/action/package_list",
    111: "https://api.hnb.hr/tecajn-eur/v3",
    113: "https://data.gov.cy/api/action/datastore/search.json?resource_id=6b58f9a8-0a10-41b6-a0ad-a8389f3ce2f1&limit=5",
    114: "https://ares.gov.cz/ekonomicke-subjekty-v-be/rest/ekonomicke-subjekty/{ico}",
    115: "https://data.csu.gov.cz/api/dotaz/v1/data/vybery/CRUHVD1T2?format=CSV",
    116: "https://opendataapi.dmi.dk/v2/climateData/collections/stationValue/items?limit=5",
    117: "https://api.energidataservice.dk/dataset/CO2Emis?start=2022-01-01T00:00&end=2022-01-01T01:00&limit=4",
    118: "https://opendataapi.dmi.dk/v2/lightningdata/collections/observation/items?limit=5",
    119: "https://opendataapi.dmi.dk/v2/metObs/collections/observation/items?limit=5",
    120: "https://opendataapi.dmi.dk/v2/oceanObs/collections/observation/items?limit=5",
    121: "https://api.statbank.dk/v1/tables?lang=en&format=JSON",
    122: "https://webgate.ec.europa.eu/ecfin/redisstat/api/dissemination/sdmx/2.1/data/{DATASET_CODE}?lang=EN",
    123: "https://api.tech.ec.europa.eu/agrifood/api/pigmeat/prices?memberStateCodes=SI&pigClasses=S&beginDate=22/01/2020&endDate=09/02/2020",
    124: "https://api.csv.dataspace.copernicus.eu/odata/v1/Csvs",
    125: "https://ec.europa.eu/eurostat/api/dissemination/catalogue/toc/txt?lang=en",
    126: "https://publications.europa.eu/webapi/rdf/sparql?query=ASK%20%7B%3Fs%20%3Fp%20%3Fo%7D",
    127: "https://ec.europa.eu/eurostat/api/comext/dissemination/sdmx/2.1/dataflow/ESTAT/all",
    128: "https://ec.europa.eu/esco/api/search?text=engineer&language=en&limit=2",
    132: "https://data.europarl.europa.eu/api/v2/meps/show-current",
    133: "https://re.jrc.ec.europa.eu/api/v5_3/PVcalc?lat=45&lon=8&peakpower=1&loss=14&outputformat=json",
    135: "https://ec.europa.eu/eurostat/api/dissemination/sdmx/3.0/data/dataflow/ESTAT/DEMO_GIND/1.0?format=tsv&compress=false&c[FREQ]=A&c[INDIC_DE]=NATT,POPTRT&c[GEO]=FR,FX&c[TIME_PERIOD]=ge:2012+le:2021",
    137: "https://publications.europa.eu/webapi/rdf/sparql?query=ASK%20%7B%3Fs%20%3Fp%20%3Fo%7D",
    140: "https://ariregister.rik.ee/est/api/autocomplete?q=nimi",
    142: "https://andmed.stat.ee/api/v1/en/stat?query=price",
    145: "https://marine.discomap.eea.europa.eu/arcgis/rest/services/BathingWater/BathingWater_Dyna_WM_2025/MapServer/3/query?where=1%3D1&outFields=*&returnGeometry=false&resultRecordCount=1&f=json",
    146: "https://ows.emodnet-bathymetry.eu/wfs?SERVICE=WFS&REQUEST=GetCapabilities&VERSION=2.0.0",
    147: "https://geo.vliz.be/geoserver/Dataportal/wfs?SERVICE=WFS&REQUEST=GetCapabilities&VERSION=2.0.0",
    149: "https://ows.emodnet-humanactivities.eu/wfs?SERVICE=WFS&REQUEST=GetCapabilities&VERSION=2.0.0",
    150: "https://sextant.ifremer.fr/services/wfs/emodnet_chemistry2?SERVICE=WFS&REQUEST=GetCapabilities&VERSION=2.0.0",
    151: "https://ows.emodnet-seabedhabitats.eu/geoserver/emodnet_open/wfs?SERVICE=WFS&REQUEST=GetCapabilities&VERSION=2.0.0",
    152: "https://drive.emodnet-geology.eu/geoserver/gtk/wfs?SERVICE=WFS&REQUEST=GetCapabilities&VERSION=2.0.0",
    153: "https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=p53",
    154: "https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH?eventlist=EQ&fromdate=2021-10-11&todate=2023-10-11&alertlevel=red",
    155: "https://transparency.entsog.eu/api/v1/operationaldatas",
    156: "https://data.ecmwf.int/ecpds/home/opendata/",
    157: "https://noise.discomap.eea.europa.eu/arcgis/rest/services/Noise/NoiseGrid_Dyna_LAEA/MapServer/0/query?where=1%3D1&outFields=*&returnGeometry=false&resultRecordCount=1&f=json",
    158: "https://data.europa.eu/sparql?query=ASK%20%7B%3Fs%20%3Fp%20%3Fo%7D",
    159: "https://avoindata.prh.fi/opendata-ytj-api/v3/companies",
    160: "https://avoindata.prh.fi/opendata-xbrl-api/v3/financials?businessId={businessId}&page=1",
    161: "https://meri.digitraffic.fi/api/port-call/v1/ports",
    162: "https://rata.digitraffic.fi/api/v1/passenger-information/active",
    163: "https://tie.digitraffic.fi/api/traffic-message/v1/locations",
    164: "https://opendata.fmi.fi/wfs?service=WFS&request=GetCapabilities&version=2.0.0",
    165: "https://avoindata.prh.fi/opendata-registerednotices-api/v3/{businessId}",
    166: "https://pxdata.stat.fi/pxweb/api/v1/en/StatFin/?query=*&filter=*",
    167: "https://api.insee.fr/series/BDM/V1/dataflow",
    168: "https://hubeau.eaufrance.fr/api/v1/qualite_eau_potable/resultats_dis?code_commune=45234&code_parametre=1340&size=2",
    169: "https://data.geopf.fr/geocodage/search?q=Paris&limit=3",
    170: "https://recherche-entreprises.api.gouv.fr/search?q=La%20Poste&per_page=2",
    171: "https://tabular-api.data.gouv.fr/api/resources/1c5075ec-7ce1-49cb-ab89-94f507812daf/data/?page_size=3",
    172: "https://www.data.gouv.fr/api/1/dataservices/?page_size=1",
    173: "https://transport.data.gouv.fr/api/datasets",
    175: "https://luftdaten.umweltbundesamt.de/api/air-data/v4/components/json?lang=en",
    176: "https://ckan.govdata.de/api/3/action/dcat_catalog_search?q=kindergarten&format=rdf",
    177: "https://www.pegelonline.wsv.de/webservices/rest-api/v2/stations.json",
    178: "https://api.statistiken.bundesbank.de/rest/data/BBEX3/D.USD.EUR.BB.AC.000",
    179: "https://data.apdkritis.gov.gr/api/action/datastore/search.json?resource_id=afdbdb7a-0d19-46e3-a2c8-84b4437156f4&limit=5",
    183: "https://data.ksh.hu/datasets.json",
    184: "https://datex.vegagerdin.is/situationpublication3_1/RoadConditionService/pullsnapshotdata",
    185: "https://api.vedur.is/quakes/events",
    186: "https://gagnaveita.vegagerdin.is/api/vefmyndavelar2014_1",
    187: "https://px.hagstofa.is/pxis/api/v1/is/Ibuar/fjolsk/Aettleidingar/MAN07501.px",
    188: "https://api.oireachtas.ie/v1/debates?limit=2",
    189: "https://ws.cso.ie/public/api.restful/PxStat.Data.Cube_API.ReadDataset/CPA02/JSON-stat/2.0/en",
    190: "https://data.gov.ie/api/3/action/package_list",
    191: "https://emidius.mi.ingv.it/fdsnws/event/1/query?minmag=5.6&maxmag=5.9",
    192: "https://wms.cartografia.agenziaentrate.gov.it/inspire/wms/ows01.php?SERVICE=WMS&REQUEST=GetCapabilities",
    193: "https://tassidicambio.bancaditalia.it/terzevalute-wf-web/rest/v1.0/currencies",
    194: "https://dati.camera.it/sparql",
    195: "https://esploradati.istat.it/SDMXWS/rest/dataflow",
    196: "https://dati.senato.it/sparql",
    197: "https://nationalbank.kz/rss/get_rates.cfm?fdate=23.02.2009",
    199: "https://data.gov.lv/dati/eng/api/action/datastore_search?resource_id=e27dde8d-f9ac-49ab-98ea-8ae0040cc208&limit=2",
    200: "https://api.stat.gov.lv/api/v2/tables?pageSize=2",
    201: "https://etab.llv.li/PXWeb/api/v1/en/eTab/",
    202: "https://www.lb.lt/webservices/FxRates/FxRates.asmx/getFxRates?tp={type}&dt={date}",
    203: "https://api.meteo.lt/v1/stations/vilniaus-ams/observations/latest",
    204: "https://apiv4.geoportail.lu/geocode/search?queryString=54,%20avenue%20Gaston%20Diderich,1420%20%20Luxembourg",
    205: "https://lustat.statec.lu/rest/dataflow/LU1/all/all",
    206: "https://data.public.lu/api/1/datasets/?page_size=1",
    207: "https://public.mtender.gov.md/tenders/",
    208: "https://bnm.md/en/official_exchange_rates?get_xml=1&date=08.12.2026",
    209: "https://statbank.statistica.md/PxWeb/api/v1/en",
    210: "https://data.gov.me/api/3/action/package_list",
    211: "https://api.data.amsterdam.nl/v1/wfs/bag?SERVICE=WFS&REQUEST=GetCapabilities",
    212: "https://api.pdok.nl/bzk/locatieserver/search/v3_1/suggest?q=Utrecht",
    213: "https://opendata.cbs.nl/ODataCatalog/Tables",
    214: "https://data.gov.mk/api/3/action/datastore_search?resource_id=dbc30b67-82bc-41e0-b13f-aca4be7f9311&limit=5",
    215: "https://makstat.stat.gov.mk/PXWeb/api/v1/en",
    216: "https://data.brreg.no/enhetsregisteret/api/enheter/{orgnr}",
    220: "https://data.norges-bank.no/api/data/EXR/B.USD.NOK.SP?format=excel-ts&startPeriod=2023-05-15&endPeriod=2024-05-15&locale=no",
    221: "https://data.ssb.no/api/pxwebapi/v2/tables/{table_id}/data",
    223: "https://api.gios.gov.pl/pjp-api/v1/rest/station/findAll",
    224: "https://bdl.stat.gov.pl/api/v1/data/by-variable/3643?format=xml&year=2000&year=2010",
    226: "https://bpstat.bportugal.pt/data/v1/domains/29/datasets/23e0cdd56bddb4ad3016a9c3ad63a539?lang=PT&series_ids=12531971",
    227: "https://api.ipma.pt/open-data/forecast/warnings/warnings_www.json",
    228: "https://transparencia.sns.gov.pt/api/explore/v2.1/catalog/datasets/atendimentos-em-urgencia-triagem-manchester/records?limit=2",
    229: "https://arquivo.pt/textsearch?q=Lisboa&maxItems=3",
    230: "https://dados.gov.pt/api/1/datasets/?page_size=1",
    240: "https://data.gov.rs/api/1/datasets/?page_size=1",
    241: "https://www.registeruz.sk/cruz-public/api/uctovna-jednotka?id={id}",
    242: "https://api.bsi.si/inflation",
    243: "https://pxweb.stat.si:443/SiStatData/api/v1/en/Data/1625901S.px",
    244: "https://www.boe.es/datosabiertos/api/boe/sumario/{YYYYMMDD}",
    245: "https://sedeaplicaciones.minetur.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/EstacionesTerrestres/",
    246: "https://servicios.ine.es/wstempus/js/es/DATOS_TABLA/{table_id}",
    247: "https://datos.gob.es/apidata/catalog/dataset",
    248: "https://apidatos.ree.es/es/datos/balance/balance-electrico?start_date=2019-01-01T00:00&end_date=2019-01-31T23:59&time_trunc=day",
    249: "https://app.bde.es/bierest/resources/srdatosapp/favoritas?idioma=es&series=D_1NBAF472",
    250: "https://opendata-download-hydroobs.smhi.se/api/version/latest/parameter/4.json",
    251: "https://opendata-download-metobs.smhi.se/api/version/latest/parameter/4.json",
    252: "https://data.riksdagen.se/dokumentlista/?doktyp=prop&nr=93&rm=2024%2F25&utformat=json",
    253: "https://api.riksbank.se/swea/v1/Observations/Latest/seknokpmi",
    254: "https://api.riksbank.se/swestr/v1/latest/SWESTR",
    255: "https://statistikdatabasen.scb.se/api/v2/tables/{id}/data",
    256: "https://ld.admin.ch/query",
    258: "https://api3.geo.admin.ch/rest/services/ech/SearchServer?type=locations&searchText=Bern&limit=2",
    259: "https://data.geo.admin.ch/api/stac/v1/collections/ch.meteoschweiz.ogd-smn",
    260: "https://www.pxweb.bfs.admin.ch/api/v1/en/px-x-0102020000_401/px-x-0102020000_401.px",
    261: "https://openapi.izmir.bel.tr/api/iztek/duragayaklasanotobusler/21050",
    262: "https://openapi.izmir.bel.tr/api/metro/sefersaatleri",
    263: "https://bank.gov.ua/NBU_Exchange/exchange?json",
    264: "https://bank.gov.ua/NBUStatService/v1/statdirectory?json",
    265: "https://stat.gov.ua/sdmx/workspaces/default:integration/registry/sdmx/2.1/dataflow?detail=full",
    266: "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages?limit=2",
    267: "https://members-api.parliament.uk/api/Location/Constituency/Search?take=3",
    268: "https://api.beta.ons.gov.uk/v1/datasets?limit=2",
    269: "https://digi.vatlib.it/iiif/MSS_Vat.gr.38/manifest.json",
    324: "https://api.tfl.gov.uk/Line/Mode/tube/Status",
    325: "https://opendata.brussels.be/api/explore/v2.1/catalog/datasets/bruxelles_parkings_publics/records/?lang=en&limit=10&offset=0",
    338: "{publicBaseUri}/cds-au/v1/banking/products",
    339: "https://api.cdr.gov.au/cdr-register/v1/all/data-holders/brands/summary",
    344: "https://geo.abs.gov.au/arcgis/rest/services/ASGS2026/SA2/MapServer?f=pjson",
    345: "https://api.tenders.gov.au/ocds/findById/{contractNoticeID}",
    346: "https://services.ga.gov.au/gis/rest/services/Composite_Gazetteer_of_Australia/MapServer?f=pjson",
    347: "https://explorer.dea.ga.gov.au/stac/",
    349: "https://earthquakes.ga.gov.au/geoserver/earthquakes/wfs?service=WFS&request=GetCapabilities",
    350: "https://cdr.energymadeeasy.gov.au/agl/cds-au/v1/energy/plans",
    351: "https://api.prod.legislation.gov.au/v1/departments",
    352: "https://dataportal.arc.gov.au/RGS/API/grants?page%5Bnumber%5D=1&page%5Bsize%5D=20",
    353: "https://linkeddata.pid.geoscience.gov.au/",
    355: "https://www.bom.gov.au/waterdata/services?service=SOS&version=2.0&request=GetCapabilities",
    356: "https://data.gov.au/data/api/3/action/package_search?rows=1",
    357: "https://data4.actmapi.act.gov.au/arcgis/rest/services/ACT_IMAGERY_MGA2020?f=pjson",
    358: "https://data.esa.act.gov.au/feeds/esa-cap-incidents.xml",
    359: "https://www.rfs.nsw.gov.au/feeds/majorIncidents.json",
    360: "https://data.cityofsydney.nsw.gov.au/api/search/v1/collections",
    361: "https://data.nsw.gov.au/data/api/3/action/package_search?rows=1",
    362: "https://data.airquality.nsw.gov.au/api/Data/get_SiteDetails",
    363: "https://api.apps1.nsw.gov.au/eplanning/data/v0/OnlineCDC",
    364: "https://api.apps1.nsw.gov.au/eplanning/data/v0/OnlineDA",
    365: "https://nrmaps.nt.gov.au/wms?REQUEST=GetCapabilities&SERVICE=WMS",
    366: "https://data.nt.gov.au/api/3/action/package_search?q=water&rows=5",
    367: "https://apps.des.qld.gov.au/air-quality/xml/feed.php?category=1&region=ALL",
    368: "https://publiccontent-gis-psba-qld-gov-au.s3.amazonaws.com/content/Feeds/BushfireCurrentIncidents/bushfireAlert_capau.xml",
    369: "https://www.data.qld.gov.au/api/3/action/package_search?rows=1",
    371: "https://water-monitoring.information.qld.gov.au/cgi/webservice.exe",
    372: "https://wildnet-pub.science-data.qld.gov.au/api/v1/sightings?taxon_name=Phascolarctos%20cinereus&page_size=2",
    373: "https://data.sa.gov.au/data/api/3/action/package_search?rows=1",
    374: "https://data.eso.sa.gov.au/feeds/prod/cap-au.xml",
    375: "https://gtfs.adelaidemetro.com.au/v1/realtime/vehicle_positions/debug",
    376: "https://maps.sa.gov.au/arcgis/rest/services/BaseMaps?f=pjson",
    377: "https://maps.sa.gov.au/arcgis/rest/services/DPTIExtTransport/TrafficSAOpenData2/MapServer?f=pjson",
    378: "https://www.fire.tas.gov.au/Show?pageId=colBushfireSummariesRss",
    379: "https://services.thelist.tas.gov.au/arcgis/rest/services/Public/OpenDataWFS/MapServer?f=pjson",
    380: "https://data.stategrowth.tas.gov.au/ags/rest/services?f=pjson",
    381: "https://discover.data.vic.gov.au/api/3/action/package_search?rows=1",
    383: "https://catalogue.data.wa.gov.au/api/3/action/package_show?id=shipwrecks",
    384: "https://gisservices.mainroads.wa.gov.au/arcgis/rest/services/OpenData/RoadAssets_DataPortal/MapServer?f=pjson",
    411: "https://sdmx.oecd.org/public/rest/dataflow/all/all/latest?detail=allstubs",
    412: "https://sdmx.ilo.org/rest/dataflow",
    413: "https://api.imf.org/external/sdmx/2.1/dataflow",
}


# Examples where the directory supplies a template, an unbounded default,
# or a format the text preview cannot render. No caller-supplied placeholders.
_SAMPLES = {
    32: ("https://sachet.ndma.gov.in/CapFeed", "NDMA public CAP feed index from the provider guide"),
    88: ("https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?startPeriod=2025-01-02&endPeriod=2025-01-06&format=csvdata",
         "Catalogue sample req-008 for daily exchange rates"),
    114: (_REVIEWED[114].replace("{ico}", "00006947"), "ARES public organization example for the Czech Ministry of Finance"),
    122: (_REVIEWED[122].split("/data/")[0] + "/dataflow/ECFIN/all/latest?detail=allstubs",
          "AMECO SDMX 2.1 dataflow catalogue for the ECFIN agency"),
    125: ("https://ec.europa.eu/eurostat/api/dissemination/catalogue/rss/en/statistics-update.rss",
          "Eurostat catalogue updates RSS feed from the Catalogue API guide"),
    159: (_REVIEWED[159] + "?businessId=0112038-9&page=1", "Public company search for Nokia Corporation"),
    160: (_REVIEWED[160].replace("{businessId}", "0112038-9"), "Public financial statement index for Nokia Corporation"),
    165: (_REVIEWED[165].replace("{businessId}", "0112038-9"), "Public registry notices for Nokia Corporation"),
    166: ("https://pxdata.stat.fi/pxweb/api/v1/en/StatFin/?query=population",
          "Statistics Finland PxWeb documentation keyword example"),
    173: ("https://transport.data.gouv.fr/api/autocomplete?q=Paris",
          "Dataset autocomplete operation from the transport platform OpenAPI specification"),
    177: ("https://pegelonline.wsv.de/webservices/rest-api/v2/stations.json?waters=RHEIN",
          "PEGELONLINE stations filtered by waterway in the official REST guide"),
    202: (_REVIEWED[202].split("?")[0] + "?tp=EU&dt=2025-01-02", "Bank of Lithuania daily exchange rate example"),
    216: (_REVIEWED[216].split("/{")[0] + "?size=3&page=0", "Public organization list from the registration guide"),
    220: (_REVIEWED[220].replace("format=excel-ts", "format=csv"), "Norges Bank exchange rate series in CSV"),
    221: (_REVIEWED[221].split("/{")[0] + "?lang=en&pageNumber=1&pageSize=3",
          "Statistics Norway PxWeb v2 table catalogue"),
    241: (_REVIEWED[241].replace("{id}", "336953"), "Example accounting entity in the registry documentation"),
    242: (_REVIEWED[242] + "?type=SI&date=2024", "Inflation query from the provider guide"),
    243: (_REVIEWED[243].replace(":443/", "/"), "Published SiStat table metadata"),
    244: (_REVIEWED[244].replace("{YYYYMMDD}", "20250102"), "Spanish official bulletin daily summary in XML"),
    245: (_REVIEWED[245] + "FiltroProvincia/01", "Public fuel station list by province from the provider service guide"),
    246: ("https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/50902?nult=5", "INEbase published table 50902, last five periods"),
    255: (_REVIEWED[255].split("/{")[0] + "?lang=en&pageNumber=1&pageSize=3",
          "Statistics Sweden PxWeb v2 table catalogue from the imported OpenAPI specification"),
    263: ("https://bank.gov.ua/NBU_Exchange/exchange_site?start=20250102&end=20250106&valcode=usd&sort=exchangedate&order=desc&json",
          "National Bank of Ukraine exchange rates for one currency and date range"),
    338: ("https://digital-api.westpac.com.au/cds-au/v1/banking/products?page-size=3",
          "Catalogue sample req-024 for Westpac public product data"),
    345: (_REVIEWED[345].replace("{contractNoticeID}", "CN4295215"), "AusTender published contract notice"),
    353: (_REVIEWED[353] + "collections?f=json", "Geoscience Australia OGC public collection list"),
    # The WMIP web service accepts a URL-encoded JSON read, with no parameter name.
    # Water Monitoring Information Portal API 2025 p.11, narrowed to one trace.
    371: (_REVIEWED[371] + "?" + quote(
        '{"function":"get_latest_ts_values","version":"2","params":{"site_list":"130105B",'
        '"datasource":"AT","trace_list":[{"varfrom":"10.00","varto":"10.00"}]}}', safe=""),
        "Queensland WMIP public monitoring station and trace example"),
}

# Query additions based on provider pagination and representation parameters.
_QUERIES = {
    110: "limit=3&offset=0", 111: "datum-primjene=2025-01-02&valuta=USD",
    117: "offset=0", 124: "$top=3", 132: "format=application%2Fld%2Bjson&limit=3",
    153: "format=json&pageSize=3", 155: "limit=3&offset=0", 170: "page=1",
    178: "startPeriod=2025-01-02&endPeriod=2025-01-06", 190: "limit=3&offset=0",
    210: "limit=3&offset=0", 213: "$top=3&$format=json", 223: "page=0&size=3",
    247: "_page=0&_pageSize=3", 267: "skip=0", 350: "page-size=3&page=1",
    356: "q=water&start=0", 361: "q=water&start=0", 366: "start=0",
    369: "q=water&start=0", 373: "q=water&start=0", 381: "q=water&start=0",
}
# Only fixed read-only queries from provider examples. They have zero inputs.
_SPARQL = {126, 137, 158, 194, 196, 256}
for _i in (194, 196, 256):
    _QUERIES[_i] = "query=" + quote("SELECT * WHERE { ?s ?p ?o } LIMIT 1", safe="")

_XML = {
    32, 101, 107, 122, 125, 127, 146, 147, 149, 150, 151, 152, 164, 167, 176, 178,
    184, 191, 192, 195, 197, 202, 205, 208, 211, 224, 244, 265, 349, 355, 358,
    365, 367, 368, 374, 378, 411, 412, 413,
}


def _format(i):
    if i in _XML:
        return "xml"
    if i in (88, 115, 220):
        return "csv"
    if i in (135, 375):
        return "text"
    return "json"


def _headers(i):
    if i in _SPARQL:
        return {"Accept": "application/sparql-results+json"}
    if i in (338, 339, 350):
        return {"Accept": "application/json", "x-v": "5" if i == 338 else "1"}
    if i in (161, 162, 163):
        return {"Digitraffic-User": "CommonIndices/2.0"}
    if i == 170:
        return {"User-Agent": "CommonIndices/2.0"}
    if i in (363, 364):
        from request_rules import NSW_HEADERS
        return NSW_HEADERS.copy()
    if i in (156, 193, 353):
        return {"Accept": "application/json"}
    if i == 244:
        return {"Accept": "application/xml"}
    return {}


def _field(key, label, kind="text", **opts):
    return {"key": key, "label": label, "type": kind, **opts}


def _integer(key, label, lo, hi, **opts):
    return _field(key, label, "integer", min=lo, max=hi, **opts)


def _choice(key, label, values, **opts):
    return _field(key, label, "enum", values=values.split(), **opts)


# Fields specific to particular services. For path parameters the index is
# zero-based, counting from the first segment after the host.
_INPUTS = {
    88: [_choice("series", "Exchange rate series", "D.USD.EUR.SP00.A M.NOK.EUR.SP00.A", path=3)],
    97: [_choice("type", "Dataset type", "grid timeseries station", optional=True),
         _choice("mode", "Time coverage", "historical current forecast", optional=True)],
    99: [_integer("stopId", "Stop ID", 1, 99999999)],
    103: [_choice("periodicity", "Periodicity (0 daily, 1 monthly)", "0 1")],
    105: [_field("view", "View UUID", "slug", path=3)],
    111: [_field("datum-primjene", "Effective date", "date"), _field("valuta", "Currency code", "iso")],
    115: [_field("selection", "Selection ID", "slug", path=5)],
    117: [_field("start", "Start (YYYY-MM-DDThh:mm)"), _field("end", "End (YYYY-MM-DDThh:mm)")],
    121: [_choice("lang", "Language", "en da")],
    122: [_field("flow", "Dataflow ID", "identifier", path=8, hint="Use all for the catalogue.")],
    123: [_field("memberStateCodes", "Member state code", "iso"), _field("pigClasses", "Pig class", "slug"),
          _field("beginDate", "Start (DD/MM/YYYY)"), _field("endDate", "End (DD/MM/YYYY)")],
    125: [_choice("lang", "Language", "en fr de", path=5)],
    127: [_field("flow", "Dataflow ID", "identifier", path=8, hint="Use all for the catalogue.")],
    128: [_choice("language", "Language", "en fr de es it nl pt")],
    133: [_field("lat", "Latitude", "number", min=-90, max=90),
          _field("lon", "Longitude", "number", min=-180, max=180),
          _field("peakpower", "Peak power (kWp)", "number", min=0.01, max=10000),
          _field("loss", "System loss (%)", "number", min=0, max=100)],
    135: [_choice("c[GEO]", "Geography", "FR,FX FR DE IT ES SE"),
          _choice("c[INDIC_DE]", "Indicator", "NATT,POPTRT NATT POPTRT")],
    142: [_field("query", "Search term")],
    153: [_field("query", "Research topic")],
    154: [_choice("eventlist", "Hazard code", "EQ TC FL VO DR WF"),
          _field("fromdate", "Start date", "date"), _field("todate", "End date", "date"),
          _choice("alertlevel", "Alert level", "green orange red")],
    166: [_field("query", "Table keywords")],
    168: [_field("code_commune", "Municipality code", "slug"), _field("code_parametre", "Water parameter code", "slug")],
    175: [_choice("lang", "Language", "en de")],
    177: [_field("waters", "Waterway", "slug", hint="For example, RHEIN or MAIN.")],
    185: [_field("size_min", "Minimum magnitude", "number", min=-5, max=10, optional=True),
          _field("size_max", "Maximum magnitude", "number", min=-5, max=10, optional=True)],
    187: [_field("table", "Table filename (.px)", "identifier", path=7)],
    189: [_field("dataset", "Dataset code", "slug", path=3)],
    191: [_field("minmag", "Minimum magnitude", "number", min=-5, max=10),
          _field("maxmag", "Maximum magnitude", "number", min=-5, max=10)],
    197: [_field("fdate", "Rate date (DD.MM.YYYY)")],
    202: [_choice("tp", "Rate type", "EU LT"), _field("dt", "Rate date", "date")],
    203: [_field("station", "Station code", "slug", path=2)],
    205: [_field("flow", "Dataflow ID", "identifier", path=3, hint="Use all for the catalogue.")],
    208: [_field("date", "Rate date (DD.MM.YYYY)")],
    220: [_choice("locale", "Locale", "no en")],
    221: [_choice("lang", "Language", "en no"), _field("query", "Table keywords", optional=True)],
    224: [_integer("variable", "Variable ID", 1, 99999999, path=4)],
    226: [_field("series_ids", "Series ID", "slug"), _choice("lang", "Language", "PT EN")],
    242: [_choice("type", "Series", "SI EU"), _integer("date", "Year", 1991, 2099)],
    243: [_field("table", "Table filename (.px)", "identifier", path=5)],
    244: [_field("issue", "Bulletin date (YYYYMMDD)", "compact", path=4)],
    245: [_field("province", "Province code", "enum", values=[f"{i:02d}" for i in range(1, 53)], path=4)],
    246: [_integer("table", "Table ID", 1, 99999999, path=4), _integer("nult", "Latest periods", 1, 10)],
    248: [_field("start_date", "Start (YYYY-MM-DDThh:mm)"), _field("end_date", "End (YYYY-MM-DDThh:mm)")],
    249: [_field("series", "Series ID", "slug")],
    250: [_choice("parameter", "Measurement", "4.json 3.json 2.json 1.json",
                  path=4, hint="4 gives temperature, 3 water level, 2 quarter-hour flow and 1 daily flow."),
          _choice("measuringStations", "Station group", "ALL CORE ADDITIONAL", optional=True)],
    252: [_field("doktyp", "Document type", "slug"), _integer("nr", "Document number", 1, 999999),
          _field("rm", "Session (YYYY/YY)")],
    253: [_field("series", "Series ID", "slug", path=4)],
    255: [_choice("lang", "Language", "en sv"), _field("query", "Table keywords", optional=True)],
    259: [_field("collection", "STAC collection ID", "identifier", path=4)],
    260: [_field("table", "Table filename (.px)", "identifier", path=4)],
    261: [_integer("stop", "Bus stop ID", 1, 99999999, path=3)],
    267: [_field("searchText", "Constituency name", optional=True)],
    263: [_field("start", "Start date (YYYYMMDD)", "compact"),
          _field("end", "End date (YYYYMMDD)", "compact"),
          _choice("valcode", "Currency", "usd eur gbp chf cad pln jpy cny"),
          _choice("order", "Date order", "asc desc")],
    269: [_field("manuscript", "Manuscript ID", "identifier", path=1)],
    324: [_choice("mode", "Transport mode", "tube overground dlr tram", path=2)],
    338: [_integer("page", "Page", 1, 1000, optional=True)],
    339: [_choice("industry", "Industry", "all banking energy", path=2)],
    345: [_field("notice", "Contract notice ID", "slug", path=2)],
    367: [_integer("category", "Category", 1, 99), _field("region", "Region code", "slug")],
    383: [_field("id", "Dataset name or ID", "slug")],
    411: [_field("flow", "Dataflow ID", "identifier", path=4, hint="Use all for the catalogue.")],
}

_PAGE_SIZES = {
    "limit", "$top", "rows", "size", "page_size", "pageSize", "per_page", "_pageSize",
    "page[size]", "page-size", "maxItems", "take", "resultRecordCount",
}
_TERMS = {
    "q": "Search term", "text": "Search term", "Suchworte": "Keywords",
    "queryString": "Address", "searchText": "Search term", "taxon_name": "Scientific name",
}


def _fields(i, url):
    fields = [f.copy() for f in _INPUTS.get(i, ())]
    defined = {f["key"] for f in fields}
    if i in (195, 412):
        fields.append(_choice("detail", "Metadata detail", "allstubs referencestubs", optional=True))
    if i in (116, 118, 119, 120):
        fields.append(_field("bbox", "Bounds (west,south,east,north)", "bbox", optional=True))
    if i in (116, 119):
        fields.extend([_field("stationId", "Station ID", "slug", optional=True),
                       _field("parameterId", "Parameter ID", "slug", optional=True)])
    if i in (109, 113, 179, 199, 214):
        fields.append(_integer("offset", "Rows to skip", 0, 10000, optional=True))
    for key, value in parse_qsl(urlsplit(url).query):
        if key in defined:
            continue
        if key in _PAGE_SIZES:
            fields.append(_integer(key, "Rows", 1, 10 if key == "resultRecordCount" else 50))
        elif key in ("offset", "skip") or (key == "start" and value.isdigit()):
            fields.append(_integer(key, "Rows to skip", 0, 10000))
        elif key in ("page", "page[number]", "pageNumber", "_page"):
            fields.append(_integer(key, "Page", 0 if value == "0" else 1, 1000))
        elif key in ("startPeriod", "endPeriod"):
            fields.append(_field(key, "Start date" if key == "startPeriod" else "End date", "date"))
        elif key in _TERMS:
            fields.append(_field(key, _TERMS[key]))
    return fields


def directory_route(r):
    """Return a single concrete plan or None. Only select previously reviewed sources."""
    i = _id(r)
    if (r.get("family") != "directory" or r.get("access") != "No key" or
            r.get("method") != "GET" or r.get("review") in ("Failed check", "No confirmed call") or
            i not in _REVIEWED or _REVIEWED[i] != r.get("url")):
        return None
    url, evidence = _SAMPLES.get(i, (_REVIEWED[i], "Public GET example in the provider directory"))
    if i in _QUERIES:
        url += ("&" if "?" in url else "?") + _QUERIES[i]
        evidence = "Directory endpoint with provider query parameters"
    if i in _SPARQL:
        evidence = "Fixed public read query from the provider example"
    return {"url": url, "format": _format(i), "fields": _fields(i, url),
            "headers": _headers(i), "evidence": evidence}
