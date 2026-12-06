# Architecture

## Input and processing

The parser handles bounded UTF-8 CSV and XLSX files, explicit worksheet selection, column mapping, preview and confirmation. Excel formulas are not evaluated; formula cells are flagged. Validation isolates incomplete, duplicate and invalid rows. Every finding retains the original worksheet row number, field, observed value, expected condition and action.

A native Gemini `generateContent` function-calling loop exposes only scoped, parameterless tools bound to the current data snapshot. Model response Parts are preserved when returning tool responses, including thought signatures if supplied. The loop has a three-turn limit. The dispatcher validates tool names and arguments, requires completed checks before aggregation, records success/failure and distinguishes model-origin calls from controller checks. The controller executes any missing mandatory steps. Only restricted finding IDs, types, severities, actions and aggregate metrics are sent to the provider, not raw free-text spreadsheet cells. Completed tool outputs are cached in the persistent run record; interrupted or incomplete runs can retry. A new run stores an independent snapshot of data and rules.

## Rules and statistics

Stock shortages and overstock compare stock to recorded thresholds. Overdue delivery requires an outstanding open order past its due date plus grace period. Quantity and order-status inconsistencies are separate findings. Staleness compares last update against the chosen reporting date. All numeric totals are calculated locally using integer or Decimal arithmetic. Invalid rows are excluded from all operational checks and totals; duplicate record IDs flag both rows. Affected rows and total findings are distinct. The inventory value is expressed in the input currency with no conversion.

## Reporting and approval

A separate structured Gemini request drafts a qualitative summary, selects existing finding IDs and chooses exact recommended actions from tool output. Numeric totals are rendered from deterministic results, not model text. The schema and vocabulary guard reject unsupported IDs, actions and many quantitative expressions; this does not establish full semantic correctness. If the provider fails, a clearly identified local note is produced when all required checks succeeded. Incomplete tool results cannot be approved. Editing or disposition changes invalidate approval and increment the revision. Export endpoints enforce approval of the current revision. SQLite connections close explicitly. Report exports do not execute transactions or modify input files.

## Boundaries

Local single-user operation only. No external ERP integration, authentication or automatic purchasing. Retry preserves completed tool outputs where safe; the model transcript itself is not resumed. No arbitrary tool execution. Human review is required. Source data should not contain confidential or personal material. See the [official Gemini API function calling documentation](https://ai.google.dev/gemini-api/docs/function-calling) for the protocol.

## Historical review and report presentation

All overview metrics refer to the selected workflow run. Historical record inspection reads the saved run snapshot, not the active import. Priority findings are ordered by severity and retain source row references. The PDF and Markdown present a selected priority list with explicit coverage; the Excel workbook retains every finding and execution event. Note edits are identified as human-edited and require renewed approval. UTC review timestamps are preserved in storage and formatted for readability in the interface.
