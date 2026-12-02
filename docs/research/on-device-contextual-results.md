# Contextual recipe retrieval on a Galaxy S24 Ultra

## Question and comparison

Can two models that read the craving alongside each recipe put a useful or complete match in more people's first five results? The Android research app runs Qwen3-Reranker-0.6B and Qwen3-4B-Instruct-2507 locally. The same source-grounded grades apply to every ordering. The experiment uses 64 previously evaluated broad cravings and 884 eligible recipes. Fifteen requests retain Ordinary under the existing query guards. The other 49 start from their measured on-device embedding order.

The reranker scores eight recipes. The verifier reads the leading six, either directly from the embedding or after reranking. The batch scores all eight once per stage so these comparisons reuse the same physical predictions. The primary outcome is the number of cravings with at least one useful result in five. A complete match must satisfy all essential requirements together. Explicitly unknown cards remain visible in the counts. The evaluator reuses 500 existing grades and adds 115 previously unseen query–recipe grades. On 49 masked repeats the AI reviewers agreed exactly 42 times. The cohort and grades support paired development comparisons. They do not measure participant satisfaction. [Frozen protocol](../../backend/research/mobile_context/protocol.md) · [Source grading rubric](../../backend/research/source_choices/grading.txt)

## First-page quality and the limit of reordering six recipes

| Policy on 64 cravings | Useful first | Any useful in five | Any complete in five | Useful cards / 320 | Unknown cards / 320 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ordinary | 36 | 43 | 17 | 137 | 33 |
| Server Experimental | 35 | 44 | 17 | 138 | 32 |
| Phone embedding | 36 | 47 | 23 | 160 | 37 |
| Phone embedding + 0.6B reranker | 37 | 46 | 22 | 163 | 45 |

The reranker made two more first cards complete (15 to 17) and two fewer first cards mismatches (20 to 18). Yet it displaced the only observed useful card for a request for mildly spicy chili. The added *Chilli Oil* is a condiment. The removed *Chickpeas and Tomatoes* was itself only a disputed kind of compromise: its evidence describes spiced chickpeas and tomatoes. A separate loss involved steamed or pan-fried dumplings: boiled dumplings in *Imotaki* displaced steamed sweet potato dumplings.

The shortlist alone settles the primary adoption question under the frozen grades. For a six-card shortlist the verifier can omit just one card. A known useful hit is certain if two cards qualify, possible if one qualifies, and impossible if none qualifies. Counting all six-card shortlists and the unchanged guards gives the following **limits on possible results**. An unknown grade supplies no observed hit.

| Six-card input to verifier | Possible known useful success / 64 | Possible known complete success / 64 |
| --- | ---: | ---: |
| First six from embedding | 41–47 | 13–23 |
| First six after 0.6B reranking | 41–47 | 12–22 |

Even the best ordering of the combined shortlists cannot improve on the embedding's 47 known useful hits or retain its 23 complete hits. The preregistered target was six additional useful requests with no net loss of complete requests. Of the 49 unguarded requests, all 46 with a known useful recipe in the first eight retain at least one in the reranked first six. The preregistered eight-card follow-up requires a useful match available only in positions seven or eight. None qualifies. These bounds say nothing about unjudged recipes farther down the catalog or other interpretations of the unknown cards. [Calculation](../../backend/research/mobile_context/shortlist_bounds.py)

The handset checkpoint includes all eight 4B scores for four unguarded requests and two further scores for a fifth. Each of the four complete requests has a known useful top-five result in **all four** orderings. Two have complete hits in each ordering. Useful slots out of 20 were **14 embedding, 16 reranker-only, 14 verifier-only and 17 combined**. For the lasagna craving, all five combined results earned at least a partial grade, against four for embedding alone. The extra variety is a real local improvement. These four requests were first in execution order and cannot establish a full-cohort verifier score. [Per-request IDs, grades and scores](../../backend/research/mobile_context/handset-checkpoint.json)

## A search from the keyboard to five drawn cards

On a physical 12 GB Galaxy S24 Ultra, “crispy chicken with creamy sauce” took **83.46 seconds** from submitting the craving to drawing the five results. The reranker took 7.34 seconds and the verifier 75.18 seconds, including their respective model loads. The lead recipe, *Cheddar-Crusted Chicken*, uses mayonnaise to attach its crust. That instruction supplies no evidence of a separately served creamy sauce. The next recipe has crunchy chicken fingers and a tangy dipping sauce made with ketchup, vinegar, juice and honey mustard. The third, *Chicken Paprikash*, offers sour cream but simmers the chicken covered. Reading the full preparation still left the relationship between crust, chicken and sauce unresolved.

