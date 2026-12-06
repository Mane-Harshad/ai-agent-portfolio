# Architecture

## Processing

CSV ingestion validates structure, bounds and a consistent rating scale/property. Deduplication and basic identifier redaction precede the user's privacy confirmation. A batch of up to ten unprocessed reviews is submitted to Gemini with a fixed taxonomy and output schema. A validator checks IDs, sentiment labels and exact evidence excerpts. A malformed batch is reduced in size to isolate errors. Successful batches are committed to SQLite; provider failures leave completed records intact.

## Analytics and insights

Theme counts are computed in Python using unique review IDs per theme. A review can belong to several themes and can express both praise and criticism for the same theme. Sentiment distribution uses analyzed reviews as its denominator. Insight generation uses validated aggregates and examples; returned review IDs must refer to available evidence. Reference membership and exact quotes are mechanically checked, not semantic entailment guarantees.

## Human approval

Draft generation is separate from analysis. Drafts begin pending. The backend checks revision numbers, persists decisions and invalidates approval on any saved edit or regeneration. Built-in approved-copy and CSV export endpoints return approved records only. CSV export escapes potential spreadsheet formulas. There is no external posting integration.

## Operational boundary

The FastAPI service is intended for a local single-user workflow. A shared in-process lock serializes writes and provider calls. API key configuration is server-side. The model client enforces request pacing and handles temporary failures. A public deployment would require authentication, tenant isolation, quota controls, request size limits at the reverse proxy, and more robust privacy protections.

The current draft guard also rejects common unsupported operational commitments. Approval status is revalidated when the application loads state or copies/exports approved responses. A revoked approval returns to pending and records a revision event. The repair utility preserves the prior export and audit rows, and replacement drafts never acquire approval automatically.
