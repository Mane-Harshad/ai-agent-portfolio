# Public deployment

The public version uses Vercel for static assets and Render for the isolated FastAPI service. The local application (`backend.main:app`) and original historical evaluation remain unchanged.

## Public sample and data handling

The startup collection contains twelve fictional hotel reviews, manually prepared sentiment labels, exact evidence excerpts, illustrative insights and three pending sample drafts. These are not historical reviews, live AI outputs or evaluation measurements. The public build copies only this fictional collection and the required frontend assets; it does not copy historical reviews, evaluation results, runtime databases or credentials. The existing historical dataset's underlying redistribution terms remain unverified; review its provenance and existing public repository materials separately.

Visitors can reset the sample for live processing or import permitted, non-confidential CSV reviews, confirm privacy, analyse in batches, generate insights and drafts, edit and approve responses, and copy/export approved responses. No response is posted automatically. All public changes are temporary and isolated by a random session token; refresh or expiration discards access. Review text and selected excerpts are sent to Gemini after privacy confirmation. Basic redaction cannot guarantee anonymization.

## Render

Create a Python web service from the portfolio repository, root directory `02-review-summariser`, branch `main`. Free instance, preferably Singapore. Build command:

```sh
pip install -r requirements.txt
```

Start command:

```sh
python -m uvicorn backend.public_demo:app --host 0.0.0.0 --port $PORT --workers 1 --no-access-log
```

Health check `/api/health`. Set `PYTHON_VERSION=3.11.11`, `PUBLIC_DEMO_AI_ENABLED=true`, `GEMINI_API_KEY` (secret), `GEMINI_MODEL` (a model available to your project, e.g. the one used by the other deployed apps), and `GEMINI_MIN_INTERVAL_SECONDS=5`. Never expose the key through Vercel or GitHub. Without the key or explicit enablement, AI operations are unavailable, but sample browsing and non-AI review operations remain possible.

Expected health response: `{"status":"ready","mode":"public-demo","ai_enabled":true,"api_version":1}`. This indicates configuration, not verified provider authentication or quota.

## Vercel

Replace `replace-with-render-host.invalid` in `vercel.json` with the actual Render hostname and commit it. Import the same repository using root directory `02-review-summariser`, framework Other, build command `node deployment/build.mjs`, output directory `dist`. No frontend environment secrets. The build copies only the listed public assets and injects the public adapter without modifying original frontend files. `/api/*` rewrites to Render. Initial results load without the backend, and a bounded series of connection attempts wakes the service. The frontend does not maintain artificial keep-alive traffic after connection.

## Limits and limitations

CSV uploads up to 500 KB, 100 unique reviews, 1,500 characters per review; one property and rating scale. Up to 12 active sessions, expiry after 20 idle minutes, up to 100 write attempts and 24 AI jobs per session. AI jobs use batches of at most ten reviews and one concurrent global job, with 12 jobs per hour and 24 jobs per rolling day across visitors. Provider retries may produce additional upstream calls. Limits and state are process-local, reset on restart, and are not billing guarantees. Use a dedicated quota-limited provider project. In-memory sessions are suitable only for small demos, not production-grade authentication, durable storage or abuse protection.

After deployment, verify the health endpoint through both hosts, load the Vercel site when Render is asleep, browse the sample, reset or upload a small permitted CSV, confirm privacy, analyse, generate insights and drafts, edit, approve and export a CSV. Confirm another incognito window starts with the independent fictional sample. Local automated tests use simulated Gemini responses; they do not establish cloud runtime memory or live provider behavior.
