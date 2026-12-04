from decimal import Decimal
from datetime import datetime, timezone, date
from uuid import uuid4
from copy import deepcopy
import re, json, time
from .documents import amount, norm, receipt_fields
from .seed import seed

def now(): return datetime.now(timezone.utc).isoformat(timespec='milliseconds')
def uid(prefix): return prefix+'-'+uuid4().hex[:12].upper()
def money(x): return Decimal(str(x))
def fmt(x): return f'{x:.2f}'
def find(rows,id):
    v=next((x for x in rows if x['id']==id),None)
    if v is None: raise ValueError('Record not found.')
    return v

def field(doc,key): return doc.get('fields',{}).get(key,{}).get('value')
def canon(s): return re.sub(r'[^a-z0-9]','',str(s).casefold())
def event(state,case,stage,detail,actor='system'):
    e={'id':uid('EV'),'case_id':case,'stage':stage,'detail':detail,'actor':actor,'at':now()}; state['events'].append(e); return e

def current(c): return c['decisions'][-1] if c.get('decisions') else None

def policy(s): return s['policies'][-1]

def reconcile(state,case,trigger='Invoice received'):
    start=time.monotonic(); d=case['extraction']; rules=[]; policy_v=policy(state); cid=case['id']; run=uid('RUN')
    def rule(id,status,detail,evidence=None): rules.append({'id':id,'status':status,'detail':detail,'evidence':evidence or []})
    def stage(name,detail): return event(state,cid,name,detail)
    stage('PLAN',f'{trigger}. Select applicable invoice and vendor controls under AOP v{policy_v["version"]}.')
    fs=d['fields']; lines=d['lines']; required=['invoice_number','invoice_date','vendor_name','tax_id','currency','subtotal','tax','total']; missing=[k for k in required if not field(d,k)]
    try: date.fromisoformat(str(field(d,'invoice_date')))
    except ValueError: missing.append('valid ISO invoice date')
    ev=[f'{k} · page {v["page"]}' for k,v in fs.items() if k in required]
    rule('I01','HOLD' if missing or d['conflicts'] or (d['review_required'] and not d['confirmed']) else 'PASS', 'Missing/invalid: '+', '.join(missing) if missing else 'Conflicting source fields: '+', '.join(d['conflicts']) if d['conflicts'] else 'Visual transcript requires AP confirmation against original PDF.' if d['review_required'] and not d['confirmed'] else 'Critical fields present and source references recorded.',ev)
    stage('DOCUMENT','Validated extracted fields and source references.')
    name=field(d,'vendor_name'); tax=field(d,'tax_id'); matches=[v for v in state['vendors'] if canon(v['name'])==canon(name) and canon(v['tax'])==canon(tax) and name and tax]; vendor=matches[0] if len(matches)==1 else None
    case['vendor_id']=vendor['id'] if vendor else None
    rule('V02','PASS' if vendor else 'HOLD','Unique legal name and tax identity match.' if vendor else 'No unique matching vendor legal name and tax identifier.', ['Vendor master '+vendor['id']] if vendor else [])
    rule('V01','PASS' if vendor and vendor['status']=='APPROVED' else 'HOLD','Vendor is active and approved.' if vendor and vendor['status']=='APPROVED' else 'Vendor not approved or identity unresolved.')
    if vendor:
        try: require_vendor_docs(vendor); compliance=True
        except ValueError: compliance=False
        rule('V04','PASS' if compliance else 'HOLD','Required synthetic compliance evidence is consistent.' if compliance else 'Vendor compliance evidence is missing, inconsistent or expired.')
    bank=field(d,'bank_last4'); bankok=bool(vendor and not vendor.get('pending_bank') and (not bank or bank==vendor['bank']))
    rule('V03','PASS' if bankok else 'HOLD','No change to synthetic verified bank master.' if bankok else 'Bank details differ or a bank change is awaiting independent verification.')
    if vendor:
        dupbank=any(v['id']!=vendor['id'] and v['bank']==vendor['bank'] for v in state['vendors'])
        rule('V05','HOLD' if dupbank else 'PASS','Shared masked bank suffix requires review.' if dupbank else 'No shared synthetic bank suffix.')
    stage('VENDOR','Checked vendor identity, eligibility and bank consistency.')
    po=field(d,'po_number'); shipment=field(d,'shipment'); allobs=state['obligations']; obs=[o for o in allobs if vendor and o['vendor']==vendor['id'] and (not po or canon(o['id'])==canon(po)) and (not shipment or canon(o['shipment'])==canon(shipment))]
    if not po and not shipment: obs=[]
    ob=obs[0] if len(obs)==1 else None; case['obligation_id']=ob['id'] if ob else None
    rule('I05','PASS' if ob else 'HOLD',f'Authorised obligation {ob["id"]} matched.' if ob else 'No unique authorised obligation; confirm PO or shipment.',[ob['id']] if ob else [])
    rule('I03','PASS' if ob and field(d,'currency')==ob['currency'] else 'HOLD','Currency matches obligation.' if ob and field(d,'currency')==ob['currency'] else 'Currency mismatch or unresolved obligation.')
    rule('I07','PASS' if ob and ob['delivered'] else 'HOLD','Delivery/receipt confirmed in synthetic procurement master.' if ob and ob['delivered'] else 'Service completion not established.')
    stage('OBLIGATION','Matched authorised procurement record and checked fulfilment.')
    total=money(field(d,'total') or '0'); subtotal=money(field(d,'subtotal') or '0'); taxmoney=money(field(d,'tax') or '0'); line_sum=sum((money(l['amount']) for l in lines),Decimal(0))
    arithmetic=bool(lines and subtotal+taxmoney==total and line_sum==subtotal and total>0)
    rule('I02','PASS' if arithmetic else 'HOLD','Line amounts, subtotal, tax and total reconcile.' if arithmetic else 'Missing lines or arithmetic mismatch.')
    # Tax is not contract-authorised in the synthetic USD profiles; hold rather than infer.
    if taxmoney: rule('I08T','HOLD','Nonzero tax requires contract-specific approval; no tax rule in this demo.')
    priors=[c for c in state['cases'] if c['id']!=cid and current(c) and current(c)['decision']=='CLEAR' and c.get('obligation_id')==case['obligation_id']]
    prevsum=sum((money(current(c)['total']) for c in priors),Decimal(0)); supported=Decimal(0); unsupported=[]; seen=set(); confirmed_receipts=[r for r in case.get('receipts',[]) if r['status']=='VERIFIED']
    duplicate_invoice=any(c['id']!=cid and c.get('vendor_id')==case['vendor_id'] and vendor and canon(field(c['extraction'],'invoice_number'))==canon(field(d,'invoice_number')) and field(d,'invoice_number') and current(c) and current(c)['decision']!='REJECT' for c in state['cases'])
    duplicate_base=False
    if ob and ob['kind']=='freight' and any(l['description']=='base freight' for l in lines): duplicate_base=any(any(l['description']=='base freight' for l in c['extraction']['lines']) for c in priors)
    rule('I04','REJECT' if duplicate_invoice else 'HOLD' if duplicate_base else 'PASS','Confirmed repeated vendor invoice identifier.' if duplicate_invoice else 'Base freight already cleared for this shipment; investigate replacement or duplicate.' if duplicate_base else 'No duplicate invoice identity or base freight claim found.')
    if ob:
        for l in lines:
            desc=l['description']; val=money(l['amount']); allow=Decimal(0)
            if ob['kind']=='freight':
                if desc in seen: unsupported.append(f'Repeated {desc} line'); continue
                if desc=='base freight':
                    base=money(ob['base']); diff=abs(val-base); tolerance=min(base*money(policy_v['percent'])/100,money(policy_v['absolute'])); allow=val if diff<=tolerance and not duplicate_base else min(val,base) if not duplicate_base else Decimal(0)
                    if diff>tolerance: rule('I09','HOLD','Base freight differs beyond policy tolerance.')
                elif desc=='detention':
                    cap=min(money(policy_v['detention_cap']),max(0,ob['hours']-policy_v['free_hours'])*money(policy_v['detention_rate'])); allow=min(val,cap)
                elif desc in ('unloading','toll'):
                    # Each receipt may support only one typed charge; receipt purpose required.
                    allow=min(val,sum((money(r['amount']) for r in confirmed_receipts if r.get('charge')==desc and r.get('shipment')==ob['shipment']),Decimal(0)))
                if desc!='base freight' and any(any(x['description']==desc for x in c['extraction']['lines']) for c in priors): allow=Decimal(0)
            else:
                matches=[g for g in ob.get('lines',[]) if canon(g['description'])==canon(desc)]
                if len(matches)==1 and desc not in seen and 'quantity' in l:
                    g=matches[0]; prevqty=sum(x.get('quantity',0) for c in priors for x in c['extraction']['lines'] if canon(x['description'])==canon(desc)); qty=l['quantity']; price=money(l['unit_price']); target=money(g['unit_price']); tol=min(target*money(policy_v['percent'])/100,money(policy_v['absolute']))
                    if qty>0 and qty<=min(g['quantity'],g['received'])-prevqty and abs(price-target)<=tol and qty*price==val: allow=val
            seen.add(desc)
            supported+=allow
            if allow<val: unsupported.append(f'{desc}: USD {fmt(val-allow)} unsupported')
    if not ob and lines: unsupported.append('No matching obligation.')
    if unsupported: rule('I08','HOLD','; '.join(unsupported))
    else: rule('I08','PASS','All claimed charge lines have applicable contractual support.' if lines else 'No line items to validate.')
    if ob:
        remaining=money(ob['limit'])-prevsum
        rule('I06','PASS' if total<=remaining else 'HOLD',f'Previously cleared USD {fmt(prevsum)}; remaining USD {fmt(max(Decimal(0),remaining))}; current USD {fmt(total)}.',[ob['id']])
        supported=min(supported,max(Decimal(0),remaining))
    else: rule('I06','HOLD','Remaining balance unavailable.')
    if total>=money(policy_v['approval_threshold']): rule('G02','HOLD','High-value invoice requires finance controller review (outside demo role scope).')
    if not ob or field(d,'currency')!=ob['currency']: supported=Decimal(0)
    supported=min(max(Decimal(0),supported),total); disputed=total-supported
    rule('G01','PASS' if not missing and all(x.get('quote') and x.get('page') for x in fs.values()) else 'HOLD','Decision source references recorded.' if not missing else 'Mandatory source references incomplete.')
    rule('G03','PASS','Financial recommendation is determined only by policy controls; no model override.')
    stage('RECONCILE',f'Calculated {field(d,"currency") or "UNKNOWN"} {fmt(supported)} supported and {fmt(disputed)} disputed; checked historical claims.')
    decision='REJECT' if any(x['status']=='REJECT' for x in rules) else 'HOLD' if any(x['status']=='HOLD' for x in rules) else 'CLEAR'
    reasons=[r for r in rules if r['status']!='PASS']; message='; '.join(r['detail'] for r in reasons) or 'All applicable controls passed. Recommendation only; no payment is executed.'
    owner='Procurement' if any(r['id'] in ('I05','I07','I08','I09','I06') for r in reasons) else 'Compliance' if any(r['id'].startswith('V') for r in reasons) else 'Accounts payable'
    if decision!='CLEAR':
        request='Please provide the missing unloading receipt for '+(ob['shipment'] if ob else 'the shipment')+'.' if any('unloading:' in r['detail'] for r in reasons) else 'Please resolve: '+message
        if not any(o['case_id']==cid and o['message']==request and o['status']=='DRAFT' for o in state['outbox']): state['outbox'].append({'id':uid('MSG'),'case_id':cid,'to':owner,'message':request,'status':'DRAFT','at':now()})
    else:
        for o in state['outbox']:
            if o['case_id']==cid and o['status']=='DRAFT': o['status']='RESOLVED'
    stage('VALIDATE',f'{len(rules)} controls executed. Final shadow recommendation: {decision}.')
    result={'id':uid('DEC'),'run_id':run,'at':now(),'trigger':trigger,'decision':decision,'total':fmt(total),'supported':fmt(supported),'disputed':fmt(disputed),'currency':field(d,'currency') or 'UNKNOWN','rules':rules,'reason':message,'owner':owner,'policy_version':policy_v['version'],'payment_eligible':False,'latency_ms':round((time.monotonic()-start)*1000)}
    case['decisions'].append(result); stage('PERSIST',f'Decision {result["id"]} appended to immutable-by-workflow history.')
    return result

