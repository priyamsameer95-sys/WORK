"""Build anonymous GET examples for reviewed French public registry services.

This module only consumes catalog records during a build. New origins and service
types require review here. Never feed a user-provided URL into registry_route.
"""
from copy import deepcopy
import re
from urllib.parse import urlsplit


# The registry's "open" classification can describe an open subscription
# process. These services need provider-side access or a different client.
registry_exceptions = {
    "fr-698ee52765346090": "ORPHAcode declares an API key on its data endpoints.",
    "fr-124e830c95a82b87": "Impact CO2 declares an API key on its data endpoints.",
    "fr-5f04e5d33d709fd1": "Géoplateforme usage statistics require an authenticated user.",
    "fr-20fe2e677e390651": "The Corsica catalog specification declares an API key or a login cookie.",
    "fr-8d572c71d14272b2": "BDNB Expert requires a subscription key. Use BDNB Open for public reads.",
    "fr-a17761843a4540f2": "Geod’air requires prior registration with the provider.",
    "fr-6ac68527103b3a87": "Aides Territoires uses a provider-issued token.",
    "fr-2bfee4c32c18e411": "The listed INSEE BDM specification describes OAuth access. Check the current provider portal.",
    "fr-e120c2023e6ea8c3": "CVEC checks use a private attestation code or a bearer token.",
    "fr-b7e2acc12e0744c3": "Use the exam provider’s own service for candidate records.",
    "fr-065675b6e259c5a8": "Prefilling an application creates a record and requires the provider’s workflow.",
    "fr-516068497a3d60da": "Camino uses GraphQL queries. Use its dedicated console.",
    "fr-186fc9fb2fefa786": "Gallica search uses structured SRU queries. Use the provider’s search interface.",
    "fr-f493fa2372ae7c9b": "Use the BnF query editor for SPARQL.",
    "fr-494aab0a3c219dcc": "The SIRI service requires a transport client on a nonstandard port.",
    "fr-dfda95e9e69fa527": "This GTFS feed is binary and lists an HTTP-only endpoint.",
    "fr-900ddc1b03224ae0": "GTFS Realtime feeds need a binary transit decoder.",
    "fr-eca9b488b1361865": "GTFS Realtime feeds need a binary transit decoder.",
    "fr-403a2ef74364d6c4": "Municipal logos require an image preview.",
    "fr-e8f07d79ae8fbf98": "The cadastral API bundles geographic files for download.",
    "fr-643351a01e88ce80": "This Carto search requires a source and a structured geometry.",
    "fr-7f9c232f55ba18da": "Carto RPG requires a structured geometry and survey year.",
    "fr-c01940e7746bb7c1": "Thesis files require a document viewer and may have access restrictions.",
    "fr-359b687fa258b723": "Thesis files require a document viewer and may have access restrictions.",
}

# These listings link to France Travail product pages. Check each OAuth client
# grant at the developer portal instead of collecting credentials in the app.
for _id in (
    "fr-1a32f6620e728eb3", "fr-560d022af4a059b4", "fr-550bb8b8c8e6f3b8",
    "fr-3900caae64462e6b", "fr-787ab02d74a03079", "fr-1fd7f17efdc9ae36",
    "fr-043d6ffdd5e008dd", "fr-5d67e67ed9ebfc3e", "fr-7735f6ac0e39e161",
):
    registry_exceptions[_id] = "Check OAuth client access in France Travail’s developer portal."


def _int(key, label, low, high):
    return dict(key=key, label=label, type="integer", min=low, max=high)


def _text(key, label, optional=False):
    field = dict(key=key, label=label, type="text")
    if optional:
        field["optional"] = True
    return field


def _get(url, evidence, *fields, fmt="json"):
    return dict(url=url, format=fmt, fields=list(fields), evidence=evidence)


# Only hosts from the reviewed public catalog snapshot. Dataset IDs are
# immutable path components, even when users edit the free-text search.
_DATA_FAIR = frozenset("""
data.ademe.fr data.bretagne-environnement.fr data.corsica data.grandpoitiers.fr
data.laposte.fr datarmor.cotesdarmor.fr opendata.agenceore.fr
opendata.agglo-saintes.fr opendata.sqy.fr
""".split())


