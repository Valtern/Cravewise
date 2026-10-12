# Phase 2 craving ranking and official mascot

Start: experimental 2605dea80b666d6536fd948d96e967a25fd8c994. PR 30 merged
as 86314d86; public release 0.5.7+18. Development health verified 2026-10-12.
No new branch, main merge, manual public release, billing change or production write.

1. Verify live catalog/deployment; preserve the Phase 1 snapshot and oracle.
2. Compare deterministic, lexical and compact pretrained CPU semantic ranking
   on fixed source-grounded diagnostics. Distinguish these from human judgments.
3. Add bounded optional craving input and ranking after Phase 1 feasibility,
   before pagination. Reuse content-addressed recipe vectors, bounded query cache,
   deterministic fallback and evidence provenance. No runtime model downloads.
4. Add transient Meals craving input, restriction guidance and cache identity.
5. Generate Android launcher assets from AppIco.png; inspect masks and densities.
6. Verify backend/Flutter/Android; publish research and costs/limitations; append
   one Word log entry preserving history; commit/push, open PR and verify CI and
   development deployment. Leave PR unmerged.

No training, vector DB or remote inference unless evidence justifies it. Recipe
representations use source title, ingredients and authored method, avoiding
pricing boilerplate. Agent-authored relevance diagnostics are preliminary;
independent human review remains a separately identified research requirement.
No migration expected. Acceptance checkpoints are in tasks/todo.md.

Completed 2026-10-12: implementation 4f8498a passed CI and exact Railway
development deployment verification. PR 31 remains open and unmerged. The Word
log gained one page; all 53 historical pages were verified pixel-identical.
See docs/research/phase2-development-verification.md for the verification record.

## Completed previous milestone

# Cooking and pantry experience and Phase 1 evaluation

Start: experimental at 25d761c, public 0.5.6+17. User authorizes development verification and an open PR; main integration requires a new approval.

## Contracts and implementation order

1. Freeze a read-only development snapshot and research protocol. Evaluate proposal RQ1 (constraint compliance) and RQ2 (scenario feasibility), preserving the distinction between estimated portion cost and checkout affordability. Use a separately implemented rational-arithmetic oracle, manually specified diagnostic cases, and fixed scenarios. Record failing pre-fix results before correcting defects.
2. Add request-only `cook_now` (strict boolean, default false), transient Flutter control and cache identity. All required canonical identities must be present, including water/seasonings; optional ingredients are ignored for presence but remain subject to exclusions/restrictions. Presence does not establish sufficient amounts. Existing saved preference payloads remain compatible.
3. Preserve instruction text and source sequence. Improve conservative action-boundary segmentation, with representative pinned methods and explicit ambiguity behavior. Move provenance to one accessible Source and credits disclosure without moving cooking warnings or losing credits/change notices/links.
4. Add a small pinned advisory relationship table for supported culinary forms, exposed through existing ingredient/requirement interfaces. Distinct identities, units, price and restriction semantics remain unchanged. Pantry discovery preserves specific selections; add grouping only if it helps more than existing search.
5. Run the independently specified benchmark, useful ablations and evidence sensitivity; publish protocol, scenarios, fixed snapshot/hash, expected outcomes, executable runner, JSON results and interpretation. Repeat runs must match without external HTTP.
6. Complete backend/Ruff/Flutter/Android safety verification, review a deliberate mutation, push coherent work to experimental and create PR 30 (or reuse the appropriate open PR). Check CI/Railway development, append one concise Word log entry, and leave the PR open.

## Boundaries and risks

No migration is expected; existing JSON supports evaluation and advisory data. No customer-time HTTP, model inference, embeddings, external training, recipe acquisition, price research or production data writes. Do not change branch history or create/delete branches. A culinary relationship is never availability proof. Frozen reference selection and quantity evidence must be independently audited, rather than accepting production output as truth. Report catalog coverage separately from correctness and record the proposal/operational distinction between zero spend and pantry identity.

The user has authorized routine engineering decisions and requested autonomous completion; checkpoints are local verification gates, not additional approval requests.
