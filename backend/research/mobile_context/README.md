# Contextual scoring on Android

This offline lab extends the [embedding prototype](../mobile_search/README.md). A typed query is embedded against the 884-recipe fixture. The reranker reads eight query–recipe pairs. The complete-request verifier reads six pairs and orders them by the original four-class expected grade. Both classifiers use final-token logits. The Android app ships separately from the customer app and declares no Internet permission. The public all-scope fixture is suitable for benchmarking. A customer integration would require server-authorized eligibility and a matching catalog revision for each request.

## Model and runtime pins

| Component | Public revision | File | SHA-256 |
| --- | --- | --- | --- |
| Qwen3-Reranker-0.6B | [Mungert GGUF conversion](https://huggingface.co/Mungert/Qwen3-Reranker-0.6B-GGUF/tree/041387f8ed7ead711b9496b153b682c5b2f5d158) | `Qwen3-Reranker-0.6B-q8_0.gguf` (639,150,432 bytes) | `8b5337e5baadf83fdd6f7a865dde4b3627fc53a1c8e56cc2f83260dfdd089c49` |
| Qwen3-4B-Instruct-2507 | [Unsloth GGUF conversion](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/tree/a06e946bb6b655725eafa393f4a9745d460374c9) | `Qwen3-4B-Instruct-2507-Q4_K_M.gguf` (2,497,281,120 bytes) | `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597` |

The historical model revisions are pinned in `app.services.craving_reranker` and `app.services.craving_plan`. Their public tokenizer JSON files both hash to `aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4`. The app uses llama.cpp b8860, commit `fd6ae4ca1cd5446442f6c2e5e73a2a4c9bc44993`, Android NDK 28.2.13676358 and the original embedding model and index. Four CPU threads score one recipe at a time. The native classifier reuses common prefix tokens, trims the KV cache on divergence, decodes the final token again, and checks its score vector. The rank labels are no/yes. The verifier labels are A/B/C/D with weights 1, 2/3, 1/3 and 0. Neither model generates recipes or calls tools.

## Build and run

From `backend`, provision the embedding model, index, recipe names and research signing key as described in the prior prototype. Use the same research key when updating the separate APK. Build the two native executables, compile the APK and push the public fixtures. Rename local copies of the two checkpoints to `rank.gguf` and `verify.gguf` and check the hashes before and after transfer.

```text
python -m research.mobile_context.trial prepare <scratch>
python -m research.mobile_context.parity prepare <scratch>
python -m research.mobile_search.build_native <llama-source> <android-libs> <ndk> <scratch>/libcwcontext.so --contextual
python -m research.mobile_search.build_apk <sdk> <jdk> <ndk> <android-libs> <embedding-executable> <apk-output> --contextual <scratch>/libcwcontext.so
adb -d install -r -t <apk-output>/mobile-study.apk
adb -d push <scratch>/rank.gguf <scratch>/verify.gguf <scratch>/context.json /sdcard/Android/data/dev.cravewise.mobilebench/files/
adb -d shell am start -n dev.cravewise.mobilebench/.MainActivity --es context combined
```

The lab offers embedding, reranker, verifier and combined searches. Each contextual stage loads only its own classifier and tears it down when finished. Pausing the app interrupts the active search. The `recordAcceptance` boolean launch extra records a requested test query, five IDs, timings and stage memory in the app-specific `acceptance.json`. Leave this option off for ordinary use.

For raw classifier observations, stage the executable, Android libraries, TSV inputs and `handset.sh` in `/data/local/tmp/cw-context-20261201`. Make the executable runnable, then invoke `adb -d shell sh /data/local/tmp/cw-context-20261201/handset.sh rank` (or `verify`). The second argument can name a prepared subset such as `rank-parity`. The monitor samples battery temperature, thermal severity and process memory. It interrupts the stage at 43 °C, at Android thermal status 3, or after one hour. Keep stage outputs from distinct runs separate and validate all expected input keys before combining them.

The CPU path is the default. The research executable also accepts `CW_CONTEXT_VULKAN=1` with a matching Vulkan backend placed next to it. It rejects unavailable Vulkan devices. Inspect llama.cpp’s offloaded layer count and the device identity before attributing any timing to GPU execution.

The Adreno test built the `ggml-vulkan` shared backend at the same llama.cpp revision using the NDK's CMake Android toolchain, arm64-v8a, API 28, Release, `GGML_BACKEND_DL=ON`, `GGML_VULKAN=ON` and the NDK's host `glslc`. The build used Khronos Vulkan-Headers revision `b5c8f996` and SPIRV-Headers revision `04f10f` for the C++ and SPIR-V headers. Use a short build path on Windows for the shader generator. Put the matching runtime and plugin in a separate device directory. Feed the same TSV recipes, bound the run to 180 seconds, and compare logits-derived scores as well as timing. The research APK uses the CPU path.

For unplugged measurements use `--ez batch true --ez contextPower true` at launch, unplug when instructed and reconnect after completion. The lab measures two minutes of screen-on idle, then runs the same four cravings in each contextual mode. Wait for the on-screen completion before pulling the run file. Thermal cutoffs apply, and the fixed phase order and coarse charge steps limit power attribution.

## Quality and stage comparisons

The [prospective protocol](protocol.md) specifies the 64-query paired comparison. The 15 guarded requests retain the frozen Ordinary ordering in the policy evaluation. The real classifiers score 392 pairs per stage on the other 49 requests. Scoring all eight with the verifier supports both six-card ablations. The served combined policy reads the reranker's leading six. The frozen source grades include explicit unknowns. AI grades measure source-based judgments and do not establish human satisfaction. [Historical full-depth implementation](../../app/services/craving_pipeline.py)

A supplementary compatibility control uses the original candidate expansion and full 80/20 depth on one deterministically selected historical request. It was added after the 0.6B broad results and the GPU timing probe, before running that wide control. `wide.py` selects the smallest SHA-256 of the fixed query ID salt without consulting ranks or grades, reproduces the original 80 eligible IDs, and selects the verifier’s 20 candidates using the new handset's own reranker scores. One historical query can establish working depth and measured cost, with limited evidence for overall quality.

```text
python -m research.mobile_context.trial collect <scratch> --output <scratch>/orders.json
python -m research.mobile_context.evaluate <scratch>/orders.json --grades research/mobile_context/grades.json --output <scratch>/metrics.json
python -m research.mobile_context.diagnostics <scratch>/orders.json <scratch>/metrics.json
python -m research.mobile_context.headroom
```

## Replay the captured handset checkpoint

From `backend`, run `python -m research.mobile_context.checkpoint`. It checks the archived phone measurements against the published tables, reconstructs the four fully observed contextual comparisons and calculates bounds from every graded six-card shortlist. The archive contains public recipe IDs, probabilities, timings, sensor readings and the typed test result. The two 4B scores from the incomplete fifth request are preserved and excluded from complete-query counts. The saved embedding-only battery file belongs to the previous milestone. [Results and outstanding measurements](../../../docs/research/on-device-contextual-results.md)
