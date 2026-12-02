# Data-centric retrieval and catalog feasibility

## Phase 1 replay, 2 December 2026

The 927-record candidate adds 20 project-authored, AI-assisted recipes and 19 adaptations from HowToCook and Wikibooks to the 888-record development catalog. Every sourced addition has its original text, publisher, revision, rights and content digest in the [source archive](../../backend/research/everyday_sources/source-evidence.json.gz). Culinary abstracts and facets have no authority over the Phase 1 filter.

The same pantry and price clock were used for all stages. The clock was 19 October 2026 at 02:03 UTC. Prices, observations and evidence for all 435 original price rows were compared against the baseline. All 888 original recipes and 7,870 historic ingredient rows passed the comparison. The corrected candidate includes ten additional water lines called for in the new recipes' methods. [Stage-by-stage replay](../../backend/research/culinary_cards/feasibility-expanded.json) · [Corrected catalog replay](../../backend/research/culinary_cards/feasibility-safety-927.json)

| Eligible meal scenario | Original | Historic repairs | With all 39 additions and safety corrections |
|---|---:|---:|---:|
| All meals | 442 | 442 | 470 |
| NT$300, empty pantry | 14 | 21 | 31 |
| NT$1,000, empty pantry | 21 | 32 | 43 |
| NT$300, 14 specified staples | 20 | 27 | 37 |
| Vegetarian | 17 | 20 | 20 |
| Vegan | 8 | 8 | 8 |
| Excluding pork | 194 | 194 | 216 |

Sixty-nine authored quantities were recovered. A household-estimate refresh and 265 further evidence-bound economic estimates were replayed separately. A review of 475 uncertain recipes supported five vegetarian declarations and one correction to constituent uncertainty. Other uncertain compositions retain their holds. In the additions, eleven recipes with unspecified cooking oil now retain peanut and soy uncertainty. The selected kugel preparation specifies vegetable oil while its source archive preserves the schmaltz alternative. [Restriction ledger](../../backend/research/culinary_cards/evidence_repairs_restrictions.json) · [Safety correction manifest](../../backend/app/data/phase1_catalog_safety.json)

For NT$300, 31 meals passed. Of the remaining meals, 32 already exceeded the budget on known costs alone. Among the other 407, 70 lacked quantities, 31 lacked usable prices and 306 needed both types of evidence. Even granting the most favorable missing amounts, repairing quantities alone can expose at most 101 meals at that budget. These counts use every missing required line in a meal. The serving filter reports its first rejection reason. [Line-level budget analysis](../../backend/research/culinary_cards/budget-frontier-927.json)

The corrected Ordinary index has 927 recipe vectors. The source-aware index has 3,217 windows. All 888 historical Ordinary vectors and all 3,155 historical source windows and vectors compare exactly. A read-only PostgreSQL transaction using the development API role supplied catalog rows for the activation preview. The operator applied its changes to a disposable SQLite copy and verified all 927 outputs. The actual development activation is a separate operation.

## Retrieval comparison

The four arms use the same frozen requests and eligible recipe IDs. They compare the existing MiniLM representation, compiled abstracts with the same MiniLM model, the gated multilingual hybrid, and local Qwen reranking and verification over full recipe evidence. BM25 uses the title, aliases, ingredients and abstract. Structured culinary values carry explicit, inferred or unknown evidence tiers. The runtime checks source freshness, keeps the whole eligible set and falls back to Ordinary when a required artifact is missing or inconsistent. [Frozen protocol](../../backend/research/culinary_cards/evaluation-protocol.md) · [Runner](../../backend/research/culinary_cards/run_ablation.py)

The 124 available development requests include 64 previously consumed catalog-blind requests, 20 multilingual requests, 20 constrained requests and 20 source-informed dish probes. They have no human craving-satisfaction labels. The human decision requires separately authorized genuine cravings and independently reviewed source judgments. The evaluator accepts a separate cohort, blinded top-five pools and adjudicated answerability reviews. Synthetic diagnostics and historical AI labels are reported separately. [Default cohort](../../backend/research/culinary_cards/cohort-908.json) · [Rater instructions](../../backend/research/culinary_cards/rater-instructions.md)

## Completed four-arm run on the 927-recipe catalog

