# Pantry matching and budget modes

The initial measurements below are historical. The subsequent offline quantity
model and 300-recipe results are in [practical recommendations](practical-recommendations.md).

The evaluator separates hard ingredient and dietary safety from optional costability.
With the unchanged development catalog, empty pantry and NT$1,000 still returns
8 recipes; No limit returns 212. It does not manufacture quantities or free costs.
The prior 8 described complete purchase estimates, not the size of the recipe catalog.

## Contract

Send "budget": null for No limit. Omission is invalid. Existing numeric requests
and saved preferences retain their meaning. Zero permits no additional spending;
missing ingredients with a genuine zero reference can still qualify. Positive limits
exclude any recipe with an unknown missing quantity or incompatible/unavailable price.

Every mode first rejects inactive/empty recipes and applies existing declared tags,
positive vegetarian/vegan requirements, reviewed uncertain constituent restrictions,
and explicit exclusions (including optional and pantry-covered ingredients).
No limit retains canonical identities and authored measures even when quantity or
unit normalization is unavailable. Invalid nonpositive/nonfinite amounts remain rejected.

For each missing line, quantity, estimated_cost and pricing can be null.
Source_measure preserves the authored text and cost_unavailable_reason identifies
unknown quantity, unsupported unit or unpriced dimension. An incomplete
estimated_additional_cost is null, never a partial sum. The UI displays “Total cost
unavailable”. Known costs retain exact Decimal arithmetic and whole-TWD line ceilings.
Pantry coverage remains presence based; it does not certify stored pantry quantities.

Rank after the hard gates by required-ingredient coverage fraction (exact Fraction),
covered count, numeric-mode cost, missing count, normalized recipe name and ID.
No limit ignores cost as a ranking signal; empty pantry ties prefer fewer missing
ingredients, then name/ID. Future semantic scores can enter after these hard gates.
Customer evaluation uses canonical database identities only; no fuzzy matching,
training, recipe acquisition or price HTTP runs in requests.

Nullable preferences require migration 0007_nullable_budget, which preserves all
existing numeric values and the 0–1,000 check. Downgrade refuses to invent limits
for null preferences. Commit/push the migration before applying to shared development.
Flutter retains null through restore/edit/save/request and distinguishes it in its
session cache key. No new capability database columns are needed.

## Navigation

The primary Navigator observer treated every unnamed route as Home. Flutter's
restriction dropdown pushes an unnamed PopupRoute, causing Home to highlight.
Only named PageRoutes now update page state. Dropdowns, menus, dialogs and sheets
retain the underlying section, including a transient route named like a primary page.
The widget regression failed before the fix, then passed through open/dismiss/select
and a named dialog.

## Catalog audit

The development audit on 2026-10-08 found 263 ingredients, 212 active Wikibooks
recipes and 100 inactive fixtures. Empty-pantry numeric exclusions are mutually
exclusive: 140 quantity only, 8 price only, 56 both, 8 complete. There are 922
source-only required lines, 113 lines without a compatible current reference,
42 unpriced required dimensions and zero unsupported stored units. No empty-pantry
recipe was excluded by the NT$1,000 amount itself or a requested restriction.

All 212 are pantry/no-limit usable; only 8 have a complete empty-pantry cost.
With the documented 12 common pantry ingredients, No limit yields 212,
NT$100 yields 18, and zero yields 10. The catalog and prices were not rewritten.
See recommendation-modes-audit.json for measurements and deterministic ranking examples.

## TheMealDB research audit

26 official first-letter pages yielded 790 unique candidates without failures,
with 1,144 distinct authored labels. Against the 263 operational identities,
210 labels map directly, 89 through reviewed aliases, and 845 remain unresolved.
Three plural/spelling aliases were reviewed: walnuts → walnut, hazelnuts → hazelnut,
breadcrumbs → bread crumbs. Generic flour and prepared/form substitutions remain unresolved.
These aliases increase identity-complete pantry review candidates from 37 to 39.
All 790 have instructions; 780 retain nonempty measures on every ingredient.
Only 2 candidates have fully normalized catalog-precision quantities.
One (Pumpkin Jam) has a complete NT$128 development reference estimate. The other
(Mamoul) remains unpriced for sunflower oil measured in grams. These are simulated
budget candidates, not newly active recipes; no source density is invented.

