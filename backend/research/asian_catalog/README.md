# Offline Asian catalog research

This directory acquires source evidence and freezes the reviewed Asian addition
for the 0.7.x milestone. It is never imported by customer API routes.
Acquisition, translation, identity review, quantity review and final acceptance
are separate steps. None of these commands activates a recipe or generates prices.

The bounded addition accepts 186 of 333 candidates: 72 Japanese, 63 Korean and
51 Chinese recipes. The other 147 remain held in `review_inputs.json.gz`, with
their reasons and source identities. Initial mapping covered 3,330 literal
variants; unresolved identity, form, material composition and source-amount
scope are not promoted. The user's reduced scope makes 1,000 recipes optional.

The isolated replay expands 702 active imports / 698 browseable recipes to
888 active / 884 browseable, and 708 canonical ingredients to 926. Mains and
breakfasts rise from 335 to 442. The final categories are main 385, breakfast 57,
side 198, snack 37, dessert 87, beverage 18 and cooking preparation 102;
four pre-existing incomplete entries remain outside browsing. No recipe or
historical price is removed or overwritten. Shared development activation is a
separate guarded command after the manifests have been committed and pushed.

## Sources and authorship

- Japan: MAFF's Our Regional Cuisines. Discovery found1,365English entries;
  245bilingual candidates were examined across all47prefectures. Preserve both
  publisher editions, regional/provider credits, original amounts, raw hashes and
  each source-supported correction. Institutional/provider authorship does not
  establish individual chef testing. Record the published
  [MAFF Public Data License1.0 policy and exceptions](https://www.maff.go.jp/e/use/term_use.html).
- Korea:199English Hansik entries published by the Korean Food Promotion
  Institute, with INTERNATIONAL KOREAN MENU GUIDE700 credits. Preserve publisher
  English, Korean names, preparation/cooking/tip sections, original serving
  expressions and institutional attribution. Record the
  [published source policy](https://www.hansik.or.kr/contents/contentsDetail.do?cntntsSeq=27&menuSn=115).
- China:374Markdown recipes from
  [HowToCook at3dfa950f6daf0a5b311fc46619f1b559bac980c4](https://github.com/Anduin2017/HowToCook/tree/3dfa950f6daf0a5b311fc46619f1b559bac980c4),
  with its pinned[Unlicense](https://github.com/Anduin2017/HowToCook/blob/3dfa950f6daf0a5b311fc46619f1b559bac980c4/LICENSE).
  Contributor history and native originals are retained; professional culinary
  credentials remain unverified. The166-recipe shortlist received source-bound
  English translation and subsequent bilingual review;105were viable candidates.

License citations record what the publisher states. They do not claim blanket
third-party clearance or create a separate permissions investigation. Images are
not acquired or included. Restricted, unsafe, conflicting or incomplete source
candidates remain in their review ledgers.

## Controlled acquisition

Run from`backend` with a separate research cache. Live acquisition happens only
through an explicit research command, never during API startup or user requests.
Japan's selected file is a JSON list of discovered recipe IDs; China's selection
file contains frozen candidate decisions. Cached HTML/Markdown and manifests
remain outside the application until the final reviewed bundle is frozen.

```powershell
.venv\Scripts\python -m research.asian_catalog.acquire_japan --root C:\temp\cravewise-japan --selected C:\temp\japanese-ids.json --japanese-originals
.venv\Scripts\python -m research.asian_catalog.acquire_japan --root C:\temp\cravewise-japan --offline --selected C:\temp\japanese-ids.json --japanese-originals
.venv\Scripts\python -m research.asian_catalog.acquire_korea --destination C:\temp\cravewise-korea --download --native-titles
.venv\Scripts\python -m research.asian_catalog.acquire_korea --destination C:\temp\cravewise-korea --native-titles
.venv\Scripts\python -m research.asian_catalog.acquire_china --output C:\temp\cravewise-china --selection C:\temp\chinese-decisions.json
.venv\Scripts\python -m research.asian_catalog.acquire_china --output C:\temp\cravewise-china --offline --selection C:\temp\chinese-decisions.json
```

Cached source hashes are checked before extraction. HowToCook additionally checks
the pinned Git tree/blob identities and confines source paths to the explicit
cache. Japan bounds document reads; Korean offline extraction requires pinned
manifest entries. Parser/formatting fixtures in CI use no live websites or models.

## Instruction layout and remaining review

`format_methods.py` numbers authored Korean list items across preparation and
cooking sections, and renumbers Chinese main actions across authored method
groups. Nested source actions remain bullets; tips and notes remain separate.
It does not split sentences or change cooking measurements, warnings or ordering.
Image-only source markers are omitted. Source credits are added separately by the
existing promotion architecture.

The frozen `method-layout-audit.json` verifies that all111Korean and105Chinese
candidate methods retain their action/note words in order. Reproduce it using
the hash-bound handoff files:

```powershell
.venv\Scripts\python -m research.asian_catalog.audit_methods --korea C:\temp\identity-ready-candidates.json --china C:\temp\viable-candidates.public.json --output C:\temp\method-layout-audit.json
```

Antigravity`gemini-3.8-flash-high` handles current bulk mapping/adjudication.
Codex retains source checks, integration decisions and final verification. A
schema-valid result is not automatic catalog acceptance. Canonical form and
source-specific composition must remain intact, unknown quantities remain
explicit, source totals and their allocations cannot be charged twice, and
required process oil/water remains a cooking/purchase requirement even if it is
later discarded. Expanded human relevance validation remains separate from this
bounded delivery.

## Reproduce the accepted addition

From `backend`, ordinary rebuilding requires no source website, CLI model or
database. The frozen reviews retain original expressions, source and translation
evidence, canonical decisions and input hashes. The builder writes all three
activation manifests; fixture tests check exact reproduction.

```powershell
.venv\Scripts\python -m research.asian_catalog.build_catalog
.venv\Scripts\python -m research.asian_catalog.audit_catalog --before research/asian_catalog/catalog_before.json.gz --expanded research/asian_catalog/catalog_expanded.json.gz --output research/asian_catalog/catalog-audit.json
.venv\Scripts\python -m app.data.prepare_semantic --model-dir C:\temp\verified-minilm --snapshot research/asian_catalog/catalog_expanded.json.gz --base-index research/semantic_upgrade/legacy_vectors.json.gz
```

`catalog_before.json.gz` is a guarded public-food-only development export.
The replay uses isolated SQLite, proves additive/idempotent import and unchanged
existing recipes/prices, then traverses every feasible ID exactly once for each
budget scenario. Its timings include repeated full ranking for all backend
pages, rather than one HTTP request. The expanded index contains 888 fingerprints;
the pinned MiniLM encoder reuses baseline vectors without modifying their values.

No new price evidence is invented. With no pantry, No limit exposes all 884
recipes (186 additions); TWD 50/100/200/300 exposes 21/48/77/82, with zero additions.
With water, salt, sugar, cooking oil, soy sauce, garlic, rice and egg in the pantry,
these budgets expose 33/61/90/97, including 2/2/2/3 additions. Missing source
quantities and price evidence remain the main coverage limitation. These counts
use the frozen evidence date and complete-catalog scope; normal Meals defaults
and current evidence freshness may yield smaller results.

Exact g/ml/piece measures and supported Japanese 15 ml tablespoon, 5 ml teaspoon
and 200 ml cooking cup conversions are preserved without density assumptions.
Ambiguous rice cups and repeated ingredient totals stay unknown. Repeated
occurrences keep their source allocations and block automatic total estimation.
New recipes do not infer positive vegan/vegetarian labels from absent wording;
known animal constituents and uncertain prepared-food composition remain explicit.

This is source-grounded AI-assisted curation, not human cooking trials or verified
chef authorship for every recipe. MAFF/Hansik provide institutional attribution;
HowToCook contributor credentials remain unverified. Source/license links are
customer-visible; native titles remain in preserved provenance. Archived review
metadata stays outside ordinary serving projections. The 1,000 target is short by 116 browseable
recipes; unresolved candidates remain held instead of weakening the review bar.
