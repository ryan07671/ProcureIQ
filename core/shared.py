"""Optional shared workspace. Browser-only edition needs no database.
SQLite is for local verification only; Neon SQL-over-HTTPS provides persistent cloud storage.
All state mutations use optimistic compare-and-swap on a single synthetic workspace.
"""
import os,sqlite3,json,hashlib,hmac,base64,time,re,urllib.request,urllib.error
from urllib.parse import urlsplit
from .service import dispatch,seal,signature,secret,unseal
from .seed import seed
from .documents import decode_pdf
ROLES=('ap','procurement','compliance','auditor')
class Conflict(ValueError): pass
class Unauthorized(ValueError): pass

def mode():
    if os.getenv('NEON_DATABASE_URL'):return 'neon'
    if os.getenv('LOCAL_SQLITE_PATH') and not os.getenv('VERCEL'):return 'sqlite'
    return 'browser-local'
def shared_enabled():return mode()!='browser-local'
def configured_secret():return os.getenv('APP_SIGNING_SECRET','').strip() or os.getenv('GEMINI_API_KEY','').strip()
def role_password(role):
    if role not in ROLES:raise Unauthorized('Invalid demo role.')
    custom=os.getenv('DEMO_'+role.upper()+'_PASSWORD','').strip(); key=configured_secret()
    if not key:raise Unauthorized('Configure GEMINI_API_KEY or APP_SIGNING_SECRET before enabling shared mode.')
    return custom or hmac.new(key.encode(),('procureiq-role-v1:'+role).encode(),hashlib.sha256).hexdigest()[:24]
def login(role,password):
    if not isinstance(password,str) or not hmac.compare_digest(role_password(role),password):raise Unauthorized('Incorrect role credentials.')
    token=seal({'kind':'session','role':role,'exp':int(time.time())+12*3600,'nonce':os.urandom(12).hex()})
    return base64.urlsafe_b64encode(json.dumps(token,separators=(',',':')).encode()).decode().rstrip('=')
def session_role(token):
    try:
        if not isinstance(token,str) or len(token)>2000:raise ValueError()
        data=unseal(json.loads(base64.urlsafe_b64decode(token+'='*(-len(token)%4))))
        if data['kind']!='session' or data['role'] not in ROLES or data['exp']<time.time():raise ValueError()
        return data['role']
    except Exception:raise Unauthorized('Sign in with your demo role credentials.')

class SQLiteStore:
    def __init__(self,path):self.path=path
    def query(self,sql,params=()):
        # Shared SQL uses numbered placeholders; SQLite accepts ?N.
        sql=re.sub(r'\$(\d+)',r'?\1',sql)
        with sqlite3.connect(self.path,timeout=10) as c:
            c.row_factory=sqlite3.Row;cur=c.execute(sql,params);rows=[dict(r) for r in cur.fetchall()] if cur.description else [];c.commit();return rows

class NeonStore:
    def __init__(self,url):
        parts=urlsplit(url);host=parts.hostname or ''
        if parts.scheme not in ('postgres','postgresql') or not host.endswith('.neon.tech') or not parts.username or not parts.password:raise ValueError('NEON_DATABASE_URL must be a Neon PostgreSQL connection string.')
        self.url=url;self.endpoint='https://'+host+'/sql'
    def query(self,sql,params=()):
        body=json.dumps({'query':sql,'params':[str(x) if isinstance(x,int) else x for x in params]},ensure_ascii=False).encode()
        req=urllib.request.Request(self.endpoint,data=body,headers={'Content-Type':'application/json','Neon-Connection-String':self.url,'Neon-Raw-Text-Output':'true','Neon-Array-Mode':'false'},method='POST')
        try:
            with urllib.request.urlopen(req,timeout=12) as r: result=json.loads(r.read(4_000_000))
            rows=result.get('rows',[])
            if rows and not isinstance(rows[0],dict):
                names=[f['name'] for f in result['fields']];rows=[dict(zip(names,r)) for r in rows]
            return rows
        except Exception:raise RuntimeError('Shared database query failed. Check connection, migration and service availability.') from None

