import base64,os,copy
from pathlib import Path
import pytest
from core.service import dispatch,seal,unseal
from core.engine import current
from core.documents import extract,decode_pdf
from core.evaluation import run_suite
P=Path(__file__).resolve().parents[1]/'public'/'samples'
def pdf(name):return base64.b64encode((P/name).read_bytes()).decode()
def get_doc(name):return seal(extract(pdf(name),False))
def call(w,action,args=None,role='ap'):return dispatch({'action':action,'role':role,'workspace':w,'args':args or {}})
def boot():return dispatch({'action':'bootstrap'})['workspace']
def submit(w,name):return call(w,'process',{'document':get_doc(name),'filename':name})
def case(r):return next(c for c in r['workspace']['data']['cases'] if c['id']==r['case_id'])
def test_native_pdf():
    d=get_doc('happy.pdf')['data'];assert d['fields']['total']['value']=='1800.00';assert len(d['fields'])==11;assert d['lines'][0]['description']=='base freight'
def test_happy():
    c=case(submit(boot(),'happy.pdf'));assert current(c)['decision']=='CLEAR';assert not current(c)['payment_eligible']
def test_replay():
    x=submit(boot(),'happy.pdf');y=submit(x['workspace'],'happy.pdf');assert y['replay'] and x['case_id']==y['case_id'];assert len(y['workspace']['data']['cases'])==1
def test_scanned_resolution():
    x=submit(boot(),'edge-2.pdf');c=case(x)
    if not c['extraction']['fields']:pytest.skip('Local OCR unavailable')
    assert (current(c)['decision'],current(c)['supported'],current(c)['disputed'])==('HOLD','2650.00','150.00')
    cid=x['case_id'];y=call(x['workspace'],'attach',{'case_id':cid,'document':get_doc('unloading-receipt.pdf'),'filename':'receipt.pdf','charge':'unloading'})
    with pytest.raises(ValueError):call(y['workspace'],'verify',{'case_id':cid,'receipt_id':y['receipt_id'],'reason':'Inspected actual receipt'},'ap')
    z=call(y['workspace'],'verify',{'case_id':cid,'receipt_id':y['receipt_id'],'reason':'Inspected actual receipt'},'procurement');d=case(z)
    assert current(d)['decision']=='CLEAR';assert current(d)['supported']=='2800.00';assert d['decisions'][0]['decision']=='HOLD';assert len(d['decisions'])==2
    with pytest.raises(ValueError):call(z['workspace'],'verify',{'case_id':cid,'receipt_id':y['receipt_id'],'reason':'Repeat review'},'procurement')
def test_pending_vendor():
    x=submit(boot(),'pending-vendor.pdf');assert current(case(x))['decision']=='HOLD';y=call(x['workspace'],'vendor_review',{'vendor_id':'V-002','review':'approve','reason':'Reviewed fictional registry record'},'compliance');c=y['workspace']['data']['cases'][0];assert current(c)['decision']=='CLEAR';assert len(c['decisions'])==2
def test_bank_change():
    x=submit(boot(),'bank-change.pdf');assert current(case(x))['decision']=='HOLD';y=call(x['workspace'],'bank_request',{'vendor_id':'V-001','bank':'9811'});z=call(y['workspace'],'vendor_review',{'vendor_id':'V-001','review':'bank_verify','reason':'Reviewed fictional bank ownership'},'compliance');assert current(z['workspace']['data']['cases'][0])['decision']=='CLEAR'
def test_duplicate_base():
    x=submit(boot(),'happy.pdf');y=submit(x['workspace'],'duplicate.pdf');assert current(case(y))['decision']=='HOLD';assert any(r['id']=='I04' and r['status']=='HOLD' for r in current(case(y))['rules'])
def test_cumulative():
    x=submit(boot(),'goods-part-1.pdf');assert current(case(x))['decision']=='CLEAR';y=submit(x['workspace'],'goods-part-2.pdf');assert current(case(y))['decision']=='HOLD'
def test_tamper():
    x=boot();x['data']['vendors'][1]['status']='APPROVED';with_error=False
    with pytest.raises(ValueError):call(x,'evaluate')
def test_role_reject():
    with pytest.raises(ValueError):call(boot(),'vendor_review',{'vendor_id':'V-002','review':'approve','reason':'Unapproved reviewer'},'ap')
def test_invalid_pdf():
    with pytest.raises(ValueError):decode_pdf(base64.b64encode(b'not pdf').decode())
def test_policy_governance():
    x=submit(boot(),'happy.pdf');y=call(x['workspace'],'policy_propose',{'detention_cap':'300','reason':'Review changed contract terms'});pr=y['workspace']['data']['proposals'][0];assert pr['regression'][0]['before']=='CLEAR';z=call(y['workspace'],'policy_publish',{'id':pr['id'],'reason':'Independent policy review','acknowledge':True},'compliance');c=z['workspace']['data']['cases'][0];assert c['decisions'][0]['policy_version']==1 and current(c)['policy_version']==2

def test_control_suite():
    r=run_suite();assert r['passed']==r['total'];assert r['false_clearances']==0

