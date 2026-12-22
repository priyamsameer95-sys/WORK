"""Compile reviewed task guides and operation-specific public metadata from the same facts.

The compact UI receives editorial text and links. The JSON holds richer provider
and preview metadata. No lookup here performs a request to a provider.
"""
import json
from pathlib import Path
import re
from urllib.parse import parse_qsl, urlsplit

HERE = Path(__file__).resolve().parent
CATALOG = 'pilot-catalog.v1.json'
STATS = 'community-1963'
RETAIL = 'in-reclaim-cpi'

# Provider requirements are independent of preview controls. Unknown stays null.
REQUIRED = {
    STATS: {'username', 'repo'}, 'water-001': {'resource_id'}, 'water-004': {'resource_id'},
    'community-0': {'latitude', 'longitude'}, 'api-0034': {'api-key'}, 'community-8': {'feed'},
}
OPTIONAL = {
    STATS: {'show_icons', 'theme', 'layout'}, RETAIL: {'date'},
    'water-001': {'q', 'limit', 'offset'}, 'water-004': {'q', 'limit', 'offset', 'sort'},
    'community-0': {'timezone', 'forecast_hours', 'hourly'},
}
# Explicit output paths for the reviewed operations. These describe a useful
# subset, never a promise that a key will exist on every individual row.
OUTPUTS = {
    'water-001': ('result.records[]', ['Station', 'District', 'State', 'Data Acquisition Time',
                                       'Groundwater Level Quarterly Manual (meter)']),
    'water-004': ('result.records[]', ['Station', 'District', 'State', 'Temperature (AoC)', 'Turbidity (NTU)']),
    'in-public-india-air-quality': ('data[]', ['id','name','city','state','lat','lon']),
    'sat-3simg_l2b_cmk:3SIMG_L2B_CMK': ('entries[]', ['id','identifier','dcDate','boundbox','updated']),
    'community-3': ('docs[]', ['key', 'title', 'author_name', 'first_publish_year']),
    'community-0': ('hourly', ['time', 'temperature_2m']),
    'community-470': ('$', ['base','date','rates']),
    'community-8': ('features[]', ['id', 'properties.mag', 'properties.place', 'geometry.coordinates']),
    'sat-ndvi:MOD13Q1': ('subset[]', ['band','calendar_date','data']),
}
STATS_CASES = {'/api':'profile', '/api/pin/':'pin', '/api/top-langs/':'languages'}


