import hashlib,hmac,json,os,re,time
from collections import defaultdict,deque
from copy import deepcopy
from . import engine as e
from .documents import extract,decode_pdf,parse_fields,parse_lines
from .seed import seed
LIMIT=3_950_000
# Per-process best effort, not a distributed quota. Use optional access code and provider quota.
_calls=defaultdict(deque)

def access_code():
    explicit=os.getenv('DEMO_ACCESS_CODE','').strip(); key=os.getenv('GEMINI_API_KEY','').strip()
    return explicit or (hmac.new(key.encode(),b'procureiq-demo-access-v1',hashlib.sha256).hexdigest()[:20] if key else '')

def secret(): return hashlib.sha256(('procureiq-cloud-v1:'+ (os.getenv('APP_SIGNING_SECRET') or os.getenv('GEMINI_API_KEY') or 'public-synthetic-demo-only')).encode()).digest()
def signature(x): return hmac.new(secret(),json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode(),hashlib.sha256).hexdigest()
def seal(x): return {'data':x,'signature':signature(x)}
def unseal(x):
    if not isinstance(x,dict) or not isinstance(x.get('signature'),str) or 'data' not in x or not hmac.compare_digest(x['signature'],signature(x['data'])): raise ValueError('Workspace signature invalid. If the deployment key changed, reset this synthetic workspace.')
    return deepcopy(x['data'])
def limit(ip):
    t=time.monotonic(); q=_calls[ip]
    while q and q[0]<t-60:q.popleft()
    if len(q)>=8: raise ValueError('Too many extraction requests. Try again in one minute.')
    q.append(t)
    if len(_calls)>1000:
        for k in list(_calls):
            if not _calls[k] or _calls[k][-1]<t-120: _calls.pop(k,None)

def require(role,*roles):
    if role not in roles: raise ValueError('This simulated role cannot perform that action.')

def evaluate():
    # Deterministic test cases, not a held-out extraction benchmark. Ground truth is independent of engine output.
    from .evaluation import run_suite
    return run_suite()

