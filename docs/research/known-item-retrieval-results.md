# Synthetic known item retrieval results

19 October 2026. The frozen optional GPU pipeline substantially improves
rediscovery of source recipes on this benchmark: **Recall@5 rises from 76.04%
to 92.19%** over 192 final cravings. The paired gain is 16.15 percentage points,
with recipe-bootstrap 95% interval [8.85, 23.96]. The 70–80% known-item goal is
exceeded overall and for vague descriptions alone. This establishes better
source rediscovery under this generation policy, not 92% recommendation accuracy
or proof that arbitrary multi-condition cravings are understood.

The deliverable is an implemented benchmark and retained observations. Ranking
models, serving prompts, catalog, Phase 1 behavior and default MiniLM deployment
are unchanged. The GPU path remains opt-in pending independent human validation.

## Design and separation

The [protocol](known-item-retrieval-protocol.md) specifies deterministic uniform
SHA256-priority sampling of 120 distinct recipes from the frozen 884-item Phase 1
eligible catalog. Allocation is recipe-disjoint: 24 recipes / 48 development
queries, then 96 recipes / 192 final queries. Both systems search **all 884**
eligible recipes in their authoritative order, with scope `all`, no budget,
pantry, restrictions or exclusions. Results retain complete rankings before
pagination. They do not search only the sampled recipes.

Gemini 3.8 Flash High, through the installed `agy` CLI with normal sandbox and
permission review, produced a short vague craving and a longer description for
each recipe. The generator saw source evidence but no retrieval results or
system identities. Named dishes were forbidden; ordinary ingredient words were
allowed. Each long query retains the short query's culinary core. All accepted
vague descriptions have two condition annotations; the final complex variants
have four (8 queries) or five (88). These annotations sometimes overlap and are
not independently validated logical conditions.

A three-recipe / six-query style pilot was rejected before retrieval for formal
wording. The conversational policy was then frozen and all 120 sampled recipes
retained, yielding 240 accepted queries. Original provider responses and pilot
are preserved. Caller validation was corrected to allow genuine three-letter
quotes such as `egg`, restore whitespace in line-wrapped source quotations, and
allow the generic main-ingredient title `Crayfish`. None of these repairs changes
accepted query wording. The prespecified Crayfish exclusion is reported below.

Development instrumented validity and alternative-answer diagnostics. The final
query bytes, source audit and hash plan were committed in `59b5424` **before final
rankings**. A recorded lint-only helper amendment changes no query or analysis
policy. Eighteen frozen Python hashes match. There was one final scoring run:
a failed high-memory A100 allocation occurred before inference, followed by the
same-input standard-memory A100 retry. No final-result tuning, resampling or
alternative-model search followed. The final set is now consumed.

## Systems and research interpretation

