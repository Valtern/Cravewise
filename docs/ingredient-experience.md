# Ingredient discovery and bounded adaptation advice

21 October 2026. Implemented on `experimental` for PR #37. The temporary human
study and frozen retrieval experiments remain intact.

## What the audit actually found

The frozen catalog has **926 identities and 888 recipes**; a separate read of the
live development API confirmed 926 identities. All canonical names were already
ASCII: this work does **not** claim to translate 926 untranslated ingredients.
The main problems were opaque romanizations, inconsistent display punctuation,
source-language names unavailable to pantry search, and an eager 926-row pantry
with 15-item shortcuts (**62 groups**, rather than the estimated 68).

There were **zero case-folded/trimmed canonical collisions**. That is a narrow
duplicate check, not proof that every identity is unique. Thirty-seven names
explicitly say “unspecified”; 40 identities are absent from required recipe lines
in this snapshot. These remain selectable. Plausible overlaps such as dried chili
names require source-level adjudication before any migration. Generic, canned,
cooked and dried chickpeas retain separate identities. No identities were merged.

Twelve reviewed display clarifications include **Ciba → Pounded glutinous rice
cake (ciba)**, **Joshinko rice flour → Non-glutinous rice flour (joshinko)**,
Youmaicai leafy greens, Myoga ginger bud and editorial brand/French punctuation.
The keys used by recipes, prices and saved pantries are unchanged. The proposed
Seguro iwashi species correction was withheld: retained review evidence and the
publisher's [“Seguro sardine” presentation](https://www.maff.go.jp/e/policies/market/k_ryouri/search_menu/4032/index.html)
do not justify silently combining sardine and anchovy identities.

## Working pantry experience

Pantry opens with 24 editorial staples, including rice, egg, oil, vegetables and
tofu. **All ingredients** exposes the complete lazy list; **Selected** exposes
every chosen identity, including selections beyond the eight compact shelf chips.
Twelve categories replace numbered ingredient shortcuts:

| Browsing category | Identities | Browsing category | Identities |
|---|---:|---|---:|
| Vegetables & mushrooms | 160 | Fruit | 60 |
| Meat & poultry | 79 | Fish & seafood | 50 |
| Dairy, eggs & alternatives | 55 | Beans, nuts, seeds & tofu | 72 |
| Rice, grains & noodles | 73 | Bread & baking | 105 |
| Herbs & spices | 97 | Sauces & condiments | 97 |
| Oils & fats | 19 | Stocks & drinks | 59 |

Categories express browsing use, not allergen, nutrition or identity equivalence.
Every grouped name received primary engineer review, including 61 corrections or
assignments to an initial token-rule proposal. Frozen required-recipe frequency
breaks ties after explicit staple rank; it is not personal popularity. Pure
frequency was rejected for the default because this source mix overemphasizes
Western baking and would hide ordinary rice.

Global search ignores the current category/view while text is present and ranks
exact names before prefixes and substrings. Multiple tokens must occur within a
single canonical name, display name or search term. There is no fuzzy merging.
**583 search terms**, including **484 with CJK/Hangul characters**, cover **291
ingredients (31.4%)**. They reuse admitted source identity evidence and reviewed
official price labels; four Korean terms add narrow source-backed coverage.
The transformation ledger retains original expressions and source URLs.

`감자`, `じゃがいも` and `馬鈴薯` discover potato. `scallion` discovers green onion.
The ambiguous term **桂皮** returns cassia bark and cinnamon stick as two choices.
Neither term is converted into a pantry identity automatically. Existing broad
matching aliases, such as spring onion, were excluded from this new search layer;
the legacy matching policy itself was not rewritten.

Tests with all 926 entries at **320, 390 and 768 px** verify native discovery,
separate ambiguous results, unchanged canonical selection and fewer than 30
mounted ingredient rows. Browser inspection also exposed missing native glyphs;
a **232,892-byte**, licensed Noto subset bundles all 493 non-ASCII characters in
this presentation artifact. It avoids runtime font downloads for supported names.
Short searches use compact results instead of a mostly empty tall list. Font
provenance and rebuild instructions are in [assets/fonts](../assets/fonts/README.md).

These are measurable reductions in navigation and widget construction. No human
task-time, frame-time or satisfaction improvement is claimed; actual-device and
participant usability testing remain next steps.

## Relationships and substitutions

