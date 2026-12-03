# Recipe Lab · conversational prototype

Open **CraveWise Recipe Lab**, select **Potatoes Anna**, and ask “How long do I bake it covered?” When the answer arrives, ask “What happens after that?” Tap **Read Step 5** to compare the answer with the two source sentences. **Read recipe and search facts** includes the original method, credits, budget, pantry and diet evidence. **Start a new conversation** clears the notebook for the current recipe. **Change recipe** starts another one.

Tony Triceps is the experimental on-device assistant, with an anime portrait derived from the original CraveWise mascot. His identity appears above the conversation and alongside each answer. The portrait is presentation-only: the recipe evidence, prompt, verification, source controls, and model lifecycle are unchanged. The existing launcher artwork is unchanged.

The bundled selection works offline. To try your own pantry or budget, use **Edit search** with the paired catalog running. Selecting a result saves the current evidence in the app’s private storage for use after disconnecting. The notebook keeps the visible conversation in memory. Reopening the app can restore the recipe selection. A process restart clears the transcript.

## Install or reproduce

Use the SDK, pinned Qwen3-4B-Instruct-2507 Q4_K_M, llama.cpp b8860, paired certificate and local build directory from the original Recipe Lab setup. Run these commands from `backend` with the variables defined in that setup. [Build prerequisites](README.md#reproduce-the-android-build)

```powershell
& $py -m research.phase3a.build $source $libraries $out
& $adb -d install -r -t "$out/apk/CraveWise-Phase3B-debug.apk"
& $adb -d shell am start -n dev.cravewise.recipeqa/.MainActivity
```

On a new installation, stage the pinned model at `/sdcard/Android/data/dev.cravewise.recipeqa/files/verify.gguf` as described in the setup. The first answer copies and hashes the model bytes, then publishes a read-only, digest-named file in private, backup-excluded storage. Allow 5 GB for the staging and installed model files plus room for the app. After a successful import the private copy is sufficient, including after an app restart. The app leaves the staging file in place.

For repeatable public questions, open **Try a public conversation** on the bundled Potatoes Anna page. It shows the same transcript and citation controls as a typed question and adds timing details to each turn. From the host, this command records actual generated output, displayed text, source evidence, input/cache counts and resource samples. Choose a fresh filename.

```powershell
& $py -m research.phase3a.verify "$out/my-conversation.jsonl" warm_bake
```

## Conversation and resource boundaries

Each selection binds the notebook to one recipe and its applied search constraints. The runtime reuses the model, tokenizer context and matching KV prefix across successful turns. The prompt fits the most recent completed question/answer pairs (up to four) into a 2,304-token window with 128 output tokens reserved. A follow-up can refer to source IDs from the preceding displayed answer. A rejected instruction or a cancelled turn cannot become conversation history. The app shows progress at preparation, prompt evaluation and the first generated token. It displays the prose after checking citations.

The phone expands references to prices, pantry status and dietary filters from the retrieved evidence. It also checks cooking quantities, distinguishes a subset of culinary paraphrases, and offers the cited passage when it cannot verify a claim. These checks do not prove that the model chose the right step or answered every part of a question.

The engine uses four CPU threads. A foreground turn has a 90-second native deadline. Severe Android thermal status or a low-memory signal stops the child. Leaving the screen, cancellation and two minutes of inactivity release the model. Returning to a still-open recipe can reuse the displayed notes while starting a new engine. The isolated APK uses a discrete conversation class and source identifiers that a future Flutter screen can also present. The customer app has no dependency on this prototype.

## Unplugged Galaxy S24 Ultra comparison

On 3 December 2026 the same SM-S928B ran both engines against the bundled Potatoes Anna evidence. A temporary foreground meter held the same screen on, waited for physical disconnection, logged a 60-second idle period per phase, and sampled the system charge counter, battery temperature and Android thermal status about every four seconds. Phase 3A ran first. Its Java generation path came from commit `ccec157` and its native executable came from the archived 3A APK. Phase 3B ran the same three questions twice, with a fresh model session per group. All 12 answers completed on battery. The one-time private model import had already completed. The meter is absent from the delivered APK.

| Whole-phone or inference measurement | Phase 3A | Phase 3B |
| --- | ---: | ---: |
| Six questions, active wall time | 128.59 s | 88.90 s |
| Median complete answer, all six | 20.87 s | 11.07 s |
| Cold session starts | New process every question, 19.51–24.53 s | 16.84 s repacked, 36.22 s compact |
| Median for the four questions in follow-up positions | 21.40 s | 8.77 s, range 6.04–12.21 s |
| First token for those four, measured from submission | Unavailable on the same clock | 4.29 s median |
| Decode speed, median of six turns | 7.17 tokens/s | 5.48 tokens/s |
| Peak native RSS | 5.10 GiB | 5.10 GiB repacked, 2.79 GiB compact |
| Charge counter change in active window | 59.24 mAh, 9.87 mAh/answer | 24.69 mAh, 4.11 mAh/answer |
| Charge counter change in preceding idle minute | 0.00 mAh | 19.75 mAh |
| Battery sensor, active window | 35.8–38.4 °C | 38.1–38.6 °C |
| Highest Android thermal status, active window | 2, moderate | 1, light |

The warm turns reused 489–510 prompt tokens and recorded zero model load and preparation time. The latency improvement came from work avoided between questions. Token decoding itself was slower in this run. The second 3B chat chose compact weights under the existing memory guard and took 36.22 seconds for its first answer. The earlier 3A study’s 30.16-second median came from a different question set and charging conditions.

The charge counter changed in roughly 4.94 mAh increments. The order was fixed and the second idle minute included heat and discharge from the first workload. The active-window figures describe this screen-on session. They do not establish a device-wide battery-life improvement. The temperature sensor measured the battery. Android supplied the separate thermal severity.

## What the cook saw

| Handset question or interaction | Observed answer or behavior |
| --- | --- |
| “What do I use for that?” in two fresh conversations | After drying potato slices, the answer identified absorbent paper and cited Step 3. After greasing the tin, it identified butter and cited its ingredient entry. The source specifies 100 g for the whole recipe. |
| Covered baking, then “What happens after that?” | Step 5 supplied 20 minutes covered and a further 30 minutes uncovered. In a typed exchange the second answer showed the whole step when the generated wording failed verification. Opening **Read Step 5** displayed the original two sentences. The model could not confirm crispness. |
| Shopping, then “How much of it does the recipe call for?” | The final installed APK showed butter missing and then returned 100 g of butter. The follow-up took 4.94 seconds. A revised pantry containing butter gave NT$0 additional cost. A different recipe with unpriced olive oil kept its total unknown. |
| “Why was this recipe recommended for me?” | The source controls exposed the catalog ranking, vegetarian filter, missing butter, NT$51 additional portion estimate and NT$150 budget. The vegan-filter example also retained the product-label and cross-contact qualification. |
| Cancel, background, change recipe | Cancellation stopped the native process and left completed notes visible. Changing to Boxty removed the prior conversation. An ambiguous first question asked which step or ingredient the cook meant. |

Early outputs exposed three distinct errors. The model sometimes pointed to Step 1 for a sentence found in Step 4 or 5, omitted one timer in a compound question, or gave slicing instructions without the drying instruction. The renderer now repairs a citation when the full sentence occurs in exactly one step. It can also present the full source step for an incomplete preparation or timing answer. Unverified wording cannot establish the context for the next answer. Inspection of Boxty exposed a separate data issue. A semicolon inside a butter measure must stay attached to the butter. Ingredient references now originate from catalog line items.

The debug APK is 4,322,879 bytes. Its extracted native libraries total 10,476,952 bytes. The private model is 2,497,281,120 bytes. The retained external staging copy adds the same amount. The local APK and installed base APK matched SHA-256 `b8f2400c759d158dce8b5265f079099b458df905d98b71453cd4c6dffb3c1c37`.

A bounded generative probe selected the Galaxy’s Adreno 750 through the pinned Vulkan backend. It reached prompt processing, then failed to create the Q4_K matrix-vector compute pipeline and exited after 11.14 seconds without an answer. CPU is the delivered path. This result covers that runtime, model and driver combination.

The results are developer-reviewed checks on one handset and a small public recipe set. They do not provide a catalog-wide hallucination rate. The model can omit information, produce a wrong reference or repeat a previous instruction. The verifier can still fall back on an accurate paraphrase. Cold-start delay, memory use and that variability keep this build on the experimental branch. The compressed record includes the early failures, displayed answers, retrieved evidence, battery observations, GPU result, and the build identities for the successive checks. [Handset observations](conversation-handset.json.gz)

### Named ingredient amounts on the delivered build

In a final typed Boxty conversation the model initially cited a potato preparation step when asked how much butter goes into the mix and how much is for frying. A named amount question now resolves the catalog line before model generation. The same question returned “butter (1 tablespoon butter; 1–2 tablespoons butter, for frying)” in 4 ms on the handset, and **Read Ingredient 4** opened that exact source entry. Pronoun follow-ups continue through the conversation model. The final installed APK has SHA-256 `fdbeeb4c6ec2d2bbc6108d6fce568183a138ef8170fc05a508d2f2588aaec9a2` and the same 4,322,879-byte size.

## Phase 3C continuation

[Handset optimization, installation and Phase 3D handoff](OPTIMIZATION.md) covers the smaller model, current grounding behavior and matched unplugged comparison.
