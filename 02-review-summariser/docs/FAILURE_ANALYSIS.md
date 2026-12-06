# Failure analysis

| Finding | Engineering response | Remaining limitation |
|---|---|---|
| Three basic-prompt cases returned invalid labels or evidence. | Constrain labels and output structure, validate review IDs and literal evidence, and retry smaller batches when validation fails. The engineered prompt completed all 30 cases. | Valid structure does not establish semantic correctness. |
| The engineered prompt had lower theme F1 despite improved sentiment agreement. | Retain both measured outcomes and compare their shared completed cases. | Theme boundaries and mixed versus negative sentiment are subjective; the references are AI-assisted. |
| Older drafts could imply operational commitments even when the original guard passed them. | Strengthen drafting instructions and lexical checks, revalidate approved drafts at copy/export, and regenerate flagged responses without automatic approval. The updated guard rejected 18 original drafts and accepted all 100 after repair. Three old approvals were revoked. | Lexical checks cannot detect all unsupported commitments, tone problems or misinterpretations. Human review remains essential. |

The original evaluation and the later regression evidence are stored separately. The sample covers one property and a historical period; results should not be generalized to current hotel operations or other properties. Basic privacy screening is not a guarantee of anonymization. The application is designed for local, single-user operation; a public deployment requires additional access control, data isolation and quota protections.
