"""Classify catalog metadata locally. Evidence is exported, never sent to a service."""
from pathlib import Path
import re, json, unicodedata
from functools import lru_cache
HERE=Path(__file__).resolve().parent
TOPICS=json.loads((HERE/'topics.json').read_text())
def norm(v):
    t=(v or '').lower()
    if not t.isascii():
        t=''.join(c for c in unicodedata.normalize('NFKD',t) if not unicodedata.combining(c))
    return re.sub('[^a-z0-9]+',' ',t).strip()
SOURCE={norm(a):k for k,(label,aliases) in TOPICS.items() for a in [label]+aliases.split('|') if norm(a)}
# The order resolves collisions within the SAME evidence field.
RULES={
 'air':r'air quality|pollu(?:tion|ants?) (?:de l )?air|air pollution|particulates?|particulate matter|qualite (?:de l |d )?air|atmospheriques?|atmo france|aqi|pm ?(?:10|2 5)|uk air|airnow|openaq',
 'water':r'water (?:quality|levels?|tables?|supply|resources?|consumption|bodies|management|flows?|withdrawals?)|ground ?water|borewells?|river(?:s| basin)?|reservoirs?|irrigation|aquifers?|hydrometr\w*|hydrolog\w*|potable|nappes? (?:phreatiques?|souterraines?)|cours d eau|eau[x]? (?:de|potable|souterraine\w*|usees|superficiell\w*)|hubeau|piezomet\w*|usgs water|watersheds?|runoff|waste ?water|sewage|drinking water',
 'hazards':r'flood\w*|wildfires?|bushfires?|emergency|emergencies|seismic|earthquake\w*|accident\w*|cyclones?|disaster\w*|tsunami\w*|catastroph\w*|risques? (?:naturels?|inondation)|inond\w*|incendie\w*|avalanches?|landslides?|georisques|volcan\w*',
 'oceans':r'marine|maritime|oceans?|oceanograph\w*|mer|tide\w*|bathyme\w*|sea levels?|sea temperature|coasts?|coastal|coral reef\w*|sea ice|peche maritime',
 'weather':r'meteo\w*|forecasts? (?:weather|rain\w*)|weather|rainfall|rain|precipitation\w*|temperature\w*|snowfall|humidity|wind speed|wind map|monsoon\w*|lightning|thunderstorms?|noaa|imd|windy',
 'climate':r'climat\w*|drought\w*|greenhouse ga\w*|gaz a effet|global warming|glacier\w*|emission\w*|decarbon\w*|co2|carbon\w*|carbone\w*|ghg|ozone',
 'space':r'espace spatial|space ?(?:station|launch\w*|flight|x)|outer space|nasa|astronom\w*|solar system|planets?|asteroids?|star ?link|satellite imagery|cosmos|satellites?|constellations?|rocket\w*|lunar|moon phase\w*|sunrise|sunset',
 'energy':r'energy|energie\w*|energetique\w*|fuel\w*|carburant\w*|eolien\w*|electricity|electrique\w*|electricite|nuclear power|power (?:plants?|generation|stations?)|photovolta\w*|coal|petroleum|natural gas|oil and gas|lpg|gasoline|diesel|wind farm\w*|renewable\w*|petrol|solar|gaz|dpe',
 'animals':r'animals?|animaux|wildlife|pets?|dogs?|cats?|breeds?|bird\w*|fauna|biodiversite|species|endangered|zoo|wild life|insects?|especes?|faune|ebird',
 'farming':r'farmer\w*|agric\w*|agrar\w*|mandi\w*|hortic\w*|crop\w*|sown|livestock|cultivat\w*|agri|dairy|poultry|hectares?|wheat|paddy|yields?|rabi|kharif|tractors?|fermes?|vignoble\w*|bio agro|organic farming|fertili[sz]ers?|pesticides?|sugarcane|agmarknet|cattle|indian farms?',
 'food':r'foods?|aliments?|nutrition\w*|recipes?|alimentation|repas|cuisines?|menus?|brewer\w*|wines?|restaurants?|boissons?|cantines?|drinks?|foodstuffs|snacks?',
 'environment':r'environment\w*|environnement\w*|biodivers\w*|forests?|forets?|flora|flore|vegetation|trees?|arbres?|wetlands?|parks?|parcs?|ecolog\w*|dechets?|waste|pollution|conservation|recycl\w*|soils?|riverside|sanitation|land ?cover|green spaces?|espaces? verts?|ecosy\w*|botani\w*|wildlands?|sustainab\w*|noise|bruit',
 'travel':r'airports?|aeropor\w*|airlines?|flights?|aviation|aircraft|hotels?|holiday homes?|touris\w*|voyages?|travel|accommodation|vacation\w*|passports?|visas?',
 'transport':r'transports?|transportation|trains?|rail\w*|highways?|roads?|routi\w*|vehicles?|vehicule\w*|voitures?|voiri\w*|traffic|bike\w*|bicycl\w*|buses|bus|autobus|routes? (?:departementales|nationales|cyclables)|stations? de|velos?|cyclable\w*|circulation|mobilit\w*|trafic|metro|tram\w*|ferrovi\w*|parking\w*|stationnement\w*|car parks?|motor\w*|transit|gtfs|pedestrian\w*|crashes|cars?|highway\w*|permis de conduire|bornes? de recharge|deplacements?',
 'health':r'medic\w*|sante|pharma\w*|drug\w*|diseases?|epidem\w*|health\w*|nurses?|mortality|mortalite|births?|deaths?|diagnos\w*|clinics?|hospital\w*|hopita\w*|maladi\w*|cancer\w*|covid\w*|coronavirus|sars|pandemic|infections?|hiv|aids|vacc\w*|surgery|nhs|doctors?|injur\w*|patients?|childbirth|clinique\w*|disabilit\w*|ayush|immuni\w*|tuberculosis|prenatal|anaemia|pmi|malaria|handicap\w*',
 'education':r'student\w*|schoo\w*|college\w*|education\w*|teachers?|learners?|enrol\w*|literacy|classroom\w*|university|universities|universite\w*|ecoles?|scolai\w*|enseignement\w*|etud\w* universitaire\w*|etudiant\w*|eleves?|lyce\w*|diplome\w*|exam\w*|scholarship\w*|educatif\w*|apprentis\w*|formations? professionnelles?|orientation professionnelle|parcoursup|campus|training|admissions?|illiterate|literate',
 'jobs':r'employ\w*|emplois?|travail\w*|job\w*|labou?r|unemploy\w*|chomage|worke\w*|wage\w*|unpaid work|workers?|workforce|work force|vacancies|workplace|careers?|metiers?|salaires?|salar\w*|professions?|occupation\w*|recrui\w*|recrutement|skills?|retraites?|manpower|strikes?',
 'housing':r'propert\w*|housing|houses?|habitat\w*|real estate|logement\w*|fonci\w*|cadastr\w*|parcelles?|land (?:prices?|ownership|records?|registry|parcels?)|loyer\w*|rents?|rentals?|bailleur\w*|batimen\w*|buildings?|immobili\w*|urbanisme|amenagement|renovation|permis de construire|construction|dwellings?|building permits?|land use',
 'population':r'census|population\w*|inhabitants?|d[ée]mograph\w*|recensement|family welfare|marital|married|marriage\w*|mariage\w*|seniors?|age group\w*|gender|men and women|castes?|tribes?|religion\w*|racial|ethnic\w*|migrants?|migration\w*|immigr\w*|refugee\w*|households?|menages?|famille\w*|families|residents?|social protection|children|scheduled caste|poverty|welfare|pension\w*|women|girls?|handicaps?|youth|beneficiar\w*|disadvantaged|benefits?|solidarite\w*|precarite|action sociale|famille|rsa|social care|social services|social security',
 'geography':r'maps?|carto\w*|geocod\w*|geogr\w*|geolo\w*|geospa\w*|geoportail|geom\w*|geodata|gis|sig|postal|postcodes?|codes? postaux|adresses?|addresse?s?|coordonnees|district boundaries|boundaries|locations?|territoires?|topograph\w*|altitudes?|longitude|village directory|decoupage|communes?|geo ?local\w*|latitudes?|itineraire|satellite map|littoral|gis|atlas|pincodes?|localisation|geonames|openstreetmap|regions?|aerial imagery',
 'crypto':r'cryptocurrenc\w*|blockchain|bitcoin|btc|ethereum|crypto|token price\w*|defi|web3|nfts?',
 'finance':r'bank\w*|banque\w*|financial|financ\w*|impots?|tax\w*|bourse|fiscal\w*|budget\w*|budgets?|funds?|loans?|stock (?:price|market)\w*|currenc\w*|exchange rates?|debt|payments?|credit\w*|insurance|assurance\w*|mortgage\w*|invest\w*|revenue|dividends?|forex|bonds?|expenditure|grants?|subventions?|treasury|accountancy|money|vat|customs|hmrc|douanes?|interest rates?|pensions?',
 'economy':r'econom\w*|inflation|gross (?:national|domestic)|gdp|gnp|gni|gva|cpi|price (?:index|indices)|national accounts|income|balances? of payments|productivity|macroeconom\w*|exports?|imports?|trade|revenus?|consumption|consumer price\w*|accounts|inegalite\w*|purchasing power|annual growth',
 'industry':r'industri\w*|manufactur\w*|manufacturing|mining|minerals?|factories|factory|cement|production|infrastructure|engineering|steel|industrialisation|ports?|metal\w*',
 'commerce':r'commerce|retail|shopping|shop\w*|ecommerce|marketplace|products?|ondc|prix|goods|purchases?|e commerce|orders?|ebay|amazon product\w*|lifetime deals',
 'business':r'companies|company|business\w*|entreprise\w*|entrepreneur\w*|organisations?|organizations?|societes?|registre du commerce|etablissements?|company house|companies house|siren\w*|siret|partnership\w*|microentre\w*|startups?|msme|corporate|commercial|traders?|licences?|directors?|supply chain',
 'law':r'statutes?|justice|police|crime\w*|arrest\w*|prisons?|droits?|law\w*|jurisprudence|jurid\w*|legal\w*|criminal\w*|regulation\w*|legisla\w*|courts?|patent\w*|copyright|judgment\w*|judicial|tribun\w*|lois?|decrets?|arretes?|reglement\w*|penal|norme\w*|trademark\w*|regulatory',
 'sports':r'sports?|fitness|sports? fields?|stadium\w*|football|soccer|cricket|athlet\w*|games of|tennis|basketball|sportif\w*|olympi\w*|equipements? sportifs?',
 'music':r'music\w*|musique|concert\w*|songs?|bands?|spotify|instruments? de musique|albums?|lyrics',
 'film':r'cinema\w*|movies?|films?|videos?|television|tv shows?',
 'games':r'games?|gaming|comics?|anime|manga|videogame\w*',
 'books':r'books?|literature|libraries|library|bibliothe\w*|livres?|lecture publique|bibliogr\w*|isbn|dictionar\w*|dictionnaires?|theses',
 'photos':r'photogra\w*|phototheque|photos?|images?',
 'culture':r'arts?|artworks?|culture\w*|musees?|museums?|heritage|patrimoine|archives?|theatre\w*|monuments?|history|histori\w*|festivals?|architecture|galeries?|galleries|expositions?|archeolog\w*',
 'science':r'research|recherche|scientif\w*|science\w*|experiments?|mathemat\w*|physics|chemistry|laborator\w*|laboratoir\w*|publications?|genome|biotech\w*',
 'communications':r'telecom\w*|mobile coverage|connectiv\w*|broadband|email|internet access|teleph\w*|communication\w*|fibre\w*|social media|mobile networks?',
 'security':r'cyber\w*|authent\w*|oauth|security|vulnerabilit\w*|malware|fraud|identity verification|identity management',
 'ai':r'machine learning|speech recognition|natural language|intelligence artificielle|artificial intelligence|generative ai|openai|llm\w*',
 'news':r'news|press releases?|actualites?|newspapers?|journal\w*|presse',
 'government':r'parliament\w*|government\w*|gouvernement\w*|administrati\w*|conseil\w*|national assembly|authorit\w*|state agencies|minister\w*|civil service|local councils?|council\w*|procurement|public services?|public sector|tenders?|marches? publics?|citizens?|committees?|senat\w*|election\w*|elector\w*|votes?|municipal\w*|elus?|politic\w*|benefit\w*|mairies?|assemblee|public safety|defen[sc]e|demarches?|deliberations?',
 'statistics':r'statisti\w*|indicators?|sdmx|statbank|estimates?|ratio|percentage|percent|number of|per capita|annuaire statistique|index of',
 'data':r'portals?|portail\w*|datasets?|data ?sets?|catalog\w*|opendata|data gouv|open data|explore api|metadonnees?|metadata|donnees? ouvertes?',
}
# A single compiled expression makes full-catalog imports cheap. Topic names from
# the publisher are stronger evidence than loose words in a description.
PATTERN=re.compile(r'\b(?:'+'|'.join('(?P<'+k+'>'+v+')' for k,v in RULES.items())+r')\b')
def infer(s):
    hit=PATTERN.search(norm(s))
    return (hit.lastgroup,hit.group(0)) if hit else (None,'')