def _data_fair(r, base, block):
    endpoint = base + "/lines"
    for ref in r.get("spec_ids", ()):
        for op in block(ref).get("ops", ()):
            if (op.get("method") != "GET" or op.get("url_template") != endpoint
                    or op.get("security") or op.get("deprecated")):
                continue
            params = op.get("parameters", ())
            if any(not isinstance(p, dict) or p.get("required") for p in params):
                continue
            fields = {p.get("name") for p in params if p.get("in") == "query"}
            if {"size", "page", "q"} <= fields:
                return _get(endpoint + "?size=3&page=1", "Data Fair OpenAPI · Dataset rows",
                            _int("size", "Rows per page", 1, 50),
                            _int("page", "Page", 1, 200),
                            _text("q", "Search within this dataset", optional=True))


_EXPLORE = frozenset("""
anglet-opendatapaysbasque.opendatasoft.com api-lannuaire.service-public.gouv.fr
boamp-datadila.opendatasoft.com bodacc-datadila.opendatasoft.com
boulognebillancourt-seineouest.opendatasoft.com chaville-seineouest.opendatasoft.com
data-essentiel.atih.sante.fr data.agglo-carene.fr data.agglo-montargoise.fr data.ameli.fr
data.ampmetropole.fr data.angers.fr data.bourgesplus.fr data.bretagne.bzh data.caf.fr
data.cannes.fr data.capatlantique.fr data.cc-autourdechenonceaux.fr
data.centrevaldeloire.fr data.chateauroux-metropole.fr data.dares.travail-emploi.gouv.fr
data.drees.solidarites-sante.gouv.fr data.economie.gouv.fr data.education.gouv.fr
data.enseignementsup-recherche.gouv.fr data.evrycourcouronnes.fr data.fleurysurorne.fr
data.gers.fr data.grandparissud.fr data.haute-garonne.fr data.idelis.fr
data.iledefrance-mobilites.fr data.iledefrance.fr data.issy.com data.lamayenne.fr
data.laregion.fr data.loire-atlantique.fr data.maine-et-loire.fr data.metropole-dijon.fr
data.metropole-rouen-normandie.fr data.meudon.fr data.mulhouse-alsace.fr
data.nantesmetropole.fr data.normandie.education.gouv.fr data.ofgl.fr
data.orleans-metropole.fr data.paysdelaloire.fr data.ratp.fr data.regionreunion.com
data.rennesmetropole.fr data.saintnazaireagglo.fr data.sarthe.fr data.seineouest.fr
data.seinesaintdenis.fr data.sicoval.fr data.strasbourg.eu data.toulouse-metropole.fr
data.tours-metropole.fr data.unedic.org data.villedavray.fr datahub.bordeaux-metropole.fr
datavaccin-covid.ameli.fr enseignement-agricole.opendatasoft.com equipements.sports.gouv.fr
gpseo.opendatasoft.com journal-officiel-datadila.opendatasoft.com odre.opendatasoft.com
open.urssaf.fr opendata.afd.fr opendata.aude.fr opendata.caissedesdepots.fr
opendata.cc-coeurdefrance.fr opendata.clermontmetropole.eu opendata.datainfogreffe.fr
opendata.doubs.fr opendata.grdf.fr opendata.ha-py.fr opendata.hauts-de-seine.fr
opendata.isere.fr opendata.paris.fr opendata.plus.transformation.gouv.fr
porto-vecchio.opendatasoft.com ressources.data.sncf.com saint-louis-agglo.opendatasoft.com
sevres-seineouest.opendatasoft.com twisto-caen.opendatasoft.com
vanves-seineouest.opendatasoft.com www.data.grandchambord.fr www.herault-data.fr
www.info-financiere.gouv.fr www.opendata56.fr zabal-agriculture.opendata-paysbasque.fr
""".split())


_EXPLORE_DATASETS = {
    # These providers link to a general documentation page in the registry.
    # Each dataset can be looked up at <origin>/explore/dataset/<id>/api/.
    "fr-4dddaaa884fcb860": "api-lannuaire-administration",
    "fr-139547171701b485": "fr-en-calendrier-scolaire",
    "fr-c8225c524ee2587e": "prix-controle-technique",
}


def _explore(r, origin):
    # Explore's shared Swagger includes an API key scheme even on public
    # portals. The public v2.1 GET endpoints allow anonymous reads of public
    # datasets. https://help.opendatasoft.com/apis/ods-explore-v2/explore_v2.1.html
    # Keep the provider's origin, including for deprecated v2 registry URLs.
    base = origin + "/api/explore/v2.1/catalog/datasets"
    match = re.fullmatch(re.escape(origin) + r"/explore/dataset/([a-zA-Z0-9_-]+)/(?:information|api)/?",
                         r.get("docs_url", ""))
    dataset = match.group(1) if match else _EXPLORE_DATASETS.get(r.get("service_id"))
    if dataset:
        base += "/" + dataset + "/records"
    kind = "Dataset rows" if dataset else "Public dataset catalog"
    return _get(base + "?limit=3&offset=0", "Explore v2.1 · " + kind,
                _int("limit", "Rows" if dataset else "Datasets", 1, 50),
                _int("offset", "Skip", 0, 9950))


