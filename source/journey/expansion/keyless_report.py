"""Export the exact No API key facet with direct links and outstanding gaps."""
from collections import Counter
import csv,json
from card_parts import dest
from .coverage import PUBLIC
from .verify import decode
from .export import safe

def publish():
    with (dest/'Catalog.csv').open(encoding='utf-8-sig') as f:
        core={r['listing_id']:r for r in csv.DictReader(f)}
    extra={r['id']:r for r in decode(json.loads((dest/'expansion.json').read_text())['services'])}
    report=json.loads((dest/'report.json').read_text())
    rows=[]
    count=Counter()
    with (dest/'Tester-coverage.csv').open(encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            if r['Visibility']!='Searchable':continue
            sid=r['ID']
            if sid in core:
                item=core[sid]
                if item['access'] not in PUBLIC:continue
                area=item['coverage']
            else:
                item=extra[sid]
                if item['auth']!='No key':continue
                area=item['country']
            mode=r['Tester']
            count[mode]+=1
            reason=r['Basis or gap']
            if mode=='Fixed GET':reason='The prepared request has no documented variable inputs.'
            if mode=='Browser only' and reason=='Reference link only':
                reason='Requires a public GET from the provider. No confirmed example in this listing.'
            rows.append([area or 'Unspecified',sid,r['Listing'],mode,r['Editable parameters'],reason,r['Source'],r['Guide']])
    assert dict(count)==report['tester']['displayedNoKey']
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
