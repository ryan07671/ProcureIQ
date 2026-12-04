# Deployment and configuration

## Recommended zero-infrastructure option: Vercel

The default app runs on Vercel static hosting plus a Python serverless function, with browser-retained state. It does not depend on your laptop after the Vercel deployment is complete. Vercel's free Hobby plan has eligibility and resource limits; Gemini quotas and any optional database plan are separate. Confirm your accounts are using eligible no-cost plans. Do not purchase credits or enable automatic paid billing unless desired.

### Vercel Dashboard

1. Create a private GitHub repository; push this project directory as its root. Include dotfiles `.python-version`, `.vercelignore`, `.gitignore` and `vercel.json`. Never upload `.env`.
2. Import the repository at https://vercel.com/new. Choose **Other** if prompted for a framework. Set root directory to the project root, not `public`; build command blank; output directory `public`. The checked-in configuration declares the native Python function and static output. Vercel installs the runtime requirement from `requirements.txt`.
3. Under **Environment Variables**, add `GEMINI_API_KEY` for Production. Optionally set `GEMINI_MODEL=gemini-3.5-flash-lite` or another model your API account supports. If you prefer your own access code, add a strong `DEMO_ACCESS_CODE`. Otherwise the app derives a separate 20-character reviewer code using HMAC and your key. The key itself never enters frontend code. To compute the derived code, run `python scripts/access_code.py` locally; paste the key only into its hidden input or use your private `.env`.
4. Deploy. If adding variables after an existing deployment, redeploy so functions receive the new settings. View the deployment URL and `/api/workflow` status. It must say `provider_configured: true` for an AI-enabled build. This status only checks configuration, not whether Gemini is reachable.
5. Open a fresh browser profile, enter the reviewer code, process `happy.pdf`. Inspect the provider response on the case. For a scan, verify the extracted fields against the original before confirming the transcript. Complete the receipt workflow from the Approval centre. Repeat from mobile data or a different device to verify the cloud URL (browser-local mode starts a separate workspace per profile).

Optional CLI after GitHub setup:

```bash
npx vercel login
npx vercel link
npx vercel env add GEMINI_API_KEY production
npx vercel --prod
```

Never pass the key inline in a shared command history or paste it into an issue. Choose the personal project you intend to deploy; do not enable paid features. The CLI steps were not executed here because no authorized Vercel project is available.

### Optional: independent reviewers and shared persistent records

This is the stronger submission mode if AP and procurement should log in from different devices. It requires a separate database connection string, not just the Gemini key.

1. Create a dedicated synthetic Neon PostgreSQL project using an eligible free plan at https://console.neon.tech/. Do not use a production database.
2. Open its SQL editor and execute the checked-in `docs/neon-schema.sql` to initialize the two tables. Use a database role with only the access required by these tables when possible.
3. Copy a Neon connection string and add `NEON_DATABASE_URL` to Vercel server-side environment variables. Keep it private. Set `GEMINI_API_KEY` (or a strong `APP_SIGNING_SECRET` when testing without Gemini). Optional `DEMO_AP_PASSWORD`, `DEMO_PROCUREMENT_PASSWORD`, `DEMO_COMPLIANCE_PASSWORD`, `DEMO_AUDITOR_PASSWORD` override derived strong role passwords.
4. Run `python scripts/role_passwords.py` locally. It reads the same private `.env` values or asks for your signing secret / Gemini key via hidden input, then prints four distinct passwords. Ensure the secret and any overrides match the Vercel environment. Share only the role credentials privately. Redeploy Vercel.
5. The status endpoint should now report `storage: neon` and `role_login_required: true`. Log in as AP, then as Procurement in a separate browser. Use the **Refresh** button to retrieve the current shared state if the other reviewer has just changed it. The first successful read seeds the fictional records. A conflicting concurrent mutation receives HTTP 409; refresh, review current state, then retry. The API prevents committing stale shadow commitments.
6. Verify both invoice PDF uploads, stored originals, role restrictions, independent review, historical persistence and database records after a new function invocation. The optional Neon HTTP adapter was implemented against the SQL transport contract but **not live-tested** here. Use browser-local mode if you cannot verify this optional connection before submission.

