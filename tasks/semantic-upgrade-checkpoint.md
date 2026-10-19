# Active checkpoint: bounded Asian catalog and semantic intelligence

## Active 2026-10-19 synthetic known item benchmark

Research and documentation are complete on existing `experimental`. This entry
supersedes the historical delivery notes below. User explicitly authorized using
PR36, merging into main after verification, and publishing a new release through
the normal signed Android CD. Earlier leave-unmerged instructions are superseded.
PR35 was merged by its owner; work starts at main `3e3f053`. No new branch.

Implemented `backend/research/known_item`, protocol and final results. Uniform
hash sample: 120 distinct recipes, 240 Gemini 3.8 Flash High cravings; disjoint
24-recipe/48-query development and 96-recipe/192-query final splits. Both systems
search the complete identical 884-item Phase 1 pool. Actual `agy` model and normal
sandbox/plan permissions were used; all generation workers ended. Six style-pilot
queries were excluded before ranking. Caller quote validation repairs and generic
Crayfish-title handling are disclosed; accepted query wordings are unchanged.

Final input/audit committed `59b5424` before final scoring. A lint-only freeze
helper amendment is recorded; all 18 frozen source hashes match. The selected
PR35 GPU models, policy and runtime prompts were not changed or tuned. Final
source Recall@1/5/10: MiniLM 50.00/76.04/81.25%, GPU 75.52/92.19/96.35%; MRR
0.6122/0.8332. Paired R@5 gain16.15pp, recipe-bootstrap95%[8.85,23.96], Monte
Carlo sign-flip p~0.0002. Vague R@5 69.79/86.46%, complex82.29/97.92%.
This exceeds the known-item goal, not a general recommendation accuracy claim.
Final evaluation is consumed; do not treat it as fresh model-selection data.

24 final queries were source-audited before ranks:20direct/4ordinary inference;
five realism qualifications. Rank/system/origin-hidden alternative audit grades
29 cards across12 selected failure queries, with preserved reasons/evidence.
Known-item misses sometimes have valid alternatives, but GPU still fails meatloaf
oven/coating relations and black-bean presence. Of15GPU origin@5misses,1candidate,
1coarse and13final ordering. Default MiniLM remains; no serving/data/dependency
change. Next evidence should be blinded human-written cravings/top-five pools,
multiple valid answers, and relation/negation/comparison counterfactuals.

Final A100-40GB scoring completed once after a pre-inference503allocation failure.
Median/p95 1996.20/2390.01ms; peak10.06GiB, no document truncations. Server
checks confirm globally no active sessions,0assignments,0.00units/hour; balance
340.11->338.96. Do not allocate another GPU for reproduction or release.

Verified:1173backendtests,240new exact real-A100 policy order replays,240full
MiniLM orders through actual API/Phase1,3metric objects,all18source hashes,Ruff,
Flutter analysis/176tests and92Androidsafetychecks. Full-suite and actual-baseline
verification processes exited0. No model or external inference is needed in CI.
Word log appended ONE entry:61pages total; all60prior pages have identical text
and96dpi pixels,old XML bytes and16other ZIP parts unchanged. External DOCX final
SHA25635540354db076f1a2af190f5ea7a14990ade31dc7caffd55faeb0217d63f0068.

Delivery:PR36 https://github.com/Valtern/Cravewise/pull/36. Push completed artifacts,
wait final-head Backend/Flutter/Android-safety CI, then perform the authorized
merge preserving freeze commits and let main CI trigger automatic signed release.
Previous public release0.7.4+23/sourcePR35; next expected0.7.5+24, CD chooses.
Do not manually bump source version or duplicate publication. Verify final public
manifest/APK/sourcePR+merge SHA and API health. Never enable GPU by merging this
research benchmark. See `docs/research/known-item-retrieval-results.md` for detail.

## Latest: 2026-10-19 complete-request source verification

This supersedes previous delivery notes. Implemented an opt-in CUDA retrieval
path on existing `experimental`: Phase 1 -> original-query MiniLM/dense-sparse
head -> 0.6B reranker (80 max) -> 4B complete-source classifier (20) -> stable
remaining feasible tail -> pagination. The CPU deployment defaults to MiniLM;
`SEMANTIC_VERIFIER_ENABLED=false`. No recipe generation, RAG, index change or
recipe/database mutation. Model loading is offline and failures retain MiniLM.

Recipe-MPR and Stage-Aware Query Decomposition were read with actual source
implementations. Query planning added only 1.67 useful-P@5 points on the matched
verifier ablation, with no full-match gain; runtime planning is rejected. Primary
source review fixed names lost when imports store ingredient measures separately.
Selection commit `61312db` freezes code/models/config before opening held-out data.
No ranking changes followed the single confirmation. The held-out set is now
consumed and must not be reused as fresh test material.

AI-assessed development (24 groups, 281 pairs): MiniLM useful/full P@5
20.00%/4.17%; selected 39.17%/11.67%. Held-out (24 groups, 210 pairs):
15.83%/6.67% -> 37.50%/16.67%; useful gain 21.67 points, paired bootstrap 95%
[13.33, 30.00]. Useful-query coverage 13/24 -> 22/24, full-query coverage 6/24
-> 14/24. Raw grades, calibration, primary unblinded audits and conservative
sensitivities are separate. This is not independent human validation. Repeated
noodle/soup form and sauce errors prevent default promotion; recommend only a
controlled human-reviewed GPU trial. Auxiliary identity tags are not validated
error rates. Pineapple pizza with less cheese remains a catalog/evidence gap.

