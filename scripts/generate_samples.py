from pathlib import Path
import io
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
import fitz
ROOT=Path(__file__).resolve().parents[1]
def make_pdf(path,title,lines,scan=False,variant=0):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True); buf=io.BytesIO(); c=canvas.Canvas(buf,pagesize=A4,pageCompression=1); w,h=A4
    c.setFillColor(HexColor(['#123b3b','#243b53','#4b365a'][variant%3])); c.rect(0,h-108,w,108,fill=1,stroke=0)
    c.setFillColor(HexColor('#ffffff')); c.setFont('Helvetica-Bold',25); c.drawString(42,h-55,title); c.setFont('Helvetica',10); c.drawString(43,h-76,'ATLAS FREIGHT LOGISTICS  /  SYNTHETIC DEMONSTRATION DOCUMENT')
    y=h-150; c.setFillColor(HexColor('#172b36')); c.setFont('Helvetica',14 if scan else 12)
    for line in lines:
        if line=='': y-=13; continue
        if line.lower().startswith(('total due','receipt amount')): c.setFont('Helvetica-Bold',15); c.setFillColor(HexColor('#123b3b'))
        c.drawString(43+(variant%2)*12,y,line); y-=25 if scan else 22
        c.setFont('Helvetica',14 if scan else 12); c.setFillColor(HexColor('#172b36'))
    c.setStrokeColor(HexColor('#d2dadb')); c.line(43,65,w-43,65); c.setFont('Helvetica',9); c.drawString(43,45,'Fictional data only. Not a tax document or payment instruction.'); c.showPage(); c.save(); data=buf.getvalue()
    if scan:
        with fitz.open(stream=data,filetype='pdf') as src:
            pix=src[0].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False)
            out=fitz.open(); p=out.new_page(width=w,height=h); p.insert_image(p.rect,stream=pix.tobytes('jpg')); data=out.tobytes(garbage=4,deflate=True); out.close()
    path.write_bytes(data)
def invoice(path,number,po,shipment,vendor='Northstar Freight LLC',taxid='91-1234567',bank='4821',lines=None,total=None,scan=False,variant=0,currency='USD',omit=(),extra=None):
    from decimal import Decimal
    lines=lines or [('Base freight','1800.00')]; subtotal=sum(Decimal(x[-1].replace(',','')) for x in lines); total=total if total is not None else f'{subtotal:.2f}'
    headers=[('invoice_number',f'Invoice No: {number}'),('invoice_date','Invoice Date: 2026-11-20'),('vendor_name',f'Vendor: {vendor}'),('tax_id',f'Tax ID: {taxid}'),('bank_last4',f'Bank Last4: {bank}'),('po_number',f'PO Number: {po}'),('shipment',f'Shipment ID: {shipment}'),('currency',f'Currency: {currency}')]
    # Minor label variations for alternate layouts, preserving actual independent ground truth.
    if variant%3==1: headers[0]=('invoice_number',f'Invoice Number: {number}'); headers[2]=('vendor_name',f'Carrier: {vendor}')
    if variant%3==2: headers[5]=('po_number',f'Purchase Order: {po}'); headers[6]=('shipment',f'Load ID: {shipment}')
    body=[v for k,v in headers if k not in omit]+['']+[': '.join(x) if len(x)==2 else ' | '.join(x) for x in lines]+['']+[v for k,v in [('subtotal',f'Subtotal: {subtotal:.2f}'),('tax','Tax: 0.00'),('total',f'Total Due: {total}')] if k not in omit]
    if extra:body+=extra
    make_pdf(path,'INVOICE',body,scan,variant)
if __name__=='__main__':
    p=ROOT/'public/samples'
    invoice(p/'happy.pdf','INV-1001','PO-1001','ATL-1001')
    invoice(p/'edge-2.pdf','INV-1002','PO-1002','ATL-0084',lines=[('Base freight','2400.00'),('Detention','250.00'),('Unloading','150.00')],scan=True)
    make_pdf(p/'unloading-receipt.pdf','UNLOADING RECEIPT',['Receipt No: UR-0084','Shipment ID: ATL-0084','Service: Unloading','Receipt Amount: 150.00','Currency: USD','Date: 2026-11-20'])
    invoice(p/'pending-vendor.pdf','INV-1003','PO-1003','ATL-1003',vendor='Blue Ridge Transport LLC',taxid='92-7654321',bank='7310',lines=[('Base freight','1500.00')])
    invoice(p/'duplicate.pdf','INV-1001-R','PO-1001','ATL-1001')
    invoice(p/'bank-change.pdf','INV-1004','PO-1004','ATL-1004',bank='9811',lines=[('Base freight','950.00')])
    invoice(p/'goods-part-1.pdf','INV-G001','PO-1005','ATL-1005',vendor='Summit Supply LLC',taxid='93-1234567',bank='9950',lines=[('Industrial filters','6','100.00','600.00')])
    invoice(p/'goods-part-2.pdf','INV-G002','PO-1005','ATL-1005',vendor='Summit Supply LLC',taxid='93-1234567',bank='9950',lines=[('Industrial filters','5','100.00','500.00')])
    make_pdf(p/'vendor-registration.pdf','REGISTRATION CERTIFICATE',['Legal Name: Harbor Carrier LLC','Registration Number: REG-HARBOR-001','Date: 2026-11-20'])
    make_pdf(p/'vendor-tax.pdf','TAX CERTIFICATE',['Legal Name: Harbor Carrier LLC','Tax ID: 94-7654321','Date: 2026-11-20'])
    make_pdf(p/'vendor-bank.pdf','BANK CONFIRMATION',['Legal Name: Harbor Carrier LLC','Bank Last4: 3377','Date: 2026-11-20'])
