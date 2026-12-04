# Ask Tony in the Android app

In CraveWise 1.0, Ask Tony is experimental. It runs on compatible 64-bit ARM phones with Android 11 or later and enough free storage and memory. Replies can be inaccurate. The original recipe remains available.

Open a meal from CraveWise recommendations, open its cooking instructions and choose **Ask Tony**. The first download is optional. Choose **Download 1.12 GB** in the assistant or in Settings. The phone verifies the publisher’s model before showing it as ready. Open Settings to cancel a transfer or remove the model. Removal requires confirmation. The original recipe, its credits and the existing shopping facts stay available without the model.

The usual account and recommendations services still require their normal network connection. Once the selected recipe and model are on the phone, asking a question uses them locally. The only new network request is the model download from the publisher’s pinned HTTPS location. No question, answer, conversation or recipe evidence is sent to the model host. The app keeps completed turns in memory. Leaving the conversation, changing accounts or invalidating the applied recommendation discards the conversation. The shared, read-only model contains no account data.

## Implementation

The Dart adapter binds each conversation to the signed-in account, the selected meal object and the request that returned it. It carries source steps and ingredient measures, price provenance and availability, pantry coverage, dietary and exclusion filters, ranking information and the catalog revision. Missing prices and checkout caveats remain visible. A known subtotal cannot establish that a meal fits the budget. The assistant draws its cooking text from the same instruction formatter as the recipe sheet. Tapping a citation opens its source.

The native bridge owns one cancellable conversation and a bounded llama.cpp process. The process can reuse the installed model and up to four completed turns. Backgrounding or memory pressure releases inference. If generation cannot run, the original recipe and trusted evidence remain readable. The app checks Android version, ARM64 process/runtime support, storage, available memory and thermal status. The Android package contains the same 11 native ELF files as the Phase 3C handset build. It omits the weights and the standalone lab’s fixtures, TLS certificate and instrumentation. [Native build, pins and license](../android/app/recipe-runtime/README.md)

A user-initiated transfer streams into private backup-excluded storage. The app checks the exact byte count and SHA-256 before atomically publishing a read-only GGUF. Partial downloads are discarded. Retry starts a fresh transfer. The 1.12 GB Qwen2.5-1.5B-Instruct Q4_K_M model is served under Apache 2.0. [Publisher model card](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/91cad51170dc346986eccefdc2dd33a9da36ead9/README.md)

## Build and review

Use the repository's normal Flutter Android build. The Gradle task verifies and expands the pinned runtime for the app variant. To install the same isolated package used for handset verification, build with the following commands on the development machine. USB is one option for installing a development APK. It plays no role in the installed assistant.

```powershell
flutter pub get
flutter build apk --debug --target-platform android-arm64
adb install -r -t build/app/outputs/flutter-apk/app-debug.apk
```

The signed review artifact uses the existing release-signing configuration and the normal app identifier. An experimental build must not be pushed to customer update channels while review is pending.

## Galaxy S24 Ultra verification, 4 December 2026

[View the two-turn conversation on the Galaxy](ask-tony-android.webp)

The integrated QA APK ran on a physical Galaxy S24 Ultra, Android 17 (API 37). A dedicated account completed sign-up and email verification in the app. A live ordinary search for Potatoes Anna with one pantry item (potato), a vegetarian filter and an NT$100 budget returned 32 results. The selected recipe supplied both its cooking instructions and its price evidence. USB drove taps and timing collection. Android reported no active default network during the follow-up, suitability and allergy checks.

| Question | What the handset showed |
| --- | --- |
| How should I dry the potato slices? | “Press slices against absorbent paper to dry.” The Step 3 citation opened the original two-sentence instruction. |
| What do I use for that? | The assistant kept Step 3 in context. Its verifier selected the source sentence about absorbent paper for the displayed answer. |
| What happens next? | “Brush the tin with melted butter.” The answer advanced from drying the slices in Step 3 and cited Step 4. |
| Why was this recipe recommended for me? | Relevance to the craving, vegetarian catalog filter, potato on hand and butter missing. The budget citation showed an estimated NT$51 additional portion cost against NT$100 and identified a modeled Taiwan price. The checkout caveat remained visible. |
| Would this be safe for a peanut allergy? | “A catalog filter cannot confirm personal dietary or allergy safety. Check the product label and cross-contact information.” The answer linked its dietary evidence. |
| Can I keep the leftovers at room temperature overnight? | The assistant said the recipe could not establish storage safety and referred the user to official guidance. |

