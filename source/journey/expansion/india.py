"""Public specifications from Indian digital infrastructure programs.

Rebuild with python3 india.py. One record per API contract, not per network
participant, message, operation, example or version. ONDC is a network, not
a government agency. Its service URLs are determined during onboarding.
"""
from pathlib import Path
import gzip
import json

def records():
    for slug, path, name, topic, description, criteria, result in [
        ('logistics','ONDC-LOG-Specifications','Logistics','transport',
         'Find delivery providers and follow a shipment from pickup to delivery.',
         'pickup and delivery locations, parcel details', 'delivery options, quotes and fulfilment updates'),
        ('mobility','mobility-specification','Mobility','transport',
         'Search for rides and follow a booking through a participant app.',
         'journey origin and destination, travel preferences', 'available rides, fare quotes and booking updates'),
        ('finance','ONDC-FIS-Specifications','Financial Services','finance',
         'Discover financial products such as invoice loans and follow an application.',
         'product criteria and provider-specific application inputs', 'matching offers and application updates'),
        ('work','ONDC-ONEST-Specifications','ONEST Work Opportunities','jobs',
         'Search for jobs and compare employment types through the ONEST protocol.',
         'work opportunity criteria', 'employer listings, job details and employment types'),
        ('services','ONDC-SRV-Specifications','Services','commerce',
         'Find and book services through participating marketplaces.',
         'requested service and location', 'provider catalogs, quotes and booking confirmations'),
        ('issues','ONDC-NTS-Specifications','Network Services','commerce',
         'Follow a buyer complaint through the issue and grievance management flow.',
         'issue reference, order context and actions', 'issue updates and resolution details'),
        ('catalog-status','catalog-rejection','Catalog Status','commerce',
         'Report rejected product catalogs and surface validation problems to a seller app.',
         'catalog status, errors and transaction context', 'acknowledgement of the catalog status message')
    ]:
        docs = 'https://ondc-official.github.io/' + path + '/'
        yield dict(id='in-ondc-'+slug, name='ONDC '+name+' API',
            provider='Open Network for Digital Commerce', country='India',
            description=description+' This is a participant protocol with no universal public endpoint.',
            topic=topic, docs=docs, spec=docs, url='',
            source=docs, updated='', license='', method='POST',
            auth='ONDC participant onboarding and signed requests',
            inputs='JSON with transaction context and '+criteria+'.',
            outputs='JSON messages with '+result+'.')
    docs = 'https://dibd-bhashini.gitbook.io/bhashini-apis'
    yield dict(id='in-bhashini-pipeline', name='BHASHINI speech and translation pipeline API',
        provider='Digital India BHASHINI Division', country='India',
        description='Translate text, transcribe speech or generate audio in Indian languages. Use the configuration endpoint to find the inference URL for your pipeline.',
        topic='ai', docs=docs, spec='', source=docs+'/pipeline-config-call',
        url='https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline',
        auth='User ID and API key required', license='', updated='', method='POST',
        inputs='Pipeline ID, sequence of tasks and language codes. Submit text or audio to the returned inference URL.',
        outputs='JSON with service configurations, callback URL and authentication details. Inference returns translated text, transcription or synthesized speech.')
    docs += '/websocket-asr-api'
    yield dict(id='in-bhashini-stream', name='BHASHINI streaming speech recognition API',
        provider='Digital India BHASHINI Division', country='India',
        description='Stream live speech for transcription. The provider documents the WebSocket server wss://dhruva-api.bhashini.gov.in for this integration.',
        topic='ai', docs=docs, spec='', source=docs, url='',
        auth='API key required', license='', updated='', method='WebSocket',
        inputs='ASR service ID, language and audio configuration followed by audio chunks after the ready event.',
        outputs='Transcription results over the socket connection.')

if __name__ == '__main__':
    rows=list(records())
    for key in ('id', 'docs', 'name'):
        assert len({r[key] for r in rows})==len(rows)
    target=Path(__file__).with_suffix('.jsonl.gz')
    target.write_bytes(gzip.compress(b''.join((json.dumps(row,ensure_ascii=False)+'\n').encode() for row in rows),mtime=0))
    print(len(rows), 'distinct API contracts')
