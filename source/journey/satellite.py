"""Curated import from the 40 PDF links, grouped by service and product.
IDs in the source register are stable even when the publisher changes its URL.
"""
from pathlib import Path
import json
root = Path(__file__).resolve().parent
source = "source/journey/satellite-links.json"
sha256 = "39f57adc540da09bab228d3fbccfff862315ec11ea895dcf09badf38b4f172a7"
links = {int(i):v for i,v in json.loads((root/'satellite-links.json').read_text()).items()}
assert len(links)==40 and len(set(links.values()))==31
# Numbering refers to the link annotations in the supplied PDF in reading order.
refs = {
  1:"Patna vegetation · March to June",2:"France vegetation",3:"Bihar water loss",4:"ORNL web service",
  5:"South Asia CSV",6:"Europe CSV",7:"Australia and New Zealand CSV",8:"FIRMS data guide",
  9:"Sentinel-2 scenes near Patna",10:"Earth Search",11:"Sentinel band definitions",12:"Copernicus terms",
  13:"WorldCover data access",14:"WorldCover class definitions",15:"Waterbody near Canberra",16:"Waterbody history CSV",
  17:"Landsat cover near Canberra",18:"Waterbody product guide",19:"Sentinel-1 radar scenes",20:"Sentinel-2 scenes under 10% cloud",
  21:"Area statistics guide",22:"Processing quotas",23:"Rainfall file metadata",24:"Cloud mask file metadata",
  25:"Download API guide",26:"MOSDAC data policy",28:"MOD13Q1 bands",29:"NDVI scale and quality flags",
  30:"Patna vegetation · January",37:"Creative Commons attribution",40:"How to compute NDVI"
}
assert {links[i] for i in refs}==set(links.values())
def resources(ids):
    return [[refs[i],links[i]] for i in ids]
services=[]
datasets=[]
def service(sid,title,by,area,why,words,example,docs,fmt,role,params,fields,path,notes,ideas,more,rank):
    services.append(dict(service_id=sid,service=title,publisher=by,area=area,data=why,topic='Satellite data',
      keywords=words+' earth observation satellite data remote sensing उपग्रह',kind='API or feed',family='satellite',
      rank=rank,access='No key',review='Illustrative request',method='GET',url=links[example],docs_url=links[docs],
      source_url=links[docs],format=fmt,route_role=role,parameters=params,fields=fields.split(),data_path=path,
      op_count=0,notes=notes,uses=ideas,resources=resources(more),auth='The example request needs no API key.'))
ornl='NASA ORNL DAAC'
firms='NASA FIRMS'
dea='Geoscience Australia'
cdse='Copernicus Data Space Ecosystem'
isro='ISRO / Space Applications Centre'
ornlwords='MODIS MOD13Q1 MOD16A2GF MOD11A2 MOD17A2HGF MCD12Q1 NDVI EVI greenness Patna Bihar India France vegetation water loss evapotranspiration land cover land temperature carbon uptake agriculture crop plants वनस्पति'
service('sat-ornl','Satellite vegetation and land measurements',ornl,'Global',
  'Get vegetation, surface temperature or water loss for a point. The Patna example shows 16-day greenness readings.',
  ornlwords,1,4,'JSON','Point measurements',
  'Choose a product in the path. Set latitude and longitude in degrees. Dates use A followed by the year and the day of year. Both distance parameters are zero for one pixel.',
  'calendar_date modis_date band data', 'subset',
  'For MOD13Q1, multiply valid raw NDVI by 0.0001 and check pixel reliability for each date. A pixel can span more than one field.',
  ['Compare vegetation near Patna across the growing season.', 'Flag unreliable observations before charting a vegetation index.', 'Compare modelled water loss between two farm regions.'],
  [1,30,2,3,28,29],242)
service('sat-firms','NASA FIRMS heat detections by region',firms,'Multiple regions',
  'Download the last 24 hours of MODIS hotspots for South Asia, Europe or Australia and New Zealand.',
  'wildfire active fires fire hot spots hotspots anomaly thermal MODIS NASA FIRMS India आग Australia New Zealand Europe',5,8,'CSV','Regional CSV file',
  'The file name selects the region and rolling 24-hour window. Use the regional links for other areas.',
  'latitude longitude acq_date acq_time confidence frp','CSV rows',
  'A hot pixel can have several causes. Repeated detections can represent one event. This feed alone cannot confirm a fire.',
  ['Map clusters of heat detections over the past day.', 'Check acquisition times before grouping nearby observations.'],[5,6,7],172)