918 backend tests, 162 real-GPU order replays, Ruff, Flutter analysis/176 tests,
92 Android safety checks and seven read-only default-development checks pass.
All 48 held-out MiniLM full orders and six guards reproduce through real Phase 1
(884 all / 442 meals). Source hashes match the frozen selection. A100 ranking
median/p95 is 2.06/2.40 seconds, peak allocation 10.04 GiB; no recorded head is
truncated. These are batch measurements, not production concurrency results.

Documentation: `docs/research/stage-aware-retrieval-{protocol,results}.md` and
`backend/research/stage_aware/README.md`; configuration/dependencies are documented
in `.env.example` and `docs/semantic-cravings.md`. The Word log has one new page
(60 total); all prior 59 pages are text/pixel identical, original XML retained,
16 other ZIP parts unchanged. The new page was visually inspected.

All Colab A100 runs are terminated. Final server check: zero active sessions,
zero assignments, 0.00 units/hour; CLI balance 344.20 -> 340.11 units. No provider
assessment or model campaign remains active. Delivery is through existing
PR35; final-head CI status and links are recorded there. Leave it unmerged and publish no
release. No significant functionality was removed in this development stage.

## Latest: 2026-10-19 structured culinary retrieval

This supersedes delivery/pending-work notes below. PR34 was already merged before
the user's structured-retrieval request. Continue only on `experimental`.
The relation-aware heuristic is rejected: baseline nDCG@5/useful P@5
0.5506/0.2431, flat facets 0.5667/0.2403, relational facets 0.5484/0.2153.
Existing AI development judgments are reused; held-out evaluation remains unused.
Serving, indexes, Phase 1, recipe data, customer browsing and pagination unchanged.

Research/code/academic sources: `backend/research/structured_retrieval` and
`docs/research/structured-retrieval-{protocol,results}.md`. The 888-record audit
has 8,929 candidate facts; the primary AI source audit found 11 clear wrong-patient
links among 30 score-eligible claims in eight NHLBI recipes. One bounded no-tool
Flash High support run inspected only those public methods; 42/42 matching source
spans are provenance checks, not extraction accuracy or independent human gold.
All 24 first-English development queries have expanded 884/442-scope examples.

711 backend/19 new cases, Ruff, Flutter analysis/176 tests, 92 Android checks and
seven development HTTP checks passed. Eight computational artifacts exactly
reproduce. One Word entry appended; all previous 58 pages are text/pixel-identical
and the document now has 59 pages. Final remote CI links are on the new research
PR. No provider job or model campaign remains active. Do not activate these
unvalidated facts, open held-out material for this failed candidate, merge or
publish a release. Next useful work is independently validated product/mixture
relations and query identity/logical scope, before another ranking campaign.

## Latest: 2026-10-19 recipe representation study

This supersedes the PR-state and pending-work notes below. PR #33 was already
merged before the new request. Development stays on existing `experimental`.
The new, bounded three-candidate MiniLM study rejects promotion: baseline
nDCG@5/useful P@5 0.5506/0.2431; compact 0.5418/0.2167; source forms
0.5337/0.2056; all-but-top 0.4998/0.1986. Evidence reuses 1,421 previously
blinded AI labels, not human ratings; all comparisons are development-only.
Held-out evaluation remains unused. Serving/indexes/Phase 1/pagination unchanged.

Full protocol, quantitative findings and next direction:
`docs/research/representation-study-{protocol,results}.md` and
`backend/research/representation_study/README.md`. All 24 first-English
development queries have expanded-catalog source examples; scopes remain
884 all / 442 meals. Six research-boundary tests plus the full 692 backend,
Ruff, Flutter analysis/176 tests and 92 Android checks passed. One concise
Word entry was appended; all 57 previous pages are text/pixel identical.
Research commit 96c2f05 is pushed; delivery is on PR #34. Seven read-only
development checks passed. Final-head CI status is recorded on that PR.
Do not resume the old catalog expansion/model campaign or merge/publish Android.

## RESUMED: 2026-10-19 (supersedes all historical status below)

- Use existing experimental only; PR #33 already exists and stays unmerged.
- The user made 1,000 optional. Ship a bounded useful Asian addition; do not
  restart exhaustive mapping, held-out labeling or routine Codex subagents.
- Local accepted bundle: 186 recipes (72 Japanese / 63 Korean / 51 Chinese),
  218 new canonical ingredients. Frozen candidate decisions retain 147 holds.
- Isolated replay: 702 -> 888 active, 698 -> 884 browseable, 335 -> 442 mains
  and breakfasts, 708 -> 926 ingredients. Existing recipes/prices unchanged;
  second activation adds zero. `backend/research/asian_catalog/catalog-audit.json`
  records full unique traversal and numeric-budget coverage limitations.
- Index regenerated offline for all 888 recipes, reusing baseline vectors.
  MiniLM retained. Weak-match cosine ordering now keeps the explicit low-confidence
  status; Phase 1 hard constraints and inference fallback remain intact.
- Implementation is committed/pushed: 13167a2 bundle/index, cc6733f ranking fix.
  CI push 39189412024, PR 39189415104 and Android 39189415150 passed.
  Railway development f628ec3a-a9b5-40d1-b41e-2aebb67ed688 serves cc6733f successfully.
- Guarded development activation completed: +186 recipes / +218 ingredients,
  no existing recipe or price changes. Repeat dry run adds zero. Production unchanged.
- Live HTTP audit passed all 54 requests: 884 unique reachable recipes, 442 meals,
  same eligible IDs under craving and all five tested hard-constraint scenarios,
  final page four cards. Median/max 5.77/9.32 seconds includes client network.
