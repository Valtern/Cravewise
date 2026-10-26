# Offline CPU distillation protocol

22 October 2026, recorded before teacher labeling or student fitting. Continue
PR #40 on experimental; do not merge this milestone automatically. Camber's real
code-1005 refusal remains unresolved. No Camber, Railway, Neon, production model,
study arm, consent screen or hosted database change belongs to this experiment.

## Evidence and consent

The read-only latest manifest contains 23 ready searches, 23 structurally valid
submitted pairs, 293 explicit grades and 300 delivered exposures. Four anonymous
key records contribute 1, 1, 6 and 15 searches; these are not independently verified
people. Three records have training_consent=0 and one has training_consent=1.
Two withdrawal markers are retained. The original seven payloads remain present
and unchanged. Original response hashes, a closing manifest and an identical
analysis copy are retained in owner/SYSTEM-only local storage. Acquisition is a
bounded window, not an atomic database snapshot. Recheck withdrawals/90-day
retention before reuse. **Zero participant queries, grades, notes or selections
will be used for fitting or sent to Colab, Antigravity or another provider.**
These records remain consumed diagnostics; no student human-quality claim follows.

## Data generation and split

Use the unchanged public frozen 888-record catalog and its authoritative Phase 1
eligibility; unrestricted study scope has 884 candidates. Training evidence is
limited to the existing Based Cooking and HowToCook records whose pinned source
repositories publish the Unlicense. Retain source URLs, credits, original source
identities, exact evidence and hashes. All-catalog evaluation retains the existing
source policies/credits. No images or new recipe content is acquired.

Group equal normalized dish titles, near titles and highly overlapping method
evidence before assigning deterministic recipe-group splits (seed 20261022).
No group or source recipe may cross training/validation/test. Training negatives
also exclude validation/test groups; validation candidates exclude test groups.
Natural paraphrases share their anchor group. Plan 48 training, eight validation
and sixteen test groups, with three requests per group. Eight test groups target
predeclared form/temperature/sauce/method failures; eight are hash sampled. This is
a modest synthetic stress/sample mixture, not a population food benchmark.

Antigravity gemini-3.8-flash-high may draft source-grounded queries from public
evidence only. Require exact supporting quotes and diverse straightforward,
relational, comparative and counterfactual cravings. A counterfactual query is not
a fabricated positive: no anchor receives a positive label by construction.
Use disjoint drafting-style families by split and reject duplicate/near-duplicate
requests and shared long phrasing before teacher inference. Keep all variants of
an intent in one split. Compare against consumed public query files for novelty;
do not reuse the old held-out confirmation or human requests as a new test set.
Document generation exclusions/repairs without looking at model outcomes.
This reduces recipe/paraphrase/template leakage; generic culinary vocabulary and
unknown pretraining contamination remain limitations.

## Teacher and fitting

Use the frozen source-verified-top20-v1 pipeline: pinned Qwen3 0.6B coarse model,
Qwen3 4B verifier, fp16/SDPA and TF32 disabled. Record actual coarse scores and
all four A/B/C/D next-token probabilities. Their expected-grade ordering is an
uncalibrated priority, never an invented satisfaction confidence. Retain uncertain
class distributions. Besides the verified head, label baseline hard negatives,
the source anchor and deterministic ordinary negatives with the same verifier.
Preserve source quotes, teacher distributions, hashes, generation and candidate
provenance for every example. Audit a deterministic training sample for factual
contradictions before fitting; keep raw labels and separately record exclusions.
The primary AI source audit preselects 24 distinct training recipe groups without
reading teacher predictions: eight requests per drafting style, 12 source anchors
and 12 baseline hard candidates. Grades and exact source quotes are locked before
joining teacher distributions. Review class disagreements of two or more ordinal
steps for exclusion; retain adjacent-class ambiguity and every raw observation.
This deliberately mixed audit is not a population error-rate estimate or human
validation. No test judgments enter this audit or fitting.

Candidate A initializes the exact production all-MiniLM-L6-v2 checkpoint, mean
pooling/normalization, 256 tokens, and fits teacher expected-grade score differences
with MarginMSE. Candidate B keeps production retrieval frozen and trains the same
compact six-layer MiniLM encoder plus a four-class cross-encoder head, matching
actual teacher distributions with KL divergence; 384-token query/evidence pairs,
rerank at most 50 eligible IDs and preserve the remaining baseline tail.
No external hosted LLM or recipe generation substitutes for the Qwen teacher.

Freeze seed 20261022, AdamW learning rate 2e-5, weight decay 0.01, gradient norm 1,
batch eight, four epochs per candidate, and deterministic data order. Select each
checkpoint by frozen validation loss only. Record all loss curves, seeds, source
hashes, elapsed time, memory, model files and checkpoint hashes. Run an identical
seed/update smoke reproduction. Large checkpoints remain ignored local artifacts.
Do not tune on test outcomes or repeat testing under the same held-out claim.

