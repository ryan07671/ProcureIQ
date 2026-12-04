# Implementation architecture

## Purpose and boundary

ProcureIQ Cloud Edition retains the invoice-to-decision and supporting vendor lifecycle as its primary operational product. It is a cloud-adapted separate codebase. The earlier Docker/PostgreSQL/SeaweedFS/worker architecture has intentionally been replaced with a static frontend and short, synchronous Vercel Python functions; no perpetual worker or laptop is needed. The live UI represents actual requests and returned stage events, not a simulated SSE stream. A single upload and extraction request can take seconds; provider timeout is 22 seconds. The business decision request is separate, so extraction is not conflated with clearance. There is no background work after a serverless response.

```text
 Browser UI (HTML/CSS/JS)                   Vercel Python function
 ┌────────────────────────────┐           ┌──────────────────────────┐
 │ upload PDF / sample library │──JSON────▶│ native pypdf extraction  │──▶ Gemini REST (optional)
 │ inspect source + rules      │◀─signed───│ transcript + evidence    │
 │ review/verify / AOP         │──command─▶│ deterministic policy     │
 │ dashboard/history/export    │◀─state────│ reconcile + audit events │
 └─────────────┬──────────────┘           └─────────────┬────────────┘
        default│                                        │optional shared
       localStorage + IndexedDB                    Neon SQL over HTTPS
       signed state / original PDF                 state revision + PDFs
```

## Data model

The small synthetic dataset uses a single serialized JSON workspace. Core entities: `vendors` (legal name, tax identifier, bank suffix, status, attached document versions), `obligations` (PO, shipment, vendor, currency, base, limit, delivery evidence, rate/quantity details, amendment history), `cases` (immutable ID, current extraction, original versions, receipts, decisions, vendor and obligation references), `events`, `outbox`, `policies`, `proposals`, `feedback`, `eval`. The reference links use stable IDs. Extraction holds SHA-256, per-page text, source method, field values/quotes/page numbers, charge lines, conflicts, model outcome and latency. Every decision has a run ID, trigger, time, supported/disputed totals, outcome, rule results, owner and AOP version. Monetary calculations use Python `Decimal`; exported strings represent exact two-decimal money amounts.

In browser-local mode `localStorage` stores the signed workspace envelope, and IndexedDB stores actual PDF blobs by SHA-256. Browser Web Locks serialise mutations within an origin where supported. The envelope is HMAC-signed; signatures are not a replacement for an authoritative shared ledger because the browser can replay an old valid envelope. The no-key local mode uses a known demo-only signing seed and is not a security boundary.

Optional shared mode stores two tables:

- `procureiq_workspace(id PK, revision, state TEXT)`: authoritative single-workspace state and revision. The database state, not client payload, is evaluated. Each mutation atomically writes `UPDATE ... WHERE revision = old RETURNING revision`. A competing request cannot overwrite a successful commit; retry only against the current ledger. This gives serialization at the small demo workspace level, not production row-level payment reservations.
- `procureiq_documents(hash PK, pdf TEXT)`: base64 original PDFs. Retrieval requires authenticated role and a hash referenced by current/historical cases or vendor documents. Extracted documents may be orphaned if a user abandons a draft; production retention/garbage collection is outside this demo.

The local shared adapter uses SQLite with identical numbered-parameter SQL and optimistic revision logic. Neon adapter sends parameterized SQL requests over HTTPS and validates the host domain. Neon migration SQL is included. No live cloud credential is packaged.

## Request contract

All API operations are dispatched from `POST /api/workflow` with JSON `{action, role, args, workspace?}` (browser-local) or `{action, args, revision?}` (shared). `GET /api/workflow` returns configuration status only. Native app uses same-origin requests and the access-code/session header. A sealed extraction is returned from `extract` / `manual_extract`; `process`, `attach`, `vendor_attach` and `replace_invoice` require sealed extraction rather than arbitrary user-supplied extracted field data.

| Action | Role / behavior |
|---|---|
| `bootstrap`, `status` | Initialize local state or inspect status; shared read is authoritative |
| `extract`, `manual_extract` | AP; parse actual PDF bytes or explicitly manual single-page transcript |
| `process`, `confirm`, `attach`, `replace_invoice` | AP; create case, confirm visual evidence, attach receipt, or correct held invoice |
| `verify` | Procurement; independently record receipt evidence and rerun case |
| `reassess` | AP/procurement; rerun controls explicitly |
| `vendor_create`, `vendor_attach`, `bank_request` | AP; create pending vendor, attach source records, request bank change |
| `vendor_review` | Compliance; approve/suspend/reject or verify pending bank change, trigger dependent case reassessment |
| `obligation_create`, `obligation_update`, `obligation_amend` | Procurement; create source record, record delivery, approve freight amendment |
| `policy_propose` | AP; evaluate replay impact of configured policy values |
| `policy_publish` | Compliance; publish version, rerun non-rejected cases, preserve prior decisions |
| `feedback` | AP/procurement/compliance; persist feedback |
| `evaluate` | AP/auditor; execute 14 independent deterministic control cases |
| `login`, `read`, `document` | Shared mode; role session, state retrieval, referenced PDF retrieval |