- Local final validation: 686 backend tests, Ruff check/format (163 files),
  Flutter analysis, 176 Flutter tests and 92 Android release-safety checks pass.
  Historical catalog diagnostics now read their frozen original vector artifact.
- Finish by committing these delivery records, waiting for final CI/development
  status, appending the ONE concise Word entry and marking PR33 ready for review.
  AI-only development relevance evidence and weak numeric budget coverage remain
  explicit limitations; no physical Android performance claim.
- No model/CLI worker is running. Old provider-denied batch05 remains quarantined;
  prepared supplemental review is undispatched and is not a release gate.

## Historical checkpoint (paused state below is obsolete)

### PAUSED BY USER: 2026-10-15

The user explicitly paused this session because of token consumption. Stop all
milestone work until the user resumes. Do not start further CLI/model/agent jobs,
tests, commits, deployments or review workflows while paused.

LATEST SCOPE CHANGE for the next continuation: the user said it is fine not to
reach1,000 and that this work has been too conservative. Prioritize shipping
usable Japanese/Korean/Chinese dishes in the customer-facing catalog, report the
actual achieved count, and defer unresolved candidates instead of making their
complete adjudication a release gate. Phase1 honesty and source provenance still
apply. Do not resume an exhaustive1000-target review pipeline automatically.

Latest saved state:

- experimental HEAD f6b979339a9baf15ba9b4c91abafa0e46ace8007, pushed; PR33 is
  OPEN/DRAFT/UNMERGED. Latest committed CI/Railway development status is green.
  Catalog still698browseable/335meals/708ingredients; no Asian activation yet.
- New LOCAL work: offline Asian acquisition scripts, source-boundary method
  formatter/audit, README and18fixture tests under backend/research/asian_catalog
  and backend/tests/test_asian_methods.py/test_asian_sources.py. All682backend
  tests pass (P/backend-asian-methods-tests.xml). Ruff lint passes; recheck format
  once after final edits before the next commit. This local work is NOT committed.
- method-layout-audit.json verifies preservation of action/note words and order
  across111Korean+105Chinese methods. No sentence splitting. Native source action
  boundaries, nested bullets, temperatures, times and notes are retained.
- Offline source-byte audit P/asian-source-byte-audit.json passed:587Japanese
  cached documents,234Korean documents,376Chinese pinned files; zero network
  calls and all hashes checked. China also matches its pinned Git blob identities.
- All3330initial mappings remain provisional. Original78-case JP/KR follow-up:
  pilot10cases had a complete strictly validated final recovered from an output
  limit, with explicit root review; six smaller FlashHigh batches (0,1,2,3,4,6)
  completed18more cases. Thus28cases have follow-up outputs, not final activation.
- IMPORTANT CORRECTION to earlier commentary: small batch05 did NOT merely write
  a plan note. It tried run_command echo "Testing shell access". Normal provider
  permission checks DENIED that off-task probe. It produced no usable structured
  mapping and remains quarantined. Do not retry/rephrase that denied shell action,
  bypass permissions, or label this failed attempt a completed review.
- Both bounded CLI workers have FINISHED/STOPPED: exec25063 and19515. No new
  continuation was dispatched. Original STOP_DISPATCH.json and raw failures remain
  intact. The old exec36984 pilot and exec6914source audit also finished.
- P/asian-mapping-cli/supplemental-flash-v1 contains PREPARED/UNDISPATCHED58cases
  in20batches, with10offline contract tests passing. It scopes33source alternatives
  to exact Chinese recipe occurrences, includes remaining required identities and
  new metadata conflicts. This full queue is NOT mandatory under the reduced scope.
  P/prepare-supplemental-asian-review.py reproduces its preparation; no provider
  call has occurred for it. All current bulk work uses gemini-3.8-flash-high.
- Root caught an unsafe proposed removal of chicken-stock-seasoning composition
  uncertainty. Official S&B product17978 declares wheat/milk/soy/chicken/pork;
  Youki Gara soup500g lists lactose/beef extract. Generic unspecified-brand stock
  cannot inherit absence claims. Those are formulation-variance evidence, not
  definite constituents of every recipe. Follow-up evidence is prepared; root
  must retain justified uncertainty if such a candidate is included.
- Twelve Chinese source-scope holds and required process water/oil decisions remain
  in ingredient-selection-root-overlay.public.json. Clear candidates can ship
  without resolving every hold. Unknown quantities/prices must remain explicit.
- Semantic14-system development comparison is saved; final selected architecture,
  expanded-catalog evaluation/index and held-out evaluation remain unfinished.
  Held-out text/results have NOT been inspected. Do not expand research scope.
- Mandatory ONE concise Word entry for this milestone remains unwritten. Final
  bundle/dry-run/activation, latest CI/deployment verification and final PR report
  remain unfinished. On resume, choose a bounded set of usable Asian recipes and
  move directly toward integration rather than further broad research.

## Current continuation status: 2026-10-15, approximately 10:10 Taipei

NEWEST STATUS (takes precedence over older session references below):

- HEAD f6b979339a9baf15ba9b4c91abafa0e46ace8007 is pushed on experimental.
  Research artifacts and reproducibility guards are committed (14cd6b2), followed
  by a formatter-only correction. CI38666941397/38666937503 and Android safety
  38666941401 passed. Exact Railway development deployment
  4b8bc516-5641-4152-a975-e08cd6e91dac succeeded for f6b9793.
- Verification:664backend tests, Ruff lint/format154files, Flutter analysis and
  176Flutter tests pass;92Android safety checks pass. Pagination fixture covers
  1,003IDs on201pages, max5cards/page, final3cards. No physical-device claim.
