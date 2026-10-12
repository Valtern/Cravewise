# Catalog expansion milestone 0.7.1

The reviewed bundle adds 395 recipes to the 303 browseable starting catalog,
achieving **698 of the 700 target (99.7%)**, with **335 standalone main/breakfast
recipes**, up from 95. Two fewer recipes than the nominal target is preferable
to promoting unresolved candidates. This is AI source-based curation, not
independent human or chef sensory validation.

## Starting state and scope

Existing `experimental` at `0bc97adfd2a9054dc14d4a7e21ed8a9debaf321a`; main had
merged prior PR 31 at `37fab92`. User-reported public release: `0.7.0+19`.
Development: 307 active imports, four incomplete withheld, 303 browseable,
307 operational ingredients and 100 inactive synthetic fixtures. The source
version is now `0.7.1+20`; a local signed build is verified. The user subsequently
authorized merging after successful CI/development checks, which triggers the
existing automated Android release. No Android release is published manually.
No production records, branches, signing, package identity or farmer assets change.

## Sources and curation

| Collection | Discovered | Accepted | Rejected | Quarantined |
|---|---:|---:|---:|---:|
| USDA/ICN home recipes | 137 | 113 | 3 | 21 |
| NIH/NHLBI cookbooks | 117 | 101 | 9 | 7 |
| Based Cooking | 440 | 181 | 57 | 202 |
| Total | 694 | 395 | 69 | 230 |

USDA/ICN uses its public WordPress recipe API, scoped to six-serving home batches.
NHLBI uses canonical PDF text, title locations from EPUB, and explicit corrections
for split ingredient lines and multi-page methods. Community recipes come from
repository commit `9d4a31a040eedd61e4fb608cb0c114ff9a7c4dd2`, retaining authored
Markdown, contributor names/handles and file hashes. Reject/quarantine records
and original source evidence are frozen, rather than discarded or counted as food.
Cross-source title/ingredient comparisons flag possible duplicates for method
review. Different complete preparations remain distinct; simple ingredient swaps
and repeated existing recipes are withheld. No synthetic recipes are added.

Primary source/license and credibility records:

