# Android recipe assistant runtime

The app builds the five shared Java sources from `backend/research/phase3a` and packages `arm64.zip`, a 4.16 MB archive of 11 stripped ARM64 ELF files. It contains the `libcwanswer.so` PIE executable built from the shared `generate.cpp`, `libllama`, `libggml`, `libggml-base` and the CPU variants selected at runtime by ggml. The executable and backends need Android's extracted native-library directory. Gradle enables that installation mode for debug, profile and release and preserves the app's existing ABI selection. Android 11 or later in an ARM64 process is required for generation. Other devices can read the recipe and evidence.

The initial package preserves the ELF bytes from `CraveWise-Phase3C-debug.apk` (SHA-256 `8607d0012a8b108273fdbbf57a42e884e3821c06c8608594dfd35a66877e238b`). Each ELF's load segments are aligned for 16 KiB page sizes. Gradle verifies the archive and the LF-normalized generator source against `pins.properties`. Ordinary Flutter builds consume these repository inputs directly.

## Rebuild on Windows

Use Python 3.11 or later, Android NDK `28.2.13676358`, a clean [llama.cpp b8860 checkout](https://github.com/ggml-org/llama.cpp/tree/fd6ae4ca1cd5446442f6c2e5e73a2a4c9bc44993) at `fd6ae4ca1cd5446442f6c2e5e73a2a4c9bc44993` and the official [b8860 Android ARM64 archive](https://github.com/ggml-org/llama.cpp/releases/download/b8860/llama-b8860-bin-android-arm64.tar.gz) with SHA-256 `4d6b86525ed2c8ae88815793297599105a68b5cbcebef18e8dea1717e8921896`. From the CraveWise root, run the following with paths to those inputs.

```powershell
python scripts/prepare_recipe_runtime.py --llama-source $llamaCheckout --llama-archive $llamaArchive --ndk $ndk
python scripts/prepare_recipe_runtime.py --verify
```

The script uses the research compiler flags and strip command, verifies the ELF type, machine, interpreter and segment alignment, then replaces the archive and its pins. Keep `generate.cpp`, the archive, pins and notices together when refreshing the package. The setup compiles the launcher at Android API 28, while the production app enforces the Phase 3C Android 11 runtime floor.

The MIT license and Android NDK toolchain notices ship as app assets. The app downloads the [publisher's Qwen2.5-1.5B-Instruct Q4_K_M model at revision `91cad511`](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf) on request. Its Apache 2.0 license ships as an asset. The GGUF is 1,117,320,736 bytes and the app verifies SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e` before installation. The APK and repository archive contain no model weights.
