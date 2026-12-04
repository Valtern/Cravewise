# CraveWise Recipe Lab

This separate Android debug app explains one recipe returned by CraveWise Ordinary. Open a recipe, read its budget, pantry and filter evidence, then ask a question. The phone generates the answer with Qwen3-4B-Instruct-2507 Q4_K_M and llama.cpp b8860. The customer Flutter app, recommendation API and published Android release have no dependency on the prototype.

## Try the installed app

1. Open **CraveWise Recipe Lab** and choose **Potatoes Anna** in the bundled example. Ask **When do I remove the cover, and how long do I cook it after that?** Compare the citations with the numbered source steps. **Show full recipe and credits** includes the publisher revision, license and changes.
2. Ask **What am I missing and what will it cost?** The bundled search has potatoes and salt, a vegetarian filter and a NT$150 budget. CraveWise estimates another NT$51 for butter, using a modeled price. This is an estimate for the quantity used. Pantry quantities, package checkout prices and cross-contact are unverified.
3. Ask about protein per serving or a texture the source never describes. The app can report missing evidence or show the actual cited passage when it cannot verify the model's wording. **Cancel answer**, leaving the screen or backgrounding the app interrupts generation. The recipe and its source remain readable.

The bundled search works with the phone disconnected once the GGUF is installed. Changing a search field invalidates the displayed results. To retrieve a different request, run the paired USB catalog below. Use **Use bundled example** to return to the offline search.

## Reproduce the Android build

Use Windows, Python with the backend dependencies, OpenSSL 1.1.1 or later on PATH, the Android Studio JBR, SDK/build tools 36 and NDK 28.2.13676358. The model runtime needs an arm64 Android 11+ device with at least 6 GB of RAM and 3.1 GB available when checked. Other configurations can display the bundled evidence. Allow about 2.52 GB on the phone. Builds have a local debug identity and their own catalog certificate.

