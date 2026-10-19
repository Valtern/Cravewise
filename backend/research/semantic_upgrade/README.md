# Fresh semantic retrieval comparison

This is offline research supporting the bounded Asian catalog milestone. Its
artifacts do not activate candidates or establish human relevance gains.
Historical `phase2` and `catalog_expansion` evaluations remain unchanged.

## Frozen inputs and separation

`query-manifest.json` binds 108 Flash-authored queries in 48 intent groups.
Development and held-out each contain 24 groups/54 queries; paraphrases and native
Japanese/Korean/Chinese equivalents remain within a group. The first query draft
was rejected before experiments; the revision uses generic design feedback only.
The actual query wording controls judgments, including query-specific overrides.

`catalog_start.json.gz` is a guarded development-only public food/evidence
snapshot: 702 active imports, 698 browseable recipes, 335 main/breakfast meals and
708 canonical ingredients. Its decompressed SHA-256 is
`c01af3ce1d65b39c7d009a4245a0a4f2729b6047c387882441b034ad49e567ea`.
It contains no customers or credentials. `legacy.py` and `legacy_vectors.json.gz`
freeze the released MiniLM representation, query guards and vectors. Added recipe
documents can be encoded with the pinned baseline without replacing old vectors.

The experiment compares 14 systems: released/raw MiniLM, separate overview/method
views, the same evidence text with MiniLM/E5/BGE, Unicode BM25, dense/lexical RRF,
and two bounded 20-result cross-encoder rerankers. Every system preserves the full
Phase 1 eligible ID set. The finishing-text representation only reorders encoder
input; customer/source instructions retain their preparation order.

Models are acquired explicitly from pinned publisher revisions. Published hashes,
licenses, prefixes and pooling are recorded in `model-manifests.json` and checked
on acquisition/load. BGE uses its official float ONNX with first-token pooling;
the publisher supplies no quantized ONNX at this revision. No model training,
runtime download, GPU or new service is involved.

## Reproduction

Run from `backend`, with the existing virtual environment and separate local
model/output directories. Acquisition requires network access; experiments and
metrics use local files only.

```powershell
.venv\Scripts\python -m research.semantic_upgrade.models --download --destination C:\temp\cravewise-models
.venv\Scripts\python -m research.semantic_upgrade.experiment --snapshot research/semantic_upgrade/catalog_start.json.gz --model-root C:\temp\cravewise-models --output C:\temp\cravewise-development
.venv\Scripts\python -m research.semantic_upgrade.metrics --rankings C:\temp\cravewise-development\development-rankings.json.gz --pool C:\temp\cravewise-development\development-blinded-pool.json.gz --judgments C:\temp\cravewise-development\judgments-native.json --output C:\temp\cravewise-development\metrics.json
```

The experiment creates an unjudged, system-blinded union of each system's top ten.
A separate assessor must supply exact source-grounded 0..3 labels and evidence
spans; the metrics command refuses missing/hash-mismatched labels. Useful P@5/MRR
require grade >=2, and full-match P@5 requires grade 3. nDCG uses `2^grade-1`.
Primary metrics average paraphrases within each intent group, then weight groups
equally. Paired bootstrap intervals use 10,000 group resamples with a fixed seed.
The ideal DCG is pooled rather than exhaustive; small language subgroups remain
exploratory. AI assessments are never labeled independent human judgments.

Keep the original completed runs immutable; use a new output directory for a
changed catalog/model set. Cached vectors bind the encoder manifest (including
artifact hashes, pooling and prefixes), query/document mode and exact text. Older
friendly-name cache keys are ignored. Phase 1 uses the snapshot evidence time;
reports record code, catalog metadata, model and dependency signatures.
Do not read held-out query text or results while tuning.
The held-out command requires `--split held_out --selection <decision.json>`;
`selection.py` validates the chosen system, completed tuning, snapshot, code,
query-manifest, application/source metadata, legacy-vector and model-manifest
hashes plus runtime dependency versions before reading the split.
The selection also records completed development-pool and judgment hashes.
No selection is frozen yet; final expanded-catalog evaluation remains outstanding.

For the bounded delivery, retain the pinned MiniLM model and representation.
Serving now keeps cosine order for low-confidence results instead of replacing
it with Phase 1 order; `weak_match` remains explicit and the client describes
the results as nearest available matches. Vague/restriction query guards and
inference/stale-index fallback are unchanged. The development raw-MiniLM result
supports this small change (nDCG@5 +6.9%, useful P@5 +15.1% relative to released).
These are AI-rated development results on the starting catalog, not held-out,
expanded-catalog or human-validated improvements. No held-out queries/results
were inspected and no larger encoder or cross-encoder is selected. The expanded
888-vector index and deterministic catalog/constraint checks are documented in
`../asian_catalog/README.md`; the frozen research baseline remains unchanged.

The `development-start-*` artifacts preserve the completed 698-recipe comparison:
1,421 blinded AI pairs, all 14 rankings and hash-bound metrics. The verified run
fixes the evidence clock and manifest cache binding; all 756 query/system rankings
and blinded-pool bytes exactly reproduce the prior completed run. The explicit
cache migration records original hashes without changing vector values. Current
MiniLM nDCG@5 is 0.5150, raw MiniLM 0.5506 and BGE-RRF 0.5573. The latter is an
8.2% relative gain over the released implementation; useful P@5 is 0.2125 versus
raw MiniLM's 0.2431. This does not establish the desired final improvement or
justify selecting a model before the expanded-catalog comparison.

`profile_database.py` is an optional paired, bounded, read-only development
measurement. It requires an explicitly verified development host, alternates
full/projected query order, and compares exact response fingerprints. It does not
measure Railway HTTP or physical Android performance.
