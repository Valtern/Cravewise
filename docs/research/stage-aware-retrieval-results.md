# Complete-request recipe verification

19 October 2026. This continues PR35 on `experimental`, after the representation
and structured-attribute experiments. The deliverable is an implemented, optional
GPU retrieval path with offline inference, source evidence, safe fallback and
before-pagination integration. The normal CPU deployment retains MiniLM.

## Why change the approach

PR34 changed MiniLM's recipe representation, without improving useful precision.
PR35's heuristic added culinary attributes and ingredient relationships, but
11 of 30 inspected claims bound properties to the wrong ingredient. A literal
source quote did not establish the claim's meaning. These negative results remain
valid for those methods; neither tested a learned complete-request verifier.

The new prototype retains the original craving during retrieval and judges the
complete request against contextual recipe evidence during reranking. It never
turns a generated property, query plan or explanation into a recipe fact. Phase 1
continues to determine eligibility before either model sees a candidate.

## What the cited methods actually contribute

[Recipe-MPR](https://github.com/D3Mlab/Recipe-MPR), SIGIR 2023, supplies 500
human-curated five-option preference questions, hard negatives, reasoning labels
and annotated aspect spans. Its aspect baselines use gold spans; that parser is
unavailable for arbitrary cravings. Its monolithic GPT-3 baseline also performs
strongly. We adapt its emphasis on complete preference reasoning and hard
negatives, and test monolithic versus decomposed scoring rather than assuming
decomposition helps. Inspected revision: `6db37033ed6f2f6371933354369f6912cf85dbb8`.
The [paper](https://ssanner.github.io/papers/sigir23_recipempr.pdf) concerns
five-option hit@1, which is not catalog top-five usefulness.

[Stage-Aware Query Decomposition](https://arxiv.org/abs/2606.08577v2) distinguishes
first-stage retrieval from reranking. Full-query initial retrieval protects
candidate recall; grouped conditions can help later reasoning. Its numbered
MultiConIR grouping and natural-query SSRB decomposition differ. The inspected
[implementation](https://github.com/EIT-NLP/Query-Decompose), revision
`9691d35093653de742bebd1856d872fe4d180363`, includes adaptive pure-subquery and
original-plus-group fusion paths. Its benchmarks do not establish culinary gains.
We retain full-query retrieval and test decomposition only later in the pipeline.

## Working implementation

1. Run existing Phase 1 over the full candidate set, including explicit budget,
   restrictions, pantry, exclusions, browseability and scope.
2. Keep pinned MiniLM full-query retrieval. Add bounded original-query BM25 rescue
   from full source text and titles: dense 50, sparse 20 and title 10, with at most
   80 candidates sent to the small reranker. Fill unused head capacity with the
   next dense candidates; gains cannot all be attributed to sparse rescue.
   No subquery first-stage search.
3. Score that bounded head with
   [Qwen3-Reranker-0.6B](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B).
4. Verify its top 20 against the original craving using
   [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507).
   Four next-token classes distinguish complete, useful partial, weak topical
   and incompatible. Rank by expected compatibility grade, preserving stable ties.
   No recipe, answer or explanation is generated.
5. Preserve all remaining feasible IDs, then paginate through the existing API.

Both checkpoints and inference configuration are pinned. Provisioning explicitly
downloads and checks publisher hashes; request inference is offline and forbids
remote model code. Context bounds are 1,536 tokens for the small model and 2,048
for verification; only recipe evidence is shortened in the latter, preserving
the complete query and assistant suffix. Evidence includes title, servings,
canonical ingredient names, source measures, available source cuisine and method.
It excludes attribution/license footers, not cooking steps, up to 12,000 characters.

The API exposes ordering priorities, not calibrated satisfaction probabilities:
verified head 2–3, remaining coarse head 1–2, original dense tail 0. Raw cosine
remains separate. Model/policy and the source representation hash identify the
path. Existing query guards and cosine-based weak-match status remain unchanged.
No RAG, recipe generation, recipe edits, training or new customer data collection.

`SEMANTIC_VERIFIER_ENABLED=false` is the default. Missing model files, CUDA,
dependencies, invalid scorer output or an inference failure retain the full
MiniLM order. MiniLM failure retains Phase 1. A 32-entry bounded cache includes
query, feasible order, titles and source hashes; changed evidence or constraints
cannot reuse stale rankings. No request downloads weights or calls Colab.

## Development and rejected alternatives

The [protocol](stage-aware-retrieval-protocol.md) records each adaptation before
its corresponding run. Development exposure is disclosed; these are not repeated
independent tests. The initial 0.6B full-query scorer improved several cases but
still ranked pineapple chicken above pizza. Conservative punctuation grouping
rarely applied to ordinary short cravings.

A 4B query planner produced literal identity, a minimal dish head and attached
condition spans. Span validation preserved comparisons and negation; unsupported
OR or invalid plans fell back to the original query. Only 36 of 61 development
and acceptance requests produced accepted plans. Geometric conjunction scoring
fixed pizza identity in the disclosed example but regressed crispy glazed meat
to meatloaf. A source-verifier comparison then held the candidate set and model
constant, with and without that quoted plan. Runtime generation is therefore
not assumed necessary simply because decomposition is the initial research idea.

The primary source audit also caught a representation defect before confirmation:
some Japanese imports store `somen noodles` separately from `4束`. The initial
new evidence builder passed only the measure. Its correction preserves the
existing name alongside the verbatim measure; it adds no inferred attribute.
Original outputs are retained and the corrected pipeline is rerun on development.

## Complete development comparison

Twenty-four representative English intent groups, 281 distinct query/recipe
pairs and complete top-five coverage. Of these, 186 use frozen prior AI grades
for unchanged queries and underlying recipe fields; 91 receive rank-blinded
Flash assessments; four additional corrected-evidence pairs receive disclosed
unblinded primary source review. Restoring existing names changes rendering,
not recipe facts. Original observations remain available.

| Method | Useful P@5 | Full-match P@5 | Pooled nDCG@5 |
| --- | ---: | ---: | ---: |
| Current MiniLM | 20.00% | 4.17% | 0.4585 |
| Small full-query reranker, dense 50 | 27.50% | 9.17% | 0.6799 |
| Small full-query reranker, expanded head | 27.50% | 9.17% | 0.6651 |
| Source verifier, original evidence | 38.33% | 14.17% | 0.7983 |
| Same verifier plus quoted query plan | 40.00% | 14.17% | 0.7948 |
| Selected verifier, corrected ingredient evidence | **39.17%** | **11.67%** | **0.7762** |

The selected method gains **19.17 points useful precision**, paired intent
bootstrap 95% interval **[7.50, 30.83]**, and **7.50 points full precision**
**[2.50, 13.33]**. Pooled nDCG gains **0.3177 [0.2018, 0.4337]**. Useful precision
improves in 13 groups, worsens in two and ties in nine. Higher pooled nDCG does
not mean most recommendations satisfy the craving: fewer than two of five are
useful on average, and most are partial matches.

The correction restores names in 719 of 884 rendered recipe documents. It
slightly improves useful precision versus original source verification but
reduces full precision; this is retained as a fidelity correction rather than
selecting the best-looking formatting result. The controlled plan comparison
adds 1.67 points useful precision, no full-match gain and no nDCG gain, while
requiring generation and accepting only 36 of 61 plans. Select the simpler
full-request classifier. This is not evidence that every decomposition method
is ineffective.

Twenty-one shared calibration pairs agree on usefulness in 21/21 cases, exact
grade in 17/21 and full-match status in 18/21. Frozen grades are retained rather
than silently replacing them with more generous grades. If every newly assessed
grade 3 is capped at 2, the selected full precision falls to 8.33% versus 4.17%;
full-match gains are sensitive to grader standards. If all four primary-only
additions are set to zero, selected useful precision remains 36.67% versus 20%.
These checks assess sensitivity, not human correctness.

Selection was committed as `61312db` before the prior held-out query file was
opened. It freezes code hashes, checkpoints, prompts, context/batch limits,
candidate bounds and the full-query decision. No test-time model alternatives
or post-test ranking changes are permitted. The consumed held-out queries must
not be reused as a fresh test set for later iterations.

## Frozen held-out confirmation

The original held-out file was opened after selection. Its 24 intent groups
contribute 48 English paraphrases and six CJK guard cases; primary relevance
evaluation uses the first guard-free English request per group. All 210 distinct
baseline/selected top-five pairs receive new system-blinded Flash grades, with
no unjudged top-five positions. The other English paraphrases validate execution,
not additional independently labeled query groups. No ranking was tuned afterward.

| Method | Useful P@5 | Full-match P@5 | Pooled nDCG@5 |
| --- | ---: | ---: | ---: |
| Current MiniLM | 15.83% | 6.67% | 0.3562 |
| Frozen complete-request verifier | **37.50%** | **16.67%** | **0.8100** |

Useful precision gains **21.67 points [13.33, 30.00]**; full precision gains
**10.00 points [3.33, 18.33]**; nDCG gains **0.4538 [0.3233, 0.5827]**.
Intervals are paired 5,000-draw intent-group bootstraps, conditional on AI grades.
Useful precision improves in 18 groups, worsens in one and ties in five.

The more practical coverage check also improves. At least one useful recipe
appears for **22/24 cravings versus 13/24**, and at least one full match for
**14/24 versus 6/24**. First-place usefulness rises from **8/24 to 14/24**.
On development, corresponding useful-query coverage is 16/24 to 18/24 and
full-query coverage 5/24 to 11/24. Thus the gains include newly served intents,
not simply more similar choices for already easy queries. These remain AI
judgments within the same public catalog, not a human preference study or a
test on unseen recipe sources.

Eight fixed development calibration pairs are assessed in both grading waves.
Across their 16 correlated observations, usefulness agrees with frozen grades
16/16, exact grade 11/16 and full-match status 14/16. Grader noise around weak
versus incompatible and partial versus complete remains material. Some auxiliary
`identity` tags describe the exact dish variant rather than the central food;
they conflict with otherwise coherent partial-match grades. They are **not a
validated identity-error rate**. A strict sensitivity downgrading every positive
with a non-yes tag still gives useful precision 10.83% to 30.00%, with unchanged
full precision. This is a conservative variant interpretation, not new gold labels.

The primary unblinded source audit retains eight mixed successes/failures with
15 verified quotes. Applying only downward source-review grade caps gives
37.50% useful and 15.83% full precision versus 15.83% / 6.67% baseline. Original
blinded grades are preserved separately; source review never upgrades a score.
Quote matching establishes provenance, not semantic correctness or human validity.

The candidate funnel retains all baseline top-five recipes in the coarse head,
but one of the 19 useful baseline cards falls outside the verifier's top 20.
Eleven useful selected cards lie outside the original dense 50. Broader candidate
access and stronger complete-source reasoning both matter; neither eliminates
candidate-filtering or interpretation errors. This does not isolate BM25 from
dense head filling as a causal gain.

Several supporting CLI responses needed formatting or stream-error recovery.
Only complete JSON objects with every expected unique ID and a valid grade were
accepted. For two stream-error batches, repeated complete payloads agree on
every grade; the earliest complete observation is retained. No missing labels
were inferred and no command permissions were bypassed. Inputs, validated
observations, transport-recovery metadata and calibration are retained.

## What the recommendations actually do

| Craving | Result and source check |
| --- | --- |
| Cold Korean noodles in tangy chilled broth | Mulnaengmyeon replaces Japanese beef noodle soup. Its method explicitly pours chilled broth over cold noodles, with dongchimi and vinegar. A real serving-temperature improvement. |
| Toasted bread with fresh tomatoes, herbs and olive oil | Bruschetta replaces a cheddar sandwich. Toast, fresh tomatoes, basil and olive oil are present; crunch/juiciness are ordinary culinary inferences. |
| Tender chicken simmered with aromatic spices | Chicken Paprikash provides paprika/garlic broth, a 45–60-minute simmer and a fork-tenderness check. |
| Crispy meat with sweet/tangy coating | Guobaorou replaces cocoa-spiced beef on development. The method explicitly fries until crispy and makes sauce cling to the pork. |
| Pineapple pizza with less cheese | Pizza identity improves over pineapple chicken, but Wholemeal Pizza has no pineapple and lists about 160 g cheese per serving. The compound craving remains unsatisfied. |
| Crispy chicken with creamy sauce | Cheddar-Crusted Chicken uses mayonnaise as a pre-bake coating, not a served creamy sauce. The old component-binding problem is still visible. |
| Hot ramen or Chinese beef noodles in broth | Dry stir-fried somen and drained oil-splashed noodles can outrank soup. This is a serious remaining dish-form/component failure. |
| Pasta with shrimp, garlic and white wine sauce | Shrimp Fettuccine Alfredo preserves shrimp/pasta/garlic but lacks wine. It is a partial match, not full satisfaction. |

The source-name correction also regresses the first pork/fruit result from
pork chops in warm cherry sauce to Hoisin Pork Belly, which lacks cooked fruit.
Roasted vegetables can still become a stovetop stew, and brothy vegetable soup
can become a purée. The complete examples and per-condition supported/missing
checks are in `source-audit.json` and `confirmation-source-audit.json`.

## Decision

This is materially more promising than PR34/35's failed representation and
attribute heuristics: it implements a working retrieval path and clears the
numerical development and confirmation gates, including conservative checks.
The identity-assurance gate is not certified by ambiguous grader tags, and source
inspection still finds repeated dish-form and component errors. **Recommend a
controlled GPU trial with independent human review; do not make it the production
default from these AI results.** The normal CPU service keeps MiniLM, with the
optional path available for explicit provisioning and evaluation. Most individual
top-five positions still do not completely satisfy the craving. No quality claim
is made for restrictive budgets/pantries or CJK inference beyond preserving Phase 1.

## Evidence boundaries

Catalog evaluation uses the frozen expanded 888-active-record snapshot, with
884 browseable candidates and 442 meals, through the real Phase 1 code. Report
first guard-free English request per intent so unsupported restriction/CJK paths
are not presented as live semantic retrieval. Other paraphrases and seven
disclosed acceptance cases are diagnostic, not extra independent intent groups.

Pool every compared top five and require complete relevance-label coverage.
Unjudged recipes are never assigned grade zero. Useful P@5 counts grades 2–3;
full-match P@5 counts 3. nDCG uses the common pooled ideal, not an exhaustive
catalog relevance census. Uncertainty resamples intent groups, conditional on
the labels. This differs from PR34/35's original-catalog, judged-pool metrics;
their 24.31% precision is not a directly comparable baseline for this experiment.

Supporting Flash audits see source text and the complete craving with systems,
ranks and scores hidden. Reused frozen AI judgments require unchanged query and
underlying source recipe fields. The name/measure correction changes presentation;
its new pairs and source-sensitive failures are audited separately. Calibration
checks assess grader consistency, not human validity.
Primary Codex audits own critical source interpretation and final decisions.
All catalog labels remain AI assessments; neither model agreement nor matching
quotes establish independent human validation.

## External human-curated diagnostic

Fifty Recipe-MPR questions were selected by query hash before scoring, without
training. MiniLM gets 42% hit@1, the small full-query reranker 64%, the 4B verifier
82%, and the verifier plus quoted plan 84%. The last difference is one question.
This supports a learned reasoning capability; it does not establish catalog
P@5, prove an advantage for decomposition, or exclude pretraining contamination.
The public inputs, answers, predictions, source revision and license are retained.

## Operating and deployment boundary

Development inference ran on the requested Colab A100-SXM4-80GB through WSL.
Colab is batch research infrastructure, not a customer-serving endpoint. Model
outputs and manifests are retained locally before runtime release. The existing
CPU service does not install Torch or these checkpoints and is not silently
switched to a 4B model. A GPU pilot needs a provisioned service and independent
human review of representative top-five results before broad deployment.

The frozen confirmation scored 48 English requests and preserved six CJK guard
cases. It recorded 2.06 seconds median / 2.40 seconds p95 for ranking on the A100,
with 10.04 GiB peak allocated GPU memory. This excludes model provisioning, cold
load, Phase 1 and network/client time and is not a production concurrency test.
None of 3,840 coarse documents or 960 verified documents exceeded their token
budgets in this run. The source-hash proof matches the frozen selection; text
transport normalizes Windows line endings to LF.

All 48 complete held-out MiniLM orders reproduce through the production scorer
and real Phase 1; all six guards reproduce. The 918 backend tests include 162
recorded GPU-order replays, source-boundary, malformed output, cache invalidation,
feasibility and pagination regressions. An in-memory removal of the membership
guard is detected by the duplicate-ID test; production files were not modified.
Flutter analysis / 176 client tests and 92 Android release checks also pass.

Seven read-only compatibility checks against the default development service
pass: health, 884 browseable / 442 meal counts, semantic ordering, final-page
consistency and zero-budget exclusion with and without a craving. These exercise
the normal CPU path, not live GPU deployment. The external Word milestone is
appended as page 60; all previous 59 pages are text- and pixel-identical at 96 dpi,
and all prior document XML bytes and 16 other ZIP parts are preserved. The new
page was visually inspected after Word PDF rendering.

Final global Colab checks report no active sessions, zero active assignments and
0.00 compute units/hour. The CLI-reported balance changes from 344.20 to 340.11
units across the research runs. No A100 serving session or model campaign remains
active. Development continues on `experimental` through the existing PR35; merging
and release publication remain with the user. Final-head CI links are on that PR.

Reproduction, model hashes and artifact inventory are in the
[research package](../../backend/research/stage_aware/README.md). No significant
functionality was removed in this development stage.