Before any fitting, also declare an untrained float32 MiniLM control to separate
learning from the production quantized-runtime difference. Export selected A and B
to ONNX and dynamic uint8 MatMul/Gather quantization for practical CPU measurements.
Keep float32 A as a diagnostic alongside its quantized serving candidate. Check
export/quantization errors on validation only before accessing test outputs;
retain the same fixed quantization policy rather than selecting on held-out gains.
Before held-out access, require float32 ONNX maximum absolute export error at
most 1e-4 on all validation requests with varied padding lengths. Quantized
bi-encoder validation vectors must have cosine at least 0.98 against float32;
the reranker's expected-grade error must be at most 0.1. These are export
integrity gates, not evidence of recommendation quality.

Validation-only export repair on 22 October: the original per-tensor QUInt8
MatMul/Gather export failed the unchanged 0.98 cosine gate (minimum 0.8694,
mean 0.9203 over 48 validation inputs). Preserve that attempt and use per-channel
QInt8 MatMul with reduced range and float32 embedding tables for all models.
This changes export representation only, with no refitting or held-out outcomes
accessed. The same strict numerical gates still apply before test access.
Baseline/A retain the production semantic representation; B and Qwen receive the
existing source-verifier evidence representation. These use identical frozen
sources but different declared context caps, not invented culinary attributes.

## Evaluation and promotion

After checkpoint selection is frozen, run production MiniLM, student A, frozen
MiniLM plus student B and the frozen Qwen reference on identical full Phase 1
sets for test requests. Preserve complete permutations. Grade the pooled top fives
and a deterministic ordinary-negative sample with Qwen; retain every raw score.
Report teacher agreement separately from a blinded primary AI source-evidence
audit, and from the historical human judgments. Neither AI assessment is independent
human confirmation. Audit difficult serving-temperature, noodles, sauce attachment,
method, negation/comparison and mixed-language cases, including regressions.

Report useful P@5 (A/B), complete P@5 (A), nDCG@5 with graded gains, coverage and
uncertainty. Do not treat unjudged candidates as irrelevant. Pooled nDCG is relative
to the judged pool, not a catalog-wide ideal. Use query-group denominators and
show stress versus sampled results. Human selected-match success is reported only
where actual original selections exist; no new student human metric is fabricated.

Measure actual CPU cold start, warm latency, peak process RAM and serialized model
size, including the retained baseline for B. Preserve hard constraints, empty-pantry
behavior, guards, deterministic ties and complete eligible membership. Quantization
is a separately measured candidate if performed, not assumed equivalent. A large
PyTorch process must not be described as fitting Railway's constrained CPU runtime
without measurement. Production MiniLM stays immutable/default unless a separately
authorized promotion clears credible relevance, regressions and feasibility gates.

## Compute and closure

The owner subsequently directed all heavy teacher/training computation to the
existing **Google Colab CLI on A100**. Do not train locally or revisit Camber.
Prepare and inspect an explicit allowlisted bundle; never upload .env, DPAPI
configuration, participant exports, keys, repository credentials or unrelated files.
Use the working WSL CLI/OAuth path. Check actual GPU identity before inference.
Limit the initial campaign to 45 minutes; record duration and compute-unit balance.
Use an outer try/finally stop, a remote maximum-lifetime release safeguard and a
short post-compute download grace period. No keep-alive or persistent serving.
Download/check results before normal shutdown; verify server-side assignments are
zero and usage rate 0.00/hr afterward, including failure/interruption cleanup.
The local lease also traps exit/interrupt and invokes the supported CLI stop
command. The kernel uses the public runtime.unassign function with a separate
maximum-lifetime timer and a ten-minute idle release. These are layered
application controls, not a claim of a provider billing guarantee. Confirm the
release service exists before heavy work and inspect actual final assignments.

Run offline integrity/reproducibility/Phase 1 tests, full backend/Flutter CI,
Ruff and Android safety checks. Update PR #40 without merging; preserve all prior
research and the failed Camber record. Append a verified milestone to the external
Word log while preserving its existing 72 pages and 822 prior paragraphs.

Primary method/source references:

- [Sentence Transformers distillation losses](https://sbert.net/docs/sentence_transformer/loss_overview.html#distillation)
- [MiniLM model card and pooling](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
- [Based Cooking pinned Unlicense](https://github.com/LukeSmithxyz/based.cooking/blob/9d4a31a040eedd61e4fb608cb0c114ff9a7c4dd2/LICENSE.md)
- [HowToCook pinned Unlicense](https://github.com/Anduin2017/HowToCook/blob/3dfa950f6daf0a5b311fc46619f1b559bac980c4/LICENSE)
- [Colab runtime release implementation](https://github.com/googlecolab/colabtools/blob/main/google/colab/runtime.py)
