"""Combine reviewed references, preserve failed reads, and report exact differences."""
from second_search import *
import sys
sys.path.insert(0,str(HERE.parent))
from pack_evidence import validate
from audit_inputs import rows
from community_routes import community_route
from request_rules import prepare_plan
from copy import deepcopy
from urllib.parse import urlsplit
from collections import Counter
from pathlib import Path
day='2026-12-23'
def collect():
    A=original()
    before=load(HERE/'followup.json')
    assert len(A)==1727 and A.keys()<=before['checks'].keys()
    C={k:deepcopy(before['checks'][k]) for k in A}
    P={}
    R={}
    for name in ['north','middle','south','world','extra','extra2','extra3','recovery-a','recovery-b']:
        part=mapping(name+'.json')
        states=mapping(name+'-status.json')
        assert not set(part)&P.keys(),name
        assert part.keys()<=states.keys()<=A.keys(),name
        for k,v in states.items():R[k]=dict(v,group=name)
        P.update(part)
    assert R.keys()==A.keys()
    # Preserve a historical guide only if it points somewhere safe.
    for n in (643,710,786,953,1181,1297):
        k='community-'+str(n)
        dest='https://github.com/public-apis/public-apis'
        note='The former documentation link now shows unrelated content. We removed that link and have no confirmed replacement.'
        P[k]=dict(status='unavailable',date=day,url=dest,reason=note,purpose='No current provider reference confirmed for '+A[k]['title']+'.')
        C[k].update(source='parked',date=day,reference=dest,note=note)
        R[k].update(url=dest,notes=note,result='unrelated')
    k='community-202'
    P[k]=dict(status='docs',date=day,url=R[k]['url'],purpose=R[k]['notes'],note='Use this notice when migrating an old integration.')
    C[k].update(source='retired',note=R[k]['notes'],date=day)
    k='community-1182'
    P[k]=dict(status='snapshot',date=day,url=C[k]['reference'],
              purpose='Read the archived Animal Crossing API project documentation.')
    k='community-2130'
    P[k]=dict(status='snapshot',date=day,url='https://github.com/fingerprintjs/aev',
              purpose=C[k]['note'])
    k='community-54'
    if k in P:
        C[k].update(source='retired',demo='withdrawn',date=day,
                    reference='https://github.com/jikan-me/jikan-rest/issues/613')
    for k in ('community-2599','community-2246'):
        C[k].update(note=P[k]['note'])
    for k,v in P.items():
        assert validate(v,dict(id=k,documentation=v['url']))==v,k
        c=C[k]
        c['date']=day
        if c['source'] in ('retired','parked'):continue
        if k.startswith('world-'):
            assert v.get('failure'),k
            c['source']='protocol' if v.get('protocol') else 'limited'
            continue
        fields=any(op.get('inputs') or op.get('outputs') for op in [v]+v.get('operations',[]))
        c['source']='fields' if fields else ('path' if v.get('operations') else 'limited')
    direct={}
    for prefix in ('','more/','last/','further/'):
        trials=mapping(prefix+'browser.json')
        allowed=mapping(prefix+'preflight.json')
        assert set(trials)=={k for k,v in allowed.items() if v['result']=='Eligible'}
        for k,result in trials.items():
            assert result['url']==allowed[k]['url']
            direct[k]=result
    raw={r['service_id']:r for r in rows}
    activated={}
    for k,result in direct.items():
        c=C[k]
        if result['result']=='Passed':
            assert result.get('http')==200 and c['demo']!='withdrawn'
            if A[k]['tester']=='Browser only':
                p=prepare_plan(community_route(raw[k]))
                assert p['url']==result['url'] and p['evidence']==P[k]['url'],k
                activated[k]=result['url']
            c.update(demo='passed',date=day)
            c.pop('fields',None)
            if result.get('fields'):c['fields']=result['fields']
            if k in ('community-2044','community-1191','community-1307'):
                op=P[k]['operations'][0]
                assert op['path']==urlsplit(result['url']).path and c['fields']
                op['outputs']=c['fields']
                P[k]['note']=P[k].get('note','')+' These top-level field names were observed in a browser response on 23 December 2026.'
                c['source']='fields'
            if k=='community-2752':
                c['note']='The live example reads the snow report as CSV. The guide describes the separate aurora operation.'
        elif c['demo']=='server':
            c['note']='A direct browser read failed during this review. The earlier server result does not establish browser support.'
        elif c['demo']!='withdrawn':
            c.update(demo='failed',date=day)
            c.pop('fields',None)
            c['note']='The trial returned no usable preview. Result recorded as '+result['result']+'.'
    assert len(activated)==18
    for k,result in mapping('local.json').items():
        if result['result']!='Local read passed':continue
        p=prepare_plan(community_route(raw[k]))
        assert p['url']==result['url']==direct[k]['url'] and p['evidence']==P[k]['url']
        c=C[k]
        c.update(demo='server',date=day)
        c.pop('note',None)
        if result.get('fields'):
            c['fields']=result['fields']
            op=P[k]['operations'][0]
            if op['path']==urlsplit(p['url']).path and not op.get('outputs'):
                op['outputs']=c['fields']
                P[k]['note']=(P[k].get('note','')+' Output names were observed in the local tester.').strip()
                c['source']='fields'
    for k,v in P.items():
        if C[k]['source'] in ('parked','retired'):v['access']='Service unavailable'
    P['community-1160']['access']='API key required'
    P['community-1241']['access']='Self-hosted'
    P['community-1188']['access']='Registration required'
    P['community-1901']['status']='spec'
    for k in ('community-1957','community-1965'):P[k]['access']='Check access'
    assert all(validate(v,dict(id=k,documentation=v['url']))==v for k,v in P.items())
    print('Revised',len(P),'checks',len(C),'public browser reads',Counter(v['result'] for v in direct.values()),'new demos',len(activated))
    write(S/'active.json',activated)
    write(S/'receipts.json',direct)
    write(S/'combined-status.json',R)
    write(HERE/'second.json',dict(proof=P,checks=C))
if __name__=='__main__':collect()
