# Ingredient preprocessing and candidate review

CraveWise now has an offline, audit-only ingredient matcher. Unicode normalization,
source-scoped reviewed aliases and a character TF-IDF index retrieve existing
identities. Deterministic checks expose preparation, edible part, acquisition form,
dairy/species meaning, explicit restriction tags and unit incompatibility. A cosine
score is retrieval evidence, never a probability or permission to merge.

The API, recommendation service and nightly price sync do not import or call this
tool. It has no database or HTTP dependencies and no catalog-write option. Its JSON
output goes to evidence review and the existing explicit, protected promotion
workflow. Customer ranking, frontend, migrations and release workflow are unchanged.

## Reproduce fitting and evaluation

Use Python 3.11 or newer in the existing backend environment. Fitting uses only the
standard library and the project's pinned data; no additional ML package, GPU,
paid API or live dataset download is needed.

```powershell
cd 'D:\Internship project\Cravewise\backend'
.\.venv\Scripts\python.exe -m app.data.ingredient_matching_train --freeze --report app/data/ingredient_matcher_evaluation.json
.\.venv\Scripts\python.exe -m pytest tests/test_ingredient_matching.py
```

`--freeze` deliberately updates the frozen artifact and its manifest. The manifest
records input and code SHA-256 digests, preprocessing version, selected features,
algorithm, deterministic group seed, Python/platform, timestamp, duration and
artifact checksum. Source digests normalize UTF-8/LF across Windows/Linux; the
artifact digest covers exact bytes and Git preserves its line endings.
Review/recommit all changed outputs together. Repeated fitting
of the same inputs produces identical artifact bytes; timing/timestamp metadata
may differ. IDF is `1 + log((1 + document_count)/(1 + document_frequency))`; term
weight is `(1 + log(count))*IDF`, with L2 normalization and maximum cosine over
each identity's labels. Character n-gram ranges 1–3, 2–4 and 3–5 were compared;
validation selected 2–4. No classifier threshold or automatic decision is fitted.

The 263 promoted identities supply candidate names. Seven additional ingestion
staging identities are excluded. There are 1,471 distinct positive rows: 263
canonical names, 1,010 accepted recipe lines, 76 reviewed English aliases, 94 MOA
trade aliases, 22 Taichung aliases and six rice field labels. Repeated normalized
source/identity surfaces collapse together, retaining revision evidence.
The 25 explicit rejected price labels test existing rejection rules; they do not
fit IDF. The other 855 unresolved official labels and all quarantined recipes
are excluded from fitting. Two ambiguous spring-onion aliases are also excluded.

## Evaluation and limits

Identities are ordered by SHA-256 of `cravewise-ingredient-groups-v1` plus identity
name: 157 train identities, 53 validation, 53 test. All recipe/alias/language rows
of a held-out identity are excluded from fitting and retrieval aliases. Public
canonical names remain in the destination index; this is retrieval into a known
vocabulary, not learning unseen identity classes. Validation alone selects features.
See the full JSON for split lists, row counts, failures and every experiment.

| Held-out test, 237 real reviewed queries | Top 1 | Top 5 |
|---|---:|---:|
| Exact source alias lookup | 0.0% | 0.0% |
| Normalized sequence similarity | 21.9% | 36.3% |
| Selected character TF-IDF | 54.0% | 76.8% |

The exact baseline has no held-out aliases and is deliberately measured separately
from known-alias lookup. TF-IDF retrieved 128/237 correct first candidates and
182/237 correct top-five candidates. **109 first candidates were wrong.** They
require review; deploying top-one auto-merges would be unsafe. Known-alias lookup
recovers 1,208/1,208 indexed noncanonical positives, a sanity check rather than a
generalization claim. All 25 real reviewed rejected labels stay blocked. Authored
adversarial safety fixtures are separate from these empirical benchmark labels.

English results are recorded separately. All 34 Chinese queries in identity
holdout fail: Unicode character features cannot invent unseen bilingual links.
In a second evaluation with every Taichung alias withheld, the existing MOA
Chinese aliases enable TF-IDF to retrieve 17/22 top-one/top-five answers (77.3%).
String similarity gets 16/22 first and 17/22 top-five answers. Five Taichung cases
remain unresolved. There is no authoritative machine translation. Reviewed,
source-specific Chinese aliases remain necessary.

