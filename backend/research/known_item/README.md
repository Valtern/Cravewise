# Synthetic known item recipe benchmark

Research only. The production retrieval implementation and its configuration are
unchanged. This benchmark measures rediscovery of the **originating recipe**,
not general recommendation accuracy. Other recipes may be equally valid.

Protocol: [known-item-retrieval-protocol.md](../../../docs/research/known-item-retrieval-protocol.md).
Work starts after merged PR35, on the existing `experimental` branch. Do not reuse
the earlier stage-aware held-out relevance pool as new validation evidence.

Run from `backend` with its existing dev environment. The optional GPU models are
provisioned only in an ephemeral Colab A100. CPU analysis needs no PyTorch.

```powershell
python -m research.known_item.dataset sample --output research/known_item/sample.json.gz
python -m research.known_item.generate batches --split development --directory ABSOLUTE_SCRATCH_DIRECTORY
python -m research.known_item.generate run --directory ABSOLUTE_SCRATCH_DIRECTORY
python -m research.known_item.generate collect --directory ABSOLUTE_SCRATCH_DIRECTORY --output research/known_item/development-pairs.json.gz
python -m research.known_item.dataset prepare --split development --pairs research/known_item/development-pairs.json.gz --output research/known_item/development-input.json.gz
```

Generation uses installed `agy --model gemini-3.8-flash-high --sandbox --mode plan`
with normal permission review. The caller writes public case files and retains
provider responses. Gemini may read only its supplied case file; no commands,
other files, writes or delegation are requested. Raw local CLI logs remain in
scratch; accepted public responses and provenance are retained in pairs artifacts.
Do not bypass a denied provider action or substitute a different model silently.

The sample is uniform SHA256-priority sampling from the actual frozen Phase 1
frame, with a separately hashed recipe-disjoint development/final allocation.
Titles, source URLs, quality-review categories and food evidence come from the
existing public snapshot, whose original provenance remains in
`research/asian_catalog`. No users, credentials or customer data are exported.

Use `dataset prepare` for final only after the development instrumentation and
generation policy are frozen. It uses the actual production MiniLM scorer and
complete 884-item Phase 1 order. Only query text and source documents are passed
to model scoring; origin IDs, quoted generation conditions and split labels are
evaluation metadata, never ranker features.

GPU packaging reuses the frozen stage-aware runner and checkpoint configuration:

```powershell
python -m research.stage_aware.colab_batch --input research/known_item/development-input.json.gz --selection research/stage_aware/selection.json --job ABSOLUTE_SCRATCH_JOB.py
```

Run that public packed script with WSL's installed `colab run --gpu A100
--high-mem --timeout 1800`, without `--keep`. Decode the completed log with
`research.stage_aware.colab_batch --decode ... --output ...`. The runner verifies
its pinned source hashes, records full rankings, stage coverage, class
probabilities, runtime, truncation and latency. Always confirm zero active
sessions and assignments and 0.00 units/hour when finished, including failures.

```powershell
python -m research.known_item.evaluate --input research/known_item/development-output.json.gz --split development --output research/known_item/development-metrics.json.gz
python -m research.known_item.diagnose lexical --input research/known_item/development-input.json.gz --output research/known_item/development-lexical.json.gz
python -m research.known_item.diagnose validity --input research/known_item/final-input.json.gz --output research/known_item/validity-cases.json.gz
```

Primary uncertainty resamples recipes, not their correlated query variants.
Recall@1/5/10 is single-origin hit rate; MRR uses the entire feasible ranking.
The frozen final experiment runs one policy, with no outcome-based rewriting,
resampling or model search. Validity and alternative-recipe audits are separate
AI observations, not independent human validation or global relevance labels.