service('sat-earth-search','Sentinel-2 satellite imagery search','Element 84','Global',
  'Find optical scenes by area and date. Each match links to image bands you can use to calculate NDVI.',
  'Earth Search STAC Sentinel 2 Sentinel2 COG scenes pixels optical surface reflectance Patna Bihar India NDVI clouds images imagery red near infrared land',9,10,'GeoJSON','Scene catalog',
  'Use collections to select the Sentinel-2 collection. The bbox order is west, south, east, north. Set datetime to a UTC interval and limit to the number of matches.',
  'id datetime platform eo:cloud_cover assets','features',
  'The response lists scenes. To measure vegetation, read red and near-infrared assets, apply their scale and offset and mask invalid pixels.',
  ['Build a calendar of Sentinel-2 acquisitions near Patna.', 'Compare vegetation across two clear scenes using the same footprint.'],[9,11,40,12],205)
service('sat-dea-water','Waterbody extent and history in Australia',dea,'Australia',
  'Find a waterbody, its observed wet area and a link to its historical Landsat observations.',
  'Digital Earth Australia WFS water bodies lakes time series Canberra wetlands wet observation surface water satellite',15,18,'GeoJSON','Waterbody features',
  'The WFS request selects a bounding box near Canberra. maxFeatures limits the matches. propertyName selects the fields to return.',
  'uid area_m2 dt_wetobs wet_sa_m2 timeseries','features[].properties',
  'Satellite observations describe surface extent. Water depth and storage volume require other information.',
  ['Compare observed wet area with the mapped footprint.', 'Chart a lake’s water extent from the linked history file.'],[15,16],168)
# Keep the original listing IDs, specifications, requests and guides for providers already present.
def extend(sid,words,items,**kwargs):
    services.append(dict(service_id=sid,keywords='satellite earth observation remote sensing उपग्रह '+words,
                         resources=resources(items),**kwargs))
extend('api-0071','MOSDAC INSAT 3DS rainfall hydro estimator precipitation cloud mask land surface temperature ISRO 3SIMG_L2B_HEM 3SIMG_L2B_CMK 3SIMG_L2B_LST',
       [23,24,25,26],data='Search INSAT file metadata without a key. Downloads require approved credentials.')
extend('api-0136','Sentinel 1 2 Sentinel1 Sentinel2 Sentinel-1 GRD Sentinel-2 L2A STAC Patna India Bihar radar optical imagery images cloud cover',
       [19,20,12],data='Find Sentinel-1 radar and Sentinel-2 optical scenes by location and date. Downloads have separate access rules.')
extend('api-0285','Sentinel Hub area statistics processing units OAuth Copernicus vegetation', [21,22,12])
extend('api-0348','Digital Earth Australia Landsat vegetation fractions bare ground green Canberra WMS fractional cover',
       [17],data='Read green vegetation, dry vegetation and bare ground fractions at a point, or request a rendered map layer.')
byid={r['service_id']:r for r in services}
def dataset(slug,code,title,by,area,desc,api,example,doc,role,fmt,words,more=(),notes='',access='No key',licence='',year=''):
    providerURL=links[doc] if isinstance(doc,int) else doc
    url=links[example] if isinstance(example,int) else example
    ids=[api] if api else []
    auth={'No key':'No API key is needed for this example.', 'No key for index':'Search metadata without a key. Downloads require approval.',
          'Check access':'Check the selected distribution for download requirements.'}[access]
    datasets.append(dict(key='sat-'+slug,code=code,service=title,publisher=by,area=area,topic='Satellite data',
      data=desc,asof=year,access=access,method='GET' if url else '',route_role=role,url=url or '',
      source_url=providerURL,docs_url=providerURL,licence=licence,credential='',notes=notes,auth=auth,format=fmt,
      related_service_ids=ids,keywords='satellite earth observation remote sensing उपग्रह '+words,resources=resources(more)))
    if api:byid[api].setdefault('products',[]).append('sat-'+slug)