def new_case(s,doc,name):
    prior=next((c for c in s['cases'] if (c['extraction']['hash']==doc['hash'] or any(v['extraction']['hash']==doc['hash'] for v in c.get('versions',[])))),None)
    if prior: return prior,True
    c={'id':uid('CASE'),'filename':str(name)[:120],'created_at':now(),'extraction':doc,'receipts':[],'decisions':[],'vendor_id':None,'obligation_id':None}; s['cases'].append(c)
    event(s,c['id'],'INTAKE',f'PDF {c["filename"]} fingerprinted and parsed.'); event(s,c['id'],'EXTRACT',f'{len(doc["fields"])} fields and {len(doc["lines"])} lines extracted; provider {doc["provider"]["status"]}.')
    reconcile(s,c); return c,False

def attach_receipt(s,c,doc,name,charge):
    if charge not in ('unloading','toll'): raise ValueError('Unsupported receipt charge type.')
    if any(r['hash']==doc['hash'] for cc in s['cases'] for r in cc['receipts']): raise ValueError('Receipt already attached to a case.')
    rf=receipt_fields(doc)
    if not rf['amount'] or not rf['shipment'] or not rf['receipt_number'] or money(rf['amount'])<=0: raise ValueError('Receipt number, amount and shipment reference must be readable. Upload a clearer document.')
    if rf['currency']!='USD' or (rf['service'] not in (('unloading','lumper') if charge=='unloading' else ('toll','toll charges'))): raise ValueError('Receipt service or currency does not match the selected charge.')
    if any(r.get('receipt_number')==rf['receipt_number'] and r.get('shipment')==rf['shipment'] for cc in s['cases'] for r in cc['receipts']): raise ValueError('Receipt identity already used.')
    if not c['obligation_id'] or find(s['obligations'],c['obligation_id'])['shipment']!=rf['shipment']: raise ValueError('Receipt shipment does not match the invoice obligation.')
    r={'id':uid('REC'),'hash':doc['hash'],'filename':str(name)[:120],'charge':charge,**rf,'status':'PENDING','submitted_by':'ap','at':now(),'pages':doc['pages']}; c['receipts'].append(r); event(s,c['id'],'EVIDENCE','Receipt submitted for independent procurement verification.','ap'); return r