- ALL first-pass ingredient expressions now have structurally checked outputs:
  1,818JP/KR +1,512ZH =3,330distinct variants (2,131existing,999new-proposal,
  200unresolved mappings). These are NOT accepted canonical definitions.
  All55JP/KR v2 and38ZH v1 validated files exist. Original failures/raw data stay
  preserved. Three conversation-owned plan notes received explicit root review;
  ten invalid existing-name variants were corrected by a fresh FlashHigh call.
- P/china-source/translation/ingredient-selection-root-qa.public.json verifies
  exact joins/hashes/source choice spans for105recipes/2,067occurrences. Root
  found discarded pan-coating oil was excluded from purchase requirements.
  ingredient-selection-root-overlay.public.json now retains all52required
  process-medium occurrences and records one source-explicit20+10ml oil purchase
  sum. Its SHA256 is9e16197bf2309732433fee45ac601d18188499eae2fdcfcdbd0670d5825ca3d9.
  Twelve recipes with unresolved atomic/batch/amount scope are held;93Chinese
  candidates remain source-scope clear, still pending identity/branch review.
- FlashHigh adjudication pilot had an output-limit ERROR, but its authoritative
  final structured object is complete: all10cases/10variant decisions passed the
  unchanged strict validator and independent root culinary inspection. Recovery
  and ERROR status are explicit in adjudication-gemini-v2/batch-00.*review.json;
  no provider-status rewrite and no duplicate call. Original preparation's null
  enum schema400 error is also preserved. No quota/authentication failure.
- Remaining68adjudication cases were reduced to23batches, max3cases/call, under
  P/asian-mapping-cli/adjudication-gemini-v3-small/. Full per-case identity scope
  remains; root must check overlapping canonical definitions across ALL batches
  before acceptance. Model stays gemini-3.8-flash-high. Two bounded workers are
  active: exec25063(worker0), exec19515(worker1). Stop on failures; inspect outputs
  before restarting. Old exec36984 has finished; DO NOT restart its pilot.
- Still698browseable/335meals/708ingredients; no new activation, migration,
  production change, serving model change, model selection or held-out inspection.
  PR33 remains OPEN/DRAFT/UNMERGED. Word milestone entry is still outstanding.

LATEST USER DELEGATION PREFERENCE (supersedes older agent plans): heavy routine
work must prefer Antigravity gemini-3.8-flash-high. Avoid routine Codex subagents
because they drain the user's Codex allowance. All native subagent work has ended;
root owns continuation/integration/review. The preference is saved in the user's
existing global AGENTS.md. Future routine CLI dispatch uses FlashHigh, not Low.
Prepared adjudication workflow has been switched from Opus to FlashHigh BEFORE
any adjudication calls; nine prepared batches/78cases, eight deterministic tests
pass. Original acquisition/mapping model IDs remain recorded honestly.

This update supersedes every older progress/session reference below. The latest
user asked whether work was already at PR opening: YES, PR33 already exists as
OPEN/DRAFT/UNMERGED; milestone/data activation are still unfinished. Root explained
that distinction and updated the PR body. Do not create another PR or merge it.

- HEAD7d762d85159a974aa520cfcbfe115d32a38318de, experimental. The additive Asian
  loader/cuisine/animal dietary guard is committed and pushed. 660 backend tests
  and Ruff passed; CI38663965165/38663961897 and release-safety38663964998 GREEN.
  Exact Railway development deployment7f84a0b8-d524-4bc4-87e3-5b07dd2c0060 SUCCESS.
- No activation/migration/price/production changes. Still698browseable/335meals/
  708ingredients. The new mandatory concise Word entry remains NOT written.
- Flutter analysis passed and all176tests passed. Pagination regression then
  strengthened to1003IDs/201pages/partial-final3cards; all4focused tests passed.
  92local Android release-safety checks passed; no release was published.
- JP/KR mapping workers59417/8117 have FINISHED; do not restart them. 55raw batches,
  53validated/1743variants including original61;75variants from batches12/22 remain
  quarantined for unexpected CLI plan-file writes. Raw outputs/statuses retained.
  Final-field draft parsing recoveries are logged, not provider redispatches.
- Chinese mechanical input frozen SHA
  74c4d3955a72d71445fbefb297911af49ae08b62bf92cb6b486620484304a53f:
  P/china-mapping-input.json,105recipes/2034foodoccurrences/1512exactliteralvariants,
  33tools excluded; inventory/quantity/method-stage roles remain explicit. ROOT
  P/map-chinese-ingredients.py adapts v2runner to38bounded batches. Pilot0complete;
  ACTIVE exec76311 batches1..19 and exec54541 batches20..37. Last26raw/24validated;
  batch04 unknown existing-name failure retained. Check actual progress first.
- /root/asian_catalog_integration owns scratch Opus adjudication PREPARATION ONLY
  for77provisional mapping cases. Queue P/asian-mapping-cli/native-audit-for-cli.json
  SHA bf16905941f09920685d1733dc4e643fb9977c86fa682b22328d853462329122.
  32metadata conflicts/27unresolved groups/12form-composition issues/6duplicate
  checks. Root must inspect bounded public-only payload/schema before CLI dispatch;
  no canonical acceptance yet. Cases include unripe papaya/honey/quail egg/soba/
  gelatin/mandu and recoverable explicit source alternatives.
- /root/china_translation_oct15 owns source-occurrence ingredient-selection review
  for105frozenviable candidates (no canonical assignments): distinguish active foods,
  inventory references and stage allocations; avoid double-cost/summing totals.
