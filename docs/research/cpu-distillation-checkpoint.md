# Paused checkpoint: CPU retrieval student

Resumed on 22 October 2026. The real A100 experiment is complete and its runtime
is terminated, with server-confirmed zero assignments/usage. Both students are
trained; neither earns promotion. See [the final results](cpu-distillation-results.md)
and the research package for current artifacts. The original pause record below
is retained as history; do not restart its old drafting or GPU steps blindly.

Saved on 22 October 2026 at the owner's explicit pause request. Resume this
milestone only after the owner asks to continue. Do not start background drafting,
training, GPU allocation or deployment while paused.

## Repository and scope

- Branch: `experimental`; base HEAD `05393f4c00a7ac6f9d1780b94352050dbbe97aad`.
- Continue existing [PR #40](https://github.com/Valtern/Cravewise/pull/40).
  This newer milestone does **not** authorize automatic merging.
- The new research files are saved locally and remain uncommitted at this pause.
  No new push, merge, release or deployment was performed.
- The Camber Student GPU job refusal (code 1005) remains unresolved. Do not resume
  Camber work as part of this experiment.
- Follow [the frozen protocol](cpu-distillation-protocol.md). Keep the production
  MiniLM model, Phase 1 behavior, live study arms and historical research intact.

## Compute stopped

The local Antigravity drafting controller was interrupted. A subsequent process
inspection found no matching CPU-distillation controller or paused-conversation
process. No Colab runtime was allocated for this milestone and no teacher
inference or student training has run.

The final WSL CLI checks returned:

```text
No active sessions found on server.
Current balance: 321.33 compute units
Usage rate: 0.00/hr
Active assignments: 0
```

Use the existing WSL Ubuntu CLI with `--auth oauth2`; the native Windows CLI fails
on `termios`. The owner requires **Colab A100** for heavy computation and verified
session termination afterward. Do not silently substitute another GPU or train
locally. No compute watchdog/orchestrator has been implemented yet.

## Preserved work

Work in progress, with no trained checkpoint or measured retrieval gain:

- `backend/research/cpu_distillation/`: public-data preparation, bounded AGY
  drafting, dataset freeze, actual Qwen teacher capture, MiniLM bi-encoder and
  four-class reranker training, ONNX export and CPU profiling scaffolding.
- `backend/tests/test_cpu_distillation.py`: ten synthetic invariant tests.
- `docs/research/cpu-distillation-protocol.md`: pre-labeling research protocol,
  data boundaries, model choices, evaluation and compute-closure requirements.

Ignored local public artifacts are under
`study/.sites-runtime/distillation/public/`:

- Frozen source evidence: 884 eligible recipes; 48 training, eight validation and
  sixteen test anchor groups, with three planned requests per group.
- `documents.json.gz`, `seeds.json`, `source-freeze.json`.
- `drafts/batch-00/validated.json` and `batch-01/validated.json`: 24 valid drafts
  each, 48 total. Preserve the original observations.
- Batch 02 timed out with an empty response despite a `SUCCESS` envelope. Its
  interrupted `recovered-observation.txt` is zero bytes. No valid batch 02 result
  exists. Do not treat either file as completed data or blindly restart all batches.
- Final combined drafts, finalized splits/payload, teacher labels, model weights,
  evaluation outputs and ONNX exports have not been produced.

Only public Unlicense recipe evidence was sent to AGY using
`gemini-3.8-flash-high` with normal permissions. No participant data was sent.
The cached original CLI conversation identifier is available in batch 02's local
observation if a supported bounded recovery is appropriate after resuming.

Protected human exports remain outside the repository in the owner/SYSTEM-only
scratch directory recorded by the ignored local checkpoint manifest. The read-only
snapshot has 23 valid submitted pairs, 293 explicit grades and 300 exposures;
four anonymous key records are not proof of four distinct people. Original seven
search payloads remain unchanged. **Use zero human records for fitting and never
upload them to AGY or Colab**, including the single opted-in record. Withdrawals
and retention must be rechecked before later diagnostic reuse.

## Verification at pause

- Ten focused tests passed; Ruff lint passed.
- Ruff formatting check found one pending file: `generate.py` (the recovery
  block). Formatting was left pending when pausing.
- Tests emitted an existing Starlette/httpx deprecation warning and a Windows
  console-destructor warning after success; process exit code was zero.
- Full backend/Flutter checks, CI, GPU execution, numerical export equivalence,
  end-to-end retrieval evaluation and CPU feasibility remain unverified for this
  milestone. Synthetic tests do not validate retrieval quality.
- The external Word log is unchanged: 72 prior pages / 822 paragraphs. Append the
  actual milestone results only after completion, preserving those pages.

## Resume sequence

1. Read the original CPU-student attachment and protocol; inspect `git status`
   and local checkpoint hashes before changing files. Stay on `experimental`.
2. Review the WIP modules. Finish public drafting with bounded supported recovery
   or a documented failed-batch repair, preserving both original observations and
   the 48 validated drafts. Do not repeatedly poll/relaunch a stuck task.
3. Finalize and inspect leakage checks/splits before labeling. Review the consumed
   query file schemas. Train/validation commands must read only train/validation
   queries and verify complete teacher artifacts and matching provenance hashes.
4. Build an explicit public-only Colab bundle and implement tested maximum-runtime,
   idle and outer-finally termination protection **before** allocating one A100.
   Check actual GPU identity, record allowance, and use the planned 45-minute cap.
5. Capture real frozen-Qwen scores/distributions; download and audit a deterministic
   factual sample before fitting. Train A (MarginMSE bi-encoder) and B (KL reranker),
   select by validation only, and freeze hashes before accessing test outcomes.
6. Validate ONNX/quantization against Torch on validation. Implement evaluation and
   baseline profiling; measure **combined** MiniLM plus reranker RAM/latency for B
   (current profiling covers only the reranker). Test actual padding behavior.
7. Evaluate complete eligible permutations and honest top-five usefulness,
   multi-condition satisfaction, regressions, and CPU feasibility. Keep teacher
   agreement, synthetic source audits and historical human evidence distinct.
8. Download/check outputs, release Colab immediately, verify zero server-side
   assignments and zero usage rate on every exit path. Finish required tests,
   documentation, Word preservation checks and PR #40 updates. Leave merging to
   the owner under the newer CPU-student instruction.

Focused checks from `backend/` (no GPU allocation):

```powershell
& './.venv/Scripts/python.exe' -m pytest tests/test_cpu_distillation.py -q
& './.venv/Scripts/python.exe' -m ruff check research/cpu_distillation tests/test_cpu_distillation.py
& './.venv/Scripts/python.exe' -m ruff format --check research/cpu_distillation tests/test_cpu_distillation.py
```

Do not run the generator as the first resume command: its interrupted cached
recovery file needs explicit inspection/repair first.