MiniLM is the actual production encoder/scorer and full Phase 1 ordering. The
comparison reuses the previously frozen GPU policy from
[PR #35's study](stage-aware-retrieval-results.md): original-query dense top 50,
bounded BM25 body/title candidates and dense fill to 80; Qwen3-Reranker-0.6B;
then Qwen3-4B original-query source verification of 20, with a stable feasible
tail. Origin IDs, source-condition annotations and split labels are evaluation
metadata only. Inference generates neither recipes nor answers.

[Recipe-MPR](https://github.com/D3Mlab/Recipe-MPR) motivates checking multiple
preferences rather than topic similarity. [Stage-Aware Query Decomposition](https://arxiv.org/abs/2606.08577)
and its [implementation](https://github.com/EIT-NLP/Query-Decompose) motivate
separating candidate coverage from final ordering. This benchmark evaluates the
existing selected policy; it adds no runtime decomposition. The previous study
already found little benefit from planning on top of original-query verification.

Source-conditioned generation makes an answer likely to exist and share source
language. [Rahmani et al.'s SIGIR 2024 synthetic test-collection study](https://bhaskar-mitra.github.io/files/3626772.3657942.pdf)
also cautions that origin-only labels and generated queries can diverge from
human relevance evaluation. We therefore report origin recall separately from
source fidelity and alternative-recipe judgments.

## Final measurements

Recall@k is the fraction whose single originating recipe occurs within k.
MRR averages reciprocal origin rank over the complete 884-item list. Confidence
intervals resample recipes, retaining the correlated pair of queries together
(5,000 replicates, seed 20261019).

| Metric | MiniLM | Frozen GPU policy |
| --- | ---: | ---: |
| Recall@1 | 50.00% (96/192) | 75.52% (145/192) |
| Recall@5 | 76.04% (146/192) | 92.19% (177/192) |
| Recall@10 | 81.25% (156/192) | 96.35% (185/192) |
| Full-list MRR | 0.6122 | 0.8332 |
| Mean / median rank | 12.64 / 1.5 | 3.66 / 1 |
| 90th percentile rank | 28 | 3.9 |

Recall@5 intervals are [67.71%, 83.85%] and [87.50%, 96.35%]. The paired
two-sided recipe sign-flip Monte Carlo p is approximately 0.0002, the resolution
of this 5,000-draw test. MRR gain is 0.2210 [0.1510, 0.2906]. These quantify
uncertainty conditional on this synthetic query policy and catalog, not human
recommendation usefulness. Development Recall@5 was 79.17% → 97.92% over 48
queries; it is not pooled into the final result.

| Query kind | Queries | MiniLM R@5 | GPU R@5 | MiniLM / GPU MRR |
| --- | ---: | ---: | ---: | ---: |
| Vague | 96 | 69.79% | 86.46% | 0.5302 / 0.7209 |
| Complex | 96 | 82.29% | 97.92% | 0.6941 / 0.9455 |

MiniLM's overall point estimate already meets the 70–80% goal, while its vague
subset is just below 70%. More detailed variants improve Recall@5 by 12.50
points for MiniLM [6.25, 19.79] and 11.46 for GPU [5.21, 17.71]. Additional
specificity helps distinguish an origin here. This **does not isolate a complexity
penalty** or establish reliable conjunction, negation or comparative reasoning.
Mean lengths are 11.44 and 22.42 words; some longer descriptions sound technical
or redundant. Six-word contiguous body-copy flags occur in 0 vague and 2 complex
queries. The set omits negative/OR preferences, relative cheese or sourness,
non-English requests and desired recipes absent from the catalog.

| Existing catalog category | Recipes / queries | MiniLM R@5 | GPU R@5 |
| --- | ---: | ---: | ---: |
| Main | 44 / 88 | 71.59% | 92.05% |
| Side | 24 / 48 | 83.33% | 91.67% |
| Dessert | 14 / 28 | 78.57% | 96.43% |
| Component | 6 / 12 | 75.00% | 100.00% |
| Breakfast | 5 / 10 | 60.00% | 70.00% |
| Beverage | 2 / 4 | 100.00% | 100.00% |
| Snack | 1 / 2 | 100.00% | 100.00% |

Categories come from the earlier AI catalog review. Small cells are exploratory:
breakfast top-one actually drops 50% → 40%, and MRR slightly drops 0.5685 →
0.5631 despite better R@5. By source, MiniLM/GPU R@5 is BasedCooking
81.25/93.75%, Hansik 83.33/83.33%, HowToCook 62.50/93.75%, MAFF
66.67/100%, NHLBI 85/95%, USDA 75/81.25%, Wikibooks 72.41/96.55%.
No broad cuisine-specific superiority is inferred from these small subgroups.

The prespecified removal of both generic-title Crayfish descriptions leaves
190 queries: R@5 75.79% → 92.11%; MRR 0.6081 → 0.8314. The primary denominator
remains 192.

## Coverage and ranking failures

| Origin rank bucket | MiniLM queries | GPU queries |
| --- | ---: | ---: |
| 1 | 96 | 145 |
| 2–5 | 50 | 32 |
| 6–10 | 10 | 8 |
| 11–20 | 13 | 5 |
| 21–80 | 13 | 1 |
| Above 80 | 10 | 1 |

Original dense top-50 origin coverage is 178/192 (92.71%); the expanded 80
contains 191 (99.48%), and verifier top-20 contains 190 (98.96%). Of 15 final
GPU origin misses at five, **one is candidate coverage, one coarse top-20
selection, and 13 final ordering**; there are no guards or fallbacks. Thirteen
of 14 origins outside dense top-50 reach the expanded head. This is not an
ablation attributing every recovery to BM25: dense fill also differs.

The sole coverage miss is `r744-vague`, “hot and thick soup”, generated from
Smokin' Powerhouse Chili (MiniLM 309 → GPU 318). Many soups can satisfy those
words; soup/chili form is also uncertain. The coarse-stage miss is vague hot
noodles with mixed vegetables, originating from Pasta Primavera (17 → 25).
Stage loss is diagnostic for origin rediscovery, not automatic evidence of an
unhelpful top five.

## Source fidelity and useful alternatives

The primary Codex source audit inspected a fixed hash-selected 12 final recipes /
24 queries **before rankings**: 20 directly supported, four requiring ordinary
culinary inference; 19 realistic without qualification and five qualified.
The four inferences concern pancake form and buttery flavor, whose intensity
does not follow from butter presence alone. This small AI audit is independent
of the Gemini generator, not independent human validation or a catalog-wide
fidelity estimate. Development also audited 24 queries separately.

A second diagnostic selected six misses of each query kind where either system
missed the origin at five. The primary graded 29 deduplicated source/top-one
cards across 12 queries before revealing system, rank or origin mapping.
Some origins were recognizable from the earlier audit. GPU top-one was judged
useful in 9/12 and complete in 7/12; MiniLM in 1/12 and 1/12. **These selected
failure cases cannot estimate overall precision**, and do not label every top-five
result. Quotes, reasons and mapping are retained separately.

Concrete cases expose both progress and unresolved relationships:

- Oats and golden syrup, with the complex variant adding butter, golden baking
  and rectangular pieces: GPU retrieves **Flapjacks** first. MiniLM retrieves
  Overnight Oats, which omits syrup and the baking method.
- Chicken thighs with vegetables, rice cakes and red chili paste: GPU ranks
  **Dakgalbi** first; MiniLM's Chicken Stir-Fry with Rice lacks rice cakes/paste.
- “Deep fried chicken” permits several answers. GPU first returns **Rosemary
  Balsamic Chicken Wings**, which explicitly deep-fries chicken, rather than
  the Honey BBQ Hot Wings origin. That alternative is fully valid under this
  broad query. In development, baked brown rice similarly returns a valid
  **Brown Rice Pilaf** above its Spanish Rice origin (origin rank 12 → 6).
- Ground beef **baked in the oven**, garlic salt/onion powder and a thick light-red
  **top coating** should find **Meatloaf** (origin 16 → 9). GPU first returns
  **Red Sauce (Ragu all'Italiana)**, made from chunked roast simmered in a pot.
  This is a clear method, ingredient-form and relationship failure.
- Glutinous rice **with black beans** regresses: **Ogokbap** drops from rank
  1 to 10, while GPU first returns **Steamed Sweet Rice**, which lacks black beans.
- The chili example's complex “soup” variant prompted an additional food-form
  qualification during this post-test audit. The original query and denominator
  remain intact; the small pre-test audit missed this uncertainty.

## Verification, cost and decision

All 240 full MiniLM orders reproduce through the actual production API ranking
and Phase 1 before pagination. Tests replay all 240 new A100 orders through the
real optional serving policy, including sparse expansion, scorer inputs and
the complete stable tail. All three metric objects reproduce to absolute
tolerance 1e-12; IDs, order and structure are exact. The artifact manifest and
18 final source hashes verify. The full backend suite passes **1,173 tests**
(one existing Starlette deprecation); Ruff, Flutter analysis/**176 tests**, and
**92 Android safety checks** pass. This benchmark adds no serving dependencies,
database migration or runtime behavior.

Final A100-SXM4-40GB median/p95 ranking time is **2.00/2.39 seconds**, peak
allocated GPU memory **10.06 GiB**. No 15,360 coarse or 3,840 verified documents
were truncated. These are batch observations, not a production concurrency or
CPU/GPU cost comparison. Development used A100-80GB. Account balance moved
340.11 → 338.96 units over this work; final session/assignment checks show
**zero active runtimes and 0.00 units/hour**. No persistent GPU is required to
reproduce metrics or policy replays.

The result supports a controlled human-reviewed GPU trial, not default promotion.
The strongest next step is a small, frozen set of human-written cravings with
blinded judgments over pooled top-five candidates, allowing multiple valid dishes.
Include counterfactual sauce/protein attachment, soup/dry form, cooking method,
negation and comparisons. Those cases directly test the failures still observed.
Keep default MiniLM while collecting that evidence; merging this benchmark and
issuing the authorized maintenance release does not activate GPU serving.

Artifacts and exact commands: [benchmark package](../../backend/research/known_item/README.md).
Machine-readable evidence: `final-metrics.json.gz`, `final-output.json.gz`,
`final-validity-audit.json`, `alternative-{audit,summary}.json`,
`final-freeze.json`, `artifact-manifest.json`, `verification.json`,
`compute-closure.json` and `word-history-verification.json` in that package.
