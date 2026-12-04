from copy import deepcopy
from .seed import seed
from .engine import new_case, current, verify_receipt, attach_receipt, review_vendor
from .documents import parse_fields,parse_lines
from hashlib import sha256

def synthetic_doc(text):
    pages=[{'page':1,'text':text,'source':'Synthetic control fixture'}]; fields,conflicts=parse_fields(pages)
    return {'hash':sha256(text.encode()).hexdigest(),'pages':pages,'fields':fields,'lines':parse_lines(pages),'conflicts':conflicts,'review_required':False,'confirmed':False,'provider':{'status':'SKIPPED'},'latency_ms':0}
def doc(no='T-001',po='PO-1001',shipment='ATL-1001',vendor='Northstar Freight LLC',tax='91-1234567',bank='4821',lines='Base freight: 1800.00',subtotal='1800.00',total='1800.00',currency='USD'):
    return synthetic_doc(f'Invoice No: {no}\nInvoice Date: 2026-11-20\nVendor: {vendor}\nTax ID: {tax}\nBank Last4: {bank}\nPO Number: {po}\nShipment ID: {shipment}\nCurrency: {currency}\n{lines}\nSubtotal: {subtotal}\nTax: 0.00\nTotal Due: {total}')
def freight(): return doc(po='PO-1002',shipment='ATL-0084',lines='Base freight: 2400.00\nDetention: 250.00\nUnloading: 150.00',subtotal='2800.00',total='2800.00')
def pending():return doc(po='PO-1003',shipment='ATL-1003',vendor='Blue Ridge Transport LLC',tax='92-7654321',bank='7310',lines='Base freight: 1500.00',subtotal='1500.00',total='1500.00')
def goods(no,qty):return doc(no=no,po='PO-1005',shipment='ATL-1005',vendor='Summit Supply LLC',tax='93-1234567',bank='9950',lines=f'Industrial filters | {qty} | 100.00 | {qty*100}.00',subtotal=f'{qty*100}.00',total=f'{qty*100}.00')
def run_suite():
    results=[]
    def check(name,expected,fn):
        s=seed(); actual=fn(s); results.append({'name':name,'expected':expected,'actual':actual,'passed':expected==actual})
    def submit(s,d):return new_case(s,d,'control-fixture.pdf')[0]
    def evaluate(s,d):return current(submit(s,d))['decision']
    check('Approved freight invoice','CLEAR',lambda s:evaluate(s,doc()))
    check('Pending carrier','HOLD',lambda s:evaluate(s,pending()))
    def approved(s):
        c=submit(s,pending()); review_vendor(s,s['vendors'][1],'approve','Reviewed fictional vendor master');return current(c)['decision']
    check('Vendor approval event','CLEAR',approved)
    check('Missing unloading receipt','HOLD',lambda s:evaluate(s,freight()))
    def resolved(s):
        c=submit(s,freight());r=attach_receipt(s,c,synthetic_doc('Receipt No: UR-0084\nShipment ID: ATL-0084\nReceipt Amount: 150.00\nService: Unloading\nCurrency: USD'),'receipt.pdf','unloading');verify_receipt(s,c,r['id'],'Receipt inspected and matches shipment.');return current(c)['decision']
    check('Receipt verification event','CLEAR',resolved)
    check('New bank details','HOLD',lambda s:evaluate(s,doc(bank='9999')))
    check('Arithmetic error','HOLD',lambda s:evaluate(s,doc(total='1900.00')))
    check('Currency mismatch','HOLD',lambda s:evaluate(s,doc(currency='EUR')))
    check('Unknown PO','HOLD',lambda s:evaluate(s,doc(po='PO-X')))
    def duplicate(s):submit(s,doc());return evaluate(s,doc(no='T-002'))
    check('Changed-number base freight duplicate','HOLD',duplicate)
    def repeated_id(s):submit(s,doc());return evaluate(s,doc(total='1801.00'))
    check('Repeated vendor invoice identifier','REJECT',repeated_id)
    def cumulative(s):submit(s,goods('G-001',6));return evaluate(s,goods('G-002',5))
    check('Cumulative goods overbilling','HOLD',cumulative)
    check('Valid partial goods invoice','CLEAR',lambda s:evaluate(s,goods('G-001',6)))
    def undelivered(s):s['obligations'][0]['delivered']=False;return evaluate(s,doc())
    check('Unconfirmed delivery','HOLD',undelivered)
    return {'total':len(results),'passed':sum(x['passed'] for x in results),'blocking':sum(x['expected']!='CLEAR' for x in results),'false_clearances':sum(x['expected']!='CLEAR' and x['actual']=='CLEAR' for x in results),'cases':results}
