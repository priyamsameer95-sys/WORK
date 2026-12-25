"""Local opt-in integration test for the approved, bounded public GETs only.
Start after publish.py. The production tester runs inside the browser and never
prints payloads to the results list. Never add this page to the static release.
"""
import sys,json,html
from pathlib import Path
from urllib.parse import urlsplit
BASE=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(BASE))
from preview_site import LocalSite,DIST,ThreadingHTTPServer

class TestPage(LocalSite):
    def do_GET(self):
        if self.path!='/checks':return super().do_GET()
        allowed=json.loads((Path(__file__).parent/'intake'/'trials.json').read_text())
        domains=sorted({'https://'+urlsplit(d['url']).netloc for d in allowed.values()})
        body="""<main style="margin:32px;font:16px/1.55 system-ui">
        <h1>Browser demo checks</h1>
        <p>Send one public request per listed demo. Only default inputs are used.</p>
        <button type="button" id="verify">Check public examples</button>
        <pre id="auditProgress">Ready</pre></main><script>
        document.getElementById('verify').onclick=async function(){
          this.disabled=true;
          const panel=document.getElementById('auditProgress');
          const approved=@@ALLOWED@@;
          const queue=Object.entries(approved);
          const results={total:queue.length,completed:0,ok:[],failures:[]};
          const show=()=>panel.textContent=JSON.stringify(results,null,2);
          async function next(){
            while(queue.length){
              const [id,spec]=queue.shift();
              try{
                const plan=plans[id]?.[0];
                if(!plan||plan.url!==spec.url||plan.method&&plan.method!=='GET'||plan.headers)throw Error('No eligible request');
                const result=await (await hostedRead(plan,AbortSignal.timeout(18000))).json();
                if(spec.format==='json'){
                  const data=typeof result.rawJSON==='string'?JSON.parse(result.rawJSON):result.rawJSON;
                  if(!data||data.error||data.success===false||data.errors?.length)throw Error('Application error');
                }
                if(!result||result.error||result.data==null&&result.rawJSON==null)throw Error('No response body');
                results.ok.push(id);
              }catch(e){results.failures.push([id,e.message])}
              results.completed++;show();
            }
          }
          await Promise.all([next(),next(),next()]);show();
        };
        </script>""".replace('@@ALLOWED@@',json.dumps(allowed).replace('<','\\u003c'))
        data=(DIST/'index.html').read_text().replace('</body>',body+'</body>').encode()
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Content-Security-Policy',"connect-src 'self' "+' '.join(domains)+"; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)
if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',8796),TestPage) as server:server.serve_forever()