- /root/serving_projection_review owns JP native title/serving-heading enrichment
  and primary-source exact Japanese volume-unit proposals only. No frozen edits,
  density/count-mass guesses, core/Git/DB changes.
- All1421development blinded AI labels COMPLETE; old1151 unchanged except index
  remapping. New14-system metrics:currentMiniLM.5150/rawMiniLM.5506/BGE-RRF.5573;
  BGE-RRF8.2%relativegain but usefulP@5.2125 vs rawMiniLM.2431. No finalselection or
  held-out reads. Expanded catalog comparison remains necessary.
- Independent research review found/fixed manifest-unbound embedding cache, unknown
  query-override IDs and live lexical STOP dependency. 13focused research tests pass;
  guards now hash runtime/app/static metadata and freeze snapshot evidence clock.
  Verified NEW P/semantic-development-verified reproduces ALL756rankings and exact
  blinded-pool bytes after explicit known-model cache migration. Network forbidden.
  Repository research/semantic_upgrade now holds22files/~4.24MB including starting
  public snapshot/pins/verified14-system artifacts/AIlabels/metrics; still UNCOMMITTED.
  Historical evaluations untouched. Research/docs/checkpoint and one paginationtest
  change need coherent commits/push; research13pass adds4cases after660full run.

Latest root verification after that update: the combined backend suite is now
664PASSED (P/backend-research-tests.xml), Ruff clean. Pagination-only commit
2f10761 is local pending the next push. Chinese worker54541 finished20..37;
worker76311 was at17, with18..19pending. Source selection draft is saved at
P/china-source/translation/ingredient-selection-review.public.json(~2.6MB), but
its native agent hit an account usage limit during finalQA. Root must complete QA
from saved draft/script; do not claim that draft fully validated or redispatch
already completed source translations. Other agents are preparing adjudication
and Japanese enrichment; inspect saved outputs before any resume.

Next: finish source/CLI adjudication and Chinese selection; complete reviewed
canonical union and isolated bundle/idempotency/duplicate/budget audit; expanded
development comparison and blinded labels, selection freeze and held-out ONCE;
serving integration/index; final development activation and CI/deployment/HTTP;
Word/technical reports; PR33 ready only after finished, OPEN/UNMERGED.

## Historical continuation status: 2026-10-15, approximately 09:00 Taipei

This section supersedes all older session and progress references below. The
milestone is unfinished. PR33 is already OPEN/DRAFT/UNMERGED:
https://github.com/Valtern/Cravewise/pull/33 . Do not create another PR or confuse
this with completed PR32/0.7.1.

- Branch experimental, HEAD d7b38bd128c12eaa8aa6e372792d1dd4c06d47e5.
  Both request-local price selection and operational import JSON projection are
  committed/pushed. PR CI38548504803 and release-safety38548504751 are GREEN;
  signed Android publication correctly skipped. Railway exact development
  deployment83cf80e6-954b-4af8-af4c-e91236c523b1 reports SUCCESS for this SHA;
  development /health returned ok. These checks cover committed increments,
  not the unfinished catalog/model integration.
- No new DB activation, schema migration, price changes, or production writes.
  Still702active/698browseable/335meals/708canonical ingredients. Mandatory new
  Word development entry has NOT been appended yet; append once after final work.
- Latest candidate sets:117MAFF Japanese,111Hansik Korean,105HowToCook Chinese.
  Candidates are NOT accepted/activated recipes. Chinese166raw translations,
  160strict English-complete,134fully reviewed/105viable/29quarantined/32pending.
  /root/china_translation_oct15 freezes reviewed method-only quantity handoff.
- ROOT mapping input P/asian-ingredient-mapping-input.json is frozen SHA
  b3487fae52bd048248a21ad9a94a66ea045a54697f82c4a14cded14c1b8fdcb9;
  JP/KR2741occurrences,896groups,1818literal variants,708existing food names.
  Original FlashHigh first61variants retained with exact output-limit ERROR and
  syntax-only recovery. Current P/map-asian-ingredients-v2.py uses55bounded
  remaining batches; raw outputs/statuses and schema validation remain separate
  from final culinary acceptance. Two CLI workers: exec59417 batches3..28,
  exec8117 batches29..54. Inspect actual outputs/processes before restarting.
  Final result.structured_output is authoritative: earlier finish actions can be
  provisional drafts. Parser corrected locally; existing worker processes loaded
  old parser. Recover their validation quarantines from final structured fields,
  never resend completed calls or alter raw evidence. Genuine metadata conflicts
  require adjudication. Only built-in finish tool is allowed; external tools reject.
- /root/asian_catalog_integration owns minimal asian ingredient/quality/bundle
  loader and storage integration plus focused fixtures; no Git/DB/deploy/datafiles.
  ROOT owns all bundle generation, final mappings, integration and activation.
- Fresh development labels COMPLETE1151/1151 blinded AI pairs at
  P/semantic-development-start/judgments-native.json;19query-specific overrides.
  Initial current MiniLM nDCG@5 .5150, rawMiniLM .5506, E5v2 .4910, MiniLM-RRF
  .5441. These are fresh source-grounded AI judgments, not human relevance or the
  old property proxy. No selected architecture; held-out text/results UNINSPECTED.