class Store:
    def __init__(self,adapter):self.a=adapter
    def migrate(self):
        self.a.query('CREATE TABLE IF NOT EXISTS procureiq_workspace (id TEXT PRIMARY KEY, revision INTEGER NOT NULL, state TEXT NOT NULL)')
        self.a.query('CREATE TABLE IF NOT EXISTS procureiq_documents (hash TEXT PRIMARY KEY, pdf TEXT NOT NULL)')
    def read(self):
        rows=self.a.query('SELECT revision,state FROM procureiq_workspace WHERE id=$1',('atlas-demo',))
        if not rows:
            self.a.query('INSERT INTO procureiq_workspace (id,revision,state) VALUES ($1,$2,$3) ON CONFLICT (id) DO NOTHING',('atlas-demo',0,json.dumps(seed(),ensure_ascii=False)))
            rows=self.a.query('SELECT revision,state FROM procureiq_workspace WHERE id=$1',('atlas-demo',))
        data=json.loads(rows[0]['state']);assert int(rows[0]['revision'])==data['revision'];return data
    def cas(self,old,new):
        rows=self.a.query('UPDATE procureiq_workspace SET state=$1,revision=$2 WHERE id=$3 AND revision=$4 RETURNING revision',(json.dumps(new,ensure_ascii=False,separators=(',',':')),new['revision'],'atlas-demo',old))
        if not rows:raise Conflict('Workspace changed since you opened it. Refresh and retry the action.')
    def put_doc(self,hash,pdf):self.a.query('INSERT INTO procureiq_documents (hash,pdf) VALUES ($1,$2) ON CONFLICT (hash) DO NOTHING',(hash,pdf))
    def get_doc(self,hash):
        rows=self.a.query('SELECT pdf FROM procureiq_documents WHERE hash=$1',(hash,));return rows[0]['pdf'] if rows else None

def store():
    m=mode()
    if m=='sqlite':
        s=Store(SQLiteStore(os.environ['LOCAL_SQLITE_PATH']));s.migrate();return s
    if m=='neon':return Store(NeonStore(os.environ['NEON_DATABASE_URL']))
    raise RuntimeError('Shared mode is not configured.')

def dispatch_shared(p,token,ip):
    if not isinstance(p,dict):raise ValueError('Expected JSON object.')
    action=p.get('action');args=p.get('args') or {}
    if action=='login':return {'session':login(args.get('role'),args.get('password')),'role':args['role']}
    role=session_role(token);p=dict(p,role=role);s=store()
    if action in ('bootstrap','read','status'):
        return {'workspace':seal(s.read()),'provider_configured':bool(os.getenv('GEMINI_API_KEY')),'storage':mode(),'role':role}
    if action in ('extract','manual_extract'):
        j=dispatch(p,ip);d=j['document']['data'];s.put_doc(d['hash'],args['pdf']);return j
    if action=='document':
        h=args.get('hash','');data=s.read();refs={c['extraction']['hash'] for c in data['cases']}|{r['hash'] for c in data['cases'] for r in c['receipts']}|{r['hash'] for v in data['vendors'] for r in v.get('documents',[])}|{v['extraction']['hash'] for c in data['cases'] for v in c.get('versions',[])}
        if h not in refs:raise ValueError('Document is not linked to a visible case.')
        pdf=s.get_doc(h)
        if not pdf:raise ValueError('Document unavailable.')
        return {'pdf':pdf}
    if action=='reset':raise Unauthorized('Shared workspace reset is disabled. Use a separate synthetic database for rehearsal.')
    data=s.read();expected=p.get('revision');
    if type(expected)!=int or expected!=data['revision']:raise Conflict('Workspace changed since you opened it. Refresh and retry the action.')
    # Ignore any client-supplied workspace or role. Only signed extraction results
    # from this backend can enter the authoritative, revision-checked state.
    j=dispatch(dict(p,workspace=seal(data)),ip);s.cas(expected,j['workspace']['data']);return j
