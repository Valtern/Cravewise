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
