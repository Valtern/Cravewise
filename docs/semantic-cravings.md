# Semantic craving contract (0.7 milestone)

Current Meals also offers the opt-in **CPU** Ordinary/Experimental selector.
See [its runtime contract](source-aware-search.md) and
[mixed diagnostic results](research/source-aware-search-results.md). The older
optional CUDA research pipeline described below is separate from this selector.

`POST /api/v1/recommendations` accepts optional `craving: string`, default empty.
The raw bound is 300 characters, applied before whitespace normalization.
Unsupported ASCII controls, non-strings and oversized input return 422. All
existing request bounds and public API rate/concurrency protections still apply.

The existing Phase 1 module first enforces category, ingredient exclusions,
declared diet, pantry cook-now and numeric budget constraints. Only those feasible
recipes are passed to `services/semantic.py`. Cosine scores reorder the whole
set before revision hashing and pagination; stable Phase 1 order resolves ties.
No score makes a rejected recipe eligible or removes an otherwise feasible one.
Budget/pricing, quantities, source attribution and instruction text are retained.

## Local inference and evidence

Use the published Apache-2.0 `sentence-transformers/all-MiniLM-L6-v2` int8 AVX2
ONNX artifact at revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`.
`services/semantic.py` pins model/tokenizer SHA-256 values. The model is
pretrained; CraveWise performs no training or fine-tuning. Tokenization is capped
at 256 wordpieces, followed by attention-masked mean pooling and L2 normalization
to 384 dimensions. CPU ONNX Runtime uses one intra/inter-op thread and a shared
lock. One lazy encoder and a 128-entry query cache bound process resources.

Recipe evidence v1 is title + sorted canonical ingredient names + authored
method, capped at 6,000 characters before model truncation. Source-credit footers
are excluded from encoding; returned source credits remain intact. Descriptions
are excluded because many are pricing boilerplate. No inferred culinary labels
are invented. Long methods can lose evidence after token truncation.

Recipe vectors are generated offline from a reviewed read-only catalog export.
Each key hashes the representation version and evidence text. A missing, stale,
incompatible or corrupt vector causes the entire request to use Phase 1 order;
the request never mixes unsupported old vectors with live evidence. A recipe
update therefore needs a reviewed export, `prepare_semantic`, commit and deploy
to restore semantic ranking. Inactive/removed recipes cannot reappear from the
index. No dynamic embedding write or database migration is required.

Docker downloads checksum-pinned model files during image build into
`/opt/cravewise-semantic`; it never downloads models at startup or during a
customer request. An unavailable upstream fails the build, preserving the prior
deployment. License and notice files ship with package data. Set
`SEMANTIC_ENABLED=false` for a deterministic fallback, or `SEMANTIC_MODEL_DIR`
to a preprovisioned model directory. A failed lazy load is cached until restart.

Successful recommendations carry additive `craving` provenance with model/policy,
cosine, lexical diagnostic score and representation SHA-256. Similarity is not
confidence or a factual explanation. Existing recipe IDs, instructions and source
evidence remain available for future grounded RAG; no explanations are generated.

## Customer behavior and fallbacks

Meals adds a parchment-themed optional craving field, explicit Find my craving,
Browse normally and a link to food restrictions in Your Needs. Requests are sent
only on submit, not each keystroke. Craving is transient session state and part
of the Flutter request/cache identity; saved account preference JSON is compatible.
Submission is disabled while a request, load-more or cooldown is active. Existing
category selection and lazy browsing remain available.

Response `craving_status` communicates the following cases; older Flutter response
fixtures default to `empty` for compatibility:

| Status | Behavior |
| --- | --- |
| empty | Original Phase 1 ordering |
| vague | Original order and a suggestion to describe flavor or texture |
| restriction_guidance | Original order and direction to explicit Your Needs controls |
| no_candidates | Empty feasible set; semantic inference is skipped |
| weak_match | Cosine ranking with low-confidence status when best cosine is below heuristic 0.22 |
| unavailable | Original order when model/index/scoring fails |
| semantic | Cosine ranking within the full feasible set |

Restriction-like English phrases such as no/without/avoid/allergy, vegan,
vegetarian and free-from forms trigger guidance. This is a conservative UX guard,
not general natural-language allergy parsing. Explicit controls must enforce
restrictions; unsupported phrasing may not trigger the guard. Conflicting soft
preferences are encoded together without an enforcement guarantee. The model
and vague-query heuristic target English; other languages are not validated.
The weak threshold is uncalibrated and cannot detect every unsupported intent.

Queries are not sent to an inference provider, persisted as customer preferences
or logged by the semantic module. The API still processes transient text in
memory. Two permitted concurrent requests share bounded inference; existing
per-IP/global limits and request-size safeguards remain active. No credentials
are added to Flutter and no paid infrastructure or billing setting is changed.

## Official icon and milestone version

`AppIco.png` is the unchanged authoritative farmer artwork, SHA-256
`5060f9ea8e4e4891fb143b3bbd43f886882accf9dc5fbcd3c8cd72df7f38b3e9`.
`scripts/generate-android-icons.py` regenerates five legacy densities and adaptive
foregrounds. Adaptive assets center the square artwork at 66 dp in a 108 dp
canvas over `#FCEECE`; system launcher masks provide the final shape. No additional
rounded frame or replacement art is baked into the source. Circle, rounded-square
and square previews were inspected; no hardware/emulator was available.

