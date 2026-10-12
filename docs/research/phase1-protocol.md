# Phase 1 constraint evaluation protocol

Version: phase1-evaluation-v1. Specified on 12 October 2026 before final measurements. Starting implementation: 25d761c. Proposal SHA-256: a4a465325920b0007ea3b1811c178103aba77d39464d83d94f37d0cc727cdb16. Proposal RQ1 concerns hard-constraint reliability; RQ2 concerns finding at least one feasible recommendation under pantry and spending variation. RQ3 semantic relevance and RQ4 grounded generation are outside this experiment.

## Frozen inputs

The development export contains food catalog and price/quantity evidence only, no customer/account/session records. Its uncompressed canonical JSON SHA-256 is `022232be8421b3ad19ae1d2d3ba91316bad0bab02b6c4ab2450d0d4c0025155e`. It contains 307 active recipes, 307 canonical ingredients and an aggregate count of 100 inactive fixtures. The compressed snapshot has a fixed gzip timestamp. Evaluation freezes time at capture, so future price expiry does not silently change this experiment. A new snapshot requires a new recorded hash and explicit comparison.

## Questions and hypotheses

- RQ1: Do returned recipes satisfy the stored identity, declared restriction, scope and budget contracts, and does the returned feasible set match an independent derivation? Missing valid results matter as well as false positives.
- RQ2: How often does a controlled scenario yield a recommendation, and which quantity/price limitations explain empty results? This is scenario feasibility, not a population estimate of customer success.
- Product diagnostic: How much does strict cook-now availability reduce coverage compared with zero estimated spending and ordinary pantry ranking?

The proposal describes zero budget as pantry-first/no additional purchase. Operational NT$0 instead permits missing required ingredients with a valid zero-cost reference (notably water). The new strict cook-now flag explicitly requires all required identities, including water and seasonings. These meanings are reported separately rather than rewriting the proposal. Presence proves selection, not stock quantity or real-world readiness.

## Design fixed before measurement

Four pantry levels: empty; the proposal example (rice, egg, onion, soy sauce); twelve explicit common staples; and the 32 most frequent required canonical ingredients in this frozen catalog (frequency ties resolved alphabetically). Six budgets: null/No limit, 0, 50, 100, 300 and 1,000 TWD. Three restriction profiles: none; vegetarian; and combined seafood/dairy avoidance plus explicit garlic exclusion. Their complete 4 × 6 × 3 cross produces 72 core scenarios. The same 4 × 6 inputs without restrictions, with strict cook-now, add 24 cases. Eight targeted cases cover an exact complete real-recipe pantry, its missing required water, fresh/canned identity mismatch, an unsupported pantry name, restrictive category browsing and category scope. Scenario IDs and exact inputs are pinned. This is a manageable controlled factorial design plus purposive diagnostics, not random sampling or an independent user study.

## Independent reference calculation

`backend/research/phase1/oracle.py` reads plain snapshot dictionaries. It must not import production recommendation, pricing, quality, quantity or matching helpers. Eligibility uses reviewed source/hash/category bindings, active status, declared tags, explicit ingredient identities (including optional exclusions), and fail-closed uncertain restrictions. Required pantry coverage uses exact normalized identities only; optional ingredients do not create a purchase/presence requirement. Advisory relationships never enter this calculation.

For each missing line, independently validate compatible reference units, positive reference quantities, nonnegative prices, current derivation status and freshness. Evidence priority is direct official > reviewed standard unit > edible yield > modeled > category estimate > synthetic fallback; within class prefer retail, then wholesale, newest date and stable fingerprint/ID. Observed/derived freshness is 30 days; validated modeled references are valid for 90 days. Validate model/source bindings and hashes against raw snapshot metadata. Validate reviewed quantity estimates using their raw binding, checksum and rational factor products. Unknown quantities or missing compatible prices block numeric budgets; No limit retains an explicitly incomplete total. A valid zero-valued water reference can prove zero cost without inventing its amount.

Use exact fractions of stored decimal strings. Each missing line costs `ceil(required_quantity × reference_price / reference_quantity)` TWD; sum those integer lines. No package acquisition cost is substituted. Compare the derived feasible IDs, costs, coverage and ordering with production outputs. Rank by coverage fraction, covered count, numeric-mode cost, missing count, normalized name and ID. Check complete pagination and repeatability under reversed candidate order with external HTTP forbidden. Manually specified small arithmetic/identity/restriction diagnostic vectors independently test the oracle and production; they are test vectors, not additional real recipes or market observations.

## Metrics and comparisons

Report exact set agreement, false positives/negatives, all-constraint satisfaction, numeric-budget violation and incomplete-cost return rates, restriction/exclusion/cook-now violation rates, pantry coverage, scenarios with ≥1 feasible recommendation, unique recipe coverage and determinism. Denominators count returned recommendations or eligible scenarios as appropriate; a zero denominator is null, not perfect compliance. Present feasibility by budget and pantry level and quantify missing quantity/unpriced blockers separately. Correctness is relative to stored restrictions and evidence, not verified allergen absence or checkout affordability.

Two purposeful ablations remove budget enforcement or restriction/exclusion enforcement from the same core scenarios. Score them against the original full constraints to demonstrate the gates' effects; they are deliberately incomplete systems, not competing optimized algorithms. Independent evidence sensitivity permits only direct references, then direct/derived, then all modeled evidence, then legacy fallback; separately remove household quantity estimates. Report the resulting coverage loss as sensitivity, not measured market error. Compare explicit all-category scope with default Meals without labeling components as recommended meals.

## Integrity and limitations

Capture any initial mismatches before fixing implementation defects. Freeze scenario definitions before seeing final scores. Keep original failures and explain corrections. Deliberately mutate a production gate/arithmetic condition to verify that independent evaluation detects defects; restore it before final tests. Publish machine-readable expectations/results and deterministic hashes, a human interpretation and reproducible commands. Unit-test totals are engineering verification, not academic sample size. No training, statistical confidence interval, nutritional/medical suitability, market-accuracy claim or physical-device performance claim follows from these controlled cases. Catalog curation/tag errors, small regional coverage, estimate uncertainty, presence-only pantry and shared authorship of protocol/oracle remain threats to validity.
