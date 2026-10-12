# Phase 1 results: 12 October 2026

Initial formal evaluation of proposal RQ1 (constraint reliability) and RQ2 (scenario feasibility). The protocol was fixed before final measurement; this is a controlled factorial experiment, not a sampled user study.

## Inputs and independent truth

Baseline experimental/main `25d761c`; public release 0.5.6+17. Frozen read-only DEV export: 307 active recipes, 307 canonical ingredients, 100 inactive fixtures. Default Meals includes 95 recipes; all-category scope includes 303, with four incomplete preparations withheld. No customer records were exported.

Snapshot SHA-256: `022232be8421b3ad19ae1d2d3ba91316bad0bab02b6c4ab2450d0d4c0025155e`. Scenario SHA-256: `6c7d83ef530bff37723c37eab1c0e2eeacb815e213c126a2e8e9b9b383e8b356`. Evidence clock: `2026-10-12T02:45:56.299942+00:00`. Proposal SHA-256 is recorded in the protocol.

72 core scenarios = four fixed pantries × six budgets × three restriction profiles. 24 paired cook-now scenarios omit restrictions, plus eight purposive diagnostics. Plain-data oracle independently validates source bindings, hashes, evidence priority, quantity estimates and exact rational line ceilings. It imports no application calculation/filtering helpers. Manual truth vectors cover arithmetic, identity, optional ingredients and safety. Production responses are fully paginated and repeated with reversed candidate input while socket connections are forbidden.

## Correctness versus coverage

| Measurement | Result |
|---|---:|
| Exact ordered ID/cost/coverage/line agreement | 104/104 scenarios |
| All-constraint satisfaction against independent set | 1312/1312 returned recommendations |
| False positives / false negatives | 0 / 0 |
| Budget violations (numeric returns) | 0/416 |
| Declared restriction violations | 0/255 |
| Explicit exclusion violations | 0/104 |
| Strict cook-now presence violations | 0/61 |
| Reversed-input deterministic comparisons | 104/104 |
| Core scenarios with ≥1 recommendation | 63/72 |
| Cook-now paired scenarios with ≥1 recommendation | 12/24 |
| Core recommendation instances / unique Meals recipes | 874 / 95/95 |
| Unique recipes including deliberate all/category diagnostics | 303/303 |

Repeated recipe appearances are recommendation instances, not independent observations. Zero violations in this benchmark do not establish universal correctness. A deliberately wrong production ceiling (subtract one TWD from each line) is detected by independent expectations, and restored behavior matches again.

## Budget and pantry effects

| Budget | Nonempty core scenarios / 12 | Returned core instances | Incomplete totals | Cook-now nonempty / 4 |
|---|---:|---:|---:|---:|
| No limit | 12/12 | 508 | 366 | 2/4 |
| 0 | 4/12 | 17 | 0 | 2/4 |
| 50 | 11/12 | 40 | 0 | 2/4 |
| 100 | 12/12 | 60 | 0 | 2/4 |
| 300 | 12/12 | 107 | 0 | 2/4 |
| 1000 | 12/12 | 142 | 0 | 2/4 |

| Pantry | Nonempty core scenarios / 18 | Returned instances | Mean required-identity coverage among returned instances |
|---|---:|---:|---:|
| empty | 14/18 | 192 | 0.0% |
| proposal | 15/18 | 198 | 13.5% |
| staples | 16/18 | 214 | 44.5% |
| common32 | 18/18 | 270 | 75.1% |

First blocking reason across core recipe–scenario pairs (reasons are ordered, not mutually independent causes): budget 344, quantity 1710, safety 3792, scope 15264, unpriced 120.

## Evidence sensitivity: the same 60 numeric core scenarios

| Permitted evidence | Nonempty scenarios / 60 | Returned instances |
|---|---:|---:|
| direct | 20/60 | 85 |
| direct_derived | 20/60 | 85 |
| with_models | 51/60 | 188 |
| with_fallback | 51/60 | 366 |
| no_quantity_estimates | 22/60 | 100 |

Evidence sensitivity is an independent-oracle counterfactual, not a market-price accuracy test. Direct/derived references alone provide much less coverage; modeled references and household quantity estimates make numeric budgets useful. Fallback still adds options and must remain labeled. No limit allows incomplete costs.

## Gate ablations against the original 72 core scenarios

| Removed gate | Returned instances | Invalid under original constraints |
|---|---:|---:|
| no_budget | 3048 | 2174 |
| no_safety | 1872 | 998 |

## Initial diagnostics and corrections

