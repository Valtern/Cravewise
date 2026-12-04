# Ask Tony in the Android app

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
