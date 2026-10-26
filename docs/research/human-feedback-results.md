# Human feedback audit and retrieval polishing

Camber continuation assessment, 22 October 2026: the
[migration preparation](camber-migration.md) adds only read-only local admin
diagnostics. No historical participant records were transferred, no rankings or
grades changed, and the original study remains on its existing provider. Combined
PR #40 remains open while cloud, quota and new-consent gates are unverified.

22 October 2026. **Retain production MiniLM and the frozen study arms.** The
small human sample favors GPU on selected top-five matches, but does not establish
population accuracy or reliable satisfaction of every culinary condition. Three
new CPU fusion prototypes fail the promotion bar. An implemented ingredient
presentation prototype is suitable for a separate usability evaluation only.

## Evidence and acquisition

The documented researcher export, acquired 21 October 12:24:46–12:25:32 UTC,
contains **seven searches**, despite the initial estimate of about fifty. The
initial manifest defined the search IDs; a closing manifest added no searches.
Original response bytes, gzip copies, timestamps and SHA256 hashes are retained
in owner/SYSTEM-only local storage, with a separate identical analysis copy.
Raw queries, participant identifiers, notes and credentials are not in Git.
Reproduction against the protected export requires authorized local access.

Both retained invitation-key records have valid research consent and neither has
training consent. Two historical withdrawal markers concern neither retained
record. No training occurred. The 90-day retention and subsequent withdrawals
still govern these copies; this snapshot does not authorize indefinite reuse.
Two keys do not prove two distinct people. One key contributed six searches and
the other one, so all human comparisons are descriptive within this small sample.

The [audit protocol](human-feedback-protocol.md) was frozen before query/outcome
inspection. Its normalized-LF SHA256 is
`75d7666a23e88d7aea68940154669395fd3eae1df6f4567c4fe922ca3e978fc0`.
A query-only worksheet withheld system names, ranks, outcomes and notes. All
seven requests were classified as food before joining outcomes, including broad
pantry and difficult multi-meal requests. No failures were discarded. The frozen
validity file SHA256 is
`db625f23883e9bc423617919f269c92b24c081565e47d635358ab858bd0d51d9`.
Localization complaints occurred in notes and remain usability evidence; they
were not used to remove food requests or relabel relevance grades.

| Inventory | Count |
|---|---:|
| Retained invitation-key records | 2 |
| Search attempts / completed paired comparisons | 7 / 7 |
| Submitted lists | 14 |
| Delivered recipe exposures / distinct recipe IDs | 105 / 69 |
| Detail-open events | 64 |
| Explicitly graded exposures | 98 |
| Complete / partial / not-match grades | 26 / 22 / 50 |
| Delivered exposures without a relevance grade | 7 |
| Recipe / list / overall comments | 13 / 5 / 2 |
| Failed / preparing / guarded / incomplete / malformed pairs | 0 each |

An exposure is one recipe in one arm of one search, not a distinct human or
necessarily a distinct recipe. Delivery does not prove reading. Explicitly
unjudged rows number zero, while seven delivered exposures have no grade at all.
Both forms of missingness remain missing, never negative.

The real CPU baseline reproduces **all seven full recorded MiniLM orders exactly**
under their recorded Phase 1 constraints. All seven catalog and frozen source-hash
sets match. The study catalog has 888 recipes (884 eligible under unrestricted
search) and SHA256
`a9463cb7fc2526bcaf06446c26f24e185a176ef85b7a719f54b47d1f6271a97b`.
GPU metadata identifies live `source-verified-top20-v1` inference with the pinned
0.6B candidate and 4B verifier models, fp16, batch one, on the laptop RTX 4080.
No live GPU inference or worker restart was needed for this audit.

## Paired human results

All seven pairs are equivalent completed semantic searches with identical Phase 1
feasible membership. All seventy top-five exposures were explicitly graded, so
top-five fractions below have complete observed denominators in this snapshot.
They measure perceived usefulness, including source-language usability.

| Metric | MiniLM | Frozen GPU |
|---|---:|---:|
| Selected complete/partial match within five | 4/7 | 6/7 |
| Selected complete match within five | 3/7 | 4/7 |
| Selected complete/partial at any reviewed rank | 5/7 | 6/7 |
| Selected complete at any reviewed rank | 4/7 | 4/7 |
| Explicit useful top-five exposures | 21/35 (60.00%) | 22/35 (62.86%) |
| Explicit complete top-five exposures | 9/35 (25.71%) | 15/35 (42.86%) |
| Lists with any explicitly useful top-five exposure | 6/7 | 6/7 |
| Lists with any explicitly complete top-five exposure | 4/7 | 6/7 |
| All delivered exposures / all explicit grades | 55 / 48 | 50 / 50 |

