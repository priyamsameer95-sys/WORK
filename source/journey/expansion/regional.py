"""Curated regional services. One request example per service. Rebuild with python3 regional.py."""
import gzip,json
from pathlib import Path

def records():
    def api(key,name,country,by,topic,why,docs,example,inputs,outputs,auth='No key',spec='',method='GET'):
        return dict(id=key,name=name,country=country,provider=by,topic=topic,description=why,
                    docs=docs,source=spec or docs,url=example,inputs=inputs,outputs=outputs,
                    auth=auth,method=method,spec=spec,license='',updated='')
    yield api('za-municipal-money','Municipal Money','South Africa','National Treasury of South Africa','finance',
        'Compare municipal revenue, cash flow and spending. Check the audit status before comparing figures.',
        'https://municipaldata.treasury.gov.za/docs','https://municipaldata.treasury.gov.za/api/cubes',
        'No parameters for the index. Choose a cube name from the response for the next query.',
        'JSON with cube names, labels and descriptions. Cube queries expose municipal financial observations.')
    host='https://ocds-api.etenders.gov.za'
    yield api('za-etenders','eTenders procurement releases','South Africa','National Treasury of South Africa','government',
        'Follow government tenders from publication to award with the Open Contracting Data Standard.',
        host+'/index.html',host+'/api/OCDSReleases?PageNumber=1&PageSize=2',
        'PageNumber and PageSize control pagination. Optional dateFrom and dateTo filter releases.',
        'OCDS release packages with identifiers and details such as buyer, tender, award and contract when published.',
        auth='',spec=host+'/swagger/v1/swagger.json')
    yield api('ar-georef','Georef geographic search','Argentina','Dirección de Datos Abiertos','geography',
        'Standardize Argentine place names or find province identifiers for a map.',
        'https://datosgobar.github.io/georef-ux/','https://apis.datos.gob.ar/georef/api/v2.1/provincias?max=2',
        'Use max to cap results and nombre to search by province name.',
        'JSON with province IDs, names, centroid coordinates and result counts.')
    yield api('ar-series','Argentina time series','Argentina','Datos Argentina','statistics',
        'Compare economic indicators over time and examine price indices by category.',
        'https://datosgobar.github.io/series-tiempo-ar-api/additional-parameters/',
        'https://apis.datos.gob.ar/series/api/series/?ids=103.1_I2N_2016_M_15&limit=2',
        'Use ids for up to 40 comma-separated series IDs. Set limit to restrict rows.',
        'JSON with dated values, total count and metadata including frequency and date range.')
    yield api('ar-presupuesto','Presupuesto Abierto national budget','Argentina','Ministerio de Economía','finance',
        'Explore resources and expenditure across the Argentine national budget.',
        'https://www.presupuestoabierto.gob.ar/api/','https://www.presupuestoabierto.gob.ar/api/v1/credito',
        'Register for an access token and select the columns and filters for the budget query.',
        'Budget allocations and spending by the selected dimensions.',auth='Registration and access token required',method='')
    host='https://adm.senado.gov.br/adm-dadosabertos'
    yield api('br-senado-admin','Federal Senate expenses and administration','Brazil','Senado Federal','government',
        'Track annual Senate expense reimbursements or examine purchasing records.',
        host+'/swagger-ui/index.html',host+'/api/v1/senadores/despesas_ceaps/2024',
        'Use a four-digit year as the final path segment. Append /csv for CSV output.',
        'An array of CEAPS expense records across senators for the year. JSON is the default.',spec=host+'/v3/api-docs')
    host='https://api.portaldatransparencia.gov.br'
    yield api('br-transparencia','Federal transparency portal','Brazil','Controladoria-Geral da União','government',
        'Explore federal government spending, travel and procurement in Brazil.',
        host+'/swagger-ui/index.html',host+'/api-de-dados/viagens',
        'For trips supply departure and return ranges in DD/MM/YYYY format, agency code and page. Keep the interval within one month.',
        'Official travel records within the requested agency and period.',auth='Authorization required',spec=host+'/v3/api-docs')
    yield api('pe-bcrpdata','BCRPData economic time series','Peru','Banco Central de Reserva del Perú','economy',
        'Retrieve Peruvian price indices and other economic statistics. The example uses a discontinued historical Lima series.',
        'https://estadisticas.bcrp.gob.pe/estadisticas/series/documentos/bcrpdataguiadeuso.pdf#page=8',
        'https://estadisticas.bcrp.gob.pe/estadisticas/series/api/PN01288PM/json/2023-1/2023-2',
        'Supply one to ten same-frequency series codes separated by hyphens. Optional path fields set format, first period, last period and language.',
        'JSON with series labels and values grouped by period.')
    yield api('cl-mercado-publico','Mercado Público tenders and purchase orders','Chile','ChileCompra','government',
        'Look up a government tender or find details about a public purchase order.',
        'https://api.mercadopublico.cl/documentos/Documentaci%C3%B3n%20API%20Mercado%20Publico%20-%20Licitaciones.pdf',
        'https://api.mercadopublico.cl/servicios/v1/publico/licitaciones.json',
        'Pass the provider-issued ticket and use codigo for the tender identifier.',
        'Tender details and status in JSON.',auth='Access ticket required')

if __name__=='__main__':
    rows=list(records())
    for key in ('id','name','docs','url'):
        assert len({r[key] for r in rows})==len(rows)
    assert all(isinstance(v,str) for r in rows for v in r.values())
    Path(__file__).with_suffix('.jsonl.gz').write_bytes(gzip.compress(b''.join((json.dumps(r,ensure_ascii=False)+'\n').encode() for r in rows),mtime=0))
    print(len(rows),'regional public API records')