Both checkpoints ran as four-thread ARM CPU classifiers through llama.cpp b8860. They use the historical final-token labels and prompts. The verifier classifies the whole request against one recipe. Each stage releases its process after the search. The verifier process reached 5.02 GiB resident in this search. Eighteen complete samples across the app, embedding process and active classifier reached 5.72 GiB of Android-reported aggregate PSS including swap. These two measures have different scopes. The weights alone occupy 3.776 GB in decimal units across the three checkpoints. [Model pins and build instructions](../../backend/research/mobile_context/README.md)

Across 49 eight-recipe reranker batches, median CPU inference time was 8.48 seconds and p95 was 14.10 seconds, before UI work or model loading. The reranker averaged 3.93 CPU cores, peaked at 1.25 GiB native RSS and never truncated an input. Battery temperature ranged from 30.5 to 36.1 °C in this connected run, with maximum Android thermal status 1. The saved unplugged trial from the earlier embedding milestone covers only that encoder. The contextual trial's energy, unplugged latency distribution and sustained thermals cannot be recovered from it. This checkpoint also lacks a second handset, a completed full-depth 80/20 handset control, and the planned 32-pair-per-model CUDA parity checks.

## What the historical Qwen result measured

Replaying the archived 192 source-generated queries exposes a difference between finding the source recipe and satisfying an independently worded craving. MiniLM found the known source in five for 146/192. The on-device embedding found it for 169/192 and admitted it to its first eight for 174/192. The original candidate expansion admitted the source to its first 80 for 191/192. On the historical accelerator, the reranker alone placed it in five for **186/192**, then the verifier left it in five for **177/192**. The full system's gain over MiniLM therefore hides a loss at the final stage on this particular outcome. Source recovery rewards a specific recipe even when another would serve the craving equally well. [Historical stage replay](../../backend/research/mobile_context/headroom.py) · [Original known-item study](known-item-retrieval-results.md)

## Hardware acceleration

A separate build placed all 29 reranker layers on the phone's Adreno 750 through Vulkan. On the first two identical query–recipe pairs, CPU scores were 0.957682 and 0.563113, with times of 6.16 and 0.53 seconds. The Vulkan build produced the same score of 0.000322 on both and took 124.91 and 38.41 seconds. The bounded probe stopped at 180 seconds with two of eight rows complete. This build failed both the latency and score checks. All primary quality results use CPU. This two-card test establishes no general claim about other Qualcomm drivers, runtimes or devices.

## Critical review and decision

Sol's blinded second review covered all 12 cards swapped into or out of the first five on the four complete embedding/combined comparisons, plus four cards associated with the two reranker losses above. It agreed with the primary grade on 14/16 and agreed on useful versus other on 14/16. Sol called the chickpea dish's spiciness unknown and the boiled dumplings a mismatch. Substituting these 16 grades leaves the four-request useful-card counts at 14, 16, 14 and 17. This selected audit illustrates grade uncertainty. It cannot supply a population agreement estimate. [Blinded second opinions](../../backend/research/mobile_context/checkpoint-audit.json)

Astra challenged the conclusion using the original wider candidate pool, the increase in useful slots on four measured requests and the difference between a ceiling and an achieved score. Its decision was to decline contextual promotion. In the Android lab the embedding is the comparator. In the customer app the existing ranking modes are Ordinary MiniLM and server Experimental. The measured 83.46-second search misses even the three-second cold budget. Improving a few cards on an already answered query is insufficient to promote this eight/six pipeline.

**Recommendation: retain Ordinary and server Experimental; keep this Android pipeline in the research app.** This decision is specific to the tested shortlist, frozen source grades and physical implementation. The pending contextual battery record and incomplete 4B cohort prevent an energy estimate and a measured 64-query combined score. Neither is required to establish the shortlist limit. No second battery run is needed for this decision.

The prospective protocol and implementation are in commits `c55faf4` and `649b413`. The implementation passed the push and PR checks for backend, Flutter, study and Android release safety. Railway reported its existing API deployment sleeping on main `d49f30c`. The signed production build is v0.7.14. [Research PR](https://github.com/Valtern/Cravewise/pull/42) · [Implementation CI](https://github.com/Valtern/Cravewise/actions/runs/46770179981) · [Android release](https://github.com/Valtern/Cravewise-Releases/releases/tag/v0.7.14)
