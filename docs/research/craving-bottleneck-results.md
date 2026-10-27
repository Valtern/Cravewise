# Why complete cravings still fail

27 October 2026. **Keep production MiniLM. Do not repeat the same distillation
experiment.** The next useful investment is an independently adjudicated
answerability and component-relation evaluation, followed by a targeted method
only where that evaluation identifies recoverable ranking error.

This investigation produced working offline accounting tools, a frozen
contrastive CPU experiment, a public source-evidence audit with Antigravity, and
an actual Phase 1 scope replay. It did **not** demonstrate a deployable retrieval
improvement. All old rankings, grades, catalog records and serving behavior remain
unchanged. No GPU, live database, study export, deployment or training was used.

## Evidence map

The comparisons answer different questions and must not be pooled:

| Existing experiment | What it establishes | What it does not establish |
|---|---|---|
| Phase 2 source-property proxy | Dense matching beats lexical/Phase 1 order on that fixture | Human full-craving satisfaction |
| E5/BGE/BM25/fusion and representation studies | Those configurations did not clear their useful-precision gates | Every compact model or representation is ineffective |
| Structured culinary heuristic | Wrong component binding despite exact quotes; 11/30 inspected named-patient claims wrong | A learned, independently validated relation representation cannot work |
| Frozen MiniLM + Qwen pipeline | Better source-recipe rediscovery; several real source improvements | Reliable conjunction, comparative preference or serving-state correctness |
| Known-item final benchmark | MiniLM/Qwen origin R@5 146/192 and 177/192 | The other recipes are irrelevant; arbitrary cravings have an answer |
| Human study | Seven original pairs descriptively favor GPU selected matches; source-language and scope issues occur | Population accuracy or four independent participants from four keys |
| CPU distillation | The two trained candidates fail promotion; small imbalanced supervision and teacher errors are plausible causes | A clean causal demonstration that CPU capacity is the sole limitation |

The later documented human acquisition has 23 valid submitted pairs, 293 explicit
grades and four anonymous key records, with unequal contribution and different
training-consent states. It is consumed diagnostic evidence. This milestone reads
the existing reports only: no protected export was acquired, trained on, or sent
to AGY. A perceived human complete match also need not prove a source-supported
cooking method. These are separate outcomes worth measuring together.

## New result 1  Low card precision is not the same as failing most requests

The [protocol](craving-bottleneck-protocol.md) precedes the new computations.
`opportunity.json.gz` reanalyses **all 48 consumed synthetic queries / 16 recipe
groups / 1,726 recorded Qwen judgments** without relabeling. Complete means argmax
A; useful means A or B, exactly as in the old experiment.

| Recorded system | Useful P@5 | Queries with a useful top five | Complete P@5 | Queries with a complete top five |
|---|---:|---:|---:|---:|
| Production MiniLM | 20.00% | 36/48 | 10.00% | 24/48 |
| Student A | 20.00% | 36/48 | 9.58% | 23/48 |
| Student B | 7.92% | 15/48 | 2.50% | 6/48 |
| Frozen Qwen | 31.67% | 37/48 | 10.42% | 23/48 |
| Untrained float32 control | 20.42% | 38/48 | 10.00% | 24/48 |
| Best ordering of **observed graded pool**, not an executable model | 33.75% | 38/48 | 10.83% | 24/48 |

Qwen adds one useful-query success and loses none, but loses one complete-query
success and gains none. Its useful-card improvement remains real **under the
teacher labels**, and extra alternatives can be valuable. It is much smaller
progress on finding at least one answer than the P@5 change alone suggests.
No significance or human-quality claim follows from this reused sample.

The graded pool has **24 queries with no A**, **22 with one A**, and **two with
two A grades**: only 26 observed complete pairs. MiniLM already returns 24 of
those 26 in its top fives. Reordering this same labeled pool has just two further
complete-card slots available. Demanding five complete recipes per request can
penalize a system even when it finds the one known answer.

That is a **pool-conditioned opportunity limit**, not a catalog ceiling. Of
42,432 possible query-recipe pairs, **40,706 are unjudged**. The compatible global
oracle upper bound remains 100% P@5. Unknown is never filled in as D. This audit
cannot conclude that the catalog lacks other answers.

All ten queries with no observed useful recipe are among the 16 explicitly
counterfactual requests; none is among the other 32. This mixture deliberately
includes answerability challenges. It is not a natural query distribution.