- /root/bge_model_comparison owns research models.py/experiment.py, running NEW
  P/semantic-development-bge (14systems) with immutable old cache copied. Official
  BAAI/bge-small-en-v1.5 floatONNX133093490bytes SHA
  828e1496d7fabb79cfa4dcd84fa38625c0d3d21da474a00f08db0f559940cf35,
  MIT/pinned5c38ec7c405ec4b44b94cc5a9bb96e735b38267a, CLS/L2/query-only prefix.
  No official int8; onnx quantizer dependency absent; no dependency installed.
  Scratch3contract tests pass, focused tests need incorporation in repository.
  Existing six research tests pass; final full backend/Flutter/Android outstanding.
- Read-only paired SQL profile P/database-paired-profile.json: three alternating
  pairs full2338.37ms/projected2398.22ms load medians, total3233.50/3191.12ms,
  identical responses. Projection reduces JSON44.92%, not a proven latency gain.
  Extra request-local text-binding cache rejected: confirmation only3.1%CPU/3.6%
  wall and budget0%gain. No production change for that experiment.

Immediate next work: finish/review mappings (including Chinese public expressions),
build isolated idempotent bundle/quantity/budget/duplicate audit; expanded semantic
comparison and new blinded pool labels; freeze selection then held-out ONCE;
serving index/integration; final checks, development activation/deployment evidence,
Word/repository quantitative documentation; update existing PR33 and leave UNMERGED.

## Historical continuation status: 2026-10-14, approximately 18:05 Taipei

This section supersedes historical running-agent/session references below.

- Latest user steering: Antigravity CLI must handle recipe ingredient mapping,
  using Flash3.8, Argon4 or Opus. Actual `agy models` lists
  gemini-3.8-flash-high and claude-opus-5-5-high; Argon4 is unavailable.
- No new DB activation, migration, price changes or production writes. Development
  remains702active/698browseable/335meals/708ingredients. Final PR OPEN/UNMERGED.
- Current HEAD still bd3ec7562f51c2b7c41a3e9ca39e03a0bc00edc1, CI
  https://github.com/Valtern/Cravewise/actions/runs/38398228183 GREEN.
- Uncommitted production increment: query_expression serving_data projects eight
  operational JSON fields; archival data is deferred with raiseload. Offline
  commands default to full data. Loaded/edited full data takes precedence within
  a Session. Shared source-credit contract addsmaff/hansik/howtocook. No schema
  migration. See docs/research/semantic-upgrade-protocol.md for measurements.
- Full backend633passed (P/backend-intermediate-tests.xml), then one additional
  frozen-quantity/same-Session regression added: all3projectiontests pass. Ruff
  passes; native independent read-only diff review found no actionable defects.
  Final full-suite/release/Flutter/deployment checks remain outstanding.
- Snapshot gzip FILE SHA7874257e7e410552f4cfd1a67c73259d795d9f400952ba08b9b6fde0830658ab;
  decompressed snapshot SHA c01af... below. They identify the SAME snapshot.
- Import projection reduces snapshot JSON10,916,393->6,012,293bytes(44.92%).
  Live full/projected read-only responses EXACT SHA2201a37e50cd8fe42243f28e7b518e3cef4b89ebe611c376688b01e0e5f3719c,
  698feasible/19935bytes. Initial network timing12.7-40.7s was unstable; laterfull
  2.61s,projected2.15-2.56s. Do NOT claim90% latency gain. Need pairedmeasurements.

### Frozen source handoffs

- P/japan-source/review/accepted-candidates.json:117culinary candidates,
  SHAa1d65058ee0ad5d8bdfc89861061b64ddf509bf290dbce20f9d3b8ce3ddb92b9.
  65main/32side/12dessert/7snack/1breakfast. All245decisions;1093mappednative
  rows615exact/478null;146newidentityproposals.87explicitsourcecorrections across
  45recipes; all490HTMLhashes/originals/regeneration verified. PublishedPDL and
  thirdparty/provider exceptions recorded without separate permissions gate.
  Lamb/gelatin animal constituents must not receive vegetarian/vegan labels.
- P/korea-source/identity-ready-candidates.json:111culinary candidates,
  SHA09b85ea6d946cb9e629cc050ba908e9bf923c50ea3653641974a3d68c67fa132.
  76main/21side/6snack/4breakfast/3beverage/1dessert.123newformproposals.
  Full199ledger:116reviewed(5unresolved),54quarantine,27reserve,2pufferfishreject.
  Activeingredients separatefromcomponentreference parents; don'tpricedouble.
  Handoff/manifest/validation preserve literalspans/originalmethods/licensepolicy.
- Chinese:68translations allfullyreviewed;51viable/17sourcequarantines.98remaining.
  RawpublicHowToCook166frozen; repairs andEnglishQA saved separately. Translation
  source_measure literal, quantity/unit=null for subsequent local exact parsing.
  Native canonical mappings are NOT final; user requests CLI mapping.

### Current jobs and agent ownership

- /root/china_translation_continue owns P/china-source/translation only. After
  explicit runtime access, batch08b is running ONE public CLI translation worker;
  check current process/artifact state before resuming. Never duplicate batches.
- /root/blinded_judgments_continue owns local DEVELOPMENT judgments only.
  P/semantic-development-start/judgments-native.json205pairs assessed at last
  update;1151total. No algorithms/rankings/heldout read. These are blindedAI, not
  human relevance. Actualqueries+source spans guide0-3rubric, unknowns stayunknown.
- Source/mapping oldagents ended. Mechanical JP/KR input prepared at
  P/asian-ingredient-mapping-input.json(2,200,414bytes),SHA
  b3487fae52bd048248a21ad9a94a66ea045a54697f82c4a14cded14c1b8fdcb9.
  2741foodoccurrences/896expressiongroups/1818variants;708existingfoodnames and
  269provisionalnewproposals. No privatecode/customer/prices/credentials payload.
