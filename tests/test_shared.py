import base64,concurrent.futures
from pathlib import Path
import pytest
from core.shared import dispatch_shared,role_password,session_role,Conflict,Unauthorized,Store,SQLiteStore
from core.engine import current
from core.service import dispatch,seal
from core.documents import extract
P=Path(__file__).resolve().parents[1]/'public'/'samples'
@pytest.fixture
def setup(monkeypatch,tmp_path):
    monkeypatch.delenv('NEON_DATABASE_URL',raising=False);monkeypatch.delenv('VERCEL',raising=False);monkeypatch.setenv('LOCAL_SQLITE_PATH',str(tmp_path/'shared.sqlite'));monkeypatch.setenv('APP_SIGNING_SECRET','isolated-test-secret-not-for-deployment');monkeypatch.delenv('GEMINI_API_KEY',raising=False)
    def call(action,role='ap',token=None,args=None,revision=None):return dispatch_shared({'action':action,'role':role,'args':args or {},'revision':revision},token,'test-'+action)
    tokens={r:call('login',args={'role':r,'password':role_password(r)})['session'] for r in ('ap','procurement','compliance','auditor')}
    return call,tokens

def read_file(name):return base64.b64encode((P/name).read_bytes()).decode()
def ext(call,t,name):return call('extract',token=t,args={'pdf':read_file(name),'use_ai':False})['document']
def test_shared_login_and_role_override(setup):
    call,t=setup
    with pytest.raises(Unauthorized):call('login',args={'role':'procurement','password':'wrong'})
    with pytest.raises(Unauthorized):call('read',token='invalid')
    assert session_role(t['ap'])=='ap'
    s=call('read',token=t['ap'])['workspace']['data']
    with pytest.raises(ValueError):call('vendor_review',role='compliance',token=t['ap'],revision=s['revision'],args={'vendor_id':'V-002','review':'approve','reason':'Fake authority attempt'})
    assert call('read',token=t['auditor'])['workspace']['data']['vendors'][1]['status']=='PENDING'
def test_shared_cross_role_reassessment_and_document(setup):
    call,t=setup; d=ext(call,t['ap'],'edge-2.pdf')
    if not d['data']['fields']:pytest.skip('Local OCR unavailable')
    a=call('process',token=t['ap'],revision=0,args={'document':d,'filename':'scan.pdf'});cid=a['case_id'];assert current(a['workspace']['data']['cases'][0])['disputed']=='150.00'
    doc=ext(call,t['ap'],'unloading-receipt.pdf');b=call('attach',token=t['ap'],revision=1,args={'case_id':cid,'document':doc,'filename':'receipt.pdf','charge':'unloading'})
    assert call('document',token=t['procurement'],args={'hash':doc['data']['hash']})['pdf']==read_file('unloading-receipt.pdf')
    c=call('verify',token=t['procurement'],revision=2,args={'case_id':cid,'receipt_id':b['receipt_id'],'reason':'Inspected receipt against shipment'});s=call('read',token=t['ap'])['workspace']['data'];assert current(s['cases'][0])['decision']=='CLEAR';assert len(s['cases'][0]['decisions'])==2;assert s['revision']==3
    with pytest.raises(Conflict):call('reassess',token=t['ap'],revision=1,args={'case_id':cid})
def test_distinct_concurrent_shadow_claims(setup):
    call,t=setup; docs=[ext(call,t['ap'],f'goods-part-{i}.pdf') for i in (1,2)];call('read',token=t['ap'])
    def submit(i):
        try:return call('process',token=t['ap'],revision=0,args={'document':docs[i],'filename':f'goods-{i}.pdf'})
        except Conflict:return None
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(submit,range(2)))
    assert sum(x is not None for x in results)==1
    loser=results.index(None);retry=call('process',token=t['ap'],revision=1,args={'document':docs[loser],'filename':f'goods-{loser}.pdf'})
    assert sorted(current(c)['decision'] for c in retry['workspace']['data']['cases'])==['CLEAR','HOLD']
    assert sum(float(current(c)['total']) for c in retry['workspace']['data']['cases'] if current(c)['decision']=='CLEAR')<=1000
