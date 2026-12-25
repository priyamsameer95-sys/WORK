"""Export the exact No API key facet with direct links and outstanding gaps."""
from collections import Counter
import csv,gzip,json
from card_parts import dest
from .coverage import PUBLIC
from .export import safe

def publish():
    # The searchable export already applies reviewed public and regional
    # corrections. The legacy register is authoritative only for tester state.
    with gzip.open(dest/'Searchable-APIs.csv.gz','rt',encoding='utf-8-sig',newline='') as f:
        catalog={}
        for entry in csv.DictReader(f):
            if entry['id'] in catalog:raise ValueError('Duplicate API '+entry['id'])
            catalog[entry['id']]=entry
    report=json.loads((dest/'report.json').read_text())
    rows=[]
    count=Counter()
    seen=set()
    with (dest/'Tester-coverage.csv').open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            if r['Visibility']!='Searchable':continue
            sid=r['ID']
            if sid in seen or sid not in catalog:raise ValueError('Tester row mismatch '+sid)
            seen.add(sid)
            item=catalog[sid]
            if item['access'] not in (*PUBLIC,'No key'):continue
            area=item['region']
            mode=r['Tester']
            count[mode]+=1
            reason=r['Basis or gap']
            fields=r['Editable parameters']
            if mode=='Fixed GET':reason='The prepared GET uses fixed inputs. See the provider guide for other options.'
            if mode=='Editable' and not fields and int(r['Presets'])>1:
                fields=f"Choose from {r['Presets']} presets"
            if mode=='Browser only' and reason=='Reference link only':
                reason='Requires a public GET from the provider. No confirmed example in this listing.'
            rows.append([area or 'Unspecified',sid,item['title'],mode,fields,reason,item['documentation'],item['local_details']])
    if seen!=set(catalog) or len(seen)!=report['apis']:
        raise ValueError('Searchable export and active tester inventory differ. Rebuild the catalog first.')
    if dict(count)!=report['tester']['displayedNoKey']:
        raise ValueError('Keyless counts differ from the browser facets. Rebuild the catalog first.')
    priority=['Provider','Browser only','Fixed GET','Editable','Browser POST']
    rows.sort(key=lambda r:(r[0]!='India',priority.index(r[3]),r[0],r[2]))
    output=dest/'Keyless-coverage.csv'
    with output.with_suffix('.part').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['Coverage','ID','API','Tester','Editable fields','Evidence or gap','Documentation','Open in Common Indices'])
        w.writerows([safe(v) for v in r] for r in rows)
    output.with_suffix('.part').replace(output)
    print(len(rows),'No API key listings',dict(count))

if __name__=='__main__':publish()
