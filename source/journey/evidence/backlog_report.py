"""Generate the local, ID-level follow-up ledger after evidence_report.py."""
from backlog_review import *
from discovery_apis import _link
from evidence_report import csv_safe
from zipfile import ZipFile,ZIP_DEFLATED
OUT=HERE.parents[3]/'Common-Indices-Details-Review'
def table(filename,data):
    with (OUT/filename).open('w',encoding='utf-8-sig',newline='') as fh:
        w=csv.DictWriter(fh,fieldnames=list(data[0]))
        w.writeheader()
        w.writerows({key:csv_safe(v)for key,v in row.items()}for row in data)
def review():
    init()
    a=rows()
    allrows={v['id']:v for v in csv.DictReader((OUT/'API-evidence.csv').open(encoding='utf-8-sig'))}
    batch=load(HERE/'followup.json')
    proofs=batch['proof']
    assert set(a)==set(batch['checks'])
    ledger=[]
    visits=[]
    sources_by_key=sources()
    browser=read('browser')
    rerun=read('retry-browser')
    secondary={**read('repos-status'),**read('special-status'),**read('world-status'),**read('manual-status'),**read('focused-status')}
    for k,old in a.items():
        r=allrows[k]
        check=batch['checks'][k]
        d=proofs.get(k,{})
        def log(u,status,sha='',kind='',target=''):
            visits.append(dict(id=k,url=_link(u or '') or '',result=status,sha256=sha,material=kind,final_url=_link(target or '') or ''))
        for u in dict.fromkeys(sources_by_key.get(k,[])):
            m=f.get_status(u)
            log(u,m.get('result','No receipt'),m.get('sha256',''),read_page(u)['kind'],m.get('url',''))
        s=secondary.get(k,{})
        if s:
            log(s.get('url'),s['result'],s.get('sha256',''),'review')
            if s.get('guide_url'):log(s['guide_url'],str(s.get('guide_http','Unknown')),s.get('guide_sha256',''),'portal')
        if k in read('repairs'):log(read('repairs')[k]['source'],'Repaired example','', 'reference')
        demo=check['demo']
        b=rerun.get(k) or browser.get(k,{})
        ledger.append(dict(id=k,title=r['title'],provider=r['provider'],before=old['basis'],
            documentation=check['source'],remaining=r['follow_up'],demo=demo,
            first_browser=browser.get(k,{}).get('result',''),last_browser=b.get('result',''),
            http=b.get('http',''),live_note=check.get('note',''),observed_fields=', '.join(check.get('fields',[])),
            preflight=read('retry-preflight').get(k,read('preflight').get(k,{})).get('result',s.get('result','') if k.startswith('world-') else ''),
            source=check.get('reference') or d.get('url') or r['source'],provider_check=s.get('result',''),
            guide_note=d.get('note',''),date=check['date'],local_url=r['local_url'],
            server_url=r['local_url'].replace('8777','8796') if demo=='server' else ''))
    assert set(v['id'] for v in visits)==set(a)
    assert sum(bool(r['remaining']) for r in ledger)==sum(bool(r['follow_up']) for r in allrows.values())
    table('Follow-up.csv',ledger)
    table('Source-checks.csv',visits)
    data=[[r[k]for k in ['id','title','provider','documentation','remaining','demo','local_url','source','server_url','live_note']]for r in ledger]
    (OUT/'Follow-up.html').write_text((HERE/'followup.html').read_text().replace('@@DATA@@',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')))
    print(len(ledger),len(visits),len({v['url']for v in visits if v['result']=='fetched'}))
    with ZipFile(OUT/'Common-Indices-follow-up.zip','w',ZIP_DEFLATED) as z:
        for file in ['Follow-up.html','Follow-up.csv','Source-checks.csv','API-evidence.jsonl.gz','API-gaps.csv','API-evidence.md','API-review.html','API-evidence.csv','public-sources.html','public-sources.csv','API-QA.md']:
            z.write(OUT/file,file)
if __name__=='__main__':review()