Errors: HTTP 400 invalid data/role action, 401 access/session, 403 origin, 409 shared revision conflict, 413 payload, 415 content type, 500 safe generic failure. No credentials are included in provider errors.

## Decision logic

1. Intake validates PDF magic, encoding, encryption, size (2 MB) and page count (1–8). SHA-256 prevents exact replays from creating a new logical invoice. Extract native text using pypdf. Local optional Tesseract/PyMuPDF OCR for pages without text. Gemini visual transcript can fill unreadable pages; native source takes precedence. Provider JSON fields are accepted only if their source quote occurs in the retained page and the candidate value is present in the quote. Contradictory sources block clearance. Provider-only visual or manual transcripts require AP source confirmation.
2. Identify unique vendor using normalized legal name and tax ID. V01 requires active approval; V02 identity; V03 blocks a bank mismatch or pending change; V04 checks required synthetic compliance documents; V05 flags shared masked suffixes. New vendors require registration, tax and bank documents with consistent fields and independent reviewer reason. No external verification is claimed.
3. Match unique authorized obligation by vendor and explicit PO and/or shipment reference; both must match if present. A unique shipment can match without a PO. I05/I03/I07 require authorized obligation, matching USD currency and fulfillment. Missing or ambiguous references hold. No semantic embedding fallback is shipped; ambiguity is safer than speculative financial matching.
4. I01 requires invoice number, date, vendor, tax ID, currency, subtotal, tax and total, source evidence and no unresolved transcript/conflict. I02 checks line total = subtotal and subtotal + tax = total exactly. Unsupported tax is held. Freight base cost must be within both percentage and absolute tolerance; detention uses max(0, qualifying hours - free hours) × rate, capped by policy. Unloading/toll requires verified receipt of matching shipment, service, amount, currency and receipt identity. Goods quantities must not exceed ordered/received remaining quantities, and price/arithmetic must match. Unknown charges hold. I06 prevents overconsumption of obligation based on prior latest CLEAR shadow recommendations.
5. I04 rejects a confirmed repeated vendor invoice identifier, holds changed-number base freight claims already cleared for the same shipment, and prevents repeated accessorial charges. A matching PDF hash returns the existing case. Corrected versions can replace only held cases and cannot change established vendor or obligation identities. No actual payment reservation or credit-note reversal is made.
6. G01 records evidence references, G02 holds at configured human threshold (finance-controller release is not in scope), G03 blocks model control of decisions. Any REJECT rule wins, then HOLD, otherwise CLEAR. `payment_eligible` is always `false`. Supported amount is contractual support, not approval or paid money. Disputed = invoice total minus supported amount; even when disputed is zero, an identity/evidence hold can block the full invoice.
7. Every new decision appends history, rule evidence and event timestamps. A blocked case creates a draft corrective request. A verified receipt, vendor status change, bank verification, new/amended PO, delivery confirmation, corrected invoice or policy publication reruns dependent cases automatically inside the same state mutation. Rejected cases are not automatically revived.

## Security model and controls

Only fictional data; no real payments. The Gemini key is server-only. PDF instructions are treated as untrusted; model has no tools or decision permission. Backend validates data, role capabilities, upload size, origins and signed extraction. Shared role sessions are HMAC-authenticated bearer tokens expiring after 12 hours and stored in browser sessionStorage, not production SSO or cookie sessions. Passwords are strong derived values or explicit overrides. Default mode roles are simulated. The code enforces same-origin requests, static CSP, no-store API headers, and best-effort per-instance extraction rate limiting. Cloud deployment still needs dependency/runtime audit and external security checks. No production security certification, immutable external ledger, distributed quota, malware scanner or real bank verification exists.

## Engineering choices

Python was chosen because native PDF extraction and Decimal arithmetic are reliable and locally testable. Plain JavaScript avoids a frontend build dependency, reducing deployment complexity. pypdf is the only required runtime package. The optional provider adapter uses Python's standard HTTP library; no provider SDK is required. The cloud deployment cannot depend on Tesseract binaries, so its scan path is Gemini plus review, with a manual transcript fallback. Offline local OCR can be installed separately. These choices are scope changes from the earlier Docker implementation, not claims that the two codebases are identical.
