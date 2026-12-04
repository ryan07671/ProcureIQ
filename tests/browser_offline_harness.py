"""Chromium DOM integration harness when sandbox blocks all browser navigation.
Actual Python HTTP endpoints; only browser network/storage are bridged for offline testing.
Use browser_smoke.py on a normal workstation for real browser/network/storage tests.
"""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import subprocess,sys,time,os,urllib.request,urllib.error,base64,json
ROOT=Path(__file__).resolve().parents[1]
server=subprocess.Popen([sys.executable,'dev_server.py','18766'],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env={**os.environ,'GEMINI_API_KEY':'','DEMO_ACCESS_CODE':''})
try:
    time.sleep(.5)
    def backend(path,options):
        req=urllib.request.Request('http://127.0.0.1:18766'+path,data=options.get('body','').encode() if options.get('body') else None,headers=options.get('headers',{}),method=options.get('method','GET'))
        try:
            with urllib.request.urlopen(req,timeout=30) as r:return {'status':r.status,'body':base64.b64encode(r.read()).decode(),'type':r.headers.get('Content-Type','application/octet-stream')}
        except urllib.error.HTTPError as r:return {'status':r.code,'body':base64.b64encode(r.read()).decode(),'type':r.headers.get('Content-Type','application/json')}
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=browser.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
        page.expose_function('backend',backend)
        html=(ROOT/'public/index.html').read_text().replace('<link rel="stylesheet" href="/styles.css">','').replace('<script type="module" src="/app.js"></script>','').replace('<img src="/favicon.svg" alt="">','<span class="avatar">PQ</span>')
        page.set_content(html);page.add_style_tag(content=(ROOT/'public/styles.css').read_text());page.evaluate('''() => {
            for(const key of ['localStorage','sessionStorage']) {const m=new Map();Object.defineProperty(window,key,{value:{getItem:k=>m.get(k)||null,setItem:(k,v)=>m.set(k,String(v)),removeItem:k=>m.delete(k)}})}
            const store=new Map();Object.defineProperty(window,'indexedDB',{value:{open(){const req={};const db={createObjectStore(){},close(){},transaction(){const tx={objectStore(){return {clear(){store.clear();setTimeout(()=>tx.oncomplete?.(),0)},put(blob,key){store.set(key,blob);setTimeout(()=>tx.oncomplete?.(),0)},get(key){const r={result:store.get(key)};setTimeout(()=>r.onsuccess?.(),0);return r}}}};return tx}};req.result=db;setTimeout(()=>req.onsuccess?.(),0);return req}}});
            window.fetch=async(path,options={})=>{const r=await window.backend(path,options);const bytes=Uint8Array.from(atob(r.body),c=>c.charCodeAt(0));return new Response(bytes,{status:r.status,headers:{'Content-Type':r.type}})};
        }''');page.add_script_tag(content=(ROOT/'public/app.js').read_text());expect(page.get_by_role('heading',name='Executive control tower')).to_be_visible(timeout=10000)
        page.screenshot(path=str(ROOT/'docs/dashboard.png'),full_page=True)
        page.get_by_role('button',name='Launch agent workspace').click();page.locator('#invoiceFile').set_input_files(ROOT/'public/samples/happy.pdf');page.get_by_role('button',name='Process selected PDF').click();expect(page.get_by_role('button',name='Open case')).to_be_visible(timeout=20000);page.get_by_role('button',name='Open case').click();expect(page.get_by_role('heading',name='Clear for approval')).to_be_visible();page.get_by_role('button',name='Extracted evidence').click();expect(page.get_by_text('Invoice No: INV-1001',exact=False).first).to_be_visible();
        page.get_by_role('button',name='Agent workspace',exact=True).click();page.locator('#invoiceFile').set_input_files(ROOT/'public/samples/edge-2.pdf');page.get_by_role('button',name='Process selected PDF').click();expect(page.get_by_role('button',name='Open case')).to_be_visible(timeout=25000);page.get_by_role('button',name='Open case').click();expect(page.get_by_role('heading',name='Hold for investigation')).to_be_visible();expect(page.locator('.amounts').get_by_text('$150.00')).to_be_visible();page.screenshot(path=str(ROOT/'docs/exception.png'),full_page=True)
        page.get_by_role('button',name='Supporting evidence',exact=True).first.click();page.locator('#receiptFile').set_input_files(ROOT/'public/samples/unloading-receipt.pdf');page.get_by_role('button',name='Attach receipt').click();expect(page.get_by_text('Awaiting independent procurement review.',exact=True)).to_be_visible(timeout=15000)
        page.locator('#role').select_option('procurement');page.get_by_role('button',name='Approval centre').click();expect(page.get_by_role('button',name='Verify evidence')).to_be_visible();page.get_by_role('button',name='Verify evidence').click();page.get_by_role('textbox',name='Review reason').fill('Reviewed the original receipt and verified the shipment and amount.');page.locator('#dialog').get_by_role('button',name='Verify evidence').click();expect(page.get_by_role('heading',name='Clear for approval')).to_be_visible(timeout=15000);expect(page.locator('.amounts').get_by_text('$2,800.00',exact=True)).to_have_count(2);expect(page.get_by_text('Receipt verification event',exact=True)).to_be_visible();expect(page.get_by_text('Invoice received',exact=True)).to_be_visible();page.screenshot(path=str(ROOT/'docs/resolved.png'),full_page=True)
        page.locator('#role').select_option('ap');page.get_by_role('button',name='Agent performance').click();page.get_by_role('button',name='Run control regression').click();expect(page.get_by_text('14/14',exact=True)).to_be_visible(timeout=10000)
        assert not errors,errors;browser.close();print('PASS: offline Chromium DOM integration with real HTTP backend, file uploads, scanned hold, procurement review, automatic reassessment and preserved decision history. Browser storage/network bridged.')
finally:
    server.terminate();server.wait(timeout=5)