def dispatch(p,ip='local'):
    if not isinstance(p,dict): raise ValueError('Expected JSON object.')
    action=p.get('action'); role=p.get('role','ap'); args=p.get('args') or {}
    if not isinstance(args,dict): raise ValueError('Invalid arguments.')
    if role not in ('ap','procurement','compliance','auditor'): raise ValueError('Unknown demo role.')
    if action=='bootstrap':return {'workspace':seal(seed()),'provider_configured':bool(os.getenv('GEMINI_API_KEY')),'storage':'browser-local','access_code_required':bool(access_code())}
    if action=='status':return {'provider_configured':bool(os.getenv('GEMINI_API_KEY')),'access_code_required':bool(access_code())}
    if action=='extract':
        require(role,'ap'); limit(ip); doc=extract(args.get('pdf'),use_ai=args.get('use_ai',True) is True); return {'document':seal(doc)}
    if action=='manual_extract':
        require(role,'ap'); raw,reader=decode_pdf(args.get('pdf')); text=args.get('text'); page_no=args.get('page',1)
        if not isinstance(text,str) or not 10<=len(text)<=24000 or type(page_no)!=int or not 1<=page_no<=len(reader.pages): raise ValueError('Enter a valid source transcript and page number.')
        if len(reader.pages)!=1: raise ValueError('Manual transcript currently supports single-page PDFs only.')
        pages=[{'page':page_no,'text':text,'source':'Human-entered transcript (not independently verified)'}]; fields,conflicts=parse_fields(pages)
        return {'document':seal({'hash':hashlib.sha256(raw).hexdigest(),'pages':pages,'fields':fields,'lines':parse_lines(pages),'conflicts':conflicts,'provider':{'status':'MANUAL'},'review_required':True,'confirmed':False,'latency_ms':0})}
    s=unseal(p.get('workspace')); result={}
    if action=='process':
        require(role,'ap'); doc=unseal(args.get('document'))
        if len(s['cases'])>=50: raise ValueError('Demo workspace limit reached (50 invoices). Export or reset your workspace.')
        c,replay=e.new_case(s,doc,args.get('filename','invoice.pdf')); result={'case_id':c['id'],'replay':replay}
    elif action in ('confirm','attach','verify','reassess'):
        c=e.find(s['cases'],args.get('case_id'))
        if action=='confirm':
            require(role,'ap')
            if not c['extraction']['review_required']: raise ValueError('Confirmation not required.')
            if len(str(args.get('reason','')).strip())<8: raise ValueError('Record what you checked against the original PDF.')
            c['extraction']['confirmed']=True; e.event(s,c['id'],'REVIEW','AP visually confirmed transcript: '+str(args['reason'])[:500],'ap'); e.reconcile(s,c,'AP source confirmation')
        elif action=='attach':
            require(role,'ap'); r=e.attach_receipt(s,c,unseal(args.get('document')),args.get('filename','receipt.pdf'),args.get('charge','unloading')); result['receipt_id']=r['id']
        elif action=='verify': require(role,'procurement'); e.verify_receipt(s,c,args.get('receipt_id'),str(args.get('reason','')))
        else: require(role,'ap','procurement'); e.reconcile(s,c,'Manual recheck requested')
        result['case_id']=c['id']
    elif action=='vendor_create': require(role,'ap'); v=e.create_vendor(s,args); result['vendor_id']=v['id']
    elif action=='vendor_attach':
        require(role,'ap'); v=e.find(s['vendors'],args.get('vendor_id')); r=e.vendor_document(s,v,unseal(args.get('document')),args.get('kind'),args.get('filename','vendor.pdf')); result['document_id']=r['id']
    elif action=='replace_invoice':
        require(role,'ap'); c=e.find(s['cases'],args.get('case_id')); e.replace_invoice(s,c,unseal(args.get('document')),args.get('filename','corrected.pdf'),str(args.get('reason',''))); result['case_id']=c['id']
    elif action=='obligation_create':
        require(role,'procurement'); o=e.create_obligation(s,args); result['obligation_id']=o['id']
    elif action=='obligation_amend':
        require(role,'procurement'); o=e.find(s['obligations'],args.get('id')); e.amend_obligation(s,o,args)
    elif action=='vendor_review':
        require(role,'compliance'); v=e.find(s['vendors'],args.get('vendor_id')); result['reassessed']=e.review_vendor(s,v,args.get('review'),str(args.get('reason','')))
    elif action=='bank_request':
        require(role,'ap'); v=e.find(s['vendors'],args.get('vendor_id')); bank=str(args.get('bank',''))
        if not re.fullmatch(r'\d{4}',bank) or bank==v['bank']: raise ValueError('Enter a different four-digit synthetic bank suffix.')
        v['pending_bank']=bank; e.event(s,v['id'],'BANK_CHANGE','New masked bank details awaiting compliance verification.','ap'); result['reassessed']=e.reassess_vendor(s,v['id'],'Bank change requested')
    elif action=='obligation_update':
        require(role,'procurement'); ob=e.find(s['obligations'],args.get('id')); reason=str(args.get('reason',''))
        if len(reason.strip())<8 or type(args.get('delivered'))!=bool: raise ValueError('Delivery status and review reason required.')
        ob['delivered']=args['delivered']; e.event(s,ob['id'],'PROCUREMENT_REVIEW',reason[:500],'procurement')
        for c in s['cases']:
            if c.get('obligation_id')==ob['id'] and e.current(c)['decision']!='REJECT':e.reconcile(s,c,'Procurement delivery update')
    elif action=='policy_propose':
        require(role,'ap'); proposed=e.policy_candidate(s,args); report=e.policy_regression(s,proposed); pr={'id':e.uid('AOP'),'policy':proposed,'regression':report,'base_revision':s['revision']+1,'status':'PENDING','at':e.now(),'reason':str(args.get('reason',''))[:500]}; s['proposals'].append(pr); e.event(s,pr['id'],'POLICY','Proposed policy evaluated against existing cases.','ap')
    elif action=='policy_publish':
        require(role,'compliance'); pr=e.find(s['proposals'],args.get('id'))
        if pr['status']!='PENDING' or pr['policy']['version']!=e.policy(s)['version']+1: raise ValueError('Proposal stale or already reviewed.')
        if len(str(args.get('reason','')).strip())<8: raise ValueError('Record independent publication reason.')
        report=e.policy_regression(s,pr['policy']);
        if any(x['before']!='CLEAR' and x['after']=='CLEAR' for x in report) and args.get('acknowledge') is not True: raise ValueError('Regression changes include newly cleared cases. Review and acknowledge explicitly.')
        pr['regression']=report; pr['status']='PUBLISHED'; pr['review_reason']=str(args['reason'])[:500]; new=deepcopy(pr['policy']); new['status']='PUBLISHED'; s['policies'].append(new); e.event(s,pr['id'],'POLICY_PUBLISH','Independent publication of AOP v'+str(new['version']),'compliance')
        for c in s['cases']:
            if e.current(c)['decision']!='REJECT': e.reconcile(s,c,'Policy version published')
    elif action=='feedback':
        require(role,'ap','procurement','compliance'); c=e.find(s['cases'],args.get('case_id')); note=str(args.get('note','')).strip()
        if len(note)<8: raise ValueError('Provide meaningful feedback.')
        s['feedback'].append({'id':e.uid('FB'),'case_id':c['id'],'actor':role,'note':note[:500],'at':e.now()}); e.event(s,c['id'],'FEEDBACK',note[:500],role)
    elif action=='evaluate': require(role,'ap','auditor'); s['eval']=evaluate()
    else: raise ValueError('Unknown action.')
    s['revision']+=1
    # Keep whole history. Refuse growth rather than silently delete records.
    if len(json.dumps(s,ensure_ascii=False).encode())>1_500_000: raise ValueError('Workspace history exceeds 1.5 MB. Export before starting a fresh demo.')
    return {'workspace':seal(s),**result}
