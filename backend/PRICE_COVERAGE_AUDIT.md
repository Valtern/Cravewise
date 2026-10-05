# Official-price coverage and NDC feasibility audit

Development snapshot: 2026-10-05T12:20:54.215495+00:00. All database reads used a read-only transaction.

Before and after: **10 retail / 4 wholesale-only / 60 synthetic fallback / 0 unpriced**. No ingredient changed source. This is an audit of all 74 operational ingredient/unit pairs, not a count of unused catalog aliases.

The machine-readable snapshot is [price_coverage_audit_2026-10-05.json](price_coverage_audit_2026-10-05.json). Candidate products below are evidence for review, not approved production mappings. Their unit/price quality has not been promoted. No new alias or yield conversion was activated.

## Why the 60 pairs remain fallback

The snapshot contains 12,736 immutable source rows: 4,436 Taichung, 8,220 MOA trading, and 80 MOA rice. All stored Taichung rows have 61 distinct product columns; the MOA snapshot has 921 non-null distinct product names, including non-food and closure labels. MOA data covers 2–5 October 2026. Absence claims apply only to this audited slice and enabled feeds.

| Code | Reason | Pairs |
| --- | --- | ---: |
| R1 | Candidate product exists but exact source identity is absent from the reviewed production aliases. Candidate presence does not certify a safe new mapping or trustworthy price. | 12 |
| R2 | Related products exist, but required species, cut, preparation or edible net quantity is not established. No yield/density conversion is inferred. | 9 |
| R3 | An official reference exists, but its normalized unit differs from the operational recipe unit. | 1 |
| R4 | No product with the required cut/preparation was found in the audited enabled feeds. | 3 |
| R5 | No reviewed product counterpart was found in the audited agricultural feed inventory for this retail/packaged ingredient. This is scoped absence, not a claim about all official sources. | 34 |
| R6 | The enabled feeds do not supply a comparable potable-water commodity price; utility tariffs are tiered service charges and are not modeled as grocery quotes. | 1 |

| Ingredient | Required unit | Reason | Evidence / blocker |
| --- | --- | --- | --- |
| apple | g | R1 | No exact reviewed source alias for the observed candidate product. |
| basil | g | R1 | No exact reviewed source alias for the observed candidate product. |
| beef strips | g | R2 | Named beef cuts do not establish the recipe-required strip preparation. |
| black bean | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| black pepper | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| bread | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| butter | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| canned sardine | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| canned tomato | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| canned tuna | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| cheddar cheese | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| chicken breast | g | R2 | Whole chicken categories do not establish a breast-only product. |
| chicken thigh | g | R2 | Whole chicken categories do not establish a thigh-only product. |
| chickpea | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| chili | g | R1 | No exact reviewed source alias for the observed candidate product. |
| coconut milk | ml | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| cooking oil | ml | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| cream | ml | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| cumin | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| curry powder | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| egg | piece | R3 | Taichung egg reference is per 100g; recipes require piece. No source egg weight/count equivalence exists. |
| flour tortilla | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| ginger | g | R1 | No exact reviewed source alias for the observed candidate product. |
| green bean | g | R1 | No exact reviewed source alias for the observed candidate product. |
| ground beef | g | R4 | No reviewed source product establishes this exact cut/preparation. |
| ground pork | g | R4 | No reviewed source product establishes this exact cut/preparation. |
| lemon juice | ml | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| lentil | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| lettuce | g | R1 | No exact reviewed source alias for the observed candidate product. |
| milk | ml | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| mushroom | g | R1 | No exact reviewed source alias for the observed candidate product. |
| oats | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| oregano | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| paprika | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| parsley | g | R1 | No exact reviewed source alias for the observed candidate product. |
| pasta | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| pea | g | R2 | Published pea categories include pods/shoots; shelled-seed identity and yield are not established. |
| peanut | g | R2 | Raw/cooked categories do not establish shelled edible net quantity. |
| peanut butter | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| pork shoulder | g | R4 | No reviewed source product establishes this exact cut/preparation. |
| pork strips | g | R2 | Named pork cuts do not establish the recipe-required strip preparation. |
| pumpkin | g | R1 | No exact reviewed source alias for the observed candidate product. |
| red kidney bean | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| rice noodles | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| salt | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| seaweed | g | R2 | Sea-kelp product does not establish the recipe seaweed species or fresh/dried form. |
| sesame oil | ml | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| sesame seed | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| soy sauce | ml | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| spinach | g | R1 | Observed 菠菜-角葉/菠菜-圓葉 differ from the current exact alias 菠菜. |
| sugar | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| sweet corn | g | R2 | Whole-crop corn categories do not establish edible kernel net quantity. |
| sweet potato | g | R1 | No exact reviewed source alias for the observed candidate product. |
| tofu | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| tomato | g | R1 | Observed 番茄-牛番茄 differs from the current alias 番茄-牛蕃茄; no mapped tomato observation/reference was stored. |
| vegetable stock | ml | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| water | ml | R6 | No potable-water commodity quote in enabled feeds; tiered utility tariffs are not grocery quotes. |
| wheat noodles | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |
| white fish | g | R2 | Named fish species do not establish a compatible generic fillet product or edible yield. |
| yogurt | g | R5 | No identity-equivalent counterpart found in audited enabled-feed products. |

No pair was classified as insufficient trustworthy observations: the evidence for these 60 pairs establishes mapping, identity, unit or product-scope gaps instead. Existing shrimp consensus refusals retain an earlier fresh official reference and do not add shrimp to this fallback list.

## NDC decision