Source version is **0.7.0+19**. The existing automatic main-merge release flow
respects this explicit milestone and monotonic build code. Package identity,
signing certificate and updater remain compatible. A local signed APK verified
`com.cravewise.cravewise`, version code 19/name 0.7.0 and the existing certificate
SHA-256 `5ef00fdc584af963683125b4b417deff2fcc3675225968b56f3b76810c316657`.
No public release is published before an authorized main merge.

## Sources and evaluation

- [Model card and license](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
- [Sentence Transformers inference efficiency](https://www.sbert.net/docs/sentence_transformer/usage/efficiency.html)
- [Android adaptive icon design](https://developer.android.com/develop/ui/compose/system/icon_design_adaptive)
- [Reproducible protocol](research/phase2-protocol.md), [results](research/phase2-results.md)
  and [offline package](../backend/research/phase2/README.md)

## Current representation research

The [19 October representation study](research/representation-study-results.md)
retains the current MiniLM evidence representation and index. Compact culinary
clauses, concatenated ingredient forms and principal-component removal did not
improve the frozen development comparison. The report documents truncation,
metadata gaps, multi-attribute failure examples and the unchanged CJK query guard;
its AI-rated development results are not independent human validation.

The subsequent [structured culinary study](research/structured-retrieval-results.md)
also retains serving: a patient/role-aware heuristic did not improve useful
precision, and real source audits exposed incorrect argument carryover across
separate sauce/protein branches. Research candidate facts remain unvalidated and
outside the serving Docker inputs. The report distinguishes the prior relevance
labels, primary AI source audit and bounded Flash supporting extraction.

## Optional source-aware retrieval

The [complete-request verification study](research/stage-aware-retrieval-results.md)
implements a separate, opt-in CUDA path after the full Phase 1 feasible set.
MiniLM and bounded original-query lexical retrieval supply candidates; a 0.6B
reranker narrows the head and a 4B classifier checks the original craving against
recipe ingredients, source measures and method. It generates no recipe or answer.
All feasible IDs remain available and reranking occurs before pagination.

The normal CPU service retains MiniLM. Explicit model provisioning and
`SEMANTIC_VERIFIER_ENABLED=true` enable the optional path; the
[research package](../backend/research/stage_aware/README.md) documents compatible
dependencies, pinned model hashes, context bounds and reproduction. Request
handling never downloads weights or calls Colab. Unavailable CUDA/models or
failed verification retain MiniLM; its own failure retains Phase 1.

The optional policy's `craving.score` is an ordering priority, not a calibrated
probability: verified head 2–3, remaining coarse head 1–2, original dense tail 0.
`cosine` remains the MiniLM diagnostic. Existing query guards and cosine-based
weak-match status are preserved; the latter does not measure verifier confidence.
Budget, restrictions, pantry and exclusions remain explicit Phase 1 controls.

The subsequent [synthetic known-item benchmark](research/known-item-retrieval-results.md)
compares that frozen policy with actual MiniLM on 192 final descriptions of
96 recipes, searching the same 884-item Phase 1 pool. Source Recall@5 improves
76.04% → 92.19% (vague subset 69.79% → 86.46%). Source-conditioned queries
can be easier than real cravings, multiple dishes can be valid, and ingredient/
method relationship failures remain. This is research evidence for a controlled
human-reviewed trial; it does not change the default feature flag or constitute
92% recommendation accuracy. See the
[rerun instructions and audits](../backend/research/known_item/README.md).
