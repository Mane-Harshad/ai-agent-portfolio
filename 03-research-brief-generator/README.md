# Research Intelligence

Evidence-driven market research with structured facts, contextual claim verification and human-approved one-page briefs. The application helps analysts turn cited public sources into concise research outputs without treating model-generated figures as authoritative.

**[Launch the live application](https://research-intelligence-roan.vercel.app/)** — Explore research projects, extract evidence, verify claims and generate cited market briefs.

[![Research Intelligence overview](docs/images/overview.png)](https://research-intelligence-roan.vercel.app/)

Additional application screenshots are available in [`docs/images/`](docs/images/).

## Features

- Multiple research projects with defined topic, geography, period and objective; persistent storage in the local configuration.
- Reusable source library with original publication links, dated snapshots, pasted source material and PDF/text imports. Automatic URL retrieval is available locally.
- Structured evidence extraction and source-linked numerical and qualitative claims, with explicit forecast qualifiers.
- Deterministic calculations, citation checks and a separate AI contextual verification pass.
- Claim-level revision, verification invalidation, human approval and one-page PDF or Markdown export with clickable citations.
- Responsive research workspace and separate evaluation report.
- Immediate access to recorded research and approved reports, with isolated temporary public workspaces for interactive research.

## Architecture

```mermaid
flowchart TD
    A[Research scope] --> B[Source collection]
    B --> C[Structured evidence extraction]
    C --> D[Evidence and excerpt validation]
    D --> E[AI brief synthesis]
    E --> F
    subgraph V[Hybrid verification]
        F[Deterministic claim checks] --> G[Contextual AI verification]
    end
    G --> H[Human review]
    H -->|Approve verified brief| I[Approved PDF or Markdown export]
    H -->|Revise claims| J[Invalidate verification and approval]
    J --> F
```

## Technology stack

| Component | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, FastAPI |
| Generative AI | Google Gemini API |
| Claim verification | Deterministic Python checks and contextual AI |
| Local storage | SQLite |
| Public storage | Isolated in-memory sessions |
| Source retrieval (local) | HTTPX, Beautiful Soup |
| Document processing | PyMuPDF |
| Report generation | ReportLab, Markdown |
| Deployment | Vercel, Render |
| Testing | pytest, structured evaluation datasets |

See [architecture](docs/ARCHITECTURE.md) for the original application and [deployment documentation](docs/DEPLOYMENT.md) for the hosted configuration.

## Demonstration

https://github.com/user-attachments/assets/081cece6-825a-4d64-8de2-45eff3b2cd03

[Download the demonstration (MP4)](https://github.com/Mane-Harshad/ai-agent-portfolio/raw/main/03-research-brief-generator/demo/research-intelligence-demo.mp4) — a two-minute product demonstration with English captions and synthesized English narration. Includes a fresh contextual verification. Claim revision and export gating are demonstrated in an isolated database copy.

## Public deployment

```mermaid
flowchart LR
    U[Visitor] --> V[Vercel static frontend]
    V --> S[Recorded research and approved reports]
    V -->|API proxy| R[Render FastAPI backend]
    R --> W[Temporary research workspaces]
    R --> G[Google Gemini extraction, synthesis and verification]
```

The hosted application serves a static frontend independently of the public API. Visitors can inspect the recorded research, source material and approved reports while the backend initializes. Live research operations require a ready backend and available provider quota.

- **Interactive research:** create projects, select permitted sources, extract evidence, generate briefs, verify and revise claims, approve and export reports.
- **Controlled source ingestion:** paste permitted source material or upload PDF, TXT and Markdown documents. Retain original publication links for citations. Anonymous server-side URL retrieval is disabled to reduce network-abuse exposure; it remains available locally. Public PDF extraction supports readable text, not scanned or encrypted PDFs.
- **Temporary workspaces:** visitor-created research is isolated from other sessions and the original read-only recorded project. Refreshing the page, session expiry or a service restart can discard access to temporary work.
- **Controlled public access:** server-side credentials, bounded inputs, asynchronous AI jobs and shared usage limits. Process-local limits reset on restart and are not guaranteed billing controls.
- **Human-controlled exports:** verification and human approval are required for new exports; claim revisions invalidate previous verification and approval.

| Capability | Local application | Public application |
|---|---|---|
| Create projects and add sources | Available | Available with limits |
| Automatic server-side URL retrieval | Available | Disabled |
| Document imports | Available | Bounded PDF, TXT and Markdown uploads |
| Evidence extraction, synthesis and hybrid verification | Available | Available with limits |
| Claim revision, approval and export | Available | Available |
| Research storage | Persistent SQLite | Temporary sessions |

Live processing may take time to become available after inactivity. See [deployment documentation](docs/DEPLOYMENT.md) for configuration, usage limits and verification instructions.

## Local development

Requires Python 3.11 or later, an available Gemini API model, and internet access for AI requests. On Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `GEMINI_API_KEY` and `GEMINI_MODEL` in `.env` to your own working configuration. Never commit credentials. Start the local server:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. The included solar energy research project contains curated evidence from two public primary publications. Open the project, inspect its source material, and generate a brief. Verify the claims, review the original publications, and approve the brief before exporting it. New projects support user-provided sources.

Alternatively, after reviewing the sample source material, generate and verify the brief from the command line (stop the server first):

```powershell
.\.venv\Scripts\python.exe -m backend.process --confirm-public-material
```

The command resumes saved stages and writes `evaluation/product_results.json`. It never approves a brief automatically. Open the application to review the claims and approve the final report. To export the approved report and current evidence without AI calls, stop the server and run:

```powershell
.\.venv\Scripts\python.exe -m backend.process --export-state
```

This saves the approved PDF and Markdown in `docs/` if approval is present.

## Research sample

The India solar energy market example uses dated, paraphrased source summaries, not complete document archives or current live statistics. Sources: [MNRE / PIB, 8 April 2026](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2250039&lang=2&reg=3) and [IEA, India Renewable Energy Market Report 2026](https://www.iea.org/reports/india-renewable-energy-market-report-2026/executive-summary). See [source provenance](data/README.md).

## Sample market brief

- [One-page PDF](docs/market-brief.pdf) — the approved historical India solar market example.
- [Markdown version](docs/market-brief.md) — the same claims and source links in a portable format.

The saved run contains six claims (four numerical and two qualitative), all supported by the verification stage, with two cited publications. The report distinguishes observations from forecasts. The prepared example demonstrates synthesis and verification from curated evidence; extraction from newly supplied publications is a separate supported workflow, not measured by this example.

## Evaluation

The 30-case controlled verification suite includes eight supported and 22 deliberately invalid claims.

| Measure | Contextual AI alone | Deterministic | Hybrid |
|---|---:|---:|---:|
| Correct classifications | 25/30 | 28/30 | 30/30 |
| Accuracy | 83.33% | 93.33% | 100% |
| Invalid claims detected | 17/22 | 20/22 | 22/22 |
| False acceptances | 5 | 2 | 0 |
| False rejections | 0 | 0 | 0 |

The combined system resolved the structural and semantic errors missed by its individual components on this set. Both AI modes share a contextual prompt that assumes arithmetic is checked by Python; this is a component ablation, not a separately optimised AI-only benchmark. The results are not a general factual-accuracy estimate. The recorded verdicts and reasons are available in [evaluation](evaluation/).

Run the deterministic diagnostic (no API requests):

```powershell
.\.venv\Scripts\python.exe -m evaluation.evaluate
```

Run the AI-only baseline and hybrid comparison using your configured provider:

```powershell
.\.venv\Scripts\python.exe -m evaluation.evaluate --live --request-interval 5
```

Completed batches are checkpointed. Re-run the same command after a temporary failure. `--reset` begins a new live run; archive any existing results first. The evaluation records actual outputs and failures, not simulated scores. Open the local report with `python -m developer.view_evaluation` using the project interpreter.

Automated tests: `python -m pytest -q` (local and simulated provider fixtures only).

- [Architecture](docs/ARCHITECTURE.md)
- [Evaluation methodology](docs/EVALUATION.md)
- [Engineering findings and limitations](docs/FAILURE_ANALYSIS.md)

These recorded results correspond to the original evaluated application configuration, not an independently repeated cloud evaluation. Public deployment adaptations have separate regression tests using simulated provider fixtures; they do not establish live cloud accuracy.

## Responsible use and limitations

Source matching does not guarantee factual or contextual correctness. Review the original publication, especially scope, definitions, dates, conflicting estimates and projections. Only use material you have permission to process and redistribute. Source text is sent to Gemini after explicit user confirmation; do not submit personal or confidential information.

The original local application stores research and approval history in SQLite and is intended for single-user operation without authentication or tenant isolation. The public application uses server-side credentials, input restrictions, bearer-token-isolated temporary sessions and bounded AI operations. Automatic URL fetching is disabled for anonymous visitors; bounded PDF extraction is not a full security sandbox.

Model-generated claims require verification and human review before approval. Recorded research is preserved independently of visitor-created work. Shared usage limits, backend startup delays and provider availability may affect live operations. The public deployment is intended for demonstration and technical exploration, not production-grade research or multi-tenant enterprise use.

## Repository structure

```text
03-research-brief-generator/
├── backend/             API and research pipeline
├── frontend/            Web application
├── data/                Research sources and provenance
├── deployment/          Public application build and helpers
├── developer/           Developer utilities
├── evaluation/          Verification tests and results
├── docs/                Documentation and approved reports
├── demo/                Product demonstration
├── tests/               Automated tests
├── .env.example
├── .gitignore
├── requirements.txt
├── vercel.json
└── README.md
```