### Candidate access versus ordering

Among the 38 requests with any observed A/B recipe, **all 38 already have an
observed useful recipe within MiniLM's top 50**. The broader coarse 80 contains
87 known useful pairs versus 73 in dense 50, but adds no useful-query coverage.
The verifier's 20 retain 81 useful pairs and cover only 37 requests. The student
B failure therefore cannot be explained simply by a lack of any known useful
candidate in its top-50 input. Its weak validation discrimination and supervision
remain concerns; this is not proof of a unique training failure mechanism.

The existing training campaign has 3,633 pairs and 2,082 triples, but only 182
training pairs have useful A/B argmax targets (5.01%). Its source-grounded audits
also caught wrong-method teacher judgments. B's selected validation KL of 0.826885
barely improves the constant-prior control's 0.831518. A/B selected early epochs
after overfitting, and the float32 checks do not rescue B's dish identity. These
observations justify improving supervision and task definition before spending
more compute; they do not isolate imbalance, model capacity or optimization as
the single cause. Training and test anchors also come from the same two source
collections, so publisher transfer was not established.

In the separate known-item benchmark, dense top 50 contains the origin for
178/192 queries, leaving genuine candidate-recall headroom on that task. Candidate
expansion is neither universally unnecessary nor the dominant explanation for
every result. Origins are source-conditioned, and the query generator rejects
serving guards: all 192 final known-item queries and all 216 distillation queries
reach semantic ranking. Negation and input-routing coverage are consequently
missing from those headline results.

## New result 2  Frozen minimal changes expose specific discrimination errors

Commit `6a76fb3` freezes twelve two-query/two-document probes **before scoring**.
The unchanged checksummed MiniLM CPU encoder must prefer the corresponding
document in both directions. Ties fail; there is no invented 0.15 cosine gate.
These are implementer-authored synthetic diagnostics, not a fresh human benchmark.

**Five of twelve pairs pass both directions.** Failures include crisp/soft
protein-versus-vegetable binding, creamy-versus-tangy sauce/salad binding,
boiled-versus-stir-fried patients, final temperature after a sequence change,
final texture after reversing operations, and both negation cases. Successful
cases include a temperature role swap, grilled/steamed patients, retained broth,
joint versus separate rice/lamb cooking, and explicit 20 g versus 80 g cheese.
All margins and all cases remain in `probe-results.json` and `probes.json`.

The evidence supports **uneven sensitivity**, not mathematical inability of
single-vector models to represent relations. Some passing margins are tiny and
are not calibrated relevance probabilities. Both negation probes invoke the
unchanged `restriction_guidance` guard in real serving; their direct encoder
scores diagnose a component, not what the live API would return. The guard must
not be removed as an experiment shortcut or replaced with unsafe dietary inference.

## New result 3  Evidence state and component identity need their own validation

Before the supporting audit, the primary engineer wrote 18 claim states over
eight selected public Unlicense recipes from Based Cooking and HowToCook. AGY
received the source evidence and claims in hash order, without expected states,
rankings or model identities. These are selected, previously familiar failure
families; neither assessor is a human culinary expert or independent final judge.

The two AI reviews agree on **17/18**, with **13/13 returned quotes** exact source
substrings. The disputed claim is whether “cream-like batter” establishes dairy
cream: primary review uses unknown, while AGY uses contradicted from the stated
starch/water mixture. The frozen primary state remains unchanged. This is a useful
annotation-boundary disagreement, not an excuse to claim 100% accuracy.

Concrete examples:

- **Cheddar-Crusted Chicken:** mayonnaise coats the chicken before baking. A
  separately served creamy sauce is **not established**. Its quantity of cheese
  cannot establish “less cheesy than usual” without a reference.
- **Chicken Paprikash:** the source confirms a 45–60 minute simmer. Initial
  browning and “crispier skin” do not guarantee crispy skin at final serving.
- **Guobaorou:** crisp frying and sauce clinging to pork are explicit. A
  cream-like starch batter is a consistency description, not a dairy fact.
- **Steamed Braised Noodles:** room-temperature cooling occurs between steaming
  stages. Calling cooling the final operation contradicts the subsequent steam;
  a final chilled serving is still not explicitly specified.
- **Cucumber and Preserved Egg Soup:** browned egg/garlic precede boiling water;
  cucumber enters later. The browning action does not transfer to cucumber.
