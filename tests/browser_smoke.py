"""Run actual browser journeys on the local server; no model credentials required."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import subprocess,sys,time,os,urllib.request,urllib.error
ROOT=Path(__file__).resolve().parents[1]
server=subprocess.Popen([sys.executable,'dev_server.py','18765'],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env={**os.environ,'GEMINI_API_KEY':'','DEMO_ACCESS_CODE':''})
try:
    time.sleep(.5)
    with sync_playwright() as p:
        browser=p.chromium.launch(**({'executable_path':os.environ['CHROMIUM_PATH']} if os.getenv('CHROMIUM_PATH') else {}))
        ctx=browser.new_context(viewport={'width':1440,'height':1000}); page=ctx.new_page(); errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
        page.goto('http://127.0.0.1:18765');expect(page.get_by_role('heading',name='Executive control tower')).to_be_visible(timeout=10000)
        page.screenshot(path=str(ROOT/'docs/dashboard.png'),full_page=True)
        page.get_by_role('button',name='Launch agent workspace').click();page.locator('#invoiceFile').set_input_files(ROOT/'public/samples/happy.pdf');page.get_by_role('button',name='Process selected PDF').click();expect(page.get_by_role('button',name='Open case')).to_be_visible(timeout=20000);page.get_by_role('button',name='Open case').click();expect(page.get_by_role('heading',name='Clear for approval')).to_be_visible();page.get_by_role('button',name='Extracted evidence').click();expect(page.get_by_text('Invoice No: INV-1001',exact=False).first).to_be_visible();
        page.get_by_role('button',name='Agent workspace',exact=True).click();page.locator('#invoiceFile').set_input_files(ROOT/'public/samples/edge-2.pdf');page.get_by_role('button',name='Process selected PDF').click();expect(page.get_by_role('button',name='Open case')).to_be_visible(timeout=25000);page.get_by_role('button',name='Open case').click();expect(page.get_by_role('heading',name='Hold for investigation')).to_be_visible();expect(page.locator('.amounts').get_by_text('$150.00')).to_be_visible();page.screenshot(path=str(ROOT/'docs/exception.png'),full_page=True)
        page.get_by_role('button',name='Supporting evidence',exact=True).first.click();page.locator('#receiptFile').set_input_files(ROOT/'public/samples/unloading-receipt.pdf');page.get_by_role('button',name='Attach receipt').click();expect(page.get_by_text('Awaiting independent procurement review.',exact=True)).to_be_visible(timeout=15000)
        page.locator('#role').select_option('procurement');page.get_by_role('button',name='Approval centre').click();expect(page.get_by_role('button',name='Verify evidence')).to_be_visible();page.get_by_role('button',name='Verify evidence').click();page.get_by_role('textbox',name='Review reason').fill('Reviewed the original receipt and verified the shipment and amount.');page.locator('#dialog').get_by_role('button',name='Verify evidence').click();expect(page.get_by_role('heading',name='Clear for approval')).to_be_visible(timeout=15000);expect(page.locator('.amounts').get_by_text('$2,800.00',exact=True)).to_have_count(2);expect(page.get_by_text('Receipt verification event',exact=True)).to_be_visible();expect(page.get_by_text('Invoice received',exact=True)).to_be_visible();page.screenshot(path=str(ROOT/'docs/resolved.png'),full_page=True)
        page.reload();expect(page.get_by_role('heading',name='Executive control tower')).to_be_visible();expect(page.locator('.kpis').get_by_text('2',exact=True)).to_be_visible();page.locator('#role').select_option('ap');page.get_by_role('button',name='Agent performance').click();page.get_by_role('button',name='Run control regression').click();expect(page.get_by_text('14/14',exact=True)).to_be_visible(timeout=10000)
        assert not errors,errors
        browser.close();print('PASS: real browser upload, evidence, scanned hold, independent review, automatic reassessment, preserved history, reload persistence, control regression.')
finally:
    server.terminate();server.wait(timeout=5)
