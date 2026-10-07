# Price model v2 — 7 October 2026

Pricing now supports controlled Phase 1 research without collecting a Taiwan retail
observation for every ingredient. It does not establish guaranteed checkout affordability.
The remaining catalog obstacle is quantity completeness: 922 required source-only
lines and 42 incompatible dimensions after simulation. Prioritize a quantified
evaluation subset and declared pantry scenarios, then move to formal Phase 1 and Phase 2.

## Evidence and deterministic policy

Starting source: experimental `4d72f6a`, PR #25 open, public 0.5.1+13. The user subsequently
authorized merging after verification and requested the 0.5.3 release line. Source
0.5.3+14 is necessary to select that line through the existing automatic merge workflow.
No new branch, rebase, migration, infrastructure, customer HTTP or ML runtime is needed.

`price-model-v2.1` preserves direct observations and reviewed conversions. Selection
priority is direct official > standard unit > reviewed edible yield > modeled > category
estimate > legacy synthetic. Within an evidence class, existing retail/wholesale and
date rules remain. Models use an explicit 90-day review horizon, not an observed-price
freshness claim; expired/corrupt/unsupported records fail to existing fallback.

Models use exact Decimal operands, upward reference cents, then the unchanged exact
whole-TWD ceiling on each missing recipe portion. Display and budget use the same
sum; unrounded lines remain in provenance. Acquisition-equivalent yield bounds still
charge the required portion, never a full package checkout. Model generation date is
`modeled_on`, while API `observed_at` is null for modeled references.

Frozen inputs contain 54 compatible direct mass anchors (21 retail/33 wholesale),
one separate whole-egg mass anchor, 17 manually reviewed model seeds, six synchronized
US monthly ratios, historical quote operands, CPI values, and an explicit family map.
The default whole-egg piece reference remains the existing reviewed conversion.
There are 32 named families plus unassigned; unsupported unit/form combinations retain
fallback. No cross-dimensional family pooling, shellfish-to-finfish substitution,
fresh-to-dried legume substitution, or pepper-to-every-spice transfer is allowed.

### Sources and methods

- Existing Taichung retail, MOA agricultural trade/rice and reviewed unit references
  remain intact. Taichung whole-form market quotes support whole chicken, pork hindleg
  and frozen beef leg category proxies. Whole tilapia is retained as research evidence
  but cannot become a fillet price without a compatible yield.
