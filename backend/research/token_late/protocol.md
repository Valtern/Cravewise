# Bounded token late-interaction experiment — 7 November 2026

Freeze this protocol and implementation before any recipe-query candidate scores.
There is **one selected candidate**, one controlled quality round, and at most
one targeted implementation-defect correction. No weights, thresholds, pool size,
representation or architecture will be tuned after results. The remaining two
allowed candidate slots are deliberately unused; stop after this round.

## Independent investigation and selection

AGY `gemini-3.8-flash-high` investigated public papers and implementations from a
generic synthetic food-query brief. Its response is advisory, not evidence of
recipe quality or measured CPU performance. Primary review rejects its numerical
latency estimates, invented similarity example and categorical culinary inferences.
Its clause/stage verification proposal repeats the already-tested architecture.
Jina v3/v3.5 use joint-context listwise representations rather than the previous
pointwise NLI rule, but the current v3.5 checkpoint is ~597M parameters with
CC-BY-NC-4.0 weights; do not add this substantially larger, restricted-license
model to this CPU deployment experiment. No Jina candidate is selected or scored.

Select **Answer.AI's trained token-level ColBERT-small**, 33,396,864 parameters,
Apache-2.0, revision `934fa8bb4ce2284f4c2baa232d81aca4d076fa5e`.
It learns a 96-dimensional vector per contextual token and sums per-query-token
maximum similarities. This differs from prior **pooled MiniLM sentence/window**
MaxSim, field RRF, title gates and clause score aggregation. It is not a logical
verifier: matches can bind to different ingredients/windows, and negation remains
unproven. These are explicit failure hypotheses, not claims of solved reasoning.

Primary sources: the pinned model card and artifact metadata, Answer.AI's
[announcement](https://www.answer.ai/posts/2024-08-13-small-but-mighty-colbert.html),
[JaColBERTv2.5](https://arxiv.org/abs/2407.20750), and Stanford ColBERT's tokenization
and scoring at `cc4f3dc91c0b45d2d08c251d9d95178285c65f1c`.

## Fixed algorithm

* Pinned root `model.onnx`, float32 CPU, ONNX Runtime 1.23.2, two intra-op threads,
  one inter-op thread; graph output is normalized trained 96D token embeddings.
  ONNX SHA256 `bd4bee8b055ed7a8e8b6e401792ae6e9137d9712c35eaa16f915ba69cae6d633`.
  Tokenizer SHA256 `d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66`.
* Use the existing canonical `source_text`, immutable recipe snapshot and 884
  Phase-1 eligible IDs. No inferred attributes, source rewriting or new parser.
* Document WordPieces: chunks of 297, stride 257, no dropped source suffix.
  Each has `[CLS] [unused1] ... [SEP]`; mask document punctuation and padding,
  retain other special tokens, normalize vectors. Save float16 index vectors;
  dot products and reductions use float32. Index is prepared offline.
* Original whole craving, `[CLS] [unused0] ... [SEP]`, `[MASK]` expansion with
  attention zero on expansion tokens. Query length is nearest higher multiple
  of 16 covering all tokens, minimum 32, maximum 128; over-limit queries retain
  Ordinary with an explicit status. Query expansion vectors participate in scores
  as in the original implementation. No query decomposition or assisted plans.
* Rerank the first 50 Ordinary IDs by sum over query tokens of maximum cosine
  over that recipe's chunk-token vectors. Ties use original Ordinary position.
  Append its unchanged tail, and preserve existing vague/restriction guards.
  No score interpolation, lexical bonuses, dish gates, thresholds or online LLM.

Technical preflight uses the model card's unrelated planet example only. Its four
ONNX scores matched the published scores within .002 before any food scoring.

## Evaluation and decision, fixed in advance

Reuse 48 **already consumed synthetic requests and Qwen labels** and the 25
existing source controls from `dish_stage`. Their labels and plans are frozen;
plans are never passed to this ranker. Recompute exact Ordinary and compare the
saved current source-NLI orders, preserving all 884 IDs. Report useful-first,
useful/complete success@5 and precision with explicit missing-label bounds,
paired wins/losses, known source contradictions and source-control pair order.
Unjudged cards are unknown, never automatic failures or successes. These are
development diagnostics, not human satisfaction or independent generalization.

Audit paired top-one changes for ten consumed queries selected by SHA256 of
`token-late-audit-v1:<query_id>` among changed queries, independent of grades.
Include all 25 frozen controls in quantitative results. Prepare full public recipe
source and synthetic query bundles with opaque IDs, no system/rank/score labels.
Primary source judgments are written **before** reading a separate AGY critique.
AGY receives only public/licensed recipe material and synthetic cravings, never
customer/study/account data, private code or internal performance/results.
Preserve disagreements, unknowns, comparative ambiguity and wrong-component
inferences. This small audit challenges the AI diagnostics; it is not human gold.

Promotion requires **all**: known useful-first >=34/48 (Ordinary 31); useful hit@5
>=37/48 (Ordinary 36); complete hit@5 >=24/48; no increase in known contradiction
cards or decrease in supported hit@5 on source controls; in the ten paired audits,
at least three net useful/complete wins and no increase in essential-condition
violations. Unknown source support cannot earn a complete-match win. Report all
failures even if these thresholds pass. Local added reranking p95 must be <=.5 s,
peak process RSS <=1 GiB, startup <=3 s, with a plausible bounded Railway rollout.
Passing local diagnostics alone does not authorize promotion: actual Railway
compatibility, deadline/fallback/concurrency protection and preserved acceptance
are required before a separate focused delivery. Otherwise retain MiniLM, leave
the research in PR #42 and stop. No new benchmark or second research cycle.