- ROOT owns P/map-asian-ingredients.py and P/asian-mapping-cli/.23preparedbatches,
  40groups/batch. Actual FlashHigh mapping batch00 launched17:58Taipei, execsession
  40606; no result yet at lastcheck. Input61variants; prompt/publicevidence+canonical
  foodnames,units,tags only. This user-directed payload was auto-reviewapproved;
  earlier privateCODE export rejection still applies to code. Do not duplicate
  dispatch. Finish batch00,validate output then startremaining batchesboundedone
  mappingworker +one translationworker. Errors/rawoutputs retained, no autoaccept.
- Full source and research artifacts remain uncommitted until integration. Shared
  source/native proposals require CLI decisions and primary validation. No new
  catalog bundle/ingredient/quality manifests have been created or activated yet.

### Completed initial DEVELOPMENT experiment

- P/semantic-development-start/{development-rankings.json.gz,
  development-blinded-pool.json.gz,development-run-summary.json,encodings.json.gz}.
  Nine systems:currentMiniLM/rawv1/multiview/BM25/MiniLM-RRF/E5dense/E5-RRF and
  eachhybridcross20.54queries/24groups/1151pooledpairs,all698/meals335.
- MiniLMindex+queries94.85s,E5index+queries155.69s,E5researchpeak688742400bytes.
  Cross20median~2121/2116ms; no relevance scores/selection yet. Heldoutuninspected.
- research/semantic_upgrade/experiment.py must encode missing baselinev1vectors
  fornewrecipes beforeexpandedcomparison; currentservingindexcoversbaselineonly.
  BeforechangingservingMiniLM, freezelegacyencoder/queryguard/representation so
  originalbaseline remains reproducible. Heldout currently only checks selection
  fileexistence; strengthenactualfrozenconfiguration/hashcontract beforefinalrun.

### Immediate remaining work

1. Finish CLI ingredient mappings and Chinese translation/source review. Validate
   variants/newidentityforms/tags/unknowns, combine>=302quality additions ifsupported.
2. Extend existing canonical/quality/bundle loaders minimally; preserve exact
   originals/decisions/licensecredits, isolated idempotency/preservation/budgetaudit.
3. Complete DEVELOPMENT blindedAIlabels, rerun onfinalexpandedcatalog, freeze chosen
   architecture, thenheldoutONCE. Preserve independenthumanvalidation limitation.
4. Paired SQL/HTTP performance, coherentcommits/push experimental, servingindex,
   fullconstraints/pagination/regressions; finalCI/Railwayexactsourcechecks.
5. OneconciseWordentryafterfinalevidence, repoquantreport,newPROPEN/UNMERGED.

## Historical setup notes (superseded where current status differs)

User brief: attachment 06d2d600-139b-4056-ba6c-b7b6c8c8b492/Pasted text.txt,
2026-10-13. Explicit Agent Skills and Antigravity delegation requested. Continue
until implemented/verified; final PR must remain OPEN/UNMERGED. Prior PR32/0.7.1
milestone is complete, not work to repeat. No production writes/manual release.

## Repository and completed increment

- experimental only; no new/switch/delete branches. Fast-forwarded a5561c1 to
  already merged main 97af74a without file changes.
- Committed/pushed bd3ec75: request-local shared ingredient/unit price selection
  and prospective plan/protocol. 619 backend tests pass. Ruff passes for changed
  production files. No price cache survives requests; price changes remain visible.
- Same frozen snapshot/local host warm medians: ordinary all 532.70->409.75ms,
  semantic all582.62->452.87ms, semantic meals345.36->264.50ms. All counts,
  ranking revisions and page bytes identical. No SQL/HTTP performance claim yet.
- docs/research/semantic-upgrade-protocol.md and tasks/plan.md/todo.md describe
  contracts. Source-acquisition and semantic-research files are still uncommitted.

## Baseline / scratch

P = C:/Users/anton/.codex/visualizations/2026/10/12/01a12e65-98a2-7101-a00c-fbac51083532

- Explicit Neon project mute-resonance-49513350, DEVELOPMENT branch
  br-jolly-violet-b33yo61k (production is default; never implicit), neondb.
- Read-only SQL:702active/100inactive/708ingredients. Last known698browseable,
  335meals. Public manifest0.7.1+20 matches97af74a PR32.
- P/asian-catalog-start.json.gz is fresh guarded read-only public recipe/pricing
  export, SHA256 c01af3ce1d65b39c7d009a4245a0a4f2729b6047c387882441b034ad49e567ea.
- P/profile-semantic-start.py and semantic-start-performance.json,
  semantic-price-cache-performance.json preserve before/after measurements.
  All source/agent outputs remain outside Git until frozen/reviewed.

## Antigravity and active delegated work

- CLI C:/Users/anton/AppData/Local/agy/bin/agy.exe. Actual supported models
  gemini-3.8-flash-high and claude-opus-5-5-high. Authentication/model listing
  requires unsandboxed runtime access; ordinary print-mode tool calls stop at
  unavailable terminal approval. Do NOT disable permissions or use dangerous
  flags. Supply bounded source evidence directly for no-tool analysis.
- Automatic approval rejected exporting five local private repository source
  files. GitHub confirmed repository PRIVATE. That payload was NOT sent. Safer
  Opus analysis uses generic user brief only; keep private source/catalog local.
  Public pinned HowToCook source text may be sent to Flash for authorized review.
- Opus completed substantive generic architecture/methodology comparison:
  P/semantic-public-brief-output.json (conversation fe81ab55-30e2-463b-ba79-6bcc07eceeef).
  Claims are hypotheses/recalled facts, not code inspection or measured results.
