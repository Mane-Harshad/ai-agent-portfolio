# Evaluation

## Method

The product was exercised on 100 historical public hotel reviews sampled from one property. The evaluation selected 30 reviews and compared a basic prompt with a structured prompt using the same model (`gemini-3.5-flash-lite`). Separate AI-assisted reference annotations supply overall sentiment and theme labels; independent human verification remains pending. Invalid outputs count as unsuccessful cases for the all-case sentiment metric. Other classification metrics below exclude invalid outputs. Evidence validity checks literal excerpt membership, not semantic correctness.

## Recorded results

| Metric | Basic | Engineered |
|---|---:|---:|
| Completed | 27/30 | 30/30 |
| Invalid outputs | 3 | 0 |
| Sentiment agreement (all cases) | 80.00% | 93.33% |
| Sentiment agreement (completed) | 88.89% | 93.33% |
| Sentiment macro F1 (completed) | 87.27% | 93.98% |
| Theme precision (completed) | 95.89% | 89.41% |
| Theme recall (completed) | 89.74% | 88.37% |
| Theme micro F1 (completed) | 92.71% | 88.89% |
| Exact theme match (completed) | 70.37% | 56.67% |
| Valid evidence excerpts | 81/81 | 97/97 |

On the 27 cases completed by both prompts, sentiment agreement was 24/27 versus 26/27; theme micro F1 was 92.71% versus 90.32%. The structured prompt improves completion and sentiment agreement but does not consistently improve theme matching.

## Product and draft safeguard audit

The saved product export contains 100 analyses, 100 drafts and 338/338 literal evidence matches. All 30 originally sampled drafts passed the earlier guard; qualitative inspection nevertheless identified unsupported commitments and a contextual interpretation error. A targeted live follow-up produced five revised candidates that passed the strengthened guard. Running that guard over the complete original and repaired exports gave:

| Measure | Before repair | After repair |
|---|---:|---:|
| Drafts passing updated guard | 82/100 | 100/100 |
| Approved | 10 | 7 |
| Pending | 90 | 93 |

Exactly 18 drafts changed, including three previously approved drafts. All replacements are pending; all other draft texts and all analyses, reviews and insights remain unchanged. These are automated guard results, not an independent assessment of response quality. The 28 local automated tests passed in the assembled application using simulated providers.

## Evidence

- [Reference annotations](../evaluation/test_cases.json), [individual predictions and errors](../evaluation/results.csv), [original metrics](../evaluation/metrics.json)
- [Original response review](../evaluation/response_review.csv), [targeted guard check](../evaluation/draft_followup_guard.csv), [live follow-up](../evaluation/draft_followup_live.csv)
- [Original product export](../evaluation/product_results_before_draft_repair.json), [repair audit](../evaluation/legacy_draft_audit.csv), [repaired product export](../evaluation/product_results.json)
- [Automated tests](../evaluation/final_product_tests.txt)

Use `python -m developer.view_evaluation` for a local report and `python -m unittest discover -s tests -v` for functional checks. To repeat the live comparison, work in a separate copy with the prepared dataset and configured provider, run `python -m evaluation.evaluate --request-interval 5`, and retain the original evidence. Model outputs may vary. See [failure analysis](FAILURE_ANALYSIS.md).
