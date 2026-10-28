# Frozen dish / stage decision protocol — 2026-10-28

Written before computing any new C/I/D scores. Historical rankings and failures
are consumed development evidence. The freeze commit is the boundary: do not
modify test texts, assisted plans, scoring constants or gates after seeing results.
Corrections must be separately recorded, with original observations retained.

## Frame and scope

Main `2129241daad6f7a33db25643277cd94a355d9cb0` is the serving reference.
Use the unchanged expanded public snapshot and its 884 all-scope Phase 1
candidates. No pantry/budget/restriction logic is replaced. No study data,
validation/final labels, training, GPU, hosted query inference or larger model.
This research stays on experimental; it does not merge PR #42 into main.

Use 48 **consumed** synthetic test requests with existing Qwen argmax grades
(0 complete, 0/1 useful). Do not change those grades. Report missing-label bounds,
known useful/complete request success@5, known useful first result and unknown
first results. Report paired wins/losses/ties, candidate access, broad-request
regressions and examples. The observed pool has little complete-hit headroom;
do not mistake that for a whole-catalog coverage ceiling.

Add 25 frozen source-conditioned tests: 16 AGY proposals, primary reviewed, and
nine shorter primary-authored challenges. These are component diagnostics,
NOT fresh held-out user data. Some deliberately have no supported answer.
All other catalog recipes remain unjudged. Report source-known preference pairs
separately for supported/contradicted and supported/unknown. Also report
contradicted and unknown top-five counts as bounds; do not label unknown false.
Identity judgments cover only the two specified source records, with ambiguous
queries excluded. A title token alone does not establish the principal dish.
Negative controls include no identity, ambiguous comparison and serving guards.

## Fixed ablations

* **A ordinary:** exact pinned whole-query MiniLM, six-decimal ties in Phase 1
  order. Reproduce all 48 previous complete rankings exactly.
* **B current:** reuse all 48 canonical v2 observations, including five historical
  timeouts. Run the existing head8 NLI engine with its unchanged 4.5 s budget on
  new unguarded controls. It remains the current implementation, not a quality
  ceiling. Keep previous and new timing populations distinct.
* **C fields:** whole-query dense + title BM25 + canonical ingredient-name BM25,
  equal RRF k=60, k1=1.2, b=.75, omit zero-evidence lexical entries. Full eligible
  set retained. No ontology, synonyms, food keyword bonuses or clause retrieval.
  This separates field length normalization from old full-text fusion. It is
  inspired by mFAR, **not** a reproduction of its learned adaptive weights.
* **I identity-only diagnostic:** dense top50 plus up to eight positive
  whole-query title-BM25 rescues; title MiniLM similarity to the frozen identity
  span; original dense rank resolves ties. No identity, ambiguous request or
  serving guard => exact A order. This isolates identity scoring from D.
* **D assisted condition diagnostic:** SAME pool as I. One title-identity column
  plus MaxSim over existing contextual source vectors for each
  `identity; essential span`. Minimize worst column rank, then sum of ranks, then
  A position. Unchanged eligible tail. No identity/ambiguity/guard => exact A.
  Similarity/rank is never called support, contradiction or satisfaction.

AGY supplied the 48 query-only exact-span plans without recipes/ranks/labels.
These are assisted interpretations, not gold user intent or a runtime parser.
No benchmark-keyed plan lookup may be shipped. A useful assisted result would
still need an automatic parser tested on unseen inputs before delivery.
Do not sweep weights, head sizes, fusion constants, rank aggregators or prompts.
Test a C+D combination only if both independently pass the quality screen below.

## Decision gates

A candidate deserves further delivery work only if it shows all of:

1. At least three net additional **known useful first results** over A (34/48),
   with useful request hits at least 37/48 and no known complete-hit loss below
   24/48. Show unknown bounds and paired losses, not just averages.
2. Source audits of actual changed cards support the claimed gain, beyond the
   controlled pairs. Inspect up to 24 changed top cards, selected before source
   grading by deterministic query/order traversal. Explicit identity gains must
   survive incidental-title, component, broad and binding controls.
3. No repeated damaging identity/essential-condition regressions hidden behind
   another metric. All protected serving guards and eligibility remain exact.
4. Local cheap p95 added CPU work aims below .35 s, with zero observed errors.
   This is an engineering screen, NOT a Railway service SLO or a proof of future
   reliability. Measure startup/memory separately; assisted plan acquisition is
   excluded and must be disclosed. Any deployment needs real Railway latency,
   concurrency and memory checks on existing resources before merging.

Sparse, source-conditioned AI labels cannot prove genuine craving satisfaction.
No arbitrary significance claim or 70% satisfaction claim is allowed. If these
gates fail, do not build a parser, tune familiar examples, deploy a new mode or
start another training campaign. Preserve reproducible negative results in an
unmerged research PR and recommend freezing retrieval architecture. Decide one
concrete next action from observed failures.

## Integrity and verification

Freeze `frozen.json`, this protocol and the ranker before inference. Keep raw AGY
briefs/responses/provenance, corrections and rejected recommendations. A zero-byte
provider attempt is a failed delegation, not a contribution. Preserve all old
research files byte-for-byte. Use a manifest and a no-inference reproduction
command. Unit-check eligibility membership, stable ties, noncompensation and
abstention. Run backend/Flutter/study/release checks required by existing CI.
Append the Word milestone and verify every one of its existing 85 pages and
909 paragraphs unchanged. No live customer records or infrastructure mutations.