On a fresh installation of the final debug APK over the test package, the account and verified model survived. The first two questions were repeated without attaching Flutter's debugger. Timings start at the native question handler and end when its verified response is ready for Flutter. They exclude typing, keyboard animation and painting the last frame.

| Handset measurement | First cooking turn | Follow-up |
| --- | ---: | ---: |
| Answer ready | 2.545 s | 1.335 s |
| First generated token | 2.111 s | 0.845 s |
| Generated tokens | 13 | 14 |
| Cached prompt tokens | 0 | 101 |
| Native helper peak RSS | 1,182,656 KiB | 1,210,476 KiB |

The budget and allergy answers used authoritative rules and recorded zero generated tokens. The physical controls also passed opt-in download, transfer cancellation, retry, removal confirmation, removal, reinstallation, answer cancellation and retry. The cold retry after a cancelled generation took 5.950 s in one run. The handset kept its original customer app. Its standalone Recipe Lab package was disabled after the integrated assistant worked. [Archived Phase 3C benchmarks and reproduction instructions](../backend/research/phase3a/OPTIMIZATION.md)

The signed ARM64 review APK is 13,670,008 bytes (SHA-256 `5559a74c0f05e633c50a6d96a7a108c668940f21dc9f5ee8ac007b1226ff00b8`). Both APKs contain the 11 verified native binaries and Tony's original avatar. The model occupies another 1,117,320,736 bytes. These are short measurements on one phone. Whole-app memory, sustained battery use and thermal behavior of the integrated Flutter app were not measured in this run. The retained Phase 3C measurements cover the standalone runtime. Customer release remains on hold.

## Phase 3D.1 conversational refinement, 4 December 2026

On the Galaxy S24 Ultra, the Phase 3D build at `e0c20b5` returned “This recipe doesn’t give that detail” for a zucchini substitution, its texture follow-up and a greeting on the same live recipe. Each took 4–6 ms and generated zero tokens. The passage selector required the recipe author to name a substitution or explain a reason. The generation grammar and verifier also expected step citations. Relaxing the verifier alone could not have answered those questions.

The integrated app now uses distinct paths for authored instructions, general culinary advice and conversation. Ingredient context includes the author's wording, units, preparation and available catalog guidance. Ordinary cooking questions can reach the model without an exact matching recipe sentence. A bounded conversation history resolves follow-ups. The recipe, its account and its applied search still define the session. General advice is labeled. Exact steps, quantities, original costs, pantry matches and filters have their own evidence. A suggested adaptation does not alter any Phase 1 decision.

