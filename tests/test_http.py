import json,os,sys,time,subprocess,urllib.request,urllib.error,base64
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1]
@pytest.fixture
def server():
    import socket
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    env={**os.environ,'GEMINI_API_KEY':'','DEMO_ACCESS_CODE':'test-reviewer-secret','NEON_DATABASE_URL':'','LOCAL_SQLITE_PATH':''}
    p=subprocess.Popen([sys.executable,'dev_server.py',str(port)],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    url=f'http://127.0.0.1:{port}'
    try:
        for _ in range(30):
            try:
                with urllib.request.urlopen(url+'/api/workflow',timeout=1):break
            except Exception:time.sleep(.1)
        yield url
    finally:p.terminate();p.wait(timeout=5)

def request(url,payload=None,headers=None):
    req=urllib.request.Request(url,data=json.dumps(payload).encode() if payload is not None else None,headers=headers or {},method='POST' if payload is not None else 'GET')
    try:
        with urllib.request.urlopen(req,timeout=15) as r:return r.status,json.loads(r.read())
    except urllib.error.HTTPError as r:return r.code,json.loads(r.read())

def test_public_status_and_access(server):
    url=server+'/api/workflow';status,data=request(url);assert status==200 and data['access_code_required'];assert request(url,{'action':'bootstrap'},{'Content-Type':'application/json'})[0]==401
    h={'Content-Type':'application/json','X-Demo-Access':'test-reviewer-secret','Origin':server};assert request(url,{'action':'bootstrap'},h)[0]==200
    h['Origin']='https://attacker.invalid';assert request(url,{'action':'bootstrap'},h)[0]==403

def test_http_pdf_flow(server):
    url=server+'/api/workflow';h={'Content-Type':'application/json','X-Demo-Access':'test-reviewer-secret','Origin':server};w=request(url,{'action':'bootstrap'},h)[1]['workspace'];pdf=base64.b64encode((ROOT/'public/samples/happy.pdf').read_bytes()).decode();status,d=request(url,{'action':'extract','role':'ap','args':{'pdf':pdf,'use_ai':False}},h);assert status==200
    status,r=request(url,{'action':'process','role':'ap','workspace':w,'args':{'document':d['document'],'filename':'happy.pdf'}},h);assert status==200 and r['workspace']['data']['cases'][0]['decisions'][-1]['decision']=='CLEAR'
    assert request(url,{'action':'extract','role':'ap','args':{'pdf':'notpdf','use_ai':False}},h)[0]==400
