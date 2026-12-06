# Evaluation

## Method

The controlled dataset contains 30 predeclared synthetic cases. Twenty-one detection cases compare exact expected row/type/field findings against predictions. Nine additional cases exercise the local dispatcher, simulated failures, recovery and structured note validation. The AI-only baseline receives the same detection inputs and rule specification without expected outcomes. The deterministic detector uses the functions invoked by the agent. A separate full-workbook live run records native Gemini tool calls; it does not constitute 21 live agent evaluations.

## Recorded detection results

| Metric | AI-only baseline | Deterministic tools |
|---|---:|---:|
| Completed detection cases | 21 | 21 |
| Exact correct cases | 17 | 21 |
| Exact case accuracy | 80.95% | 100% |
| True positives | 15 | 16 |
| False positives | 3 | 0 |
| False negatives | 1 | 0 |
| Precision | 83.33% | 100% |
| Recall | 93.75% | 100% |
| F1 | 88.24% | 100% |
| Execution errors | 0 | 0 |

Exact case accuracy requires every finding in a case to match. Precision, recall and F1 count individual findings using row, type and field, not affected records. The deterministic detector matched all 21 cases; the additional nine local cases also passed (30/30 total).

## Recorded live integration

The separate [live tool trace](../evaluation/live_tool_run.json) records two native function-calling turns, seven completed model-requested tools, zero controller-enforced fallback calls and no incomplete checks. The full synthetic workbook produced 46 findings across 45 affected rows. The [saved product run](../evaluation/product_results.json) provides the corresponding operational evidence and review state. The final report's note may be human-edited; that does not alter original detection results or the live evaluation trace.

## Evidence and reproduction

- [Predeclared test cases](../evaluation/test_cases.json)
- [Local recorded outcomes](../evaluation/local_results.csv) and [metrics](../evaluation/local_metrics.json)
- [AI-only recorded outcomes](../evaluation/baseline_results.csv) and [metrics](../evaluation/baseline_metrics.json)
- [Automated application test log](../evaluation/final_product_tests.txt): 53 passing tests, using local and simulated provider fixtures.

Run `python -m evaluation.evaluate` for local reproduction. Run `python -m developer.view_evaluation` for the recorded results. A new live comparison requires a configured provider; archive previous evidence before executing `python -m evaluation.evaluate --live --request-interval 5 --reset`. The baseline checkpoints completed batches. Live provider results can vary. No live evaluation was repeated for the UI and reporting refinements.

## Limitations

The controlled cases target explicit business rules, not a representative held-out production dataset. A perfect deterministic result on these cases does not imply universal accuracy. Live native function calling is evidenced on one full workbook per recorded run. The nine local tool/recovery tests use controlled or simulated failures, not observed live outages. Qualitative note consistency still requires human judgement; a schema check cannot establish full semantic support. The demo illustrates local operation, not a deployed multi-user service.