The RTX 4080 Laptop GPU compiled all 927 cards from full recipe inputs. Primary generation and corrections took 8,973 GPU batch-seconds (2 h 30 min) and used up to 10.87 GiB of allocated CUDA memory. The 64 device samples cover a 21-minute portion of generation, with a median 79 W and 89.5% GPU utilization. Total energy was not measured. The local model used no paid inference service. [Compilation manifest](../../backend/research/culinary_cards/manifest.json) · [Device samples](../../backend/research/culinary_cards/results-927/gpu-samples.csv)

All 927 abstracts fit the control MiniLM encoder; 299 original recipe texts exceeded its 256-token limit. Mean pairwise cosine for MiniLM fell from 0.390 on the originals to 0.321 on abstracts, and the most frequent nearest neighbour occurred seven times instead of eight. The structured layer retained 308 component-role records; 619 were unknown. The repaired Saba somen abstract still described the noodles as cold after the source returns them to boiling broth. Its serving-temperature field was unknown. The preserved correction audit records this defect. [Card audit](../../backend/research/culinary_cards/results-927/blind-card-audit.md) · [Correction history](../../backend/research/culinary_cards/correction-audit.json) · [Vector and timing report](../../backend/research/culinary_cards/results-927/diagnostics.json)

All four arms preserved the eligible IDs for all 124 requests, including two empty sets. The trained multilingual model and router ranked all 20 CJK or mixed-language requests. The previous guard classified 16 of those as vague. The hybrid applied on 106 requests; the GPU comparator applied on 89. All other requests retained their actual fallback action in the recorded orders. None of the 124 produced a no-match disclosure. These counts measure routing, candidate coverage and ranking behavior. A human satisfaction comparison still needs independently reviewed cravings. [Orders and actions](../../backend/research/culinary_cards/results-927/four-arm-run.json.gz)

| Development measure | Ordinary MiniLM | Abstract-only MiniLM | Hybrid | GPU comparator |
| --- | ---: | ---: | ---: | ---: |
| Named target first, 20 source-informed probes | 20 | 19 | 20 | 20 |
| Named target in the first five, same probes | 20 | 20 | 20 | 20 |
| Complete match in the first five, possible range on 64 historical AI-graded cravings | 17–35 | 16–47 | 14–50 | 14–49 |
| Useful first result, possible range on the same cravings | 32–43 | 24–47 | 21–50 | 18–48 |

The ranges retain every unjudged or unresolved result as unknown. Historical AI grades leave 173 of the hybrid's 320 positions unresolved or ungraded. All 124 human answerability labels are unknown. The review packet has 1,291 distinct craving/recipe pairs. A four-way assignment with 15.03% duplicate coverage requires 371–372 judgments per reviewer on this development set. [Four-arm summary](../../backend/research/culinary_cards/results-927/four-arm-summary.json) · [Proxy counts](../../backend/research/culinary_cards/results-927/proxy-arm2.json) · [Offline review instructions](../../backend/research/culinary_review_tool/README.md)

The original hybrid's warm CPU ranking p95 was 34.6 ms. Its local full API p95 was 1,157 ms with 698 MB peak process memory, including SQLite fixture setup. Local Ordinary API p95 was 2,295 ms. Each API measurement used 31 sequential warm observations. The original E5 index truncated 94 passages at 192 tokens. A second, separately pinned build consumed every passage (longest 243 tokens) while keeping query token limits in place. This changed the first result on six of 124 requests and the top-five membership on 29. All 20 source-informed targets remained first. The second timing run overlapped other workstation jobs. Neither local run measures the hybrid on Railway. [Ordinary API](../../backend/research/culinary_cards/results-927/api-ordinary.json) · [Hybrid API](../../backend/research/culinary_cards/results-927/api-hybrid.json) · [Full-passage run](../../backend/research/culinary_cards/results-927/full-passage-diagnostics.json)

The approved catalog and routing changes merged in PR #42. Main CI and the signed Android job passed at `0bff24d`. The public Android manifest identifies version 0.7.15, build 34, and the same source revision. Hybrid serving remains disabled. [Merged PR](https://github.com/Valtern/Cravewise/pull/42) · [Main CI](https://github.com/Valtern/Cravewise/actions/runs/46858093471) · [Signed Android release](https://github.com/Valtern/Cravewise/actions/runs/46858963521)

## Live activation and price evidence