Shared workspace reset is deliberately disabled in the UI. For rehearsal, use a separate dedicated database or the browser-local mode. The two tables hold a single fictional workspace and hashed PDF references. No production multi-tenant RLS, real identity provider or real financial handoff exists.

### Environment reference

| Variable | Required? | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | For live multimodal extraction | Server-only API key; also derives default demo access code and state signing key |
| `GEMINI_MODEL` | No | Default `gemini-3.5-flash-lite`; choose an available model |
| `DEMO_ACCESS_CODE` | No | Override the derived reviewer code in browser-local mode |
| `APP_SIGNING_SECRET` | Optional; strongly recommended for durable mode | Stable strong secret independent of Gemini rotation; do not change during a demo |
| `NEON_DATABASE_URL` | Optional shared mode | Dedicated Neon PostgreSQL connection string |
| `DEMO_*_PASSWORD` | Optional shared mode | Strong independent overrides for AP, procurement, compliance, auditor |
| `LOCAL_SQLITE_PATH` | Local tests only | Enables shared-mode SQLite database on your machine; ignored if `VERCEL` is set |
| `PUBLIC_ORIGIN` | Optional | Exact allowed web origin; if unset request Origin host is checked against Host |

`GEMINI_API_KEY` alone activates a derived browser-demo access code; no public unauthenticated AI endpoint is enabled. Without a key or explicit code, the native-only synthetic browser demo is open. Use a fresh Gemini project key with applicable free quotas. The per-instance limiter cannot guarantee globally bounded spending; provider limits and account billing settings are authoritative.

### Local shared mode without Neon

For local testing, set `LOCAL_SQLITE_PATH=procureiq-demo.sqlite`, `APP_SIGNING_SECRET=<strong random value>` in `.env`; the local server automatically creates the two tables. Keep Gemini optional, use `scripts/role_passwords.py`, and start `python dev_server.py`. The SQLite file is ignored by Git and is not a Vercel persistence solution. Do not deploy it.

### Troubleshooting

- **404 `/api/workflow`:** project root incorrectly points to `public`, function omitted, or Python runtime build failed. Check Vercel logs and root configuration.
- **401 access code:** use reviewer code, not Gemini key; if `DEMO_ACCESS_CODE` is set, it overrides the derived code. In shared mode use the relevant role password.
- **Invalid workspace signature:** a key/secret changed; export any local history you still need, then reset only your local synthetic workspace. Shared mode reads authoritative database state and issues newly signed envelopes.
- **Gemini 401/403/404/429/503:** verify account model, key and quotas; native PDF parsing remains available. On Vercel, for a scan with no readable source, use manual single-page transcription and AP confirmation or retry later. No provider success is fabricated.
- **PDF too large:** keep the original under 2 MB and 8 pages; JSON base64 overhead is accounted for. For a larger file, create a smaller synthetic test document rather than trying to bypass limits.
- **Receipt verification missing:** AP must first attach a readable receipt on the case; select Procurement in the role control (authenticate separately in shared mode); open Approval centre. The button is **Verify evidence**.
- **Duplicate replay:** exact file returns original case; use a clean browser-local workspace before a new demo. Changed invoice number claiming the same previously recommended base charge is held. Do not reset a shared reviewer workspace accidentally.
- **409 shared conflict:** another role updated the same workspace. Refresh and re-evaluate the current state; then repeat the action. A single global revision protects the small synthetic ledger.
- **Direct Netlify import:** this package uses Python `BaseHTTPRequestHandler`, which is configured for Vercel. Netlify's native Functions runtime expects JavaScript/TypeScript or Go. Use Vercel, or deliberately port the API before Netlify; do not deploy only `public` and expect processing to work.

### Official deployment/API references

- Vercel Python functions: https://vercel.com/docs/functions/runtimes/python
- Vercel configuration: https://vercel.com/docs/project-configuration/vercel-json
- Vercel function limits: https://vercel.com/docs/functions/limitations
- Gemini API: https://ai.google.dev/gemini-api/docs
- Neon connection setup: https://neon.com/docs/connect/connect-from-any-app

These references informed the configuration; actual deployment remains to be verified with your account.
