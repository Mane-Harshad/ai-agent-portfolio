# Public demonstration deployment

The public site uses a static Vercel build and a restricted FastAPI service on Render. The original local application (`backend.main:app`) is unchanged in capability. Do not expose that unrestricted entry point publicly.

## Public capabilities

The static site includes the recorded, approved synthetic workflow (100 records, 46 findings), source records, and the three approved report downloads. This content remains usable if the live service is sleeping or unavailable. The historical AI-requested tool trace is recorded evidence, not a new API execution.

After the service connects, visitors can run real deterministic checks against the bundled synthetic sample, configure the supported rules, and review findings, edit a qualitative note and approve a report in a temporary isolated session. These actions are demonstration reviews, not changes to the original approved result. Only the original approved report is downloadable in the public pilot; new session reports are preview-only. Arbitrary imports, external AI calls and retries are disabled. No Gemini key is needed or should be configured on the public service.

Sessions are held in memory and expire after 20 minutes of inactivity, or when the service restarts. Reloading the frontend returns to the recorded example. Each session permits up to three runs; the server limits concurrent sessions, mutation frequency and request size. These measures bound resource use but are not production-grade abuse protection. The free host may sleep or reach its service limits.

## Render backend

Create a Web Service from the repository, branch `main`:

| Setting | Value |
| --- | --- |
| Root directory | `04-workflow-automation` |
| Language | Python 3 |
| Build command | `pip install -r requirements.txt` |
| Start command | `python -m uvicorn backend.public_demo:app --host 0.0.0.0 --port $PORT --workers 1` |
| Instance | Free |
| Health check path | `/api/health` |

Use a single worker because session state is process-local. Do not add a persistent disk or Gemini API credentials. Open the assigned HTTPS service URL with `/api/health` appended. The JSON response must identify `mode: public-demo`, `status: ready`, and `ai_enabled: false`.

## Vercel frontend

Replace `https://replace-with-render-host.invalid` in this project's `vercel.json` with the exact HTTPS origin assigned by Render (no trailing slash). Commit and push the configuration. Import the same repository into Vercel with root directory `04-workflow-automation`, framework preset **Other**, build command `node deployment/build.mjs`, output directory `dist`. The project has no frontend package installation requirement. The config forwards only `/api/*` to the backend; all static content is served from the built output. No API secrets are required. Confirm that the Vercel project has public access and does not require a Vercel login.

## Verification

1. From an existing local Python environment, run `python -m pytest -q` from the project directory. Build the static site with `node deployment/build.mjs` (Node.js required only for the static build).
2. Open the Vercel site in an incognito window after the Render service has been idle. Confirm the recorded dashboard, filtering, source-record inspection and three report downloads work without waiting for the API. The connection indicator should eventually show live checks available or offer a retry without hiding the recorded data.
3. Visit `<vercel-origin>/api/health` and confirm the expected JSON, verifying that the proxy is configured correctly.
4. Run a deterministic check with the default configuration (100 records, 46 findings). Inspect its controller tool trace. Change a finding in the temporary run and approve its report; a subsequent edit must invalidate approval. The original recorded run must remain unchanged. Verify the same original data in a second incognito session.
5. Confirm uploaded files and Gemini calls are not available in the public mode. The locally hosted full version still uses `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`.
6. Publish the frontend link in the portfolio only after these checks pass.

The saved static snapshot can be rebuilt from the approved `evaluation/product_results.json` and bundled synthetic workbook using `python -m deployment.build_snapshot`. Keep the matching approved reports in `docs/`. This does not require the local runtime database or a new Gemini execution.
