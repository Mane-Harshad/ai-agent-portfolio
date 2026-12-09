# Workflow Intelligence

Workflow Intelligence is an operations automation application that reads inventory and procurement spreadsheets, flags exceptions and drafts an operational status note. A bounded Gemini function-calling agent invokes registered Python tools; deterministic business rules provide reproducible findings and metrics. Reports require human approval before export.

**[Launch the live application](https://workflow-intelligence-nine.vercel.app/)** — Import spreadsheets, execute workflows, investigate exceptions and generate operational reports.

[![Workflow Intelligence overview](docs/images/overview.png)](https://workflow-intelligence-nine.vercel.app/)

Additional application screenshots are available in [`docs/images/`](docs/images/).

## Features

- Excel and CSV import with worksheet selection, column mapping, preview and validation.
- Configurable inventory, procurement and data-quality checks with an explicit reporting date.
- Native Gemini function calling, bounded execution, validated tool dispatch and controller-enforced completion of mandatory checks.
- Independent deterministic execution without an AI provider; clearly labelled local fallback when AI processing is unavailable.
- Searchable, severity-prioritised findings with links to the original saved spreadsheet rows, recommendations and review dispositions.
- Historical workflow snapshots and execution traces, with persistent run history and retry of interrupted work in the local application.
- Status note editing, revision-aware approval and operational dashboards with approved PDF, Excel and Markdown reports.
- Immediate access to recorded results and isolated temporary public workspaces for interactive spreadsheet processing.

## Architecture

```mermaid
flowchart TD
    A[Excel or CSV spreadsheet] --> B[Column mapping and input validation]
    B --> C[Validated input snapshot and configured rules]
    C --> D[Bounded Gemini function calling]
    C --> E[Independent deterministic execution]
    D --> F[Allowlisted tool dispatcher and argument validation]
    F --> G[Controller-enforced mandatory checks]
    E --> G
    D -->|AI failure or incomplete checks| G
    G --> H[Deterministic inventory, procurement and data-quality rules]
    H --> I[Findings and reproducible metrics]
    I --> J[Structured AI status note or labelled local note]
    J --> K[Human review]
    K -->|Edit note or dispositions| L[Invalidate approval and increment revision]
    L --> K
    K -->|Approve current revision| M[PDF, Excel and Markdown exports]
```

Gemini requests registered tools and drafts a structured qualitative note; Python rules calculate exceptions and metrics. The controller completes missing mandatory checks, and the execution trace distinguishes model-requested calls from controller checks. Incomplete results cannot be approved. Edits to a note or finding disposition invalidate previous approval.

## Technology stack

| Component | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, FastAPI |
| Generative AI | Google Gemini API |
| Agent orchestration | Native function calling |
| Schema validation | Pydantic |
| Business rules | Deterministic Python tools |
| Local storage | SQLite |
| Public storage | Isolated in-memory sessions |
| Spreadsheet processing | openpyxl, CSV |
| Report generation | ReportLab, openpyxl, Markdown |
| Deployment | Vercel, Render |
| Testing | pytest, structured evaluation datasets |

See [architecture](docs/ARCHITECTURE.md) for the original application and [deployment documentation](docs/DEPLOYMENT.md) for the hosted configuration.

## Demonstration

https://github.com/user-attachments/assets/55f9a332-7999-4276-b790-67e1f661fd10

[Download the demonstration (MP4)](https://github.com/Mane-Harshad/ai-agent-portfolio/raw/main/04-workflow-automation/demo/workflow-intelligence-demo.mp4) — a two-minute product demonstration with English captions and synthesized English narration. The recording shows saved live tool results. Review changes and export gating occur only in an isolated database copy.

## Public deployment

```mermaid
flowchart LR
    U[Visitor] --> V[Vercel static frontend]
    V --> S[Recorded workflow and approved reports]
    V -->|API proxy| R[Render FastAPI backend]
    R --> W[Temporary workflow sessions]
    R --> G[Google Gemini function calling and note generation]
    R --> P[Deterministic Python tools]
```

The hosted application serves its static frontend independently of the public API. Visitors can inspect the original synthetic workflow, recorded execution trace and approved reports while the backend initializes. Interactive processing requires a ready backend; AI-assisted execution also requires an available provider quota.

- **Interactive spreadsheet processing:** import permitted Excel or UTF-8 CSV files, preview worksheets, map columns, configure rules and inspect results.
- **Two execution modes:** independent deterministic checks and bounded Gemini-assisted tool execution. Missing mandatory checks are completed by the controller, and a local note is clearly labelled if used instead of AI generation.
- **Temporary workspaces:** each visitor's inputs, runs and review state are isolated from the original read-only recorded workflow. The public backend does not access the local SQLite database. Refreshing the page, session expiry or service restart can discard access to temporary work.
- **Controlled public access:** server-side credentials, bounded uploads, input validation, asynchronous jobs and shared resource limits. Process-local limits reset on restart and are not guaranteed billing controls.
- **Human-controlled exports:** review findings, edit the status note and explicitly approve the current revision before exporting newly generated reports. Later edits require renewed approval.

| Capability | Local application | Public application |
|---|---|---|
| Excel and CSV imports, column mapping and custom rules | Available | Available with limits |
| Native AI tool execution | Available | Available with limits and provider access |
| Independent deterministic execution | Available | Available |
| Exception review and status note editing | Available | Available |
| Approval and PDF, Excel or Markdown export | Available | Available |
| Workflow history | Persistent SQLite | Temporary sessions |

Live processing may take time to become available after inactivity. See [deployment documentation](docs/DEPLOYMENT.md) for configuration, usage limits and verification instructions.

## Local development

Requires Python 3.10+ (3.11 recommended). From the project directory in PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Configure your working Gemini API key and model in `.env`; never commit credentials. Local deterministic execution does not require a key.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. The sample collection loads automatically. Inspect the data, configure Automation, run the workflow, review exceptions and approve the status note in Reports. Export from the interface. A fresh installation does not contain the original runtime database or its approvals.

With the server stopped, a terminal workflow can also be run after reviewing the permitted non-confidential input:

```powershell
.\.venv\Scripts\python.exe -m backend.process --confirm-public-material
```

Use `--local` instead for deterministic execution. The reporting date defaults to 7 December 2026 for the synthetic example; specify `--reporting-date` for other datasets. The command does not approve a report. After approving a run in the interface, stop the server and export with `python -m backend.process --export-state --run-id YOUR_RUN_ID`.

## Sample workflow

The [synthetic inventory workbook](data/inventory_operations.xlsx) contains 100 fictional records. With the reporting date set to 7 December 2026 and the default rules, the recorded full review produced:

| Metric | Result |
|---|---:|
| Records inspected | 100 |
| Valid / invalid records | 94 / 6 |
| Affected records | 45 |
| Exceptions | 46 |
| Critical exceptions | 6 |
| Inventory / procurement / data-quality findings | 20 / 16 / 10 |

The workflow's saved [execution record](evaluation/product_results.json) and [live tool evaluation](evaluation/live_tool_run.json) document the model-requested tool calls. Multiple exceptions can belong to the same record.

## Example deliverables

[Operational status report (PDF)](docs/operations-report.pdf) · [Detailed exception workbook (Excel)](docs/operations-report.xlsx) · [Status note (Markdown)](docs/operations-report.md)

## Evaluation

| Detection metric (21 cases) | AI-only baseline | Deterministic tools |
|---|---:|---:|
| Exact case accuracy | 17/21 (80.95%) | 21/21 (100%) |
| Precision | 83.33% | 100% |
| Recall | 93.75% | 100% |
| F1 | 88.24% | 100% |

The full local regression dataset passed 30/30 cases, including nine tool validation, simulated failure/recovery and note validation cases. A separate live full-workbook run recorded seven successful model-requested tools, with no controller-enforced fallback calls or incomplete checks. The automated application test suite passed 53/53 tests.

The AI-only baseline missed boundary conditions, a configured overstock threshold and a stale record. Deterministic checks address these specific failure modes. These controlled synthetic results do not establish general accuracy, and the live tool run is not a 21-case live agent accuracy measurement. See [evaluation methodology and results](docs/EVALUATION.md) and [failure analysis](docs/FAILURE_ANALYSIS.md).

The recorded evaluation results correspond to the original evaluated application configuration. The public deployment has separate regression tests for its deployment-specific safeguards and functionality; the historical results are not a separately measured cloud evaluation.

## Reproduce the evaluation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m evaluation.evaluate
.\.venv\Scripts\python.exe -m developer.view_evaluation
```

Archive existing evaluation files before a new live experiment (`python -m evaluation.evaluate --live --request-interval 5 --reset`). Live results can vary. The local evaluator and viewer require no API calls.

## Data and responsible use

See the [data dictionary and provenance](data/README.md) and [blank import template](data/inventory_template.xlsx). No real business records are required for the demonstration. Only permitted non-confidential inputs should be used. AI mode sends bounded structured findings and aggregates to an external provider; raw free-text cells are not sent by the workflow. Invalid rows remain inspectable but are excluded from business calculations.

Review dispositions do not modify the original workbook, and no orders, messages or publications are automatically issued. Structural note checks do not guarantee semantic correctness. Human review is required before report export. The controller completes mandatory checks independently of the model where needed, and recovery notes are labelled as local rather than AI-generated.

The local application is intended for single-user operation. Public deployments use temporary token-scoped sessions, server-side credentials and bounded usage; they are intended for demonstration and technical exploration, not production-grade multi-tenant operation. Public availability and AI execution depend on hosting and provider limits. Enterprise authentication, ERP integration and automated operational transactions remain outside the scope.

## Repository structure

```text
04-workflow-automation/
├── backend/             API, tools, persistence and exports
├── frontend/            Web application
├── data/                Synthetic workbook, template and generator
├── deployment/          Public snapshot and frontend build
├── developer/           Evaluation utilities
├── evaluation/          Test cases and recorded results
├── docs/                Technical documentation and approved reports
├── demo/                Product demonstration
├── tests/               Automated regression tests
├── .env.example
├── requirements.txt
├── vercel.json
└── README.md
```
