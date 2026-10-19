# MiniLM recipe representation study

Protocol frozen before new measurements, 19 October 2026. Continue on
`experimental`; PR #33 was merged by the user before this study. The attached
request authorizes autonomous research and implementation conditional on evidence.
Use the existing Python/NumPy/ONNX environment; no training or dependency changes.

## Objective and hypotheses

Improve multi-attribute craving relevance while preserving Phase 1 eligibility,
complete pagination and source evidence. Keep the pinned int8 MiniLM encoder,
256-token limit, query vectors and cosine baseline. Prior Phase 2 property proxies
and the completed 14-system comparison are historical evidence, not fresh tests.

Three deliberately bounded alternatives (no grid search):

1. **compact**: title, explicit cuisine, canonical ingredients and exact culinary
   action/attribute clauses selected from the complete method. This tests whether
   administrative prose, generic steps and truncation obscure useful evidence.
2. **source_forms**: the same compact text, retaining cleaned English ingredient
   expressions where available. Preserve canonical identities as well. Test
   information lost by ingredient normalization. Do not translate or invent tags.
3. **all_but_top**: center existing vectors and remove one corpus principal
   component, then normalize documents and queries. Fit on recipe vectors alone,
   never queries or relevance labels. Test whether shared cooking language creates
   harmful embedding anisotropy; this is an experiment, not an assumed remedy.

Do not add arbitrary native-title tokens to the English model: that and separate
overview/finishing views were already tested. Keep native titles for the audit.
Do not infer preparation time, flavor, texture, dietary safety or cuisine.

## Selection and evaluation

Development screen: reuse the original 698 browseable catalog and all 1,421
system-blinded AI judgments across 24 intent groups / 54 queries. Score only the
previously judged eligible pool per group for **every** system, including the
current raw-cosine baseline. This is conditional reranking, not full-catalog
retrieval. Report original full-catalog baseline separately and report novel
top-five judgment coverage; never silently treat unjudged recipes as irrelevant.

Use intent-group macro nDCG@5 (2^grade-1), useful P@5 (grade >=2), full P@5 and
MRR@10; paired 10,000-resample intent-group bootstrap with a fixed seed. Include
English and CJK subgroups; diagnose the serving query guard separately from
encoder capacity. Correlations describe associations, not causal feature value.
Use within-query centering to reduce confounding in label/feature correlations.

Freeze the highest development nDCG candidate (tie: simpler representation) and
all configuration/input hashes before opening held-out queries. A promising
candidate needs at least +0.03 absolute nDCG and +0.04 useful P@5 on development,
with no English useful-precision regression. The held-out confirmation must use
the expanded 884 browseable catalog, baseline versus that single frozen candidate,
source-grounded AI judgments and no subsequent retuning. Human validation is
separate and unavailable unless actually collected. Any independent AI assessor
must be blind to system names/ranks; the primary engineer owns final verification.

If development does not support promotion, stop model selection, preserve the
held-out split, document rejection and expanded-catalog qualitative diagnostics.
Do not change serving/indexes simply to produce an implementation. Passing a
development screen alone never establishes a relevance improvement.

## Artifacts and verification

Code and compact hash-bound reports: `backend/research/representation_study/`.
Keep intermediate vectors outside Git. Example from `backend`:

```powershell
.venv/Scripts/python -m research.representation_study.study --output research/representation_study --cache <local-scratch-path>
.venv/Scripts/python -m pytest tests/test_representation_study.py
.venv/Scripts/ruff check .
.venv/Scripts/ruff format --check .
```

Follow existing Python style, e.g. `scores = matrix @ query` and stable sorting
against incoming Phase 1 order. Tests must cover evidence preservation, PCA fitted
only on documents, metric/pool bounds and refusal of changed selection inputs.
Check full backend tests and research reproducibility. For a serving change also
run Flutter, CI, Android safety and explicit development HTTP/constraint checks.
Always append one concise entry to the external development Word history without
rewriting previous entries. Commit/push completed work and prepare the appropriate
PR; no main merge or Android publication is authorized.
