# Independent Astra xhigh release review

**Approve only the revision-pinned whole-title lookup for opt-in Experimental, with one fix before release.** Keep Ordinary and its production ordering unchanged. Keep both clarification prototypes offline and import no recipe.

**Exact titles.** Ordinary returned the matching recipe in the top five for 0/114 source titles. Experimental put the pinned revision first for 114/114. None of the 342 modifier negatives triggered an override. Across 64 catalog-blind requests, each mode preserved its complete ordering before and after the change, with zero fallback. That supports exact lookup for someone who supplies the title. Demand and human satisfaction remain unmeasured.

**Release fix.** A missing or malformed `source_titles.json` raises from `_titles()` before Ordinary can return results. Make an unreadable or invalid manifest yield no title match, log the failure, and verify that the caller receives the same Ordinary page and order. The 1,369 backend tests, 206 Flutter tests and green PR #47 checks support the tested paths. The supplied evidence leaves live client latency and deployment sleep behavior unverified.

**Ranking quality.** The broader improvement claim fails on complete answers. Ordinary and Experimental each had a complete top-five hit on the same 17/64 requests. Counting credible partials moved useful top-five hits from 43 to 44, while useful first cards fell from 36 to 35. For the canned-tuna sandwich request, grilled tuna loin displaced a canned-tuna-and-mayo sandwich whose bread was only partly verified. For the family-stew request, lentils with rice and kale counted as useful despite the unspecified family recipe. Sol agreed on usefulness in 58/64 audited judgments. Six disagreements matter when the measured gain is one request.

**Clarification.** Reject exposure for both the strict verifier and the whole-dish comparator. Neither displayed a question across the 205 evaluated cases. Even in the 24 independently authored two-dish requests, 22 resolved neither option and two resolved only one. The 12 catalog-conditioned positive controls show the named switch can work when both dishes are supplied. Neither prototype met the gate of six independent switches and two newly complete chosen-branch results. Question precision and answered benefit remain unknown.

**Acquisition.** The 884 eligible records yielded no verified finished pineapple-topped pizza. External examples had the right culinary form, but neither the photograph credit nor the repository license established reuse rights for the recipe text. No import qualifies.

The no-tool constraint left the local Ponytail Full checklist unverified.

## Signoff after the fallback fix

**Approve `c67d7ca` for shipment once CI is green.** Approval covers only revision-pinned whole-title lookup in opt-in Experimental. The earlier evaluation returned the pinned revision first for all 114 exact titles. Ordinary keeps its production ordering, both clarification prototypes stay offline, and no recipe import is approved.

The fix closes the release blocker. All five focused tests passed. Across four missing or malformed manifest cases, the caller received the same ordered Ordinary page and catalog revision, and the failure produced a warning. The empty lookup is cached, so restoring the manifest takes effect after a process restart or cache clear. Full CI is still pending.