dataset('ndvi','MOD13Q1','MODIS vegetation index (NDVI and EVI)',ornl,'Global',
    '16-day vegetation measurements at 250 m. Compare the Patna and France examples with pixel quality flags.',
    'sat-ornl',1,4,'Point measurements','JSON','green greenness Patna Bihar India France MODIS plants agriculture crop vegetation',[1,30,2,28,29],
    'The example uses a strict reliability filter. A raw NDVI of 6141 with reliability 0 becomes 0.6141 after scaling.')
dataset('et','MOD16A2GF','MODIS water loss through evapotranspiration',ornl,'Global',
    'Eight-day model estimates at 500 m. The example selects one pixel in Bihar.',
    'sat-ornl',3,4,'Point measurements','JSON','Bihar India water agriculture evaporation ET model irrigation', [3],
    'This measures estimated loss to the atmosphere. It cannot establish how much irrigation was applied.')
productlist='https://modis.ornl.gov/rst/api/v1/products'
for slug,code,title,desc,words in [
    ('lst','MOD11A2','MODIS land surface temperature','Eight-day land surface temperature and emissivity on a 1 km grid.','day night heat thermal'),
    ('land','MCD12Q1','MODIS annual land cover','Annual land cover classes on a 500 m grid.','classification land use'),
    ('carbon','MOD17A2HGF','MODIS carbon uptake','Gap-filled gross primary productivity estimates every eight days at 500 m.','GPP plant vegetation photosynthesis')]:
    dataset(slug,code,title,ornl,'Global',desc,'sat-ornl','https://modis.ornl.gov/rst/api/v1/'+code+'/bands',4,
            'Band metadata','JSON',words,notes='This URL returns available band names. Use the subset operation with this product code for pixel data.')
for n,slug,area in [(5,'south-asia','South Asia'),(6,'europe','Europe'),(7,'anz','Australia and New Zealand')]:
    dataset(slug,'MODIS-C6.1-'+slug,'MODIS heat detections in '+area,firms,area,
       'Rolling 24-hour CSV with coordinates, detection time, confidence and fire radiative power.',
       'sat-firms',n,8,'Regional CSV file','CSV','active fire fires wildfire hotspots thermal FIRMS '+('India' if n==5 else ''),notes=byid['sat-firms']['notes'])
dataset('s2','sentinel-2-c1-l2a','Sentinel-2 optical images via Earth Search','Element 84','Global',
  'Surface reflectance scenes with links to individual bands. This query covers a small area near Patna.',
  'sat-earth-search',9,10,'Scene catalog','GeoJSON','NDVI Patna Bihar India optical imagery pixels STAC',[11,12,40],byid['sat-earth-search']['notes'])
dataset('worldcover','WorldCover-v200','ESA WorldCover land cover map (2021)','ESA WorldCover','Global',
  'A 10 m map of land cover in 2021, including tree cover, cropland, built-up areas and water.',
  None,None,13,'Download page','GeoTIFF','WorldCover ESA Patna India trees map imagery classes 2021 v200 raster', [14,37],
  'Use the provider’s data access page to choose a tile. This historical map cannot establish current land use or ownership.',
  'Check access','CC BY 4.0. © ESA WorldCover project 2021. Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium.', '2021')
dataset('water','DigitalEarthAustraliaWaterbodies_v3','Australian waterbody outlines and wet area',dea,'Australia',
  'Landsat waterbody features with a last observation date, wet surface area and a history link.',
  'sat-dea-water',15,18,'Waterbody features','GeoJSON','Digital Earth Australia WFS lake Canberra surface water', [16])
dataset('history','r3dp1nxh8_v3','Waterbody observation history near Canberra',dea,'Australia',
  'Time series for one Australian waterbody. Use its identifier to match observations to the mapped feature.',
  'sat-dea-water',16,18,'History CSV','CSV','Digital Earth Australia WFS lake surface water history observations')
