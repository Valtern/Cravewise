# When an exact dish name helps and a question does not

On 1 December 2026 we added exact lookup of 114 publisher-supplied Chinese and Korean dish names to Experimental. All 114 identified the intended eligible recipe at rank one. Asking the user to choose between ingredients or dishes did not earn a place in the interface. MiniLM remains the Ordinary baseline.

## What changed in the app

A person could enter **백김치**, the original Korean name of the catalog’s Baekkimchi recipe, and receive the usual unranked results. The English-oriented query guard classified the text as vague. On the 884-recipe frozen catalog, Baekkimchi appeared at rank 689. The same failure affected **蚂蚁上树** (Ants Climbing a Tree), at rank 471. Each now appears first in Experimental when eligible.

The lookup uses the whole trimmed, NFC-normalized source name, publisher identifier and import content hash. It runs only for previously vague Experimental queries. Phase 1 computes eligibility first, and the matching eligible card moves ahead of the otherwise stable ranking before pagination. A changed recipe, a disqualifying pantry or exclusion, or an appended cooking preference cannot activate that match. A missing or malformed manifest falls back to the Ordinary page and emits a query-free warning. The existing Experimental switch rolls back the behavior. The packaged lookup is 14,575 bytes and needs no additional inference or network request. [Delivery PR #47](https://github.com/Valtern/Cravewise/pull/47)

## Outcomes on independent cravings

Terra authored 64 catalog-blind English requests before seeing recipes or scores. Sixteen each described a choice, a clear request, a guarded request or an uncertain preference. Both actual serving paths ranked all 884 eligible recipes per request. Eight fresh Terra processes graded the union of the returned first pages using opaque IDs, shuffled card order and the stored recipe text. Sol independently graded a deterministic sample of one card per request. All agents used Codex CLI at xhigh. These are synthetic requests with AI source judgments. The user study supplied no new ratings for this experiment.

| Known source-graded outcome | Ordinary MiniLM | Existing Experimental NLI |
| --- | ---: | ---: |
| First recommendation useful | 36/64 | 35/64 |
| Any useful recommendation in first five | 43/64 | 44/64 |
| Any complete recommendation in first five | 17/64 | 17/64 |
| Complete first recommendation | 14/64 | 14/64 |
| First recommendation graded mismatch | 22/64 | 22/64 |
| Useful cards among 320 positions | 137 | 138 |
| Complete cards among 320 positions | 38 | 38 |
| Unknown cards among 320 positions | 33 | 32 |
| Local service median / p95, seconds | 0.62 / 0.67 | 1.45 / 1.73 |

The two modes found a complete recipe on exactly the same 17 requests. Experimental gained one useful first card and lost two. Unknowns allow the useful-success upper bound to reach 49/64 and complete-success upper bound 27/64 for either mode. Across 357 distinct query–recipe pairs, 41 were complete, 114 useful partials, 163 mismatches and 39 unknowns. Cross-review agreed on the exact grade for 58/64 sampled cards and on usefulness for 58/64. This disagreement is material to a one-request difference. The pre/post title-change replay reproduced every full ordering in both modes on all 64 requests, with zero Experimental fallbacks. Local elapsed times include feasibility, ranking and constructing the full response on a CPU with the models loaded. They exclude SQL, transport and cold starts.

- For blueberries or sliced bananas in pancakes, Experimental moved **Kabalagala** ahead of **Oatmeal Muffin Squares**. The pancakes use mashed banana. The reviewer credited a useful partial.
- For a whole-wheat canned-tuna-and-mayonnaise sandwich, **Sweet and Sour Grilled Tuna** displaced **Tuna Salad on a Whole Grain Roll**. Grilling a tuna loin fails the requested preparation and serving form. The roll recipe supported the filling, while its wheat content was unverified.
- For lentil stew “like my grandma used to make,” the only added useful top-five hit was **lentils with brown rice and kale**, graded a compromise. The family recipe is unspecified. Calling this a satisfaction gain would depend on an assumption about the person.
- A dish assembled from cooked green lentils, parsley and lemon and served cold had no known useful top-five result in either mode. The judged cards cover only the displayed results. This observation alone cannot establish a catalog gap.

The separate lookup test derives identity directly from every eligible record’s original source field (51 HowToCook, 63 Hansik). The previous vague-query route had 0/114 targets in the first five. The new route had 114/114 first, with the full membership and remaining order checked. All 342 extended or negated source-name controls abstained. On the concurrent local verification run, native lookup service median/p95 was 1.33/1.48 s versus 1.06/1.16 s for Ordinary over the full response. This is a coverage and routing result conditional on someone entering an exact title. It measures neither demand nor general multilingual understanding.

A further full serving replay covered all 48 previously consumed Qwen requests and 25 historical source controls. All 73 Ordinary orders matched the old archive. Three Experimental first pages differed on mixed-language sentences where the archived NLI run had timed out and this run completed. Two requests timed out in this run. None of those sentences activated exact title lookup. Within the 48 old requests, known useful success was 36/48 for Ordinary and 37/48 for Experimental, with 24/48 known complete for each. Eleven unjudged Experimental card positions allow upper bounds of 40/48 useful and 29/48 complete. These older teacher labels are separate from the 64 new AI-graded requests. [Replay comparison and order hashes](../../backend/research/source_choices/replays.json)

## Why clarification stayed offline

Sol’s first prototype requires two eligible dishes, a shared dish identity, explicit ingredient incorporation and a serving step. It supports a small curry/stew grammar. The second prototype requires two distinct whole dish titles in an explicit choice. An answer can promote only the selected currently eligible card. A stale choice preserves the current order. Neither prototype can resolve the earlier yeast/cream pilot questions conversationally. Those examples motivated the work, but a general solution would require broader evidence about which preference the user is prepared to trade off.

We tested both against 64 new broad requests, another 32 separately authored requests enriched for two named dishes, 48 previously consumed synthetic requests, 25 source controls and 36 public pilot requests. Both produced zero questions across all 205 inputs. The pilot used the full eligible catalog here. Of 24 enriched two-dish requests, 22 had neither author-specified branch as an exact eligible title, and two had only one. In 12 additional controls constructed by pairing known titles, choosing either branch promoted the intended dish and removing it made the answer stale. Those 24 successful branch selections demonstrate that the mechanism works with catalog wording.

The prospective gate was six independent, source-justified switches and at least two newly complete hits for the chosen preference. Neither prototype met it. Zero unnecessary prompts were observed because the prototypes always abstained on the independent cases. Question precision, real answer rates and benefit after answering remain unmeasured. The narrow grammar and catalog vocabulary are limitations of these implementations. The broader value of clarification remains open. [Frozen protocol and cases](../../backend/research/source_choices/protocol.md)

## Catalog acquisition

We looked for a finished pizza with pineapple on the baked or served base. Across 884 eligible records, the scan found 13 recipes with canonical pineapple and 15 pizza/flatbread source candidates. Their intersection was empty, including the multilingual preparation terms. Three finished pizza titles were already present. None supported this topping. We found no source-backed way to satisfy an additional less-cheese preference. The bounded scan covers available source text and ingredient mappings.

A New Zealand Ministry of Education recipe and an Australian Sports Commission recipe described a whole pineapple pizza, but their published reuse terms did not qualify for this catalog. The Wikibooks Four in One Pizza puts pineapple on one section and mozzarella over the whole pizza. Terra independently inspected eight acquisition searches. A candidate credited only its image for reuse, and an MIT-licensed mirror attributed the recipe text to Epicurious. No recipe was imported. [NZ recipe](https://www.education.govt.nz/suppliers-and-providers/administration/healthy-school-lunches/healthy-school-lunches-recipes/hawaiian-pizza) · [NZ reuse terms](https://www.education.govt.nz/copyright) · [Australian recipe](https://www.ausport.gov.au/nutrition/recipes/ham_and_pineapple_pizza) · [Australian reuse terms](https://www.ausport.gov.au/legal_information/copyright) · [Wikibooks revision](https://en.wikibooks.org/wiki/Special:PermanentLink/4605271) · [Mirrored recipe and attribution](https://github.com/dpapathanasiou/recipes/blob/master/index/p/pan-fried-hawaiian-pizza-56390039.json)

## Release decision and reproduction

Astra challenged the sole useful-hit gain, the tuna regression, circular selection of known titles, and zero exposure of questions. Its review also found an unhandled failure when reading the lookup manifest. The second production commit implements and tests that fallback. After inspecting the corrected diff, Astra approved only the opt-in original-title lookup. The research branch retains the prototypes, grades and ordered results. The isolated production pull request merged as `d49f30c`. [Astra decision](../../backend/research/source_choices/decision.md) · [Focused change](https://github.com/Valtern/Cravewise/pull/47/files)

From `backend/`, use the normal local backend environment and the pinned MiniLM and NLI assets described in [the source-aware experiment](../../backend/research/source_aware/README.md). The frozen catalog SHA-256 is `a9463cb7fc2526bcaf06446c26f24e185a176ef85b7a719f54b47d1f6271a97b`. Timing depends on hardware and runtime load.

```text
python -m research.source_choices.build_titles /tmp/titles.json
python -m research.source_choices.replay --nli-model <local-nli-directory> --output /tmp/fresh.json.gz
python -m research.source_choices.replay --historical --nli-model <local-nli-directory> --output /tmp/historical.json.gz
python -m research.source_choices.replay_summary /tmp/fresh.json.gz /tmp/historical.json.gz
python -m research.source_choices.sheets <existing-empty-directory>
python -m research.source_choices.score
python -m research.source_choices.verify_cases
python -m doctest research/source_choices/choice.py
python -m pytest tests/test_source_titles.py
```

The shipped lookup can be compared as parsed JSON to the regenerated titles. For ratings, replay the frozen grades with `score` or use the preserved rubric to commission fresh blinded assessments. Live latency and acceptance are recorded separately from local timing.

## Live verification

GitHub main CI passed for `d49f30c5bc009fac4507b1ac112655ff14d7b98c`. Railway deployed that revision as `85a29941-de9e-4024-8938-cb6811168e93` with the API's sleep setting enabled. On the development endpoint, Ordinary returned grapesicles first for 백김치. Experimental returned Baekkimchi first in 3.07 seconds and Ants Climbing a Tree first for 蚂蚁上树 in 2.71 seconds. Both searches had 884 eligible recipes. A second-page request preserved the catalog revision. Excluding napa cabbage removed Baekkimchi, a garlic restriction invoked the existing guidance, and cook-now with an empty pantry returned zero recipes.

The first free-text Experimental call returned its documented Ordinary fallback while NLI loaded. A follow-up applied NLI with no fallback in 3.69 seconds. These sequential public requests verify behavior on one deployment and provide individual elapsed times. They do not estimate latency across users or cold starts. The Flutter debug client started and hot-reloaded locally. [Main CI](https://github.com/Valtern/Cravewise/actions/runs/46637762334) · [Automatic signed Android workflow](https://github.com/Valtern/Cravewise/actions/runs/46638198237)
