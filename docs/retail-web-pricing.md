# Targeted Taiwan retail-web research

7 October 2026; `experimental` starts at `8743838e19569baae2dca8e69a3855ba23d9c49d`.
PR [25](https://github.com/Valtern/Cravewise/pull/25) stays open and unmerged;
main `e1db2c8` and public release `0.5.1+13` are unchanged. This is a new audit;
the earlier [NDC/whole-TWD milestone](retail-pricing.md) remains historical.

**Product pages can supply useful price/package facts, but this bounded sample
has not cleared reuse permission. No retailer source or price is activated.**
The research-only implementation validates and replays reviewed facts and measures
their potential impact. This reaches the permitted quarantined investigation
outcome, not a claim that every Taiwan retailer is unsuitable. A provider-approved
feed or written permission for minimal structured facts remains the next gate.

## Fresh baseline and selection

A host-guarded, read-only development audit at `2026-10-07T08:22:58.472098+00:00`
found schema `0006_reviewed_real_catalog`, **263 ingredients, 212 active real
recipes, zero active synthetic recipes and 100 retained fixtures**. The subsequent
read-only projection independently confirmed the same coverage and active count.
Required source-only lines remain **922**. These have no defensible purchase amount.

Targets by required active-recipe frequency: **sugar 59, butter 52, plain flour 47,
cooking oil 39, milk 32, cream 9**. Salt (134) and other gaps remain, but a small
ordinary packaged-grocery sample tests the retail hypothesis directly. No new
pantry entities, aliases, canonical merges or ML training were needed.

Discovery used targeted English/Chinese product searches, then original public
retailer pages and a few category/search views. Search caches, aggregator prices
and indexed marketplace offers did not authorize mappings or prices. No giant
crawler, login, private API, session imitation, CAPTCHA or protection bypass was used.

## Source decisions

| Source | Public access / terms finding | Decision |
| --- | --- | --- |
| [辰豐 / CFBS](https://www.cfbs.com.tw/webc/html/product/index.aspx) | Product prices/composition available without login. Robots 404. [Shopping notice](https://www.cfbs.com.tw/webc/html/news/show.aspx?num=62&kind=15&Page=1), dated 2026-02-04, distinguishes online/store/supply channels, Taiwan delivery and temperature-specific freight. Public membership form had no reuse agreement; copyright notice supplies no data licence. Storage, derivatives, redistribution, attribution and recurring access rights unresolved. | Minimal manual research facts retained; all operational use quarantined. No public supported feed found in inspected pages. |
| [萬家福 / Uni-Prosperity](https://online.uni-prosperity.com.tw/zh/member-service-terms.html?toolActive=service-terms) | Public flour page shows regular 75 / promotion 69 TWD. Current operator is 康達盛通, not an assumed legacy Carrefour label. Terms require prior written consent for content reuse; product paths being absent from robots exclusions does not waive terms. | Excluded from activation and the derivation preview. |
| [PXGo](https://shop.pxgo.com.tw/hourArrive/goods/239027-20337713-4710311010211) | Public brown-sugar page shows 36 TWD, but regular/promotion labels and fulfilment store were not supplied. Data reuse terms not verified from that view. PX Pay terms cannot be assumed to govern this different service. | Rights/price context unresolved; product incompatible with white sugar target. |
| [momo customer terms](https://m.momoshop.com.tw/mymomo/bill.momo?memb=memb) | Customer duties explicitly prohibit robots, simulators and automated tools; intellectual-property section requires written consent. | Rejected for automated acquisition. No product collector attempted. |
| [Costco ordering notice](https://www.costco.com.tw/terms-conditions-order%20) | Indexed first-party notice dated 2026-01-21 says some prices require member login and online prices include shipping. Direct terms yielded no readable text; robots response was HTML rather than a verified crawler policy. | Not accepted; rights/access unverified. No login or workaround. |
| [GAGI oil URL](https://www.gagi.com.tw/products/taiwan-sugar-soybean-salad-oil-26l) | One product navigation showed a busy/wait/refresh screen. No price, package or terms were verified. | Stopped after that response; discovery-only unresolved oil. |
| [TaiSugar factory list](https://www.taisugar.com.tw/Sugar/Sugar_index.aspx?n=12490) | 2026-09-15 quotes are bulk/factory supplies, differing delivery points and extra transport, with a posted reuse limitation. | Not ordinary retail package evidence. No factory quote substituted. |
| Search / [LINE shopping](https://buy.line.me/product/910544/135471) / marketplace indexes | Discovery may be cached; LINE warns of retailer-price lag. No current authorised regular-price feed was established. | Discovery only; zero secondary observations accepted. |

Before any product automation, five robots probes ran serially with a clear
CraveWise User-Agent, 2-second spacing, 15-second timeout, 128 KiB response cap
and one attempt. Four returned 200 (Costco HTML); CFBS returned 404. No recurring
retrieval is enabled. Product evidence was inspected through ordinary public
browsing; this audit has **no product HTTP acquisition code**. Full page text,
images, shopping-account details and unrelated page-footer data are not committed.

## Product and price review

**12 product URLs investigated: 9 identity-compatible, 2 incompatible, 1 inaccessible
identity-unresolved. Operationally accepted: zero.** Of the nine compatible products,
one has unresolved availability (Anchor milk, no purchase link), and one is excluded
by source terms (Uni-Prosperity flour). **Seven ordinary CFBS candidates** remain
for the expressly hypothetical preview, covering five canonical identities.

| Hypothetical identity/unit | CFBS regular observations | Selected original package |
| --- | --- | --- |
| sugar / g | Refined sucrose, 台糖, 44 TWD / 1 kg | 44 / 1000 g |
| butter / g | Unsalted Anchor dairy butter, 460 / 1 kg; 82.9% milkfat | 460 / 1000 g |
| plain flour / g | 駱駝 medium flour 65 / 1 kg; 嘉禾 medium flour 75 / 1 kg; wheat flour without raising agent | 75 / 1000 g |
| milk / ml | 綠原 unflavoured 3.3% whole UHT milk, 65 / 1 L | 65 / 1000 ml |
| cream / ml | Unsweetened dairy cream 35–35.1%, 巧樂奇 210 / 1 L and 菲勒夏 240 / 1 L | 240 / 1000 ml |

The Avoset spread contains hydrogenated palm-kernel oil, sugar and caseinate;
it does not price cream or butter. PXGo 二砂 has molasses flavour and does not
price ordinary white sugar. No shortening, powders, condensed/flavoured milk,
bread/cake/self-raising flour or unknown package was substituted. CFBS's oil-category
view had shortenings and its targeted salad-oil search returned no results; that
does not establish that its entire inventory lacks oil. GAGI's indexed title
does not establish a usable oil observation.

**Ten product views exposed separately labelled regular prices** (nine CFBS and
one Uni-Prosperity). The seven preview candidates had equal displayed regular and
online-special prices; both fields remain recorded. The Uni-Prosperity flour had
75 regular and 69 promotional, but is excluded. PXGo's one 36 TWD display is
unclassified; GAGI exposes no verified price. **Zero verified promotion-only
observations** were used. Titles/prices in search/category discovery are not
counted as reviewed product observations.

Identity review used composition, product form, labels, package and the existing
canonical definitions independently of the matcher. Medium-protein plain flour
remains distinct from the separate bread/self-raising identities. Plain UHT milk
can support the existing generic milk identity, with processing recorded. Brands
stay in provenance. The matcher was unused; no Chinese similarity score or model
promotion authorised any decision. Premium/import-specialty category listings
were not blindly pooled; no luxury SKU was included. The preview tests prove an
explicitly reviewed premium SKU cannot distort the ordinary population.

## Replay, exact arithmetic and proposed policy

[Minimal research facts](../backend/app/data/retail_web_research.json) retain
original name, public URL/SKU, brand, canonical candidate, explicit package,
separate prices, currency, retrieval day, geography/storage, evidence type and
independent review notes. Retrieval is **day precision on 2026-10-07**; exact page
request timestamps and source price-effective dates were not available and are
not invented. This is displayed product-page evidence, not transactions.

Only explicit `kg → g` and `L → ml` (or already-base g/ml) normalize. Decimal
operands are preserved; no density, count-to-mass, drained weight or edible yield.
Upper median selects **an actual compatible regular-price SKU/package**, avoiding
a synthetic average and retaining all supporting product IDs. With one candidate
that candidate is the low-confidence preview; with two it chooses the higher
ordinary rate. This is a small coherent convenience sample at one retailer, not
a national conservative price guarantee or calibrated consensus.

Fingerprints hash sorted extracted facts. They support unchanged-fact replay but
are **not response hashes or proof that a retailer authenticated the record**.
Byte-identical snapshots replay identically; ordering changes do not change the
derived selections. Unknown schemas or duplicate product IDs fail closed. Bad,
future/stale, incompatible, premium, unavailable, discovery-only or promotion-only
records cannot enter the preview. Every output remains `activation_ready: false`,
`operational_references: []`; there is no write/import flag.

A **90-day research horizon** balances the user's months-old baseline tolerance
with sparse observations. It is a proposed sensitivity assumption, not a new
operational freshness policy. 30/90/180 days all retain the same five current-day
previews; day 90 is included, day 91 and future observations excluded. One day of
prices cannot estimate volatility; food shelf life is not price validity. No
separate cold-chain horizon is justified from these data. Existing official
30-day freshness remains unchanged.

Design for a later authorised integration: explicit `reviewed_retail_web` evidence,
separate from official data. Compatible direct official retail should remain first,
then approved ordinary direct retail-web evidence, direct official wholesale,
reviewed standard-unit, reviewed edible-yield, then synthetic. The proposed web
position reflects packaged retail form, and is conditional on source/form/rights
review. Secondary/discovery evidence never receives that priority. **This ordering
is not activated or added to the current API.** Existing generic source-row and
daily-reference JSON plus IngredientPrice package operands can represent the
facts without a migration; the government observation table's g-only/agency
constraints must not be used for web volume evidence. A future adapter/API must
add and test the distinct evidence class before any shared application.

The Phase 1 portion-value model and `whole-twd-line-ceiling-v1` are preserved.
For example 25 g at 460 TWD/1000 g has unrounded value 11.5, line cost **12 TWD**,
not a 460 TWD package-acquisition charge. No customer UI redesign was made.

## Actual coverage versus conditional potential

| Measure | Fresh actual before → after | Hypothetical if rights were cleared |
| --- | ---: | ---: |
| Canonical real default-unit references | 55 → 55 / 263 | 60 / 263 |
| Canonical synthetic references | 208 → 208 | 203 |
| Pantry + required unit-pair real references | 56 → 56 / 307 | 61 / 307 |
| Pantry + required synthetic pairs | 208 → 208 | 203 |
| Required active-recipe real pairs | 29 → 29 / 257 | 34 / 257 |
| Required synthetic pairs | 185 → 185 | 180 |
| Unpriced pantry/required pairs | 43 → 43 | 43 |
| Fully priceable empty-pantry recipes | 4 → 4 | 4 |
| Recipes gaining real quantified-line evidence | 0 | 46 |

Existing real counts split canonical **21 direct retail / 33 direct wholesale /
1 standard-unit**, pantry **22 / 33 / 1**, required **13 / 15 / 1**. Edible-yield
count is zero. There are **zero activated fallback replacements, new unit coverage
or operational budget changes**. All five potential pairs currently use synthetic
prices; no oil or incompatible mass/volume dimension is solved.

The same 212 partial-pantry cases cover source-only or still-unpriced requirements
in both scenarios. These are not 212 empty-pantry recommendations. Against current
whole-TWD costs, hypothetical totals increase in **21**, decrease in **25**, remain
equal in **166**; mean change **−3.07547 TWD**, range **−128 to +63**. Independent
Fraction ceilings verify all actual and hypothetical totals.

| Budget TWD | Actual → hypothetical partial-pantry feasible | Actual → hypothetical empty-pantry feasible |
| --- | ---: | ---: |
| 0 | 112 → 112 | 0 → 0 |
| 20 | 137 → 138 | 0 → 0 |
| 50 | 155 → 158 | 0 → 0 |
| 100 | 172 → 175 | 1 → 1 |
| 200 | 197 → 197 | 3 → 2 |
| 500 | 212 → 212 | 4 → 4 |
| 1000 | 212 → 212 | 4 → 4 |

## Reproduce and verify

From `backend`, using the existing Python environment:

```powershell
.\.venv\Scripts\python.exe -m app.data.retail_web_audit --as-of 2026-10-07
# Optional actual catalog comparison: host guard + SET TRANSACTION READ ONLY.
.\.venv\Scripts\python.exe -m app.data.retail_web_audit --as-of 2026-10-07 --catalog
.\.venv\Scripts\pytest.exe tests/test_retail_web_audit.py -q
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\pytest.exe -q
```

The default command has no HTTP or database access. `--catalog` uses only the
already configured development DB, rejects other hosts, starts a read-only
transaction and explicitly forbids urllib retail HTTP. It never mutates ORM
prices. Changing `--as-of` or `--max-age-days` tests dated research assumptions;
it does not refresh prices. Use normal existing Flutter analysis/tests and
`scripts/test-android-release.ps1` from repository root; CI uses pinned facts only.

[Measured audit](retail-web-audit.json) records deterministic facts fingerprints,
quarantine reasons, derivation, freshness assumption, coverage and budget effects.
**465 backend / 20 focused audit tests, 139 Flutter tests, Ruff/formatting,
Flutter analyze and 91 Android release safety checks passed.** Inverting the
identity gate produces five failures; source restored byte-identically. Local
SQLite tests forbid non-read SQL and verify malformed-source replay leaves prices
and repeated recommendations unchanged, with zero retail HTTP. Independent
shared read-only arithmetic checks cover all 212 scenarios. No live retailer
scraping runs in CI or on the customer path.

No schema/migration, shared-development writes, deployment, new service, billing
change, recurring scraper, schedule change or public release occurred. Existing
Taichung/MOA/rice, consensus, contradiction, conversions, provenance, source
isolation and synthetic fallback stay intact. Retail-source failures cannot erase
history because this research tool cannot write; a later authorised importer must
preserve accepted history and fall back when stale, rather than replacing it with
partial data. The existing worker remains unchanged. Production is untouched.

One concise entry is appended to the external development DOCX, preserving all
37 preceding pages. The next useful milestone is **a provider-approved minimal
packaged-grocery feed or explicit permission for these factual records**, followed
by repeat dated observations to calibrate freshness and an audited development-only
integration. Source-only quantities and the 43 unresolved dimensions remain a
separate recipe-measurement bottleneck. No immediate user action is required to
complete this investigation; retailer outreach would need explicit authorisation.
