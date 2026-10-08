# Practical recipe browsing and approximate costs

Development stays on `experimental`, unmerged; public Android stays `0.5.4+15`.
This milestone improves estimated portion costs for the entire authored recipe
batch. Full shopping-pack checkout prices are outside its scope.

## Measured result

The [quantitative audit](practical-recommendations-audit.json) compares the prior
implementation at `24dbc3d` and this implementation on the same read-only
development snapshot, followed by isolated SQLite activation of frozen inputs.

| Capability | Before | After |
|---|---:|---:|
| Active reviewed recipes | 266 | 300 |
| Canonical pantry ingredients | 276 | 307 |
| Empty pantry, No limit | 266 | 300 |
| Empty pantry, NT$1,000 | 8 | 86 |
| Empty pantry, zero spend | 0 | 0 |
| Twelve common pantry foods, NT$1,000 | 24 | 104 |
| Twelve common pantry foods, zero spend | 11 | 11 |
| Fully costable recipes | 8 | 86 |
| Unknown-quantity blocker lines | 1,191 | 371 |
| Unpriced blocker lines | 133 | 78 |
| Unpriced required dimensions | 45 | 43 |

The remaining 214 recipes remain useful in No limit or with appropriate pantry
coverage. Incomplete totals remain null. Pricing is sufficient to begin formal
Phase 1 evaluation stratified by pantry coverage, budget mode and estimate quality.
It does not establish precise checkout affordability for all 300 recipes. Further
universal retailer acquisition need not block evaluation or semantic retrieval.

## Source and identity review

`practical_catalog.json` adds 26 USDA recipes and eight Wikibooks adaptations:
31 savory meals/sides/preparations and three sweet preparations. Soups, chicken
casseroles, stir-fry, tuna melts, beef with rice, baked fish, salads, and Ethiopian
and Rwandan stews add useful variety. Thirty-one distinct ingredient forms become
pantry identities. Matching uses reviewed exact identities, not a new fuzzy model.

USDA's 2013 [A Harvest of Recipes with USDA Foods](https://fns-prod.azureedge.us/sites/default/files/resource-files/HarvestofRecipes.pdf)
is pinned by PDF page and SHA256
`36582eae02afef1fbb3e9b5ae3e1a2409c73bb84a60e8c40d53e486fad56169e`.
All 41 recipes were screened; 15 were not selected, including egg-mix recipes,
composite sauces, unspecified yeast packages and ambiguous prepared beans.
Only ingredient/measure/yield/method facts are retained. Instructions are
independently worded and credited to USDA and identified contributors. No photos,
nutrition tables or descriptive text are copied. Contributions are not assumed
public domain. Customer attribution shows this content basis separately from
Wikibooks' CC BY-SA license/history. Wikibooks revisions retain original text,
hashes, discussion checks and attribution. Cashew chicken remains quarantined:
its method needs oil absent from the ingredient list and a fried-rice serving
requires separate review. Chickpea-omelette image captions were removed from
parsed instructions. Canned/raw/cooked forms, fillets, skinless meat, cheese,
spread and generic vinegar retain separate identities and composition uncertainty.

## Offline quantity and price policy

The model uses 77 frozen food/portion records from the
[official USDA SR Legacy CSV archive](https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip),
SHA256 `b80817294b8850530aaedf2e515c02593b1824f763a0ff356e5c2081643e6fd0`.
This is household-weight evidence, not Taiwan price ground truth. Food/form-specific
published weights support cups, spoons, cloves, slices, celery stalks, egg components
and selected produce counts. Declared sizes are retained; larger compatible portions
are chosen when size/packing is absent. Fresh herbs do not use dried-herb weights.
Unspecified cups use 250 ml (including US recipes), spoons 15/5 ml, then a 15%
quantity margin. Pinches use published dash weights or an explicit one-eighth-tsp
proxy. Standard mass/volume conversions remain exact.

An authored package weight is the total: “2 cans (about 30 ounces)” becomes
978.059 g after exact conversion and the margin, without multiplication by two.
Net mass receives no drained-liquid credit. Missing package sizes, heaping
spoonfuls, bunches and unbounded frying oil remain unknown. Every duplicate
ingredient part must be supported; unsupported parts cannot silently disappear.

Ordinary unmeasured salt/black pepper can use an explicit economic allowance:
twice the largest authored per-serving dose among 20 salt and 13 pepper cookbook
facts, then the quantity margin. Unknown yields use the largest batch dose twice.
These are cost assumptions, not cooking instructions or proven upper bounds.
Generic seasoning allowances are disabled for preservation, brining and curing.

| Quantity margin | Median absolute percentage error | Underestimation | Median complete cost |
|---|---:|---:|---:|
| 0% | 13.2% | 75.6% | NT$91.5 |
| 15% selected | 14.7% | 40.0% | NT$105 |
| 25% | 23.2% | 26.7% | NT$110.5 |

This diagnostic uses only 45 authored parallel household/gram measures across 13
ingredients. It is nonrepresentative and not checkout validation; no training or
calibrated confidence is claimed. One estimate exceeds twice its authored
equivalent at 15/25%. All three margins return 86 empty-pantry NT$1,000 matches.
The 15% policy limits ordinary overestimation while reducing underestimation.

Existing higher-quality Taiwan references and price-model-v2 remain preferred.
Seven scoped category references cover roast beef, turnip, squash, cooked grains,
bread and soy milk. Cooked grains receive no water/yield price discount; milk
beverage donors inform soy milk's price without changing its soy identity. The
existing upper-median/10% price policy is unchanged. Unsupported new forms and
dimensions receive 28 final fallback references at 30 TWD/100 canonical units,
explicitly unvalidated placeholders. No existing evidence is archived or altered.