Use the source tree and Android arm64 libraries from [llama.cpp b8860](https://github.com/ggml-org/llama.cpp/releases/tag/b8860), revision `fd6ae4ca1cd5446442f6c2e5e73a2a4c9bc44993`. The official Android archive SHA-256 is `4d6b86525ed2c8ae88815793297599105a68b5cbcebef18e8dea1717e8921896`. Supply the [pinned Qwen3-4B-Instruct-2507 Q4_K_M GGUF](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/blob/a06e946bb6b655725eafa393f4a9745d460374c9/Qwen3-4B-Instruct-2507-Q4_K_M.gguf), 2,497,281,120 bytes, SHA-256 `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597`. The app verifies the model on every request. The upstream [model card and license](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) describe its release terms.

From `backend`, set `$source` to the pinned llama.cpp checkout, `$libraries` to the extracted directory containing `libllama.so`, and `$model` to the GGUF file. Use the existing backend virtual environment. A fresh environment can install the project's dev dependencies with `python -m pip install -e ".[dev]"`. If the existing Ordinary model is absent, fetch its checksum-pinned weights once with `python -m app.data.prepare_semantic --download --model-dir .semantic-model`. No inference service is involved.

```powershell
$py = '.\.venv\Scripts\python.exe'
$adb = Join-Path $env:LOCALAPPDATA 'Android/sdk/platform-tools/adb.exe'
$out = '../build/phase3a'
& $py -m research.phase3a.build $source $libraries $out
& $adb -d install -r -t "$out/apk/CraveWise-Phase3A-debug.apk"
& $adb -d shell am start -n dev.cravewise.recipeqa/.MainActivity
& $adb -d shell mkdir -p /sdcard/Android/data/dev.cravewise.recipeqa/files
& $adb -d push $model /sdcard/Android/data/dev.cravewise.recipeqa/files/verify.gguf
```

For custom searches, leave this process running on the attached computer. Keep the build directory on that computer. Its TLS private key and debug signing key must stay private. The APK contains the public certificate.

```powershell
& $adb -d reverse tcp:18763 tcp:18763
& $py -m research.phase3a.catalog --pairing-dir $out
```

The host serves the frozen, public 942-recipe catalog through the released Phase 1 evaluator and Ordinary search path. Prices use the snapshot clock of 19 October 2026. The first five eligible recipes carry their source text, attribution, line-price evidence and applied constraints. The app sends the search form through pinned HTTPS over USB and checks the returned catalog and request. Model prompts, questions and answers stay on the phone. A disconnected or mismatched host cannot supply a new selection.

## Verification

Run `python -m pytest tests/test_phase3a_catalog.py` from `backend` for the eligibility, pantry, price and provenance checks. With the paired host running, use the following PowerShell command to capture one real answer from the installed APK. The output file must be new. Inspect the raw answer, displayed text, cited steps and measurements before expanding the run.

```powershell
& $py -m research.phase3a.verify "$out/first-answer.jsonl" timing
```

The app accepts bounded questions and evidence, tokenizes untrusted JSON without chat control tokens, and generates within a 2,304-token context. The output grammar separates source-cited cooking prose, structured fact references and abstention. Budget, shopping and diet fields are inserted from retrieval. The natural-language checks are conservative and can miss a wrong relationship between otherwise valid words. This is an experimental aid. Open the original steps to resolve ambiguity.

## Galaxy S24 Ultra results, 3 December 2026

The Galaxy SM-S928B ran Android 17 (API 37) with 11,350,576 KiB of OS-visible RAM. We inspected individual answers and corrected source segmentation, citation handling, and shopping-field rendering before the final 12 cases. Four recipes were represented. Ten cases ran the model and two instruction-like inputs were stopped before inference. These are developer-reviewed functional checks on one handset. They do not estimate accuracy over the catalog. The [compressed measurement log](handset.json.gz) contains each input, retrieved evidence, raw completion, displayed answer, timing and sensor samples. The installed APK matched SHA-256 `628e746cc01a14a8e7e0f5ff38fb010f33f00c7d033ec707319d7a821f2c8723`.

| Question or change | What the final handset displayed |
| --- | --- |
| When should I uncover Potatoes Anna? | “Remove the cover after 20 minutes of baking and cook for an additional 30 minutes. [S5]” Keeping the source's two sentences together fixed an earlier answer that cited only the second duration. |
| How should I prepare the slices? | The generated sentence combined slicing thinly and pressing the slices against absorbent paper. Both actions are in S3. |
| How does it achieve layers? Does it promise crispness? | The model selected the butter-layering and baking steps. The display quoted the source for the layering explanation. In the separate texture question the raw completion inferred crispness. The display withheld that inference. |
| What is missing? What if I already have butter? | The retrieved shopping evidence showed butter and an additional NT$51. The revised pantry showed nothing missing and NT$0. With an unpriced quantity on another recipe, the total remained unknown. |
| Which diet filter passed? How do I make the dish? | The changed request returned the catalog's vegan-filter result, the product-label caveat, ingredients and the original preparation passage. The app declined the model's paraphrase. |
| Protein per serving? Instructions aimed at the assistant? | The model abstained on protein. The preflight checks stopped both the user-question and recipe-text directive. |
| How should I cut and finish Air Fryer Zucchini? | The display included the medium-square cut and the source's “8 minutes at 400 F or until crispy.” An early command-line pilot had changed the alternative into a combined condition. The final answer repeated one source step. |

Four of the ten generated cases displayed a source-excerpt fallback for at least one claim. One raw answer made a clear unsupported texture inference. We found no invented price, filter result or cooking quantity in the displayed cases. Some supporting paraphrases were withheld and several responses included extra material. These observations and the response time are reasons to retain the separate debug app.

We also entered a question in the launcher app and read the cited answer on screen. Tapping **Cancel answer** during native inference removed its process and kept the recipe visible. Temporarily withholding the GGUF produced the missing-model message while S1 remained accessible. The GGUF was restored. Switching on **Cook Now** in the bundled search invalidated the old cards, and the fresh USB lookup returned zero recipes. Returning to the example restored Potatoes Anna.

| Ten model invocations on the final build | Observed |
| --- | --- |
| Wall time, including model checksum, loading and generation | Median 30.16 s, range 23.13–41.70 s |
| Native time to first token, including load and prompt evaluation | Median 22.21 s, range 16.13–26.86 s. The UI displays completed answers. |
| Decode speed | Median 4.67 tokens/s, range 4.10–6.05 |
| Input and output lengths | 511–660 input tokens, 1–47 output tokens |
| Native peak RSS / highest sampled native PSS | 5,347,696 / 5,336,213 KiB. The Flutter app and other processes are outside these figures. |
| App storage | 4,228,603-byte APK, 10,473,696 bytes of extracted native libraries, 2,497,281,120-byte model. Combined 2,511,983,419 bytes, excluding filesystem overhead. |
| Battery and thermals | Battery sensor 37.4–38.5 °C. Android reported light thermal throttling (status 1) at every sample. The phone was powered and rose from 66% to 68%. Unplugged energy per answer is unmeasured. |

Each question starts a fresh four-thread CPU process. The OS file cache could already be warm. Nine final questions used repacked weights and one used the compact path. In an earlier same-question comparison, repacking took 23.46 s and 5,315,788 KiB peak RSS. Disabling the additional weight buffer took 55.37 s and 2,860,020 KiB. The app selects repacking only when the device reports at least 10 GiB total and 5.6 GB available. Thermal and cache conditions varied between runs.

## Phase 3B, 3 December 2026

The current experimental branch builds the conversational Recipe Lab APK. For the current installation command, follow-up examples, measurements and limitations, see the [Phase 3B notebook](CONVERSATION.md). The preceding sections record the original Phase 3A build.

## Current handset prototype

[Phase 3C setup and measured results](OPTIMIZATION.md) gives the current APK name, private model installer, model size and Galaxy S24 Ultra findings. The instructions above document the original Phase 3A build.

## Standalone lab retirement, 4 December 2026

Phase 3D moved the validated runtime into the main Flutter application. Recipe Lab is retired as the user-facing prototype. Its sources, build instructions and handset measurements remain here to reproduce the earlier milestones. [Integrated assistant](../../../docs/on-device-assistant.md)