# Read-only OGC metadata. Never request a full raster, feature dump or file.
_OGC = {
    "https://data.geopf.fr/wmts": "WMTS",
    "https://data.geopf.fr/wms-r": "WMS",
    "https://data.geopf.fr/wms-v/ows": "WMS",
    "https://data.geopf.fr/wfs/ows": "WFS",
    "https://data.geopf.fr/csw": "CSW",
    "https://www.geocatalogue.fr/geonetwork/7246a501-deb9-4f23-87b3-6fbd6d7ee5ce/fre/csw": "CSW",
    "https://geolittoral-data.cerema.fr/server/services/flux_ogc/Geolittoral_WMS/MapServer/WMSServer": "WMS",
    "https://services.data.shom.fr/INSPIRE/wms/r": "WMS",
    "https://services.data.shom.fr/INSPIRE/wms/v": "WMS",
}


def _capabilities(r, base):
    service = _OGC.get(base)
    if base == "https://services.sandre.eaufrance.fr/geo/odp":
        for kind in ("WMS", "WFS"):
            if "(" + kind + ")" in r.get("service", ""):
                service = kind
    if re.fullmatch(r"https://(?:mapsref\.brgm\.fr/wxs/georisques/(?:di_[a-z]{3}_2013|seveso)"
                    r"|georisques\.gouv\.fr/services/di_[a-z]{3}_2020)", base):
        if r.get("spec_url") == base + "?service=WMS&request=GetCapabilities&version=1.3.0":
            service = "WMS"
    if service:
        version = {"WMS": "1.3.0", "WFS": "2.0.0", "WMTS": "1.0.0", "CSW": "2.0.2"}[service]
        return _get(f"{base}?service={service}&request=GetCapabilities&version={version}",
                    f"{service} · Service capabilities (metadata)", fmt="xml")


def registry_route(r, block):
    """Return one bounded anonymous read, or None for unreviewed services."""
    if (r.get("family"), r.get("source_key"), r.get("access")) != ("registry", "fr", "open"):
        return None
    key = r.get("service_id")
    if key in registry_exceptions:
        return None
    base = (r.get("url") or "").rstrip("?/")
    if key in _NAMED:
        # Disambiguate products sharing the same root, or roots available
        # only in the provider's OpenAPI document.
        expected, route = _NAMED[key]
        return deepcopy(route) if base == expected else None
    if base in _PUBLIC:
        return deepcopy(_PUBLIC[base])
    parts = urlsplit(base)
    if parts.scheme != "https" or parts.query or parts.fragment:
        return None
    if parts.netloc in _DATA_FAIR and re.fullmatch(
            r"/data-fair/api/v1/datasets/[a-zA-Z0-9_()'-][a-zA-Z0-9_.()'-]*", parts.path):
        return _data_fair(r, base, block)
    if parts.netloc in _EXPLORE and (parts.path in ("/api/explore/v2", "/api/explore/v2.0",
                                                    "/api/explore/v2.1")
                                      or base == "https://data.education.gouv.fr/api/v2"):
        return _explore(r, "https://" + parts.netloc)
    return _capabilities(r, base)


def _choice(key, label, *values):
    return dict(key=key, label=label, type="enum", values=list(values))


def _coords():
    return (dict(key="lat", label="Latitude", type="number", min=-90, max=90),
            dict(key="lon", label="Longitude", type="number", min=-180, max=180))


def _limit(key="limit", high=50):
    return _int(key, "Results", 1, high)


def _page():
    return _int("page", "Page", 1, 100)


def _offset(key="offset"):
    return _int(key, "Skip", 0, 1000)


# Reviewed GET operations with paths, input names and outputs from the
# provider's specification. Keep query defaults together with their controls.
_PUBLIC = {}


def _public(base, path, evidence, *fields):
    _PUBLIC[base] = _get(base + path, evidence, *fields)


_public("https://api.insee.fr/melodi", "/catalog/ids", "Melodi OpenAPI · Dataset identifiers")
_public("https://apicarto.ign.fr/api/nature", "/rnc?_limit=3&_start=0",
        "API Carto · Nature reserves", _limit("_limit", 5), _offset("_start"))
_public("https://apicarto.ign.fr/api/cadastre", "/commune?code_dep=75&_limit=1&_start=0",
        "API Carto · Cadastral municipalities",
        _text("code_dep", "Department code"), _limit("_limit", 3), _offset("_start"))