The frozen artifact is approximately 397 KB and uses JSON IDF weights, reviewed
labels and rejection/quarantine decisions. Loading verifies SHA-256 against the
version-controlled manifest, rejects unsupported versions/nonfinite weights and
fails closed for missing/corrupt artifacts. JSON has no arbitrary-code
deserialization. Integrity assumes the code/manifest come from the trusted Git
revision; SHA-256 alone is not authentication.

## Dataset investigation and attribution

FoodBench's **dataset** is CC BY 4.0 in the [Zenodo v1.0 metadata](https://zenodo.org/api/records/17798877).
Its [code](https://github.com/matejMartinc/FoodBench) is separately MIT. CC BY 4.0
permits redistribution/adaptation within the licensor's rights with credit,
license link and change indication, including an appropriately attributed
derivative artifact. The acquired synonym component is 2,739,113 bytes/11,463
English instruction pairs, checked against published MD5 and recorded SHA-256.
Observed fluid-milk → frozen-dessert and dry-soup-mix → prepared-soup matches make
this food-composition linking relation unsuitable as purchased-ingredient truth.
None of its rows fits the deployment artifact. Other components' licenses are
not inferred from this one, and Recipe1M+ restricted data was not acquired.

[FoodOn contributors](https://foodon.org/) publish native ontology material under
[CC BY 4.0](https://github.com/FoodOntology/foodon/blob/cd73540243a84bcd511a500d9a497d12d7dc02f6/LICENSE.txt).
The pinned 10,089,343-byte synonym export includes organism/import classes,
exact/broad/narrow scopes and raw/processed distinctions. Imported ontologies
retain their rights. Bulk synonyms were not fitted. Native FOODON_00003697
supplied a candidate scallion/green-onions equivalence, independently confirmed
against [Wikibooks contributors' Green Onion revision 4520553](https://en.wikibooks.org/w/index.php?oldid=4520553&title=Cookbook%3AGreen_Onion).
Changes: two explicitly reviewed English aliases, no taxonomy imported.

Existing recipe labels retain their Wikibooks revision credits and
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) licensing in
`real_catalog.json`. Official labels retain Taiwan agency/dataset attribution and
[Government Open Data License 1.0](https://data.gov.tw/license) provenance in the
source ledgers and `catalog-source-review.md`. The fitted/normalized artifact is
offered under CC BY-SA 4.0 with attribution through its manifest, each row's
evidence, these documents and original source histories; no images were copied.
`ingredient_dataset_provenance.json` records conclusions and exact snapshots.

Public research snapshots are optional and stay outside version control:

```powershell
.\.venv\Scripts\python.exe -m app.data.ingredient_dataset_review --cache .ingredient-cache
```

The acquisition command verifies fixed SHA-256/size limits and Zenodo's published
MD5. CI never calls it. Only small project-reviewed derivatives and artifacts are
committed; no external raw dataset is shipped.

## Use the manual audit command

```powershell
.\.venv\Scripts\python.exe -m app.data.ingredient_matching --label scallion --source recipe --unit g --benchmark
.\.venv\Scripts\python.exe -m app.data.ingredient_matching --input labels.json --report candidates.json --benchmark
```

The input is a JSON list, for example:

```json
[
  {"label":"青蔥","source":"taichung","unit":"g"},
  {"label":"lemon juice","source":"recipe","unit":"g"},
  {"label":"flour","source":"recipe","identity_resolved":false},
  {"label":"new source ingredient","source":"recipe","rights_reviewed":false}
]
```

Supported sources are `canonical`, `recipe`, `wikibooks`, `taichung`, `moa-trade`
and `moa-rice`. Output includes original/normalized label, top candidates, cosine
score, reviewed exact status, bounded source evidence, blockers, uncertainty and
review action. `likely_match` requires a single reviewed source alias with no
blocker. Fuzzy scores always need explicit review. No candidate can create an
identity. An unresolved identity/rights flag blocks even an exact score of one.
Unknown or incompatible units require source-only retention or separately
reviewed conversion; this matcher never performs density/yield conversion.
Even the existing whole-egg conversion must go through the separate reviewed
price-conversion registry, rather than bypassing a matcher unit blocker.

Normalization changes Unicode presentation/case/punctuation only. It preserves
semantic modifiers, numbers and Chinese characters. Form checks are conservative
lexical guards rather than a complete food ontology: missing preparation detail
can remain unresolved even for a known alias. An absent `unit` means unit review
was not supplied, never price authorization. Input is bounded to 2 MB/2,000 rows,
512 characters per label and ten candidates maximum. There are no network calls,
training steps, migrations or database writes in this command.

## Catalog and mapping review

All 263 canonical names have neighboring candidates recorded in the evaluation.
The focused review retains distinct fruit/juice, leaf/seed, whole/cut, named/generic
species and purchased/processed forms. No confirmed duplicate merge is supported;
the count remains **263 → 263**. No hierarchy or schema migration was introduced.
Seven generic/specific families remain quarantined for migration decisions:
cumin/seed, oregano/dried oregano, chickpea forms, rosemary/dried rosemary,
thyme/dried thyme, generic/black/white Piper pepper and vanilla essence/extract.

The legacy recipe alias `dried oregano → oregano` conflicts with the newer
promoted dried identity. It is excluded from fitting; existing operational rows
remain intact pending explicit source re-curation. `spring onion(s)` is regional
and can describe a bulb-bearing form: new preprocessing quarantines those raw
aliases without changing existing customer or ingestion records. Two exact
`scallion(s) → green onion` recipe aliases were independently accepted; no official
price alias was added. The version-controlled decision ledger contains evidence,
license and limits. The complete 997-label source audit retains all 117 accepted
and 880 quarantined decisions; model candidates do not promote the latter.

## Shared development and release

At start, main/experimental/HEAD were `e1db2c804b95fb20ab616cd71f64e10071489365`;
public release was 0.5.1+13. Read-only shared development verification found schema
0006, 263 ingredients, 212 active real recipes, zero active synthetic recipes and
100 retained fixtures. There are 958 source-only recipe ingredient lines; matching
does not invent their quantities or make them priceable.

Canonical default-unit coverage before this work: 21 direct retail, 33 direct
wholesale, one standard-unit derived, zero edible-yield, 208 synthetic fallback,
zero unpriced. No price alias or catalog row was altered, so there is no claimed
coverage gain. Source absence and incompatible/unresolved form remain distinct
causes: matching cannot create butter/flour inventory, price a cut using a whole
bird, or infer edible pod yield. Remaining ambiguous Chinese labels are unresolved,
not counted as confirmed source absence. Final read-only coverage is recorded
with the Railway validation results.

Railway development currently has a 2-vCPU/1-GB replica limit and trial credit.
The selected architecture is a manual run-and-exit command in the existing
backend container. It requires no additional service, plan, startup command,
schedule, model-serving infrastructure or retraining on Railway. The committed
`f31cd4f` package was SHA-256 verified and run from `/tmp` through the existing
development console: 25 rows, 43.0-ms load, 3.2-ms median/9.5-ms maximum inference,
30.4-MiB process peak RSS. The actual cgroup permits 2 CPUs and 999,997,440 bytes.
No replacement API image or permanent service configuration was deployed before
approval. Temporary files survive only this container; after an approved merge,
the existing Docker/package-data rules ship the command durably. See
`ingredient-preprocessing-verification.json` for measured limits and state.
Read-only remeasurement preserves every canonical coverage class above; all 307
pantry/active-recipe unit pairs remain 22 retail, 33 wholesale, one standard-unit,
zero yield-derived, 208 synthetic and 43 unpriced. Backend 428, Flutter 138 and
release-safety 91 checks passed, with clean Ruff/analyzer/format checks. Disabling
the blockers made ten safety tests fail, then the file was restored exactly.
Production stays untouched. The public release remains
0.5.1+13 until a future user-approved main merge runs the existing release-owned
workflow. The PR is deliberately left unmerged.
