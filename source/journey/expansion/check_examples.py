"""Re-check curated read-only examples. Never add entries from an unreviewed URL list."""
import json,sys,datetime,concurrent.futures
from serve import preview,check_url
from request_rules import prepare_plan
def check(item):
    sid,p=item
    try:
        check_url(p['url'])
        result=preview(p['url'],prepare_plan(p))
        data=result['data']
        if not data or isinstance(data,dict) and (data.get('error') or data.get('errors') or data.get('success') is False):raise ValueError('provider error')
        print(sid,p['url'].split('/')[2],str(list(data)[:6]) if isinstance(data,dict) else type(data).__name__,flush=True)
        return sid,dict(p,checked=datetime.date.today().isoformat())
    except Exception as exc:print(sid,p['url'].split('/')[2],'skip',str(exc),flush=True)
if __name__=='__main__':
    candidates=json.load(open(sys.argv[1]))
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        accepted=dict(row for row in pool.map(check,candidates.items()) if row)
    with open(sys.argv[2],'w') as f:json.dump(accepted,f,indent=2,sort_keys=True)

