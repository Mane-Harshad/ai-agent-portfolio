# Failure analysis

## Observed detection errors

The live AI-only baseline returned four incorrect case outcomes. All four were handled correctly by the deterministic rules.

| Case | Input condition | Observed baseline outcome | Expected outcome |
|---|---|---|---|
| T02 | Stock equals reorder level (20) | Low inventory | No exception |
| T03 | Stock equals maximum stock (100) | Overstock | No exception |
| T11 | Stock 110, maximum 100, configured threshold 120% | Overstock | No exception |
| T21 | Last update 1 October 2026, reporting date 7 December 2026, freshness limit 30 days | No exception | Stale record |

The first two cases illustrate strict boundary comparisons. T11 demonstrates the importance of applying configuration, rather than relying on a default threshold. T21 requires a calendar-date difference of 67 days. Explicit rule evaluation avoids these particular errors and produces reproducible results.

## Error handling and recovery

The local regression suite injects unknown tools, invalid arguments, premature aggregation, provider unavailability and a failed mandatory check. Invalid calls are rejected; incomplete mandatory checks block approval. A retry can reuse completed tool outputs. Provider unavailability can produce a labelled local note if mandatory checks complete. These are controlled failure tests, not evidence of a live provider outage.

Invalid spreadsheet rows are retained for inspection but excluded from business calculations. Formula cells are not executed. Duplicate record IDs are flagged before operational checks.

## Report integrity

Controlled tests reject fabricated finding references and invented numerical expressions. Totals are calculated locally and displayed separately from qualitative narrative. The original live note was factual but generic, illustrating that valid structure does not guarantee actionable wording. Human review can revise the note; saving a revision or changing a finding's review status invalidates approval. The system does not execute purchases or modify source inventory.

See [evaluation results](EVALUATION.md) for the measured comparison and scope limitations.