- **Lamb Biriyani:** rice joins the lamb pot. That explicit supporting quote is
  outside the production encoder window, as is the second-steaming quote for the
  noodles. **Two of eight selected supporting spans** are beyond the 256-token
  view. That is a pointwise observability defect, not a new estimate of catalog
  truncation prevalence. Earlier compact/ending-first representations still
  failed their broader relevance gates.

The required representation distinguishes supported, explicitly contradicted,
unknown and underspecified. Extraction must retain entity, component, operation
order and final versus intermediate state. An exact quote alone validates none
of those relations. This repeats neither the failed heuristic extractor nor a
claim that an LLM can supply safe culinary ground truth automatically.

## Phase 1 and catalog opportunity

The frozen 888-record snapshot still yields **884 all-scope, 442 meals, 57
breakfast and 102 component** candidates through the actual unchanged Phase 1
engine with no budget or pantry restrictions. As a counterfactual scope change,
only 98/192 known-item origins survive meals, 10 survive breakfast and 12 survive
component scope. Every original known-item request used all; these are not
failures in that original test or evidence that a user chose the wrong scope.

This explains why a correct hard filter can eliminate a good semantic answer.
Scope visibility and honest feasibility explanations are candidate UX work for
separate approval, not a reason to relax scope, pantry, budget or exclusions.
Likewise, lack of a title such as kimchi stew is suggestive coverage evidence,
not an exhaustive judgment that no adequate substitute exists. This investigation
does not establish a global “catalog versus ranking” percentage.

## Antigravity contribution and rejected advice

Two substantial **Gemini 3.8 Flash High** CLI tasks completed: an independent
generic-methods memo (119.83 seconds) and the source audit (211.31 seconds).
Prompts, raw responses, transport and canonical-LF hashes are retained in `agy/`.
No private code, human query/grade, credential or customer record was supplied.
The second prompt contains only publicly licensed recipe material.

The Windows command-length limit rejected the initial oversized source-audit
launch before provider execution. The retry used one authorized public workspace
file. Normal request-review permissions were retained, with no dangerous-skip
flag. The CLI warned that plan mode had no effect with slash expansion disabled;
we do not claim an enforced read-only execution mode. Prompts prohibited commands,
and only the specified public file read was requested. CLI account/debug logs
remain outside Git.

AGY usefully challenged monolithic P@5, catalog support and binding. Its advice
was **not** accepted wholesale:

- A planted synthetic match at rank one cannot prove the real catalog lacked an
  answer. It changes evidence, language and candidate competition. No live or
  synthetic catalog insertion was performed.
- Mean pooling is not a proof that relations are impossible; our passing probes
  contradict that categorical claim. Its arbitrary margin and significance
  cutoffs were not adopted.
- “Rinsed cold implies served chilled,” deterministic crispness rules, automatic
  cheese reduction and pH-to-flavor rules are unsupported shortcuts. They can
  recreate exactly the source-binding failures we are investigating.
- Set-level coverage across two different recipes does not satisfy every
  condition in one dish. Recipe composition would require new feasibility,
  quantity, instruction and user-acceptance work; it is not authorized deployment.
- Conformal prediction does not automatically prove catalog absence or create
  valid abstention guarantees with unreliable labels and distribution shift.
  Several memo citations are imprecise leads and are not used as established
  references below.

## Which directions remain credible

| Direction | What it could address | Evidence needed before implementation |
|---|---|---|
| Answerability and explicit clarification | Missing comparison reference, unsupported state, insufficient feasible options | Adjudicated distinctions between absent, unverified and user-underspecified; utility versus interaction burden |
| Offline reviewed component/state evidence | Coating versus served sauce, intermediate cooling, shared-pot cooking | Relation accuracy on source-balanced held-out recipes; preserve unknown and conditionals |
| Multi-vector or late interaction | Fine-grained matching lost in a single pooled view | Relation probes and source-backed relevance gains, CPU RAM/latency; token MaxSim alone is not logical AND |
| Targeted catalog acquisition | Demonstrated missing feasible dish combinations | A credible opportunity audit first; no count-driven synthetic additions |
| Small balanced discriminative training | Known answers already available but misordered | Trusted relation-level hard negatives, answerability labels and fresh group/source-separated validation |

Primary sources checked during this investigation:

