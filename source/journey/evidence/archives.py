"""Conservative matches to historical service definitions from APIs.guru.
Use only structural operation metadata. No access, server or execution claims.
Run manually with path to downloaded APIs.guru list.json snapshot.
"""
import sys,json,re,pathlib,urllib.parse,time
from community_fetch import rows,allowed,Refused
single={int(x) for x in """97 207 248 257 299 323 453 468 523 539 570 577 589 611 619 623 659 696 743 790 796 804 808 839 1081 1084 1089 1091 1093 1133 1138 1139 1166 1210 1212 1240 1260 1273 1308 1325 1342 1365 1375 1398 1426 1486 1560 1616 1618 1637 1740 1770 1779 1795 1805 2024 2027 2047 2051 2073 2098 2103 2275 2305 2309 2329 2339 2431 2466 2484 2512 2516 2531 2594 2659 2673 2694 2702 2728 2736 2742 2748 2751 2756 2765 2766 2770 2771 2772 2773 2774 2776 2779 2781 2782 2783 2786""".split()}
mapping={170:'books',215:'gmail',216:'analytics',276:'calendar',307:'drive',593:'docs',595:'webfonts',596:'keep',597:'pagespeedonline',598:'sheets',599:'slides',2254:'blogger',2454:'language',2705:'youtube'}
mapping={k:'googleapis.com:'+v for k,v in mapping.items()}
mapping.update({568:'docker.com:hub',587:'github.com:api.github.com',831:'atlassian.com:jira',904:'mailboxvalidator.com:checker',1068:'klarna.com:payments',1220:'funtranslations.com:index',1230:'haloapi.com:stats',1364:'abstractapi.com:geolocation',1424:'tomtom.com:search',1471:'parliament.uk:bills',1481:'epa.gov:air',1568:'data.gov',1806:'spotify.com',1827:'nytimes.com:article_search',2093:'nasa.gov:apod',2217:'ebay.com:buy-browse',2298:'slack.com',2314:'twitter.com:current',2488:'amadeus.com:amadeus-airline-code-lookup',2579:'wmata.com:bus-realtime',2625:'mercedes-benz.com:dealer',2757:'epa.gov:echo',2758:'gov.bc.ca:gwells',2759:'gov.bc.ca:router',2760:'gov.bc.ca:geocoder',2762:'va.gov:facilities',2763:'va.gov:forms',2768:'archive.org:search',2769:'archive.org:wayback',2777:'appwrite.io:client'})
def operations(data):
    def resolve(v):
        if type(v)!=dict:return {}
        ref=v.get('$ref','')
        if not ref.startswith('#/'):return v
        obj=data
        for k in ref[2:].split('/'):
            if not isinstance(obj,dict):return {}
            obj=obj.get(k,{})
        return obj if isinstance(obj,dict) else {}
    def labels(items):
        return list(dict.fromkeys(x for x in items if x and re.fullmatch(r'[\w.\-\[\]]{1,55}',x) and not re.search('(?i)access.?token|password|secret|api.?key|^token$|auth',x)))[:24]
    out=[]
    for path,group in data.get('paths',{}).items():
        if 'get' not in group or not re.fullmatch(r'/[A-Za-z0-9_:.{}~$()/+-]{0,128}',path):continue
        op=group['get']
        params=[resolve(v) for v in group.get('parameters',[])+op.get('parameters',[])]
        names=labels([v.get('name') for v in params if v.get('in') in ('query','path')])
        response=resolve(op.get('responses',{}).get('200',{}))
        shape=resolve(response.get('schema') or response.get('content',{}).get('application/json',{}).get('schema',{}))
        if shape.get('type')=='array':shape=resolve(shape.get('items'))
        fields=labels(shape.get('properties',{}))
        if not fields and not names:continue
        out.append(dict(method='GET',path=path,inputs=names,outputs=fields))
    return sorted(out,key=lambda x:(not x['outputs'],not x['inputs'],len(x['path'])))[:6]
def main():
    index=json.load(open(sys.argv[1]))
    dest=pathlib.Path(__file__).with_name('archives.json')
    found={} if not dest.exists() else json.loads(dest.read_text())
    for r in rows():
        n=int(r['id'].split('-')[1])
        if r['id'] in found:continue
        if n in single:
            host=urllib.parse.urlsplit(r['documentation']).hostname
            keys=[k for k in index if host==k.split(':')[0] or host.endswith('.'+k.split(':')[0])]
            if len(keys)!=1:continue
            key=keys[0]
        elif n in mapping:key=mapping[n]
        else:continue
        if key not in index:continue
        meta=index[key]['versions'][index[key]['preferred']]
        url=meta['swaggerUrl']
        if not url.startswith('https://api.apis.guru/v2/specs/'):continue
        try:
            status,_,body=allowed(url)
            if status in (403,429,503):break
            if status!=200:continue
            data=json.loads(body)
            ops=operations(data)
            if ops:
                found[r['id']]=dict(status='snapshot',date=meta['updated'][:10],url=url,extra=r['documentation'],reason='Archived service definition via APIs.guru',operations=ops,note='Historical specification. Confirm versions, field names and access with the provider.')
                dest.write_text(json.dumps(found,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n')
        except Refused as ex:
            print('Policy',ex,flush=True)
            if 'Robots' in str(ex):break
        except (OSError,ValueError,TypeError,AttributeError,KeyError) as ex:
            print(key,type(ex).__name__,flush=True)
    print(len(found),'archived specs',flush=True)
if __name__=='__main__':main()
