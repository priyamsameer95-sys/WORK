"""Create a review-only crosswalk from the same records that the local UI opens."""
from collections import Counter
import csv
from html import escape
import json
from urllib.parse import urlsplit
from public_sources import STORE, DAY, read, dest, load_json, safe, decode
from pack_evidence import inventory

OUT=dest.parent/'Common-Indices-Details-Review'
SITE='http://localhost:8777/'
def write_csv(name, rows):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({k:safe(v) for k,v in row.items()})

def edition():
    items=read()
    receipts=load_json(STORE/'source-receipts.json')
    visited={r['url']:r for r in receipts}
    trial=load_json(STORE/'trials.json')
    provenance=load_json(STORE/'lineage.json')
    run=load_json(STORE/'browser-checks.json')
    search={r['id']:r for r in inventory()}
    built=load_json(dest/'requests.json')
    meta=load_json(dest/'expansion.json')
    # Verify the ID in the actual packet before linking to any dataset.
    positions={g[0]-1 for g in meta['groups'] if g[1]=='public'}
    files={}
    with (dest/'datasets.js').open('rb') as stream:
        first=meta['stats']['original']['datasets']
        for i,line in enumerate(stream,-1):
            in_page=[j for j in positions if (j-first)//meta['size']==i]
            if in_page:
                rows=decode(line.strip()[1:-2])
                for j in in_page:files[rows[(j-first)%meta['size']][0]]=j
    sources=[]
    operations=[]
    for r in sorted(items,key=lambda r:(r['key'][:2]!='IN',r['key'],r['id'])):
        key,sid=r['key'],r['id']
        origin=provenance[key]
        t=trial.get(sid)
        check=r.get('check',{})
        verified=t and t['url']==run['passed'].get(sid)
        if t:
            if not verified or built[sid][0]['url']!=t['url']:raise ValueError('Check browser demo again '+sid)
        if sid in built and built[sid] and not t:raise ValueError('Unexpected tester '+sid)
        if sid in search:
            link=search[sid]['local_details']
            if search[sid]['title']!=r['title']:raise ValueError(sid)
        elif r['kind']=='dataset':
            link=SITE+'#view=d&id='+str(files[sid])
        else:link=SITE+'#q='+key
        if r['kind']=='api':
            label='API'
            if t:status='Live · editable' if t['fields'] else 'Live · fixed'
            elif key=='IN-023':status='Documentation example'
            elif r.get('sample'):status='Saved example'
            else:status='Request reference'
        elif r['kind']=='dataset':
            label='Dataset'
            status='File excerpt' if r.get('sample') else 'Publisher download'
        elif r.get('existing'):
            label='Access reference'
            status='Participation guide'
        else:
            label='Provider guide'
            status={'portal':'Portal','restricted':'Restricted','unresolved':'Unconfirmed'}[r['kind']]
        info=dict(key=key,**origin,id=sid,title=r['title'],provider=r['provider'],country=r['country'],
                  type=label,change='Updated' if r.get('existing') else 'Added',access=r['access'],
                  preview=status,operations=len(r['operations']),description=r['summary'],note=r.get('note',''),
                  local=link,source=r['url'],additional=r.get('extra',''),example_source=r.get('sampleSource',''),
                  public_check_utc=check.get('at',''),http=check.get('http',''),
                  browser_default_day=run['date'] if verified else '',browser_url=t['url'] if verified else '',
                  editable=', '.join(f['key'] for f in t['fields']) if t else '',uses=r['concepts'])
        n=r['providerNote']
        receipt=visited[n['source'].split('#')[0]]
        if sid not in receipt['ids']:raise ValueError('Source receipt does not cover '+sid)
        info.update(review_type=n['status'],reference=n['source'],reference_title=n['title'],facts=n['facts'],
                    limitations=n['limitation'],contract=n.get('contract',''),checked=n['checked'],
                    spec_fields=r.get('specFields',[]),version_source=n.get('versionSource',''),
                    retrieval=receipt['content'] or receipt['result'],
                    receipt_hash=receipt['sha256'])
        sources.append(info)
        for i,op in enumerate(r['operations']):
            base=urlsplit(r['endpoint'])
            url=r['endpoint'] if i==0 else op.get('url') or f'{base.scheme}://{base.netloc}'+op['path']
            result='Documented · no successful check recorded'
            if not i:
                if verified:result='Browser default passed'
                elif check.get('valid'):result='Public read passed · no browser demo'
                elif check.get('http'):result='HTTP '+str(check['http'])
                elif key=='FI-005':result='HTTP 403 · challenge'
                elif key=='NO-003':result='Reviewed query · saved excerpt'
                elif r.get('sample'):result='Documentation example' if key=='IN-023' else 'Saved excerpt only'
            elif key=='IN-034' and url.endswith('/2025-26/receipts.json'):result='Public read passed · JSON'
            if n.get('contract')=='unconfirmed':result='Unverified template · fields and resource need confirmation'
            operations.append(dict(key=key,id=sid,listing=r['title'],operation=op['title'],method=op['method'],
                                   url_or_template=url,inputs=op['inputs'],outputs=op['outputs'],
                                   evidence=result,source=op.get('source') or r['url'],local=link))
    assert {v['key'] for v in sources}==set(provenance)
    return sources,operations

def display(r):
    e=escape
    label=r['preview']
    badge='live' if r['browser_default_day'] else 'warn' if r['http']==403 or label=='Unconfirmed' else 'standard'
    link='Open guide group' if r['type']=='Provider guide' else 'Open details'
    if r['browser_default_day']:proof='Default request passed in the local browser on '+r['browser_default_day']+'.'
    elif r['http']:proof='Public read returned HTTP '+str(r['http'])+'.'
    elif r['type']=='Dataset':proof='Metadata and publisher link. Files stay with the publisher.'
    else:proof='No live browser check recorded.'
    if r['editable']:proof+=' Editable fields include '+r['editable']+'.'
    tags=' · '.join([r['key'],r['country'],r['type'],r['change']])
    links=''.join(' · <a rel="noreferrer" href="'+e(r[key])+'">'+text+'</a>' for key,text in
          [('source','Provider'),('additional','More evidence'),('example_source','Example source')]
          if r[key] and (key=='source' or r[key]!=r['source']))
    uses=''.join('<li><strong>'+e(a)+'</strong> — '+e(b)+'</li>' for a,b in r['uses'])
    review={'guidance':'Provider guidance','protocol':'Shared protocol','documentation':'Technical reference'}[r['review_type']]
    if r['contract']:review+=' · Unverified request template'
    facts=''.join('<li>'+e(v)+'</li>' for v in r['facts'])
    version=' · <a rel="noreferrer" href="'+e(r['version_source'])+'">Version changes</a>' if r['version_source'] else ''
    return f"""<article data-review="{r['review_type']}" data-contract="{r['contract']}" data-label="{e(label)}" data-type="{e(r['type'])}" data-key="{e(r['key'])}" data-change="{r['change']}">
      <header><small>{e(tags)}</small><b class="{badge}">{e(label)}</b></header>
      <h2><a href="{e(r['local'])}">{e(r['title'])}</a></h2><p>{e(r['description'])}</p>
      <div class="quiet">{e(r['provider'])} · {e(r['access'])} · {r['operations']} listed {('operation' if r['operations']==1 else 'operations')}</div>
      <details><summary>{e(review)}</summary><ul>{facts}</ul><p>{e(r["limitations"])}</p>
      <a rel="noreferrer" href="{e(r["reference"])}">{e(r["reference_title"])}</a>{version}
      <p class="quiet">Reviewed {e(r["checked"])} · Automated retrieval for this reference — {e(r["retrieval"])}</p></details>
      <details><summary>Evidence and workbook row</summary><p>{e(proof)}</p><p>{e(r['note'])}</p>
      <ul>{uses}</ul><small>{e(r['book'])} · {e(r['sheet'])} · row {r['row']}<br>{e(r['name'])} · {e(r['id'])}</small></details>
      <nav><a href="{e(r['local'])}">{link} ↗</a>{links}</nav></article>"""

def main():
    OUT.mkdir(exist_ok=True)
    sources,ops=edition()
    receipts=load_json(STORE/'source-receipts.json')
    write_csv('source-receipts.csv',receipts)
    write_csv('public-sources.csv',sources)
    fields=[dict(id=r['id'],key=r['key'],method=spec['method'],route=spec['route'],**f,reference=spec['url'])
            for r in sources for spec in r['spec_fields'] for f in spec['inputs']]
    write_csv('openapi-fields.csv',fields)
    write_csv('public-operations.csv',ops)
    (OUT/'public-sources.json').write_text(json.dumps(dict(date=DAY,sources=sources,operations=ops),ensure_ascii=False,indent=2))
    counts=Counter(r['type'] for r in sources)
    counts['all']=len(sources)
    counts['keys']=len(set(r['key'] for r in sources))
    counts['live']=sum(bool(r['browser_default_day']) for r in sources)
    counts['edit']=sum(bool(r['editable']) for r in sources)
    counts['ops']=len(ops)
    counts.update(Counter(r['review_type'] for r in sources))
    counts['unconfirmed']=sum(bool(r['contract']) for r in sources)
    counts['urls']=len(receipts)
    counts['fetched']=sum(r['result']=='fetched' for r in receipts)
    counts['thin']=sum(r['content']=='Thin or script-only' for r in receipts)
    counts['unavailable']=len(receipts)-counts['fetched']
    counts['fields']=len(fields)
    page=(STORE/'review.html').read_text()
    for key,v in counts.items():page=page.replace('@@'+key+'@@',str(v))
    assert '@@' not in page.replace('@@cards@@','')
    (OUT/'public-sources.html').write_text(page.replace('@@cards@@',''.join(map(display,sources))))
    print(counts,Counter(r['preview'] for r in sources),Counter(r['evidence'] for r in ops))
if __name__=='__main__':main()