def api_topic(r):
    raw=r.get('topic') or ''
    mapped=SOURCE.get(norm(raw))
    title=r['service']
    if r['family']=='community' and mapped in ('data','government','science','environment','transport','geography','weather','business','productivity','code','finance','lifestyle','industry','communications','health'):
        specific,word=infer(title)
        if specific and specific in ('water','hazards','air','space','travel','climate','farming','oceans','energy','weather','crypto','security','transport','music','jobs','education','animals','games','sports','books','news','photos','film','food','health') and specific!=mapped:
            return specific,'title',word
    if mapped:return mapped,'source',raw
    if r.get('source_key')=='hub':return 'data','collection','European data catalog'
    for key,val in [('title',title),('tag',raw),('description',r.get('data','')),('publisher',r.get('publisher',''))]:
        k,why=infer(val)
        if k:return k,key,why
    return ('government','collection','Public sector register') if r.get('source_key') in ('fr','uk') else ('data','review','Unmapped source topic')
@lru_cache(maxsize=6000)
def source_rule(topic):
    return SOURCE.get(norm(topic)) or infer(topic)[0]
def dataset_topic(row):
    source,_,title,topic=row[:4]
    if source in ('gho','amrut','imf','ilo'):return {'gho':'health','amrut':'geography','imf':'economy','ilo':'jobs'}[source]
    if source in ('ogd','wb','euro','abs','act','bris','oecd'):
        # Specific measurement terms can outrank coarse department labels.
        for pattern,k in STRONG_DATASET:
            if pattern.search(title):return k
    if topic and topic not in ('All','Statistical series'):
        k=source_rule(topic)
        if k and k!='statistics':return k
    clean=re.sub(r'^(?:(?:district|state|year|region|country|month|season|gender|sector|category|class|block|crop|item|type|zone|institution|city|circle|group|commodity|districts|ut|wise|and|no |number of|total|in|india)[ /_.,-]+)+','',title or '',flags=re.I)
    return infer(clean)[0] or 'statistics'

STRONG_DATASET=[
 (re.compile(p,re.I),t) for p,t in [
 (r'\b(?:ground ?water|water (?:suppl\w*|quality|resource\w*|bodies|levels?|boreholes?|monitor.+station|management)|drinking water|tap connections?|jal jeevan|aquifers?|irrigation|piezometer\w*|river discharge)\b','water'),
 (r'\b(?:air quality|ambient air|particulate matter|air pollution|pm2\.5|aqi)\b','air'),
 (r'\b(?:temperature and rainfall|rainfall|wind speeds?|meteorological|precipitation)\b','weather'),
 (r'\b(?:HMIS|hospital\w*|cancer|mortality|immuni[sz]ation|diabetes|vaccination|health facilities|primary health|maternal health|public health)\b','health'),
 (r'\b(?:population census|ever married|population by |currently married|enumerated population|marital status)\b','population'),
 (r'\b(?:road accidents?|railways?|transportation|rail traffic)\b','transport'),
 (r'\b(?:flooding|earthquakes?|landslides?|floods?|cyclones?|disaster management)\b','hazards'),
 (r'\b(?:school enrolment|enrolment by|student enrolment|teaching staff|dropout rates?|schools by|literacy rates?)\b','education')]]
