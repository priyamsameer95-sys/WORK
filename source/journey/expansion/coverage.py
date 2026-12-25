"""Reconcile the user-facing country and access facets against the route inventory."""
import csv,base64
from collections import Counter,defaultdict

READY=('Editable','Fixed GET','Browser POST')
PUBLIC=('No API key required','No key, header required')
def summarize(dest,db,extension,additional):
    geo=db['geo']
    core=list(db['api'])
    places=[geo['names'][i] for i in base64.b64decode(geo['api'])]
    countries=defaultdict(Counter)
    counts=Counter()
    public_items=extension.get('publicItems',{})
    with (dest/'Tester-coverage.csv').open(encoding='utf-8-sig') as f:
        for i,r in enumerate(csv.DictReader(f)):
            if r['Visibility']!='Searchable':continue
            key=r['ID']
            if i<len(core):
                assert core[i]==key
                access=db['api'][key][6]
                labels={places[i]}|{geo['names'][j] for j in geo['secondary']['api'].get(str(i),[])}
                primary=places[i]
            else:
                item=additional[i-len(core)]
                assert item['id']==key
                labels={item['country'] or 'Unspecified'}
                primary=item['country'] or 'Unspecified'
                access='No API key required' if item['auth']=='No key' else 'Other'
            # Match the reviewed card overlay in expansion/catalog.js. Replacing
            # the primary country must preserve any secondary country matches.
            if key in public_items:
                overlay=public_items[key]
                access=overlay['access']
                labels.discard(primary)
                labels.add(overlay['country'] or 'Unspecified')
            mode=r['Tester']
            for label in labels:
                c=countries[label or 'Unspecified']
                c['listings']+=1
                c['tryNow']+=mode in READY
                c['editable']+=mode in ('Editable','Browser POST')
                c['needsUrl']+=mode=='Browser only'
                c['historicalSetu']+=key.startswith('in-setu-')
            if access in PUBLIC:counts[mode]+=1
    if len(set(geo['names'])|set(countries)|{r[2] for r in extension['groups']})>256:
        raise ValueError('Upgrade country facets to 16-bit indices before publishing.')
    with (dest/'Country-coverage.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['Country or region','Listings','Try now','Editable or selectable','Bring a URL','Historical API Setu contracts'])
        for k,v in sorted(countries.items()):
            writer.writerow([k,v['listings'],v['tryNow'],v['editable'],v['needsUrl'],v['historicalSetu']])
    return dict(displayedNoKey=dict(counts),countries=dict(sorted(countries.items())))

