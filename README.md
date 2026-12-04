# ProcureIQ Cloud Edition

**Agentic Finance Operations Intelligence** — a runnable, serverless shadow-mode application for the Zamp AI Solutions Analyst assignment. It is a separate implementation of the agreed ProcureIQ design, not a migration of the Codex/Docker repository. It uses native PDF parsing, a server-side Gemini multimodal adapter, deterministic reconciliation, evidence review, and event-triggered reassessment. All master records and sample documents are fictional.

## Start here

Deploy this repository to **Vercel**. No Docker, background daemon, laptop tunnel, Node build, or self-hosted database is required in the default browser-local mode. The only environment variable needed to enable live AI extraction is `GEMINI_API_KEY`.

Two operating modes are supported:

| Mode | Environment | History and roles | Intended use |
|---|---|---|---|
| Browser-local (default) | `GEMINI_API_KEY` for AI; native PDF path works without it | A signed workspace in browser localStorage, PDF files in IndexedDB, explicit demo role switching | Fast deployment and self-contained individual demo |
| Shared cloud (optional) | `GEMINI_API_KEY` + `NEON_DATABASE_URL`; initialize schema | Shared persistent PostgreSQL state and PDFs, separate authenticated AP/procurement/compliance/auditor roles, revision-checked commits | Better when the reviewer must return later or operate from multiple browsers |

The default is deliberately not a shared, multi-user financial system. It allows a reviewer to run the entire workflow within their own browser without provisioning additional infrastructure. Shared cloud mode has a Neon SQL-over-HTTPS adapter; that adapter's live cloud connection has **not** been tested here. Its equivalent local SQLite adapter, role authentication and concurrent revision checks have been tested. No real payment eligibility or payment execution is available in either mode.

## Deploy to Vercel in five steps

1. Extract the ZIP. Create a private GitHub repository and upload the **contents** of this directory, including `api`, `core`, `public`, `vercel.json`, `.python-version`, and `requirements.txt`.
2. Open https://vercel.com/new and import that repository. Use the repository root, select **Other** if a framework preset is requested, and keep the supplied output directory `public`. No build command is needed. Do not set the root to `public` (the backend would be omitted).
3. Add `GEMINI_API_KEY` in Vercel Project Settings → Environment Variables for Production. Optional: `GEMINI_MODEL`, default `gemini-3.5-flash-lite`; configure a model available to your own API account. Do not prefix the secret with `NEXT_PUBLIC_` or put it in JavaScript.
4. Deploy. Verify `/api/workflow` reports `status: ok`, `shadow_mode: true`, and `provider_configured: true` when the key is present.
5. Run `python scripts/access_code.py` locally. Enter the Gemini key at the hidden prompt (or keep it in a private `.env`). Use the printed **reviewer access code** to enter the deployed site. Share the access code privately, never the Gemini key. Alternatively, set your own strong `DEMO_ACCESS_CODE` in Vercel and use that instead.

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for local running, shared database setup, troubleshooting, and cloud smoke checks. The app is packaged for Vercel's Python functions, **not** Netlify's JavaScript functions. No public deployment has been performed from this environment.

## Run locally

