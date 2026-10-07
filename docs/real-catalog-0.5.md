# Reviewed real catalog 0.5

The pinned selection contains 212 active real Wikibooks recipes, including the two recipes already reviewed in PR22. This is a substantial transition to real food data, but **the requested target of approximately 300 has not been reached**. Quantity, identity, structure and rights gaps remain quarantined rather than being filled with invented values.

## Curation and vocabulary

All 3,798 Cookbook pages in the selected recipe discovery inventory were screened. Of these, 3,567 failed deterministic checks before final review; 231 received detailed normalization, constituent and rights review, including the two earlier reviews. The selection retains 212; 19 failed final domain/discussion/duplicate checks. In total, 3,586 remain quarantined. The decision ledger records page IDs, pinned revisions and individual reasons in `backend/app/data/real_catalog_audit.json`. Duplicate or near-identical recipes are withheld rather than counted twice. TheMealDB remains discovery-only.

The development pantry grows from the original 74 ingredients, through the explicitly activated PR22 baseline of 93, to 263 canonical identities. This release introduces 170 identities: 165 used in reviewed recipes and five evidenced only by official inventory review. Twelve additions also have official feed review. Fresh, dried, canned and cooked identities are kept separate where preparation changes the food, including compressed fresh yeast cakes; source cultivars and scallion spellings do not become duplicate pantry choices.

The inspected retained official inventory contains 12,736 rows: 4,436 Taichung, 8,220 MOA trade and 80 MOA rice. Across 997 distinct source labels/fields, 117 exact aliases are accepted and 880 are quarantined. The ledger retains both outcomes, including statuses, ornamentals, unknown forms and incompatible edible parts. It records policy-based quarantine rather than claiming every unresolved cultivar was individually identified. The new accepted food groups include avocado, orange, pineapple, papaya, guava, grape, strawberry, peach, plum, western pear, beet and glutinous rice.