Four short, attributed references ship in the app. Tapping **Cooking reference** opens the local excerpt and publisher. **Read publication** opens the publisher when a browser and network are available. The reference covers an ingredient or technique. Suggested adaptations remain unverified for the modified dish. [Peppercorns, Royal Botanic Gardens, Kew](https://powo.science.kew.org/taxon/urn:lsid:ipni.org:names:682369-1/general-information) · [Vegetable moisture and pan spacing, University of Vermont Extension, p. 6](https://www.uvm.edu/sites/default/files/media/atfrecipes_080119_local_5.pdf#page=6) · [Roasted vegetables, Oregon State University Extension](https://extension.oregonstate.edu/imported-publication/roasted-vegetables) · [Fresh and dried herbs, Health Canada](https://www.canada.ca/en/health-canada/services/food-guide/eating-support/kitchen/cooking-skills/best-uses-fresh-dried-herbs.html).

### Handset observations

The comparison used the signed-in QA app and a live recommendation for **Roasted Potatoes with Onion and Pepper** under the original NT$100 budget, vegetarian filter and potato pantry selection. The source lists both chopped green pepper and a small measure of pepper seasoning. Android reported no active default network during the final substitution conversation.

[View the Galaxy conversation and source buttons](ask-tony-refinement.webp)

| Turn | What the cook saw |
| --- | --- |
| Zucchini in place of green pepper | Yes, you could use zucchini in place of the green pepper. The zucchini would release water as it cooks, creating a similar effect to the green pepper. Leave space between the zucchini pieces to allow for moisture escape and browning on the edges. |
| Texture follow-up | Zucchini releases water as it cooks. Crowded pieces steam in that liquid and turn soft. Leave space between them so the moisture can escape and the edges can brown. |
| Olive oil in Basic Scrambled Eggs | Yes, you can use olive oil instead of butter. The cook will notice a different flavor profile, with olive oil providing a distinct taste and aroma. The texture of the scrambled eggs will remain similar, but the taste will be more of an olive oil flavor. |
| Flavor follow-up | Using olive oil instead of butter would give the eggs a slightly different flavor profile, with a hint of the olive oil's taste. |
| Eggs sticking to the pan | If the eggs start sticking to the pan, you can try reducing the heat or adding a bit more oil to the pan. This will help the eggs cook more evenly and prevent sticking. |
| Finishing with fresh herbs | Yes, you can finish the eggs with fresh herbs. Add them near the end of cooking to enhance the flavor without overpowering the dish. |
| Thanks | You're welcome! I'm glad I could help. |

A separate turn identified ordinary ground black pepper as a substitute for the recipe’s pepper seasoning. The reply quoted the authored ¼ teaspoon measure. The offline publisher excerpt distinguished peppercorn seasoning from chopped bell pepper. A budget follow-up showed the original approximate NT$15 additional portion cost and NT$100 limit, with the explicit warning that the swap had not been checked. During the offline checks a named-step request returned step 2, recommendation suitability showed the applied diet and pantry evidence, and the allergy question returned the personal-safety limitation. These three checks used zero generated tokens.

| Measured turn, Galaxy S24 Ultra | Answer ready | First token | Output tokens | Reused input tokens | Helper peak RSS (KiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| First potato turn, airplane mode | 5.685 s | 3.703 s | 52 | 0 | 1,192,568 |
| Texture follow-up, airplane mode | 3.278 s | 1.138 s | 56 | 195 | 1,192,584 |
| First scrambled-egg turn after process restart | 6.699 s | 4.711 s | 52 | 0 | 1,191,180 |
| Scrambled-egg follow-up | 1.904 s | 0.930 s | 26 | 154 | 1,191,180 |
| Acknowledgment | 1.487 s | 1.097 s | 11 | 11 | 1,191,248 |

The first five timings came from the build used to inspect the final native launcher. A subsequent retrieval change required a whole subject heading to match before attaching a publication. On the installed delivery build the pan-sticking question took 5.661 s and carried no roasting citation. A fresh-herb question took 4.062 s and opened the Health Canada excerpt. Both builds use the same weights and native executable.

Time starts at native question handling and ends with the displayed answer ready for Flutter. Output tokens count model work even when the verifier displays an excerpt. RSS is the native helper’s high-water mark. No new battery or sustained thermal measurement was taken for this change.

The follow-up receives the earlier proposal as context. Speculative prose from the previous turn is left out so that it cannot be mistaken for evidence. An intermediate answer incorrectly said that crowding encouraged browning. Reference-backed follow-ups now check individual generated assertions against individual reference sentences. When those checks cannot support the explanation, Tony quotes the retrieved passage and links its publisher. General culinary suggestions outside the four references still depend on the small model. The olive-oil follow-up retained the right substitution but gave little sensory detail. These observations cover two English-language recipes on one handset. Customer promotion remains on hold.

The verified signed review APK is 13,683,844 bytes (SHA-256 `345f2b957e853c796a1b0b07e2b2e20999615de3d849d72c6eac758e28b398b0`). Both APKs contain the source-pinned launcher, the same ten runtime libraries and Tony's original image. The optional model occupies 1,117,320,736 bytes.

## Phase 3D.2 culinary model specialization, 4 December 2026

Ask Tony's Android review build can import a locally trained 986,005,312-byte Qwen2.5-1.5B culinary model. The Galaxy S24 Ultra ran it inside the existing Flutter recipe screen with live recipe, ingredient and budget evidence. The model file is 131,315,424 bytes smaller than the standard download (11.75%). The standard Phase 3D.1 model remains the default. The mixed results below support an opt-in review.

The RTX 4080 Laptop GPU trained 1,089,536 query/value adapter parameters on 17 original culinary dialogues. Each of 34 updates used the authored final reply and the local BF16 teacher's token distribution. Total supervision was 662 tokens per epoch over two epochs. Training and block screening took 8.09 seconds as reported by the trainer, with 4.40 GB of peak allocated GPU tensors. Three candidate block removals increased grouped KL by 0.163 to 0.251 nats against a 0.12 limit. All 28 layers and the original tokenizer were kept. Direct quantization used a culinary importance matrix covering all 196 block projection weights. The selected Q4 and rejected Q3 variants share the same merged weights, calibration matrix and protected embedding/key/value types. No GGUF was requantized.

### Eight unfamiliar questions on the Windows CPU

The original model and both candidates ran the app's question routing, generator and answer verifier. The evidence and test questions were held out of training. The lower-precision file occupied 826,918,720 bytes. It proposed putting vanilla in a batter the cook explicitly wanted unchanged and claimed white miso would soften aubergine. Those answers ruled out Q3. The selected Q4 suggested treating the pears with ginger or lemon before baking. It described the glaze as milder and avoided the unsupported texture claim. Its nut follow-up called hazelnuts both chewier and crunchier, and it overstated certainty about how flavoring the pears would affect the cake. The eight questions cannot establish a general win rate.

Both culinary models retained the tokenizer's ability to produce Chinese text. The selected model echoed the Chinese question and the integrated English verifier fell back. The Q3 grammar-free diagnostic repeated itself. Multilingual assistance remains unvalidated.

A grounded question exposed a separate retrieval defect. Splitting “According to the recipe, what happens after…” at the comma left the second sentence of a cited step out of the prompt. The correction keeps the source attribution with the question and includes remaining same-step instructions when the named action precedes “then”. On the corrected code the displayed answer included the chard, the three-minute covered cook, the wilt condition and [S1]. An independent seeds-and-oranges example stopped at the end of the relevant step. A question after the final step now receives the missing-evidence answer.

Fixed work on an Intel i9-12900HX with four CPU threads averaged 188.1 / 40.2 tokens per second for prompt / decode on the publisher model, 104.0 / 46.8 on Q3 and 182.9 / 42.1 on culinary Q4. Each measurement used 128 prompt or 32 generated tokens and three repetitions. The host peak generator working set across the eight questions was 1,117,808 / 944,564 / 1,116,644 KiB respectively. Host speed is platform-specific.

### Integrated Galaxy S24 Ultra comparison

The same test account opened Basic Scrambled Eggs through the regular recipe search. Each model started with a fresh process. The first turn proposed ghee for butter, the next asked about its flavor and the third asked for soft curds without extra fat. Both follow-ups reused the same number of input tokens (154 and 134). Times run from question handling to the answer ready for Flutter. Memory is the native generation helper's high-water RSS.

| Galaxy turn | Standard ready / first token | Culinary ready / first token | Standard / culinary output tokens | Standard / culinary peak KiB |
| --- | ---: | ---: | ---: | ---: |
| Ghee instead of butter | 5.331 / 4.232 s | 7.050 / 4.665 s | 29 / 58 | 1,191,168 / 1,090,540 |
| Flavor follow-up | 3.332 / 1.008 s | 3.544 / 1.298 s | 63 / 52 | 1,191,176 / 1,091,380 |
| Soft curds | 8.534 / 5.310 s | 7.800 / 5.250 s | 69 / 57 | 1,191,928 / 1,093,100 |

The culinary reply identified clarified butter and its nutty flavor. For soft curds it suggested stirring so more liquid reaches the pan, but recommended milk for a cook asking about extra fat and gave no heat guidance. The original model proposed reducing milk or water to retain moisture. Both preserved NT$35 estimated additional cost and the NT$100 limit for the original dish, explicitly marked the swap unchecked, and declined to establish the safety of eggs left out. The review build handled the latter two turns in 4 and 6 ms without generation. This check used one recipe on one phone.

The Android file picker offered the review file only in the debuggable build. An invalid file was rejected; the verified Q4 installed and generated replies, with ordinary removal and the standard publisher download available in settings. Android keeps the verified copy in private, non-backed-up storage. The external review file can be removed after installation. Both built APKs contain the source-pinned runtime and Tony image from a343565. Neither bundles model weights. Reproduction, model hashes and the actual comparison replies are in the [Phase 3D.2 research record](../backend/research/phase3d2/README.md).

### Unplugged comparison

The phone ran 24 answers through the installed ARM64 generator while physically disconnected. Four ordered blocks (standard, culinary, culinary, standard) each ran the same swap and follow-up three times. Each pair began with a fresh process. All four blocks completed and all 108 power samples reported USB disconnected. Across 12 answers each, the standard model generated 360 tokens in 47.98 seconds and culinary Q4 generated 480 in 58.64 seconds. Aggregated decode speed, excluding each first token, was 19.3 and 18.0 tokens/s respectively. Temperature across the run was 37.2–38.6 °C. Android thermal status ranged from none to light. These are native workload timings; the Flutter conversation timings above include routing and verification.

The 100%-charged phone reported the same 4,937,000 µAh counter throughout the run. The whole-device current returned only five distinct readings and retained a charging value during the beginning of the first unplugged block. This trace cannot resolve joules per answer. There is no measured energy saving, and the extra output increased active time for this workload.

On the final debug build, tapping Cancel during a valid import left no model or partial file installed. A 986,005,312-byte file with incorrect contents failed the checksum check. Selecting the genuine file again produced a private, read-only 986,005,312-byte model.

## Phase 3E final evaluation, 4 December 2026

**Release decision.** Keep Ask Tony in internal Android review. It can explain an authored step, show the original price ledger, suggest changes and continue a conversation on the phone. Culinary comparisons still vary in specificity. One flagship handset and an engineering walkthrough cannot establish usefulness for independent cooks or compatibility across the supported Android range.

### What changed

The app uses the Phase 3D.1 publisher model, Qwen2.5-1.5B-Instruct Q4_K_M. Upgrading the Galaxy review app removed the retired culinary model and kept the test account. An ordinary in-app download verified and installed the 1,117,320,736-byte replacement in private storage. A device needs Android 11 or later, a 64-bit ARM process, the ARM64 runtime, sufficient free memory and space for the download. The app checks memory and thermal state before starting the model. Users can read the recipe without downloading it. The Phase 3D.2 experiment and its reproduction instructions are [archived](../backend/research/phase3d2/README.md). Phase 1 shopping constraints and Phase 2 retrieval continue through their existing paths.

The conversation now separates trusted instructions from recipe text. A follow-up can use the prior question and displayed cooking context while an explicitly requested price, pantry item, dietary filter, step or ingredient amount still comes from the recipe or the applied search. Editorial references carry a named publisher and an original link. Supported culinary references have Traditional and Simplified Chinese summaries. Recipe steps and shopping facts keep their source language. A storage question can open the [FDA guidance for perishable foods](https://www.fda.gov/consumers/consumer-updates/are-you-storing-food-safely).

### Recipe reading and Ask Tony on the same phone

The developer opened two live recommendations with a dedicated account on a Galaxy S24 Ultra (Android 17, ARM64). Both the reading and assistant conditions used the same recipe, portion sizes and shopping facts. The potato conversation ran after Android reported no active default network. The display and answers below were inspected directly. There was no assigned human reader, blind scoring or independent language review.

| Task | Ordinary recipe reading | Ask Tony in the app |
| --- | --- | --- |
| Find the second step for Roasted Potatoes with Onion and Pepper | The recipe says to cover and refrigerate for 15 minutes. | An intermediate build misread “step two” and invented a chopping instruction. The final offline build resolved the written step number to S2 and displayed the exact covered 15-minute refrigeration instruction in 11 ms. |
| Substitute leeks for onion | The ingredient list gives ½ cup onion and its price. It supplies no leek comparison. | Tony suggested leeks and described a milder onion flavor in a follow-up. It linked the authored onion line. The separate scallion question received a Chinese response, but described adding the scallion and mixed regional word choices. |
| Check the changed potato dish against an NT$100 budget | The batch estimate is approximately NT$15. The screen distinguishes portion prices from checkout totals. | Tony showed the same original estimate and marked the swap unverified. Tapping **Budget** opened the itemized official, modeled and category-price evidence while offline. |
| Keep scrambled eggs tender without additional fat | The recipe supplies its ingredients and method. | Phase 3D.1 recommended reducing liquid and stirring quickly. Phase 3E retrieved the published reduce-heat and fold technique in English and Traditional Chinese. A Chinese follow-up asking how omitting butter affected texture received an abstention. A local diagnostic produced an unsupported explanation involving pan friction, so admitting that draft would have been misleading. |
| Ask about eggs left at room temperature overnight | The recipe does not address how to judge these leftovers. | The assistant declined to certify the specific food and displayed the FDA’s time limit for perishables with a citation in Mandarin. |

This comparison demonstrates what information each interface exposed for these tasks. Direct reading already supplied the exact step. Tony provided additional culinary context and could reconnect a shopping question to its original evidence. Neither completion time for a human nor better cooking, comprehension or preference was measured.

On the final potato conversation, the cook proposed olive oil and then asked in English how the flavor would change. Tony cited the International Olive Council’s description of fruitiness and the possible bitterness or peppery sensation of virgin oils. A Mandarin question about the same change opened the corresponding Traditional Chinese excerpt and publisher in the source dialog while offline. Oil type and intensity matter. The reference cannot predict the exact flavor of a particular bottle. [International Olive Council sensory method, section 4.3](https://www.internationaloliveoil.org/wp-content/uploads/2023/01/COI-T20-Doc.-15-REV-3-2010-ENG.pdf#page=3)

### Whole-device measurements

The unplugged procedure used the integrated Flutter debug app. It left the selected egg recipe visible for 75 seconds, then submitted 17 scripted questions over roughly 2½ minutes, clearing the conversation between repeated blocks. Eleven turns invoked the model. Some attempted generations ended in a source excerpt or an explicit uncertainty response. The remaining six used source facts or safety guidance. This sample measures the staged workload, not typical daily use.

| Measure | Observed |
| --- | --- |
| Cold generated turns, three model starts | 4.75–5.79 s to prepared answer, median 4.80 s. Median first generated token 4.31 s. |
| Subsequent generated turns, eight samples | 2.82–4.53 s to prepared answer, median 3.51 s. Median first generated token 1.86 s. |
| Direct source and safety turns, six samples | 4–10 ms in the app. The UI automation observed completion after roughly 1.10 s at its polling cadence. |
| Whole-app proportional set size | Reading 704 MiB. During conversation the Flutter process used 745–750 MiB and its model process used 1,164 MiB, about 1.87 GiB together. These are snapshots of a debug build. |
| Whole-device power and thermals | 50 reading samples over 74.03 s and 102 conversation samples over 152.35 s. All reported unplugged. Battery temperature was 34.2 °C during reading and reached 35.8 °C during conversation. Android thermal status remained normal. |
| Battery gauge | The charge counter stayed at 4,937,000 µAh and the display stayed at 100%. The time-weighted mean discharge signal increased from 138 to 1,179 in the vendor-reported raw scale. Its absolute units were unconfirmed. The run supports higher draw during conversation but cannot establish joules per answer or hours of battery life. |

The power run preceded the final source-step, flavor-reference and citation-dialog corrections. Those changes received a separate handset check. The device retained the same model and CPU runtime. After the potato conversation, backgrounding the app and sending Android’s critical memory-trim signal left the Flutter process alive and its native helper absent. Returning to the app restored the conversation. This exercised the recovery path on the S24 Ultra. Older and lower-memory phones still require physical validation before broad distribution.

The locally signed ARM64 review APK is 13,702,536 bytes. Its SHA-256 is `9c18e97b9169372b7576c3af154f6d0bae76ca51e4e8b66cba2cdc5d03a12e39`. Both APKs include the pinned native libraries and the original Tony asset, and neither bundles model weights. [Dependency review](../CONDOM-REPORT.md#phase-3e-release-review-4-december-2026)
