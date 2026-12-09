# Public deployment

The Vercel static frontend contains the genuine recorded synthetic workflow and approved reports. It remains usable when the Render API is sleeping. The separate public API (`backend.public_demo:app`) supports temporary visitor workflows without accessing the local SQLite database. The full local application continues to run with `backend.main:app`.

## Public capabilities

- Inspect recorded results (100 records, 46 findings), original source records and seven historical model-requested tool calls. The original reports are available as static downloads.
- Import permitted non-confidential Excel or UTF-8 CSV files, preview worksheets, map columns, validate records and configure deterministic rules.
- Run deterministic checks, or opt into Gemini-assisted tool execution when configured. AI requests run in a background thread; the interface polls for completion. Required checks still run if Gemini fails, with a separately labelled local note where appropriate.
- Inspect a run's own input snapshot, review exceptions, edit the note, explicitly approve the current revision and export PDF, Excel or Markdown. Approval is invalidated by later edits. The original recorded run is read-only.

## Resource and privacy boundaries

Only permitted non-confidential test data should be uploaded. File contents are processed in memory or temporary multipart storage; visitor sessions and runs are not written to the application database or the public static snapshot. AI tool responses contain aggregate metrics and restricted structured finding identifiers, types, severity and recommended actions, not raw cell text. External provider terms apply. Session access is confined to a randomly generated token carried in a request header. API responses use `Cache-Control: no-store`. This is a bounded public portfolio environment, not a production multi-tenant service.

| Limit | Value |
| --- | --- |
| Upload | 2 MB, 500 data rows, 40 columns, 10 worksheets |
| Expanded XLSX | 8 MB, 200 archive entries, no encrypted or entity-declaring XML |
| Cell length | 200 characters for mapped values and preview; total text limit 160,000 characters |
| Sessions | 12 active; 20 minutes of inactivity |
| Runs | 10 total per session, including up to 3 AI-assisted runs |
| Retained run inputs | 1,500 rows per session cumulatively; approximately 2.5 MB serialized session budget |
| Concurrent workflow jobs | 2, including at most 1 AI job |
| AI starts | At most 3 per rolling hour and 6 per rolling 24 hours per running process |
| API requests | 25 mutation requests and 90 read requests per minute per session; 90 global mutation requests per minute |

A browser reload discards the session token. The server expires idle sessions on subsequent activity, and a service restart clears all session state and in-memory limits. Retain the exported reports locally before leaving the site. These limits are process-local, not durable provider billing caps; do not rely on them to prevent paid usage. Use a separate Gemini project with a suitable quota and billing disabled where possible. The configured model must be available to that project. Keep the API key server-side only. If AI is not configured, deterministic processing remains available. Restarting/redeploying may interrupt a job.

## Render

Use the existing Web Service. Keep the root directory `04-workflow-automation`, build command `pip install -r requirements.txt`, health check `/api/health`, and start command:

```bash
python -m uvicorn backend.public_demo:app --host 0.0.0.0 --port $PORT --workers 1
```

Use a single worker for process-local session isolation. To enable AI-assisted execution, configure these variables in the Render service's Environment settings (not in the repository or Vercel):

```dotenv
PUBLIC_DEMO_AI_ENABLED=true
GEMINI_API_KEY=<your dedicated Gemini API key>
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_MIN_INTERVAL_SECONDS=5
```

The model example matches the local project configuration; substitute an available supported model if necessary. Set `PUBLIC_DEMO_AI_ENABLED=false` to disable AI. No key is needed for deterministic checks. Deploy and verify `/api/health` returns `status: ready`, `mode: public-demo`, `api_version: 2`, and `ai_enabled: true` only if configured (this does not verify provider credentials or quota).

## Vercel

Keep the existing `vercel.json` with the real Render origin, root directory and static build settings. The build command is `node deployment/build.mjs` and the output directory is `dist`. No frontend environment variables or API secrets are needed. The static site forwards `/api/*` to the Render API. Redeploy after the update. The new frontend requires API version 2; deploy the backend first or retry the frontend connection after both builds complete.

## Verification

1. Run `python -m pytest -q` and `node deployment/build.mjs` in the project directory.
2. Verify both the direct Render health endpoint and the Vercel-proxied health endpoint. The responses should match.
3. Open the Vercel site after Render has been idle. Confirm recorded results and static downloads remain available during startup.
4. After the connection indicator becomes ready, import the bundled sample or another permitted test spreadsheet. Preview and map columns, confirm import, then run deterministic checks. Verify the imported records appear and the selected run references its own input.
5. Review a finding, edit a note, approve the report and download the PDF, Excel and Markdown files. Change the note again and verify export is blocked until reapproval.
6. If AI has been configured, select AI-assisted execution, confirm the privacy review and run once. Verify the trace distinguishes model-requested tools from controller checks; if Gemini fails, inspect the reported error and local fallback.
7. Open a separate private browser session and confirm the original recorded results are unchanged and the first visitor's data is not visible.

The static snapshot can be rebuilt from the original approved `evaluation/product_results.json` and bundled workbook with `python -m deployment.build_snapshot`. No new evaluation or Gemini request is needed for that operation.
