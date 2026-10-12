# Reproducible catalog expansion

This package freezes source candidates and **AI-assisted** culinary/ingredient
decisions. It is not chef testing, independent human relevance review or sensory
validation. Sources are acquired offline; customer requests never acquire data.

## Inputs and disposition

`review_inputs.json.gz` contains all 694 candidates, original expressions,
methods, source hashes, authorship fields, individual decisions and reasons,
proposed ingredient identities, and five reviewed exact identity merges.
`source_files.json` pins seven acquisition URLs, byte sizes and SHA-256 hashes.
The WordPress responses are dated snapshots rather than immutable feeds.

| Source | Candidates | Accepted | Quarantined | Rejected |
|---|---:|---:|---:|---:|
| USDA standardized home recipes hosted by ICN | 137 | 113 | 21 | 3 |
| NHLBI Family Meals and Dinners | 117 | 101 | 7 | 9 |
| Based Cooking pinned repository | 440 | 181 | 202 | 57 |
| Total | 694 | 395 | 230 | 69 |

Quarantines retain unresolved flour/ingredient forms, contradictory measurements,
incomplete methods, questionable food-safety directions and explicitly copied
third-party instructions with no documented original license. Rejections include
duplicates and unsuitable preparations. Source presence alone never authorizes
promotion. Final review withheld seven early provisional community acceptances.

NHLBI acknowledgments identify chef David Kamen and institutional testing. Dinners
also contains legacy recipes: do not attribute each recipe personally to him.
USDA/ICN records have institutional authorship. Community frontmatter identifies
180 names/handles; one accepted ragù credits repository contributors without a
named author. Professional qualifications are not asserted for community authors.

Published license citations are recorded, as requested by the user, without a
separate permission investigation: NHLBI's public-domain policy with stated
exceptions, ICN's educational-material terms (including the printed-resale and
identifier conditions), and the pinned Based Cooking Unlicense. No blanket
public-domain claim is made about the ICN partner website. Photographs and logos
are not copied. See each accepted record's `license` field for links and changes.

## Reproduction

From `backend`, Python 3.11+:

```powershell
python -m research.catalog_expansion.build_catalog
python -m research.catalog_expansion.audit
python -m app.data.prepare_semantic --model-dir .semantic-model --snapshot research/catalog_expansion/catalog_expanded.json.gz --base-index research/phase2/recipe_vectors.json.gz
python -m research.catalog_expansion.audit --semantic
python -m research.catalog_expansion.ranking
python -m pytest tests/test_catalog_expansion.py tests/test_catalog_extraction.py
```

The model files must already exist; intentional acquisition is
`python -m app.data.prepare_semantic --download --model-dir .semantic-model`.
Ordinary CI uses committed fixtures and vectors, with no live scraping/inference.
`audit.py` creates disposable SQLite tables; it never connects to Neon. It asserts
exact preservation of existing recipes, imports, ingredient records and stored
prices, idempotent activation, and all 698 unique eligible IDs across seven batches.
It reports cold/warm local latency, query count, response size and process RSS.
Performance fields vary by host; catalog and coverage counts are deterministic
at the snapshot's evidence date. Historical Phase 1/2 snapshots/results stay intact.

`ranking.json` reuses the original 24 queries, property predicates and frozen query
vectors on the expanded catalog, comparing Phase 1, lexical and selected dense
ranking. This is a repeated diagnostic, not fresh held-out or human validation.
Dense nDCG@5 is 0.646575 versus the historical 0.800095; precision@5 is 0.508333
versus 0.466667. Expanded lexical nDCG@5 is 0.511643. Combined attributes and narrow
requests remain weaknesses; a larger candidate set does not establish improved
user relevance. The diagnostic does not tune the serving algorithm.

To intentionally repeat source acquisition, install `.[research]` and run:

```powershell
python -m research.catalog_expansion.download_sources --destination C:/path/to/offline-sources
python -m research.catalog_expansion.extract_sources --sources C:/path/to/offline-sources --output C:/path/to/candidates.json
```

Changed bytes fail the download hash check and require a new explicit review.
EPUBs locate titles only; their damaged fractions are not authoritative. PDF
continuations and line wraps have explicit reviewed corrections in frozen inputs.
Extractor output is candidate discovery and must never be activated directly.

## Activation contract

Only after compatible code and the complete serving index are deployed:

```powershell
python -m app.data.promote_discovery_catalog --bundle expansion --expected-host VERIFIED_DEVELOPMENT_HOST
python -m app.data.promote_discovery_catalog --bundle expansion --expected-host VERIFIED_DEVELOPMENT_HOST --write
python -m app.data.promote_quantity_estimates --expected-host VERIFIED_DEVELOPMENT_HOST --write
```

The normal host guard, hash-bound source/quality reviews, complete disposable
validation and one caller-owned transaction apply. The expansion adds **zero
prices**. The isolated audit confirms the existing quantity promotion changes
only 367 new recipes, leaving previous source and pricing evidence unchanged.
Repeat activation adds nothing. No migration, startup seeding, production write,
new service, GPU, paid API, new branch or Phase 3 implementation is involved.

396 new ingestion identities plus five existing unactivated identities bring the
operational vocabulary from 307 to 708. Cooked/raw, frozen/fresh, dry/instant,
whole/refined and prepared-product forms remain distinct. Exact duplicate labels
are merged; composition uncertainty is conservatively unioned. Shared or compound
source amounts remain unknown instead of assigning the full amount to every food
or costing only the first term. Original expressions always remain available.

Cooking guides preserve source action groups and full tail sections, including
Modern Borscht's preparation and cooking sections and Alfredo's parallel methods.
Main actions are numbered; nested actions become bullets without sentence-level
fragmentation. Notes, timings, temperatures, warnings and original source evidence
remain. Credits are carried separately in the existing attribution response/UI.

Serving vectors cover 702 active records, including four withheld incomplete
records. All 307 historical vectors are reused exactly by content hash; 395 new
vectors are generated with the pinned MiniLM int8 CPU model. This avoids changes
to old vectors caused by quantized batch composition. Frozen research vectors live
in `research/phase2/recipe_vectors.json.gz`; no historical results are regenerated.

Read the quantitative decision report in `docs/research/catalog-expansion.md`
and machine-readable `audit.json`. Shared-development verification is recorded
separately after activation; an isolated successful import is not a deployment.
