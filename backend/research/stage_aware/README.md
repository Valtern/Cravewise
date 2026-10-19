# Stage-aware culinary retrieval prototype

This package contains working local learned retrieval prototypes and frozen A100
outputs. The optional backend path ranks feasible recipes through a full-query
MiniLM head, a bounded original-query sparse rescue, a small learned reranker,
and complete-request source verification. It does not generate recipes, answer
from a RAG corpus, or replace Phase 1 eligibility.

The existing CPU deployment keeps MiniLM by default. Set
`SEMANTIC_VERIFIER_ENABLED=true` only in an explicitly provisioned CUDA service.
Missing dependencies, model files, CUDA, invalid model output or a reranker
failure retain the complete MiniLM ordering. Models are loaded offline; request
handling never downloads weights or calls an external inference provider.

## Provision and run

From `backend`, install `.[reranking]` in a compatible CUDA environment. The
recorded A100 environment used PyTorch 2.11.0+cu130, Transformers 4.57.6 and
tokenizers 0.22.2. Follow the official PyTorch wheel instructions for the host;
ordinary CPU CI and the existing Docker build do not install these optional
dependencies.

```powershell
.venv/Scripts/python -m app.data.prepare_reranker
.venv/Scripts/python -m app.data.prepare_reranker --planner --model-dir .semantic-query-planner
```

The second checkpoint is an instruction model shared by the experimental query
planner and source verifier. Complete-request verification uses classification
logits only; it performs no query or recipe generation. Model artifacts are
pinned and verified against the public publisher revision before offline loading.
Weights are ignored by Git. Custom paths use `SEMANTIC_RERANKER_DIR` and
`SEMANTIC_VERIFIER_DIR`. Provision before starting the service; restart after
correcting unavailable model files because failed initialization is cached.

The API and client request format are unchanged. Phase 1 first computes the full
feasible set. The new policy reranks before pagination, preserves every ID and
retains its bounded tail. The bounded cache keys the query, feasible order and
source evidence, so changed food evidence or constraints cannot reuse stale
orders. Cache entries contain hashes, IDs and priorities, not recipe copies.

`craving.score` under `source-verified-top20-v1` is an ordering priority: verified
head 2–3, the remaining coarse head 1–2, and the original dense tail 0. It is not
a calibrated satisfaction probability. Raw MiniLM cosine remains in `cosine`.
The evidence hash covers source title, servings, ingredient measures and method;
no generated attributes or explanations are exposed as facts.

## Research and evidence

Read the [protocol](../../../docs/research/stage-aware-retrieval-protocol.md),
which records initial hypotheses and subsequent development adaptations before
their respective tests, and the [complete findings](../../../docs/research/stage-aware-retrieval-results.md).
Prior held-out intent groups remained sealed until selection commit `61312db`;
they have now been consumed once and are not a fresh test split for later work.
Relevance judgments from AI are always distinguished from the
human-curated Recipe-MPR diagnostic and from independent human evaluation.

| Primary evaluation | MiniLM useful / full P@5 | Selected verifier useful / full P@5 |
| --- | ---: | ---: |
| Development, 24 intent groups | 20.00% / 4.17% | 39.17% / 11.67% |
| Held-out confirmation, 24 intent groups | 15.83% / 6.67% | 37.50% / 16.67% |

Held-out useful precision gains 21.67 points, paired-group bootstrap 95% interval
[13.33, 30.00]. At least one useful recipe appears for 22/24 cravings versus
13/24, and one full match for 14/24 versus 6/24. These are AI assessments, not
independent human validation. The source audit still finds dish-form and sauce
errors. Recommend a controlled human-reviewed GPU trial; retain the CPU default.

- `development-input.json.gz`: public expanded catalog evidence, 54 synthetic
  development requests plus seven disclosed acceptance/diagnostic requests;
  frozen full-query MiniLM candidate orders, 884 browseable / 442 meal scopes.
- `development-small.json.gz`: first 0.6B full-query/punctuation-group comparison.
- `development-planned.json.gz`: learned literal query plans and condition
  scoring; failures and rejected plans remain visible.
- `development-verified.json.gz`: complete-source verification, compared with
  the same verifier receiving a quoted plan. Both use the same candidate set.
- `development-corrected-{input,output}.json.gz`: restored canonical ingredient
  names alongside source measures. The original outputs remain available.
- `development-comparison.json.gz`, `development-judgments.json.gz` and
  `development-*-metrics.json.gz`: complete six-method pool and sensitivities.
  The main summary is `development-metrics.json.gz`; 186 frozen prior AI grades,
  91 new blinded Flash grades and four disclosed primary additions cover 281 pairs.
- `selection.json`, `confirmation-{input,output}.json.gz` and
  `confirmation-proof.json`: code/model/configuration frozen before test access,
  54 requests, 48 permitted English scoring calls and six guarded CJK cases.
  Guarded rows contain unapplied research baseline orders; actual serving uses
  Phase 1 and does not score them. No CJK quality claim is made.
- `confirmation-judgments.json.gz`, `confirmation-metrics.json.gz` and
  sensitivities: 210 newly assessed top-five pairs on 24 representative queries.
  Eight calibration pairs are repeated across grading waves, not 16 independent
  calibration cases. Auxiliary identity tags are not validated error rates.
- `assessment-observations.json.gz` and `confirmation-assessment-observations.json.gz`:
  blinded public inputs, validated provider observations, calibration and recovery
  metadata. Complete payloads recovered from stream errors retain the error flag;
  no missing grade is inferred and no command permission is bypassed.
