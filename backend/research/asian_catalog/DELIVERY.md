# Asian catalog delivery

19 October 2026, experimental, source version 0.7.1+20. Starting head was
f6b9793; main was 97af74a and already an ancestor. PR #33 remains unmerged.
The user made 1,000 recipes optional and requested a bounded delivery with
Japanese, Korean and Chinese cooking represented.

## Catalog and evidence

| Measure | Before | After isolated replay |
| --- | ---: | ---: |
| Active imported recipes | 702 | 888 |
| Browseable recipes | 698 | 884 |
| Main dishes and breakfasts | 335 | 442 |
| Canonical ingredients | 708 | 926 |

The accepted addition is 186 recipes: Japanese 72, Korean 63 and Chinese 51.
333 source-ready candidates were assessed; 147 remain held (135 identity, form
or material-composition cases and 12 Chinese ingredient/component/amount scope
cases). No held candidate was promoted just to reach the target. Final categories
are main 385, breakfast 57, side 198, snack 37, dessert 87, beverage 18 and cooking
preparation 102. Four existing incomplete records remain outside browsing.
The optional 1,000 target is short by 116 browseable recipes.

Source discovery covered 1,365 MAFF English entries, 199 Hansik entries and 374
pinned HowToCook Markdown recipes. These are discovery counts, not accepted
quality reviews. MAFF bilingual checks examined 245 candidates across all 47
prefectures; the final handoff contained 117. Hansik's handoff contained 111.
HowToCook's 166-recipe translation shortlist yielded 105 viable candidates.

Accepted publishers and their stated licenses/policies are linked in README.md
and in every recipe's provenance: MAFF Public Data License 1.0 with exceptions,
Hansik's published policy and HowToCook's pinned Unlicense. MAFF regional/provider
credits and the Korean Food Promotion Institute / INTERNATIONAL KOREAN MENU
GUIDE700 establish institutional attribution. They do not verify an individual
chef for every recipe. HowToCook has identifiable contributor history but
unverified professional credentials. No images or logos were acquired. License
sourcing followed the user's request; there was no separate permissions project.

Canonical review reuses 708 existing identities and adds 218 distinct identities.
3,330 literal variants received first-pass structured mappings. Original wording,
native titles, source hashes, translation provenance and ingredient decisions
remain frozen. Prepared-food composition uncertainty and animal origins are
retained; positive vegan/vegetarian labels are not inferred from silence. Exact
compatible source quantities and supported Japanese volume measures are used;
ambiguous rice cups, stage allocations and unknown prices stay explicit. Required
process oil/water remains required. No new price evidence was fabricated.

All 186 accepted recipes have numbered cooking methods. The formatter preserves
source action boundaries, headings, supporting bullets, warnings and measurements;
the separate 216-method Korean/Chinese audit preserves action/note word order.
Existing source credits remain separate from cooking steps. Exact-title and
cross-catalog title/ingredient similarity checks found no close duplicate among
the additions. The isolated replay preserves existing recipes and prices, and
repeat activation adds nothing. No schema migration is needed.

## Retrieval and performance

Keep the pinned int8 all-MiniLM-L6-v2 model, English evidence representation,
cosine ranking and stable Phase 1 ties. Low-confidence queries now retain cosine
order with an explicit weak-match message. Hard constraints still run first;
vague/restriction guidance and stale-index/inference fallback remain unchanged.
The expanded index has 888 fingerprints, 1,528,490 compressed bytes, and reuses
all matching baseline vectors exactly. New embeddings are generated offline;
there is no customer-time scraping, model download, training or Phase 3 work.

The frozen research compared 14 systems: released/raw MiniLM, multiple views and
evidence representations, Unicode BM25, E5/BGE dense retrieval, reciprocal-rank
fusion and bounded cross-encoder reranking. No new service, GPU or paid API was
introduced. BGE's slightly higher nDCG did not justify its larger model and lower
useful precision than raw MiniLM. No fine-tuning was warranted by this evidence.

| Starting-catalog development system | nDCG@5 | Useful P@5 | MRR@10 |
| --- | ---: | ---: | ---: |
| Released MiniLM | 0.515000 | 0.211111 | 0.489005 |
| Raw MiniLM ordering retained for delivery | 0.550592 | 0.243056 | 0.534144 |
| BGE reciprocal-rank fusion | 0.557296 | 0.212500 | 0.481192 |

