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

## Development adaptation after the first A100 run

The initial 0.6B reranker completed 61 development/acceptance requests. Manual
top-result inspection found improvements for steamed fish and pork/fruit, but
the disclosed pineapple-pizza request still ranked pineapple chicken above pizza.
Most natural cravings also have no four-clause surface list, so punctuation
grouping scarcely changes their scores. These inspected cases are development
exposure, not independent test evidence; no held-out queries were opened.

Next test a learned, source-span-validated query plan: explicit dish/main-food
identity, required properties attached to that food/component, and comparative
soft preferences preserved verbatim. Use a local Qwen3-4B-Instruct-2507 on the
requested A100 for parsing, not recipe generation. It sees only the query.
Invalid or ungrounded plans fall back to the full request. Preserve full-query
MiniLM candidate retrieval, add a bounded original-query lexical title channel
if a named dish is absent from the dense head, and test condition-aware learned
reranking with dish identity retained. Compare against both MiniLM and the first
monolithic learned reranker. No custom vocabulary/lookup for benchmark IDs.
Record plans, candidate recall, failures and operating costs. Freeze the adapted
configuration before any held-out confirmation; do not attribute gains to
decomposition without its same-model ablation.

The three-request planning pilot retained sensory/topping adjectives in the
identity phrase, leaving the pineapple-pizza mistake unresolved. Add a separate
literal main-food/dish-head span, retaining the full identity alongside it.
Validate comparative/negation operators are not stripped from quoted clauses.
This is a generic parse-schema correction after disclosed acceptance exposure,
not a cuisine/recipe keyword override. A larger instruction model may also be
tested as a direct source verifier if the small reranker ignores explicit dish
checks; use the same model for the monolithic/decomposed ablation.

The adapted small-scorer development run fixes pizza identity in the disclosed
case but introduces a meatloaf-first regression for crispy glazed meat. Test a
source-aware four-class verifier using the already provisioned 4B instruction
model, comparing full craving alone versus the same craving plus quoted plan.
Both see the same top 20 from the small full-query reranker over the bounded
original-query dense/sparse union. Class order: complete, useful partial, weak
topical, incompatible. Rank by expected compatibility grade. This directly
checks complete requests in context instead of assuming isolated condition
scores establish joint satisfaction. No extra model sweep or training.

## Source fidelity correction before confirmation

While primary source-auditing the development outputs, the ingredient evidence
builder was found to omit names when an import stores a measure separately
(e.g. `somen noodles` and `4束`). Preserve both the existing canonical ingredient
name and verbatim source measure whenever the measure lacks that name. This
uses existing catalog fields, not inferred sensory attributes or new recipes.
Keep original development artifacts; rerun the corrected full-query pipeline
on development before selecting it. Compare against the original pipeline and
MiniLM, extend the blinded top-five pool for any new IDs, and review labels whose
previous uncertainty could be resolved by restored names. No held-out queries
have been opened. This is an evidence correction, not a post-test adaptation.