The audit uses binary **required-ingredient presence per recipe**, counting each
identity once regardless of repeated lines or quantities. Among 14,562 observed
pairs, 1,321 occur in at least five recipes. The highest supported Jaccard pair
is gochujang with rice wine of unspecified type: support 12, Jaccard 0.461538,
lift 29.848739. Light and dark soy sauce co-occur in nine recipes (Jaccard
0.391304). These expose complements, source bias and recipe families, not
interchangeability. Rare-pair lift/NPMI are unstable. No association or embedding
score is promoted to an automatic substitute rule.

Existing related-form metadata remains distinct from four new directional
**manual advice** records: fresh basil, thyme, oregano and rosemary to their
dried counterparts **in cooked flavouring contexts**. The general starting
guidance is one teaspoon dried for one tablespoon fresh, then adjust to taste.
This is a volume guideline, not a gram or price conversion. Health Canada's
[fresh and dried herb guidance](https://www.canada.ca/en/health-canada/services/food-guide/eating-support/kitchen/cooking-skills/best-uses-fresh-dried-herbs.html)
supports reduced dried quantities and preparation-dependent uses. Fresh garnish,
pesto, texture and bulk are explicitly excluded; this is not universal recipe
equivalence or an allergen guarantee.

Ingredient details expose the source and limitations. Recipe instructions show a
possible adaptation only when the original herb is missing and the named dried
alternative is selected. The card never edits the pantry, quantities, missing
list, price, restrictions or eligibility. A regression proves dried basil still
fails an exact fresh-basil **cook-now** requirement and leaves an unpriced missing
original ingredient unpriced. Recipe/price evidence, Phase 1 and MiniLM/GPU code
were not modified. No schema migration is required.

## Verification and reproduction

Local verification: **1,210 backend tests passed**, 17 opt-in isolated PostgreSQL
permission tests skipped locally; final focused metadata/API tests passed seven.
The final Flutter suite passed **181 tests**, including compact result sizing and
the font integration; Flutter analysis passed. CI also runs
the 17 PostgreSQL permission tests against a disposable PostgreSQL 18 service.
Relevant backend lint/format covers 224 files. The one existing TestClient
deprecation warning is unchanged.

From `backend/`:

```powershell
python -m research.ingredient_experience.audit
python -m research.ingredient_experience.build
pytest tests/test_ingredient_presentation.py tests/test_ingredients_api.py
```

The checked-in [review inputs and ledger](../backend/research/ingredient_experience/)
separate editorial decisions, all category assignments and evidence extraction.
Builders perform no database writes or network requests. The source snapshot's
decompressed SHA-256 remains
`a9463cb7fc2526bcaf06446c26f24e185a176ef85b7a719f54b47d1f6271a97b`.
Runtime metadata is keyed by canonical name, with a safe display/category fallback
for future unknown names. Its hash, review/source hashes and complete term ledger
are in `transformation.json`. Rebuild fonts separately when new characters arrive.

Appended one 442-word development entry to the requested Word history, growing it
from **63 to 64 pages**. All 767 prior paragraphs and all prior XML bytes remain;
the other 16 DOCX archive members are unchanged. Word PDF export confirms all 63
historical pages have identical extracted text and pixels at 85 DPI. The appended
page was visually inspected. Before SHA-256:
`754e23eca6cea5c1f83de1c0b18ed6863637d3d2863aaa1415b3ca6859dbcfad`;
after: `69a9a18829c49b6cabf16274c2e8afb57423d165edd384d35eff3a6c4fdcb95e`.
The packaged renderer was unavailable because LibreOffice is absent; the installed
Word application performed hidden read-only PDF exports instead.

User-authorized AGY Gemini 3.8 Flash High classification attempts returned no
usable output after timeouts/interrupted streams; **none was accepted**. Only
ingredient names were sent, with no customer data. Primary review determined the
final categories. No training, GPU instance or Colab session was started.

Next work should prioritize source-reviewed identity overlaps, broader Korean
coverage, observed pantry task times and a small expert-checked recipe-specific
substitution set. Automatic quantity/price conversion needs evidence about
preparation yield, density and functional role. Preserving current distinctions
is preferable to inventing that evidence.

The separate [Railway diagnostic](railway-diagnostic-2026-10-21.md) checks live
operation after security remediation; it is not a retrieval-quality evaluation.
