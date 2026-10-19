# Synthetic known item retrieval protocol

19 October 2026. Research only, on `experimental`, after PR35 was merged by the
owner. Serving models, prompts, source evidence and Phase 1 remain unchanged.
The previous held-out relevance set is consumed; it is not a test set here.

## Question and limits

Can MiniLM and the frozen `source-verified-top20-v1` pipeline rediscover a recipe
from a source-grounded, unnamed craving? This is single-origin known-item recall,
not general recommendation accuracy. Many other recipes may satisfy the craving.
No training, model sweep or performance-based query selection is permitted.

Recipe-MPR tests full preference satisfaction among five curated candidates;
its gold aspect annotations are not a live parser. Stage-Aware Query
Decomposition distinguishes initial coverage from later reasoning. The existing
implementation already reflects those lessons; this benchmark diagnoses that
implementation rather than introducing another decomposition variant.

[Rahmani et al., SIGIR 2024](https://bhaskar-mitra.github.io/files/3626772.3657942.pdf)
find synthetic test queries can preserve system ordering, but their sparse
origin-only judgments give poor agreement with human evaluation and synthetic
collections can be easier than real queries. Therefore origin recall will be
reported explicitly alongside a small validity/alternative-recipe audit.
[InPars](https://arxiv.org/abs/2202.05144) uses document-conditioned synthetic
queries for training; we adopt source-conditioned generation only, with no
fine-tuning or assumption that its training results validate our benchmark.

## Sampling and query generation

- Public frozen catalog: `research/asian_catalog/catalog_expanded.json.gz`,
  captured 19 October 2026. Real production Phase 1 with `recipe_scope=all`,
  `budget=None`, no pantry, restrictions or exclusions defines the 884-item frame.
  Both systems search that complete identical frame. Components and desserts are
  intentionally included. This does not establish constrained-search accuracy.
- Select 120 distinct IDs by sorting SHA256(seed + sample namespace + ID), then
  independently hash-sort those IDs to allocate 24 development and 96 final
  recipes. Seed `cravewise-known-item-20261019-v1`; no outcome-based resampling.
  All descriptions of one recipe stay in its split. This is a recipe-disjoint
  instrumentation/validity split, not an unseen-document training split.
- Gemini 3.8 Flash High via installed `agy`, normal permissions, generates two
  conversational English cravings per recipe. Vague: 7–22 words, 1–2 conditions.
  Complex: 16–42 words, 3–5 conditions, retaining the vague core. Ingredients,
  methods and source-explicit texture/temperature/taste can supply conditions.
  No named identities, title/instruction copying, invented properties,
  unsupported comparisons, dietary exclusions or recipe-generation requests.
- Each condition has an exact supporting source quote. Mechanical validation
  checks quotes, title leakage, guards, core retention, IDs and completeness.
  Quotes establish provenance, not semantic correctness; a separate audit checks
  culinary binding and plausible realism. Record all failures/corrections.
- Development can correct generation/instrumentation problems. Final generation
  uses the frozen policy and no retrieval feedback. Retain first complete valid
  responses; any bounded repair addresses a recorded schema/fidelity defect,
  never a poor retrieval result. Preserve the original observation and reason.

## Separation and execution

Commit the sample, protocol, evaluation code and generator before generation.
Inspect development generation and ranking first. Freeze source/model hashes,
final query artifact, and analysis code before opening final rankings. Primary
analysis includes every final query; any audit-clean subset is secondary and
cannot silently replace it. No post-final changes to ranking or query wording.
The generator receives recipe evidence only, never system identities or ranks.

MiniLM uses its pinned ONNX model, vector index, actual production scorer,
six-decimal ties and Phase 1 order. The GPU system uses the identical MiniLM
order and frozen source representation: expanded head at most 80, small reranker,
top 20 complete-source verifier, complete feasible tail. Record source rank at
each stage, guards/fallbacks, timing and truncation. Heavy inference runs on a
Colab A100 through WSL, with automatic VM release and final global session/usage
checks. Do not start model alternatives or retain idle GPU sessions.

## Prespecified analysis

Primary endpoint: paired difference in final known-item Recall@5. Also report
Recall@1/10, full-list MRR, mean/median/p90 source rank and rank buckets. One
origin means Recall@k equals hit rate. Give counts and uncertainty; compare the
point estimate and interval with the aspirational 70–80% Recall@5 range.

Use 5,000 seeded paired bootstrap draws with the **recipe** as the resampling
unit; its two descriptions are correlated. A two-sided recipe sign-flip test
supports the primary paired comparison. Secondary endpoints are descriptive,
with no multiplicity-adjusted significance claims. Analyze vague/complex changes
within recipe; more conditions also add specificity and words, so this cannot
isolate a causal penalty from complexity alone. Report existing quality-review
food categories and source groups without pretending small cells are definitive.

Partition GPU source misses into absence from head80, loss before verifier20,
or final verifier ordering; include guarded/fallback rows in the denominator.
Candidate ceilings do not identify which unseen recipes would be good answers.
Inspect lexical overlap and source fidelity before attributing results to
understanding; the two systems also differ in context access and model size.

Audit a hash-selected 12 final recipes (both descriptions), independent of rank,
for query realism/fidelity. The primary Codex agent is independent of Gemini's
generation, but this is still AI review, not human validation. Additionally
inspect a small, explicitly diagnostic set of source misses and top alternatives
from both systems, with system/rank identities hidden during assessment where
practical. Do not extrapolate that selected sample into global recommendation
precision or silently count all non-origin recipes as wrong. Report binding,
form, ambiguity and catalog issues, concrete successes and failures, limitations,
and the strongest next useful recommendation-quality experiment.

No significant functionality was removed in this development stage.

## Development generation revision before any ranking

The first three-recipe pilot produced complete quoted outputs but overly formal
specifications (for example, a pastry shell requesting solid vegetable
shortening). Retain that observation as a rejected development style pilot.
Version two explicitly asks for conversational paraphrases and salient foods,
avoiding technical ingredient grades and formal preparation phrasing. A first
six-recipe source audit finds all twelve descriptions grounded, with some
remaining recipe-specification style. Use this version for both complete
development and final generation, in bounded six-recipe batches. No retrieval
results inform that revision, and no sampled recipe is removed or replaced.

Development validation initially rejected exact three-letter ingredient quotes
such as `egg` and `oil` because the caller imposed an arbitrary four-character
minimum. A failing regression test demonstrated the defect; the minimum is now
three. Revalidate the original complete responses unchanged rather than generate
new queries. This is an instrumentation correction, not a source-fidelity failure
or outcome-based data selection. Some technical wording and redundant conditions
remain; retain and audit those limitations rather than imply all generated
descriptions represent real user demand.

One complete development observation copied a wrapped source sentence with its
newlines collapsed. The mechanical repair restores **only whitespace** from the
unique exact source-word match, records original and restored quotes, and leaves
the craving untouched. A regression test rejects word substitutions. No failed
retrieval result has been used to repair or select a query. Provider generation
is stochastic; frozen accepted responses are authoritative for exact benchmark
reproduction, while model IDs and prompts permit new sampled generations.

Before final inference, the title filter also encountered the single generic
main-ingredient title `Crayfish`. Permit that ordinary food word consistently
with the existing `chicken`/`fish` allowance; a regression test retains named-dish
leak rejection. No query wording changes. Disclose this exception and report a
secondary summary excluding its two descriptions, because literal ingredient
identity and recipe identity coincide in that case. The source-verifier serving
code is unchanged throughout.
