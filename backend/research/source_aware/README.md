# Source aware CPU search experiment

This focused package accompanies the real Ordinary/Experimental switch in Meals.
Read [the results](../../../docs/research/source-aware-search-results.md) and
[runtime contract](../../../docs/source-aware-search.md). It does not depend on
merging PR #42, alter its ground-truth research or consume human-study data.

The 48 requests and Qwen grades are **already consumed development diagnostics**.
Unjudged cards get bounds, never automatic zero relevance. Full rankings, failures
and the final timed observations are retained. `ranking-first` records the
serialized-context bug, `ranking-context-fixed` records all 48 three-second
timeouts at head20, and `ranking-head8` is the initial bounded comparison.
`ranking-head8-v2` is the final canonical-source comparison. SQL relationship
iteration is unordered; v2 sorts ingredient names without changing method order.
All 888 live public sources match the corrected artifact in a read-only preflight,
and every frozen recipe is checked with reversed ingredient lists. The original
v1 data and `runtime.json` remain; `runtime-v2.json` records the corrected adapter.
Timings
are observed, not deterministic benchmarks; rerunning under load can change
fallbacks. Stored metrics can be reproduced exactly without inference.

From `backend/`, use the existing CPU environment:

```powershell
python -m research.source_aware.verify
# Explicit provisioning only, outside customer requests:
python -m app.data.prepare_source_aware --download --model-dir .source-aware-model
python -m app.data.prepare_source_aware --snapshot research/asian_catalog/catalog_expanded.json.gz --encoder-dir .semantic-model --output source-index-rebuilt.json.gz
# Compare a rebuilt hash with app/data/source_aware_index.json.gz; do not
# overwrite that committed artifact or historical observations without review.
python -m research.source_aware.probes --model-dir .source-aware-model --encoder-dir .semantic-model --output probe-new.json
python -m research.source_aware.evaluate --model-dir .source-aware-model --output ranking-new.json.gz
python -m research.source_aware.runtime --model-dir .source-aware-model --output runtime-new.json
```

The historical twelve probes are selected data only from
`55089d16d8c7a1b890643fa46f8c712d8af7b33d:backend/research/craving_diagnosis/probes.json`.
Their normalized LF SHA-256 is
`8bfafdacce82fe60d707629e3b26bb6666c9aeddf3b9011bd732cfa12a5ea01c`.
Eight new pairs are in `fresh-probes.json`. The original provider pairs are
preserved separately. Pair 07's inclusive OR also allowed both ingredients, so
the primary engineer changed the first craving to exactly one acid before
scoring. Both variants remain visible. Model-only probes bypass live guards;
the results explicitly record which requests the real application would guard.

The two AGY tasks use `gemini-3.8-flash-high` through the installed CLI, with
normal sandbox/permissions. Briefs, raw responses and invocation provenance are
retained. Raw invocation hashes describe the original local file bytes; the
package manifest normalizes text line endings for cross-platform verification.
`source-audit-primary.json` was written before reading the supporting response.
Full-versus-incomplete agreement is 12/12; four partial-versus-unsupported
disagreements are intentionally preserved. This is an AI source audit, not an
independent human benchmark, and it does not change the old Qwen grades.

The offline index is bound to the unchanged expanded catalog snapshot and pinned
MiniLM; its exact rebuild was verified locally. Source facts are never inferred
or written back. Model license notices ship in `app/data`. No private code,
customer/study records, secrets or protected evaluation inputs were sent to AGY.
