# CPU retrieval student results

22 October 2026. **Retain production MiniLM.** Two real trained CPU students
failed the promotion gate. The encoder tied baseline useful P@5 and lost some
complete matches; the reranker substantially regressed. Working CPU inference,
selected checkpoints, raw teacher distributions, frozen data, source audits and
resource measurements are preserved. This rejects this small distillation setup,
not every possible learned CPU retriever. The retrieval problem remains unresolved.

No production model, Flutter behavior, Phase 1 rule, live study arm, account
feature, pricing data or provider configuration was changed. Continue PR #40 on
`experimental`; do not merge automatically. Camber's earlier Student-plan job
refusal remains a failed migration, not a successful cloud rollout.

## Comparison

The single held-out pass uses 48 synthetic requests from 16 recipe groups and
the same 884 unrestricted, all-scope Phase 1 candidates. Qwen supplies 1,726 real
four-class judgments over the pooled top fives, its verified head and ordinary
samples. These are **teacher-agreement results, not human satisfaction estimates**.

| Frozen candidate | Useful P@5 A/B | Complete P@5 A | Pooled nDCG@5 |
| --- | ---: | ---: | ---: |
| Production MiniLM | 20.00% | 10.00% | 0.6892 |
| Student A hybrid int8 encoder | 20.00% | 9.58% | 0.6743 |
| Student A float32 diagnostic | 19.58% | 9.58% | 0.6869 |
| Untrained float32 MiniLM control | 20.42% | 10.00% | 0.6904 |
| Student B hybrid int8 reranker | 7.92% | 2.50% | 0.4157 |
| Frozen Qwen reference | 31.67% | 10.42% | 0.9637 |

Each row has 240 top-five exposures. MiniLM/A/B have 48/48/19 useful exposures
and 24/23/6 complete exposures. The 5,000-resample recipe-group bootstrap gives
A a useful-P@5 difference of 0.00 percentage points, 95% interval -2.92 to +2.92;
B -12.08 points, interval -17.08 to -7.08. These intervals describe this synthetic
mixture under the same AI judge. Sixteen recipe groups are not 48 independent
food samples. Qwen's advantage under its own grader is partly by construction.

Eight groups target previously identified failures; eight were hash sampled.
A improves teacher-graded useful P@5 from 22.50% to 24.17% on the stress half,
but falls from 17.50% to 15.83% on the sampled half. This is not a generalization
gain. The stress half is diagnostic, not independent confirmation of previously
consumed research. Sixteen requests are counterfactual; ten requests have no
useful recipe in the judged pool. This does not prove none exists in the catalog.

Unjudged recipes are never assigned irrelevance. nDCG uses gains 7/3/1/0 and an
ideal drawn only from the judged pool. Related C recipes still earn nDCG gain;
a high nDCG therefore does not establish complete-craving satisfaction.

## Data and fitting

The unchanged 888-record public snapshot yields 884 eligible candidates. Recipe
groups join normalized title variants, near titles and highly overlapping source
evidence before deterministic splitting with seed 20261022. Training negatives
also exclude validation/test groups. Disjoint drafting-style families, exact
source quotes, duplicate/long-phrase checks and comparison against 223 consumed
public query entries precede labeling. All 216 drafts passed the frozen guards:
144 training requests/48 groups, 24 validation/8 groups, 48 test/16 groups.

These are recipe-evidence and request-group exclusions, not a claim that entire
food families or unknown foundation-model pretraining are disjoint. Heuristic
novelty checks cannot prove all semantic paraphrases absent. Test anchors are from
the same two source collections used for training, so unseen-source transfer is
not established.

Training evidence comes only from the pinned Unlicense Based Cooking/HowToCook
records: 148 permissible training candidate recipes. Gemini 3.8 Flash High drafted
public source-grounded cravings; source anchors were never automatically labeled
positive. The teacher sees original source evidence, not inferred culinary claims.
There are 4,250 actual train/validation judgments. A 24-case primary AI audit was
selected without seeing predictions, across 24 training groups, 12 anchors and
12 hard candidates. One clear mismatch was excluded: a prepared fajita meal
received B for a request for a different dry spice mix. All raw probabilities
remain intact. Adjacent-class disagreements were retained as soft supervision.