The original engine matched all 72 baseline scenarios (874 returns, 63 nonempty scenarios). The first expanded run matched 102/104, with no ID-set errors. Four ingredient quantities in preparation/dessert recipes were incorrectly rejected by the oracle because exact rational multiplication of serialized repeating factors sat just above a recorded 0.001 boundary. The production builder uses 50-digit Decimal precision. The corrected oracle verifies factor products within 1e-40 serialization error, then ceilings the validated stored unrounded quantity. Money remains exact, with no tolerance. `initial-diagnostics.json` preserves the pre-correction comparison. This was an oracle defect, not altered source data or a production pricing defect.

The UI regression work also corrected a transparent-Material requirement for list controls, early source-header handling, recognition of source numbering without punctuation, and preservation of the credit disclosure's expanded state when scrolling a lazy list. Final review found that generic digit-plus-word numbering could consume a leading measure such as “100 g flour”; number-without-punctuation recognition now requires an action opening, with verbatim quantity regression cases. Existing tests were updated for the intentional credit disclosure and zero-spending label. A pre-existing set hash-order inconsistency in MealConstraints was corrected with an unordered hash. No production constraint violation was found in the frozen catalog cases; this does not imply exhaustive correctness.

## Product policy and architectural boundary

Cook with what I have is an additive strict boolean, default false, independent of budget/category. All required canonical identities, including water/seasonings, must be selected; optional identities are skipped for availability but still checked for safety/exclusions. Presence does not establish enough stock. NT$0 remains zero estimated additional spending and may allow missing water with a validated zero price. This differs from the proposal's informal pantry-only wording; strict cook-now makes the intended distinction explicit. Cook-now is a transient search control, like category; saved account preferences retain their compatible schema.

Four advisory form families cover nine canonical ingredients and twelve directed links: tomato/canned tomato/paste; garlic/powder; basil/dried basil; thyme/dried thyme. Source URLs and minimal factual basis are pinned in ingredient_relationships.json. Garlic salt and generic oil substitution are excluded. No reviewed recipe-specific substitution is admitted. Related forms are displayed beside specific pantry/recipe identities; a new hierarchy would add navigation without reducing ambiguity.

Hard filtering still produces the feasible set before deterministic pantry/cost ranking. Future semantic ranking must consume only that feasible set, preserve its identities and revision, and never revive excluded recipes. No embeddings, ML or RAG were introduced. No database migration, shared price/catalog write, source rewrite or production deployment occurred.

## Readiness and threats to validity

Phase 1 is ready for an initial academic report and Phase 2 work can begin on top of the hard-constraint boundary. The report must retain the coverage and evidence limitations. The benchmark covers this frozen catalog and purposively chosen inputs; it is not a probability sample, independent user study, nutritional assessment or allergen guarantee. Shared authorship of implementation/oracle, source curation/tag errors, stale future prices, small regional coverage, inferred quantities/prices, presence-only pantry, and portion-value versus full-package acquisition remain material limits. No measured real checkout accuracy or physical-device performance is claimed. Next: Phase 2 semantic relevance evaluation with feasible-set membership enforced, alongside a separately planned user study. Do not extend price research merely to improve these benchmark scores.

## Engineering and development verification

The [verification record](phase1-verification.json) records backend deployment b141361,
577 backend tests, 169 Flutter tests, clean Ruff/analyze and 91 Android release
safety checks. No attached Android device/emulator was available. A wrong
production line ceiling is detected by the independent comparison and restored.
The full research rerun produced byte-identical results and expectations while
external socket connections were forbidden.

Push CI 38199151989, PR CI 38199179752 and Android PR verification 38199179780
passed for the code commit. Railway development deployment
b4518bc1-fd34-4941-bf3a-27a01dcca301 is successful on that exact source commit.
Thirteen live search comparisons plus strict-boolean rejection, health and
ingredient-catalog checks passed. The complete casserole pantry returns one
strict result; missing water returns zero in strict mode but one at zero spend;
fresh tomato returns zero when canned tomato is required. Explicit exclusion,
egg restriction and component scope still reject the targeted recipes. Repeated
No limit responses match exactly. The main-sourced price worker's latest run is
successful and its command/schedule were not changed.

The Word development log gained one entry on pages 52–53; all 51 earlier pages
are pixel-identical, with old body/style parts preserved. The canonical renderer
required unavailable LibreOffice; installed Word's read-only PDF export and
bundled PDFium raster checks provided the successful fallback. QA PDFs/images
are verification intermediates, not additional deliverables.

PR 30 remains open and unmerged; public release stays 0.5.6+17. Changes after the
backend deployment concern Flutter formatting/regressions and verification
documentation; the deployed backend code is unchanged. Final-head check results
are available on the PR. No migration, shared data write,
production modification or manual Android release occurred.
