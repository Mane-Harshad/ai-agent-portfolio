# Public deployment

Research Intelligence retains its original local entry point, `backend.main:app`. The public entry point, `backend.public_demo:app`, has a separate, temporary in-memory workspace. It never opens the local SQLite database. The recorded approved solar-market project and the published PDF/Markdown report are read-only examples. New projects, added sources, evidence, claims and review state belong to the visitor session only.

## Render backend

Create a Python web service in the repository with root directory `03-research-brief-generator`.

- Build: `pip install -r requirements.txt`
- Start: `python -m uvicorn backend.public_demo:app --host 0.0.0.0 --port $PORT --workers 1 --no-access-log`
- Health check: `/api/health`
- Suggested Python version: `3.11.11`
- Set `PUBLIC_DEMO_AI_ENABLED=true`, `GEMINI_API_KEY`, `GEMINI_MODEL` (the supported model used locally), `GEMINI_MIN_INTERVAL_SECONDS=5` in Render only. Without explicit enablement and a key, AI operations are disabled. A health response indicating AI enabled means configuration exists, not that the provider has authenticated successfully.

One worker is required because sessions, AI jobs and counters are process-local. Do not expose the unrestricted local entry point.

## Vercel frontend

In `vercel.json`, replace `replace-with-render-host.invalid` with the actual Render hostname. Import the same repository with root directory `03-research-brief-generator`, framework Other, build `node deployment/build.mjs`, output `dist`. No frontend secrets are needed. The build copies only the original frontend assets, the approved recorded research JSON and the two approved reports, then applies the public adapter. Original local frontend files are not edited. External rewrites forward `/api/*` to Render.

The static recorded project and report downloads remain available while the backend starts. A status line indicates connection readiness. Create a new research project to experiment. Users can paste source text or upload permitted PDF, TXT or MD documents and retain original source URLs as citations. Anonymous server-side URL retrieval is deliberately disabled to reduce network-abuse exposure; it remains available in the original local application. PDF extraction accepts readable text only, not scanned or encrypted PDFs. It runs in a time- and memory-bounded child process; this is not a full security sandbox. Upload only public or authorised, non-confidential material. Confirm the original sources and usage rights.

## Limits and behaviour

- 12 temporary sessions; 20 minutes of inactivity; maximum 3 new projects, 8 added sources, 4 selected sources and 80 write attempts per session (including unsuccessful attempts reaching the operation guard).
- 1 MB uploaded document, 20 PDF pages, 12,000 characters per source. No arbitrary network fetches. Original source links can be opened in the user's browser.
- Maximum 9 AI operations per session (extraction, generation, verification count separately), 12 per hour and 24 per rolling 24 hours globally, one concurrent AI operation. Existing Gemini client may retry a failed request. These are operation counters, not hard token, request or billing limits. They reset on restart. Use a dedicated appropriately quota-limited API project; avoid enabling billing unnecessarily.
- Jobs run asynchronously and are polled by the frontend. AI errors leave the saved session research unchanged. Do not send personal or confidential material to the service or Gemini. Sessions are temporary and lost on reload, expiration or process restart. They are bearer-token isolated, not authenticated user accounts. The original recorded project remains unchanged.
- Verification and human approval remain mandatory for new exports. Claim edits invalidate verification and approval. The approved original PDF and Markdown are independently served from Vercel.

This is a limited public portfolio environment, not a production multi-tenant system. Shared limits can be exhausted by other visitors; cloud memory, cold starts and live provider connectivity must be tested. Keep the existing full local application for unrestricted workflows.

## Verification

Run `python -m pytest -q`, `node deployment/build.mjs`, and `node --check dist/app.js`. After deployment, test the direct and proxied `/api/health` endpoints; open the Vercel page after Render has been idle; inspect the existing brief and download it before connection; create new research, add permitted source material, select sources, extract evidence, generate a brief, verify claims, approve and export. Open a second private browser session and check that the original project is unchanged and the other session's new research is absent. The local tests simulate provider results; they do not establish actual cloud inference or memory performance.
