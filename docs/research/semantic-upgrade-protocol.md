# Semantic intelligence milestone protocol (2026-10-13)

This is a prospective protocol. Acquisition and experiments are ongoing; it does
not claim 1,000 reviewed recipes or improved held-out retrieval yet. The user's
brief authorizes independent engineering and Antigravity delegation. The final PR
must remain open and unmerged. No production data or manual Android publication.

## Baseline and reproducibility

Clean experimental a5561c1 was fast-forwarded to main merge 97af74a, with no file
changes. Public release 0.7.1+20 was verified from its manifest. Explicit Neon
development branch br-jolly-violet-b33yo61k contains 702 active imports, 100 inactive
fixtures and 708 canonical ingredients. Four incomplete records remain withheld:
698 browseable recipes, 335 main/breakfast meals. Production is never the implicit
database target. A repeatable-read, read-only public recipe/evidence snapshot has
SHA-256 c01af3ce1d65b39c7d009a4245a0a4f2729b6047c387882441b034ad49e567ea.
Historical Phase 1/2 and expansion artifacts are retained unchanged.

## Delegation

Actual installed CLI models include gemini-3.8-flash-high and
claude-opus-5-5-high. Initial print-mode attempts stopped at unavailable terminal
permission prompts and produced no substantive research. Permissions were not
disabled. Automatic approval review rejected exporting local repository source;
GitHub metadata confirmed the repository is private. No requested source-file
payload was transmitted. Opus instead analyzed the generic user-provided research
problem without tools, code or private catalog data. Its advice is hypothesis,
not code inspection or measurement. Flash independently authors fresh queries
without catalog/results/feature lexicon. Codex agents investigate primary Japanese,
Korean and Chinese sources with disjoint extraction-file ownership; Codex retains
integration, data safety and final verification. Later contributions will be
recorded with actual model IDs/prompts/outcomes rather than assumed credentials.

## Planned comparisons and judgments

- Reproduce pinned MiniLM v1 and lexical baselines on the same final catalog.
- Compare separate title/ingredient/method representations and a bounded lexical
  hybrid, with source-supported attributes only if independently audited.
- Investigate compact multilingual E5 and multilingual MiniLM; verify primary
  model cards, prefixes, pooling, license, artifact hashes and CPU memory costs.
- Evaluate a small cross-encoder only if the remaining quality/resource evidence
  justifies it. No vector database, GPU, paid API or training by default.
- Fresh intent groups have paraphrases and multilingual equivalents confined to
  one split. Freeze authorship, split and judgment protocol before selection.
  Development queries drive selection; inspect held-out results only after a
  configuration/model/representation freeze. Report any leakage or repeat use.
- Preserve separate property-proxy, blinded AI and independent human judgments.
  No AI assessor is an independent human culinary/relevance validator. Human
  validation may remain a limitation; user routine review is not required.
- Primary metric nDCG@5; secondary P@5, MRR, judged coverage, grouped and Asian/
  multilingual/combined-attribute results, and paired group bootstrap intervals.
  Initial target >=10% relative held-out nDCG@5 gain; missing it must be reported.

## Performance experiment ledger

The read-only local baseline hydrates the same snapshot once, then runs one first
and five warm evaluations per scenario on the same host. It does not include SQL,
HTTP or physical Android performance. Profiling adds overhead and is reported
separately from wall-clock timings. Medians are not cross-host comparisons with
the prior milestone's 1,479-ms observation.

| Attempt | Warm median before -> after | Result |
| --- | --- | --- |
| Request-local shared ingredient/unit price selection, ordinary all | 532.70 -> 409.75 ms | Kept; 23.1% reduction |
| Same, semantic all | 582.62 -> 452.87 ms | Kept; 22.3% reduction |
| Same, semantic meals | 345.36 -> 264.50 ms | Kept; 23.4% reduction |

The all-semantic profile showed evaluate_recipe 0.798/0.983 seconds including
profiling overhead; reference_price 0.326 seconds, ranking 0.037 seconds. Price
selection repeats across recipes sharing an ingredient. The optimization caches
only within one call, keyed by ingredient object identity, currency and unit, and
uses one request evidence timestamp. Every subsequent call revalidates prices.
The complete feasible count, ranking revision and serialized page byte sizes are
identical for all three before/after cases. Peak process RSS was 268.46/268.85 MB
(decimal bytes), effectively unchanged. The initial >=25% overall improvement
target is not yet met by this single change; final SQL/HTTP profiling remains.

RED demonstrated two shared-ingredient price selections where one suffices.
GREEN verifies changed prices are visible next request and unsupported units
remain rejected. Full backend suite: 619 passed; focused Ruff checks passed.
Final integration/Flutter/Android/CI/Railway checks are still outstanding.

## Invariants

Phase 1 determines eligibility and every feasible ID remains reachable exactly
once. Phase 2 changes priority only, before stable pagination; no quality score
relaxes budget, pantry, dietary restrictions, exclusions or cook-now. Preserve
unknown costs, source-bound quantities, authorship/license credits and ordered
methods. No runtime acquisition/model download, cross-request price cache or
unbounded response/Flutter rendering. Preserve one five-card pager, farm design,
official icon, package/signing/updater and existing automatic main-merge CD.
