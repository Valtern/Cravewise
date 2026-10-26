# Offline retrieval polish: fixed comparison plan

21 October 2026, after the human feedback audit and before scoring alternatives.
The seven retained human searches diagnose broad dish/method failures, sticky
scope expectations, multi-meal intent and source-measure presentation. They are
not a tuning or test set for new rankings. No new version is run on those queries.

## Small CPU hypothesis

Test rank fusion using the full original query against MiniLM, source body and
titles. This reuses the existing BM25 implementation and grounded evidence; it
does not invent attributes, infer ingredient relationships or change Phase 1.
Use reciprocal ranks with fixed constant 60 and equal weights. Evaluate exactly
three prespecified variants: dense+body, dense+title, dense+body+title. Terms with
zero sparse overlap contribute zero rather than arbitrary tail ranks. Preserve
the full feasible permutation, resolving equal fusion scores in baseline order.
No weight/constant sweep or additional recipe-specific rules after results.

Use the first guard-free English, non-acceptance request per intent from the
existing corrected development input: the same 24 groups used previously.
Underlying source snapshot, full dense orders and old AI relevance grades are
already consumed development material. Never call this a fresh held-out test.
Pool top fives for all variants before assessment. Reuse old grades only for
unchanged query/source pairs. The primary engineer source-reviews new pooled
pairs with rank and system labels withheld, retaining explicit reasons and
source quotations. This is a disclosed development AI audit, not human evidence
or independent confirmation. Report grade-coverage gaps instead of imputing zero.

Report useful/full P@5, per-query regressions, useful-query coverage, stability
and incremental CPU runtime. Include source-check examples and the controlled
ablations. A useful aggregate without reliable dish/component fidelity is not
enough to promote an alternative. Keep all outputs, including negative results.
Use the real Phase 1 engine separately to exercise exclusions, pantry, budget,
scope and empty candidate sets. No laptop GPU calls, downloads or paid compute.

## Source-language presentation prototype

Audit canonical names, reviewed display metadata and original source measures
separately. Prototype English-identity-first formatting on public frozen recipe
lines only. Preserve original measures verbatim; show supported normalized
quantity/unit where available, otherwise say the original measure must be read.
Do not translate free text, infer units or alter canonical identity, prices,
source evidence or model documents. Keep this prototype offline: the active
participant interface and either ranking arm must remain byte-identical.

## Decision

Any convincing result is eligible only for a separately versioned, frozen
follow-up human study with pooled top-five judgments, visible persistent scope
and separate single-dish versus multi-meal tasks. Production and current study
serving remain unchanged. Reject weak alternatives without expanding the search
until a favorable score appears. Document coverage and localization work that
does not improve the ranker as such.
