"""Local, bounded UI checks. Only reviewed public GET requests enter this harness."""
from backlog_fetch import *
from backlog_trials import BASE,LocalSite,DIST,ThreadingHTTPServer
from datetime import datetime,timezone
import backlog_trials as prev
EXTRA='extra' in sys.argv
FINAL='last' in sys.argv or EXTRA
MORE='more' in sys.argv or FINAL
sys.path.insert(0,str(HERE.parent))
from request_rules import prepare_plan
from serve import check_url
from community_routes import integer,field,choice
S=ROOT.parent/'second'
if MORE:
    S=S/('further' if EXTRA else 'last' if FINAL else 'more')
    S.mkdir(exist_ok=True)
PORT=8788 if EXTRA else 8790 if FINAL else 8792 if MORE else 8793
def approved():
    cases={}
    def trial(n,u,*args,fmt='json'):
        k='community-'+str(n)
        cases[k]=dict(url='https://'+u,format=fmt,fields=list(args),headers={'Accept':'application/json'} if fmt=='json' else {})
    if EXTRA:
        trial(1049,'futuresclock.com/data/contracts.json')
        trial(1137,'baconmockup.com/300/200',fmt='image')
        trial(1178,'whiskyhunter.net/api/auctions_data/')
        trial(1191,'cagepixel.com/api/daily.json')
        trial(1307,'worththerip.com/ev-snapshot.json')
        trial(1310,'zenlesscodes.com/api/codes')
        trial(1686,'tryhired.co/api/v1/careers/search?q=nurse')
        trial(1798,'openwhyd.org/hot?format=json&limit=3')
        trial(1901,'api.namedesk.app/v1/stats/tlds/com/months?limit=3')
        return cases
    if FINAL:
        trial(380,'cryptocurrency.cv/api/news')
        trial(387,'api.llama.fi/v2/chains')
        trial(389,'dudelytics.com/data/dpmi/current.json')
        return cases
    if MORE:
        trial(140,'api.ergoscan.me/api/v1/info')
        trial(608,'hostdealradar.com/api/agent/lookup?provider=namecheap')
        trial(941,'www.giggletime.app/embed/today?lang=en')
        trial(2044,'narkis.ai/api/profile-photo-specs')
        trial(2062,'kontests.net/api/v1/all')
        trial(2338,'clutchledger.com/data/tonight.json')
        return cases
    trial(94,'dummyimage.com/320x160/000/fff.png',fmt='image')
    trial(509,'24pullrequests.com/pull_requests/meta.json')
    trial(567,'discordtimestampgen.com/api/timestamp?datetime=2025-12-25T09%3A00%3A00-05%3A00&format=F',choice('format','Timestamp style','F f t T d D R'))
    trial(686,'api.qrserver.com/v1/create-qr-code/?size=150x150&data=Example',choice('size','Image dimensions','150x150 200x200 250x250'),fmt='image')
    trial(693,'api.qrdx.dev/v1/qr?data=Example&format=png&size=256',integer('size','Width in pixels',128,512),fmt='image')
    trial(1141,'coffee.alexflipnote.dev/random.json')
    trial(1196,'api.chucknorris.io/jokes/categories')
    trial(1286,'www.sudoku100.com/sudoku-img?width=320&format=png',integer('width','Width in pixels',300,600),fmt='image')
    trial(1444,'jaydemks.github.io/bidledger/api/c/ITA.json')
    trial(1503,'keyset.cloud/kurtaxe/v1/binz.json')
    trial(1650,'www.arbeitnow.com/api/job-board-api?page=1',integer('page','Page',1,5))
    trial(1739,'bytebrujo.github.io/modelfax/data/anthropic.json')
    trial(1782,'binaryjazz.us/wp-json/genrenator/v1/genre/3')
    trial(1985,'api.kanye.rest/')
    return cases
def targets():
    ids={r['id']:r for r in csv.DictReader((ROOT.parent/'second'/'baseline.csv').open(encoding='utf-8-sig'))}
    old=load(BASE/'requests.json')
    prior=load(ROOT/'preflight.json')
    batch={}
    for k,r in ids.items():
        if MORE or k not in old or k.startswith('world-'):continue
        if prior.get(k,{}).get('result') not in {'Eligible','Unable to confirm crawl policy','Robots policy returned HTTP 503','Cannot verify robots policy after redirect'}:continue
        if len(old[k])!=1 or old[k][0].get('method','GET')!='GET':continue
        batch[k]=old[k][0]
    for k,plan in approved().items():
        if k not in ids or ids[k]['tester']!='Browser only':raise ValueError(k)
        check_url(plan['url'])
        batch[k]=prepare_plan(plan)
    return batch
def prepare():
    # Reuse the original crawl rules and pacing without writing over the first QA run.
    batch=targets()
    prev.preset_rows=lambda retry:batch.items()
    prev.ROOT=S
    prev.prepare()
    write(S/'cases.json',batch)
def run():
    pre=load(S/'preflight.json')
    plans=load(S/'cases.json')
    allowed={k:{**v,'candidate':plans[k]}for k,v in pre.items()if v['result']=='Eligible'and k in plans and v.get('url')==plans[k]['url']}
    domains=sorted({'https://'+origin(v['url']) for v in allowed.values()})
    class Trial(LocalSite):
        def log_message(self,*args):pass
        def do_GET(self):
            if self.path!='/checks':return super().do_GET()
            script=(HERE/'backlog_trials.js').read_text().replace('@@ALLOWED@@',json.dumps(allowed).replace('<','\\u003c')).replace('const opt=plans[id]?.[0];','const opt=spec.candidate;')
            data=(DIST/'index.html').read_text().replace('</body>','<script>'+script+'</script></body>').encode()
            self.send_response(200)
            self.send_header('Content-Type','text/html; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Content-Security-Policy',"connect-src 'self' "+' '.join(domains)+"; form-action 'none'; frame-src 'none'")
            self.end_headers()
            self.wfile.write(data)
        def do_POST(self):
            if (self.path!='/record'or self.headers.get('Origin')!=f'http://localhost:{PORT}' or self.headers.get('Content-Type')!='application/json'):return self.send_error(403)
            size=int(self.headers.get('Content-Length',0))
            if not 0<size<160000:return self.send_error(400)
            data=json.loads(self.rfile.read(size))
            if set(data)!=set(allowed):return self.send_error(422)
            for k,row in data.items():
                if set(row)-{'result','fields','http','kind'} or not isinstance(row.get('result'),str) or len(row['result'])>80 or not all(re.fullmatch(r'[\w.-]{1,58}',x) for x in row.get('fields',[])):return self.send_error(422)
                row.update(date=datetime.now(timezone.utc).date().isoformat(),url=allowed[k]['url'])
            write(S/'browser.json',data)
            self.send_response(204);self.end_headers()
    with ThreadingHTTPServer(('127.0.0.1',PORT),Trial) as server:server.serve_forever()
if __name__=='__main__':
    os.umask(0o077)
    if 'prepare' in sys.argv:prepare()
    else:run()