dataset('fractions','ga_ls_fc_pc_cyear_3','Landsat vegetation and bare ground fractions',dea,'Australia',
  'Annual ground cover fractions near Canberra. The example selects one 30 m pixel in 2024.',
  'api-0348',17,'https://knowledge.dea.ga.gov.au/data/product/dea-fractional-cover-percentiles-landsat/',
  'Point measurements','GeoJSON','Digital Earth Australia WMS Landsat non green vegetation soil dry fractions',notes='Each cover fraction is a separate median.')
for n,code,title,words in [(19,'sentinel-1-grd','Sentinel-1 radar scenes','SAR radar'),(20,'sentinel-2-l2a','Sentinel-2 optical scenes under 10% cloud cover','optical clouds')]:
    dataset(code,code,title,cdse,'Global','Search scene metadata near Patna for October 2025. Asset access depends on the provider.',
       'api-0136',n,'https://documentation.dataspace.copernicus.eu/APIs/STAC.html','Scene catalog','GeoJSON',
       'Patna India Bihar satellite imagery STAC images '+words,[12,21,22])
for n,code,name,words in [(23,'3SIMG_L2B_HEM','rainfall estimates','hydro estimator rain precipitation'),(24,'3SIMG_L2B_CMK','cloud mask','clouds'),(None,'3SIMG_L2B_LST','land surface temperature','heat thermal LST')]:
    dataset(code.lower(),code,'INSAT-3DS '+name,isro,'India','Look up a file record for '+name+'. Approved credentials are required for downloads.',
       'api-0071',n or 'https://mosdac.gov.in/apios/datasets.json?datasetId='+code+'&count=1',25,'File metadata','JSON',
       'ISRO MOSDAC INSAT 3DS India '+words,[26],'Follow the provider’s reuse policy and cite the DOI.','No key for index')
    if not n:datasets[-1]['resources'].append(['INSAT-3DS product list','https://www.mosdac.gov.in/docs/INSAT-3DS_Operational_Products_V1.pdf#page=8'])
assert len({r['key'] for r in datasets})==len(datasets)
assert {v for r in services+datasets for _,v in r.get('resources',[])} | {r.get(k) for r in services+datasets for k in ['url','docs_url']} >= set(links.values())


play = {
  'sat-ornl': [(1,'Patna · vegetation'), (30,'Patna · cloudy days'), (2,'France · vegetation'), (3,'Bihar · water loss')],
  'sat-earth-search': [(9,'')],
  'sat-dea-water': [(15,'')],
  'api-0136': [(19,'Sentinel-1 · radar'),(20,'Sentinel-2 · optical')],
  'api-0348': [(17,'')]
}
for d in datasets:
    if d['key'] in ('sat-ndvi','sat-worldcover','sat-s2'):d['rank']=1300
byid['sat-ornl']['rank']=1430
byid['sat-earth-search']['rank']=640
for sid,request in play.items():
    r=byid[sid]
    r.update(review='Sample passed')
    if sid=='api-0348':
        r.update(url=links[17],format='GeoJSON',route_role='Point measurements',query=[],
            parameters='Use the WMS layer identifier, observation year and pixel position within the bounding box.',
            data_path='features[].properties.data[].bands',fields=['pv_pc_50','npv_pc_50','bs_pc_50'],
            auth='Anonymous access for this map query. Use the capabilities document to find other layers.')
        r['resources'].append(['WMS capabilities','https://ows.dea.ga.gov.au/?service=WMS&version=1.3.0&request=GetCapabilities'])
    if sid=='api-0136':
        r.update(url=links[19],format='STAC GeoJSON',route_role='Scene catalog',query=[],
            parameters='Choose a collection and UTC interval, then limit matches within a bounding box. The optical example also filters cloud cover.',
            data_path='features',fields=['id','datetime','platform','assets'])
        r['resources'].append(['STAC collections','https://stac.dataspace.copernicus.eu/v1/collections'])
for r in services+datasets:
    r['resources']=[dict(label=t,url=u) for t,u in r.get('resources',[])]
    if r.get('service_id')=='sat-ornl':
        r['resources'].append(dict(label='ORNL product list',url=productlist))
    if r.get('service_id')=='sat-ornl' or r.get('key')=='sat-et':
        r['resources'].append(dict(label='Water loss units and scale',url='https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD16A2GF'))
