# Demo and recording guide

## Before recording

Use a clean browser profile on the deployed URL. In default mode, the reviewer access code unlocks a browser-local synthetic workspace. Select AP analyst. In shared mode, sign in as AP and sign in as Procurement in a different browser/profile using separate passwords; click Refresh before acting on a newly changed case. Do not show your key, role passwords, reviewer code or `.env` while recording. Test actual Gemini access before the final recording; if unavailable, clearly show the supported native PDF or manual source fallback. Use a separate workspace for rehearsal (fresh browser profile in default mode; separate synthetic database in shared mode).

## Five-minute continuous walkthrough

| Time | Clicks | Speak |
|---|---|---|
| 0:00–0:25 | Executive control tower; point to navigation | "ProcureIQ is a finance operations employee for freight and logistics. It connects vendor verification, procurement records and invoice investigation instead of treating the PDF as an isolated document." |
| 0:25–1:10 | Agent workspace → Use happy path → watch stages → Open case → Policy checks → Extracted evidence | "This is a real invoice. The backend extracts critical information and validates it against the approved vendor, PO and delivery records. The policy engine, not the language model, determines the recommendation. All applicable controls pass, so this invoice is clear for approval in shadow mode." |
| 1:10–2:15 | Agent workspace → Use scanned freight exception → Open case. If visual transcript review is required, click Original PDF, inspect actual fields, then Confirm extracted fields with reason. Point to I08 and amounts. | "Scanned freight invoices often include extra charges. Here the invoice is 2,800 dollars. The contracted base freight and detention charge are supported, but the 150-dollar unloading charge lacks a supporting receipt. The system isolates the disputed amount and holds the invoice under I08. A visual AI transcript requires source confirmation before it can be used for clearance." |
| 2:15–3:25 | Supporting evidence → Use sample receipt → top-right Procurement (authenticate if shared) → Approval centre → Open receipt → Verify evidence → review reason → Verify evidence | "Instead of stopping at a flag, ProcureIQ maintains the exception. AP submits evidence. Procurement independently reviews the receipt. In the browser demo the roles are explicitly simulated; in shared mode they authenticate separately. Verification triggers the same invoice's controls again automatically. Now the supported amount is 2,800 dollars, without a second invoice upload." |
| 3:25–4:10 | Decision history, original hold and new decision → Audit & run history → Communication outbox | "Both recommendations and their timestamps remain visible. The outbox contains the corrective action, not an email falsely marked as sent. The workflow is accountable to versioned business policies and evidence." |
| 4:10–4:55 | Agent performance → optionally Run control regression → show packaged PDF benchmark | "I tested the deterministic decision controls and a 60-case generated PDF benchmark using native extraction and local OCR. The frozen 20-case subset produced 20 correct recommendations and no observed false clearances across 12 blocking cases. These documents have constrained synthetic layouts, and this is not a production or live-Gemini accuracy claim. The system remains in shadow mode; no actual payment occurs." |

Say only results you actually observe during the recording. If the provider is unavailable or returns incomplete evidence, do not describe a fallback as successful unless it actually completed. The local benchmark is separate from live cloud performance.

## Exact receipt approval

1. AP uploads `edge-2.pdf`; if using Gemini-only visual extraction, inspect and confirm source fields as AP. Ensure the financial hold shows USD 150 disputed.
2. Open **Supporting evidence** tab. Select charge type Unloading. Click **Use sample receipt** or choose `unloading-receipt.pdf` and **Attach receipt**.
3. Select **Procurement** in top-right role dropdown. In shared mode enter Procurement password. If using a separate browser, refresh the shared workspace.
4. Open **Approval centre**. In Pending receipt reviews, click **Open receipt**, inspect document. Click **Verify evidence**.
5. Enter a reason such as: `Reviewed the original unloading receipt, shipment ATL-0084 and the USD 150 amount.` Click Verify evidence in the dialog.
6. A new case recommendation is created automatically. The app navigates to Decision history. Original hold remains, new supported amount USD 2,800. In default mode no payment or independent enterprise identity is claimed.

## Other real sample journeys

- Pending vendor: upload `pending-vendor.pdf`; switch Compliance → Vendor intelligence → Blue Ridge Transport → Approve, enter synthetic verification reason. View automatically reassessed case.
- Bank change: upload `bank-change.pdf` (new suffix 9811). AP → Vendor intelligence → Northstar Freight → Request bank change, enter 9811. Compliance → Verify bank change → enter independent synthetic review reason. View reassessment. Previous Northstar invoices with old suffix may be held on reevaluation; this is a conservative control.
- Changed-number duplicate: run happy first, then `duplicate.pdf`; same shipment base freight is held despite different invoice number.
- Partial goods: run `goods-part-1.pdf`, then `goods-part-2.pdf`. First is six units, second five against ten received; second must hold.
- Vendor document onboarding: AP → Vendor intelligence → New vendor: Harbor Carrier LLC, EIN 94-7654321, suffix 3377. Open Documents; attach `vendor-registration.pdf`, `vendor-tax.pdf`, `vendor-bank.pdf` under their respective types. Compliance reviews originals and approves. Missing/inconsistent records block approval. All records fictional.
- Procurement record: Procurement → Procurement records → New obligation. Create an authorized USD freight obligation (or one-line goods record), then use a PDF with matching reference, vendor, amounts and actual source fields. Amend an approved freight rate or delivery status and observe dependent reassessment.
- Policy governance: AP → Operating procedures → Propose policy change. Inspect replay results. Compliance → Review and publish, enter independent reason, acknowledge any newly cleared cases. Existing decisions remain with original AOP version.

## Sample files

All sample PDFs are downloadable in `public/samples` and through the app. Generated test files under `tests/benchmark` are evaluator fixtures, not live sample outputs. `happy.pdf`, `edge-2.pdf`, `unloading-receipt.pdf` are enough for the core recording.