Only western-pear trade labels price the western pear used by recipes; Asian pear cultivars remain separate and unapproved. Beetroot no longer inherits daikon. Finished round/long glutinous grain uses its own identity, never generic rice or paddy. [Official rice dataset 17092](https://data.gov.tw/dataset/17092) explicitly publishes retail prices per kilogram and wholesale prices per 100 kilograms. Native price bases, source dates and parent observations remain intact.

## Honest source quantities and rights

The smallest necessary schema change, `0006_reviewed_real_catalog`, adds an active flag and original source-measure text and allows unknown quantity, preparation duration and serving count. Its downgrade refuses to discard populated source measures, unknown values or inactive records. Historical migration tests use the schema under test and verify prior columns without assuming the newest ORM exists on old migrations.

Exact authored mass/count/SI quantities use Decimal with the existing precision checks. Unqualified cups/spoons, ranges, package counts, unspecified seasonings and incompatible dimensions are retained verbatim with an explicit pantry-required policy. They cannot receive a guessed purchase cost, even with a very large budget. Required ingredients without a defensible quantity or source measure remain quarantined. Optional ingredients retain their source status; optional preparation such as “optionally peeled” never makes the food optional. Exclusions and known positive constituent tags still include optional foods.

Of the 212 recipes, 196 contain a required source-only measure. Another limitation is an exact authored unit with no compatible reference, such as flour volume without a density. Those ingredients also need pantry coverage. The binary pantry model assumes the user has enough of each selected ingredient; it does not track pantry amounts or checkout package sizes. Costs apply to the authored batch, not a fabricated serving conversion. General Cookbook timing is retained in descriptions and cannot establish preparation duration: 210 new records therefore keep preparation unknown; 193 recipes keep yield unknown. Flutter renders these gaps and source measures directly.

Each permanent recipe preserves source page, exact revision, original wikitext, content hash, history, contributors, CC BY-SA 4.0 license and change notice. Discussion pages were checked for original-source credits. Imported older-cookbook/Wikipedia cases needing more rights work are individually quarantined. PR22’s existing timing and German origin credit remain unchanged. No images were copied. Known positive constituents and composition uncertainty are retained; ingredient labels do not certify medical allergy safety.

## Pricing and measured verification

The retained complete official snapshot was captured on 5 October 2026. Fresh local fetches timed out within the existing retry/timeout limits; no incomplete response was activated. Replay results are **retained official evidence**, not a successful fresh HTTP fetch. Raw-row capture dates remain unchanged during replay. Daily source synchronization keeps its command, schedule, bounded requests, consensus policy and source isolation.

In the isolated replay, the pantry plus actual active recipe dimensions contains 307 ingredient/unit pairs: 22 direct retail, 33 direct wholesale, one standard-unit egg estimate, zero yield estimates, 208 synthetic references and 43 unpriced dimensions. Required active recipe pairs total 257: 13 retail, 15 wholesale, one standard-unit estimate, zero yield, 185 synthetic and 43 unpriced. These are reference-availability statistics: a synthetic reference does not make an unspecified source quantity purchasable. No new density, yield, whole-item size or acquisition conversion was added.

Owned new development placeholders are explicitly 30 TWD per 100 g/ml or 10 TWD per piece, dated 6 October 2026 and labeled synthetic. These are demonstration values, not market research. Compatible direct official evidence still precedes standard-unit estimates, yield estimates and synthetic fallback; retail takes priority within an evidence class. Whole-product/cut acquisition ambiguity remains unpriced or fallback.

The normal API verifies zero-budget pantry coverage for all 212 recipes, low/ordinary budgets, missing ingredients, vegetarian/vegan behavior, restrictions, exclusions, deterministic repeat order and response bounds. Customer request HTTP is patched to fail in tests. Catalog loading uses four queries, rather than one query per recipe; isolated measurement was 57 ms. Responses remain capped at 100 and pantry/exclusion inputs retain their existing bounds. The 100 synthetic fixture files remain unchanged and available for CI.

Validation: 412 backend tests, Ruff lint/format checks, Flutter analysis, 138 Flutter tests and 91 Android release safety checks passed. Flutter tests include unknown source values at phone width. Runtime recommendation behavior remains database-only and deterministic; no embeddings, RAG, new provider or search infrastructure was introduced.

## Protected development rollout

PR22 was confirmed deployed before its first shared activation: the actual development database changed from 74 ingredients/100 synthetic/zero real recipes to 93 ingredients/100 synthetic/two real recipes. Its explicit activation repeated with zero additions. The development endpoint is checked explicitly; production is outside this rollout.

1. Commit and push migration 0006 and compatible code before applying it to shared development. The additive migration leaves existing data valid for the previous API.
2. Apply only schema 0006 to the verified development endpoint. Do not promote source-only recipes while the previous API is running.
3. Merge the reviewed PR only after CI passes, then wait for main API deployment and automatic Android CD. The source milestone floor is **0.5.0+12**, based on public 0.4.0/code11; CD still builds the exact merged main source with build-time overrides.
4. Verify the live API accepts nullable source metadata, then explicitly run `python -m app.data.promote_real_catalog --write --expected-host <verified-development-host>`. Default execution is dry-run. Staging, content/rights preflight, prices and fixture retirement share one transaction. Promotion is separate from API startup and daily pricing.
5. Replay only retained complete source evidence with original capture dates, or synchronize fresh complete feeds when reachable. Verify official/fallback provenance, 263 pantry choices, 212 active real recipes, zero active synthetic recipes and all 100 retained synthetic rows; repeat promotion/replay with zero writes.

Final shared/live observations and release/CI identities belong in the development documentation and the task’s machine-readable activation report. The figures above explicitly describe curation and isolated replay, not an assumed shared rollout. The next catalog stage should resolve individual savory-recipe identity/quantity and extra-attribution gaps and obtain compatible supermarket references, preserving the same conservative policy.

No significant functionality was removed in this development stage.
