# Offline CPU student experiment

This research package does not change serving or the blinded study. Read
`docs/research/cpu-distillation-protocol.md` before running it. Human exports are
not accepted as training inputs. The owner requires Google Colab **A100** for
teacher inference and fitting; native Windows Colab CLI is incompatible.

From `backend/`, the preparation sequence is:

```powershell
python -m research.cpu_distillation.data prepare --directory ../study/.sites-runtime/distillation/public
python -m research.cpu_distillation.generate --directory ../study/.sites-runtime/distillation/public
python -m research.cpu_distillation.freeze --directory ../study/.sites-runtime/distillation/public
python -m research.cpu_distillation.bundle --public ../study/.sites-runtime/distillation/public --output ../study/.sites-runtime/distillation/public-bundle.zip
```

Preparation requires the existing pinned production ONNX model, frozen semantic
index and `SEMANTIC_VERIFIER_ENABLED=false`. Do not overwrite frozen observations
or rerun an interrupted drafting batch without inspecting its retained output.

After tests and allowlist inspection, use WSL Ubuntu with the installed
`$HOME/.local/bin/colab --auth oauth2`. Keep `lease.sh` running in a controlled
terminal; it allocates the explicitly named A100 session and traps exit to stop
it. Upload only `public-bundle.zip` to `/content/cravewise-public.zip`, then execute
`colab_bootstrap.py` with `CRAVEWISE_BUNDLE_SHA256` set to its verified hash.
Bootstrap checks GPU identity and public runtime-release capability, installs
pinned dependencies, and starts a separate maximum/idle guard.

Execute `colab_stage.py` with `CRAVEWISE_STAGE=provision`, then `teacher`.
Download the real `public/teacher-trainval.json.gz`, audit a deterministic sample
against source evidence, and upload `public/training-audit.json` containing the
audited decisions and explicit `excluded` query/recipe pairs. Then run `fit`;
validation selects checkpoints, verifies exports and freezes hashes before test
access. Run `evaluate` once and `pack` to save complete rankings, raw labels,
selected weights and CPU exports. Every stage has a subprocess timeout bounded
by the remaining lease. No generic terminal commands or participant input enter
the stage dispatcher.

Download `/content/cravewise-results.zip` and the result manifest, verify all
hashes, then send `quit` to the local lease immediately. On error, interruption or
pause, stop the named session immediately. Always run `colab sessions` and
`colab usage` afterward; verify no assignments and a zero usage rate. The remote
guard is a fallback, never a reason to leave an idle allocation running.

For CPU measurement, launch a fresh backend Python process per candidate using
`python -m research.cpu_distillation.cpu --directory <model> --kind bi|cross|baseline
--payload <payload.json.gz> --output <report.json>`. Cross and baseline require
`--baseline-dir <pinned-production-model-directory>`. This includes retained
baseline inference/RAM for the reranker; it measures scoring/ordering over frozen
candidates, not a complete hosted API request. Large checkpoints and protected
data must stay ignored and outside Git.

Published results are a negative experiment; see
`docs/research/cpu-distillation-results.md`. Run
`python -m research.cpu_distillation.reproduce` to verify artifact hashes, fitting
boundaries, complete Phase 1 permutations and all stored metrics. Counts match
exactly; floating metrics use absolute tolerance 1e-12 for Windows/Linux libm
roundoff (observed maximum 3.33e-16). Restore the frozen public inputs into a new
ignored directory with `python -m research.cpu_distillation.reproduce --restore
<empty-directory>`. No network or GPU is used by either operation.

The real campaign downloaded selected files individually through the supported
CLI and checked every model hash before shutdown. The optional pack stage is a
convenience for later runs. A failed export may be repaired with stage `export`
without rerunning fitting. The original per-tensor QUInt8 MatMul/Gather attempt
failed validation. The accepted policy uses per-channel QInt8 MatMul and retains
float32 embedding tables; all numerical gates remain unchanged.

The `search` module is a local CPU prototype for real constraints JSON. It calls
the unchanged Phase 1 engine first and never initializes a student for guarded
or empty results. Candidate A uses a checksummed precomputed vector index saved
during evaluation; B reranks only eligible baseline candidates. For example:
`python -m research.cpu_distillation.search --directory <bi-model> --kind bi
--payload <payload.json.gz> --request <local-constraints.json>`. No local request
is uploaded and this CLI does not register or change a hosted study arm.
