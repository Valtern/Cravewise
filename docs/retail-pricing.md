# Taiwan retail source feasibility and whole TWD estimates

Audit date: 7 October 2026. Start: experimental `c210c540`, main
`e1db2c8`, open PR #25, public release `0.5.1+13`. This milestone implements
conservative whole-TWD missing-ingredient costs and reaches outcome B for retail
acquisition: the investigated NDC source cannot currently be activated safely.
No retail adapter, schedule, mapping, migration or database write was activated.
PR #25 remains unmerged. Earlier dated audits remain historical records.

## Official source and access evidence

The National Development Council publishes the
[price information dashboard](https://price.ndc.gov.tw/p/zh_tw/index).
Its [FAQ under the common questions tab](https://price.ndc.gov.tw/p/zh_tw/consult)
describes Ministry of Finance electronic-invoice prices, weekly publication,
regional sampling and withheld shop names. Its intervals describe ordinary
selling prices after dealing with extreme promotions and erroneous entries.
They are not unfiltered transaction maxima or checkout guarantees. The precise
filter algorithm and sample counts were not obtained. Historical download
capability is described from January 2014; current archive completeness and
observation-date fields could not be verified.

The current visible grain/seasoning category points to UUID
`077db183-3085-41c8-a371-cfe7791ad4c7`. A legacy search result advertised XLSX,
ODS and XML for UUID `bb44997b-548a-45bc-8ce8-fd432259d955`; neither category
exposed products or current structured downloads in the public browser. The
historical price-map link redirected to the home page. Browser access needed
neither login nor CAPTCHA. No session imitation, undocumented endpoint guessing
or access-control workaround was used.

The bounded direct audit at **2026-10-07 07:35:42 UTC** made three requests,
read 24,576 bytes and spent 3.375 seconds in intentional host spacing:

| Endpoint | Result | Bytes | SHA-256 of body |
| --- | --- | ---: | --- |
| `/p/zh_tw/price_list/077db183-3085-41c8-a371-cfe7791ad4c7` | HTTP 403 | 4,547 | `3dc2cfdc156452a886d46b33c67c1f664281eabb78b3125bee08e1a54a77c511` |
| `/p/zh_tw/price_map` | HTTP 403 | 4,547 | `721780f606b8b6bf4ec9e27f2c7d5686e418b1a7d7a8ab9dd259da9cc99d85e3` |
| `/p/zh_tw/necessities` | HTTP 200 HTML, zero structured download links | 15,482 | `bf1e7cccdb8b571214e1b60e9b351d9928e4326e2f1ad1b6ac5d60666bcb6d04` |

**Zero structured invoice rows were acquired.** Total invoice products, unique
identities, malformed rows, package compatibility, geography fields, dates and
current range fields remain unmeasured. Only HTML/error bodies were tested;
XLSX/ODS/XML parsing was not tested. A successful HTML response is not a dataset.

Dataset-specific current reuse, attribution, redistribution, derivative-data
and recurring machine-access terms were not found. The site has a copyright
notice and privacy policy; neither establishes the required data rights. Historical
open-analysis wording does not resolve current resource rights. We did not infer
Government Open Data License 1.0 from the publisher. This is an unresolved
activation gate, not a finding that automated access is legally prohibited.
Unknown-license product prices or downloaded source files are not committed.

## Next defensible source direction

The separate [15-category necessities survey](https://price.ndc.gov.tw/p/zh_tw/necessities)
currently displays **60 product/package rows**. This monthly retail survey must
remain separate from invoice prices. Its visible fields are row display number,
category, original branded product name, package specification, selected-period
minimum/maximum and ending-month reference price. It supplies no standalone
brand, transaction ID, invoice date, region or sample count. Brand text remains
part of the original name. Row numbers are not stable transaction identities.

The default January 2025–October 2026 view has 60 ending-month values marked
`未陳列` (not displayed). Changing only the ending month to September 2026 shows
40 numeric references and 20 not-displayed entries; 20 numeric rows are food,
of which 12 are ordinary-food candidates below. Thus October's missing values
do not establish that the survey never publishes prices. Missing is not zero.
Historical selected-period maxima are not current invoice upper bounds. The old
dataset described monthly mean reference information; the current table alone
does not verify its estimator or justify treating an historical maximum as a
fresh operational price. Month-only dates also require a defensible interpretation
before the unchanged 30-day freshness policy can be applied.

| Survey category | Rows | September numeric | Review disposition |
| --- | ---: | ---: | --- |
| Fresh milk | 5 | 4 | Candidate fluid milk; product identity review pending |
| Fortified/infant milk powder | 6 | 4 | Refuse a mapping to fluid milk |
| Rice | 5 | 2 | Candidate rice; existing official rice evidence already exists |
| Eggs | 2 | 0 | Explicit mass and ten-egg package; no current numeric reference |
| Soybean cooking oil | 3 | 1 | Candidate cooking oil; retain formulation evidence |
| Soy sauce | 4 | 3 | Blended/flavored names require composition review |
| Instant noodle meals | 4 | 4 | Refuse a mapping to plain noodles |
| Bread flour | 2 | 0 | Candidate appropriate flour identity; refuse plain-flour substitution |
| Sugar | 3 | 2 | White/brown type requires product review |
| Nonfood categories | 26 | 20 | Outside the recipe pricing inventory |

All 60 rows have explicit package specifications; the 34 food rows comprise 22
mass packages and 12 volume packages, with two egg rows also declaring count.
Exact kg/g and L/ml conversion is technically possible once all gates pass.
**Zero conversions, operational mappings or prices were accepted.** No density,
yield, shelling, drained-weight or count/mass inference was introduced. Preliminary
triage excludes 26 nonfood rows and refuses ten incompatible candidate mappings
(six powders to milk and four meal products to plain noodles). The other 24 food
rows remain pending independent identity, rights and date review. These are
research dispositions, not a versioned operational mapping registry. All 60
source references stay inactive. No new canonical ingredient was created and
the ingredient matcher was unnecessary; it neither ranked nor authorized prices.

The official [5 November 2024 withdrawal notice](https://data.gov.tw/news/28985)
identifies CEPO dataset **13917**, “15 necessities monthly mean retail reference
information”, and announces consolidation/removal. Its current replacement has
not been identified. The historically published
[Executive Yuan OpenAPI specification](https://opendata.ey.gov.tw/api/%E8%A1%8C%E6%94%BF%E9%99%A2OpenAPI%E8%A6%8F%E6%A0%BC%E6%9B%B8.pdf)
returned **HTTP 410** in a direct request. It is not a usable current API.

The next step is to locate the publisher-supported, licensed structured successor,
then verify current month, estimator and exact product identities. If unavailable,
investigate a provider-approved branded grocery feed. A CPI index cannot substitute
for package prices. The survey could inform milk, oil and sugar work but lacks
butter, plain flour and cream; the active catalog requires these in 52, 47 and
nine recipes respectively. Sugar occurs in 59, cooking oil in 39 and milk in 32.
These frequencies count required ingredients, not newly purchasable recipes.

## Whole TWD cost semantics

Every compatible missing-ingredient line now uses:

`ceil(required quantity × reference price / reference quantity)`

The whole-TWD costs are summed **after each line is ceiled**. The same sum drives
budget filtering and ordering for Taichung, MOA, reviewed conversions and synthetic
fallback alike. Thus 10.51 + 7.04 + 5.00 becomes 11 + 8 + 5 = **24 TWD**;
23.99 rejects that recipe, 24 accepts it. An exact integer stays unchanged;
zero stays zero and any positive sub-dollar cost becomes one. Fully covered
pantry recipes retain zero cost.

`app.core.pricing.purchase_cost` uses Decimal with 50-digit local precision. Exact
quotient/remainder determines ceiling before recurring division is approximated;
the database Numeric(12,*) operands fit that precision. API provenance retains
`unrounded_line_cost`, policy `whole-twd-line-ceiling-v1`, quantity, reference
quantity/price, source, observation date, fingerprint and conversion evidence.
The recurring unrounded value is a 50-digit Decimal approximation; original
operands preserve exact reconstruction. Source references are not rounded to
whole TWD. API estimated line/total strings have no cents. Flutter removes
redundant `.00`, displays “estimated additional”, and preserves legacy cached
fractional responses without recalculating their totals.

No NDC upper-bound value was selected. A future adapter must independently verify
the actual field semantics, retain both bounds and label any derived upper-bound
reference. Existing agricultural aggregation and contradiction safeguards stay
unchanged. Priority remains compatible direct official evidence, then reviewed
standard-unit estimates, then reviewed edible-yield estimates, then synthetic
fallback. Within a class, retail precedes wholesale, then date/fingerprint; direct
wholesale outranks a retail proxy. Freshness is still 30 days. Unusable units and
source-only quantities still reject a missing purchase line.

## Measured catalog impact

Host-guarded, `SET TRANSACTION READ ONLY` development audits at 07:27:53 and
07:42:48 UTC found schema `0006_reviewed_real_catalog`, 263 ingredients, 212 active
real recipes, zero active synthetic recipes and 100 retained fixtures. Coverage
and source selection were identical before and after:

| Scope | Pairs | Direct retail | Direct wholesale | Standard unit | Yield | Synthetic | Unpriced |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Canonical default unit | 263 | 21 | 33 | 1 | 0 | 208 | 0 |
| Pantry and active recipe units | 307 | 22 | 33 | 1 | 0 | 208 | 43 |
| Required active recipe units | 257 | 13 | 15 | 1 | 0 | 185 | 43 |

New official ingredients/dimensions, replaced fallbacks, resolved unpriced pairs
and newly fully priceable empty-pantry recipes are all **zero**. There are still
four fully priceable empty-pantry recipes and 922 required source-only lines.

The rounding comparison covers all 212 recipes with pantry covering only
unquantified or incompatible/unpriced required ingredients. It measures 241
priced missing lines across 103 recipes; 109 cases have no priced missing lines.
It does not pretend all 212 recipes work with an empty pantry.

| Conservative margin | Mean TWD | Median TWD | Maximum TWD |
| --- | ---: | ---: | ---: |
| Per recipe vs unrounded source-derived total (n=212) | 0.3631933962 | 0 | 2.72 |
| Per recipe vs previous cent ceiling (n=212) | 0.3630188679 | 0 | 2.72 |
| Per priced missing line vs unrounded (n=241) | 0.3194896266 | 0 | 0.998 |

76 recipe totals increase. At budgets 0/20/50/100/200/500/1000, empty-pantry
feasibility remains 0/0/0/1/3/4/4. Partial-pantry feasibility remains
112/137/155/**173→172**/197/212/212. Chocolate Chip Cookies II alone crosses
the 100-TWD threshold. Every experimental line and recipe sum matches an
independent Fraction ceiling; all 212 recommendation results repeat identically.
These are source-estimate margins, not measured checkout prediction errors.

## Reproduce acquisition and immutable replay

From `backend`, using the project's existing Python environment:

```powershell
.\.venv\Scripts\python.exe -m app.data.ndc_audit --snapshot-dir .retail-research
```

The command has no database access or operational import. It archives bounded
HTML/error bodies as `<SHA-256>.response` and an immutable `<SHA-256>.json`
manifest with original URL, final URL where received, status, bytes, hash and
fetch timestamp. It preserves bytes; identical bodies cause no overwrite and
corrupt existing content fails closed. Source-dependent error pages may change
their request IDs, so another network request is not promised an identical hash.
Raw research stays ignored by Git. Timestamped manifests are audit receipts,
not a scheduled due-check state. No product parser or field invention occurs.

Policy: two-second minimum host spacing, one attempt per endpoint, 15-second
request timeout, 8,000,000-byte body limit, twelve total requests and at most three
same-official-host redirects. Optional `--include-existing` audits existing feeds
without connecting to a database; it does not write prices. CI uses hand-authored
fixtures and never downloads NDC. Verify an archived receipt offline:

```python
import hashlib, json
from pathlib import Path
root = Path('.retail-research')
manifests = list(root.glob('*.json'))
assert manifests, 'No archived research manifests found'
for manifest in manifests:
    assert hashlib.sha256(manifest.read_bytes()).hexdigest() == manifest.stem
    report = json.loads(manifest.read_text(encoding='utf8'))
    for row in report['documents']:
        if 'snapshot_file' in row:
            payload = (root / row['snapshot_file']).read_bytes()
            assert len(payload) == row['payload_bytes_read']
            assert hashlib.sha256(payload).hexdigest() == row['sha256']
    assert report['database_access'] is False
    assert report['usable_price_references'] == 0
```

[The pinned audit](retail-pricing-audit.json) retains all 241 existing-source
operands, exact rational numerators/denominators, previous costs, whole costs,
recipe scenarios, source fingerprints/dates and quantitative source findings.
It contains no acquired NDC product-price dataset or secrets. From repository
root, reproduce cost and feasibility arithmetic offline:

```python
import json
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
audit = json.loads(Path('docs/retail-pricing-audit.json').read_text(encoding='utf8'))
for recipe in audit['rounding']['per_recipe']:
    total = 0
    for line in recipe['lines']:
        exact = (Fraction(line['quantity']) * Fraction(line['reference_price'])
                 / Fraction(line['reference_quantity']))
        assert exact == Fraction(int(line['exact_numerator']), int(line['exact_denominator']))
        assert exact.__ceil__() == Decimal(line['whole_twd'])
        total += exact.__ceil__()
    assert total == Decimal(recipe['whole_twd_total'])
for row in audit['rounding']['budget_thresholds']:
    cases = audit['rounding']['per_recipe']
    assert sum(Decimal(r['whole_twd_total']) <= row['budget'] for r in cases) == row['partial_pantry_after']
    assert sum(not r['covered_source_only_or_unpriceable'] and Decimal(r['whole_twd_total']) <= row['budget'] for r in cases) == row['empty_pantry_after']
```

## Architecture and verification

No additional runtime dependency, persistent service, DB schema change or
migration is needed. Existing provenance JSON could retain richer source evidence,
but an adapter/schema decision is deferred until an actual licensed resource is
available. Customer recommendations remain Flutter → FastAPI → DB → deterministic
calculation with zero external price requests or matcher calls.

The existing Railway development price job remains
`python -u -m app.data.price_sync --write`, cron `30 14 * * *` UTC and Never restart.
NDC stays absent from `PRICE_URLS`. Source failures retain prior compatible
evidence only within freshness; no NDC failure can replace operational prices.
This milestone made no Railway configuration, plan, startup or production change
and no shared database write. The prior 7 October ingredient-tool preview measured
the existing container at two CPU and 999,997,440 bytes of memory; this milestone
adds no Railway service and does not claim a new retail runtime benchmark or API
deployment. Whole-TWD behavior is verified locally against read-only shared data;
deployment follows future approved main integration.

There is no scheduled NDC acquisition while rights/access remain unresolved. If a
weekly source becomes eligible, reuse the daily run-and-exit worker with an elapsed
seven-day successful-check gate and hash/source-date no-op, rather than a
day-of-month modulo schedule. A monthly successor requires its own verified cadence.
Do not add a due-check, parser or mapping framework before that source exists.

Verification: **445 backend tests**, Ruff and formatting, Flutter analysis,
**139 Flutter tests**, **91 Android release safety checks**. Disabling line ceiling
caused six of fourteen focused cost tests to fail; original source was restored
byte-for-byte. The seventeen focused cost/research tests cover integer/tiny/repeating
boundaries, line sums, budgets, invalid operands, immutable replay, corruption and
inactive research failure. Existing source isolation, restrictions, provenance and
customer no-HTTP tests pass. No public release or manual version bump was made.

No significant functionality was removed in this development stage.