_public("https://apicarto.ign.fr/api/gpu", "/municipality?insee=75056",
        "API Carto · Municipality planning rules", _text("insee", "INSEE municipality code"))
_public("https://apicarto.ign.fr/api/codes-postaux", "/communes/75001",
        "API Carto · Municipalities by postal code",
        dict(_int("codePostal", "Postal code", 1000, 99999), path=3))
_public("https://apicarto.ign.fr/api/limites-administratives",
        "/commune?lon=2.35&lat=48.85&_limit=1",
        "API Carto · Municipal boundaries at a point", *_coords(), _limit("_limit", 3))
_public("https://france-chaleur-urbaine.beta.gouv.fr/api", "/v1/eligibility?lat=48.85&lon=2.35",
        "France Chaleur Urbaine · District heating coverage", *_coords())
_public("https://api.fr.openfisca.org/latest", "/entities", "OpenFisca · Entity definitions")
_PUBLIC["https://www.idref.fr"] = _get(
    "https://www.idref.fr/027182800.xml", "IdRef · Authority record", fmt="xml")
_public("https://www.sudoc.fr", "/services/isbn2ppn/9782070360024?format=text%2Fjson",
        "Sudoc · Bibliographic identifiers",
        dict(_int("ISBN", "ISBN-13", 1000000000000, 9999999999999), path=2))
_public("https://data.geopf.fr/geocodage", "/search?q=Paris&limit=3",
        "Géoplateforme · Geocoding", _text("q", "Place or address"), _limit(high=15))
_public("https://recherche-entreprises.api.gouv.fr", "/search?q=mairie&page=1&per_page=3",
        "Recherche d’Entreprises · Organization search", _text("q", "Organization"),
        _page(), _limit("per_page", 25))
_public("https://opendata.agencebio.org", "/api/gouv/operateurs/?q=ferme&nb=3&debut=0",
        "Agence Bio · Organic operators", _text("q", "Search"), _limit("nb"), _offset("debut"))
_public("https://geo.api.gouv.fr", "/communes?codePostal=75001",
        "Découpage administratif · Municipalities", _text("codePostal", "Postal code"))
_public("https://georisques.gouv.fr/api/v1", "/gaspar/catnat?code_insee=30007&page_size=3",
        "Géorisques v1 · Natural disaster declarations",
        _text("code_insee", "INSEE municipality code"), _limit("page_size", 20))
_public("https://eclaire-api.sante.gouv.fr", "/api/statistics", "ECLAIRE · Study statistics")
_public("https://www.data.gouv.fr/api/1", "/datasets/?q=climat&page=1&page_size=3",
        "data.gouv.fr · Public dataset catalog",
        _text("q", "Search"), _page(), _limit("page_size", 20))
_public("https://tabular-api.data.gouv.fr/api",
        "/resources/1c5075ec-7ce1-49cb-ab89-94f507812daf/data/?page=1&page_size=3",
        "data.gouv.fr · Film releases example", _page(), _limit("page_size"))
_public("https://plateforme.adresse.data.gouv.fr/api-fantoir", "/communes/54084",
        "FANTOIR · Municipality", dict(_int("code", "INSEE municipality code", 1000, 99999), path=2))
_public("https://calendrier.api.gouv.fr/jours-feries", "/metropole/2026.json",
        "Jours fériés · Public holidays",
        dict(_choice("zone", "Region", "metropole", "alsace-moselle", "guadeloupe", "guyane",
                     "martinique", "mayotte", "la-reunion"), path=1))
_public("https://api.gbfs.ecovelo.mobi/choletbus/gbfs.json", "", "Choletbus · GBFS feed catalog")
_public("https://data.geopf.fr/recherche/api/indexes", "?page=1&size=3",
        "Géoplateforme · Search indexes", _page(), _limit("size"))
_public("https://plateforme-bal.adresse.data.gouv.fr/api-signalement", "/sources",
        "Signalement · Public reporting sources")
_public("https://plateforme-bal.adresse.data.gouv.fr/api-depot",
        "/communes/75056/current-revision?ancienneCommuneAllowed=false",
        "Dépôt · Current public revision",
        dict(_int("codeCommune", "INSEE municipality code", 1000, 99999), path=2),
        _choice("ancienneCommuneAllowed", "Include former municipalities", "true", "false"))

