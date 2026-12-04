# Phase 3C on-device Recipe Lab

Recipe Lab runs in its own Android package, `dev.cravewise.recipeqa`. The public example is available offline. Custom searches still use the paired Phase 1/2 catalog. A question, its conversation history and the model completion stay on the handset. Tony Triceps is the assistant reply avatar supplied in `a343565`. The launcher uses the main app’s existing CraveWise icon resources.

## Install and run

Use the Windows Android SDK and pinned llama.cpp b8860 build described in the [Recipe Lab setup](README.md#reproduce-the-android-build). From `backend`, with the same variables and existing research signing directory, run the following commands.

```powershell
& $py -m research.phase3a.build $source $libraries $out
& $adb -d install -r -t "$out/apk/CraveWise-Phase3C-debug.apk"
& $py -m research.phase3a.install_model $model --adb $adb
& $adb -d shell am start -n dev.cravewise.recipeqa/.MainActivity
```

For the compact model, point `$model` at the publisher’s Qwen2.5-1.5B-Instruct Q4_K_M GGUF, 1,117,320,736 bytes, SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`. The app also accepts the pinned Phase 3B Qwen3-4B model through the same command. Both use ARM64 CPU inference. The previous Adreno 750 Vulkan test failed on the 4B Q4_K compute pipeline. The delivered package contains no Vulkan module. [Pinned 1.5B weights and license](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/tree/91cad51170dc346986eccefdc2dd33a9da36ead9) · [Phase 3B runtime measurements](CONVERSATION.md)

The USB installer streams into app-private storage. The first generated question verifies the file’s bytes and atomically installs it. A model update temporarily needs room for both versions. Successful promotion leaves one installed file. A previous 3B private copy can migrate without reimporting its weights. A developer who transferred a GGUF to the external app files directory can reclaim that staging space after verifying the private installation and retaining the original model. The app leaves external user-supplied files alone.

## Phase 3D integration boundary

Keep the main Flutter app’s recipe selection, feasibility decisions, prices, pantry coverage, dietary filters and source revisions authoritative. The Android conversation receives one selected evidence packet, identifies source passages within it and returns displayed text with citation IDs. A Flutter adapter can use those IDs to open the same retrieved facts or steps. Bind each conversation to the selected recipe and applied request. Cancel pending work when either changes, on app backgrounding or on a memory notification. Discard stale completions after cancellation.

Only validated replies may establish a follow-up’s source. Safety questions and uncertain storage, doneness or allergy claims must keep their explicit limitation, including when the next question refers back to them. A missing, incompatible, interrupted or oversized local model must leave the original recipe and trusted facts readable. Production distribution would also need a user-visible download, integrity and removal flow in place of the developer USB installer.

## What changed on the handset

Qwen2.5-1.5B-Instruct Q4_K_M uses four ARM64 CPU threads, memory-mapped weights and llama.cpp b8860. A recipe conversation keeps one native process warm. Its key/value cache starts at 768 tokens and can grow to 2,304. The prompt reserves 128 tokens for the answer and drops the oldest complete history pairs first. The sampler accepts the highest-probability token directly when it satisfies the output grammar. Otherwise it evaluates the constrained vocabulary. The same grammar applies on both paths.

The unmodified 3B prompt gave an ingredient ID for a question about drying potato slices on the smaller model. An early 3C build answered “Melt the butter.” Prompting with the relevant passages from the selected recipe corrected both errors. When asked about preparation *before* a later action, the selector looks back for the named ingredient. This corrected a second observed error where the assistant offered to grease the tin instead of explaining how to slice and dry the potatoes.

The app retains up to four completed turns, sends bounded prior answers and attaches the current evidence to each cooking question. The model can combine steps or paraphrase. The verifier checks source IDs, quantities and conditions. When an answer omits a relevant instruction or supplies unsupported wording, the app labels the exact source text “From the recipe.” Budget, pantry, diet and ingredient quantities use the catalog’s own text. Ambiguous references can prompt for clarification. This remains a bounded English recipe assistant. Unfamiliar phrasing can miss relevant evidence, and vocabulary overlap is an imperfect test of meaning.

## Galaxy S24 Ultra measurements

The Galaxy SM-S928B ran Android 17, API 37. The comparison repeats the same three cooking questions twice on battery, starting a fresh native process for each conversation. “Cold” means a new inference process with an installed, previously verified model. Android’s filesystem cache was left in its normal state. First-token time includes app preparation and native loading. The measured build is the research debug package.

| Matched six-turn workload | Phase 3B, 4B Q4_K_M | Phase 3C, 1.5B Q4_K_M |
| --- | ---: | ---: |
| Two cold answers, seconds | 16.84 / 36.22 | 2.86 / 3.07 |
| Cold first token, seconds | 14.96 / 33.36 | 2.22 / 2.38 |
| Four warm answers, median seconds | 8.78 | 2.15 |
| Warm first token, median seconds | 4.29 | 1.61 |
| Decode speed, median tokens/s | 5.48 | 29.75 |
| Active elapsed, seconds | 88.90 | 14.56 |
| Peak native process RSS, GiB | 5.10 repacked / 2.79 compact | 1.16 compact |
| Bytes per installed model | 2,497,281,120 | 1,117,320,736 |

The 3B comparison is historical. Its first conversation used repacked weights, its second used compact weights, and the device was warmer. The six-turn speedup measures the complete changes to model, prompt, verification and runtime together. The final APK is 4,754,137 bytes. Direct private installation leaves one model on this handset. The previous external staging copy was reclaimed after its SHA-256 matched the archived model.

The first screen-on unplugged run exercised four three-turn conversations (12 answers) in 30.07 active seconds. Each replay used the model. Each second and third turn used one and two history pairs, respectively. The battery sensor read 31.2 °C and Android thermal status stayed at 0. The whole-device charge counter held at 100% throughout the initial idle and active periods. Its 4.937 mAh resolution and full-charge plateau preclude a power or energy claim from that short run. The historical 3B six-turn counter change was 24.685 mAh.

A separate physically resident background allocation held 643 MiB during an egg-recipe conversation. Available memory fell from 4.70 GiB to 4.15 GiB before loading the model. The helper survived both answers (3.43 and 2.24 seconds). Android memory pressure-stall averages over ten seconds rose from zero to 1.63% for some stalls and 1.36% for full stalls. This exercises real competing allocation and reclaim. Android’s low-memory killer was not triggered.

## Answers inspected

| Question | What the handset displayed |
| --- | --- |
| When do I remove the cover and how much longer do I cook it? | The cited source supplied 20 minutes covered. The model supplied a verified paraphrase directing another 30 minutes after uncovering, with step 5 attached. |
| How do I prepare the slices before layering them? | Thinly slice the potatoes, then press them against absorbent paper to dry. Both instructions opened step 3. |
| What do I brush on the layers, and when do I remove the cover? | Butter on each layer, 20 minutes covered and another 30 minutes uncovered. The displayed answer combined generation and a labeled source excerpt from steps 4 and 5. |
| How do I beat the egg mixture? What should it look like at that point? | The first answer cited a whisk or fork and “until foamy.” On the follow-up the model added that the whites should be well incorporated. The verifier removed this unsupported claim and showed the original step. |
| Why was this recommended? | Applied vegetarian filter, potato on hand, butter still needed, NT$51 estimated additional portion cost against NT$150, and the checkout-price and cross-contact caveats. These are authoritative catalog fields. |
| Does the source guarantee crispy potatoes? | “This recipe doesn’t give that detail.” |

On a fresh paired catalog search for Air Fryer Zucchini, the model answered both parts of the cooking question and cited the original steps. Its displayed finish instruction retained the alternative condition: “Cook in air fryer for 8 minutes at 400 F or until crispy.” Identically phrased “What do I use for that?” follow-ups resolved to absorbent paper after drying and melted butter after greasing the tin. The pantry follow-up resolved to the catalog’s 100 g of butter.

## Sustained battery and recovery checks

With USB physically disconnected and the screen on, the Galaxy completed 36 generated replies in 12 conversations over 196.1 seconds, including three seconds of reading time after each answer. At 100% charge, Android’s whole-device counter reported the same value throughout the 60-second idle period and the active run. The battery sensor ranged from 31.6–34.8 °C. Android reported thermal status 0. Across the paced run, the first six complete answers took a median 2.28 seconds and the last six took 2.62 seconds. Peak model RSS was 1.16 GiB. Mean sampled discharge current was 6.95 times screen-on idle (time-weighted native readings -185.9 and -1292.22). Absolute current units could not be independently calibrated. These readings establish increased discharge under workload, while energy savings versus 3B remain unquantified.

Android’s running-critical memory notification released the native process while the notebook kept its notes. A visible cancellation stopped a fresh native process and retry returned the first cooking step. The physical citation opened the matching recipe text. The installed debug APK SHA-256 is `8607d0012a8b108273fdbbf57a42e884e3821c06c8608594dfd35a66877e238b`. Both temporary power-meter builds used the same runtime and recipe assets. The installed delivery build exposes only Recipe Lab’s normal activity and public instrumentation.

[Public questions, model text, displayed replies and device samples](optimization-handset.json.gz) · [Phase 3B comparison](conversation-handset.json.gz)
