# Before making the demo public

- Use synthetic sample PDFs only; no real invoice, personal data or bank details.
- Add the key as a server-side Vercel environment variable; ensure `.env` is ignored and not committed. Use access-code or role-password scripts locally; share only intended demo credentials privately.
- Verify `GET /api/workflow`, incorrect credentials rejection, same-origin enforcement, invalid PDF rejection, actual upload/review, and no `payment_eligible=true` record.
- If using Neon, select a dedicated demo database; ensure database URL is private, roles restricted, schema initialized, shared role authentication works, and two concurrent updates conflict safely. Do not expose database connection details.
- Check provider model quotas and free-plan usage. A reviewer with an access code can issue bounded per-instance extraction calls; this is not a distributed global spending limit.
- Check Vercel runtime dependency audit, function logs, upload limits and CSP. The package has no Node dependencies; Python pin installation and production security are not verified here.
- Keep the application shadow-only. Never add real payment or ERP-write authority to a public demo.