After exclusion, training has **3,633 soft-labeled pairs and 2,082 ranking
triples**; validation has 616 pairs and 384 triples. Only 182 training pairs
(5.01%) have an A/B argmax. Raw training targets comprise 85 A, 98 B, 1,202 C and
2,249 D before that single B exclusion. This is a small, highly imbalanced target.

A fine-tunes the pinned all-MiniLM-L6-v2 encoder using masked mean pooling,
normalization, 256 tokens and MarginMSE on actual expected-grade differences.
B initializes the same six-layer encoder with a four-class cross-encoder head,
384-token pairs and KL divergence against the actual A/B/C/D distributions. It
reranks only the first 50 eligible baseline IDs and retains the complete tail.
Both use AdamW, learning rate 2e-5, weight decay 0.01, batch eight, gradient norm
one and four epochs. Selection uses validation loss only, before test access.
The untrained float32 control separates learning from runtime/precision changes.

| Training record | Encoder A | Reranker B |
| --- | ---: | ---: |
| Selected epoch | 1 | 2 |
| Selected validation loss | 0.166302 MSE | 0.826885 KL |
| Four-epoch fitting duration | 113.51 seconds | 83.02 seconds |
| Peak allocated training tensors | 1,055,252,992 bytes | 880,686,080 bytes |

Loss curves show training improvement followed by validation overfitting. B's
selected validation KL barely improves on the constant training-prior predictor
(0.831518). This supports concern about weak discrimination; it does not isolate
class imbalance as the sole cause. A post hoc float32 B check on four consumed
diagnostic queries still loses dish identity, with top-five overlap 4/5, 4/5,
5/5 and 5/5 against its quantized version. Compression alone does not explain B.

## Source checks and actual usefulness

Primary source inspection limits what the numerical results mean:

- For smashed cucumber with minced garlic and vinegar, A moves **Cold Dressed
  Cucumber from rank 2 to rank 1**. Its method explicitly smashes cucumber,
  minces garlic and adds vinegar. This is a concrete improvement in ordering.
- For basmati rice simmered with lamb, A moves **Lamb Biriyani from rank 1 to
  rank 3**, behind plain rice and a pork-rice dish. B returns a top five with no
  lamb dish. The biriyani source actually cooks lamb and rice together.
- A nominal A gain from 20% to 60% useful P@5 for steamed ground pork is not
  confirmed by the methods: Qwen credits sliced/pan-cooked pork as B, while
  grading a source-confirmed steamed minced-pork patty C. Do not call that a
  genuine improvement in steaming/ground-meat satisfaction.
- Qwen credits **Guksujeongol** as B for steamed pork/celery/pepper noodles.
  Its source boils wheat noodles and serves them in beef hot broth. Several
  requested conditions are missing or contradictory. A larger teacher is not
  automatically an adequate source of complete-craving supervision.

The seven unblinded source checks are recorded separately from the original
teacher metrics; no test labels were rewritten. A separate blinded supporting
Gemini audit attempted 58 source pairs across four fixed diagnostic queries.
Only 18 returned validated structured grades; the other 40 remained ungraded
after empty CLI responses and one bounded same-conversation recovery per failed
batch. Those unknowns are not negatives and no completed independent-audit
precision is reported. Neither audit is independent human validation.

The latest protected acquisition has 23 valid submitted pairs, 293 explicit
grades and 300 exposures, from four anonymous key records contributing 1, 1, 6
and 15 searches. These are not four verified independent people. Three key records
decline future training and one opts in; two withdrawal markers remain. **Zero
human records were used for fitting or sent to Colab/AGY.** All are consumed
diagnostics. Original seven payloads remain unchanged. No new student human
selected-match success rate is invented.

## CPU behavior

Fresh Windows processes on the owner's i9-12900HX use CPUExecutionProvider and
one ORT/BLAS thread. Sixteen requests span the 16 test groups with rotating styles;
warm medians exclude the first inference. Both student measurements include the
retained production baseline, as used by the local prototype.

