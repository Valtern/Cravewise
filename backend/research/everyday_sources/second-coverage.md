# Second everyday source tranche

**166 distinct additions** replayed onto the frozen 927, for 1,093 recipes in isolated SQLite. The 927 already contain the earlier 39 additions, so the two rounds contribute **205** additions against the original 888. The second bundle remains a research artifact.

| Publisher | Added | Pinned local source |
| --- | ---: | --- |
| HowToCook | 57 | Unlicense at commit `3dfa950f6daf0a5b311fc46619f1b559bac980c4`; archive bytes verified for all 57 |
| Wikibooks | 99 | Per-page revision and history; original wikitext matched all 99. CC BY-SA 4.0 attribution and adaptation terms accompany each recipe |
| Based Cooking | 10 | Unlicense at commit `9d4a31a040eedd61e4fb608cb0c114ff9a7c4dd2`; text matched all 10 records in the pinned expansion archive |

The bundle contains 123 mains, 9 breakfasts, 27 sides, 4 snacks and 3 beverages. It closes several gaps from the local Gemini review with chicken phở, salmon onigiri, potato-starch agedashi tofu, bacon okonomiyaki, tonkatsu with rice and cabbage, tofu pad thai, and Thai basil chicken. New York-style cheese pizza, soft refried-bean tacos, roast Brussels sprouts, roasted vegetable penne and a peanut butter banana smoothie add Western coverage. Yangzhou char siu fried rice is distinct from the existing simple egg and shrimp fried rice. Chilled buckwheat noodles with chili crisp and grilled salmon with lemon butter are adjacent to the requested zaru soba and pan-seared lemon-butter fish.

## Curation

- Started with the no-external-link HowToCook pool and held Based Cooking records. Screened all 3,495 available Wikibooks records locally by demand keywords, parse quality, source-rights markers and frozen identities. The Wikibooks screen queued 1,041 for prioritization using known canonical matches. Screen counts represent automated triage.
- Read the admitted recipes' ingredient and cooking sections together. Kept required cooking liquids, fats, seasonings and serving ingredients, including those introduced in the method. Used documented branches when ingredient choices affected the inventory. There are 105 selected source measures tied to the original alternatives, with the underlying rows available in the source archive.
- Preserved 633 supported numeric rows and 988 nullable rows with source measures and `source-measure-pantry-required`. No density or package-weight assumptions. All 71 recipes using unspecified cooking oil retain both peanut and soy uncertainty. Packaged ingredients retain uncertainty where composition is unresolved. The bundle's 150 supplemental identities are scoped to the offline replay.
- Compared publisher identities, normalized titles, Chinese titles and reviewed dish keys against both 927 snapshots. Also compared dish names and preparations for near matches. Retained Chinese-language methods where the source supports them and marked the wording or branch adaptations in the license credit.

## Selected holds

| Dish or source | Why it stayed out |
| --- | --- |
| HowToCook Taiwanese lu rou fan | The pinned method adds shallots twice and leaves prepared garlic without an insertion point. |
| Wikibooks beef phở | The method relies on hot broth poured over raw beef, with no verifiable doneness endpoint. The chicken phở passed. |
| Wikibooks bulgogi | The measured soy-to-sugar ratio conflicts with the recipe note. The earlier catalog already covers a bulgogi-style beef bowl. |
| Kimchi jjigae, zaru soba and katsu curry | The local title and source review did not establish complete recipes for these exact dishes. The bundle includes nearby recipes where warranted. |
| Based Cooking shrimp and grits | The source names a third-party recipe video as its derivation. The local archive does not establish that contributor's reuse rights. |
| Wikibooks ají de gallina | The required potato garnish has no preparation step in the pinned method. |
| Based Cooking chilled corn salsa | The method only thaws the frozen corn and does not establish that it is ready to eat. |
| Wikibooks chicken and broccoli curry casserole | The existing catalog already has a materially similar chicken curry casserole. |

## Audit

The replay uses the existing `promote_discovery_catalog` path and its `reviewed_selection` validator. Both the frozen snapshot and its safety-corrected 927-row counterpart returned 166 dry-run and 166 applied additions, zero additions on repeat, and zero price additions. Existing recipes and prices matched throughout. Four negative checks rejected a duplicate, changed raw text, an inconsistent displayed alternative and a removed peanut hold. The focused backend suites passed 29 tests with the scratch temp directory. Ruff formatting and lint passed on [second_replay.py](second_replay.py).

- [Candidate bundle](second-candidates.json.gz), SHA-256 `eb3d466f6c0af895a88ef9fc80f1cd373105de05df3751f4c02abcb67aebebdb`
- [Full source evidence](second-source-evidence.json.gz), SHA-256 `e6ac0ff8c00afc23d9ddb141b9605692c71fb0d53be46d9cceb3e24aa47c30cf`

SQLite verification covers admission and serialization. Live activation, ranking and budget lift were outside this run.
