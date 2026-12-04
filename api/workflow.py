from http.server import BaseHTTPRequestHandler
import os,json,hmac,traceback
from urllib.parse import urlsplit
from core.service import dispatch,LIMIT,access_code
from core.shared import mode,shared_enabled,dispatch_shared,Conflict,Unauthorized

class handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,status,payload):
        body=json.dumps(payload,ensure_ascii=False).encode('utf-8'); self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Content-Length',str(len(body))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.end_headers(); self.wfile.write(body)
    def do_GET(self): self.reply(200,{'status':'ok','storage':mode(),'shadow_mode':True,'provider_configured':bool(os.getenv('GEMINI_API_KEY')),'access_code_required':bool(access_code()) and not shared_enabled(),'role_login_required':shared_enabled()})
    def do_POST(self):
        try:
            origin=self.headers.get('Origin'); host=self.headers.get('Host','').lower(); expected=os.getenv('PUBLIC_ORIGIN','')
            if origin and ((expected and origin!=expected) or (not expected and urlsplit(origin).netloc.lower()!=host)):
                self.reply(403,{'error':'Cross-origin request rejected.'}); return
            if self.headers.get('Sec-Fetch-Site')=='cross-site': self.reply(403,{'error':'Cross-site request rejected.'}); return
            code=access_code(); supplied=self.headers.get('X-Demo-Access','')
            if not shared_enabled() and code and not hmac.compare_digest(code,supplied): self.reply(401,{'error':'Demo access code required or incorrect.'}); return
            if 'application/json' not in self.headers.get('Content-Type',''): self.reply(415,{'error':'Expected JSON.'}); return
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=LIMIT: self.reply(413,{'error':'Request is too large.'}); return
            p=json.loads(self.rfile.read(length)); ip=self.headers.get('x-vercel-forwarded-for') or self.client_address[0]
            self.reply(200,dispatch_shared(p,self.headers.get('X-Demo-Session',''),ip) if shared_enabled() else dispatch(p,ip))
        except Unauthorized as ex: self.reply(401,{'error':str(ex)})
        except Conflict as ex: self.reply(409,{'error':str(ex)})
        except (ValueError,TypeError,KeyError,OverflowError) as ex: self.reply(400,{'error':str(ex)[:400]})
        except Exception: self.reply(500,{'error':'The workflow could not complete safely. Retry or inspect the input.'})
