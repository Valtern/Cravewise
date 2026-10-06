# CraveWise 0.4 catalog verification and rollout

The local development catalog now has 93 pantry choices and 102 recipes: 100 unchanged synthetic fixtures and two reviewed Wikibooks desserts. The shared development app remains at 74 choices and 100 synthetic recipes pending compatible main deployment. No shared catalog write or migration was performed. See [measured results](catalog-0.4-audit.json) and [source review](catalog-source-review.md).

## Measured coverage

Counts are ingredient/unit pairs. The 6 October local replay used the 12,736 actual official rows retained in development from a complete 5 October collection. It is not a fresh source fetch or proof of shared activation. Fresh local requests to all three enabled feeds timed out within existing retry bounds; no partial response was activated.

| Evidence | PR21 shared baseline 74 | Same original 74 after local replay | Expanded local pantry 93 | Required local recipe pairs 76 |
| --- | ---: | ---: | ---: | ---: |
| Direct retail | 10 | 10 | 16 | 10 |
| Direct wholesale only | 4 | 15 | 26 | 15 |
| Standard unit estimate | 0 | 1 | 1 | 1 |
| Edible yield estimate | 0 | 0 | 0 | 0 |
| Synthetic fallback | 60 | 48 | 50 | 50 |
| Unpriced | 0 | 0 | 0 | 0 |

Existing gains are apple, chili, ginger, green bean, lettuce, button mushroom, parsley, pumpkin, spinach, sweet potato and tomato (direct wholesale), plus egg/piece (standard estimate). All 17 new feed ingredients have compatible official evidence in this replay: six retail and eleven wholesale. Dark chocolate and silken tofu use clearly synthetic placeholders. Water retains the existing zero-price household-utility fallback.

Both reviewed recipes pass through the normal database-backed pantry and recommendation APIs. Chocolate Mousse costs 173.82 TWD with no pantry coverage: one standard egg estimate and four synthetic references. Tofu Chocolate Mousse costs 239.80 TWD from two synthetic references. These batch estimates are demonstration values, not supermarket checkout quotes. Active minutes are 30 and 15 respectively; instructions and descriptions retain mandatory 4–6 and 6–8 hour chilling. The source's unheated-egg warning is retained.

Fifteen actual Wikibooks revisions were reviewed; two qualified and thirteen remain quarantined in the versioned candidate ledger. Missing quantities, ambiguous spoon/cup standards, missing servings/timing, alternative ingredient ambiguity and preparation-dependent units prevented promotion. CC BY-SA 4.0 metadata, exact revisions, history, changes and the German origin credit for Chocolate Mousse are retained in the manifest, API and distributed instructions. No images were copied. Dairy/soy uncertainty in packaged chocolate is enforced without inventing contains-tags or diet claims.

## Explicit catalog operation

Catalog promotion is offline and separate from daily price synchronization. Neither API startup nor source discovery adds canonical identities. The unchanged fixtures still seed exactly 100 synthetic recipes for CI. The pinned promotion validates all records before writes, rejects revision/curation drift, and is idempotent. Its default is a dry-run:

```powershell
# Run from backend against an existing local development DB, or supply the
# independently verified development host for PostgreSQL.
python -m app.data.promote_reviewed_catalog --expected-host <development-host>
```

After this PR is approved and merged, verify that the shared API has deployed the new restriction-uncertainty guard and attribution response. Only then perform the explicit initial promotion:

```powershell
python -m app.data.promote_reviewed_catalog --write --expected-host <development-host>
python -m app.data.price_sync --write --expected-host <development-host>
```

Check `/api/v1/ingredients` for 93 choices, recommendations for two real recipes, dairy/soy/vegan exclusions, and current evidence coverage. Repeat promotion to confirm zero additions. Daily pricing thereafter needs no catalog imports. The 19 initial fallback references are explicitly synthetic: 30 TWD/100g for the feed additions, 50 for dark chocolate and 20 for silken tofu. They are development placeholders, not researched market prices.

The shared dry-run confirmed 19 ingredient and two recipe additions. Before/after read-only checks verified identical schema 0005, catalog counts and raw/observation/reference digests. No migration is needed: conversion evidence fits existing daily-reference JSON and target quantities/units; source observations remain unchanged.

## Deployment and release

Railway was inspected without changing configuration or deploying experimental code. The price job remains on `main`, `python -u -m app.data.price_sync --write`, cron `30 14 * * *` (22:30 Taiwan), and Never restart. Auto-deploy was enabled as observed and left unchanged. The 5 October scheduled run reported an MOA timeout while retaining valid earlier prices; this is an isolated source failure, not evidence that the whole job succeeded.

Validation passed: 407 backend tests, Ruff, Flutter analysis, 136 Flutter tests and 91 Android release safety checks. API requests were deterministic and made zero external HTTP calls. Promotion and all three retained-source replays added no duplicates. Flutter checks cover 93 pantry choices across seven pages, search and retained selection, source credit and a narrow screen.

Public latest.json was rechecked at 0.2.8/code10/source PR21. The source floor is 0.4.0+11; automatic release-owned version selection remains unchanged and will build the exact approved merged main source. No post-merge bump commit is needed. This PR must remain unmerged pending user approval. Shared catalog activation is a subsequent controlled deployment operation, not a startup side effect.
