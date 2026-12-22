"""Export all discoverable APIs or stream all dataset metadata without storing a second index."""
import csv,gzip,json,base64,sys
from urllib.parse import quote
from card_parts import dest,catalog
from .catalogue import read_pages
def decode(s):return json.loads(gzip.decompress(base64.b64decode(s)))
def clean(value):
    if value is None:return ''
    if isinstance(value,(dict,list)):return json.dumps(value,ensure_ascii=False)
    return str(value)
def safe(v):
    v=clean(v)
    return "'"+v if v.lstrip().startswith(('=','+','-','@')) else v
def prepared_method(plan, fallback):
    return plan.get('method','GET') if plan else fallback

def prepared_inputs(plan, fallback):
    # The one-row-per-service export presents a single request. Only include
    # controls that actually belong to it. Other choices are exported separately.
    if not plan:return fallback
    return ', '.join(f['key'] for f in plan.get('fields',()))

def operation_rows(plans, visible):
    for sid,group in plans.items():
        if sid in visible:
            for choice,plan in enumerate(group):
                yield [sid,choice,plan.get('label'),prepared_method(plan,None),plan['url'],
                       plan.get('fields',[]),plan.get('headers',{}),plan.get('body'),
                       plan['format'],plan.get('evidence')]

def export_operations(visible):
    plans=json.loads((dest/'requests.json').read_text())
    path=dest/'Preview-operations.csv.gz'
    count=0
    with gzip.open(path.with_suffix('.part'),'wt',encoding='utf-8-sig',newline='') as file:
        writer=csv.writer(file)
        writer.writerow(['id','choice','label','method','url','preview_controls','fixed_headers',
                         'fixed_body','response_format','source'])
        for row in operation_rows(plans,visible):
            writer.writerow(map(safe,row))
            count+=1
    path.with_suffix('.part').replace(path)
    print(count,'prepared server previews')

def all_apis(meta,block):
    root='http://localhost:8766/#view=s&id='
    plans=json.loads((dest/'requests.json').read_text())
    with (dest/'Tester-coverage.csv').open(encoding='utf-8-sig') as f:
        register={r['ID']:r for r in csv.DictReader(f)}
    with (dest/'Catalog.csv').open(encoding='utf-8-sig',newline='') as source:
        cards=list(csv.DictReader(source))
    for i in range(0,len(cards),32):
        for j,row in enumerate(block('s'+str(i//32))):
            idx=i+j
            if str(idx) in meta['suppressed']['s']:continue
            card=cards[idx]
            assert card['listing_id']==row['service_id']
            docs=next(row[k] for k in ('docs_url','source_url','registry_url') if (row.get(k) or '').startswith('https://'))
            sample=plans.get(row['service_id'],[{}])[0]
            status=register[row['service_id']]
            yield [row['service_id'],card['title'],card['provider'],card['coverage'],card['topic'],card['summary'],
                   card['access'],prepared_method(sample,row.get('method')),sample.get('url') or row.get('url'),
                   prepared_inputs(sample,status['Editable parameters'] or row.get('parameters')),row.get('fields') or sample.get('format') or row.get('format'),
                   docs,row.get('spec_urls'),row.get('source_url'),row.get('snapshot'),status['Tester']+' · '+status['Basis or gap'],root+str(idx)]
    for i,row in enumerate(decode(meta['services']),len(cards)):
        sample=plans.get(row['id'],[{}])[0]
        yield [row['id'],row['name'],row['provider'],row['country'],row['label'],row['description'],
               row['auth'] or 'Check provider',prepared_method(sample,row.get('method')),sample.get('url') or row.get('url'),
               prepared_inputs(sample,row['inputs']),row['outputs'] or sample.get('format'),
               row['docs'],row.get('spec'),row['source'],row.get('updated'),row.get('verification') or register[row['id']]['Tester'],root+str(i)]
def all_data(meta,block):
    n=meta['stats']['original']['datasets']
    origins=block('cats')
    for start in range(0,n,384):
        for j,row in enumerate(block('d'+str(start//384))):
            if str(start+j) in meta['suppressed']['d']:continue
            key,id_,title,topic,provider,asof,description,access,method,role,url,source,rights,cred=row
            if key=='ogd' and not source:source='https://api.data.gov.in/lists?format=json&filters%5Bindex_name%5D='+quote(id_)+'&limit=1'
            yield [start+j,key,id_,title,provider or origins[key]['name'],origins[key]['area'],asof,rights or origins[key].get('licence'),source or origins[key].get('docs'),description]
    g=0
    for chunk in read_pages(dest):
        for row in chunk:
            while meta['groups'][g][0]<=n:g+=1
            _,key,area,snapshot=meta['groups'][g]
            k,title,date,provider=row[:4]
            href={'archive':'https://doi.org/','hub':'https://huggingface.co/datasets/'}.get(key,'https://data.europa.eu/data/datasets/')+quote(k)
            if key=='kr':href='https://www.data.go.kr/data/'+k+'/fileData.do'
            if key=='fr':href='https://www.data.gouv.fr/datasets/'+quote(row[8])
            yield [n,key,k,title,provider,area,date,row[4] if len(row)>4 else '',href,row[5:]]
            n+=1
def main(datasets):
    pack=catalog()
    meta=json.loads((dest/'expansion.json').read_text())
    block=lambda k:decode(pack[k])
    if datasets:
        writer=csv.writer(sys.stdout)
        writer.writerow(['position','source','id','title','provider_or_catalog','region','date','license','reference','other_metadata'])
        for row in all_data(meta,block):writer.writerow(map(safe,row))
    else:
        path=dest/'Searchable-APIs.csv.gz'
        visible=set()
        with gzip.open(path.with_suffix('.part'),'wt',encoding='utf-8-sig',newline='') as file:
            writer=csv.writer(file)
            writer.writerow(['id','title','provider','region','topic','summary','access','method','url_or_example','inputs','outputs','documentation','specification','source','snapshot','review','local_details'])
            n=0
            for row in all_apis(meta,block):
                visible.add(row[0])
                writer.writerow(map(safe,row))
                n+=1
            assert n==meta['stats']['apis']
        path.with_suffix('.part').replace(path)
        print(n,'searchable APIs')
        export_operations(visible)
if __name__=='__main__':main('--datasets' in sys.argv)