- [TaiSugar's 30 January 2026 statement](https://www.taisugar.com.tw/chinese/News_detail.aspx?n=10017&p=1&s=14667)
  distinguishes ordinary soybean oil NT$169/3 L and canola NT$153/1 L from promotions.
  Broad **food** CPI, rather than headline CPI, adjusts January 117.78 to August
  119.86. [MOEA publishes the DGBAS national series](https://service.moea.gov.tw/EE521/common/Common.aspx?code=K&no=2)
  with 2021=100; food includes dining out. Detailed category downloads failed, so
  this is a coarse proxy with no invented October index. Soybean oil becomes
  169/3000*100*119.86/117.78*1.10 = 6.306100… → NT$6.31/100 ml.
- Nineteen compatible ingredient histories use October 2025 or August 2026 monthly
  medians, preserving every quote's date, price, quantity and fingerprint. Adjusted
  temporal MAE is 1.304/100 g versus 1.307 unadjusted; MAPE 14.07% versus 13.98%.
  This negligible improvement does not justify deploying seasonal produce CPI proxies.
- [BLS breast](https://fred.stlouisfed.org/data/APU0000FF1101) and
  [whole-chicken series](https://fred.stlouisfed.org/data/APU0000706111), via FRED,
  provide six March–August 2026 USD/lb pairs. Median ratio 2.0546976856 times
  Taiwan NT$100/600 g, then 1.10, gives breast NT$37.67/100 g. This is one
  source market across six months, not six independent countries; fresh/organic/frozen
  population differences make the transfer low confidence. No FX conversion is used.
- [USDA AMS Egg Grading Manual, chapter III](https://www.ams.usda.gov/sites/default/files/EggGradingManual.pdf)
  gives approximate shell/white/yolk mass fractions 11%/58%/31%. Whole-egg
  NT$8.46/100 g divided by 0.58, times 1.10, gives white NT$16.05/100 g.
  No co-product credit; this is an acquisition-equivalent bound, not observed white retail.
- Minimal ordinary public CFBS flour/sugar/butter/milk/cream facts, CP salt/olive oil,
  Thomas pepper and Woods baking powder inform category estimates. Original regular
  prices, explicit packages, URLs and limitations are frozen. No copied page bodies,
  scraping service or direct retailer feed is promoted. Prior retailer audits remain
  research-only; their source-rights decisions are not rewritten. Unavailable JHT and
  premium fair-trade spice examples are excluded. Category upper median plus 10%
  gives flour NT$7.15/100 g from four rice/flour donors; this broad grain proxy is
  explicitly low confidence. A direct example remains Taiwan rice NT$4.82/100 g.

## Benchmark and ML decision

Truth is **54 compatible Taiwan reference prices**, not universal supermarket retail
truth. Split by ingredient: 42 development identities, five disjoint CV folds, 12
untouched final identities, seed 20261007. Every training proxy excludes its own
identity; validation donors exclude every validation identity. Historical observations
are not mixed into ingredient holdouts. Legacy values are proxy/fallback inputs only,
never training labels. Unknown family support retains legacy, including in benchmarks.
Leave-family-out stress MAE 12.95 and MAPE 278.54% exposes the coverage limit.

ML predicts log(actual/proxy), clipped correction 0.5–2. Features: log donor rate,
log donor count, reviewed family and reference kind. Ridge alpha=10, Huber epsilon=1.35
alpha=1, and 100-tree forest depth=3/min-leaf=5 run locally on CPU. Margin candidates
1/1.10/1.15/1.25/1.50 minimize CV absolute error with underestimation weighted twice.
The deterministic winner is 1.10. This is an engineering margin, not a confidence interval.

| Final holdout, TWD/100 g | MAE | MAPE | Median % error | Under | Over | Large under (>50%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Existing fallback | 14.262 | 311.60% | 260.18% | 8.33% | 91.67% | 0% |
| Deterministic + 10% | 4.574 | 80.30% | 54.72% | 25% | 75% | 25% |
| Ridge + 15% | 3.663 | 64.16% | 46.86% | 41.67% | 58.33% | 16.67% |
| Huber + 25% | 2.972 | 61.90% | 15.47% | 25% | 75% | 8.33% |
| Forest + 15% | 4.200 | 60.47% | 54.17% | 41.67% | 58.33% | 25% |

**ML rejected.** Huber's favorable final sample is not enough: CV asymmetric loss
only improves 6.8666→6.8095 (0.83%), below a 10% materiality requirement. Ridge raises
underestimation and forest worsens CV. The produce-dominated sample cannot validate
calibration transfer to packaged foods or cuts. No inference artifact, pickle or
ML package ships. Preliminary results using cross-family global substitutes were
discarded because those proxies did not match operational fallback behavior; the final
benchmark fixes that implementation mismatch without tuning on final labels.
Full per-category metrics, margins and held-out identities are in
[the frozen benchmark](price-model-benchmark.json). Large errors remain material;
these held-out ingredients retain their direct operational references.

## Catalog simulation

| Measure | Before | After |
| --- | ---: | ---: |
| Canonical direct/reviewed | 55 | 55 |
| Canonical modeled/category | 0 | 3 / 58 |
| Canonical legacy synthetic | 208 | 147 |
| Non-fallback canonical | 55/263 | 116/263 |
| Non-fallback required pairs | 29/257 | 82/257 |
| Required legacy synthetic | 185 | 133 |
| Unpriced required dimensions | 43 | 42 |
| Recipes with zero legacy required prices | 0 | 35 |
| Completely priceable empty pantry | 4/212 | 8/212 |
| Required source-only lines | 922 | 922 |

The extra compatible dimension is egg white in grams. Prices never invent quantities.
Fixed partial pantries cover each recipe's baseline quantity/unit blockers and remain
identical before/after: 22 costs rise, 34 fall, 156 stay unchanged; mean NT$47.74→39.90,
mean change −7.83, range −250…+125. Budget feasibility at 20/50/100/200 becomes
137→139 / 155→162 / 172→180 / 197→202. 83 cost-ranking positions change. These are
diagnostic catalog rankings, not claimed semantic relevance improvements. All costs
are independently checked against exact Fraction ceilings.

A separate **single common pantry profile** contains the twelve most frequent
ingredients: salt, sugar, butter, egg, water, plain flour, black pepper, cooking oil,
milk, olive oil, baking powder and brown sugar. Priceable recipes increase 19→23;
budget feasibility at 20/50/100/200 is 10→11 / 13→14 / 13→18 / 18→21. Nine shared
recipe rank positions change. This profile permits a meaningful comparison of costs
under the same pantry, rather than the recipe-specific diagnostic pantries above.
Deployed API counts and the complete ranking match this profile at all four budgets;
every returned ingredient line and total also passes independent exact ceilings.

Nearest zero-fallback recipes include Swiss Meringue (zero quantity blockers),
Microwaved Scrambled Egg, Sauerkraut I and Scribbled Eggs (one each), then Crêpes II
and Fried Plantains (two each). [The audit](price-model-audit.json) includes all 212
per-recipe evidence compositions, blockers, exact totals and high-frequency counts.
Salt 134, sugar 59, butter 52, egg 50, water 49, flour 47, pepper 40 and oil 39 remain
the leading required ingredients. No new estimate is claimed as direct observation.

## Reproduction and rollout

From `backend`, ordinary runtime dependencies suffice for deterministic tooling:

```powershell
.venv/Scripts/python.exe -m app.data.price_model_audit --output ../docs/price-model-audit.json
.venv/Scripts/python.exe -m app.data.price_model_promote
py -3.11 -m venv "$env:TEMP/cravewise-model-v2"
& "$env:TEMP/cravewise-model-v2/Scripts/python.exe" -m pip install -r price-model-requirements.txt
& "$env:TEMP/cravewise-model-v2/Scripts/python.exe" -m app.data.price_model_benchmark --output ../docs/price-model-benchmark.json
```

Frozen JSON captures the protected read-only development snapshot and minimal public
facts. Canonical JSON hashes are independent of checkout line endings. The final
local benchmark replay is byte-identical; tests prove model replay and source immutability.
No acquisition runs in CI. Optional experiment dependencies stay outside API images.

Controlled activation is explicit, only after the compatible API is deployed:

```powershell
.venv/Scripts/python.exe -m app.data.price_model_promote --write --expected-host ep-jolly-forest-b3r3tnoz.c-4.ap-southeast-1.aws.neon.tech
```

The writer validates the full batch before mutations, refuses every other PostgreSQL
host, uses existing provenance JSON, preserves all official observations/references,
creates immutable model rows and archives only its own replaced/removed dimensions.
Repeats add zero records; replaying archived inputs cannot roll back a newer version.
No nightly retraining or automatic model regeneration is added. Review/refresh frozen
inputs before the 90-day horizon; source-only measures need a separate curation milestone.
Production price data remains untouched. Controlled development activation added
115 immutable model references; replay added zero. The selected development coverage
matches the simulation above. Digests prove that 69,657 observations, 16,287 raw
source rows and 941 official references are unchanged. The compatible development
API deployment `acc8bd16-e594-4e4f-b0b7-9e561f81334f` runs `ad9e7d3`; repeated
empty-pantry recommendations match, return eight feasible recipes and pass exact
Fraction ceiling checks on every line and total. See the
[development activation receipt](price-model-development.json).

The required Word history received one concise development entry. All 39 previous
pages are pixel-identical; appended pages 40–41 were rendered and visually reviewed.
This entry records activation and the later authorized merge/release plan. The
existing automatic release workflow targets 0.5.3+14 after successful main CI.

Verification: 490 backend tests, Ruff check/format (96 files), 140 Flutter tests,
Flutter analyze, 91 Android release safety checks. Checksum inversion makes three
tests fail and source restoration is byte-identical. Recommendation tests reject any
HTTP/model-generation attempt, preserve direct priority, freshness, deterministic
responses and whole-TWD budget boundaries. No significant functionality was removed
in this development stage.
