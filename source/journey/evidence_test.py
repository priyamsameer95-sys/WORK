"""Read-only browser test fixture. Run python3 -B source/journey/evidence_test.py
and open http://localhost:8797/audit in a browser. No provider traffic or deploy.
"""
import sys
from pathlib import Path
BASE=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(BASE))
from preview_site import LocalSite, DIST, ThreadingHTTPServer

class Audit(LocalSite):
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path!='/audit':return super().do_GET()
        client=(Path(__file__).with_suffix('.js')).read_text()
        shell=(DIST/'index.html').read_text().replace('</body>','<script>'+client+'</script></body>')
        data=shell.encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Content-Security-Policy',"connect-src 'self'; img-src 'self' data: blob:; frame-src 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)
if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',8797),Audit) as server:server.serve_forever()