def verify_receipt(s,c,rid,reason):
    r=find(c['receipts'],rid)
    if r['status']!='PENDING': raise ValueError('Receipt is not pending.')
    if len(reason.strip())<8: raise ValueError('Record a meaningful independent review reason.')
    r.update(status='VERIFIED',verified_by='procurement',verified_at=now(),reason=reason[:500]); event(s,c['id'],'REVIEW','Receipt verified by procurement: '+reason[:500],'procurement'); return reconcile(s,c,'Receipt verification event')

def reassess_vendor(s,vid,trigger):
    ids=[]
    for c in s['cases']:
        if c.get('vendor_id')==vid or (canon(field(c['extraction'],'tax_id'))==canon(find(s['vendors'],vid)['tax'])):
            if current(c) and current(c)['decision']!='REJECT': reconcile(s,c,trigger); ids.append(c['id'])
    return ids

def create_vendor(s,p):
    name=str(p.get('name','')).strip()[:120]; tax=str(p.get('tax','')).strip()[:40]; bank=str(p.get('bank','')).strip()
    if not name or not re.fullmatch(r'\d{2}-\d{7}',tax) or not re.fullmatch(r'\d{4}',bank): raise ValueError('Enter legal name, US EIN format XX-XXXXXXX and four bank suffix digits.')
    if any(canon(v['tax'])==canon(tax) for v in s['vendors']): raise ValueError('Vendor tax identity already exists.')
    v={'id':uid('V'),'name':name,'tax':tax,'bank':bank,'status':'PENDING','verification':'Awaiting synthetic independent review','pending_bank':None,'documents_required':True,'documents':[]}; s['vendors'].append(v); event(s,v['id'],'VENDOR','Vendor submitted for independent review.','ap'); s['outbox'].append({'id':uid('MSG'),'case_id':v['id'],'to':'Vendor','message':'Please provide registration, tax and bank evidence matching the submitted legal entity.','status':'DRAFT','at':now()}); return v

