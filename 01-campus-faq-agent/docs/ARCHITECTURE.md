# System architecture

Campus FAQ uses a bounded retrieval-augmented generation pipeline. The FastAPI backend serves a browser interface and processes each question independently.

## Data and retrieval

The manifest defines four approved source snapshots containing 24 heading-delimited passages. Ingestion validates passage identifiers and file paths. Sentence Transformers (`all-MiniLM-L6-v2`) embeds headings and text; FAISS `IndexFlatIP` searches normalized vectors by cosine similarity and returns the five most relevant candidates. The relevance floor is configurable; scores are not calibrated confidence probabilities.

## Generation and evidence validation

1. Pattern-based privacy and injection checks screen the input.
2. Semantic retrieval selects candidate passages and applies the relevance floor.
3. Gemini generates structured claims, source IDs and evidence quotes from those candidates.
4. Deterministic checks verify citation IDs, output structure and quote presence.
5. A second model call assesses support and completeness. Failed evidence checks trigger refusal. API failures are classified as execution errors rather than refusals.

The extractive lexical diagnostic and optional evaluation-only comparison modes are separate from the evaluated semantic RAG configuration. No live web access is used in answer generation.

## Application and reliability

The public interface provides conversation, resource exploration, guidance and feedback. Suggested questions are selected from a curated pool using source context without extra model calls. Internal diagnostics and evaluation results are available through separate local developer tools. API keys remain server-side; chat history is not persisted and feedback is stored locally as ratings and source IDs. The provider supports request pacing and bounded retries, and evaluation checkpoints support resuming unresolved cases.

## Boundaries

Source summaries may be incomplete or stale. Exact quote matching verifies presence, not semantic entailment, and model review is fallible. Input filters cannot identify all personal information. Public deployment requires additional access controls, rate limiting and operational testing.
