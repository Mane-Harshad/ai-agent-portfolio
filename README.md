# AI Agent Portfolio

Four standalone AI applications demonstrating document-grounded question answering, customer feedback analysis, evidence-driven research and tool-assisted workflow automation.

Each project includes a live web application, technical documentation, structured evaluation evidence, failure analysis and a two-minute product demonstration.

**[Explore the AI Agent Portfolio Website](https://mane-harshad.github.io/ai-agent-portfolio/)** — GitHub Pages deployment pending.

## Projects

| Project | Problem and approach | Core capabilities | Live application |
| --- | --- | --- | --- |
| [01 — Campus FAQ](01-campus-faq-agent/README.md) | Answer department questions using a bounded knowledge base and retrieval-augmented generation (RAG). | Semantic retrieval, evidence validation, citations and refusal behaviour | [Launch](https://campus-faq-ten.vercel.app/) |
| [02 — Review Intelligence](02-review-summariser/README.md) | Turn hospitality reviews into actionable themes and editable response drafts. | Prompt engineering, structured analysis, evidence-linked insights and human approval | [Launch](https://review-intelligence-gules.vercel.app/) |
| [03 — Research Intelligence](03-research-brief-generator/README.md) | Transform public-source evidence into a concise, cited market brief. | Evidence extraction, numerical validation, contextual fact-checking and approved publication | [Launch](https://research-intelligence-roan.vercel.app/) |
| [04 — Workflow Intelligence](04-workflow-automation/README.md) | Inspect inventory spreadsheets, flag operational exceptions and draft a status note. | Native function calling, deterministic tools, structured output and error recovery | [Launch](https://workflow-intelligence-nine.vercel.app/) |

## Application previews

Click a screenshot to open the live application.

| Campus FAQ | Review Intelligence |
| --- | --- |
| [![Campus FAQ](01-campus-faq-agent/docs/images/campus-assistant.png)](https://campus-faq-ten.vercel.app/) | [![Review Intelligence](02-review-summariser/docs/images/overview.png)](https://review-intelligence-gules.vercel.app/) |
| **Research Intelligence** | **Workflow Intelligence** |
| [![Research Intelligence](03-research-brief-generator/docs/images/overview.png)](https://research-intelligence-roan.vercel.app/) | [![Workflow Intelligence](04-workflow-automation/docs/images/overview.png)](https://workflow-intelligence-nine.vercel.app/) |

The Review Intelligence screenshot shows the original historical review analysis. The public application initially presents a clearly labelled fictional sample and supports analysis of permitted user-supplied reviews.

## Demonstrations and deliverables

| Project | Two-minute walkthrough | Recorded evidence and outputs |
| --- | --- | --- |
| Campus FAQ | [Watch demonstration](01-campus-faq-agent/README.md#demonstration) | [30 test cases](01-campus-faq-agent/evaluation/test_cases.json) · [Recorded answers](01-campus-faq-agent/evaluation/live_results.csv) |
| Review Intelligence | [Watch demonstration](02-review-summariser/README.md#demonstration) | [Analysis and drafts](02-review-summariser/evaluation/product_results.json) · [Evaluation outcomes](02-review-summariser/evaluation/results.csv) |
| Research Intelligence | [Watch demonstration](03-research-brief-generator/README.md#demonstration) | [One-page market brief (PDF)](03-research-brief-generator/docs/market-brief.pdf) · [Markdown brief](03-research-brief-generator/docs/market-brief.md) |
| Workflow Intelligence | [Watch demonstration](04-workflow-automation/README.md#demonstration) | [Status report (PDF)](04-workflow-automation/docs/operations-report.pdf) · [Exception workbook](04-workflow-automation/docs/operations-report.xlsx) · [Status note](04-workflow-automation/docs/operations-report.md) |

Each two-minute demonstration showcases actual application workflows and recorded results.

## Evaluation highlights

| Project | Recorded results | Engineering finding |
| --- | --- | --- |
| Campus FAQ | 29/30 automated live RAG passes; 10/10 correct refusals; 20/20 expected-source retrieval hits | Request pacing and resumable evaluation addressed rate-limit failures. |
| Review Intelligence | 100 reviews analysed; 30-case sentiment agreement improved from 80.00% to 93.33%; theme micro F1 on completed cases declined from 92.71% to 88.89% | Prompt changes involve trade-offs; draft validation detects unsupported commitments. |
| Research Intelligence | 25/30 contextual AI, 28/30 deterministic and 30/30 hybrid verification outcomes | Structural and contextual checks address different failure modes. |
| Workflow Intelligence | 17/21 AI-only versus 21/21 deterministic detection; 30/30 local regression cases; seven successful model-requested tools in a separate live run | Explicit business rules handle threshold and date checks reproducibly. |

These measurements describe distinct controlled test sets and are not directly comparable accuracy scores. Campus FAQ uses automated proxy checks; Review Intelligence uses AI-assisted reference annotations rather than independent human ground truth; Research Intelligence uses a component comparison with a shared contextual prompt; Workflow Intelligence uses synthetic data and evaluates live tool execution separately from detection accuracy.

Correct and incorrect outcomes are retained in the individual projects.

The recorded results correspond to the original evaluated application configurations. Public deployment adaptations, including Campus FAQ's quantized ONNX retriever, have separate deployment tests and safeguards; the original evaluation scores should not be interpreted as measurements of the hosted services.

| Project | Evaluation methodology | Failure analysis |
| --- | --- | --- |
| Campus FAQ | [Evaluation](01-campus-faq-agent/docs/EVALUATION.md) | [Engineering findings](01-campus-faq-agent/docs/FAILURE_ANALYSIS.md) |
| Review Intelligence | [Evaluation](02-review-summariser/docs/EVALUATION.md) | [Engineering findings](02-review-summariser/docs/FAILURE_ANALYSIS.md) |
| Research Intelligence | [Evaluation](03-research-brief-generator/docs/EVALUATION.md) | [Engineering findings](03-research-brief-generator/docs/FAILURE_ANALYSIS.md) |
| Workflow Intelligence | [Evaluation](04-workflow-automation/docs/EVALUATION.md) | [Engineering findings](04-workflow-automation/docs/FAILURE_ANALYSIS.md) |

## Technology stack

| Category | Technologies |
| --- | --- |
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, FastAPI |
| AI | Google Gemini, structured generation, native function calling |
| Retrieval | MiniLM, Sentence Transformers and FAISS (local); ONNX Runtime and NumPy (public Campus FAQ) |
| Data and reporting | SQLite, openpyxl, ReportLab and source-document processing libraries where applicable |
| Deployment | Vercel, Render; GitHub Pages planned for the portfolio website |
| Evaluation | Controlled test datasets, recorded CSV/JSON outcomes and local regression tests |

## Deployment architecture

```mermaid
flowchart TD
    P[AI Agent Portfolio Website<br/>GitHub Pages - planned]
    P --> C[Campus FAQ<br/>Vercel]
    P --> R[Review Intelligence<br/>Vercel]
    P --> S[Research Intelligence<br/>Vercel]
    P --> W[Workflow Intelligence<br/>Vercel]
    C --> CA[Campus FAQ API<br/>FastAPI - Render]
    R --> RA[Review API<br/>FastAPI - Render]
    S --> SA[Research API<br/>FastAPI - Render]
    W --> WA[Workflow API<br/>FastAPI - Render]
    CA --> G[Google Gemini]
    RA --> G
    SA --> G
    WA --> G
```

Each application has an independently hosted static frontend on Vercel and a FastAPI backend on Render. Static resources, sample data or recorded results (as applicable) are accessible while the backend starts. Live operations use server-side AI credentials, bounded execution and isolated temporary visitor workspaces where applicable. The static portfolio website is intended to link all four applications through GitHub Pages, with GitHub Actions handling its planned deployment.

Project-specific hosting configuration, limits and deployment tests are documented separately: [Campus FAQ](01-campus-faq-agent/docs/DEPLOYMENT.md) · [Review Intelligence](02-review-summariser/docs/DEPLOYMENT.md) · [Research Intelligence](03-research-brief-generator/docs/DEPLOYMENT.md) · [Workflow Intelligence](04-workflow-automation/docs/DEPLOYMENT.md).

## Repository structure

```text
ai-agent-portfolio/
├── 01-campus-faq-agent/
├── 02-review-summariser/
├── 03-research-brief-generator/
├── 04-workflow-automation/
├── .gitignore
├── index.html
└── README.md
```

Each project has its own dependencies, configuration, source code, evaluation files, documentation and demonstration. The applications run independently. The root `index.html` is the portfolio landing page, prepared for GitHub Pages.

## Local development

Python 3.11 is recommended. Open the README of the project you want to run, create a virtual environment in that project directory and install its dependencies. Copy its `.env.example` to `.env` and configure your own Gemini API key and an available model for live AI execution. Campus FAQ uses `requirements-semantic.txt` for its live semantic retrieval configuration; the other projects use `requirements.txt`.

Each project starts its local FastAPI application with:

```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000>. Run one application at a time or assign different ports. Follow the individual README for sample preparation, workflow execution, evaluation and report approval. Runtime databases are excluded from version control; recorded outputs and demonstrations document the completed runs.

## Responsible AI and scope

The applications combine bounded model access, evidence or schema validation, explicit failure handling and human review. Model-generated content is not automatically published. Original-source attribution and data provenance are documented within the relevant projects.

Public deployments incorporate server-side API credentials, controlled usage limits, input validation and isolated temporary workspaces where applicable. Use only data you are permitted to process and share; never submit personal or confidential information or commit API credentials. Public workspaces are temporary, and service restarts may discard visitor data.

The applications are intended for demonstration, exploration and technical evaluation. They are not production-grade enterprise services; public session isolation and usage controls are not substitutes for production authentication, authorisation, monitoring or operational security. Public availability and AI execution depend on hosting and provider limits, and recorded evaluations do not guarantee correctness on unseen inputs.

## Author

**Harshad Mane**  
B.Tech Information Technology

[GitHub](https://github.com/Mane-Harshad)
