# Stage-aware craving retrieval: prespecified investigation

19 October 2026. Starting commit `75f454f`, existing `experimental`; PR35 is
open and will be updated. Preserve Phase 1 eligibility and the complete candidate
tail. No RAG, generation, recipe editing, dietary inference or main merge.

## Source interpretation

- Recipe-MPR (SIGIR 2023), public repository revision
  `6db37033ed6f2f6371933354369f6912cf85dbb8`: 500 human-authored five-option
  preference problems with hard negatives, reasoning labels and annotated aspect
  spans. Its aspect baselines use those annotated spans, which are unavailable
  for arbitrary customer queries. Five-option hit@1 is not catalog top-five
  usefulness. Compare original-query and aspect scoring without assuming the
  aspect method is better. Source: https://github.com/D3Mlab/Recipe-MPR .
- Stage-Aware Query Decomposition, arXiv:2606.08577v2, implementation revision
  `9691d35093653de742bebd1856d872fe4d180363`: retain full-query first retrieval;
  group conditions for reranking. Numbered MultiConIR conditions and its 2–3
  condition grouping do not directly parse ordinary cravings. The SSRB track
  uses LLM-generated groups and original-plus-group score sums. Its datasets
  do not establish culinary relevance. Sources:
  https://arxiv.org/abs/2606.08577 and
  https://github.com/EIT-NLP/Query-Decompose .

PR34 changed representations without improving useful precision. PR35's
rule-based facts had wrong ingredient binding and dropped named dish identity;
exact quote matching proved provenance, not semantic correctness. Do not reuse
those extracted facts or add more culinary keyword patches.

## Initial prototype and comparisons

Keep pinned MiniLM original-query retrieval over the Phase 1 feasible recipes.
Rerank only its top 50 with a pinned local Qwen3-Reranker-0.6B, using source recipe
title, ingredients and contextual methods. Compare:

1. Current MiniLM full-query baseline.
2. Full-query learned reranking on the same candidate head.
3. Full-query plus conservative grouped-clause reranking on that same head.

The learned scorer checks complete culinary requests against contextual source
text; it does not assert extracted properties or change feasibility. Preserve
comparative modifiers and negation verbatim, and keep the full query in the
grouped method to protect named dish identity. Unsupported or ambiguous
decomposition must use the full query. Do not populate runtime lookups from
benchmark query IDs. Record context truncation, model/source hashes, latency,
device/memory and fallback behavior. Model files are downloaded explicitly,
verified, then loaded offline; no model download occurs during a request.

Use the smallest model first, not an unfocused model sweep. If failures motivate
an adaptation, document the trigger, change and development exposure before a
new evaluation; no retrospective claim of an untouched development set.

## Evidence and selection

- Reuse original 54-query development judgments only for a conditional screen,
  clearly separated from real full-catalog metrics. Do not call unjudged recipes
  irrelevant, and do not promote on conditional metrics alone.
- Evaluate expanded 884-browseable/442-meal catalog through the real Phase 1
  code. Pool each comparison's top five, deduplicate, hide system/rank and assess
  against the complete request and source evidence. Separate full matches,
  useful partial matches, weak topical matches and contradictions. Report
  per-condition satisfaction, identity errors and source-unknown properties.
- Use purposeful Flash support for bounded repetitive preparation/source audits
  only; Codex owns design, implementation, critical review and decisions.
  AI assessments remain AI, including assessor agreement checks; no human gold
  or independent human validation is claimed.
- Keep prior held-out query groups sealed during development. Freeze the
  selected code/model/configuration before confirmation on unseen groups.
  No post-test tuning without a new test split and explicit disclosure.
- Include the user's three examples as disclosed acceptance cases, plus varied
  food/form, technique, sauce/component, negation and comparative requests.
  Missing catalog coverage is reported; no recipe is generated or modified.

Practical promotion requires at least +10 percentage points useful P@5 and
+5 points full-match P@5 on a complete, newly judged pool, a positive paired
intent-group nDCG difference, no systematic dish-identity regression, and
plausible operating cost. Conditional old-label gains are insufficient. Freeze
and confirm only a promising candidate. Retain a working opt-in prototype if
quality improves but the current hosting envelope cannot support deployment.

## Verification and delivery

Test candidate membership, stable tails/ties, Phase 1 rejection, pagination,
negation/comparative preservation, malformed/nonfinite scorer output, offline
artifact checks, safe fallback and model-disabled behavior. Run backend checks
and relevant client/API validation. Record source-grounded successes/failures,
reproduction commands, costs and the deployment decision in repository docs.
Append the milestone to the existing external Word log, preserving its history.
Commit/push to `experimental`, update the open PR and leave merging to the user.
