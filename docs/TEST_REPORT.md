# Verified test report — Cloud Edition

## Execution environment and scope

Python 3.13.5, preinstalled pypdf 5.9.0, PyMuPDF 1.26.7 and local Tesseract, Node 22 syntax check, Chromium via Playwright. Cloud requirements pin pypdf 7.2.0 (a published release) but the container has no package-registry network access, so that exact install and a Vercel build were not tested. No Gemini or Neon credentials were available. No live Gemini responses, public URLs, cloud security outcomes or provider costs are claimed for this new implementation. Results from the earlier Codex Docker application were not reused.

## Automated backend / HTTP tests

Executed `PYTHONPATH=. pytest -q tests/test_workflow.py tests/test_shared.py tests/test_http.py`.

**25 passed, 0 failed** on the local environment. Tests cover native PDF extraction, CLEAR, exact replay, scanned USD 150 hold and receipt verification, preserved decisions, pending vendor approval, bank-change verification, changed-number duplicate, cumulative goods billing, invalid PDF, tampered envelope, role restrictions, policy versioning, actual deterministic control suite, mocked Gemini request/response contract, visual transcript confirmation gate, access-code derivation, receipt service mismatch, document-backed vendor onboarding, procurement creation/amendment, corrected invoice lineage, authenticated shared-mode role enforcement, cross-role shared reassessment and original PDF retrieval, concurrent distinct shadow claims against a common obligation, and actual local HTTP authentication/origin/PDF processing.

The shared-mode concurrency test used two distinct goods claims totalling 11 units against 10 authorized. Both submitted against revision 0; one commit succeeded and the other returned a revision conflict. After refreshing and retrying, one recommendation was CLEAR and one HOLD. This was verified with the local SQLite adapter, not live PostgreSQL.

`python -m py_compile core/*.py api/workflow.py dev_server.py` and `node --check public/app.js` succeeded.

## PDF evaluation

The actual generated corpus contains 60 labelled invoice cases and additional prerequisite PDFs for historical scenarios. Category allocation: 15 standard, 10 scanned, 8 vendor, 8 partial/overbilling, 7 duplicate/replay, 5 missing-reference, 4 unsupported freight charge, 3 missing/conflicting or adversarial-field cases. Templates differ by split but remain simple label-based synthetic layouts. Expected labels and fields are isolated in `tests/benchmark/manifest.json`, not used by application runtime. Document generation used ReportLab and real image-only PDF rasterization; local Tesseract OCR extracted the scan text. Gemini was disabled.

| Split | Cases | Correct outcomes | False clearance count / blocking cases | Critical fields exact | Transcript quote grounding |
|---|---:|---:|---:|---:|---:|
| Development | 30 | 30 | 0/15 | 239/239 | 239/239 |
| Validation | 10 | 10 | 0/6 | 80/80 | 80/80 |
| Frozen holdout | 20 | 20 | 0/12 | 160/160 | 160/160 |
| Total | 60 | 60 | 0/33 | 479/479 | 479/479 |

`public/benchmark-report.json` includes per-case actual decisions, source method, timings, manifest hash and counts. The first holdout evaluation was performed after development/validation runs. A subsequent code change reran it as regression; the unchanged metrics above should not be interpreted as an independently collected second holdout. One exact replay is scored as REPLAY rather than a new clearance. All data are synthetic with narrow supported layouts. The evidence metric checks whether the quoted text occurs in the stored transcript, not visual correctness or independently verified pixel evidence. These results are not comparable to the earlier Codex implementation's benchmark or a production invoice distribution; they do not establish general accuracy.

The app's interactive control regression also executed **14/14** correct outcomes from separately defined deterministic text fixtures. It is not an extraction benchmark.

## Browser testing and visual inspection

Direct Chrome navigation to local or test HTTP URLs was rejected by the environment (`ERR_BLOCKED_BY_ADMINISTRATOR`). Consequently the genuine networked browser smoke (`tests/browser_smoke.py`) could not run here. An offline Chromium DOM integration harness (`tests/browser_offline_harness.py`) loaded the actual HTML, CSS and JS, bridged browser storage/networking, and made actual HTTP calls to the Python backend. It passed real sample uploads, policy and evidence display, scanned $150 hold, independent procurement review, automatic $2,800 reassessment, retained original decision and interactive regression. It did not verify real IndexedDB/localStorage persistence across browser restarts, a real Vercel browser session or full browser network security. UI screenshots under `docs` were captured from this harness and visually inspected; they are not public deployment screenshots.

## Release gates still open

- Install exact runtime dependency on Vercel and verify build/runtime route/import behavior.
- Set an authorized Gemini key; verify live native and scanned model responses and actual latency/cost. The model contract unit test is mocked and cannot establish provider availability.
- Verify genuine browser HTTPS navigation, persistent browser storage, original PDF opening, upload, review and history using a fresh profile; run the supplied workstation Playwright script with real local networking.
- If enabling optional Neon, run migration and verify actual PostgreSQL transport, data persistence and concurrent conflicts in the cloud. Local SQLite is a meaningful test but not a Neon verification.
- Review production dependency/runtime security, account quotas, rate limiting and intended demo access before exposing the link. No security audit or certification is claimed.
