# Reviewed catalog expansion and full discovery

This entry records the prior PR #27 stage. The subsequent 300-recipe/continuous
browsing milestone is documented in [practical recommendations](practical-recommendations.md).

This stage expands the development catalog with 54 additional reviewed Wikibooks
preparations and makes every feasible recipe reachable in bounded result pages.
It starts from experimental `e6de36f`, 212 active recipes, 263 operational
ingredients and public Android 0.5.3+14. PR #26 was closed, unmerged, in favor
of PR #27 at the user's request. The user authorized merging #27 after successful
verification, CI and deployment checks. No extra branch was created.

## Acquisition and review

The retained 3,798-page Wikibooks corpus was screened again. The previous offline
curation rule rejected a recognized ingredient when its author supplied no numeric
quantity. Promotion already supports an honest source-only pantry requirement;
the customer evaluator now supports No limit. Removing this offline rejection
does not assign an amount, conversion or price. Unknown costs remain null and
numeric budgets still reject unknown missing costs.

The first pass produced 80 new candidates. Sixteen explicit spelling/preparation
aliases unlocked another eight. Final instruction, identity/form, composition,
discussion, attribution and duplicate review selected 54 and quarantined 34.
Preparation aliases do not convert a product into another form. For example,
reduced-sodium soy sauce retains soy-source uncertainty; canned salmon, cream of
celery soup and orange marmalade cannot inherit raw-food references. A source
link to potato was corrected to the author's explicit sweet potato. The authored
salt-and-pepper line was split into both requirements. Required method water
was retained with unknown quantity in two recipes.

New ingestion identities are anise seed, blackberry, caraway seed, cured olive,
curry leaf, dried mint, green tea, lime juice, mozzarella cheese, orange blossom
water and rose water. Shallot and white wine vinegar were already in reviewed
ingestion vocabulary but were not operational ingredients. Activation therefore
adds 13 pantry choices. No price, density, count mass or package size is added.
Restriction review preserves known positive tags and packaged-food uncertainty;
cheese/bread recipes do not acquire unsupported vegetarian/vegan claims.

The append-only `backend/app/data/discovery_catalog.json` pins the recipe and
discussion revisions, original source text, authored measures, exact identity
decisions, source categories, hashes, review decisions, license/history URLs and
change credit. Existing reviewed manifests are unchanged. Exact aliases become
available to ingestion only when their target is a reviewed canonical food.
The existing advisory matcher is reused; no new ML is trained and no fuzzy
suggestion grants automatic promotion authority.

The selected additions include 29 savory meals/sides, 12 sweet preparations and
9 drinks, plus 4 savory sauces/ingredient preparations (manual culinary grouping,
not inferred database cuisine labels). They include East/West African, Persian,
Algerian, Italian, Japanese and South Asian preparations. These roles describe
the selected source recipes; they are not a claim that every preparation is a
balanced main meal. Database cuisine stays unspecified when it was not reviewed.
The 500-recipe ambition was investigated, not forced. Remaining identity/form,
authored-alternative, missing-component, structural and additional-rights gaps
stay quarantined.