Capabilities describe candidates, not permission to promote. No TheMealDB recipe
was activated. Reviewed ingredient/restriction and source rights approval remain
necessary. The official [API guide](https://www.themealdb.com/api.php) permits the
test key for development/education; the [terms](https://www.themealdb.com/terms_of_use.php)
require subscription for app-store publication and distinguish third-party content.
Retain minimal source IDs, content hashes and authored measures; raw acquisition caches
stay outside the repository. Development/research-only retention is appropriate here.

The frozen character TF-IDF matcher remains advisory. On 84 seen reviewed aliases
its top-one/top-three retrieval is 84/84; string similarity is 51/84 and 71/84.
On 5 label-disjoint aliases TF-IDF is 3/5 and 5/5 versus string similarity 5/5
and 5/5. This is a tiny spelling retrieval test, not held-out ingredient accuracy
or a basis for automatic identity acceptance. Unresolved suggestions lack ground truth.
No new ML training, runtime matcher or automatic ontology mutation was added.

## Reproduce

From backend, with the existing development configuration and verified host:

    python -m app.data.recommendation_audit --expected-host ep-jolly-forest-b3r3tnoz.c-4.ap-southeast-1.aws.neon.tech --report C:/temp/catalog-audit.json
    python -m app.data.recipe_capabilities --acquire --cache C:/temp/mealdb-cache.json --vocabulary C:/temp/catalog-audit.json --matcher --report C:/temp/mealdb-audit.json

Omit --acquire to replay a frozen cache. The report records input/vocabulary
checksums and fixed capture time; replay is byte deterministic. Shared catalog
audit uses an explicit read-only transaction. CI uses authored deterministic
fixtures, never live source data. Run backend pytest/Ruff, Flutter analyze/tests
and scripts/test-android-release.ps1 before deployment.

## Development verification

Implementation 2ce276e follows starting commit 9ebe8d7 (merged PR 25). PR 26
contains this milestone. Public release remains 0.5.3+14; no manual release or
source version bump occurred. Development migration 0007 was applied only after
the migration was committed and pushed. Its pre/post checks preserve recipe,
ingredient, price, observation and daily-reference counts; numeric preferences
retain their values. No recipe or price activation occurred.

Railway development API deployment 07041514-336c-4b9b-96ee-d863df635ef1 passed
build, normal pre-deploy migration and health checks. It follows experimental,
with Wait for CI still enabled and the existing 2-vCPU/1-GB limits. Production
was not changed. Hosted health reports ok. Repeated stateless requests reproduce
empty-pantry No limit / NT$1,000 / zero counts of 212 / 8 / 0, and common-pantry
No limit / NT$100 / zero counts of 212 / 18 / 10. Explicit egg exclusion yields
110 recipes. Every returned known line passes the exact whole-TWD ceiling and
sum checks; unknown lines and incomplete totals remain null. The API returns
at most 100 rows while total_feasible reports the complete candidate count.

The final implementation passes 508 backend tests, Ruff and formatting,
145 Flutter tests, Flutter analyze and 91 Android release safety checks.
Implementation CI run 37710975010 and release safety run 37710975023 pass.
Socket-blocked tests exercise both modes without customer external HTTP.
The navigation regression first reproduced the failure, then passed with the
observer fix. Frozen source replay is byte-identical; the final code review
found no additional blocking implementation issue.

The requested Word development history has one appended entry. Original body
XML and section properties are unchanged; all 41 historical pages are pixel-identical
to a fresh baseline, and the two appended pages pass visual review. PR 26 remains open while the pre-existing worker
failure below is unresolved, despite the user's permission to merge after
verification. No branch was created, switched, deleted or rebased.

## Existing worker failure

The 2026-10-07 22:34 Taipei cron execution 9de079ae-96fc-4288-aa1d-a74954c87d3d
failed after 2m58s. MOA trade page 7 timed out twice with 6,000 partial rows
retained. Taichung and rice completed. Trade references were withheld, preserving
the previous complete references. Exit code 1 correctly marks the incomplete job.
Earlier manual attempts failed similarly. Two bounded laptop probes (100-row
offset page and one-day page) each failed after about 32 seconds.

No small verified request fix emerged. Do not mask the failure, promote partial
averages or increase retries blindly. A separate bounded MOA acquisition recovery
would need endpoint/transport comparison or revised pagination, then complete-fetch
and idempotence verification. The worker schedule, command, resources and price
policy are unchanged; this milestone does not restart price research.

## Research decision

Proceed to formal Phase 1 evaluation by mode, including quantity/price censoring
in numeric-budget cohorts, then Phase 2 semantic ranking. Pantry/no-limit evaluation
has 212 usable recipes. Universal empty-pantry hard-budget coverage remains limited
by source quantities; that is a measurable catalog limitation, not a reason to hold
all recommendation research behind pricing.
