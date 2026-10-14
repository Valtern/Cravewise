# Active checkpoint: 1,000 recipes and semantic intelligence

## Current continuation status: 2026-10-14, approximately 18:05 Taipei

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
