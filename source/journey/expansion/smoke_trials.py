"""Explicit network smoke tests for public sample requests. No scheduled provider traffic."""
import json
from concurrent.futures import ThreadPoolExecutor
from card_parts import dest
from serve import choose_plan,preview
from .verify import decode

def main():
    options=json.loads((dest/'requests.json').read_text())
    records=decode(json.loads((dest/'expansion.json').read_text())['services'])
    tests={sid:(1,{}) for sid in ('api-0096','api-0138','api-0139','api-0174','api-0236')}
    tests.update({'community-29':(0,{'status':'404'}),'community-30':(0,{'code':'404.jpg'}),
                  'community-35':(0,{'height':'180'}),'community-36':(0,{'height':'180'}),
                  'community-2434':(0,{'size':'100x100'}),
                  'in-public-india-air-quality':(0,{'state':'Maharashtra','limit':'2'})})
    for protocol,params in [('ckan',{'rows':'2'}),('nada',{'ps':'2'}),('dataverse',{'per_page':'2'}),
            ('oai-pmh',{'verb':'Identify'}),('opendatasoft',{'limit':'2'}),('geonode',{'page_size':'2'})]:
        candidates=[r for r in records if r.get('protocol')==protocol]
        r=next((c for c in candidates if c['country']=='India'),candidates[0])
        tests[r['id']]=(0,params)
    def check(sid):
        index,params=tests[sid]
        url,opt=choose_plan(options,{'id':sid,'choice':index,'params':params})
        try:
            result=preview(url,opt)
            data=result['data']
            if not data or (isinstance(data,dict) and (data.get('error') or data.get('success') is False)):
                raise ValueError('Provider error response')
            print('PASS',sid,opt['format'],result['http'],flush=True)
            return True
        except Exception as err:
            print('CHECK',sid,str(err),flush=True)
            return False
    with ThreadPoolExecutor(3) as pool:passed=sum(pool.map(check,tests))
    print(passed,'of',len(tests),'live responses')
    if passed!=len(tests):raise SystemExit(1)
if __name__=='__main__':main()