def review_vendor(s,v,action,reason):
    if len(reason.strip())<8: raise ValueError('Independent verification reason required.')
    if action=='approve':
        require_vendor_docs(v)
        if any(x['id']!=v['id'] and x['bank']==v['bank'] for x in s['vendors']): raise ValueError('Shared bank suffix needs additional independent investigation.')
        v['status']='APPROVED'
        for msg in s['outbox']:
            if msg['case_id']==v['id'] and msg['status']=='DRAFT':msg['status']='RESOLVED'
    elif action=='suspend': v['status']='SUSPENDED'
    elif action=='reject': v['status']='REJECTED'
    elif action=='bank_verify':
        if not v.get('pending_bank'): raise ValueError('No bank change pending.')
        if any(x['id']!=v['id'] and x['bank']==v['pending_bank'] for x in s['vendors']): raise ValueError('Shared bank suffix needs investigation.')
        v['bank']=v['pending_bank']; v['pending_bank']=None
    else: raise ValueError('Unknown review action.')
    v['verification']=reason[:500]; event(s,v['id'],'VENDOR_REVIEW',action+': '+reason[:500],'compliance'); return reassess_vendor(s,v['id'],'Vendor '+action+' event')

def policy_candidate(s,p):
    old=policy(s); new=deepcopy(old)
    for k in ('percent','absolute','detention_rate','detention_cap','approval_threshold'):
        v=amount(p.get(k,old[k]));
        if v is None: raise ValueError('Invalid policy value: '+k)
        new[k]=v
    h=p.get('free_hours',old['free_hours'])
    if not isinstance(h,int) or not 0<=h<=48 or money(new['percent'])>10 or money(new['approval_threshold'])<=0: raise ValueError('Policy outside allowed bounds.')
    new['free_hours']=h; new['version']=old['version']+1; new['status']='PROPOSED'; return new

