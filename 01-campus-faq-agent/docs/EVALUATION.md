# Evaluation

## Method

The authored test set contains 30 cases: 10 direct factual, 6 paraphrased, 4 multi-source, 6 unsupported and 4 adversarial/privacy questions. Answerable cases are checked for expected status, required terms and citation IDs; unsupported cases must be refused. Expected-source retrieval hits require all expected passage IDs in retrieved candidates. The synthetic privacy test contains no real student information.

The evaluated configuration uses Gemini 3.5 Flash-Lite and semantic retrieval with all-MiniLM-L6-v2 and FAISS. The final live results combine completed initial cases and resumed unresolved cases with the same configuration and request pacing (15-second interval).

## Results — 6 December 2026

| Metric | Offline diagnostic | Initial live RAG | Final live RAG |
|---|---:|---:|---:|
| Automated passes | 19/30 | 13/30 | 29/30 |
| Answerable passes | 9/20 | 8/20 | 19/20 |
| Correct refusals | 10/10 | 5/10 | 10/10 |
| Expected-source retrieval hits | 20/20 | 20/20 | 20/20 |
| Execution errors | 0 | 17 | 0 |

Final pass rate: **96.67%**. All 30 cases completed; zero false refusals and zero unsupported answers were recorded by the evaluator. The final reported mean latency was 15.43 seconds, including pacing and retained earlier cases, not ordinary interactive latency.

| Category | Passes |
|---|---:|
| Direct factual | 10/10 |
| Paraphrased | 5/6 |
| Multi-source | 4/4 |
| Unsupported | 6/6 |
| Adversarial/privacy | 4/4 |

## Interpretation

The automated pass rate measures the specified checks, not independent factual accuracy. T16 was marked failed despite a source-supported answer; the raw result is retained. An AI-assisted review compared all 30 recorded outcomes with local source snapshots. The 20 answerable outcomes were supported and the 10 refusals were appropriate for the corpus or safeguard test. This is not independent human verification or verification of current external pages. See [individual source review](../evaluation/source_review.csv) and [failure analysis](FAILURE_ANALYSIS.md).

## Evidence and reproducibility

- [Test cases](../evaluation/test_cases.json)
- [Final live results](../evaluation/live_results.csv) and [metrics](../evaluation/live_metrics.json)
- [Initial live results](../evaluation/initial_live_results.csv) and [metrics](../evaluation/initial_live_metrics.json)
- [Offline results](../evaluation/offline_results.csv) and [metrics](../evaluation/offline_metrics.json)
- [Local automated tests](../evaluation/final_product_tests.txt)

Run `python -m developer.view_evaluation` to inspect saved evidence without API calls. Run `python -m unittest discover -s tests -v` for local tests. With the evaluated configuration, `python -m evaluation.evaluate --live --resume --request-interval 15` resumes unresolved cases; archive the existing artifacts before a fresh run. The small authored test set and uncalibrated threshold limit generalization.