- `source-audit.json`, `confirmation-source-audit.json` and
  `coverage-diagnostics.json`: primary source checks and practical query coverage.
  Source caps only downgrade grades in a separate sensitivity; raw grades survive.
- `confirmation-baseline-verification.json`: all 48 complete baseline orders
  reproduce through the production MiniLM scorer and real Phase 1; six guards match.
- `word-history-verification.json` and `compute-closure.json`: append-only Word
  history proof and explicit global Colab termination checks.
- `mpr-{input,output}.json.gz`: 50 public human-curated multiple-choice questions
  selected by query hash before scoring. This is a zero-shot external diagnostic,
  not catalog top-five relevance; pretrained-model contamination is unknown.
- `*-manifest.json`: publisher revisions, file sizes and SHA256 checksums.

The MPR diagnostic scores are MiniLM 42%, small reranker 64%, verifier 82%, and
verifier plus quoted plan 84%. The two-point difference is one question and does
not establish an advantage for decomposition. No training was performed.

Source references and inspected implementations:

- [Recipe-MPR](https://github.com/D3Mlab/Recipe-MPR), revision
  `6db37033ed6f2f6371933354369f6912cf85dbb8`: human hard negatives, annotated
  aspect spans and monolithic/aspect baselines. Gold aspect spans are not an
  available customer-query parser.
- [Stage-aware decomposition](https://arxiv.org/abs/2606.08577v2) and
  [implementation](https://github.com/EIT-NLP/Query-Decompose), revision
  `9691d35093653de742bebd1856d872fe4d180363`: full-query first retrieval,
  grouped reranking and score fusion; numbered-condition and natural-query
  tracks differ. Their benchmark gains are not imported as CraveWise results.
- [Qwen reranker](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B), revision
  `e61197ed45024b0ed8a2d74b80b4d909f1255473`.
- [Qwen instruction model](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507),
  revision `cdbee75f17c01a7cc42f958dc650907174af0554`.

## Verification

Ordinary tests need no model, GPU or network. Real A100 probabilities are replayed
through the serving policy for 162 orders (61 original diagnostics, 53 corrected
development/acceptance calls and 48 held-out English calls), checking exact orders,
membership, ordering priorities and cache reuse. Separate integration cases
exercise Phase 1 exclusions, restrictions, pantry, budget, pagination and safe
fallback. Floating-point normalization/rounding corrections preserve all recorded
orders; model probabilities are not treated as verified culinary facts.

From `backend`, with the normal development dependencies:

```powershell
.venv/Scripts/python -m research.stage_aware.verify_artifacts
.venv/Scripts/python -m research.stage_aware.evaluate --rankings research/stage_aware/confirmation-output.json.gz --judgments research/stage_aware/confirmation-judgments.json.gz --output confirmation-metrics-replay.json.gz --systems baseline verified_full
.venv/Scripts/python -m pytest tests/test_craving_gpu_replay.py tests/test_craving_pipeline.py
```

The verifier checks the artifact manifest and recomputes six metric objects,
including source/variant sensitivities, to 1e-12 absolute floating-point tolerance.
Hashes, grades, ranked IDs and object structure remain exact. Python's summation
changes can affect the last floating-point bits across runtime versions;
provider calls and GPU timings are not claimed deterministic. Text hashes
normalize LF line endings; compressed artifacts are checked as stored bytes.
The production source remains pinned in `selection.json`. Early prototype GPU
runs record their own source hashes; their original implementations are in commits
`12df1ea` and `1d17e3a`. Current replay tests use their frozen probabilities and
inputs, not a claim that corrected evidence would produce the old probabilities.

To rerun the frozen selected model, from `backend` inside WSL, the pack/decode
helper needs only standard Python; Torch and models are installed on Colab:

```sh
python3 -m research.stage_aware.colab_batch --input research/stage_aware/confirmation-input.json.gz --selection research/stage_aware/selection.json --job /tmp/cravewise_confirmation.py
colab run --session cravewise-confirmation --gpu A100 --high-mem --timeout 1200 /tmp/cravewise_confirmation.py > /tmp/cravewise_confirmation.log
python3 -m research.stage_aware.colab_batch --decode /tmp/cravewise_confirmation.log --output /tmp/cravewise_confirmation_output.json.gz
colab sessions
colab usage
```

`colab run` releases its VM on completion; do not use `--keep`. Confirm the server
reports no active sessions and zero assignments afterward. If a failed client
leaves this named session active, stop it with `colab stop -s cravewise-confirmation`
and verify again. The job asserts A100, checks every frozen source hash, downloads
publisher-pinned models, runs offline scoring and returns only public outputs.
It uploads no credentials, `.env`, customer data or database connection.

The requested Colab A100-SXM4-80GB was provisioned through the WSL CLI. The first
allocation returned 503; the supported high-memory retry succeeded. Development
and MPR outputs and model manifests were downloaded before explicit termination;
the two subsequent runs used automatically released ephemeral jobs. The CLI's
reported balance changed from 344.20 to 340.11 units. Final server checks report
no active sessions, zero assignments and 0.00 units/hour. No serving runtime or
model campaign remains active. On the A100, the selected confirmation takes
2.06 seconds median / 2.40 seconds p95 for ranking and peaks at 10.04 GiB allocated
GPU memory; cold load, Phase 1 and production concurrency are outside that timing.
