# Campus FAQ — AI-Powered Campus Assistant

Campus FAQ helps students find information about academic programmes, department facilities and student resources at KJSIT's Information Technology department. It answers from a defined collection of public-source summaries, cites supporting material, and declines questions when evidence is insufficient.

**[Launch the live application](https://campus-faq-ten.vercel.app/)** — Explore the knowledge base, ask questions and inspect supporting evidence.

[![Campus Assistant](docs/images/campus-assistant.png)](https://campus-faq-ten.vercel.app/)

## Features

- Natural-language questions with source-linked answers and expandable supporting evidence.
- Semantic retrieval from a curated departmental knowledge base.
- Context-aware suggested questions and a searchable knowledge base.
- Evidence and citation validation, secondary AI verification and explicit refusal for unsupported questions.
- Input safeguards and anonymous response feedback.
- Responsive, keyboard-accessible web interface with user guidance and privacy information.
- Independently accessible knowledge base with live AI answering when the hosted backend is available.

## Approach

General-purpose chatbots can produce plausible but unsupported campus information. Campus FAQ uses controlled retrieval-augmented generation (RAG) to limit answers to a curated corpus. The system retrieves relevant passages, generates claims with evidence, verifies citation identifiers and quoted text, and uses a second model call to assess whether the evidence supports the answer. Insufficient evidence triggers a refusal; provider failures are reported separately.

```mermaid
flowchart TD
    D[Curated department resources] --> L[Local: Sentence Transformers and FAISS]
    D --> C[Cloud: Quantized MiniLM, ONNX Runtime and NumPy]
    Q[User question] --> S[Input safeguards]
    S --> R[Semantic retrieval]
    L --> R
    C --> R
    R --> G[Gemini answer generation]
    G --> V[Evidence and citation validation]
    V --> W[Secondary AI verification]
    W --> A[Grounded answer or refusal]
    S -->|Blocked input| F[Refusal]
    R -->|Insufficient evidence| F
    V -->|Invalid evidence| F
    W -->|Unsupported answer| F
    G -->|Provider failure| P[Service error]
```

## Technology stack

| Component | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, FastAPI |
| Generative AI | Google Gemini API |
| Embedding model | all-MiniLM-L6-v2 |
| Local retrieval | Sentence Transformers, FAISS |
| Cloud retrieval | ONNX Runtime, NumPy (cosine similarity) |
| Deployment | Vercel, Render |
| Testing | Python unittest, structured evaluation datasets |

See [architecture](docs/ARCHITECTURE.md) for the original application and [deployment documentation](docs/DEPLOYMENT.md) for the hosted configuration.

## Demonstration

https://github.com/user-attachments/assets/c9c7b3da-a9b9-4ec4-a9f6-68e1bc65748b

[Download the demonstration (MP4)](https://github.com/Mane-Harshad/ai-agent-portfolio/raw/main/01-campus-faq-agent/demo/campus-faq-demo.mp4) — a two-minute product demonstration with English captions and synthesized English narration showcasing live AI responses, source citations, suggested questions, refusal behaviour, knowledge base exploration and evaluation results.

[Grounded answer](docs/images/grounded-answer.png) · [Refusal](docs/images/refusal.png) · [Knowledge base](docs/images/knowledge-base.png) · [Evaluation report](docs/images/evaluation-report.png)

## Public deployment

```mermaid
flowchart LR
    U[Visitor] --> V[Vercel static frontend]
    V --> K[Static knowledge base]
    V -->|API proxy| R[Render FastAPI backend]
    R --> M[Quantized MiniLM retrieval]
    R --> G[Google Gemini generation and verification]
```

The hosted application uses a separate public API and a static build of the original frontend. Visitors can browse all four source resources while the backend initializes. Live AI answers require a ready backend and available provider quota.

- **Independent knowledge base:** source browsing remains accessible during backend startup or temporary unavailability.
- **Optimized semantic retrieval:** the quantized ONNX version of all-MiniLM-L6-v2 uses normalized embeddings and cosine ranking across the same 24 passages, without PyTorch or FAISS on the hosted backend.
- **Controlled public access:** server-side credentials, asynchronous answer jobs, input validation and shared usage limits. Process-local limits reset on restart and are not guaranteed billing controls.

Live answering may take time to become available after inactivity. See [deployment documentation](docs/DEPLOYMENT.md) for configuration, retrieval coverage checks, usage limits and verification instructions.

## Local development

Python 3.11 recommended. Create a virtual environment and install the dependencies from this directory:

```bash
python -m venv .venv
```

Activate it (`.venv\Scripts\Activate.ps1` on Windows PowerShell; `source .venv/bin/activate` on macOS/Linux), then run:

```bash
python -m pip install -r requirements-semantic.txt
```

Copy `.env.example` to `.env` and set `GEMINI_API_KEY` using a key from [Google AI Studio](https://aistudio.google.com/apikey). Keep the key server-side and out of version control. The evaluated configuration uses `gemini-3.5-flash-lite`, semantic retrieval and `ANSWER_MODE=rag`. Model access and quotas depend on your account. The first query may download the embedding model.

```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open [localhost:8000](http://127.0.0.1:8000). Example questions: “How long is the B.Tech IT degree?” and “What is the capital of France?”

For offline diagnostics, set `ANSWER_MODE=offline` and `RETRIEVER=lexical` and install `requirements.txt`. This is an extractive baseline, not the evaluated live RAG configuration.

## Knowledge base

The corpus contains 24 curated passages from four public resources: [department overview](https://department.kjsieit.in/it/home.php), [programme information](https://kjsit.somaiya.edu.in/en/programme/information-technology-engineering/), [infrastructure](https://department.kjsieit.in/it/infrastructure.php) and [departmental portals](https://department.kjsieit.in/it/departmentalportals.php). The [source manifest](data/sources.json) records provenance. Passages are local summaries rather than complete original documents or live web content.

## Evaluation

Thirty authored test cases cover factual, paraphrased, multi-source, unsupported and adversarial/privacy questions.

| Metric | Offline diagnostic | Initial live RAG | Final live RAG |
|---|---:|---:|---:|
| Automated passes | 19/30 | 13/30 | **29/30 (96.67%)** |
| Answerable passes | 9/20 | 8/20 | 19/20 |
| Correct refusals | 10/10 | 5/10 | 10/10 |
| Expected-source retrieval hits | 20/20 | 20/20 | 20/20 |
| Execution errors | 0 | 17 | 0 |

Request pacing and resumable evaluation resolved the initial rate-limit failures. One recorded automated scoring discrepancy remains; the raw score is unchanged. These are automated proxy results, not independent factual-accuracy estimates.

The recorded evaluation results correspond to the original local semantic RAG configuration. The public deployment uses a quantized ONNX implementation of the same embedding model, with separate retrieval coverage checks and deployment regression tests. The historical end-to-end evaluation score is not attributed to the cloud implementation without separate evaluation.

[Evaluation methodology and results](docs/EVALUATION.md) · [Failure analysis](docs/FAILURE_ANALYSIS.md) · [Test cases](evaluation/test_cases.json) · [Recorded answers and outcomes](evaluation/live_results.csv)

Run local tests and open the saved evaluation report:

```bash
python -m unittest discover -s tests -v
python -m developer.view_evaluation
```

## Responsible use and limitations

- Campus FAQ is an independent service, not an official college resource. It uses selected public-source summaries and may miss current or unindexed information; consult official sources for important decisions.
- Avoid personal or confidential data. Questions and relevant public excerpts may be sent to Gemini in RAG mode; provider data-handling terms apply. Input safeguards reduce risk but cannot guarantee detection of private information.
- Questions are handled independently and the application does not persist chat histories. Local anonymous feedback stores ratings and source references; hosted feedback uses temporary aggregate counts. Public answer jobs are retained temporarily in memory.
- Public deployment uses server-side credentials, input validation and bounded shared usage. Hosting availability and provider limits can affect live answering.
- Evidence checks and model-based verification cannot guarantee correctness. Human review is required before external publication; the source review is AI-assisted, not independently human-verified.
- This is a demonstration and technical evaluation application, not a production-grade service. The original evaluation does not establish accuracy on unseen questions or the quantized cloud configuration.

## Repository structure

```text
backend/                   API, retrieval, generation and safeguards
frontend/                  Web interface
data/                      Source summaries and provenance
evaluation/                Dataset, evaluator and recorded results
developer/                 Local evaluation and inspection tools
deployment/                Public build and model preparation
docs/                      Architecture, deployment, evaluation and failure analysis
demo/                      Product demonstration
tests/                     Automated tests
requirements.txt           Lightweight local dependencies
requirements-semantic.txt  Local semantic retrieval dependencies
requirements-public.txt    Public backend dependencies
vercel.json                Static hosting and API proxy configuration
README.md                  Project overview
```
