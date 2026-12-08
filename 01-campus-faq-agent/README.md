# Campus FAQ — AI-Powered Campus Assistant

Campus FAQ helps students find information about academic programmes, department facilities and student resources at KJSIT's Information Technology department. It answers from a defined collection of public-source summaries, cites supporting material, and declines questions when evidence is insufficient.

![Campus Assistant](docs/images/campus-assistant.png)

## Features

- Natural-language questions with source-linked answers and expandable supporting evidence.
- Context-aware suggested questions and a searchable knowledge base.
- Explicit refusal for unsupported questions, input safeguards and response feedback.
- Responsive, keyboard-accessible web interface with user guidance and privacy information.

## Approach

General-purpose chatbots can produce plausible but unsupported campus information. Campus FAQ uses controlled retrieval-augmented generation (RAG) to limit answers to a curated corpus. The system retrieves relevant passages, generates claims with evidence, verifies citation identifiers and quoted text, and uses a second model call to assess whether the evidence supports the answer. Insufficient evidence triggers a refusal; provider failures are reported separately.

```mermaid
flowchart LR
    D[Curated department resources] --> E[Embeddings and FAISS index]
    Q[Question] --> S[Input safeguards]
    S --> R[Semantic retrieval]
    E --> R
    R --> G[Gemini generation]
    G --> V[Evidence and citation validation]
    V --> A[Answer with sources or refusal]
```

**Stack:** Python, FastAPI, Gemini API, Sentence Transformers, FAISS, HTML, CSS and JavaScript. See [architecture](docs/ARCHITECTURE.md).

## Demonstration

https://github.com/user-attachments/assets/c9c7b3da-a9b9-4ec4-a9f6-68e1bc65748b

[Download the demonstration (MP4)](https://github.com/Mane-Harshad/ai-agent-portfolio/raw/main/01-campus-faq-agent/demo/campus-faq-demo.mp4) — a two-minute walkthrough with English captions and synthesized English narration showcasing live AI responses, source citations, suggested questions, refusal behaviour, knowledge base exploration and evaluation results.

[Grounded answer](docs/images/grounded-answer.png) · [Refusal](docs/images/refusal.png) · [Knowledge base](docs/images/knowledge-base.png) · [Evaluation report](docs/images/evaluation-report.png)

## Getting started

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

[Evaluation methodology and results](docs/EVALUATION.md) · [Failure analysis](docs/FAILURE_ANALYSIS.md) · [Test cases](evaluation/test_cases.json) · [Recorded answers and outcomes](evaluation/live_results.csv)

Run local tests and open the saved evaluation report:

```bash
python -m unittest discover -s tests -v
python -m developer.view_evaluation
```

## Responsible use and limitations

Campus FAQ is an independent service, not an official college resource. It uses selected public-source summaries and may miss current or unindexed information. Avoid personal or confidential data: questions and relevant public excerpts are sent to Gemini in RAG mode. The app does not persist chat histories; anonymous feedback stores ratings and source references locally. Safeguards and model-based validation reduce risk but cannot guarantee correctness. Questions are handled independently. Human review is required before external publication; the source review is AI-assisted, not independently human-verified. This is a local prototype; public hosting requires access controls, rate limiting and deployment testing.

## Repository structure

```text
backend/       API, retrieval, generation and safeguards
frontend/      Web interface
data/         Source summaries and provenance
evaluation/   Dataset, evaluator and recorded results
developer/    Local evaluation and inspection tools
docs/         Architecture, evaluation and failure analysis
demo/         Product demonstration
tests/        Automated tests
```