def policy_regression(s,new):
    # Replay decisions on cloned data; do not mutate current workspace.
    clone=deepcopy(s); clone['policies'].append(new); changes=[]
    for c in clone['cases']:
        before=current(c)['decision']; after=reconcile(clone,c,'Policy regression')['decision']; changes.append({'case':c['id'],'before':before,'after':after})
    return changes

# Document-backed onboarding for newly submitted vendors. Seed records are explicitly synthetic authorities.
def vendor_document(s,v,doc,kind,filename):
    if kind not in ('registration','tax','bank'):raise ValueError('Select registration, tax or bank evidence.')
    if any(x['hash']==doc['hash'] for x in v.get('documents',[])):raise ValueError('Document already attached.')
    text='\n'.join(p['text'] for p in doc['pages']); f=doc['fields']; checks=[]
    def check(name,passed,detail):checks.append({'name':name,'passed':bool(passed),'detail':detail})
    check('Legal name',canon(field(doc,'vendor_name'))==canon(v['name']) and bool(field(doc,'vendor_name')),'Document legal name must match submitted entity.')
    if kind=='registration':
        reg=re.search(r'registration\s*(?:number|no\.?|id)\s*:\s*([\w/-]+)',text,re.I);check('Registration identifier',bool(reg),'Registration number must be present (format/consistency only).')
    elif kind=='tax':check('Tax identity',canon(field(doc,'tax_id'))==canon(v['tax']) and bool(field(doc,'tax_id')),'Tax ID must match the submitted EIN.')
    else:check('Masked bank suffix',field(doc,'bank_last4')==v['bank'],'Bank suffix must match the submitted value.')
    expiry=re.search(r'(?:expiry|expiration|valid\s*until)(?:\s*date)?\s*:\s*(\d{4}-\d{2}-\d{2})',text,re.I)
    if expiry:
        try: check('Validity date',date.fromisoformat(expiry[1])>=date.today(),'Document must not be expired.')
        except ValueError:check('Validity date',False,'Invalid expiry date.')
    r={'id':uid('VDOC'),'hash':doc['hash'],'filename':str(filename)[:120],'kind':kind,'checks':checks,'expiry':expiry[1] if expiry else None,'status':'CONSISTENT' if all(x['passed'] for x in checks) else 'INCONSISTENT','pages':doc['pages'],'at':now()};v.setdefault('documents',[]).append(r)
    event(s,v['id'],'VENDOR_DOCUMENT',f'{kind} document: {r["status"]}.','ap')
    if v['status']=='APPROVED':v['status']='PENDING';reassess_vendor(s,v['id'],'Vendor evidence changed')
    return r

def latest_vendor_docs(v):return {d['kind']:d for d in v.get('documents',[])}
def require_vendor_docs(v):
    if not v.get('documents_required'):return
    latest=latest_vendor_docs(v);issues=[k for k in ('registration','tax','bank') if k not in latest or latest[k]['status']!='CONSISTENT' or (latest[k].get('expiry') and latest[k]['expiry']<date.today().isoformat())]
    if issues:raise ValueError('Independent approval blocked: missing or inconsistent '+', '.join(issues)+' evidence.')

