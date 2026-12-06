# Failure analysis

| Finding | Evidence | Response |
|---|---|---|
| API rate limiting | The initial live run returned 17 HTTP 429 errors and passed 13/30 cases. | Request pacing, bounded retries and resumable evaluation allowed all cases to complete; final execution errors were zero. |
| Automated scoring discrepancy | T16 was marked failed although its answer and cited passage both give 2021–22 as the start of the autonomous B.Tech programme. | Preserve the 29/30 automated result and report the discrepancy separately. The exact original scoring cause remains unresolved. |
| Extractive baseline limitations | The offline diagnostic passed 9/20 answerable cases despite 20/20 expected-source retrieval hits. | Semantic RAG generates and reviews evidence-based answers, including answers requiring more than one source. Final live answerable passes were 19/20. |

## Remaining limitations

The corpus is limited to curated local summaries; information can be incomplete or outdated. Automated scoring and model-based evidence review are imperfect. The evaluation is small and authored, and the retrieval threshold has not been independently calibrated. API availability and privacy-filter coverage remain operational risks. The measured results should not be interpreted as a guarantee of correctness or production reliability.

See [evaluation](EVALUATION.md) for metrics and raw evidence.