# Provider documentation for services where local API descriptions are incomplete.
# https://rnb-fr.gitbook.io/documentation/api-et-outils/api-batiments
_public("https://rnb-api.beta.gouv.fr",
        "/api/alpha/ogc/collections/buildings/items?insee_code=75056&limit=3",
        "RNB · Buildings in a municipality", _text("insee_code", "INSEE municipality code"),
        _limit(high=20))
# https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/
_public("https://data.geopf.fr/altimetrie",
        "/1.0/calcul/alti/rest/elevation.json?lon=1.48&lat=43.54&resource=ign_rge_alti_wld",
        "Géoplateforme · Elevation at a point", *_coords())
_public("https://data.geopf.fr/navigation",
        "/itineraire?resource=bdtopo-osrm&start=2.337306,48.849319&end=2.367776,48.852891"
        "&profile=car&optimization=fastest&getSteps=false",
        "Géoplateforme · Route between points",
        _text("start", "Start (longitude, latitude)"), _text("end", "End (longitude, latitude)"),
        _choice("profile", "Travel mode", "car", "pedestrian"))
_public("https://data.geopf.fr/navigation/isochrone",
        "?resource=bdtopo-valhalla&point=2.416679,48.86116&direction=departure"
        "&costType=distance&costValue=500&profile=pedestrian&distanceUnit=meter",
        "Géoplateforme · Area within walking distance",
        _text("point", "Point (longitude, latitude)"), _int("costValue", "Distance (m)", 100, 2000))


def _municipalities(origin):
    return _get(origin + "/ref_aln/communes?page=1&per_page=3",
                "Urbanisme OpenAPI · Municipalities", _page(), _limit("per_page", 25))


_NAMED = {
    "fr-0f67dacc7ef7fb19": ("https://gallica.bnf.fr", _get(
        "https://gallica.bnf.fr/services/OAIRecord?ark=bpt6k5738219s",
        "Gallica Document · OAI record", dict(key="ark", type="slug", label="Document ID"), fmt="xml")),
    "fr-ef9c927a46aae576": ("https://theses.fr", _get(
        "https://theses.fr/api/v1/export/xml/2023EHES0014",
        "Thèses · Thesis metadata", dict(key="nnt", type="slug", path=4, label="Thesis ID"), fmt="xml")),
    "fr-5dbff8606f79716a": ("https://api.vigieau.beta.gouv.fr", _get(
        "https://api.vigieau.gouv.fr/api/zones?lon=3.16265&lat=43.37829&zoneType=SUP",
        "VigiEau · Water restrictions", *_coords(),
        _choice("zoneType", "Water type", "SUP", "SOU", "AEP"))),
    "fr-1a78a7ddf6d23470": ("https://gallica.bnf.fr", _get(
        "https://gallica.bnf.fr/iiif/ark:/12148/btv1b90017179/f15/info.json",
        "Gallica IIIF · Image metadata")),
    "fr-79d32ac1c93ccd1f": ("https://theses.fr", _get(
        "https://theses.fr/api/v1/theses/recherche/?q=eau&debut=0&nombre=3",
        "Thèses · Thesis search", _text("q", "Search"), _offset("debut"), _limit("nombre", 10))),
    "fr-a54c9d5333baf1a0": ("", _municipalities("https://api-aln.datahub.din.developpement-durable.gouv.fr")),
    "fr-e30ecf6bb062c4b2": ("https://api-sudocuh.datahub.din.developpement-durable.gouv.fr",
                            _municipalities("https://api-sudocuh.datahub.din.developpement-durable.gouv.fr")),
    "fr-b80d6ecb4d4e89d1": ("", _get(
        "https://data.geopf.fr/geocodage/completion/?text=Paris&maximumResponses=3",
        "Géoplateforme · Address autocomplete", _text("text", "Address"), _limit("maximumResponses", 10))),
    "fr-4b609b0909b3bf8e": ("", _get(
        "https://data.geopf.fr/tms/1.0.0/PLAN.OSM/metadata.json",
        "Géoplateforme · Vector tile layer metadata")),
    "fr-f946b2fc21fea084": ("https://api.bdnb.io/v1/bdnb", _get(
        "https://api.bdnb.io/v1/bdnb/donnees/adresse?limit=3&offset=0",
        "BDNB Open · Address data", _limit(), _offset())),
    "fr-127d66a433fec866": ("https://portail-api.montpellier.fr", _get(
        "https://portail-api-data.montpellier.fr/ngsi-ld/v1/entities?type=BikeHireDockingStation&limit=3",
        "Montpellier OpenAPI · Public amenities", _limit(high=20),
        _choice("type", "Entity type", "BikeHireDockingStation", "EcoCounter", "WasteContainer",
                "OffStreetParking"))),
}