def test_gemini_transport_contract(monkeypatch):
    import json
    from core import documents as m
    monkeypatch.setenv('GEMINI_API_KEY','unit-test-placeholder')
    class Response:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def read(self,*args):return json.dumps({'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps({'pages':[{'page':1,'text':'Invoice No: INV-1001'}],'fields':[{'name':'invoice_number','value':'INV-1001','quote':'Invoice No: INV-1001','page':1}]})}]}}],'usageMetadata':{'totalTokenCount':5}}).encode()
    def fake(req,timeout):
        assert 'generativelanguage.googleapis.com' in req.full_url
        assert req.get_header('X-goog-api-key')=='unit-test-placeholder'
        body=json.loads(req.data);assert body['contents'][0]['parts'][1]['inline_data']['mime_type']=='application/pdf';assert 'responseJsonSchema' in body['generationConfig'];return Response()
    monkeypatch.setattr(m.urllib.request,'urlopen',fake)
    d=m.extract(pdf('happy.pdf'),True);assert d['provider']['status']=='VERIFIED_RESPONSE';assert d['fields']['invoice_number']['value']=='INV-1001';assert not d['conflicts']

def test_visual_transcript_requires_confirmation(monkeypatch):
    from core import documents as m
    scan=m.extract(pdf('edge-2.pdf'),False)
    if not scan['pages'][0]['text']:pytest.skip('Need local OCR transcript for adapter unit fixture')
    monkeypatch.setattr(m,'local_ocr',lambda raw,pages:pages)
    monkeypatch.setattr(m,'provider',lambda raw:({'pages':[{'page':1,'text':scan['pages'][0]['text']}],'fields':[]},{'status':'VERIFIED_RESPONSE'}))
    d=m.extract(pdf('edge-2.pdf'),True);assert d['review_required'];x=call(boot(),'process',{'document':seal(d),'filename':'scan.pdf'});assert any(r['id']=='I01' and r['status']=='HOLD' for r in current(case(x))['rules'])
    y=call(x['workspace'],'confirm',{'case_id':x['case_id'],'reason':'Compared original PDF line by line'});assert not any(r['id']=='I01' and r['status']=='HOLD' for r in current(case(y))['rules']);assert current(case(y))['decision']=='HOLD'

def test_access_code_derived(monkeypatch):
    from core.service import access_code
    monkeypatch.setenv('GEMINI_API_KEY','unit-test-key');monkeypatch.delenv('DEMO_ACCESS_CODE',raising=False)
    assert len(access_code())==20 and access_code()!='unit-test-key';monkeypatch.setenv('DEMO_ACCESS_CODE','reviewer-only');assert access_code()=='reviewer-only'

def test_receipt_service_must_match():
    x=submit(boot(),'edge-2.pdf');c=case(x)
    if not c['extraction']['fields']:pytest.skip('Local OCR unavailable')
    with pytest.raises(ValueError):call(x['workspace'],'attach',{'case_id':x['case_id'],'document':get_doc('unloading-receipt.pdf'),'filename':'receipt.pdf','charge':'toll'})

def test_vendor_document_onboarding():
    x=call(boot(),'vendor_create',{'name':'Harbor Carrier LLC','tax':'94-7654321','bank':'3377'});vid=x['vendor_id'];w=x['workspace']
    with pytest.raises(ValueError):call(w,'vendor_review',{'vendor_id':vid,'review':'approve','reason':'Fictional independent review'},'compliance')
    for kind in ('registration','tax','bank'):
        z=call(w,'vendor_attach',{'vendor_id':vid,'kind':kind,'document':get_doc('vendor-'+kind+'.pdf'),'filename':kind+'.pdf'});w=z['workspace']
    r=call(w,'vendor_review',{'vendor_id':vid,'review':'approve','reason':'Reviewed all three fictional source documents'},'compliance');v=next(v for v in r['workspace']['data']['vendors'] if v['id']==vid);assert v['status']=='APPROVED' and len(v['documents'])==3

def test_create_and_amend_obligation():
    w=boot();x=call(w,'obligation_create',{'id':'PO-9999','shipment':'ATL-9999','vendor':'V-001','kind':'freight','base':'100','limit':'150','hours':0,'delivered':True,'reason':'Fictional signed contract'},'procurement');o=next(o for o in x['workspace']['data']['obligations'] if o['id']=='PO-9999');assert o['base']=='100.00'
    y=call(x['workspace'],'obligation_amend',{'id':'PO-9999','base':'120','limit':'150','reason':'Synthetic amendment received'},'procurement');o=next(o for o in y['workspace']['data']['obligations'] if o['id']=='PO-9999');assert o['base']=='120.00' and o['versions'][0]['base']=='100.00'

def test_corrected_invoice_lineage(tmp_path):
    from scripts.generate_samples import invoice
    old=tmp_path/'old.pdf';new=tmp_path/'new.pdf';invoice(old,'INV-CORRECT','PO-1001','ATL-1001',total='1900.00');invoice(new,'INV-CORRECT','PO-1001','ATL-1001')
    a=call(boot(),'process',{'document':seal(extract(base64.b64encode(old.read_bytes()).decode(),False)),'filename':'old.pdf'});assert current(case(a))['decision']=='HOLD';b=call(a['workspace'],'replace_invoice',{'case_id':a['case_id'],'document':seal(extract(base64.b64encode(new.read_bytes()).decode(),False)),'filename':'new.pdf','reason':'Corrected total from vendor'});c=case(b);assert current(c)['decision']=='CLEAR' and len(c['versions'])==1 and len(c['decisions'])==2
