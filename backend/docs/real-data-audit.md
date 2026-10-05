# First real-data audit

Measured at **2026-10-05T07:42:39.023358+00:00** using `python -m app.data.ingestion.cli audit`. No database writes, shared migration, catalog promotion or public release occurred.

## Recipes

| Measure | Observed |
| --- | ---: |
| Official a–z queries | 26 |
| Fetched / unique recipes | 790 / 790 |
| Fully normalizable / quarantined | 0 / 790 |
| Unique source ingredient names | 946 |
| Canonical ingredients with at least one normalized requirement | 50 |
| Unsupported measure occurrences / distinct strings | 6177 / 519 |
| Unmapped ingredient occurrences / distinct raw strings | 4954 / 1036 |
| Malformed rows / duplicate IDs | 0 / 0 |

All recipes remain staged candidates. No recipe currently passes **every** ingredient and measure check; accepted partial requirement rows do not establish a usable complete recipe. Structured servings/prep and restriction/content-rights reviews are also still required. Counts are outcomes of the conservative mapping/unit policy, not a claim that the source recipes are unusable after curation.

Most frequent unsupported strings:

- `1 tsp`: 278
- `1`: 253
- `1 tablespoon`: 251
- `2 tablespoons`: 182
- `2`: 152
- `Pinch`: 151
- `2 tsp`: 142
- `1/2 tsp`: 134
- `1 tsp `: 132
- `1 cup`: 125
- `1 chopped`: 119
- `To taste`: 118
- `2 tbs`: 107
- `4`: 101
- `1 tbs`: 98

Most frequent unmapped ingredient strings:

- `Olive Oil`: 185
- `Pepper`: 110
- `Flour`: 90
- `Plain Flour`: 67
- `Baking Powder`: 66
- `Coriander`: 66
- `Lime`: 64
- `Caster Sugar`: 59
- `Lemon`: 58
- `Red Pepper`: 58
- `Thyme`: 55
- `Red Chilli`: 53
- `Vanilla Extract`: 52
- `Oil`: 51
- `Tomato Puree`: 51

Unqualified spoons/cups/fluid ounces, bare non-egg counts, prep words, packages and discretionary amounts are not guessed. Generic oils/peppers, flour variants, compound products and ingredients outside the existing vocabulary stay unmapped. Source tags never classify allergies/diets.

## Official Taiwan price sources

| Dataset | Live request outcome | Fetched/mapped counts, coverage, oldest/newest dates, stale/rejected counts |
| --- | --- | --- |
| 84539 retail | Official source request failed (URLError) | Unavailable; no JSON rows received |
| 8066 wholesale | Official source request failed (URLError) | Unavailable; no JSON rows received |
| 17092 retail/wholesale rice | Official source request failed (URLError) | Unavailable; no JSON rows received |

Initial endpoint probes returned HTTP 502; retries also timed out or raised URL errors. Official metadata pages were accessible and supported the parser schemas/units, but that is **not** a successful live price import. The bounded MOA requests ask for 1000 rows, not the complete history. Price freshness, mapped/rejected counts and retail/wholesale coverage cannot be measured without a valid response.

**Measured compatible recipe ingredient / official price intersection: 0 of 50 partial normalized canonical ingredients in this run.** No official observations were obtained, so this does not establish zero coverage in the government datasets. Egg count requirements would not be covered by prices per gram merely because their names match.

## Next safe boundary

The two-table provenance migration and importer are tested locally only. After approval/merge and normal Railway migration/deployment, rerun the audit from an environment that can reach the official endpoints. Then stage explicitly, curate reviewed records and inspect an append-only promotion dry-run before any catalog changes. Existing synthetic fixtures/shared catalog remain intact. Obtain an appropriate TheMealDB production supporter key and review third-party content rights before distributing imported recipes.

## Official source references