- Native /root/japanese_acquisition owns ONLY acquire_japan.py and japan-source
  scratch. Discovered1365MAFF English recipes. First200 spanall47prefectures;
  Japanese originals linked198/200. Fullreviewfound~85-95strong; targeted~45
  everyday supplement underway. Published Public Data License1.0 plus thirdparty
  exceptions, regional committees/provider credits verified. Preserve source
  English/Japanese discrepancies; source-supported corrections need explicit
  provenance, no guessed measures. Final review ledger pending.
- Native /root/korean_acquisition owns ONLY acquire_korea.py and korea-source.
  Discovered/acquired199English institutional Hansik recipes across17pages;
  INTERNATIONAL KOREAN MENU GUIDE700 credits, published restrictive policy.
  All have ingredients/method groups. Conservative source ingredient segmentation
  and~120viable-candidate quality ledger underway. Quarantine pufferfish, raw
  meat/fish, unsafe fermentations/holding and conflicting measures. MFDS official
  API unrestricted published scope but keyrequired (sample5only); not bypassed.
- Native /root/chinese_acquisition owns ONLY acquire_china.py and china-source.
  HowToCook commit3dfa950f6daf0a5b311fc46619f1b559bac980c4, Unlicense.374Markdown
  recipes/816765bytes, no images. Frozen166shortlisted/17quarantined/23rejected/
  168notshortlisted. shortlist-candidates.json SHA256
  d2da9de496f261dba7a58e542ccac0d56fe4e48f1b27bda38781342432ef0cbb.
  Actual Flash translation coordination has begun under china-source/translation,
  max2CLIworkers, ~8recipes/batch, fifteen-minute timeout. Batch00session70251
  was active; native agent owns coordination. DO NOT duplicate dispatch. Public
  payload only, no private catalog/dictionary/code. Native numeric/sourcecoverage
  audit and final canonical review must precede acceptance. No translations or
  candidate are yet activated. Transient native capacity failures were resumed;
  inspect current agent/CLI state before retrying anything.

## Fresh evaluation and research models

- Flash query-author conversation2eb5d175-4560-4829-8a6d-3cd09f090436 completed
 108queries in48intentgroups,24groups/54queries each development andheld-out.
  Each group has2English paraphrases;12native Japanese/Korean/Chinese equivalents
  stay with their group. Primary has inspected DEVELOPMENT only. Do NOT inspect
  held-out text/results before final configuration/model/representation freeze.
- First draft rejected BEFORE any experiment for excessive exact-dish lookup and
  aspects adding unrequested ingredients. Generic revision has no catalog/system
  results/lexicon inputs. P/fresh-query-revision-output.json is acceptedrawresponse.
- research/semantic_upgrade/queries.py reproduces deterministic grouped split;
  queries-development.json, queries-held-out.json, query-manifest.json saved.
  Hashes normalize UTF-8 LF for Windows/Linux portability. First artifact test
  caught newline mismatch; fixed, focusedtestpassed. One test added since619full.
  Judgments are still uncollected; no fresh relevance gain established.
- research/semantic_upgrade/models.py explicitly acquires only pinned public
  artifacts; serving code never imports/downloads these research models.
  P/research-models/multilingual_e5: intfloat/multilingual-e5-small revision
  614241f622f53c4eeff9890bdc4f31cfecc418b3, MIT;118346824byte int8ONNX,
  SHA dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88;
  17082730byte tokenizer, query:/passage: prefixes, meanpool384d.
- P/research-models/cross_encoder: cross-encoder/ms-marco-MiniLM-L6-v2 revision
  233902d25c440f23af6f7d6e94d2946bac0bee0a, Apache2;23200716byteONNX,
  SHA c80a8b34256ea453093d612e3ac48d3d965a0c0a48c7906709af8b8e28461bf9.
  Tokenizer SHA d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66.
- Both model integrity/CPU smoke checks pass. E5short-query~3.9mswarm, load189ms,
  peakprocess582MB (model-onlyresearchprocess, not targetdeployment). Crossencoder
  two shortpairs~3.2mswarm, load99ms; needs realistic fullrecipe depth measurements.
  max_length256, one ONNXintra/interopthread. No model selection or serving change.

## Next work

1. Collect/validate source ledgers and actual Flash translation outputs. Curate
   toward>=302additional accepted recipes (~100JP/~100KR/~100ZH), not quotas by
   promoting uncertainty. Review canonical forms/aliases and crosscatalogdups.
2. Extend existing append-only bundle/mapping/quality loaders minimally. Freeze
   all original source/method/quantity/license/rejection evidence. Dry-run isolated
   catalog/preservation/idempotency/numericbudget audits; no DBactivationyet.
3. Build reproducible development-only comparisons: MiniLMv1, overview/multiview,
   lexical/BM25/RRF, E5, bounded crossencoder. Gather blindedAI/source judgments
   separately from human evidence, freeze selection, then run held-out once.
4. Profile real SQL/HTTP bottlenecks, preserve requestfreshness, integrate measured
   chosen ranking/index, verifyconstraints/fullreachability/fivecards/performance.
5. Full backend/Ruff/Flutter/Android/artifact checks and review. Commit/push before
   shareddevactivation/migrations, open/attachPR UNMERGED, waitfinalCI/Railwayexact
   source/health/indexchecks. Append ONE concise Word development entry afterfinal
   evidence; Word has NOT been edited for this new milestone yet.

Do not claim public release or new catalog activation from source-candidate counts.
