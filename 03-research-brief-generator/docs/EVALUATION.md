# Evaluation

## Method

The fixed regression set contains eight supported claims and 22 deliberately altered claims. Expected labels derive from the curated source evidence and are not included in provider inputs. All three modes use the same cases: contextual AI alone, deterministic checks, and the hybrid pipeline that rejects structural mismatches before contextual verification.

The contextual prompt assumes arithmetic is independently computed by Python, even when used alone. This comparison measures the contribution of the deterministic component, not an independently optimised standalone AI fact-checker. Cases are constructed from the same evidence and validation rules, so they are not a representative or independent benchmark.

## Recorded results

| Category | Contextual AI alone | Deterministic | Hybrid |
|---|---:|---:|---:|
| Supported | 8/8 | 8/8 | 8/8 |
| Wrong value | 4/4 | 4/4 | 4/4 |
| Wrong unit | 3/3 | 3/3 | 3/3 |
| Wrong period | 3/3 | 3/3 | 3/3 |
| Citation | 3/4 | 4/4 | 4/4 |
| Forecast | 2/3 | 3/3 | 3/3 |
| Calculation | 0/3 | 3/3 | 3/3 |
| Qualitative | 2/2 | 0/2 | 2/2 |
| Total | 25/30 | 28/30 | 30/30 |

All modes completed 30 cases with zero execution errors. Accuracy was 83.33%, 93.33% and 100%, respectively. Invalid-claim detection recall was 17/22, 20/22 and 22/22. All eight supported claims were accepted in each mode. The hybrid had no false acceptances on this set. See the [engineering findings](FAILURE_ANALYSIS.md) for the missed cases.

## Evidence and reproducibility

- [Test cases](../evaluation/test_cases.json)
- [Contextual AI verdicts](../evaluation/baseline_results.csv)
- [Deterministic verdicts](../evaluation/deterministic_results.csv)
- [Hybrid verdicts](../evaluation/hybrid_results.csv)
- [Live metrics](../evaluation/live_metrics.json) and [deterministic metrics](../evaluation/deterministic_metrics.json)
- [Saved product state](../evaluation/product_results.json)

Run `python -m evaluation.evaluate` for local checks or `python -m evaluation.evaluate --live --request-interval 5` with configured Gemini credentials for a fresh/resumed comparison. Archive previous results before resetting. `python -m developer.view_evaluation` displays saved verdicts without AI calls. Accuracy uses all test cases as denominator; failed calls are not counted as correct. False acceptance/rejection rates use completed cases of the corresponding class.

The recorded solar example has six claims with valid references to two publications. Its four numeric claims have source links. The refined renderer produces a single A4 page; metric cards repeat verified figures and charts appear only for compatible historical claims in the brief. The example uses prepared evidence rather than a fresh extraction from an imported publication. Local automated tests use fixtures and simulated providers, not fresh live model calls. Model verification is not independent human verification; publication requires review of original sources.
