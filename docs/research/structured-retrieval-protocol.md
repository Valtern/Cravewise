# Structured culinary retrieval protocol

19 October 2026. Research on existing `experimental`, starting 1d8e6e0;
PR34 was already merged before this request. The user authorizes autonomous
research, bounded Flash CLI support and evidence-conditional implementation.

## Question and literature-driven design

Does explicitly relating ingredients, cooking actions and final dish attributes,
then checking requested facets together, improve complex craving relevance?
This differs from shortening/concatenating text or replacing its embedding.
Keep current MiniLM, Phase 1 membership and historical artifacts fixed.

RISeC and recipe flow graphs motivate action-patient relations and explicit
intermediate states. Ingredient-action search provides an empirical relation
versus bag-of-words precedent. Aspect-fusion research motivates decomposing
queries before scoring, but neither its synthetic reviews nor extraction F1
establish CraveWise relevance. Record verified primary references in results.

Implement a bounded transparent extractor first, without new dependencies or
runtime model calls. Facts bind dimension/value, patient, procedural role and
verbatim source span. Preserve explicit negation and uncertainty. Final serving
temperature is distinct from washing, storage and heating water; a technique
must apply to the requested ingredient; texture of a sauce/garnish is not
automatically texture of the main ingredient. Missing evidence is unknown, not
negative. Preserve source recipe data and mandatory ingredient feasibility.

Use a fixed general culinary vocabulary and explicit clause/argument patterns,
not query IDs or relevance grades. This scope cannot fully resolve zero anaphora,
arbitrary implied sensory properties, OR preferences or unsupported languages;
abstain/fall back and measure these limits. Generic adversarial relation fixtures
test the semantic contract independently of our current craving wording.

## Three comparisons, no parameter grid

1. Current evidence-v1 raw MiniLM cosine baseline.
2. Flat attributes: same controlled vocabulary, query facets and combination
   rule, but recipe matches may occur anywhere without patient/role binding.
3. Relational attributes: require compatible patient/role and explicit evidence.

A relation score is mean facet evidence: supported +1, explicit contradiction -1,
unknown 0. Add 0.20 times that score to raw cosine. The coefficient is fixed
before scoring; do not tune a sweep. Keep full eligible IDs and stable Phase 1
ties. Report all-facets-supported diagnostic separately; it is **not** a relevance
label or proof that unparsed parts of the craving are satisfied. Query facets
must be source spans; negation scopes stay explicit. Serving guards remain
unchanged in this initial research comparison.

## Evidence and gates

Reuse prior 1,421 blinded AI judgments / 54 development queries / 24 groups on
the original 698 browseable recipes for a matched judged-pool screen. Report
nDCG@5, useful P@5, full-match P@5, MRR@10 and group bootstrap intervals, plus
unjudged full-ranking coverage/precision bounds. Never treat unjudged as negative.
Old labels are not independent human validation or extraction gold.

Require at least +0.03 absolute nDCG and +0.04 useful P@5, without English
precision regression, to justify a frozen held-out confirmation. Also require
relation-aware improvement over the flat ablation and passing extraction
adversarial tests: a keyword-only gain does not establish relational reasoning.
Inspect per-facet/role errors and representative successes/failures, not just rank
changes. If the screen fails, preserve the held-out split and document rejection.
No post-hoc retuning from relevance examples in this completed comparison.

If promising, freeze all extractor/query/ranker code and inputs before opening
held-out material. Confirm baseline versus the single chosen system on expanded
884-recipe Phase 1 scope with new system-blind AI judgments; identify them as AI,
not human validation. No deployment follows development scores alone. Keep
independent human validation explicitly separate and do not invent it.

Audit expanded-catalog coverage and errors across publishers, dishes, proteins,
methods, flavors, textures, temperatures and cuisines. Bounded Antigravity
`gemini-3.8-flash-high` may inspect public recipe/synthetic evidence only, with
normal permissions, no tools, no private source/customer data, no held-out
queries/rankings/labels and no recursive delegation. Codex owns critical review.
If CLI access/quota prevents support, continue locally rather than blocking.

## Delivery and reproduction

Keep research in `backend/research/structured_retrieval`, tests in `backend/tests`,
and derived artifacts hash-bound to source snapshots/code/runtime. Intermediate
CLI logs/caches stay outside Git. From `backend`:

```powershell
.venv/Scripts/python -m research.structured_retrieval.experiment --output research/structured_retrieval
.venv/Scripts/python -m pytest tests/test_structured_retrieval.py
.venv/Scripts/ruff check .
.venv/Scripts/ruff format --check .
```

If serving changes are supported, integrate only after Phase 1 and before
pagination, with stale-index/unsupported-query fallback. Otherwise retain serving.
Run relevant regressions/CI/development checks, commit/push and prepare a new
unmerged PR. Append one concise development Word entry preserving all history.
No main merge or release publication is authorized.
