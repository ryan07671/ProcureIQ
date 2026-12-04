# Scope, design changes and limitations

This is a separate, runnable Vercel-oriented implementation of the earlier ProcureIQ concept, built without access to the user's Codex source repository. The earlier design's complete production-oriented stack and test evidence cannot be imported by assumption. The core objective remains PS-1 invoice-to-reasoned-decision with integrated PS-2 vendor verification. All features below are in the synthetic shadow-mode implementation unless explicitly limited.

| Original module | Implemented | Remaining limits / deferred |
|---|---|---|
| Intelligent intake | Actual PDF upload, file fingerprint, size/page limit, built-in sample library | Email inbox, attachment batch classification and malware scanning not implemented |
| Document intelligence | Native pypdf, optional local Tesseract OCR, Gemini visual adapter with source quotes, manual fallback and confirmation | Live Gemini unverified here; on Vercel no native Tesseract; narrow label/line formats; no pixel bounding boxes or independently calibrated confidence |
| Vendor intelligence | New supplier form, three document types, field consistency, status, bank-change review and dependent reruns | Synthetic US EIN format and masked bank suffix; no government registry, KYB, actual ownership or sanctions verification |
| Procurement intelligence | Seed and manually create records, one-line goods obligations, freight rates, delivery and approved amendments | No real ERP integration, CSV batch import or complex multi-line PO creation UI |
| Invoice intelligence | Explicit PO/shipment matching, Decimal arithmetic, base freight, detention, unloading/toll evidence, partial goods quantities, cumulative balance | No arbitrary fuzzy/semantic match, full tax/FX, non-PO workflow, credit-note reversal, recurring/service contracts or automatic multi-invoice PDF split; unsupported data hold |
| Risk intelligence | Exact replay, vendor identity duplicate, changed-number base claim, bank mismatch, cumulative balance | No actual payment reservations or advanced graph/anomaly scoring; masked suffix is a risk signal, not full bank identity |
| Orchestration | Actual extraction request and deterministic plan/execute/validate phases, real stage events, synchronous event-triggered reruns | No continuously running worker, SSE stream or durable background queue; serverless request-bound execution, retry via UI |
| Policy engine | Configurable rate, cap, tolerance, approval threshold; mandatory rules not alterable by LLM | Limited fictional USD policy; high-value controller approvals remain held |
| Resolution | Case-linked receipt review, automatic reruns, corrected invoice version history, drafts | No actual outbound email, vendor self-service login or timed SLA reminders |
| Governance / learning | Feedback, policy proposal, replay, independent publication, old decisions | Browser-only roles simulated; optional shared roles authenticated but no enterprise SSO, MFA or external immutable audit ledger |
| Control tower | Actual invoice ledger, held exposure, vendor readiness, exception queue, export | No real savings or working-capital claims, no external finance copilot |
| Evaluation | 14 deterministic regression cases, 60 actual generated PDF cases, measured report | Synthetic constrained layouts; no live provider benchmark or production accuracy claim |

## Deliberate architecture compromises

- Default mode requires only a Gemini key for AI and does not require an external database. Each browser has its own workspace, original PDFs and history. Other devices begin with fresh seed records. It is appropriate for a self-contained demonstration but not multi-user finance operations. A valid older signed state can be replayed; no true server-side ledger is authoritative in this mode.
- Optional shared mode uses server-side role sessions and Neon SQL-over-HTTPS storage. It protects concurrent shadow commitments with a single atomic revision check. Local SQLite tests verify the algorithm, not a deployed Neon database. It needs an additional connection string and one-time schema setup. Shared mode is a single synthetic workspace, not production tenancy. Browser roles are actual demo-authenticated identities only in shared mode.
- The application is permanently shadow-only. `CLEAR` is a recommendation, never a payment instruction. No ERP posting, real accounting handoff, production payment authorization or money transfer is implemented. CSV export is an accounting-ready recommendation ledger, not a transaction file.
- The user asked to be able to add the Gemini key later. Without it, native PDFs process normally. Local scans use Tesseract if installed; deployed scans use Gemini or the explicit human transcript fallback. This is not identical to the previous always-running Docker application's OCR environment.
- Vercel's static frontend and Python function are the deployment target. Netlify is not directly supported by this Python code. Actual deployment, cloud security, provider availability and free-plan eligibility depend on the user's authorized accounts and must be verified.

## Security and operational constraints

Use only fictional records. Maximum PDF size 2 MB, up to 8 pages, 50 cases and 1.5 MB workspace history. Public API access is restricted by derived or explicit reviewer code when Gemini is configured, or authenticated role sessions in shared mode. Per-instance rate limiting is best-effort and does not bound total provider cost. Use strong credentials, provider quota restrictions, private repository, and no paid billing if zero cost is required. No production malware scanning, independent security audit, security certification, external audit tamper-proofing, distributed rate limiter, or data retention/backup policy is shipped. Shared mode stores private original PDFs in its database; only authenticated workspace users may retrieve referenced records. Review Vercel configuration and actual security before submission.

## Submission recommendation

Use browser-local mode if the fastest deployment with one key is essential. Use the optional shared mode if the interview requires separate reviewer logins and persistent history across devices, after verifying the Neon connection. Clearly identify the mode used in your submission. Do not claim a public deployment, live Gemini accuracy or cloud verification until you have executed and confirmed it.