The guarded development transaction activated 927 recipes. A subsequent read-only preview reported zero additional changes. Public requests on 2 December returned 470 meals, 33 at NT$300, 47 at NT$1,000, 20 vegetarian, eight vegan and 216 with the pork restriction. The corresponding frozen October budget counts were 31 and 43. The first public request took 6.89 seconds and the seven following requests took 2.21–3.53 seconds over the network. Railway later reported the service sleeping with no active issue. The public 55,740,255-byte Android APK matched the release manifest SHA-256 and passed Android v2 signing verification. [Transaction](../../backend/research/culinary_cards/results-927/live-activation-927.json) · [Repeat preview](../../backend/research/culinary_cards/results-927/live-927-repeat-preview.json) · [Public API results](../../backend/research/culinary_cards/results-927/live-927-verified.json) · [Signing verification](../../backend/research/culinary_cards/results-927/verified-v0.7.15-signature.txt)

## Further source review and feasibility replay

Of the 166 proposed additions, eight were held after review of the source ingredients and cooking steps. The final 158 include 54 HowToCook, 95 Wikibooks and nine Based Cooking recipes. The frozen research catalog contains 1,085 recipes, 197 above the original 888. Its 927 earlier recipes, 8,104 ingredient lines and 435 prices and their evidence matched the previous catalog. Of 1,547 new ingredient lines, 603 have numeric quantities and 944 retain a null quantity. All original publisher text is retained. The reviewed feta and olive oil displays match their required status, and the veal display retains the compatible gram and ounce amounts. Removing each from a full pantry blocked cook-now in its recipe. Ground veal is also blocked for beef restrictions and direct beef exclusions. [Frozen replay and checks](../../backend/research/everyday_sources/final-1085-feasibility.json) · [Original source archive](../../backend/research/everyday_sources/second-source-evidence.json.gz)

| Frozen meal request | Deployed 927 catalog | Candidate 1,085 catalog |
| --- | ---: | ---: |
| All meals | 470 | 594 |
| NT$300, empty pantry | 31 | 31 |
| NT$1,000, empty pantry | 43 | 43 |
| NT$300 with 14 staples | 37 | 38 |
| Vegetarian | 20 | 20 |
| Vegan | 8 | 8 |
| Excluding pork | 216 | 260 |

With an empty pantry and NT$300, the separately requested incomplete-price list returned 528 meals. Of these, 491 had a known subtotal at or below the budget and 37 had no estimate. None appeared among the 31 confirmed meals. Each browse page and the confirmed response agreed on the price-evidence revision. A separate all-recipes run returned 107 confirmed and 920 incomplete, with zero overlap. The full meal cost of an incomplete row remains unknown. These results use the same October price clock for every page. [Budget comparison](../../backend/research/everyday_sources/budget-1085.json)

The staged Ordinary and Source-Aware indexes each cover 1,085 recipes. All 927 previous Ordinary vectors, 927 previous source records and 3,217 previous source-window vectors compared exactly. The final source index contains 3,819 windows. An intermediate 1,093-recipe run completed all four retrieval arms. Its local warm hybrid ranking p95 was 94.6 ms, and its local warm API p95 of 2.57 seconds exceeded the 1.5-second target. A later 1,086-recipe run compiled every card, but its CPU comparison correctly rejected changed serving code. The final catalog uses a fresh baseline. [Index integrity](../../backend/research/everyday_sources/index-proof-1085.json) · [Superseded catalog measurements](../../backend/research/culinary_cards/superseded-catalog-evaluations.json)

The Android API 36 emulator displayed the tested budget page against a loopback API serving three records from the real catalog. The fixture delayed the browse response by five seconds so the loading state could be observed. Apple cinnamon oatmeal appeared among confirmed meals. Chinese millet porridge showed “Price unavailable” and microwaved scrambled egg showed “NT$16 known subtotal”. The mobile suite passed all 218 widget tests, including the two directions of price change between the lists. [Candidate Android screens](incomplete-costs-android.png)

Astra cleared the budget refresh and Android display for the live 927-recipe catalog. Its independent review checked all 158 candidate source records and 1,547 new ingredient lines, including a cook-now omission for every required line. It kept the 1,085-recipe source release on hold for four recipes. The carrot in sweet corn with pine nuts and the bean paste in rice-crumb pork retained optional wording in required ingredient displays. The chilled chicken salad yogurt and two ingredients in veal meatballs retained conflicting equivalents. The v3 operator refuses writes and its indexes have not been installed for serving. The hybrid remains disabled pending independent human and Railway evidence.
