# On-device Qwen3 retrieval on a Galaxy S24 Ultra

1 December 2026. A separate Android app runs Qwen3-Embedding-0.6B Q8_0 offline, ranks every recipe in the frozen Phase 1 set, and draws the first five titles. Across 64 broad cravings it produced a known complete recipe on 23 requests, compared with 17 for each existing mode. Useful first results remained level with Ordinary. This is the first-page quality of the tested policy with blinded AI ratings. Human satisfaction was not measured.

## What moving inference to the phone buys

The previous GPU result combined retrieval, reranking and verification. Its 92.19% known-origin recall cannot be assigned to any single mobile model. We selected one direct alternative with an official quantized checkpoint. The laptop encoded 884 publisher-attributed recipe texts once. The phone encoded each English or mixed-language craving, normalized the vector, scored all 884 source vectors and sorted the result. The exact query instruction, 512-token query limit and pinned inputs are in the [reproduction guide](../../backend/research/mobile_search/README.md). No query ran on a cloud AI service. The local Vulkan indexing process was closed afterwards.

The 0.6B checkpoint is 639.15 MB with 1,024-dimensional vectors. Qwen's 4B Q8 embedding checkpoint alone is about 4.28 GB, and a cross-encoder or generative verifier must also read the candidate text during each search. A smaller Q4 build could change quality as well as speed. E5-small and conventional rerankers already had mixed project results. We ran a single quantized encoder experiment. llama.cpp provided an existing GGUF loader, tokenizer and arm64 CPU kernels. The benchmark used four CPU threads and zero GPU layers. Vulkan, LiteRT and ONNX Runtime have acceleration paths, but individual devices, model format and supported operators govern what can actually run. Hexagon offload would require a supported backend and on-device verification. We made no performance claim for GPU or NPU execution. [Qwen embedding technical report](https://arxiv.org/abs/2506.05176) · [Official Q8 checkpoint](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF) · [llama.cpp Android](https://github.com/ggml-org/llama.cpp/blob/b8860/docs/android.md) · [ONNX Runtime mobile](https://onnxruntime.ai/docs/tutorials/mobile/) · [LiteRT Android](https://ai.google.dev/edge/litert/android)

## Quality on the actual handset orders

The primary comparison covers the same 64 catalog-blind requests and 320 displayed positions per mode. We applied the existing Ordinary guidance path to the 15 guarded queries. The remaining 49 use the physical handset's order. The standalone research app ranks the public fixture directly and has no production restrictions engine. A shipping implementation would need the authenticated, current Phase 1 eligible IDs and an exact revision match before slicing results.

| Blinded source-graded outcome | Ordinary | Server Experimental | On-device proposal |
| --- | ---: | ---: | ---: |
| Useful first recipe | 36/64 | 35/64 | 36/64 |
| Any useful recipe in top five | 43/64 | 44/64 | 47/64 |
| Any complete recipe in top five | 17/64 | 17/64 | 23/64 |
| Useful cards | 137/320 | 138/320 | 160/320 |
| Complete cards | 38/320 | 38/320 | 49/320 |
| Unknown cards | 33/320 | 32/320 | 37/320 |

The candidate gained four useful-hit requests and lost zero against Ordinary (paired exact two-sided p = 0.125). Against existing Experimental it gained three and lost zero (p = 0.25). It gained seven complete-hit requests and lost one against either baseline (p = 0.0703). The agreed gate required six net extra useful-hit requests against **each** baseline, a statistically supported paired difference and 16 extra useful cards. Only the card-count target cleared among those three requirements. The full records preserve first-card regressions and explicit unknowns. [Decision protocol](../../backend/research/mobile_search/protocol.md) · [All request-level scores](../../backend/research/mobile_search/quality.json)

The reviewers reused 357 existing labels, added 143 newly graded pairs across the two numerical backends, and kept earlier grades on repeats. Exact agreement on masked repeats was 45/53. Sol independently graded 14 first decisive cards responsible for at least one Ordinary comparison change: eight exact agreements and ten agreements on usefulness. On the request for cold green-lentil salad with parsley and lemon, the primary grader credited a hot lentil soup as a partial. Sol called the missing dish and serving state a mismatch. For buttery, mostly smooth mashed potatoes, the new top five included Champ; the two reviewers disagreed about whether the source established smoothness. The model also lost the complete top-five hit on a request for a healthy but indulgent dessert. These examples limit the strength of the apparent quality gain. [Decisive-card audit](../../backend/research/mobile_search/decisive-audit.json)

In the separate 192-query known-origin benchmark, the phone recovered the source in the top five **169/192** times (88.02%), versus **146/192** for MiniLM and **177/192** for the earlier full GPU pipeline. Rank-one counts were 128, 96 and 145, respectively. These requests were generated from their source recipes. In the older 48-request teacher cohort, 67 of 240 new top-five positions lacked Qwen labels. Known–possible request counts are 34–46 useful and 24–41 complete. Sparse teacher labels do not establish a win or a loss on that cohort.

The Windows Vulkan and Android CPU runs used the same model and catalog vectors. Among all 304 queries, their complete top-five order differed on 70; membership differed on 31 and the first recipe differed on seven. The grade collection included the additional cards actually returned by Android. Repeating the first 20 requests on new Android engine processes reproduced their original Android top-five orders exactly. Numerical parity across accelerators needs explicit testing before sharing quality claims or caching results.

