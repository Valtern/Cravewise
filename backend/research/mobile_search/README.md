# Qwen3 on Android

This directory builds a separate, offline Android research app. It accepts a public frozen index of 884 recipes and returns actual on-device rankings. The handset neither downloads the model nor contacts CraveWise. Candidate IDs in this experiment represent a single all-scope, unlimited-budget Phase 1 snapshot. The app does not resolve live pantry, pricing, restrictions, account state or catalog revisions. A production client would need the server-authorized set for the current request before promoting a card or paginating. The production app does not import this code.

## Pinned inputs

- Qwen3-Embedding-0.6B Q8_0, 639,150,592 bytes, SHA-256 `06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439`. The separate 4B verifier and a reranker were part of an earlier pipeline. [Qwen publisher artifact](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF/blob/370f27d7550e0def9b39c1f16d3fbaa13aa67728/Qwen3-Embedding-0.6B-Q8_0.gguf)
- llama.cpp build b8860, commit `fd6ae4ca1cd5446442f6c2e5e73a2a4c9bc44993`. The official Windows Vulkan archive hash is `a24dbb7547f1934cd71a2af3e0ea6184e9f3503ee10e8cae56eef931a5438106`. The official Android arm64 archive hash is `4d6b86525ed2c8ae88815793297599105a68b5cbcebef18e8dea1717e8921896`. Verify publisher checksums before running downloaded files. [Release](https://github.com/ggml-org/llama.cpp/releases/tag/b8860)
- The catalog revision is inherited from the [frozen source-choices study](../source_choices/protocol.md). Checked index SHA-256 on the laptop and phone was `1a84ba1c65db3879e526617d4ee975a12c71887e37f874ac693afab785af72ac`. Documents contain the title, ingredients and complete stored preparation text. Query prefix, last-token pooling, explicit EOS and normalization are in `prepare.py` and `search.cpp`. The on-device scorer checks dimensions, finite vectors, normalization and IDs before ranking. Ties use ascending ID.
- Physical test build used Android NDK 28.2.13676358, API 36 SDK, build tools 36.0.0, minimum API 28 and target 35. Original local debug APK SHA-256 was `3d09e17c333ae86a594ebd76aa35eb6fad60f3480256f54d2e4805f54b31f607`. A newly generated research signing key gives a different APK checksum. No production signing key is needed.

## Reproduce the physical test

Run the following commands from `backend` in the project environment. Supply local paths for the pinned downloads, Android SDK, JDK and NDK. The build scripts target the project’s Windows host. Keep large artifacts in a scratch directory. Use a fresh output directory for each phone. The app has its own package ID and declares no Internet permission.

```text
llama-server --model model.gguf --embedding --pooling last --host 127.0.0.1 --port 18761 -ngl 99 -c 8192 -b 4096 -ub 2048 -np 2 --no-warmup
python -m research.mobile_search.prepare <bundle>
python -m research.mobile_search.build_native <llama-source> <android-library-dir> <ndk> <scratch>/libcwsearch.so
python -m research.mobile_search.build_apk <sdk> <jdk> <ndk> <android-library-dir> <scratch>/libcwsearch.so <apk-output>
adb -s <device> install -t <apk-output>/mobile-study.apk
adb -s <device> shell am start -n dev.cravewise.mobilebench/.MainActivity
adb -s <device> shell mkdir -p /sdcard/Android/data/dev.cravewise.mobilebench/files
adb -s <device> push model.gguf <bundle>/index.bin <bundle>/names.tsv <bundle>/queries.tsv /sdcard/Android/data/dev.cravewise.mobilebench/files/
python -m research.mobile_search.capture <adb> <device> <observations>
python -m research.mobile_search.capture <adb> <device> <observations> --cold
```

Close the preparation server after indexing. The quality batch contains 304 fixed inputs. The cold batch explicitly restarts the native process for each of 20 requests. Draw latency ends in the result view’s `onDraw`; it includes on-device tokenization, model inference, scoring, sorting, IPC, validation and UI work. Only cold-native rows include loading. It excludes OS fresh boot, remote feasibility and network time. The phone had already read the model for checksum verification.

For battery testing, force-stop the isolated app, then launch with `--ez batch true --ez power true`. On the phone, unplug and leave the benchmark foreground until it says Finished. The Activity checks plugged state, waits 15 seconds, records 21 samples over four screen-on idle minutes, then 21 samples over four minutes with 20 real searches. It records charge in µAh, voltage, battery temperature and thermal status. Reconnect after completion and pull that run’s JSONL file as `power.jsonl`. `resources --collect <observations>` rebuilds aggregate measurements. The cold/warm, thermal and charge data apply to this device and workload. A short sequential power pair cannot establish long-term battery consumption. Closing or pausing the Activity terminates inference. Uninstalling only the research package removes its model.

## Reproduce evaluation

`quality.py` validates every displayed top-five pair against a blind label and emits paired request results. The primary counterfactual honors the existing server query guard: 15 restriction-guidance requests use Ordinary's ranking, and the remaining 49 use actual handset rankings. The isolated kernel also ran these 15 requests for performance; its raw ordering does not implement a safety policy. `phone-orders.json.gz` contains all 304 actual complete orders. `quality.json` keeps the old sparse teacher and known-origin cohorts distinct from the broader card judgments.

```text
python -m research.mobile_search.quality
python -m research.mobile_search.resources
python -m research.mobile_search.blind <bundle> <empty-grading-dir>
```

For independent reassessment, apply the existing [source-only grading rubric](../source_choices/grading.txt) to the shuffled, opaque cards. Six Terra xhigh CLI reviews graded novel host-screened cards and masked repeats. A supplemental blinded review covered novel handset top-five entries. `blind-grades.json` preserves the new grades, reasons and repeated-card outcomes. `decisive-audit.json` records an independent Sol xhigh review of the first counted card for each affected request/metric/direction against Ordinary, deduplicated. Each displayed result pool has full primary label coverage, including explicit unknowns.

The [report](../../../docs/research/on-device-qwen-results.md) records the decision, sources and limitations.