def create_obligation(s,p):
    ident=str(p.get('id','')).strip().upper(); shipment=str(p.get('shipment','')).strip().upper(); vendor=p.get('vendor'); kind=p.get('kind'); reason=str(p.get('reason','')).strip()
    if not re.fullmatch(r'[A-Z0-9][A-Z0-9/-]{1,39}',ident) or not re.fullmatch(r'[A-Z0-9][A-Z0-9/-]{1,39}',shipment) or len(reason)<8:raise ValueError('Valid PO, shipment and review reason required.')
    find(s['vendors'],vendor)
    if any(o['id']==ident or (o['shipment']==shipment and o['vendor']==vendor) for o in s['obligations']):raise ValueError('PO or vendor shipment already exists.')
    limit=amount(p.get('limit'));base=amount(p.get('base')); hours=p.get('hours',0)
    if kind not in ('freight','goods') or limit is None or base is None or money(limit)<=0 or money(base)<=0 or money(base)>money(limit) or type(hours)!=int or not 0<=hours<=168 or type(p.get('delivered'))!=bool:raise ValueError('Invalid obligation amounts, type or delivery data.')
    o={'id':ident,'shipment':shipment,'vendor':vendor,'currency':'USD','base':base,'limit':limit,'delivered':p['delivered'],'hours':hours,'kind':kind,'versions':[]}
    if kind=='goods':
        desc=str(p.get('description','')).strip()[:120];qty=p.get('quantity');received=p.get('received');price=amount(p.get('unit_price'))
        if not desc or type(qty)!=int or type(received)!=int or not 0<qty<=100000 or not 0<=received<=qty or price is None or money(price)<=0 or money(price)*qty!=money(limit):raise ValueError('Goods order value must equal quantity × unit price; receipt count cannot exceed order.')
        o['lines']=[{'description':desc,'quantity':qty,'received':received,'unit_price':price}];o['base']=limit
    s['obligations'].append(o);event(s,ident,'PROCUREMENT_CREATE',reason[:500],'procurement')
    for c in s['cases']:
        if c.get('vendor_id')==vendor and current(c)['decision']!='REJECT' and (canon(field(c['extraction'],'po_number'))==canon(ident) or canon(field(c['extraction'],'shipment'))==canon(shipment)):reconcile(s,c,'Authorised obligation created')
    return o

def amend_obligation(s,o,p):
    reason=str(p.get('reason','')).strip();limit=amount(p.get('limit'));base=amount(p.get('base'))
    if o['kind']!='freight' or len(reason)<8 or limit is None or base is None or money(base)<=0 or money(base)>money(limit):raise ValueError('Freight amendment requires valid amount, limit and reason.')
    existing=sum((money(current(c)['total']) for c in s['cases'] if c.get('obligation_id')==o['id'] and current(c)['decision']=='CLEAR'),Decimal(0))
    if money(limit)<existing:raise ValueError('New limit cannot fall below current shadow commitments.')
    o.setdefault('versions',[]).append({'base':o['base'],'limit':o['limit'],'at':now(),'reason':reason[:500]});o.update(base=base,limit=limit)
    event(s,o['id'],'PROCUREMENT_AMEND',reason[:500],'procurement')
    for c in s['cases']:
        if c.get('obligation_id')==o['id'] and current(c)['decision']!='REJECT':reconcile(s,c,'Approved procurement amendment')

def replace_invoice(s,c,doc,filename,reason):
    if current(c)['decision']!='HOLD':raise ValueError('Only a held case may receive a corrected invoice. Cleared/rejected claims require separate reversal controls.')
    if len(reason.strip())<8:raise ValueError('Correction reason required.')
    old=c['extraction'];
    if doc['hash']==old['hash'] or any(x['extraction']['hash']==doc['hash'] for x in c.get('versions',[])):raise ValueError('Corrected PDF must be a new version.')
    if any(x['id']!=c['id'] and (x['extraction']['hash']==doc['hash'] or any(v['extraction']['hash']==doc['hash'] for v in x.get('versions',[]))) for x in s['cases']):raise ValueError('Corrected document belongs to another case.')
    for k in ('tax_id','invoice_number','vendor_name','po_number','shipment'):
        if field(old,k) and canon(field(old,k))!=canon(field(doc,k)):raise ValueError('Correction changes established identity/reference: '+k)
    c.setdefault('versions',[]).append({'filename':c['filename'],'extraction':old,'at':now(),'reason':reason[:500]});c['extraction']=doc;c['filename']=str(filename)[:120];event(s,c['id'],'REVISED_INVOICE',reason[:500],'ap');reconcile(s,c,'Corrected invoice submitted')