def dataset_record(idx, block, choices):
    row = block('d'+str(idx//384))[idx%384]
    key, code, title, topic, by, date, summary, auth, method, role, url, docs, license_, _ = row
    catalog = block('cats')[key]
    record = dict(datasetId=key+':'+code, service=title, publisher=by, topic=topic, auth=auth,
                  url=url, method=method, format=catalog.get('format'), docs_url=docs or catalog['docs'],
                  area=catalog.get('area'), asOf=date or None, snapshot=catalog.get('source_snapshot'),
                  licence=license_ or catalog.get('licence'), notes=catalog.get('rule'), data=summary,
                  distribution=dict(catalog=key, identifier=code, role=role, relatedApis=catalog['related_service_ids'],
                                    access=catalog.get('access')))
    # Match the browser's dataset allowlist. A shared API can also expose
    # other data products, which have no place on this dataset.
    if auth == 'No key':
        allowed = {url, *(item['url'] for item in catalog.get('resources',[]))}
        for sid in catalog['related_service_ids']:
            plans = choices.get(sid, [])
            if any(plan['url']==url for plan in plans):
                return record, [(sid,i,p) for i,p in enumerate(plans) if p['url'] in allowed]
    return record, []


def output_for(sid, row, plan):
    if sid == STATS:
        return dict(mediaType='image/svg+xml', kind='image', description=plan['label'])
    if sid==RETAIL:
        if urlsplit(plan['url']).path=='/api/meta':
            return dict(mediaType='application/json', kind='metadata', examplePath='$',
                        exampleFields=['commodities','centres','zones','first_date','last_date','observations'],
                        description='Resolve commodity and centre IDs, product units and available dates.')
        return dict(mediaType='application/json', kind='data', examplePath='centres["383"]["1"]',
                    exampleFields=['kind','date','carry_forward','centres','national'], currency='INR',
                    keys=['centreId','commodityId'],
                    lookupOperationId=RETAIL+'/centres',
                    description='Read centres[centreId][commodityId] for a retail price on the selected date. '
                                'Use the commodity unit from the catalogue. A missing observation is not zero.')
    path, fields = OUTPUTS.get(sid, (None, row.get('fields') or []))
    return dict(mediaType='application/json', kind='metadata' if sid=='sat-3simg_l2b_cmk:3SIMG_L2B_CMK' else 'data',
                examplePath=path, exampleFields=fields,
                description=row.get('outputs') or row.get('response_text') or row.get('data'))


def build_operations(sid, row, plans, docs):
    """Keep each preview under the provider operation it actually targets."""
    if not plans and sid in ('api-0034','sat-3simg_l2b_cmk:3SIMG_L2B_CMK'):
        # AGMARKNET requires a personal key. MOSDAC offers file *metadata*.
        # These are source references only. Neither permits a new proxy request.
        plans = [(None,None,dict(method=row['method'],url=row['url']))]
    grouped = {}
    for i,(service,choice,plan) in enumerate(plans):
        url = urlsplit(plan['url'])
        method = plan.get('method','GET')
        if url.scheme!='https' or not url.hostname or url.username or url.password or method!='GET':
            raise ValueError('Unreviewed method or origin for '+sid)
        segments = url.path[1:].split('/')
        fields = plan.get('fields',[])
        for f in fields:
            if 'path' in f:
                segments[f['path']] = '{'+f['key']+'}'
        endpoint = 'https://'+url.netloc+'/'+'/'.join(segments)
        if sid == STATS:
            name = STATS_CASES[url.path]
        elif sid == RETAIL:
            name = {'/api/meta':'centres', '/api/map':'read'}[url.path]
        else:
            name = 'metadata' if not service and sid!='api-0034' else 'read'
        key = sid+'/'+name
        if key not in grouped:
            source = plan.get('evidence','')
            grouped[key] = dict(operationId=key, method=method, endpoint=endpoint, inputs=[],
                documentation=source if source.startswith('https://') else docs,
                output=output_for(sid,row,plan), preview=bool(service), examples=[])
        op = grouped[key]
        if (endpoint, method)!=(op['endpoint'], op['method']):
            raise ValueError('Keep distinct operations separate for '+sid)
        inputs = {x['name'] for x in op['inputs']}
        names = dict.fromkeys([k for k,_ in parse_qsl(url.query)] + [f['key'] for f in fields])
        for param in names:
            if param in inputs:
                continue
            field = next((f for f in fields if f['key']==param),{})
            required = True if param in REQUIRED.get(sid,()) else False if param in OPTIONAL.get(sid,()) else None
            entry={'name':param, 'in':'path' if 'path' in field else 'query',
                   'required':required, 'secret':param=='api-key'}
            if sid==RETAIL and param=='date':
                entry.update(type='string',format='date',example=field['default'],
                             description='YYYY-MM-DD. Omit to request the latest available date.')
            op['inputs'].append(entry)
        if service:
            op['examples'].append(dict(preset=i, label=plan.get('label') or row.get('service') or row.get('name'),
                url=plan['url'], localPreview=dict(id=service, choice=choice, controls=fields)))
        else:
            op['examples'].append({'urlTemplate' if sid=='api-0034' else 'url':plan['url'], 'localPreview':None})
    return list(grouped.values())


def validate_sample(sample, expected_request=None):
    """Never bind a saved result to another request, even within the same task."""
    for field in ('source', 'request'):
        if field=='request' and not sample.get(field):
            continue
        url=urlsplit(sample.get(field) or '')
        if url.scheme!='https' or not url.hostname or url.username or url.password:
            raise ValueError('Expected an HTTPS sample '+field)
    if expected_request is not None and sample.get('request')!=expected_request:
        raise ValueError('Task sample does not match the reviewed URL and controls')
    if not sample.get('caption') or not sample.get('observed'):
        raise ValueError('Give the sample a caption and observation date')
    if sample.get('kind')=='number':
        if sample.get('value') in ('',None):
            raise ValueError('Missing sample value')
    elif sample.get('kind') in ('table','fields'):
        if not sample.get('columns') or not sample.get('rows') or any(
                len(r)!=len(sample['columns']) for r in sample['rows']):
            raise ValueError('Every sample row needs matching column labels')
    else:
        raise ValueError('Unsupported saved example format')


def describe(guide, row, plans, access, signals):
    sid = guide['stableId']
    docs = row.get('docs_url') or row.get('docs') or guide['source']
    ops = build_operations(sid,row,plans,docs)
    lookup = {e['preset']:op['operationId'] for op in ops for e in op['examples'] if 'preset' in e}
    if guide.get('sample') is not None:
        validate_sample(guide['sample'])
    tasks = []
    for i,task in enumerate(guide['tasks']):
        preset = task.get('preset')
        if preset is not None and (type(preset) is not int or preset not in lookup):
            raise ValueError(f"Review the preset for {sid} / {task['key']}")
        op = lookup.get(preset)
        if not op and len(ops)==1:
            op = ops[0]['operationId']
        expected=None
        if preset is not None:
            from request_rules import render
            expected=render(plans[preset][2],task.get('params',{}))
        # The shared sample represents the guide's first task. Secondary tasks
        # may refer to it as context, never as a live result for their inputs.
        sample_ref=None
        if task.get('sample') is not None:
            validate_sample(task['sample'],expected)
            sample_ref=f'#/tasks/{i}/sample'
        elif guide.get('sample') is not None:
            if i==0:
                validate_sample(guide['sample'],expected)
            sample_ref='#/sample'
        if not re.fullmatch('[a-z0-9-]+',task['key']):
            raise ValueError('Invalid task slug')
        tasks.append(dict(task,operationId=op,sampleRef=sample_ref,
                          interactiveUrl=guide['interactiveUrl']+'&task='+task['key']))
    auth = row.get('access') or row.get('auth')
    verified = row.get('verified') or guide.get('verified') or None
    info = dict(guide, schemaVersion='1.0', tasks=tasks, operations=ops,
        access=dict(label=access, keyRequired=auth in ('API key','Free key') if auth in
                    ('API key','Free key','No key','No key for index') else None,
                    scope='metadata only' if auth=='No key for index' else 'listed operations',
                    cost=guide.get('cost') or row.get('cost') or None,
                    licence=guide.get('license') or row.get('licence') or row.get('license') or None,
                    limits=guide.get('limits') or row.get('limits') or None),
        notes=row.get('notes') or None, coverage=guide.get('coverage') or row.get('area') or row.get('country') or None,
        maintenance=guide.get('maintenance') or None, distribution=row.get('distribution'),
        evidence=dict(source=guide['source'],documentation=docs, catalogTitle=row.get('service') or row.get('name'),
                      catalogSnapshot=row.get('snapshot') or None, updated=row.get('updated') or row.get('asOf') or None,
                      exampleVerified=verified, signals=signals or {}))
    if sid==STATS:
        stats = json.loads((HERE/'readme_stats.json').read_text())
        captures = json.loads((HERE/'readme_stats_samples.json').read_text())
        info['maintenance']='unmaintained'
        info['successor']=stats['successor']
        info['evidence'].update(revision=stats['revision'],
            readme=stats['repository']+'/blob/'+stats['revision']+'/'+stats['readme'], exampleVerified=captures['date'])
        info['access']['limits']='Public requests may be cached or rate-limited.'
        info['codeLicence']=stats['license']
        for op in ops:
            if op['examples'][0]['url'] not in captures['cards']:
                raise ValueError('Refresh the saved GitHub card before publishing')
            op['examples'][0]['captured']=captures['date']
    if auth=='No key for index':
        info['access']['download']='approval required'
    if auth=='Free key':
        info['access'].update(instructions=row['auth'], signup=row.get('signup_url'))
    return info


def compile_guides(guides, block, head, additional, extension, choices, db):
    excerpts=json.loads((HERE/'guide_excerpts.json').read_text())
    ui, records = {}, {}
    positions = {row[0]:i for i,row in enumerate(head)}
    positions.update({r['id']:len(head)+i for i,r in enumerate(additional)})
    for ref,guide in guides.items():
        dataset = ref.startswith('d:')
        code = 'd' if dataset else 's'
        idx = int(ref[2:]) if dataset else positions[ref]
        if str(idx) in extension['suppressed'][code] or idx in extension['suppressed'][code]:
            raise ValueError('Guide references a suppressed listing: '+ref)
        if dataset:
            row, plans = dataset_record(idx,block,choices)
            if guide['datasetId']!=row['datasetId']:
                raise ValueError('Dataset changed at '+ref)
            sid = row['datasetId']
            access = db['datasetAccess'][row['auth']]
        else:
            sid = ref
            if idx<len(head):
                row = block('s'+str(idx//32))[idx%32]
                access = db['api'][sid][6]
            else:
                row = additional[idx-len(head)]
                access = db['datasetAccess'].get(row['auth'],'Check access')
            plans = [(sid,i,plan) for i,plan in enumerate(choices.get(sid,[]))]
        if sid in records or not re.fullmatch('[A-Za-z0-9_:-]+',sid):
            raise ValueError('Invalid or duplicate pilot ID: '+sid)
        if not guide['source'].startswith('https://'):
            raise ValueError('Expected HTTPS source for '+sid)
        saved = {}
        for task in guide['tasks']:
            sample=task.get('sample',guide.get('sample')) or {}
            request=sample.get('request')
            if not request:continue
            item=excerpts.get(request)
            if not item or not item.get('captured') or not isinstance(item.get('data'), (dict,list)):
                raise ValueError('Missing provider JSON excerpt for '+sid)
            saved[request]=item
        ui[ref] = dict(guide, responseExcerpts=saved, stableId=sid, position=idx, kind='dataset' if dataset else 'api',
                       canonicalUrl='/items/'+sid, metadataUrl='/api/v1/items/'+sid,
                       interactiveUrl='/#view='+code+'&id='+str(idx))
        records[sid]=describe(ui[ref],row,plans,access,db.get('popularity',{}).get(code+str(idx)))
    return ui, records


def generate(dest, block, head, additional, extension, choices, db):
    guides=json.loads((HERE/'pilot_guides.json').read_text())
    ui, records=compile_guides(guides,block,head,additional,extension,choices,db)
    output=dest/CATALOG
    tmp=output.with_suffix('.part')
    tmp.write_text(json.dumps(dict(schemaVersion='1.0',scope='reviewed guides',items=records),
                              indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    tmp.replace(output)
    return ui