**Decision: stop NDC integration because no usable structured price resource was obtained.** The real Railway audit completed without a database connection or write; all three bounded requests returned HTTP 403. The current browser catalog shows zero food products, XML/ODS/XLSX controls are hidden and resolve to `javascript:void(0)`, and the historical-price link redirects to the homepage. The [publisher’s notes](https://price.ndc.gov.tw/p/zh_tw/price_list/077db183-3085-41c8-a371-cfe7791ad4c7) and [FAQ](https://price.ndc.gov.tw/p/zh_tw/consult) describe weekly electronic-invoice retail ranges with extremes removed, regional sampling, invoice dates and withheld store names. The related [15-item monthly-price dataset withdrawal notice](https://data.gov.tw/news/28985) is dated 5 November 2024. No actual package, currency, brand, geography, date or min/max record schema has been verified. Historical availability since January 2014 is a publisher claim, not a downloaded dataset verified here.

No NDC importer, reference policy or schedule has been installed. NDC is absent from daily `PRICE_URLS`; the audit command is manual research only. A future weekly adapter must use a due check and preserve exact original package identity and net quantity with Decimal; no guessed pack size, density, yield, fuzzy alias, LLM mapping or currency conversion. Published ranges must remain aggregates and must not enter market-observation consensus as invented independent samples. Dataset licensing/attribution still needs a verifiable resource-specific statement.

## Fetch safeguards and operational limits

The proposed fetch policy gives existing price sources a two-second minimum between HTTP requests on the same host, shared across MOA adapters. Each source has at most two attempts per page, one Taichung page or 20 MOA pages, and a hard HTTP-request budget of 2 or 40, including redirects. Redirect depth is capped at three; every request has a 15-second socket timeout and an 8,000,000-byte read bound. Retry backoff is at least two seconds. Valid `Retry-After` advice is honored up to 30 seconds; longer or invalid advice defers that source instead of retrying early. No concurrent fetch or infinite pagination is used. Reports include attempts, payload bytes actually read and accumulated wait. These byte counts exclude HTTP headers and incomplete reads.

Agricultural refresh remains daily. NDC has no daily adapter, download or write. No new migration is needed for this stopped integration; raw and derived JSON provenance in 0004/0005 remains intact. An eventual ml/piece observation would require reassessing 0004’s gram-only check with actual data; it is not silently bypassed. Source priority remains compatible fresh retail, then wholesale, then synthetic, with existing deterministic freshness/Decimal/consensus behavior. No source was ranked above Taichung based merely on date.


## Measured Railway results and restoration

Audit deployment `0dc6b0bb-aebc-4b34-84d3-e7688fa5dbfd` ran commit `ae541dfa90b8d0b70140a1d40123f883cccd4463` from 12:47:15 to 12:48:20 UTC (20:47 Taiwan), with `write=false` and `database_access=false`. The food catalog, historical-price page and necessities page each returned HTTP 403. NDC used **3 requests / 13,635 response-body bytes / 3.643 seconds of throttle wait**. These were error bodies, not price records. Products, rows, package/unit coverage, freshness and ambiguous-price counts are **unmeasured**, not zero. Safely mapped products and eligible NDC references are zero; no positive coverage estimate is defensible.

| Existing source | HTTP requests | Payload bytes read | Rows | Mapped observations | Daily references | Newest date |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Taichung | 1 | 5,306,569 | 4,436 | 34,781 | 298 retail | 2026-10-04 |
| MOA trade | 9 | 2,594,535 | 8,220 | 481 | 35 wholesale | 2026-10-05 |
| MOA rice | 1 | 42,425 | 80 | 156 | 4 retail + 4 wholesale | 2026-10-05 |

All agricultural sources completed after NDC failures; `failures={}` for those feeds. Their measured added throttle wait was zero because network request time already exceeded the two-second minimum. The audit did not write these in-memory references. Taichung's 28 isolated extremes and two refused groups remain handled by the unchanged `official-daily-consensus-v2` policy.

The existing scheduled service was restored to **main**, `python -u -m app.data.price_sync --write`, auto-deploy disabled, and unchanged **`30 14 * * *`** daily cron (22:30 Taiwan). Restoration deployment: `67dae930-dbc7-4c99-a171-93ec5988cb6f`, original main commit `f1fa109b99749d51af6c70b4b0cc32283b13ac73`. The new fetch safeguards remain proposed for PR approval/main deployment; the temporary audit did not activate them in the restored daily image. API, database variables and schedule were not changed.

A second read-only development check at 12:55:31 UTC confirmed all row counts and raw, observation and reference-state digests unchanged: 12,736 raw rows, 35,418 observations, 341 derived references (22 current, 319 archived), 74 ingredients and 100 recipes. All 341 reference means/provenance passed verification. Three recommendation scenarios produced unchanged totals and feasibility (100, 67 and 50 recipes), deterministic input ordering and zero HTTP calls. After official freshness expires, synthetic fallback remains available. NDC controlled write and repeat-write idempotence are **not applicable** because activation criteria failed; no NDC data was stored.

## Verification and next step

331 offline backend tests pass; Ruff passes across 69 files; 91 Android release safety checks pass. Flutter response/schema behavior is unchanged, so Flutter checks are not required for this change. Existing development recommendations were checked for deterministic input-order-independent Decimal totals across three scenarios with zero external HTTP calls. No production Neon connection, schema application, NDC database write, manual version bump or release occurred.

Next: review the evidenced MOA alias gaps as a separate milestone, preserving product form and consensus. For packaged retail goods, obtain the official replacement structured supermarket resource and its dataset license from NDC/Consumer Protection before implementing an adapter. Do not use the withdrawn resource or Open Prices as a substitute without the required evidence and explicit approval.

No significant functionality was removed in this development stage.
