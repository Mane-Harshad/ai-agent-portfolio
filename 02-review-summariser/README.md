# Review Intelligence

Review Intelligence is a customer-feedback analytics and response-management application for hospitality teams. It transforms unstructured guest reviews into evidence-linked themes, sentiment summaries and response drafts that require human approval before export.

## Features

- Import CSV review collections with input validation, deduplication and a privacy confirmation step.
- Analyse sentiment and multiple themes per review, with traceable supporting excerpts.
- Explore aggregate ratings, sentiment distributions, recurring strengths and improvement opportunities.
- Search and filter reviews, inspect evidence and edit or regenerate individual responses.
- Approve or reject drafts, retain revision history and export only approved responses that pass validation.
- Resume interrupted batch processing without discarding completed work.

## Architecture

```mermaid
flowchart TD
    A[Review CSV] --> B[Validation and privacy review]
    B --> C[Structured AI analysis]
    C --> D[Label and evidence validation]
    D --> E[SQLite]
    E --> F[Deterministic analytics]
    F --> G[Evidence-linked insights]
    E --> H[Response generation]
    H --> I[Draft validation]
    I --> J[Human review]
    J -->|Approved and valid| K[CSV export]
    J -->|Edit or regenerate| I
```

**Stack:** Python, FastAPI, Google Gemini, SQLite, HTML, CSS and JavaScript. See [architecture](docs/ARCHITECTURE.md).

## Getting started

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

## Demonstration

https://github.com/user-attachments/assets/2036fbff-a7ba-42c2-b893-c50c2c927a77

[Download the demonstration (MP4)](https://github.com/Mane-Harshad/ai-agent-portfolio/raw/main/02-review-summariser/demo/review-intelligence-demo.mp4) — a two-minute walkthrough with English captions and synthesized English narration showcasing review analytics, evidence-linked insights, response generation and human-in-the-loop approval.

The demonstration uses recorded live analysis results and a fresh AI-generated response. Editing, approval and export are demonstrated in an isolated database copy; automated demonstration actions do not constitute actual human approval.

## Screenshots

### Overview

![Overview](docs/images/overview.png)

### Review Analysis

![Review Analysis](docs/images/review-detail.png)

### Insights

![Insights](docs/images/insights.png)

### Response Centre

![Response Centre](docs/images/response-centre.png)

### Evaluation

![Evaluation](docs/images/evaluation-report.png)

## Responsible use

Use only reviews you have permission to process and redistribute. Automated redaction is limited; review text and excerpts are sent to an external AI provider. The historical sample does not represent current hotel performance. The application is an independent, single-user local prototype, not a secured multi-tenant service or an official hotel response channel. Nothing is automatically posted externally. A human must review and approve each response before external use.
