# Workflow Intelligence

Workflow Intelligence is an operations automation application that reads inventory and procurement spreadsheets, flags exceptions and drafts an operational status note. A bounded Gemini function-calling agent invokes registered Python tools; deterministic business rules provide reproducible findings and metrics. Reports require human approval before export.

## Features

- Excel and CSV import with worksheet selection, column mapping, preview and validation.
- Configurable inventory, procurement and data-quality checks with an explicit reporting date.
- Native AI tool requests, validated dispatch, persistent execution history and recovery of incomplete runs.
- Searchable, severity-prioritised findings with links to the original saved spreadsheet rows.
- Historical workflow snapshots, review dispositions and revision-aware approval.
- Operational dashboards and approved PDF, Excel and Markdown reports.
- Clearly labelled local fallback when AI reporting is unavailable.

## Architecture

```mermaid
flowchart TD
    A[Excel or CSV] --> B[Validated snapshot and rules]
    B --> C[Gemini function calling]
    C --> D[Controlled tool dispatcher]
    B --> D
    D --> E[Deterministic findings and metrics]
    E --> F[Structured status note]
    F --> G[Human review and approval]
    G --> H[PDF Excel Markdown]
```

**Stack:** Python, FastAPI, Gemini, Pydantic, SQLite, openpyxl, ReportLab, HTML, CSS and JavaScript. See [architecture](docs/ARCHITECTURE.md).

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

### Example deliverables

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

## Run locally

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

## Reproduce the evaluation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m evaluation.evaluate
.\.venv\Scripts\python.exe -m developer.view_evaluation
```

Archive existing evaluation files before a new live experiment (`python -m evaluation.evaluate --live --request-interval 5 --reset`). Live results can vary. The local evaluator and viewer require no API calls.

## Data and responsible use

See the [data dictionary and provenance](data/README.md) and [blank import template](data/inventory_template.xlsx). No real business records are required for the demonstration. Only permitted non-confidential inputs should be used. AI mode sends bounded structured findings and aggregates to an external provider; raw free-text cells are not sent by the workflow. Invalid rows remain inspectable but are excluded from business calculations. Review dispositions do not modify the original workbook, and no orders, messages or publications are automatically issued. Structural note checks do not guarantee semantic correctness. Human review is required before report export.

The application is intended for local single-user operation. Public hosting, authentication, multi-user isolation and ERP integration are outside its current scope.

## Repository layout

| Directory | Purpose |
|---|---|
| `backend/` | API, tools, persistence and exports |
| `frontend/` | Web application |
| `data/` | Synthetic workbook, template and generator |
| `evaluation/` | Test cases and recorded outcomes |
| `developer/` | Evaluation viewer |
| `tests/` | Automated regression tests |
| `docs/` | Technical documentation and example reports |

## Demonstration

https://github.com/user-attachments/assets/55f9a332-7999-4276-b790-67e1f661fd10

[Download the demonstration (MP4)](https://github.com/Mane-Harshad/ai-agent-portfolio/raw/main/04-workflow-automation/demo/workflow-intelligence-demo.mp4). Two-minute walkthrough with English captions and synthesized English narration. The recording shows saved live tool results. Review changes and export gating occur only in an isolated database copy.

![Overview](docs/images/overview.png)

[Data workspace](docs/images/data-workspace.png) · [Execution history](docs/images/execution-history.png) · [Exception centre](docs/images/exception-centre.png) · [Report preview](docs/images/report-preview.png) · [Evaluation](docs/images/evaluation-report.png)