| CPU scoring/ordering | MiniLM | Encoder A | Reranker B |
| --- | ---: | ---: | ---: |
| Warm median | 3.58 ms | 6.97 ms | 2,439.53 ms |
| Peak process RAM | 124.93 MiB | 228.63 MiB | 486.24 MiB |
| Model/index setup | 698.39 ms | 749.27 ms | 735.17 ms |
| First inference | 6.52 ms | 11.10 ms | 2,323.22 ms |
| Model files including retained baseline | 23,046,789 B | 81,753,515 B | 81,754,419 B |

A loads a precomputed index; its recorded index-preparation time is a load, not
rebuilding 884 vectors. Measurements exclude feasibility/HTTP serialization,
use a warm filesystem cache and default tokenizer scheduling, and are not a
Railway load test. At a 512 MiB process budget B leaves about 26 MiB for additional
application work, so this does not establish safe constrained deployment.
Railway's current configured memory cap was not asserted or changed. A is compact
enough for further engineering investigation but has no demonstrated relevance
gain. B has both relevance and resource objections.

Actual CPU prototype acceptance preserves empty-pantry zero-budget behavior,
existing restriction guidance, and every eligible ID under combined vegan and
garlic exclusions (58 feasible recipes). No model can admit or drop a Phase 1 ID.
Production MiniLM and its b941bf19… ONNX checksum remain unchanged.

## Export, compute and reproducibility

All heavy teacher inference and fitting ran through the existing WSL Colab CLI
on **NVIDIA A100-SXM4-40GB**, not the laptop GPU. The public-only bundle contained
18 allowlisted members and no credentials or human exports. The account started
at 321.33 compute units and reported 317.60 after shutdown, a 3.73-unit decrease.
The independent maximum lease was 45 minutes with a ten-minute idle safeguard,
plus local exit/interrupt cleanup. Models and results were checked before release.
Server inventory then showed **zero assignments and 0.00 units/hour**, including
a later repeat check. No persistent serving or keep-alive remains.

The first per-tensor QUInt8 MatMul/Gather export failed the unchanged 0.98
validation cosine gate: minimum 0.8694, mean 0.9203. Before any test access,
export was repaired to per-channel QInt8 MatMul with float32 embedding tables;
no refitting or lower gate was used. Accepted A minimum cosine is 0.981632;
B maximum expected-grade error is 0.036209. Float32 ONNX/Torch maximum errors are
below 2.9e-6 over validation inputs, including full recipe texts and padding.
Quantized candidates are measured separately rather than assumed equivalent.

Two same-seed one-update runs produced identical parameter hash a54aaa34….
Torch warned that memory-efficient attention can be nondeterministic; strict
full-training bitwise reproducibility was not established. The exact executed
GPU source text is retained at commit a1787a8, with raw source hashes and pinned
versions in the environment record. Later CPU profiling changes do not alter
selected weights or test ranking. No large checkpoints are committed; verified
weights and ONNX files remain under the ignored local distillation runtime.

The [research package](../../backend/research/cpu_distillation/README.md) contains
frozen public inputs, teacher observations, loss curves, selected/export hashes,
full permutations, source audits and CPU records. Run from `backend/`:

```powershell
python -m research.cpu_distillation.reproduce
python -m research.cpu_distillation.reproduce --restore <new-empty-directory>
```

Artifact hashes and integer counts are exact. Numeric recomputation uses absolute
tolerance 1e-12 because Windows/Linux log2 differs by up to 3.33e-16 in stored
nDCG values. No network or GPU is required for these checks. Held-out outcomes
are now consumed; future tuning needs a new confirmation cohort.

Local full backend validation passed 1,292 tests/26 skips before the final two
artifact checks; the final focused suite passed 21/2 skips. Flutter analysis and
192 tests, 92 Android safety checks, eight study contracts, TypeScript and study
build passed. The final full Linux CI status is recorded in [PR #40](https://github.com/Valtern/Cravewise/pull/40).
No signed release, merge, study cutover or provider configuration change is part
of this milestone. The external Word history uses the prior 72-page/822-paragraph
baseline and is appended with final verification results.

Primary method references: [MarginMSE distillation](https://sbert.net/docs/sentence_transformer/loss_overview.html#distillation),
[MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2),
[ONNX quantization guidance](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html),
[public Colab runtime release](https://github.com/googlecolab/colabtools/blob/main/google/colab/runtime.py).
