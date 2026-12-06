# AI Agent Portfolio

Four standalone AI applications demonstrating document-grounded question answering, customer feedback analysis, evidence-driven research and tool-assisted workflow automation. Each project includes a working web application, technical documentation, recorded evaluation evidence and a two-minute product walkthrough.

## Projects

| Project | Problem and approach | Core capabilities |
| --- | --- | --- |
| [01 — Campus FAQ](01-campus-faq-agent/README.md) | Answer department questions using a bounded knowledge base and retrieval-augmented generation (RAG). | Semantic retrieval, evidence validation, citations and refusal behaviour |
| [02 — Review Intelligence](02-review-summariser/README.md) | Turn hospitality reviews into actionable themes and editable response drafts. | Prompt engineering, structured analysis, evidence-linked insights and human approval |
| [03 — Research Intelligence](03-research-brief-generator/README.md) | Transform public-source evidence into a concise, cited market brief. | Evidence extraction, numerical validation, contextual fact-checking and approved publication |
| [04 — Workflow Intelligence](04-workflow-automation/README.md) | Inspect inventory spreadsheets, flag operational exceptions and draft a status note. | Native function calling, deterministic tools, structured output and error recovery |

## Application previews

| Campus FAQ | Review Intelligence |
| --- | --- |
| [![Campus FAQ](01-campus-faq-agent/docs/images/campus-assistant.png)](01-campus-faq-agent/README.md) | [![Review Intelligence](02-review-summariser/docs/images/overview.png)](02-review-summariser/README.md) |
| **Research Intelligence** | **Workflow Intelligence** |
| [![Research Intelligence](03-research-brief-generator/docs/images/overview.png)](03-research-brief-generator/README.md) | [![Workflow Intelligence](04-workflow-automation/docs/images/overview.png)](04-workflow-automation/README.md) |

## Demonstrations and deliverables

| Project | Two-minute walkthrough | Recorded evidence and outputs |
| --- | --- | --- |
| Campus FAQ | [Watch demonstration](01-campus-faq-agent/README.md#demonstration) | [30 test cases](01-campus-faq-agent/evaluation/test_cases.json) · [Recorded answers](01-campus-faq-agent/evaluation/live_results.csv) |
| Review Intelligence | [Watch demonstration](02-review-summariser/README.md#demonstration) | [Analysis and drafts](02-review-summariser/evaluation/product_results.json) · [Evaluation outcomes](02-review-summariser/evaluation/results.csv) |
| Research Intelligence | [Watch demonstration](03-research-brief-generator/README.md#demonstration) | [One-page market brief (PDF)](03-research-brief-generator/docs/market-brief.pdf) · [Markdown brief](03-research-brief-generator/docs/market-brief.md) |
| Workflow Intelligence | [Watch demonstration](04-workflow-automation/README.md#demonstration) | [Status report (PDF)](04-workflow-automation/docs/operations-report.pdf) · [Exception workbook](04-workflow-automation/docs/operations-report.xlsx) · [Status note](04-workflow-automation/docs/operations-report.md) |

The videos are continuous screen recordings with English captions. They demonstrate actual application workflows and recorded results.

## Evaluation highlights

| Project | Recorded results | Engineering finding |
| --- | --- | --- |
| Campus FAQ | 29/30 automated live RAG passes; 10/10 correct refusals; 20/20 expected-source retrieval hits | Request pacing and resumable evaluation addressed rate-limit failures. |
| Review Intelligence | 100 reviews analysed; 30-case sentiment agreement improved from 80.00% to 93.33%; theme micro F1 on completed cases declined from 92.71% to 88.89% | Prompt changes involve trade-offs; draft validation detects unsupported commitments. |
| Research Intelligence | 25/30 contextual AI, 28/30 deterministic and 30/30 hybrid verification outcomes | Structural and contextual checks address different failure modes. |
| Workflow Intelligence | 17/21 AI-only versus 21/21 deterministic detection; 30/30 local regression cases; seven successful model-requested tools in a separate live run | Explicit business rules handle threshold and date checks reproducibly. |

These measurements describe distinct controlled test sets and are not directly comparable accuracy scores. Campus FAQ uses automated proxy checks; Review Intelligence uses AI-assisted reference annotations rather than independent human ground truth; Research Intelligence uses a component comparison with a shared contextual prompt; Workflow Intelligence uses synthetic data and evaluates live tool execution separately from detection accuracy. Correct and incorrect outcomes are retained in the individual projects.

| Project | Evaluation methodology | Failure analysis |
| --- | --- | --- |
| Campus FAQ | [Evaluation](01-campus-faq-agent/docs/EVALUATION.md) | [Engineering findings](01-campus-faq-agent/docs/FAILURE_ANALYSIS.md) |
| Review Intelligence | [Evaluation](02-review-summariser/docs/EVALUATION.md) | [Engineering findings](02-review-summariser/docs/FAILURE_ANALYSIS.md) |
| Research Intelligence | [Evaluation](03-research-brief-generator/docs/EVALUATION.md) | [Engineering findings](03-research-brief-generator/docs/FAILURE_ANALYSIS.md) |
| Workflow Intelligence | [Evaluation](04-workflow-automation/docs/EVALUATION.md) | [Engineering findings](04-workflow-automation/docs/FAILURE_ANALYSIS.md) |

## Technology stack

- **Application:** Python, FastAPI, HTML, CSS and JavaScript.
- **AI:** Google Gemini, structured generation and native function calling.
- **Retrieval:** Sentence Transformers and FAISS (Campus FAQ).
- **Data and reporting:** SQLite, openpyxl, ReportLab and source-document processing libraries where applicable.
- **Evaluation:** Controlled test datasets, recorded CSV/JSON outcomes and local regression tests.

## Repository structure

```text
ai-agent-portfolio/
├── 01-campus-faq-agent/
├── 02-review-summariser/
├── 03-research-brief-generator/
├── 04-workflow-automation/
├── .gitignore
└── README.md
```

Each project has its own dependencies, configuration, source code, evaluation files, documentation and demonstration. The applications run independently.

## Getting started

Python 3.11 is recommended. Open the README of the project you want to run, create a virtual environment in that project directory and install its dependencies. Copy its `.env.example` to `.env` and configure your own Gemini API key and an available model for live AI execution. Campus FAQ uses `requirements-semantic.txt` for its live semantic retrieval configuration; the other projects use `requirements.txt`.

Each project starts its local FastAPI application with:

```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000>. Run one application at a time or assign different ports. Follow the individual README for sample preparation, workflow execution, evaluation and report approval. Runtime databases are excluded from version control; recorded outputs and demonstrations document the completed runs.

## Responsible AI and scope

The applications combine bounded model access, evidence or schema validation, explicit failure handling and human review. Model-generated content is not automatically published. Use only data you are permitted to process and share; never submit personal or confidential information or commit API credentials. Original-source attribution and data provenance are documented within the relevant projects.

These are local, single-user applications. Public deployment, authentication, tenant isolation, production monitoring and operational security controls are outside the current scope. The recorded evaluations do not guarantee correctness on unseen inputs.
