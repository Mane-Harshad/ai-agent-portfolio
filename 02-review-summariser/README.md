# Review Intelligence

Review Intelligence is a customer-feedback analytics and response-management application for hospitality teams. It transforms unstructured guest reviews into evidence-linked themes, sentiment summaries and response drafts that require human approval before export.


**[Launch the live application](https://review-intelligence-gules.vercel.app/)** — Analyse reviews, explore evidence-linked insights and manage response drafts.

[![Review Intelligence overview](docs/images/overview.png)](https://review-intelligence-gules.vercel.app/)

The preview shows the original historical analysis; the hosted application initially presents a fictional sample. Additional application screenshots are available in [`docs/images/`](docs/images/).

## Features

- Import CSV review collections with input validation, deduplication and a privacy confirmation step.
- Analyse sentiment and multiple themes per review, with traceable supporting excerpts.
- Explore aggregate ratings, sentiment distributions, recurring strengths and improvement opportunities.
- Search and filter reviews, inspect evidence and edit or regenerate individual responses.
- Approve or reject drafts, retain revision history and export only approved responses that pass validation.
- Resume interrupted batch processing without discarding completed work in the local database or active public workspace.
- Browse the public sample independently of the API, or analyse permitted review data in an isolated temporary workspace.

## Architecture

```mermaid
flowchart TD
    A[Review CSV] --> B[Validation and privacy review]
    B --> C[Structured Gemini analysis]
    C --> D[Label and evidence validation]
    D --> L[Local SQLite database]
    D --> P[Public in-memory session]
    L --> F[Deterministic analytics]
    P --> F
    F --> G[Evidence-linked insights]
    L --> H[Response generation]
    P --> H
    H --> I[Draft validation]
    I --> J[Human review]
    J -->|Approved and valid| K[CSV export]
    J -->|Edit or regenerate| I
    J -->|Rejected| N[Not exported]
```

## Technology stack

| Component | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, FastAPI |
| Generative AI | Google Gemini API |
| AI processing | Structured generation and evidence validation |
| Analytics | Deterministic Python processing |
| Local storage | SQLite |
| Public storage | Isolated in-memory sessions |
| Data exchange | CSV |
| Deployment | Vercel, Render |
| Testing | Python unittest, structured evaluation datasets |

See [architecture](docs/ARCHITECTURE.md) for the original application and [deployment documentation](docs/DEPLOYMENT.md) for the hosted configuration.

## Demonstration

https://github.com/user-attachments/assets/2036fbff-a7ba-42c2-b893-c50c2c927a77

[Download the demonstration (MP4)](https://github.com/Mane-Harshad/ai-agent-portfolio/raw/main/02-review-summariser/demo/review-intelligence-demo.mp4) — a two-minute product demonstration with English captions and synthesized English narration showcasing review analytics, evidence-linked insights, response generation and human-in-the-loop approval.

The demonstration uses recorded live analysis results and a fresh AI-generated response. Editing, approval and export are demonstrated in an isolated database copy; automated demonstration actions do not constitute actual human approval.

## Public deployment

```mermaid
flowchart LR
    U[Visitor] --> V[Vercel static frontend]
    V --> S[Fictional sample and illustrative results]
    V -->|API proxy| R[Render FastAPI backend]
    R --> W[Temporary visitor sessions]
    R --> G[Google Gemini analysis and generation]
```

The hosted application serves a static frontend independently of the public API. Visitors can explore the fictional sample while the backend initializes; live processing requires a ready backend and available provider quota.

- **Immediate sample access:** illustrative sentiment, themes, insights and draft responses are available without a live AI request.
- **Interactive review processing:** reset the sample or import permitted CSV reviews, confirm privacy, analyse in batches, generate insights and manage responses.
- **Controlled public access:** server-side credentials, input validation, asynchronous AI jobs, session isolation and bounded shared usage. Process-local limits reset on restart and are not guaranteed billing controls.
- **Human-controlled responses:** edit, regenerate, review and approve responses before export. Nothing is automatically posted externally.

Public workspaces are temporary: refreshing the page, session expiry or a service restart can discard access to visitor-created work. Live processing may take time to become available after inactivity. See [deployment documentation](docs/DEPLOYMENT.md) for configuration, usage limits and verification instructions.

## Local development

Python 3.11 is recommended. From the project directory in PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `GEMINI_API_KEY` and an available `GEMINI_MODEL` in `.env`. Obtain a key from [Google AI Studio](https://aistudio.google.com/apikey). Keep credentials private.

The historical review sample is derived from [515K Hotel Reviews Data in Europe](https://www.kaggle.com/datasets/jiashenliu/515k-hotel-reviews-data-in-europe). If the sample is not bundled, prepare it using:

```powershell
.\.venv\Scripts\python.exe -m data.prepare_reviews
```

The utility also accepts `--csv "C:\path\to\Hotel_Reviews.csv"` (or the original ZIP). See [data provenance](data/README.md).

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000>. The sample loads into an empty database; alternatively, import a compatible CSV using the in-app template. Inspect reviews for personal or confidential information, confirm the privacy review, and analyse the collection. Generate insights and drafts from their respective pages. Edit and approve responses individually before export.

For batch processing after privacy confirmation, stop the server and run `python -m backend.process --drafts` in the activated environment. `python -m backend.process --export-only` exports saved state without calling the model. Avoid simultaneous server and CLI writers.

## Dataset and provenance

The original application was evaluated using a curated sample of 100 historical hotel reviews derived from [515K Hotel Reviews Data in Europe](https://www.kaggle.com/datasets/jiashenliu/515k-hotel-reviews-data-in-europe). See [data provenance](data/README.md) for the original selection and preparation process.

| Attribute | Historical evaluation | Public sample |
|---|---|---|
| Reviews | 100 | 12 |
| Data type | Historical hotel reviews | Fictional hotel reviews |
| Analysis | Recorded AI results | Manually prepared examples |
| Response drafts | Recorded AI-generated drafts | Illustrative drafts |
| Purpose | Technical evaluation | Interactive product exploration |
| Included in deployed frontend | No | Yes |

The fictional sample is not historical evidence or a live AI output, and is not used to calculate the reported evaluation metrics. Visitors can reset it or import permitted review data to perform live analysis. The underlying redistribution terms for the historical dataset remain unverified; existing historical materials in the repository require a separate permissions review.

## Evaluation

The historical sample contains 100 unique reviews. All were analysed and received drafts; all 338 stored evidence excerpts occur in the corresponding review text. The 30-review prompt comparison uses separate AI-assisted annotations, not independently verified human ground truth.

| Metric | Basic prompt | Engineered prompt |
| --- | ---: | ---: |
| Completed cases | 27/30 | 30/30 |
| Sentiment agreement (all cases) | 80.00% | 93.33% |
| Theme micro F1 (completed cases) | 92.71% | 88.89% |

The engineered prompt improved completion and sentiment agreement, but theme F1 declined. A subsequent draft safeguard audit detected 18 older responses with unsupported operational commitments. After repair, all 100 drafts passed the updated automated guard, with three prior approvals invalidated and seven retained. Guard checks are not proof of semantic correctness or human approval.

- [Evaluation methodology and evidence](docs/EVALUATION.md)
- [Failure analysis and limitations](docs/FAILURE_ANALYSIS.md)

Run local tests with `python -m unittest discover -s tests -v`. View saved evaluation results using `python -m developer.view_evaluation`. To repeat the model evaluation on a separate working copy, use `python -m evaluation.evaluate --request-interval 5`; preserve the original recorded evidence.

These measurements describe the original historical evaluation, not the fictional public sample or an independently repeated cloud evaluation. Public deployment regression tests use simulated provider responses.

## Responsible use and limitations

- Use only non-confidential reviews you have permission to process and redistribute. Automated redaction is limited and does not guarantee anonymization. Review text and selected excerpts are sent to an external AI provider after privacy confirmation; provider data-handling terms apply.
- Historical reviews do not establish current hotel performance. The application is independent, not an official hotel response channel.
- Human review is required before external use. Passing an automated guard is not proof of factual or contextual correctness or human approval. Nothing is automatically posted externally.
- Public deployment uses server-side credentials, input validation, temporary isolated sessions and bounded shared usage. Hosting availability and provider limits can affect live processing.
- The local application uses SQLite for persistent state; the public deployment is intended for demonstration and technical evaluation, not production-grade authentication, durable storage or multi-tenant security.

## Repository structure

```text
backend/        API, AI processing and analytics
frontend/       Web application
data/           Dataset preparation and provenance
deployment/     Public sample and frontend build
developer/      Developer utilities
evaluation/     Evaluation datasets and recorded results
docs/           Architecture, deployment, evaluation and screenshots
demo/           Product demonstration
tests/          Automated tests
.env.example    Local configuration template
requirements.txt
vercel.json     Static hosting and API proxy configuration
README.md       Project overview
```