Selected top-five outcomes are **both succeed four, GPU only two, MiniLM only
zero, both fail one**. MiniLM selected-rank histogram is rank 4: one, rank 5:
three, rank 10: one; GPU is rank 2: one, rank 3: one, rank 5: four. These are
displayed model ranks of selected cards, not independent human orderings.
Delivered-depth histograms are MiniLM 5: four, 10: two, 15: one and GPU 5: five,
10: one, 15: one. Each arm has 32 detail opens, with no repeated opens within an
arm. The different delivered depths make unconditioned all-rank card fractions
especially unsuitable for comparing systems.

With MiniLM shown first (three pairs), selected top-five success is MiniLM 1/3
versus GPU 2/3. With GPU first (four pairs), it is 3/4 versus 4/4. Order cells are
too small and confounded to infer an order effect. The dominant key's six pairs
have selected success 4/6 versus 5/6, selected complete 3/6 each and explicitly
useful cards 19/30 each. No exact query-plus-constraints repeats occur, so the
first-exact-query sensitivity retains all seven; food-only and food-plus-mixed
sets also coincide. Similar text with different scope is not an equivalent repeat.
There are no population confidence intervals, p-values or general accuracy claim.

## Failures, source checks and interpretation

Examples below paraphrase private requests and notes; they are not participant
quotations. Human labels are preserved even where source inspection disagrees.

| Failure class | Observation | Implication |
|---|---|---|
| Dish identity and form | GPU surfaced actual fried rice where MiniLM returned related rice dishes; an omelette request still promoted scrambled/fried egg forms | Related ingredients do not establish the requested dish |
| Cooking method / unsupported match | A GPU card for Honey Garlic Chicken was marked complete for a grilling intent, while its source pan-cooks nuggets with honey | Perceived complete is not proof of method satisfaction |
| Persistent scope and candidate coverage | The failed noodle search retained breakfast scope; a subsequent all-scope noodle search succeeded | Preserve the hard scope; make its effect understandable in a future UI version |
| Multi-meal versus single-dish intent | A request spanning several meals received a complete label for one selected recipe | A selected card cannot establish satisfaction of the full multi-meal request |
| Source-language presentation | Ten recipe notes concerned native-language measures; six accompanied partial and four not-match grades; one list and one overall note also raised localization | Preserve grades, but separate comprehension from culinary relevance in follow-up testing |
| Selection and card judgments differ | One list outcome was none despite an explicit partial card grade | Report both measures without silently reconciling them |
| Coverage uncertainty | None of the reviewed cards worked in one pair | This says nothing conclusive about every feasible catalog recipe |

All 57 breakfast-feasible recipes were inspected by title keyword diagnostic;
none has a noodle/pasta/ramen/udon/soba/somen title token. This supports investigating
scope expectations, but is not an exhaustive culinary coverage judgment. Broad
pantry requests and source-limited comparative preferences also cannot be reduced
to dish-name matching. These results do not independently validate component
attachment, degree comparisons, negation or reliable all-condition satisfaction.

## Implemented CPU prototypes and decision

The [prespecified polish protocol](retrieval-polish-protocol.md) tests exactly
three equal-weight reciprocal-rank fusion variants (constant 60): MiniLM plus
body BM25, title BM25, or both. Zero-overlap sparse results cast no vote; equal
scores retain baseline order. Full-query scoring avoids speculative attribute
extraction. Every variant preserves the complete Phase 1 feasible permutation.
No constants, weights or recipe-specific rules were searched after the results.

Selection uses the first guard-free English, non-acceptance request per existing
development intent: **24 already-consumed groups**. The original human queries
were neither rescored nor used for tuning. Old held-out/known-item final sets
remain consumed and are not presented as untouched confirmation.

All candidate top fives were pooled before source assessment. The primary Codex
engineer reviewed 97 system/rank-blinded public-source cards: **89 new pairs and
eight calibration pairs**. All quoted evidence is an exact source substring.
Only five new pairs were useful and one fully satisfied the request. Calibration
agreement was 8/8 for usefulness, 7/8 for full satisfaction and 6/8 for exact grade;
old calibration labels remain unchanged. This is an AI development audit, not
human evidence or independent validation. No protected participant information or
private repository source was sent to AGY or any external model.

| Method | Useful P@5 | Full P@5 | Pooled nDCG@5 | Queries with useful top five |
|---|---:|---:|---:|---:|
| MiniLM baseline | 20.00% | 4.17% | 0.4742 | 16/24 |
| Dense + body | 22.50% | 5.83% | 0.5077 | 16/24 |
| Dense + title | 20.00% | 6.67% | 0.4447 | 14/24 |
| Dense + body + title | 21.67% | 5.83% | 0.4799 | 15/24 |
| Previously frozen GPU reference | 39.17% | 11.67% | 0.8142 | 18/24 |

The common top-five pool defines nDCG's ideal; it differs from earlier reports'
pools, so those nDCG numbers must not be compared directly. Grade coverage of this
comparison's top fives is 100%. Body fusion improves useful P@5 by 2.50 percentage
points, with six groups improving, four regressing and fourteen tied. A 1,000
intent-group bootstrap interval is **−4.17 to +9.17 percentage points**, conditional
on these consumed AI labels. Useful-query coverage does not increase.

