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

### Read projection and intermediate comparison (2026-10-14)

Customer catalog queries now select eight operational import fields instead of
the complete archival JSON: quality review, curation, quantity estimates, license,
title/revision fields and semantic metadata. A nonpersistent ORM query expression
holds this projection; the archived column is deferred with raiseload. Offline
commands retain the full-data query by default. Explicitly loaded or edited full
data takes precedence within the same Session. No migration or persisted source
change is involved. Asian source credits use the same response contract as the
previous four source types; this does not activate any new recipes.

On the frozen snapshot, serialized import JSON decreases from 10,916,393 to
6,012,293 bytes (44.92%). Live read-only PostgreSQL full and projected evaluation
both return 698 feasible recipes, 19,935 response bytes, response SHA-256
2201a37e50cd8fe42243f28e7b518e3cef4b89ebe611c376688b01e0e5f3719c,
and catalog revision
a5e467505fda5abb24edc6b6ba2d08e2a25694a9378055417fb101409a9bd7b1.
Three initial full loads varied from 12.7 to 40.7 seconds, but a subsequent full
load was 2.61 seconds; projected loads were 2.15 to 2.56 seconds. Network/time
variation prevents attributing the initial timing difference to this change.
Paired measurements and final development HTTP verification remain necessary.

The first DEVELOPMENT-only offline comparison covers 54 queries in 24 groups,
698 all-category and 335 meal candidates, with 1,151 blinded pooled pairs across
nine systems. MiniLM overview/method encoding plus queries took 94.85 seconds;
E5 encoding plus queries took 155.69 seconds. E5 research-process peak RSS was
688,742,400 bytes. Cross-encoding 20 full recipe pairs took median 2,121 ms after
MiniLM hybrid retrieval and 2,116 ms after E5 hybrid retrieval. These are local
research measurements, not target-service resource or relevance claims. Blinded
AI judgments are in progress; held-out text/results remain uninspected and no
model is selected. All rankings preserve the complete Phase 1 eligible set.

Antigravity CLI ingredient mapping is now explicitly user-directed. The current
model inventory lists gemini-3.8-flash-high and claude-opus-5-5-high, but no Argon4.
Mapping payloads contain public ingredient expressions and canonical food names,
units and known constituent tags only, without private code, customer data or
prices. Existing native mappings remain provisional until CLI assessment and
local validation. Japanese/Korean source review currently supplies 117/111
culinary candidates; Chinese translation/review remains incomplete. Published
license policies and their exceptions are recorded without a separate permissions
investigation or a blanket clearance claim. Nothing is promoted to development.

Intermediate verification: 633 backend tests passed, followed by three focused
projection tests including frozen numeric quantity evidence and same-Session
metadata edits. Ruff passed. A separate native agent reviewed the bounded
production diff across correctness/security/architecture/performance and found no
actionable defects; its identified test gaps were then covered by the additional
quantity/edit regression. Final full-suite/Flutter/Android/CI/deployment checks
remain outstanding for the completed milestone.

## Development continuation evidence (2026-10-15)

PR33 is open as a draft, unmerged. Committed increments through d7b38bd pass CI
and release-safety checks. Railway commit status confirms successful development
deployment83cf80e6-954b-4af8-af4c-e91236c523b1 for the same SHA; /health is ok.
These are intermediate checks, not evidence that catalog activation is complete.

Three alternating read-only SQL pairs returned identical response fingerprints.
Full/projected median load times were 2338.37/2398.22 ms and complete local
load/evaluation/serialization medians were 3233.50/3191.12 ms. The measured transfer
reduction remains44.92%; this experiment does not establish a latency improvement.
A further request-local text-binding cache was rejected: an independent repeat
showed only3.1% CPU/3.6% wall reduction and no numeric-budget improvement.

The first nine-system development pool now has1151/1151 blinded AI judgments,
including19query-specific grade overrides. Group-weighted nDCG@5 was.5150 for
released MiniLM,.5506 for raw MiniLM,.4910 for E5v2,.5441 for MiniLM-RRF and.5454
for MiniLM-RRF plus cross20. Thirteen of54queries had no grade>=2 pooled match.
These are fresh source-grounded AI metrics and cannot be compared directly with
the historical.646575 property proxy. No alternative is selected from this run.

An expanded14-system comparison adds same-text controls and pinned English BGE.
All original nine rankings reproduce exactly and all756query/system eligible ID
sets remain intact. The blinded pool grows to1421pairs, all assessed by the same
independent AI assessor, who has not inspected systems/rankings/metrics. BGE-RRF
scores.5573nDCG@5, an8.2%relative increase over released MiniLM, with usefulP@5.2125
versus rawMiniLM.2431. Selection awaits the expanded-catalog comparison.
BGE's official float model is133093490bytes; isolated warm query p50/p95 was
13.55/16.88ms and process RSS/peak261.3/289.5MB. Cold698-document indexes took
51.93s(v1)/67.53s(v2), each1072128vector bytes. These are local research figures.
The model follows [BAAI's pinned publisher contract](https://huggingface.co/BAAI/bge-small-en-v1.5/blob/5c38ec7c405ec4b44b94cc5a9bb96e735b38267a/README.md)
for CLS/L2 pooling and query-only instruction. No quantizer dependency was added.

Source handoffs contain117Japanese/111Korean/105Chinese culinary candidates;
ingredient mapping, duplicate checks and isolated import remain pending. Chinese
translations preserve all166raw results;134fully reviewed yield105viable and
29quarantined, with32surplus records pending full review. Candidate totals are not
active catalog totals. Held-out text/results remain uninspected, serving retrieval
is unchanged, and the live development catalog is still698browseable recipes.

## Preserved constraints

Phase 1 determines eligibility and every feasible ID remains reachable exactly
once. Phase 2 changes priority only, before stable pagination; no quality score
relaxes budget, pantry, dietary restrictions, exclusions or cook-now. Preserve
unknown costs, source-bound quantities, authorship/license credits and ordered
methods. No runtime acquisition/model download, cross-request price cache or
unbounded response/Flutter rendering. Preserve one five-card pager, farm design,
official icon, package/signing/updater and existing automatic main-merge CD.