1. [Recipe-MPR](https://github.com/D3Mlab/Recipe-MPR) supplies curated multi-preference
   choices and aspect annotations. Gold aspect spans and five-choice hit@1 do not
   establish an arbitrary-query parser or catalog recommendation precision.
2. [Stage-Aware Query Decomposition](https://arxiv.org/abs/2606.08577v2) motivates
   separating first-stage recall from later constraint checking; its results do
   not guarantee culinary correctness. Our recorded funnel also exposes losses
   at a later verification stage.
3. [RISeC](https://aclanthology.org/2020.aacl-main.82/) and
   [Mise en Place](https://aclanthology.org/D15-1114/) establish procedural
   entity/argument/state modeling as a real task, distinct from craving ranking.
4. [NevIR](https://aclanthology.org/2024.eacl-long.139/) motivates bidirectional
   minimal-change tests and shows architecture-dependent negation behavior;
   continued training helps but does not eliminate the human gap.
5. [ConjNLI](https://aclanthology.org/2020.emnlp-main.661/) studies conjunct removal,
   addition and replacement, including non-Boolean natural-language cases. A bag
   of extracted “and” facets is not necessarily the correct logical form.
6. [Synthetic Test Collections](https://www.microsoft.com/en-us/research/publication/synthetic-test-collections-for-retrieval-evaluation/)
   supports investigating synthetic collections rather than rejecting them all;
   its reported viability is counterevidence to “synthetic evaluation is always
   useless,” not validation of CraveWise's particular teacher and query mixture.
7. [ColBERT](https://arxiv.org/abs/2004.12832) retains token-level interaction with
   document encoding offline. That is an architectural lead; its passage-search
   speed claims are not Railway CPU measurements or a component-binding guarantee.
8. [SelectiveNet](https://proceedings.mlr.press/v97/geifman19a.html) motivates
   reporting risk and retained coverage together. It does not calibrate our
   cosine/teacher scores or turn an incomplete pool into proof of no answer.
9. [MIMICS](https://www.microsoft.com/en-us/research/publication/mimics-a-large-scale-data-collection-for-search-clarification/)
   supplies a concrete search-clarification evaluation precedent; food-specific
   utility and consent would still require a new study design.

## Strongest next action and training decision

Build a **public-source answerability and component-relation test collection**
before another training campaign. Have two independent human assessors define
the intended dish and component bindings, permitted alternatives, comparison
reference, source support and acceptability of a partial match. Include both
source-conditioned requests and independently authored cravings. Explicitly
retain unanswerable/unknown/underspecified cases instead of forcing every request
to have five relevant recipes. Adjudicate disagreement before system scores.

Use recipe/intent clusters and publisher-balanced allocation for development,
validation and sealed confirmation. Audit a broad dense/lexical pool with a
source-diverse tail sample; mark unscreened catalog regions unknown. For a subset,
complete the feasible-catalog opportunity review so an absence claim has support.
Keep cookbook entailment separate from whether someone wants to cook the result.

Record essential versus negotiable preferences and distinguish a direct statement
from an adjudicated culinary inference. “Not explicitly called tangy” must not
automatically mean “not tangy,” while an inference must not be promoted into a
verbatim source fact. Compare those two assessment policies prospectively. A
useful partial match can remain useful without silently rewriting it as complete.

Measure useful and complete success@5, P@5, exact violated conditions, known
candidate recall at 50/80/20, judged coverage and clarification/abstention
risk-versus-coverage. Report query-level regressions and group uncertainty. A
shorter result list must report lost coverage; it cannot inflate precision by
silently changing the denominator. Do not adopt a post hoc single success metric.

Only train when this shows (a) trusted feasible answers, (b) recoverable ranking
errors, and (c) reproducible supervision for the condition that fails. Replace
the present C/D-dominated target with appropriately sampled relation-sensitive
positives and hard negatives, preserving a fresh confirmation set. If source
support or catalog coverage is the bottleneck, repair that first under separate
approval. If the request lacks a comparison reference, more fitting cannot
recover information the user has not supplied.

This is a defensible scholarship direction: **retrieval under incomplete culinary
evidence, with answerability and component-state verification**, evaluated against
both source entailment and human usefulness at a constrained serving cost. It is
a proposed research contribution, not a claim that the idea or a new model has
already been validated. The immediate engineering recommendation is to retain
MiniLM and the working system while collecting the evidence that can distinguish
the next intervention.
