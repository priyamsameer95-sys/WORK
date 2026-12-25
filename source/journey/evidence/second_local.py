"""Run only previously tried, explicitly approved public reads through the existing local preview code."""
from second_trials import *
def main():
    # Never submit forms or retry rate limits or large responses.
    import serve
    cases={}
    for prefix in ['','more/','last/','further/']:
        saved=load(S/(prefix+'browser.json'))
        policy=load(S/(prefix+'preflight.json'))
        opts=load(S/(prefix+'cases.json'))
        for k in ('community-'+str(n)for n in (509,1286,389,1137,1178,1798,174)):
            if k not in saved or saved[k]['result'] not in ('Network or CORS','Timeout'):continue
            assert policy[k]['result']=='Eligible' and policy[k]['url']==opts[k]['url']==saved[k]['url']
            assert opts[k].get('method','GET')=='GET'
            cases[k]=opts[k]
    def run(pair):
        k,p=pair
        try:
            data=serve.preview(p['url'],p)
            obj=data.get('data')
            if not obj or data['http']!=200:raise ValueError('Empty response')
            if p['format']=='json':
                if not isinstance(obj,(dict,list)) or (isinstance(obj,dict) and (obj.get('error') or obj.get('errors') or obj.get('success') is False)):
                    raise ValueError('Not a valid JSON response')
            else:
                if not str(obj).startswith('data:image/'):raise ValueError('Unexpected image shape')
            row=obj[0]if isinstance(obj,list)else obj
            return k,dict(result='Local read passed',kind=p['format'],url=p['url'],http=data['http'],fields=[v for v in row if re.fullmatch('[a-zA-Z][a-zA-Z0-9_.-]{0,40}',v) and not re.search('(?i)pass|name|credential|token|email|key|address|contact|auth|user|secret|phone|password|cookie',v)][:12]if isinstance(row,dict)else [])
        except (ValueError,serve.Problem)as e:return k,dict(result=str(e)[:92])
        except Exception as e:return k,dict(result=type(e).__name__)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3)as pool:out=dict(pool.map(run,cases.items()))
    write(S/'local.json',out)
    print({k:v['result'] for k,v in out.items()})
if __name__=='__main__':main()