Operational estimates use the existing `ImportedRecipe.data.quantity_estimates`
namespace. Original source hashes, ingredients, quantities and measures remain
unchanged. Each payload preserves source/context binding, input hash, portion IDs,
source URLs, exact factor strings/unrounded arithmetic, margin, upward 0.001-unit
boundary and checksum. Numeric padding (`1`/`1.000`) preserves replay. Invalid or
stale bindings fail closed. A modeled quantity lacking a price is reported as
unpriced and retains its quantity model. The existing zero-valued water reference
can prove zero portion value without inventing an unknown water amount; other
unknown paid ingredients never become free.

Requests read only precomputed database evidence, with no web/data loading or
generation. Exact Decimal line values receive mathematical whole-TWD ceilings;
display/filter totals sum those same lines. The UI shows **Approx. NT$X** for
modeled/fallback prices or quantities, retains authored measures and gives one
concise explanation. Unknown totals remain unavailable. Restrictions and explicit
ingredient exclusions remain hard filters in every budget mode.

## Continuous browsing and verification

One lazy scrolling list automatically appends API pages of 100. Indexed meal
controls and large Previous/Next recipe buttons are removed. Append preserves
scroll and expansions; refresh resets the viewport and invalidates suffix caches.
Late pages cannot mix constraints. A full feasible catalog/quote hash prevents
mixing changed revisions. Failures preserve results and retry the same offset.
The eight-page/five-minute session cache and cooldown behavior remain compatible.

Tests reach all 300 unique results and open the final recipe, exercise stale inputs,
changed quotes/catalog, retry/cache behavior, source-preserving activation and
replay, all-pantry zero spend, exclusions/restrictions and exact cost sums. The
500-card structural test mounts fewer than 12 nearby cards. Local already-loaded
backend evaluation takes about 0.5 seconds for 300 recipes including the catalog
hash; database/network latency are excluded. No Android FPS improvement is claimed:
the available emulator previously stayed ADB-offline. The unrelated MOA trade
outage does not affect this offline work; worker command/schedule stay unchanged.

## Reproduction and controlled development activation

Run backend `pytest`, `ruff check .`, `ruff format --check .`; root `flutter analyze`,
`flutter test` and `scripts/test-android-release.ps1`. CI uses frozen fixtures.
Commit/push code and data before shared activation. No migration is needed.

From `backend`, use the existing development configuration and verified host:

```powershell
$devEndpoint = 'ep-jolly-forest-b3r3tnoz.c-4.ap-southeast-1.aws.neon.tech'
python -m app.data.promote_discovery_catalog --bundle practical --expected-host $devEndpoint
python -m app.data.promote_discovery_catalog --bundle practical --expected-host $devEndpoint --write
python -m app.data.promote_practical_prices --expected-host $devEndpoint
python -m app.data.promote_practical_prices --expected-host $devEndpoint --write
python -m app.data.promote_quantity_estimates --expected-host $devEndpoint
python -m app.data.promote_quantity_estimates --expected-host $devEndpoint --write
python -m app.data.audit_practical_catalog --expected-host $devEndpoint --report practical-audit.json
```

Inspect each dry run before its write. The catalog promoter first validates all
frozen hashes/forms/rights in isolated SQLite, refuses changed imports or inactive
reactivation, and appends reviewed additions. Each writer owns one transaction.
Replays add no recipes/prices and change no estimates. Scoped price promotion uses
`replace_all=False`, preserving unrelated model references. Do not run broad model
promotion to install this supplement. Development activation and final verification
are recorded in the audit. Production remains untouched. Proceed to formal Phase 1
evaluation with quantity censoring and fallback-quality strata, then semantic work.

## Verified development result (before the approved cooking follow-up merge)

Implementation `10c9804` passed backend/Flutter CI and Android safety CI; Railway
development API deployment `cc085adf-c07a-40b9-a58a-14d538f00581` succeeded.
One guarded transaction on 8 October 2026 appended 34 recipes, 31 ingredients,
seven category references and 28 fallback dimensions, and stored 1,172 estimates
across 262 recipes. Ordered checksums preserved all old catalog records, 1,455
prices, 1,192 daily references, 71,120 observations and 20,939 source rows, allowing
only the documented operational quantity namespace in old imports. Replay added
or changed nothing. A fresh read-only session confirmed all simulation counts.

Hosted checks returned 300 unique recipes as 100/100/100/0 under one revision;
all six budget/pantry modes replayed identically. Empty-pantry NT$1,000 returned
86 explicitly approximate results; common-pantry NT$1,000 returned 104; zero
spend remained 0/11. Exact line ceilings, total sums, ingredient exclusions and
beef restrictions passed. Single hosted requests took 2.26–3.03 seconds after
the first 7.41-second request; these include network/database time and are not
Android frame measurements. The audit retains the individual measurements.

Local verification passed 545 backend tests, Ruff/formatting, Flutter analyze,
151 Flutter tests and 91 Android release-safety checks. PR #28 remains open and
unmerged on `experimental`; the public release remains `0.5.4+15`. Production was
not accessed or modified. The existing MOA worker failure is separate from this
successful API deployment, and its schedule/command remain unchanged.

The milestone is ready for user-approved merge and formal Phase 1 evaluation.
Evaluate quantity censoring and evidence-quality strata explicitly: 214 recipes
still lack complete empty-pantry costs, and final placeholder prices do not
establish real checkout affordability. Additional Android device measurements
remain useful, but no Android performance improvement is claimed.