- [USDA/ICN home collection](https://theicn.org/cnrb/recipes-cacfp-homes/),
  [ICN educational-material terms](https://theicn.org/icn-resource-search/).
  Institutional authorship; no individual chef qualification is inferred.
- [NHLBI Family Meals](https://www.nhlbi.nih.gov/resources/keep-beat-recipes-deliciously-healthy-family-meals),
  [Dinners](https://www.nhlbi.nih.gov/resources/keep-beat-recipes-deliciously-healthy-dinners),
  [published content policy](https://www.nhlbi.nih.gov/about/contact/trademark-branding-and-logo).
  Acknowledgments identify chef David Kamen and institutional testing; Dinners
  includes legacy material, so individual authorship is not asserted for all 101.
- [Based Cooking pinned Unlicense](https://github.com/LukeSmithxyz/based.cooking/blob/9d4a31a040eedd61e4fb608cb0c114ff9a7c4dd2/LICENSE.md).
  180 accepted records name contributors; ragù credits repository contributors.
  Professional culinary qualifications remain unverified.

NHS Healthier Families (196 discoverable recipes), Queensland Health (CC BY-ND),
Canada Food Guide, Food Hero and EatFresh were investigated and their published
copyright/license findings recorded. They were not imported in this bundle.
Historical public-domain cookbook candidates were unsuitable for routine modern
home cooking without substantial ambiguity/safety review. A private MyPlate
archive was not promoted as a verified primary USDA feed. The user asked for
published license citations, not a separate permissions project. No protected
third-party instructions are automatically paraphrased to bypass their license.

## Category and ingredient growth

| Category | Before | After | Added |
|---|---:|---:|---:|
| Main dishes | 67 | 282 | 215 |
| Breakfast | 28 | 53 | 25 |
| Side dishes | 60 | 147 | 87 |
| Snacks | 13 | 26 | 13 |
| Desserts | 53 | 73 | 20 |
| Beverages | 13 | 15 | 2 |
| Cooking preparations | 69 | 102 | 33 |
| Browseable total | 303 | 698 | 395 |

702 active imports include the four existing incomplete records, still withheld.
The default Meals category grows by 240; components make up only 33 additions.
The operational ingredient vocabulary grows **307 → 708**: 396 new reviewed
identities and five already reviewed ingestion identities newly used operationally.
Five duplicate source labels were merged exactly, with conservative uncertainty.
Important preparation, animal, grain and product-form distinctions remain.

Original ingredient expressions survive alongside canonical names. Unknown
quantities, package sizes and price evidence stay explicit. Compound/shared
amounts receive a manual-review flag, blocking misleading partial or duplicated
quantity estimates. Existing household models supply supported estimates for
367 new recipes; no new prices or price-research infrastructure are introduced.

## Costs and discovery

Counts below use the frozen development evidence, whole authored batches,
existing Phase 1 rules and existing prices. Parentheses show newly added recipes.
The staples pantry is the 14 explicit names in `research/catalog_expansion/audit.py`.

| Pantry and scope | No limit | TWD 100 | TWD 300 | TWD 600 |
|---|---:|---:|---:|---:|
| Empty, all categories | 698 (395) | 48 (6) | 82 (9) | 92 (9) |
| Empty, Meals | 335 (240) | 6 (0) | 14 (0) | 19 (0) |
| Staples, all categories | 698 (395) | 87 (13) | 110 (14) | 116 (14) |
| Staples, Meals | 335 (240) | 16 (1) | 21 (2) | 25 (2) |

Numeric coverage is a substantial remaining limitation. With an empty pantry,
524 recipes first fail unknown quantity and 80 first fail compatible price
evidence. These are deterministic first reasons, not exhaustive/additive labels.
No limit does not imply a known or zero cost. Pantry ownership can make an
otherwise uncostable ingredient feasible; it never creates a purchase price.

The new optional discovery response and Flutter disclosure explain complete
catalog size, category size, matches and first exclusion reasons, with category
counts and guidance to select All recipes. Constraints remain enforced. Changing
pantry, budget, restrictions, category or craving invalidates the result identity
and uses the existing refresh/stale behavior; no control is silently relaxed.

## Instructions and five-card navigation

Every accepted record has a complete source-supported method. Main actions are
numbered, existing nested actions become bullets, and preparation/cooking sections
stay together. Paragraphs are not blindly split at each sentence. PDF corrections
and their reasons remain in provenance; original measures, timings, temperatures
and warnings are retained. Credits/license/change notices use the existing
separate attribution presentation. Existing 303 recipes retain their source text
and the previously reviewed instruction formatter.

One Pantry-inspired numbered pager provides previous/next and at most five cards
per page. The controller uses bounded 100-result backend batches, eight-entry LRU,
five-minute expiry, revision checks and direct distant-page fetching. Five-card
lists remain lazy, reset scroll per page and retain expansion during navigation.
UI tests cover 303 ranked IDs at 320 px; controller tests cover all 700 fixture
IDs exactly once across 140 pages and seven requests. The real isolated dataset
contains 698 unique reachable IDs across seven backend batches, ending with three
cards on page 140. A six-card mutation failed three tests; source was restored.

## Semantic and resource validation

Phase 1 still determines eligibility; Phase 2 ranks the complete eligible set
before revision hashing and slicing. The serving index contains 702 vectors,
including the four withheld records, with 395 new vectors and all 307 historic
vectors reused exactly. Frozen Phase 2 vectors now have a separate research file.
The complete original diagnostic experiment still reproduces its recorded output.
No training, GPU, vector database, paid inference or Phase 3 RAG is added.

Repeating the unchanged 24 source-property queries on the expanded catalog gives
dense nDCG@5 **0.646575** (historical 0.800095), precision@5 **0.508333**
(historical 0.466667), and MRR 0.699621 (historical 0.877796). Expanded lexical
nDCG@5 is 0.511643 and Phase 1 is 0.099607. The larger corpus materially affects
ordering: chilled noodles, cold crunchy sides and combined attributes remain
failures. These reused diagnostics are neither fresh held-out data nor human
relevance evidence. The algorithm was not tuned to improve this small benchmark.
`backend/research/catalog_expansion/ranking.json` freezes every result and input
hash; its regression test reproduces the full output without changing old results.

Local Windows/Python 3.11/SQLite CPU audit: all-category baseline median 258 ms;
expanded semantic median 1,479 ms (maximum 1,581 ms over seven repeats), Meals
median 899 ms, first cold complete request 1,972 ms. Query counts are eight for
all categories and six for Meals. Largest measured 100-result semantic response
is about 2.12 MB; only five cards mount. Audit process peak RSS is about 327 MiB,
including frozen sources, SQLite, evaluation records and the CPU model. Serving
vectors occupy 1,208,875 bytes. These are local measurements, not physical-device
or Railway guarantees. Existing hosting remains one replica, two vCPUs and 1 GB.

Local verification: **617 backend tests**, Ruff lint/format, Flutter analysis,
**176 Flutter tests**, **92 Android release-safety checks**, and signed Android
release build. APK package `com.cravewise.cravewise`, version `0.7.1+20`, and the
permanent signing certificate are verified. No Android device/emulator was
connected, so hardware interaction/performance is not claimed. Existing Gradle,
AGP and Kotlin versions build with future-support notices; upgrade is outside scope.

Shared-development activation, exact CI/deployment checks, live request timings,
Word-log verification and final PR/commit status are recorded in
`catalog-expansion-development-verification.md` after deployment. The user has
authorized merging after successful CI and Railway checks, followed by main
CI/CD verification and repair of any failures. The catalog target is approximately met;
numeric-budget completeness and independent relevance/sensory validation remain
explicit limitations. No significant functionality was removed in this development stage.
