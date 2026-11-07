# One trained token late interaction round

Decision: retain Ordinary MiniLM; do not deploy this candidate. Read the
[results report](../../../docs/research/retrieval-recovery-2026-11-07.md) and
[frozen protocol](protocol.md). One candidate, one quality round, no correction
or further tuning. This directory is offline research under PR #42.

`results.json.gz` saves all 73 complete 884-ID rankings, original Ordinary and
current NLI comparators, token scores and measured timings. `analysis.json`
contains missing-label bounds and frozen controls. `frozen.json` records the
pre-score implementation/input hashes; its `quality_scores_observed: false`
describes that freeze point, not the final state of the experiment.

`audit-public.json` contains public-source recipe text and synthetic cravings.
`audit-private-mapping.json` records the withheld system identities; it contains
no participant/customer data and was never sent to AGY. The committed primary
audit predates inspection of AGY's response. Both are AI audits, not human gold.
Raw research/audit responses, exact quotes, disagreements and provenance are
preserved. `latency-verification.json` and `android-delivery.json` document the
separate focused main deployment; no candidate model was deployed.

## Reproduce saved results without a model or live services

From `backend`, use its existing Python environment:

```powershell
.venv\Scripts\python.exe -m research.token_late.verify
.venv\Scripts\python.exe -m pytest -q tests/test_token_late_research.py
```

Verification reproduces diagnostics, complete order reconstruction from saved
scores, source controls and blind audit selection without new inference. Text
input hashes accept the original LF/CRLF serialization; gzip inputs are exact.
The model index is deliberately not committed (44 MB); `index-manifest.json`
records its source hashes, model revision, build costs and original file hash.

## Rebuild the pinned prototype for inspection

This is a reproduction instruction, not authorization for another tuning round.
Use ONNX Runtime 1.23.2, tokenizers .22.2 and NumPy from the existing backend.
Download `model.onnx` and `tokenizer.json` from the pinned public model revision
`answerdotai/answerai-colbert-small-v1/934fa8bb4ce2284f4c2baa232d81aca4d076fa5e`
into an external local `MODEL_DIR`; `encoder.py` rejects changed checksums. No
remote Python model code is executed. No torch, GPU, training or hosted inference
is required. Allocate a few minutes for the one-time CPU index build.

```powershell
$env:OPENBLAS_NUM_THREADS = '2'
.venv\Scripts\python.exe -m research.token_late.experiment build --model MODEL_DIR --index INDEX.npz
.venv\Scripts\python.exe -m research.token_late.experiment run --model MODEL_DIR --index INDEX.npz --output reproduction.json.gz
```

Original build/results are frozen; never overwrite them with new runs or update
labels to improve a score. A rebuilt NPZ container may have different ZIP metadata;
compare vector content and source manifests, not just its container checksum.
Measured latency varies by hardware; saved rankings and diagnostics are the
reproducible research claims. The code is not a serving feature or hidden fallback.