Python 3.13 recommended. On Windows PowerShell:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env privately if using Gemini.
.\.venv\Scripts\python dev_server.py 8000
```

Open http://127.0.0.1:8000. On Linux/macOS use `python3 -m venv .venv`, `.venv/bin/python -m pip install -r requirements.txt`, `cp .env.example .env`, and `.venv/bin/python dev_server.py 8000`.

For local offline scanned-PDF OCR install Tesseract on your operating system and `pip install pymupdf`. The Vercel runtime does not include that native binary or optional rasterizer by default; scanned PDFs there use live Gemini with AP confirmation, or a manually entered transcript if AI is unavailable. Native PDFs still use real pypdf extraction without Gemini. No live Gemini call was possible here because no API key or internet access was available.

## Quick demo

1. **Agent workspace → Use** next to the happy-path sample → Open case. See `CLEAR`, evidence and policy checks.
2. Use the scanned freight exception sample. If Gemini visual transcription is used, click **Original PDF**, compare the actual fields, then **Confirm extracted fields** with a review reason. This is a separate evidence check, not an automatic approval. The case shows USD 2,650 supported and USD 150 disputed on a USD 2,800 invoice.
3. Open **Supporting evidence → Use sample receipt** (or attach `unloading-receipt.pdf`).
4. Change the top-right role to Procurement. In shared mode authenticate using that role password. Open **Approval centre → Verify evidence**, inspect the original receipt, enter a meaningful review reason, and submit.
5. The backend automatically reruns the invoice, shows USD 2,800 supported, and preserves the original hold. Open **Decision history**. No payments are made.
6. Explore pending-vendor, bank-change, changed-number duplicate, and goods partial-invoice samples. The duplicate sample should be used after the happy invoice; the second goods invoice after the first.

The sample library contains actual generated PDFs, not fixture-specific response shortcuts. Every invoice is parsed and evaluated through the same runtime logic. [docs/DEMO.md](docs/DEMO.md) contains exact journeys and narration.

## What is included

- Responsive enterprise dashboard, invoice upload, real execution events, evidence and original PDF inspection, decision history.
- Vendor master, document-backed onboarding, bank-change requests and independent reviews.
- Procurement ledger, freight rate-card checks, one-line goods procurement records, delivery updates and authorised freight amendments.
- Decimal arithmetic, cumulative balance checks, duplicate identity and obligation checks, currency and delivery controls, source-backed decision rules.
- Case-linked receipts, draft communications, automatic reassessment, corrected invoice lineage, reviewer feedback, versioned AOPs and replay-based approval.
- CSV shadow decision export, JSON workspace export, control regression runner, measured local PDF benchmark report.
- Default isolated browser workspace, optional shared authenticated persistence, local dev server, Vercel configuration, environment template, tests and synthetic fixtures.

## Test and benchmark

```bash
python -m pip install pytest reportlab pymupdf playwright
python -m pytest -q tests/test_workflow.py tests/test_shared.py tests/test_http.py
python scripts/benchmark.py --final
python -m playwright install chromium
python tests/browser_smoke.py
```

`benchmark.py --final` reads the packaged frozen corpus. `--generate` deliberately creates new files and labels; do not regenerate the locked corpus when reproducing the packaged benchmark. Local OCR requires Tesseract. `tests/browser_offline_harness.py` is the special offline Chromium DOM harness used here; it bridges storage and networking but calls the real Python HTTP backend. Normal workstation browser testing should use `browser_smoke.py`.

## Important limits and safety

- Only synthetic documents; no real tax or bank authority, payments, ERP posting, AML checks or banking transactions.
- The default workspace has simulated roles, no authoritative shared database, and a client-retained state envelope; it is not a production segregation-of-duties system. Shared mode introduces backend role authentication and optimistic database commits, but live Neon/Vercel verification is still required.
- PDFs are limited to 2 MB and 1–8 unencrypted pages. The supported extraction labels and freight/goods line formats are deliberately scoped. Unknown layouts, missing evidence, unsupported currencies, nonzero tax policies and unsupported invoice types must be held for review. The browser can store up to 50 invoice cases and 1.5 MB of serialized workspace history.
- A provider response is not a guarantee of correctness. Scanned model-only transcription requires explicit source confirmation. The evaluation uses generated, constrained layouts and measures transcript quotation grounding, not pixel-level independent evidence. Actual Gemini performance is not measured in this edition yet.
- Vercel hosting, Neon and Gemini have plan limits. Use eligible free tiers, review terms and quotas, and do not enable paid billing if you want zero expenditure. The API uses a reviewer code or authenticated role sessions, but the request limiter is per instance, not a hard distributed quota. Restrict provider credentials and monitor usage.
- The packaged code does not claim security certification or a production-ready finance system. Read [docs/SCOPE_AND_LIMITATIONS.md](docs/SCOPE_AND_LIMITATIONS.md) and [docs/TEST_REPORT.md](docs/TEST_REPORT.md).

## Directory map

```text
api/workflow.py               Vercel Python function
core/documents.py             PDF / OCR / Gemini and evidence parser
core/engine.py                Deterministic controls and workflow state
core/service.py               Command dispatch, signed envelopes, rate limits
core/shared.py                Optional Neon / local SQLite persistence and role sessions
core/evaluation.py            Executable deterministic regression cases
core/seed.py                  Synthetic procurement/vendor master
public/                       Static web application, samples, offline benchmark report
scripts/                      Access-code, role-password, fixture and benchmark tools
tests/                        Backend, HTTP, concurrent shared-mode and browser tests
docs/                         Deployment, architecture, demo, test report and screenshots
```
