# Ask Tony culinary model review

The review build of CraveWise accepts one locally selected culinary model. The ordinary download installs the Phase 3D.1 publisher model. Both run entirely inside the Android app. The smaller Q3 experiment is recorded here for comparison.

## Try the selected model

Use the ARM64 debug APK and `culinary-Q4_K_M.gguf`. In CraveWise settings, remove any installed cooking model, tap **Import review model file. 986 MB**, and choose the file in Android Downloads. The app verifies its length and SHA-256 while copying it into private storage. You can delete the source file after the panel confirms installation. The release build offers the publisher download. To return to it in the review build, remove the culinary model and choose **Download 1.12 GB**.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Selected culinary Q4_K_M | 986,005,312 | `2cd29ea31c2e3b28962f0a5c65cd8c315c3d59fdd562193e026608e94000f51f` |
| Rejected culinary Q3_K_M | 826,918,720 | `684d2cc7600a8a9556d8cbdc314f25482f6d657994857eb6d41b10ee47b4781f` |
| Phase 3D.1 publisher Q4_K_M | 1,117,320,736 | `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e` |

## Reproduce the weights

1. Obtain the publisher's original BF16 checkpoint, configuration, tokenizer files and license. The builder checks each file against the reviewed digest. Use the pinned [Qwen2.5-1.5B-Instruct revision](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct/tree/989aa7980e4cf806f80c7fef2b1adb7bc71aa306).
2. Use Python 3.11 with CUDA-enabled PyTorch, Transformers, safetensors, NumPy, the converter's GGUF Python package and sentencepiece. The measured run used PyTorch 2.11.0+cu128, Transformers 5.10.2 and sentencepiece 0.2.1 on an RTX 4080 Laptop GPU. Stage the source converter and the CUDA 12.4 tools from the same [llama.cpp b8860 release](https://github.com/ggml-org/llama.cpp/releases/tag/b8860).
3. Run the following command from the repository root. Supply a fresh output directory with room for the merged weights and intermediate GGUF. The input and intermediate weights each occupy about 3.1 GB. No training or inference service is involved.

```text
python backend/research/phase3d2/build_candidate.py --original PATH_TO_CHECKPOINT --converter PATH_TO/convert_hf_to_gguf.py --llama-bin PATH_TO_LLAMA_TOOLS --out build/phase3d2/rebuilt
```

The trainer screens interior blocks for removal, fits rank-8 query and value adapters with the local BF16 teacher and merges them before quantization. The training set has 17 original dialogues, with supervision on the final assistant reply. The importance matrix covers 19 chunks of 256 tokens. Both candidates use Q6_K tied embeddings, Q4_K attention keys and Q5_K values. To reproduce the Q3 comparison from an existing build, reuse its BF16 GGUF and importance matrix with the same quantizer flags and change only the final preset to Q3_K_M. GPU or toolchain differences can affect bytes. A rebuilt file must match the review pin to be accepted by the app. Retain the upstream license with any copy of the weights.

## Reproduce the comparison

The eight questions in `questions.json` were kept separate from training. On Windows, stage the b8860 CPU DLLs and llama-server executable under `build/phase3d2/assets/cpu`. The executable is used only to read its version. Put Maven artifact `com.vaadin.external.google:android-json:0.0.20131108.vaadin1` at `build/phase3d2/assets/android-json.jar`. The runner verifies its digest. With Visual Studio C++ Build Tools, Windows SDK, a JDK supporting Java 17 and the b8860 source tree, run the following for each model in turn.

```text
python backend/research/phase3d2/compare.py --label review --model PATH_TO_MODEL.gguf --llama-source PATH_TO_B8860_SOURCE
```

The runner builds the app's Java evidence and verification code with the native generator. Windows-specific changes cover process startup, I/O and memory accounting. The separate raw Mandarin diagnostic can disable the output grammar and never supplies a displayed answer. For the original three-way comparison use the Phase 3D.1 versions of RecipeChat and RecipePassages from `0d8aded`. Running current sources includes the sequence-retrieval correction. Host and Galaxy answers, timings, checksums and fixed-work CPU speeds are in [observations.json](observations.json). Interpretation and handset results are in the [development record](../../../docs/on-device-assistant.md#phase-3d2-culinary-model-specialization-4-december-2026).

## Phase 3E archive, 4 December 2026

The integrated app now offers only the Phase 3D.1 publisher download. An upgrade removes the retired culinary preview from private storage. The weights, evaluation scripts, questions and observations from this experiment can be identified by their recorded checksums and paths. To reproduce the original application import and comparisons, use commit `ff5896f`. No new compression experiment was run for Phase 3E.