Raw MiniLM improves nDCG by 6.9% and useful precision by 15.1% relative on this
development comparison. These are 1,421 blinded AI-rated pairs for 54 queries in
24 intent groups on the original 698-recipe catalog. They are not independent
human judgments or demonstrated gains on the expanded catalog. The complete
query design has 108 queries / 48 groups, split by intent group; held-out queries
and results were not inspected. No final expanded or held-out relevance campaign
was performed under the reduced scope. Multi-attribute relevance and native CJK
retrieval remain limitations; source titles are preserved, but English MiniLM's
query guards and truncation are unchanged. This is ready for an engineering
report with these limits, not a strong new academic relevance claim.

Bulk acquisition, translation and mappings used Antigravity agents, primarily
Gemini Flash High. Opus was not used for this final bounded delivery. Earlier
Codex workers investigated sources, models and blinded reviews.
The primary Codex agent owns final curation, integration and verification; no
new Codex subagents or provider calls were launched for the final bounded delivery.
The provider-denied off-task shell probe remains quarantined and was not retried.

Local Windows measurements for the expanded catalog: encoder cold load 259 ms,
20 warm cached-query score calls p50/p95 33.716/34.739 ms, process working set
225.46 MiB including the hydrated catalog, model 23,046,789 bytes. This excludes
DB/HTTP and is not Railway or Android memory. Earlier paired request-local price
caching reduced ordinary/semantic warm medians about 23.1%/22.3%; SQL projection
reduced imported JSON transfer about 44.9%, with only about 1.3% SQL-time change.
Index-generation elapsed time was not captured. No physical-device performance
was measured.

## Coverage and verification

No limit exposes all 884 recipes / 442 meals. In the frozen empty-pantry replay,
TWD 50/100/200/300 exposes 21/48/77/82 recipes, including zero additions. With
the documented eight-staple pantry, totals are 33/61/90/97, including 2/2/2/3
additions. The main remaining limitation is source-quantity and price completeness;
No limit does not assert budget feasibility. Full coverage/exclusion counts and
evidence date are in catalog-audit.json. Live counts are recorded separately.

Local validation passed 686 backend tests, Ruff lint/format, Flutter analysis,
176 Flutter tests and 92 Android release-safety checks. Fixtures use no live
scraping or models in CI. The five-card UI fixture reaches 1,003 distinct IDs
over 201 pages with three on its last page; the real 884 catalog requires 177
pages with four on the last. Rendering remains lazy, with a single pager and
complete backend batches. Phase 1 exclusions, pantry, budget, cook-now and Phase 2
ordering/pagination have regression coverage. Package identity, signing, icon and
automatic main CD are unchanged; no Android release was manually published.

Implementation commits: 13167a2 (bundle/index), cc6733f (weak-match ordering).
Implementation CI passed push 39189412024, PR 39189415104 and Android verification
39189415150. The implementation Railway deployment, guarded development activation,
HTTP reachability/constraint results and final review status are recorded in
the delivery verification artifacts and PR #33. Production remains unchanged.

Railway deployment f628ec3a-a9b5-40d1-b41e-2aebb67ed688 successfully serves
cc6733f. Guarded development activation adds exactly 186 recipes / 218 ingredients;
the subsequent dry run adds zero. The live HTTP audit passed 54 requests: all
884 distinct IDs are reachable with and without craving, cosine order changes,
the final five-card request returns four recipes, and Meals exposes 442.
Vegan (67), dairy/peanut exclusion (304), explicit chicken exclusion (523),
cook-now (5) and zero budget (0) preserve the same eligible IDs with semantic
ranking. Every reachable recipe retains source credit/license links. Numeric
budget counts match the isolated replay. Network-inclusive request median/max
is 5,767.35/9,323.57 ms; this is a bounded development check, not a load test.

The source package version stays unchanged because existing automatic main-merge
CD assigns the next patch/build from public release metadata. The next published
0.7.x version is assigned only after an approved merge; no manual release occurs.

The next useful milestone is reviewed source quantities and pricing coverage for
the accepted Asian recipes, followed by independent relevance judgments and a
frozen held-out evaluation. Additional unresolved recipes are optional follow-up,
not a requirement to complete this bounded delivery.

No significant functionality was removed in this development stage.