Wikibooks is selected because pinned text is available with explicit
[CC BY-SA rights and contributor attribution](https://en.wikibooks.org/wiki/Wikibooks:Welcome).
TheMealDB's 790 previously acquired candidates remain research-only: published
production use requires the appropriate key under the
[official API guidance](https://www.themealdb.com/docs_api_guide.php), and source
composition/third-party rights still need review under its
[terms](https://www.themealdb.com/terms_of_use.php).
Schema.org markup can describe a recipe but does not itself grant republication
rights. Broad retailer/site scraping adds review cost without a defensible gain
for this bounded milestone. No paid account or new acquisition infrastructure is used.

## Reproduction and controlled development activation

CI requires no external data. Every selected source revision is in the bundle.
`reviewed_selection` rechecks content hashes and all normal promotion gates in
disposable SQLite before touching the target. `promote_discovery_catalog`
defaults to dry-run, validates staged revisions and inactive/changed existing
recipes, then stages/promotes atomically. Replay appends nothing. It never edits
existing recipes, seeds prices, retires records, migrates or runs at API startup.

Run from `backend`, using the existing configured development environment:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_discovery_catalog.py
.\.venv\Scripts\python.exe -m app.data.promote_discovery_catalog --expected-host <verified-development-host> --report <dry-run-report.json>
# Only after the pinned implementation is committed and pushed, and dry-run reviewed:
.\.venv\Scripts\python.exe -m app.data.promote_discovery_catalog --expected-host <verified-development-host> --write --report <activation-report.json>
.\.venv\Scripts\python.exe -m app.data.recommendation_audit --expected-host <verified-development-host> --report <capability-report.json>
```

The host guard rejects production-shaped or mismatched targets. Use the normal
database-only evaluator for before/after capability and mode counts. Capture
ordered complete-row SHA-256 hashes of `ingredient_prices`,
`daily_price_references` and `price_observations` and compare after activation;
compare all pre-existing recipe rows by ID. This records preservation rather
than silently adjusting observations to fit the catalog. This catalog slice adds
no migration. PR #27 also carries forward the previously tested/applied additive
`0007_nullable_budget` migration from superseded #26; it is not applied twice.

## Full-catalog browsing

`POST /api/v1/recommendations` adds strict integer `offset` (0–100,000), default
zero. `limit` remains bounded at 100. All safety/cost gates and the existing
deterministic ranking execute before slicing. `total_feasible` describes the
complete eligible catalog, including later pages. Pinned tests retrieve
100/100/66/0 rows at offsets 0/100/200/300 without duplicates or omissions.

Flutter shows Previous/Next recipes and the displayed range/total. A result page
contains at most 100 recipes; within it, the existing continuous lazy list and
five-recipe shortcuts remain. Session cache keys include pantry, restrictions,
budget mode and page offset, with eight pages maximum and five-minute expiry.
Refresh starts at the first page, stale inputs disable page changes, failed page
requests preserve the displayed page, and a page emptied by a catalog change
offers a return to the first page. The catalog can change between requests;
refresh obtains the current ranking. No customer request fetches sources or
trains models. No limit does not bypass dietary or ingredient exclusion gates.

## Navigation and measured layout improvement

The selected group has a transparent background, thin amber/orange border,
larger icon and bold label. Touch targets remain at least 48 pixels, parchment
and farm scenery remain, and reduced motion removes transition duration.
The previous fix that only named PageRoutes change the primary selection is
retained. Opening/dismissing/selecting the Your Needs restriction popup and
a transient Home-named dialog are covered by the existing red/green regression.
Main's old observer explains the behavior in the older public build; the new
APK still requires an Android smoke check. Unit tests are not device proof.

On Windows Flutter's host widget-test engine, the same 600-paragraph recipe with
20 missing ingredients and conversion evidence was run three times before/after.
Eager cooking layout opened in 472/475/486 ms; lazy sections in 366/361/381 ms:
median 475 → 366 ms (23%). Mounted Text widgets dropped 163 → 68 and the long
SelectableText is deferred from one mounted instance to zero on initial opening.
The 500-result list mounts fewer than 12 nearby cards before/after scrolling;
it already did so and was retained. Tests scroll to every source/license link
and invoke the launcher, preserving complete source evidence and instructions.
The zero-pixel scroll cache uses the pinned Flutter SDK's current API.

The existing Android AVD stayed ADB-offline after saved-state and cold boots,
despite a successful WHPX availability check. No physical device or available
cloud emulator was connected. Task emulator processes were stopped. There is
no claimed Android frame-time, scrolling or navigation confirmation. Device
validation is a material remaining limitation; the host measurements support
only the targeted layout improvement, not production FPS.

## Worker and verification

Railway's 7 October 22:34 Taipei price-sync run still failed on MOA trade page 7
after 6,000 partial rows. Partial rows activated zero trade references; complete
prior references, Taichung and rice remain isolated. Two new laptop probes of
the first row (four-day and one-day windows) also timed out twice: 22.20 and
22.16 seconds, four bounded HTTP attempts total, zero database access or writes.
This is broader than the original page-7 failure. No small verified endpoint
repair emerged; retries, schedule, command and promotion rules remain unchanged.
This upstream outage is tracked separately from the verified catalog/UI work.

Local verification: 515 backend tests, Ruff and formatting; complete Flutter
analysis, 149 Flutter tests and 91 Android release-safety checks. Implementation
CI and Android safety passed; Railway deployment `24caa057-764d-40b1-b259-5ce67ce49633`
is active and healthy. Guarded activation added 54 recipes and 13 ingredients;
write replay added zero. All 312 pre-existing recipe rows and complete ordered
price-table hashes were preserved. Production data was not modified.

The development evaluator and hosted API agree on the following results:

| Measure | Before | After |
| --- | ---: | ---: |
| Active reviewed recipes / No limit, empty pantry | 212 | 266 |
| Operational pantry ingredients | 263 | 276 |
| Empty-pantry complete costs / feasible at NT$1,000 | 8 | 8 |
| Common pantry, No limit | 212 | 266 |
| Common pantry, NT$100 | 18 | 19 |
| Common pantry, zero additional spend | 10 | 11 |
| Required source-only quantity lines | 922 | 1,191 |
| Unpriced required ingredient/unit pairs | 42 | 56 |

The common pantry is salt, sugar, butter, egg, water, plain flour, black pepper,
cooking oil, milk, olive oil, baking powder and brown sugar. New Simple Flatbread
is fully covered by that pantry; other new recipes retain source-only quantities.
Hosted requests returned all 266 unique recipes in 100/100/66 pages, repeated
responses matched exactly, egg exclusions held, and each known cost equaled the
mathematical whole-TWD ceiling and the displayed sum. Unknown totals stayed null.
Numeric budgets did not acquire guessed quantities or free missing ingredients.

The reproducible before/after capability audit, complete price hashes, activation,
replay, hosted checks and measurement limits are in `catalog-discovery-audit.json`.
Its implementation CI/deployment IDs describe the tested code; final documentation
CI/deployment and merge/release status remain recorded by PR #27 and GitHub Actions.
The required Word history receives one appended development entry.
No dependencies, new services, price models or manual source-version bumps are added.

Next: formal Phase 1 evaluation stratified by No limit, numeric budget and pantry
coverage, including quantity censoring; then Phase 2 semantic retrieval behind
the unchanged hard gates. More downloaded rows are not a substitute for review.

No significant functionality was removed in this development stage.
