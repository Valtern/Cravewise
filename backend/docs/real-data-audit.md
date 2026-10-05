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
