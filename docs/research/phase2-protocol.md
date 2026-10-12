# Phase 2 evaluation protocol

## Research question and frozen inputs

Does a compact pretrained semantic ranker retrieve source-supported properties
of natural-language cravings better than the existing Phase 1 ordering or simple
word overlap, while preserving the feasible set?

Starting experimental commit: `2605dea80b666d6536fd948d96e967a25fd8c994`.
PR 30 was merged into main at `86314d86dffb71eb0dfc7bbe35b0625e030b3ef6`;
the current public release was 0.5.7+18. A fresh read-only development export
contains 307 active imported recipes, 100 inactive synthetic records and 307
canonical ingredient identities. Default Meals has 95 records; all-category
recommendations admit 303, withholding four structurally incomplete recipes.
The original Phase 1 snapshot, protocol and independent oracle remain intact.

`backend/research/phase2/queries.json` specifies 24 English queries: 12 development
and 12 held out from ranker selection. They cover broad warmth, spice, texture,
ingredients, time and category-specific intents. These are engineering-authored
queries, not a sample of real users. No training or fine-tuning is performed.

## Judgments and bias

Each query has fixed plain-snapshot predicates over names, ingredient identities,
methods or structured time. Every feasible recipe in that query's category is
graded: 2 when all predicates match, 1 when some match, 0 otherwise. The judgment
implementation does not call retrieval tokenization, embedding or rank helpers.
The retrieval model did not create the labels. However, the same engineering
agent authored these predicates and the system: independence of code paths is
not independent scientific review. Rules were fixed before comparative runs,
but were not externally preregistered. Snapshot source facts are evidence of
properties, not evidence of user satisfaction.

The predicates are intentionally inspectable and imperfect: they omit many
subjective attributes, can miss paraphrases, and can reward incomplete matches
such as green beans for a filling bean meal. Structured prep time is not
necessarily total readiness. Never describe these scores as human relevance.

The selected-ranker AI audit is separately labeled in `ai-review.md` and
`ai_review.csv`. It is unblinded and shares implementation authorship. The blank
`human_review.csv` pools top-five candidates from every method and hides method
identities, scores and diagnostic labels. An independent researcher can assign
0–2 relevance grades and record reviewer identity later. Pool-based judgment
cannot establish full-catalog recall without judging additional candidates.

## Comparisons and selection

All methods operate on the same feasible set, with No limit budget and empty
pantry to isolate craving ordering. Category gates are active. Phase 1 resolves
ties. Seven methods are compared:

1. Existing deterministic Phase 1 ordering.
2. Normalized exact-word overlap after generic stop words are removed.
3. Cosine similarity of pinned MiniLM recipe/query embeddings.
4. Cosine plus 0.15 times word overlap.
5. Cosine plus 0.30 times word overlap.
6. Reciprocal rank fusion of dense/lexical ranks, constant 60.
7. Title-only MiniLM cosine, a representation ablation.

Select the highest mean development nDCG@5; report held-out results without
retuning. Pure cosine wins development and is the implemented policy. Hybrids
perform better on held-out queries, which is reported rather than used to change
the selected method. One model family and these rankers were tested; no broad
model search, statistical significance or superiority over modern rerankers is
claimed. Small catalog and query set constrain generalization.

## Metrics and reproducibility

nDCG@5 uses gain `2^grade - 1` with log2 positional discount and the ideal ranking
of all feasible candidates. Precision@5 counts grade-2 hits only, with denominator
five even for small categories. MRR is the reciprocal rank of the first grade-2
hit over the entire ranking. Report macro means and all per-query outputs.
Per-query nDCG is serialized to 12 decimal places to suppress platform math
differences at machine precision; aggregate results use six decimal places.
Query files are explicitly read as UTF-8 with normalized line endings. The
normal runner uses frozen float32 vectors; it downloads nothing. Model
revision, representation and input hashes are committed with the artifacts.

Separately, apply three cravings to all 104 existing Phase 1 scenarios and compare
the complete paginated ID set to the pre-existing independent rational-arithmetic
oracle. Assert no duplicates, missing or restored recipes and a stable revision.
Freeze freshness at snapshot time. Include no-model, failed inference, stale
vectors, input bounds, empty/vague/restriction guidance and score ties in CI tests.

Runtime verification measures one-thread CPU query encoding, cached queries,
300-character input, cold load, process RSS, two concurrent workers and whole
in-memory engines. These exclude database and HTTP time. Record host and actual
development deployment separately; local timings are not Railway forecasts.