Concrete public-development regressions include warm pasta dropping from four
useful cards to two as cold fusilli is promoted, Korean sliced-beef rice losing
its only useful top-five card to lexical near-matches, and title fusion turning
two useful fast seafood/vegetable cards into zero. Body fusion helps a steamed
fish request (zero to two) and a glazed-meat request (one to three), but does not
resolve relational correctness or outweigh the regressions.

All three change every top-five ordering. Mean membership overlap with baseline
is 52.5%, 43.3% and 39.2%, respectively. Additional CPU work over 24 single warm
runs has median 26.48 ms for body, 1.62 ms for title and 27.91 ms for both; this
excludes MiniLM and is not a serving SLO. Membership preservation and real Phase 1
empty-pantry, budget, vegan/exclusion and scope tests pass. **Reject all three for
serving.** Keep their code, labels and negative results reproducible without
adding another production ranking path.

## Separate presentation prototype

The catalog contains **809 native CJK source-measure lines across 120 recipes**,
while zero canonical ingredient names contain CJK. Existing reviewed English
display metadata is already available. The active study presents original measure
text before the canonical identity, which explains a presentation complaint
without implying that canonical identities need merging or translating.

`offline-identity-first-ingredients-v1` shows existing reviewed ingredient identity
first, reuses finite nonnegative catalog amounts only for supported g/ml/piece
units, and preserves the original measure verbatim in an expandable section.
395 of the 809 lines have a supported existing catalog amount; **414 still need
the original measure**. Unknown quantities remain unknown. Some original measures
include Japanese procedure text, so no invented translation or conversion is
substituted. The preview contains twelve deterministic hash-selected public-source
lines. It changes neither prices, canonical identities, evidence nor model text.

This implemented and tested prototype is offline only. Evaluate comprehension
separately under the [proposed follow-up protocol](human-feedback-follow-up.md).
It has no measured human relevance or task-completion benefit yet.

## Verification and operational boundary

New analysis tests cover missingness, pairing, ranks, consent, withdrawals,
retention, malformed data and publication redaction. Prototype tests cover source
preservation, unknown quantities, deterministic fusion, Phase 1 membership and
exact reproduction of the published development metrics. Reproduction commands
and artifact roles are in the [package README](../../backend/research/human_feedback/README.md).
The full Windows backend regression run passed **1,254 tests**, with **24 local
PostgreSQL checks skipped**. The final focused analysis/prototype run passed
**23 tests** after additional rank-validation checks; all **eight study contract
tests** passed. Ruff checks and formatting passed across **241 Python files**.
An exact missing-grade mutation was detected by its regression test and restored.
The protected originals still match acquisition hashes; their analysis copies
remain byte-identical and the published aggregate reproduces exactly. Fresh
preparation reproduces all **120 full ranking permutations**, input, 97 audit
cards and mapping; runtime measurements are intentionally not byte-reproduced.
CI identified [Python 3.12's changed float summation](https://docs.python.org/3.12/library/functions.html#sum)
versus local Python 3.11;
metric reproduction keeps ranks, grades, counts and structure exact and compares
calculated floats within `1e-12`. No source labels or ranking policies changed.
The display preview was inspected in a real browser, including preserved original
text and unknown-quantity disclosure. GitHub PR checks record the final Linux,
PostgreSQL, Flutter and study build results for the submitted commit.

No production/study ranking, UI, policy, catalog, dependency, GPU service,
migration, flag, price worker or deployment configuration changed. The research
files add no application imports. No significant functionality was removed in
this development stage.

Railway was inspected first on 22 October. The API is healthy but still serves
`28bd7b746c89335e26cbb80a0fad9314541c6992`, not expected auth source `a0e9872`.
Catalog count 926, unauthenticated account/preferences rejection and strict empty
cook-now behavior pass; auth capabilities and client policy still return 404.
Builds remain provider-paused, so the auth rollout is **unverified**. The latest
price-sync execution failed, and Railway supplies no logs for its time range;
the cause remains unresolved. See the separate [read-only verification record](railway-verification-2026-10-22.md).

Recommendation: retain existing serving, test presentation and constraint
comprehension separately, and collect a new independently frozen multi-condition
human set before proposing another ranker. The GPU human signal warrants further
evaluation, not an accuracy or deployment claim.

Camber follow-up on 22 October: one owner-authorized real L4 submission was
rejected by the official job interface with code 1005 despite the Student $0 plan
display. No GPU job, inference, participant transfer or new judgment resulted.
The [experiment record](camber-l4-probe-20261022.json) adds infrastructure evidence,
not retrieval-quality evidence. The protected seven pairs, 98 explicit grades,
analysis and rejected CPU prototypes remain unchanged; PR #40 stays unmerged.
