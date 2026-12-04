# Android recipe assistant runtime

The app builds the five shared Java sources from `backend/research/phase3a` and packages `arm64.zip`, a 4.16 MB archive of 11 stripped ARM64 ELF files. It contains the `libcwanswer.so` PIE executable built from the shared `generate.cpp`, `libllama`, `libggml`, `libggml-base` and the CPU variants selected at runtime by ggml. The executable and backends need Android's extracted native-library directory. Gradle enables that installation mode for debug, profile and release and preserves the app's existing ABI selection. Android 11 or later in an ARM64 process is required for generation. Other devices can read the recipe and evidence.

Phase 3D.1 rebuilds `libcwanswer.so` and preserves the ten library ELFs byte for byte from the initial package. Each ELF's load segments are aligned for 16 KiB page sizes. Gradle verifies the archive and the LF-normalized generator source against `pins.properties`. Ordinary Flutter builds consume these repository inputs directly.

## Turn protocol

The trusted application selects grounded recipe answers, general cooking advice, or conversation. Grounded generation uses the original citation grammar. Advice and conversation generate short plain-text replies. The Java layer checks the result and assigns its provenance before Flutter displays it.

Each session starts with a length-prefixed recipe title. For each turn, the low byte of a big-endian 32-bit header gives the history count (0–4). The upper bits select grounded (0), advice (1) or conversation (2). Each history entry carries question and answer frames. Open modes then read an optional reference frame followed by the current question. Grounded turns read only the current question after history. Chat-role tokens come exclusively from the launcher.

Grounded turns reserve 128 output tokens in the 2,304-token context. Open turns have a 1,024-token budget with up to 96 output tokens for advice or 48 for conversation. The current question takes priority over optional references and the newest complete history pairs that fit. At the output limit the launcher can return the last complete sentence.

## Rebuild on Windows

Use Python 3.11, Android NDK `28.2.13676358`, the llama.cpp source at revision `fd6ae4ca1cd5446442f6c2e5e73a2a4c9bc44993`, and the official b8860 Android ARM64 archive. The script accepts a clean checkout or the source archive pinned to SHA-256 `8d8e74c7752af771167d756cbbf501f6c9ba016f050c497d0f3d012fb67389dd`. The Android archive is pinned to SHA-256 `4d6b86525ed2c8ae88815793297599105a68b5cbcebef18e8dea1717e8921896`. [llama.cpp b8860 source](https://github.com/ggml-org/llama.cpp/tree/fd6ae4ca1cd5446442f6c2e5e73a2a4c9bc44993), [b8860 Android ARM64 archive](https://github.com/ggml-org/llama.cpp/releases/download/b8860/llama-b8860-bin-android-arm64.tar.gz).

From the CraveWise root, the local Phase 3D reproduction materials can rebuild the package offline. Point `TMP` and `TEMP` at a writable build directory in a restricted workspace.

```powershell
$repro = 'build/phase3d/work/native-repro'
$ndk = "$env:LOCALAPPDATA/Android/sdk/ndk/28.2.13676358"
py -3.11 scripts/prepare_recipe_runtime.py --llama-source "$repro/source.tar.gz" `
    --llama-archive "$repro/llama-b8860-bin-android-arm64.tar.gz" --ndk $ndk
py -3.11 scripts/prepare_recipe_runtime.py --verify
```

The script uses the research compiler flags and strip command, verifies the ELF type, machine, interpreter and segment alignment, then replaces the archive and its pins. Keep `generate.cpp`, the archive, pins and notices together when refreshing the package. The setup compiles the launcher at Android API 28, while the production app enforces the Phase 3C Android 11 runtime floor.

The MIT license and Android NDK toolchain notices ship as app assets. The app downloads the [publisher's Qwen2.5-1.5B-Instruct Q4_K_M model at revision `91cad511`](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf) on request. Its Apache 2.0 license ships as an asset. The GGUF is 1,117,320,736 bytes and the app verifies SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e` before installation. The APK and repository archive contain no model weights.

## Phase 3E protocol, 4 December 2026

The ARM64 executable still loads the publisher’s pinned Q4_K_M file. The Java caller and executable use the turn header to specify recipe facts, general cooking advice or conversation. General answers can request English, Traditional Chinese or Simplified Chinese. Instructions come from the executable. Recipe excerpts, questions and previously displayed context are separate, bounded data fields. The grounded path still checks source identifiers and the Java caller serves original quantities, catalog constraints and safety guidance directly. The archived research code and its compiler inputs are available at `ff5896f`.