- [TheMealDB V1 guide](https://www.themealdb.com/docs_api_guide.php) and [terms](https://www.themealdb.com/terms_of_use.php).
- [Taichung retail dataset](https://data.gov.tw/dataset/84539); [BSMI Taiwan jin definition](https://www.bsmi.gov.tw/wSite/public/Data/f1389840395062.pdf).
- [MOA trading dataset](https://data.gov.tw/dataset/8066) and [official API guidance](https://data.moa.gov.tw/open_detail.aspx?id=037).
- [MOA rice dataset](https://data.gov.tw/dataset/17092) and [official field/unit documentation](https://data.moa.gov.tw/open_detail.aspx?id=266).

# Multi-source follow-up audit

Measured at **2026-10-05T08:50:09.700920+00:00** with the bounded default audit: 26 TheMealDB queries, 12 explicit Wikibooks Cookbook revision pages and all three official Taiwan price sources. No database writes, migration, catalog promotion or release occurred in this audit. The active synthetic catalog is unchanged.

## Recipe results

| Measure | TheMealDB | Wikibooks |
| --- | ---: | ---: |
| Fetched / unique candidates | 790 / 790 | 12 / 12 |
| Fully normalizable / quarantined | 0 / 790 | 0 / 12 |
| Unique source ingredient names | 946 | 91 |
| Canonical ingredients mapped | 102 | 15 |
| Canonical ingredients with normalized requirements | 82 | 12 |
| Unsupported measure occurrences | 5233 | 50 |
| Unmapped ingredient occurrences | 2929 | 75 |
| Malformed / duplicate records | 0 / 0 | 0 / 0 |

Compared with the first TheMealDB audit, unsupported measures fell **6177 → 5233** (15.3%), unmapped ingredient occurrences **4954 → 2929** (40.9%), and partial normalized canonical coverage rose **50 → 82**. The combined batch contains **802 candidates, 0 fully normalizable recipes, 802 quarantined records**, and **116 ingestion canonical definitions**; the original 74 active seed ingredients are unchanged.

The new rules use exact curated aliases, explicit metric/US volume standards, reviewed whole-item counts, preparation suffixes and source-authored exact SI alternatives. Unqualified spoons/cups, discretionary quantities, packages, ranges and ambiguous ingredient names remain blocked. No density or package conversion is inferred. Restriction metadata describes known constituents and still requires human review.

Frequent remaining TheMealDB measure blockers: `1 tsp` (278), `1 tablespoon` (251), `2 tablespoons` (182), `Pinch` (151), `1` (150). Remaining identity blockers: Pepper (110), Flour (90), Coriander (66), Oil (51), Beef (34). Wikibooks also contains alternatives, templates and ingredient layouts outside the deliberately small parser.

## Human curation queue

The JSON audit exports the top 20 candidates by normalized fraction, then issue count, ingredient count and source/ID. It retains raw rows, hashes, license status and unit-compatible price counts. **26 recipes have only one or two unresolved ingredient rows**; this is a curation signal, not permission to promote.

| First candidates | Normalized rows | Unresolved rows |
| --- | ---: | ---: |
| Mamoul (Eid biscuits) | 5 / 6 | 1 |
| Brazilian carrot cake | 7 / 9 | 2 |
| Muraba-E-Kadu (Pumpkin Jam) | 3 / 4 | 1 |
| Beef Banh Mi Bowls with Sriracha Mayo, Carrot & Pickled Cucumber | 6 / 8 | 2 |
| Cinnamon Roll Cookies | 5 / 7 | 2 |

All five are TheMealDB candidates. Rights, structured recipe metadata, restrictions, storage precision and all remaining rows still need explicit review. Same-name recipes from different sources remain separate.

## Taiwan connectivity and price coverage

| Source | Outcome | Price metrics |
| --- | --- | --- |
| Taichung retail 84539 | URLError / TimeoutError | Unmeasured |
| MOA wholesale 8066 | URLError / TimeoutError | Unmeasured |
| MOA rice 17092 | URLError / TimeoutError | Unmeasured |

Official metadata still lists the configured endpoints; no replacement endpoint was verified. Python probes timed out during TLS handshakes, and independent Windows HTTP probes also timed out before receiving JSON. Bare and documented query forms failed locally. This cannot distinguish a remote outage from network routing/access restrictions.

Fetched/mapped counts, unique priced ingredients, retail/wholesale counts, oldest/newest observations and stale/rejected counts are **unavailable for each source**. The obtained sample intersects **0 of 82** normalized canonical ingredients because it contains no price observations. **Fully priced recipe coverage is unmeasurable** (`fully_priced_recipes: null`), not a conclusion that government datasets provide zero coverage.

The fetcher retains TLS verification, bounded timeouts/two attempts, official-host validation, source isolation, configurable official URLs and bounded MOA `$top`/`$skip` pagination. Partial or truncated coverage is explicit. Existing retail > wholesale > legacy, newest-compatible-observation, Decimal and observed-date rules remain intact.

## Verification and next boundary

- Backend: **278 tests passed**; Ruff lint and format passed. Offline fixtures cover both recipe sources, provenance/rights gates, conservative normalization, partial failure, bounded fetching, staging/promotion safety and runtime independence from external ingestion.
- Android release safety: **91 checks passed**, with publication stubbed. No new public release was created. PR #17 main CI/CD succeeded and public **0.2.5+7** points to merged source `546bc4f9ea94458c2059f2ba2b7d03117e0a03c8`.
- No Flutter/shared API contract, schema or migration changes. Existing migration 0004 JSON fields carry recipe source/revision/license details; official price license/attribution is documented in the source registry and reports.

Next: review this milestone PR, rerun official price connectivity from a reachable environment, and curate a small candidate set before explicit staging/promotion. Recommendations continue to query CraveWise's database only. Wikibooks revision attribution/share-alike and individual content rights must be reviewed; image assets are not copied. Future manual candidates can use the same source/ID staging contract.

Additional official references: [MediaWiki revisions API](https://www.mediawiki.org/wiki/API:Revisions), [Wikibooks copyright policy](https://en.wikibooks.org/wiki/Wikibooks:Copyrights), and [Cookbook measurement conventions](https://en.wikibooks.org/wiki/Cookbook:Units_of_measurement).