## Responsiveness and resources

Physical device: Samsung SM-S928B Galaxy S24 Ultra, Snapdragon SM8650, arm64, Android 17/API 37, 11,350,576 KiB of OS-visible RAM. Local queries used a separate offline APK with no Internet permission. Wall time starts when the app submits a craving and ends when the result view draws the five recipe names. Network, live price/pantry resolution and production Flutter card rendering are outside that interval.

| Measurement on Samsung | Observed |
| --- | ---: |
| All warm searches, 303, median / p95 | 204 / 251 ms |
| Warm searches within the broad cohort, 63, median / p95 | 163 / 205 ms |
| First search on 20 fresh native engines, median / p95 | 661 / 671 ms |
| Native engine peak RSS across 304 searches | 1,262,476 KiB (1.20 GiB) |
| Sampled combined UI and engine peak PSS | 1,382,616 KiB (1.32 GiB) |
| Engine CPU during inference, summed CPU time / elapsed | 3.87 CPU cores |
| Whole-device GPU busy readings during inference | 0% in 21 samples |
| Battery temperature over the 304-query run | 28.8 to 31.1 °C |
| Highest Android thermal severity during that run | 0 (none) |

The process-cold series had a warm OS file cache. The thermal run used different queries in its first and last 30, so their p95s (203 and 290 ms) cannot isolate throttling. The GPU counter was sampled at intervals and cannot rule out short display activity. The engine was explicitly CPU-only. A separate 2 GB Android API 36 x86-64 emulator with ARM translation installed the APK and drew five ranked titles for one query. Its timing and memory are excluded from handset results. One flagship and an emulator cannot establish midrange physical compatibility.

### Unplugged battery trial

The Samsung stayed unplugged for all 42 readings. At fixed screen settings it spent four minutes idle, followed by four minutes returning five results for each of 20 searches. The first search included a fresh engine launch. The charge counter moved in 4.937 mAh steps.

| Whole-phone measurement | Screen-on idle | Five searches per minute |
| --- | ---: | ---: |
| Charge consumed in four minutes | 4.937 mAh (one counter step) | 19.748 mAh (four steps) |
| Mean power estimated from charge and voltage | 0.29 W | 1.15 W |
| Displayed battery level | 57% → 57% | 57% → 56% |
| Battery temperature | 31.9 → 30.2 °C | 30.2 → 29.7 °C |

The phone used about 14.8 mAh more over the search block. The active block always came second, the battery was already cooling, and Android recorded no thermal warning in either block. One short pair with a coarse counter cannot establish daily battery life or meet the preregistered three-block energy test. [Recorded measurements](../../backend/research/mobile_search/resources.json)

## Original Arknights as a reference

The prototype's attributable files total **657,499,564 bytes** (657.50 MB): 639,150,592 for the GGUF, 3,624,408 for the index, 24,115 for names, 4,216,121 for the debug APK and 10,484,328 for its extracted native libraries. This count excludes transient benchmark logs, Android's allocation overhead and any production Flutter app. An Arknights player reported a final install just over **15 GB** after downloading the English voice pack in June 2026. The two footprints differ by roughly a factor of 23. The game's size varies with version and optional assets. [Player's installation report](https://www.reddit.com/r/arknights/comments/1uco1s8/en_posted_about_the_current_google_play_pc_issues/)

The game's Google Play listing gives **2 GB RAM and 2 GB free storage** as minimum device requirements. Neither figure measures memory or storage consumed during play. A firsthand iPhone Air report for the original tower-defense game recorded **10% battery in 40 minutes** of stage play (about 15 percentage points per hour over that interval). We found no controlled Galaxy S24 Ultra measurement for the original game's process RAM, CPU/GPU load or power with comparable conditions. Arknights was never launched on the owner's phone. [Publisher's Android requirements](https://play.google.com/store/apps/details?id=com.YoStarEN.Arknights) · [iPhone Air usage report](https://blog.electricsea.io/entry/2025/10/22/123000)

## Adoption decision

Astra rejected promotion to Experimental. More requests had a complete candidate, but the gain in requests with a useful top-five result fell short of the prospective threshold against both baselines. Serving a 657.50 MB prototype with a 1.32 GiB combined process footprint also needs evidence from more than one physical device. Sol supplied the native retrieval implementation and challenged the decisive grades; Terra supplied the Android Activity, benchmark approach and blinded card judgments. The lead compiled and exercised the app, preserved the query guard in the policy comparison, checked handset-specific top fives and made the final adoption decision through the requested Codex CLI. [Independent adoption review](../../backend/research/mobile_search/decision.md)

## Delivery

The research package is isolated under `backend/research/mobile_search` on the existing `experimental` branch. Production MiniLM, source-aware search, authentication, Phase 1 eligibility, pricing and the human study were outside the code change. A read-only management check found Railway **SLEEPING** on main commit `d49f30c` with sleep enabled. Android's public signed release remained **0.7.14, build 33**. The prototype is separately debug-signed; no customer release or production model download was triggered. [Research PR #42](https://github.com/Valtern/Cravewise/pull/42) · [Public Android release](https://github.com/Valtern/Cravewise-Releases/releases/tag/v0.7.14)
