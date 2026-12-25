"""Private QA only. Preflight the existing single public read presets.
No text, personal values or secrets from a response leave the browser.
"""
from backlog_fetch import *
from datetime import datetime,timezone
from urllib.parse import urlunsplit
import time
from hashlib import sha256
BASE=HERE.parents[2]
sys.path.insert(0,str(BASE))
from preview_site import LocalSite,DIST,ThreadingHTTPServer
def preset_rows(retry=False):
    plans=load(BASE/'requests.json')
    queue=rows()
    if retry:
        worlds=load(ROOT/'world-status.json')
        targets={k for k,v in worlds.items() if v['result'] in {'verified_metadata','unconfirmed_shape','metadata_http_404','metadata_http_302'}}
        targets.update(k for k,v in load(ROOT/'browser.json').items() if v['result'] in {'Timeout','Provider HTTP 500'})
        repaired=ROOT/'updated_ids.json'
        if repaired.exists():targets.update(load(repaired))
    for k,r in queue.items():
        if k not in plans or (k not in targets if retry else r['basis']=='Shared protocol'):continue
        v=plans[k]
        if len(v)!=1:raise ValueError(k)
        trial=v[0]
        if trial.get('method','GET')!='GET' or trial.get('body') or not trial.get('url','').startswith('https://'):
            raise ValueError('Not a public default GET '+k)
        yield k,trial
def prepare(retry=False):
    groups=defaultdict(list)
    for k,v in preset_rows(retry):groups[origin(v['url'])].append((k,v))
    def group(l):
        checks={}
        host=origin(l[0][1]['url'])
        try:
            policy=f.robots('https://'+host)
        except Exception as ex:
            return {k:{'result':str(ex) if isinstance(ex,f.Refused) else 'Unable to confirm crawl policy'} for k,v in l}
        for k,trial in l:
            u=trial['url']
            try:
                f.clean(u)
                delay=1
                if policy:
                    rules,patterns=policy
                    if not rules.can_fetch(f.TOKEN,u) or any(f.disallowed(pat,unquote(u[len('https://'+host):])) for pat in patterns):raise f.Refused('Provider excludes automated check')
                    delay=max(1,rules.crawl_delay(f.TOKEN) or 0)
                    rate=rules.request_rate(f.TOKEN)
                    if rate:delay=max(delay,rate.seconds/max(1,rate.requests))
                    if delay>60:raise f.Refused('Long crawl delay')
                checks[k]=dict(result='Eligible',url=u,format=trial['format'],delay=delay)
            except f.Refused as ex:checks[k]={'result':str(ex)}
        return checks
    with ThreadPoolExecutor(10) as pool:
        checks={k:v for d in pool.map(group,groups.values()) for k,v in d.items()}
    write(ROOT/('retry-preflight.json' if retry else 'preflight.json'),checks)
    print(Counter(m['result'] for m in checks.values()),flush=True)
def run(retry=False):
    port=8795 if retry else 8794
    approved={k:v for k,v in load(ROOT/('retry-preflight.json' if retry else 'preflight.json')).items() if v['result']=='Eligible'}
    domains=sorted({'https://'+origin(v['url']) for v in approved.values()})
    class TestPage(LocalSite):
        def log_message(self,*args):pass
        def do_GET(self):
            if self.path!='/checks':return super().do_GET()
            script=(HERE/'backlog_trials.js').read_text().replace('@@ALLOWED@@',json.dumps(approved).replace('<','\\u003c'))
            data=(DIST/'index.html').read_text().replace('</body>','<script>'+script+'</script></body>').encode()
            self.send_response(200)
            self.send_header('Content-Type','text/html; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Content-Security-Policy',"connect-src 'self' "+' '.join(domains)+"; form-action 'none'; frame-src 'none'")
            self.end_headers()
            self.wfile.write(data)
        def do_POST(self):
            if (self.path!='/record' or self.headers.get('Origin')!=f'http://localhost:{port}'
                or self.headers.get('Content-Type')!='application/json'):
                return self.send_error(403)
            size=int(self.headers.get('Content-Length',0))
            if not 0<size<400000:return self.send_error(400)
            data=json.loads(self.rfile.read(size))
            if set(data)!=set(approved):return self.send_error(422)
            for sid,row in data.items():
                if (set(row)-{'result','fields','http','kind'} or not isinstance(row.get('result'),str)
                    or len(row['result'])>100 or not all(re.fullmatch(r'[\w.-]{1,58}',x) for x in row.get('fields',[]))):
                    return self.send_error(422)
                row['date']=datetime.now(timezone.utc).date().isoformat()
                row['url']=approved[sid]['url']
            write(ROOT/('retry-browser.json' if retry else 'browser.json'),data)
            self.send_response(204);self.end_headers()
    with ThreadingHTTPServer(('127.0.0.1',port),TestPage) as http:http.serve_forever()
# A second, independent check through the existing local preview implementation.
# Only failed browser reads with verified robots policies are eligible.
def diagnose():
    import serve
    history=load(ROOT/'browser.json')
    preflight=load(ROOT/'preflight.json')
    result={}
    retry=defaultdict(list)
    for sid,plan in preset_rows():
        if sid not in history or history[sid]['result']=='Passed':continue
        if preflight[sid].get('url')!=plan['url'] or preflight[sid]['result']!='Eligible':continue
        retry[origin(plan['url'])].append((sid,plan))
    def run_group(group):
        for i,(k,plan) in enumerate(group):
            if i:time.sleep(preflight[k]['delay']+0.5)
            try:
                response=serve.preview(plan['url'],plan)
                x=response['data']
                if not x or isinstance(x,dict) and (x.get('error') or x.get('errors') or x.get('success') is False):
                    result[k]={'result':'Empty or application error'}
                    continue
                item=x[0] if isinstance(x,list) else x
                fields=[key for key in item if re.fullmatch('[A-Za-z][A-Za-z0-9_.-]{0,57}',key) and not re.search('(?i)key|token|auth|cookie|email|phone|password|credential|person|contact|address|identity|secret|session',key)][:22] if isinstance(item,dict) else []
                result[k]={'result':'Local read passed','http':response['http'],'fields':fields}
            except serve.Problem as e:result[k]={'result':str(e)[:130],'http':e.http}
            except Exception as e:result[k]={'result':type(e).__name__}
    with ThreadPoolExecutor(3) as pool:list(pool.map(run_group,retry.values()))
    write(ROOT/'relay.json',result)
    print(Counter(r['result'] for r in result.values()))


if __name__=='__main__':
    os.umask(0o077)
    if 'prepare' in sys.argv:prepare('retry' in sys.argv)
    elif 'diagnose' in sys.argv:diagnose()
    else:run('retry' in sys.argv)
