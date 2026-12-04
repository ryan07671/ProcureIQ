from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import os,sys
ROOT=Path(__file__).resolve().parent
# Read only local .env, without logging secrets.
if (ROOT/'.env').exists():
    for line in (ROOT/'.env').read_text().splitlines():
        if '=' in line and not line.strip().startswith('#'):
            k,v=line.split('=',1); os.environ.setdefault(k.strip(),v.strip().strip('"').strip("'"))
from api.workflow import handler
class Server(handler,SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(ROOT/'public'),**kw)
    def do_GET(self):
        if self.path.split('?')[0]=='/api/workflow': return handler.do_GET(self)
        return SimpleHTTPRequestHandler.do_GET(self)
    def do_POST(self):
        if self.path.split('?')[0]=='/api/workflow': return handler.do_POST(self)
        self.send_error(404)
    def log_message(self,*a): pass
    def end_headers(self):
        self.send_header('X-Content-Type-Options','nosniff'); super().end_headers()
if __name__=='__main__':
    port=int(sys.argv[1]) if len(sys.argv)>1 else 8000
    print(f'ProcureIQ at http://127.0.0.1:{port}',flush=True); ThreadingHTTPServer(('127.0.0.1',port),Server).serve_forever()
