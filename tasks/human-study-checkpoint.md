# Human craving comparison platform

## PERSISTENT LAUNCHER FIX — 20 Oct 2026

Config now lives at study/.sites-runtime/admin-config.bin (Git ignored, DPAPI
encrypted, 454 bytes), anchored to config.py rather than LOCALAPPDATA/CWD. Existing
legacy encrypted config verified and imported atomically; no secrets rotated.
Admin and GPU worker share this persistent loader. Five normal-Windows tests pass,
including migration followed by a fresh process with absent legacy file and a
different LOCALAPPDATA. Prior dashboard PID29312 stopped, GPU confirmed off;
exact start.cmd launched from C:/Windows in new exec session26576. Dashboard and
hosted key controls HTTP200 after restart. This was a process restart, not a reboot.
User can reboot then run start.cmd and start the GPU from the local dashboard;
no Codex process/setup is required. Do not delete the ignored encrypted config.
No model/hosted code/Word milestone changed. This supersedes prior config paths
and the previous admin session number below.

## STARTUP FOLLOW-UP — 20 Oct 2026

User reported missing config.bin when launching start.cmd. Existing encrypted
configuration was found under the normal Windows profile and authenticated with
hosted admin HTTP 200. Exact launcher now verified running: dashboard HTTP 200,
hosted key controls HTTP 200, missing local nonce HTTP 403. Original missing-file
state could not be reproduced; no credential recovery/rotation was necessary.
Added secret-safe setup messages for missing/read/decrypt errors and focused
regression tests. See verification report and operations troubleshooting.
Dashboard is RUNNING at http://127.0.0.1:8788 via exec session59030; GPU remains OFF.
Close its terminal/stop the verified admin process when finished. No Colab/Modal
work started. No website bundle, ranking policy or Word milestone changed.
This service status supersedes the stopped-dashboard notes below.

## COMPLETE — 20 Oct 2026 — final CI confirmed

User resumed after the laptop-shutdown pause. All implementation checks on
58bdd974143cb95a5066c0dfd3dc9819b1e52319 passed: CI39384072592 (Backend,
Flutter, Human study web) and Android safety39384072611. Signed release skipped.
PR37 https://github.com/Valtern/Cravewise/pull/37 stays open and UNMERGED.
Final changes only record verified CI/shutdown status and finalize the PR body.
No ranking code, deployed source, model, or Word history changed during this resume.

Website version5 remains deployed at
https://cravewise-taste-study.mochimochimaster123.chatgpt.site/.
Local admin/GPU/preview remain stopped; no compute started on this resume.
To begin participant testing, run study/admin/start.cmd, open127.0.0.1:8788,
generate one reusable key per participant, and press Start laptop GPU. Keep the
laptop awake/online. All50keyslots were free and all QA comparisons withdrawn at
cleanup. Read study/OPERATIONS.md for export, withdrawal, retention and removal.

Implementation, real browser/model verification, research/operating docs, and
exactly ONE Word milestone are complete. Do not append the milestone again.
All61previous Word pages remain identical; finaldocument62pages, proof in
docs/research/human-study-word-verification.json. No independent human ratings yet.
No paid GPU service, merge, tag, or Android release was performed.

This completion record supersedes every pending/paused instruction below.

## PAUSED BY USER — 20 Oct 2026 — laptop shutdown

This is the authoritative resume point; all sections below are historical.
User explicitly paused work to turn off the laptop. Do not resume until asked.

Implementation and documentation are complete and pushed on experimental at
58bdd974143cb95a5066c0dfd3dc9819b1e52319 (previous commit720dfc7).
PR37 https://github.com/Valtern/Cravewise/pull/37 remains OPEN and UNMERGED.
The working tree was clean before this local checkpoint update; this pause record
is intentionally saved locally without another push or CI run.

Site version5 remains deployed at
https://cravewise-taste-study.mochimochimaster123.chatgpt.site/.
Source077c33b451fa46641c18eddddb234f2ed99f95f5; deployment
appgdep_6ad711853c5c8191a9280236ae98948e succeeded. All QA data withdrawn;
participants0/searches0/activekeys0. No human quality improvement is claimed.

Shutdown complete: GPU worker and preview already stopped; verified local admin
PID37904 (study/admin/server.py) stopped for this pause. Ports5173/8788 have no
listeners. Colab last checked during this pause: sessions0/assignments0/usage0.00hr.
Modal last checked: no active apps. No scheduled continuation or GPU job created.
The hosted key gate stays online; live inference requires restarting the laptop
admin and GPU worker. Credentials remain DPAPI encrypted; models are cached.

Remaining on resume: check the existing GitHub CI runs, fix only actual failures,
update PR37 description with final CI results, and provide the final handoff.
Latest observed workflow39384072592: web job118499625303 SUCCESS; backend
job118499625198 and Flutter job118499625074 still running when paused.
Android workflow39384072611 succeeded; signed release skipped. Do not merge,
tag, or publish a release. Do not rerun the GPU fit or full tests without reason.

Word milestone is already appended EXACTLY ONCE and verified:62pages, all61old
pages unchanged. DO NOT append again. See docs/research/human-study-word-verification.json.
To restart local testing later, run study/admin/start.cmd, open127.0.0.1:8788,
generate participant keys, and press Start laptop GPU. No reinstall is needed.

## HANDOFF — 20 Oct 2026

PR37 https://github.com/Valtern/Cravewise/pull/37 is open on experimental → main,
UNMERGED. Initial implementation commit720dfc7; follow-up fixes only portable npm
lock metadata and six blank import separators. No existing scoring policy changed.
Site version5 source077c33b451fa46641c18eddddb234f2ed99f95f5 deployed successfully
as appgdep_6ad711853c5c8191a9280236ae98948e at the same public key-gated URL.
The first CI run passed1179backend tests and Flutter; clean-install/format fixes
reproduce and pass locally. Consult the PR's latest checks for final CI status.

Word milestone DONE ONCE,62pages; preserve it, do not append again. All61old pages
identical in text/pixels; proof in docs/research/human-study-word-verification.json.
All QA records withdrawn, activekeys0. GPU/previewstopped, localadmin8788available.
Colab server sessions0/assignments0/usage0.00hr confirmed again; no study GPU Python
process remains. Modal had no active apps. User starts GPU via local dashboard
before friend testing and generates/shares their own reusable keys there.
Source/models/downloads/runtime secrets remain ignored. No merge or release.
This handoff supersedes all pending/paused statuses below.

## IMPLEMENTATION COMPLETE — GitHub handoff pending — 20 Oct 2026

Site version4 LIVE: https://cravewise-taste-study.mochimochimaster123.chatgpt.site
Source f62d809576b1f434ae536f383bd1abc23b58f008; successful deployment
appgdep_6ad70c0ca4ec8191b054fec5563bba82, environment revision1.
Full fit and real hosted MiniLM/GPU comparisons passed; constrained live search
preserved58 IDs, unrestricted884. Final receipt restricts unseen arms/ranking
prefixes/documents; local D1 and hosted tests pass. UI download, exact notes,
rank7partial/none, refresh lock/resume, repeat preferences, zero strict pantry,
alternating order, 320/390/768/1280 layouts and final autosave race verified.

All THREE completed QA comparisons withdrawn, key revoked; hosted participants0,
searches0, active keys0, deletion markers retained. Downloaded QA receipt removed.
GPU worker and local preview STOPPED. Loopback admin remains available on8788;
generate keys and press Start laptop GPU to open a participant testing window.
Modal list empty; Colab server sessions0/assignments0/usage0.00hr verified.

Exactly ONE Word entry installed. 62pages total; all61previous pages identical
in text/pixels, old XML preserved and other16ZIPmembers unchanged. Final hash
e88f9c2646956723ddf5e9268237356926bc5747aacb4c57e422ad5509616c8c.
docs/research/human-study-word-verification.json records proof. DO NOT append again.
Packaged renderer unavailable (LibreOffice absent); hidden read-only Word PDF
export used, newpage62 visually inspected and clean. Marker already run ONCE.

8Node tests, tsc, builds, runtime audit0, local HTTP/D1, Ruff and adapter6pass;
full backend1179pass beforepause. Existing serving files remain unchanged.
All study code/docs staged on experimental, base/main a86e7cc, remoteexperimental
2895c3b. No new branches. Pending: final staged-file review, commit/push, create
appropriate new PR, attach artifact and verify CI. Leave unmerged/no release.
The earlier CURRENT/PAUSED records below are historical and superseded.

## CURRENT — 20 Oct 2026 14:08 Taipei

User resumed after the browser approval-review usage window reset. Browser access
works again. Site version 3 is LIVE at
https://cravewise-taste-study.mochimochimaster123.chatgpt.site.
Source 4801a9f1a2e9e5c765450f0e93b78b2ce6765467; deployment
appgdep_6ad6f900b2d48191b1b856ae8222a509 succeeded, environment revision1.

Both pinned models downloaded and verified. Full laptop fit PASSED all three
queries, 884 feasible IDs unchanged; GPU6.585–7.031s, peak allocated9,873,628,672B.
Artifact backend/research/human_study/laptop-fit-check.json records provenance.
Actual hosted 884-recipe pair, rank7partial/none, three explicit judgments and
exact recipe/list/overall notes verified in full researcher export. Strict-zero
empty pantry + vegan + garlic exclusion produced zero candidates and no GPU
inference; presentation order alternated. Current QA participant is disposable
2d427eae-8313-4a89-8138-77d7ad6326d3; key ID13e2ccfc-1b9d-4e3a-a4f1-fa40bccc73cb.
Withdraw QA records and revoke that key after final checks; do not count as human
ratings. Earlier failed upload QA participant already withdrawn/key revoked.

Observed14.2MB payload exceeded old12MiB bound: compact worker JSON +16MiB limit
fixed actual hosted persistence. Authenticated service clients use explicit
CraveWise user agents to avoid Cloudflare1010. V3 also fixes post-submit autosave
race, restored judgment save status, and separates failure/pending/guard metrics.
8Node tests, tsc, builds and runtime audit0 pass; grade-validation mutation caught
after strengthening the unit test. Adapter6pass again; full backend1179pass before
pause, existing serving files unchanged. No commit/push/PR or Word append yet.

Colab CLI NOW confirms no active server sessions, assignments0, usage0.00/hr.
Modal app list NOW empty. Laptop worker auto-stopped after30min idle; local admin
61144 and preview35668 may still run. Remaining: complete final V3 browser autosave,
repeat preferences, responsive widths and data receipt/export; cleanup QA; final
docs + one Word append preserving61pages; review/selectively commit on experimental,
push/new PR UNMERGED and verify CI. No release. Earlier records below historical.

## RESUMED — 20 Oct 2026

User confirmed Qwen finished and requested continuation. Inspected HEAD, status
and tracked diffs: still experimental at a86e7cc, with the same study changes;
existing backend/app/services files are unchanged. Preserve any audit changes
inside new files while completing integration. Resumed pinned model downloads
from saved ranges and restarted the existing local preview for verification.
The paused record below is historical; work is authorized to continue.

## PAUSED at user's explicit request — 20 Oct 2026 10:49 Taipei

User is running an OpenCode security audit that IS APPLYING FIXES in this same
checkout. They explicitly chose to wait for OpenCode to finish, then asked:
"just pause and create the check point, ill let you know when its finished".
DO NOT resume coding, publishing, committing, tests or experimentation until the
user says the audit is finished/resume. Do not overwrite or revert OpenCode fixes.
On resume inspect git diff/status/HEAD first and integrate the audit's changes;
previous verification applies to the pre-audit source, not arbitrary later edits.

No goals tool was used. No commits/push/PR/deployment were created in this stage.
HEAD is still experimental a86e7cc288868f2944ca1268b269bf2297c35f2d (merged PR36).
Own tracked modifications at pause: README.md and .github/workflows/ci.yml.
Own new paths: study/, backend/research/human_study/, its test file,
docs/research/human-study-spec.md, tasks/human-study-checkpoint.md.

All owned long-running work stopped for pause. Model downloader exec92134 was
interrupted; resumable verified range chunks remain. Local preview stopped via
study/scripts/preview.ps1 stop (last PID46768; pidfile may remain stale). No laptop
study worker/admin was started. Publishing-mirror npm install18302 had completed0.
No active task-owned GPU inference. Modal remains stopped/tasks0 from its failed
payment-method-gated deployment; no Colab session has been started on this task.
Browser tab1 still points at the now-stopped localhost preview; external website
is NOT LIVE. Do not represent the preview as a publicly deployed testing URL.

### Latest completed evidence

- Full backend regression: **1179 passed**, 198.60s, one existing TestClient/httpx
  deprecation warning. Use normal local-network permissions: sandboxed TestClient
  event-loop sockets hang. Session98153 completed0; no further full run needed
  until audit/integration changes justify it.
- **7 Node contract tests**, TypeScript check and production build pass. Local
  Worker+D1 HTTP tests pass all six groups (~40requests) including note drafts,
  paged receipt privacy and cross-owner denial. Last dummy browser QA key:
  CW-baf6ac20c561b727b0a28af9192f7329 (LOCAL TEST ONLY, not production).
- Real MiniLM executed in study/.gpu-venv: 884feasible, semantic, 5678.914ms for
  crispy chicken with creamy sauce; top5 Chicken Satay with Peanut Sauce,
  20-minute chicken creole, sweet-and-sour chicken, Barbecue Chicken or Turkey
  Salad, Chicken and Celery Stir-Fry. Not a human-quality assessment.
- CUDA PyTorch **2.11.0+cu128** official Windowscp311 wheel downloaded, publisher
  SHA256 verified and INSTALLED into study/.gpu-venv. Transformers4.57.6, ONNX1.23.2
  and editablebackend installed there. CUDA available, RTX4080Laptop detected,
  torch reported11,600,396,288free/12,878,086,144totalbytes at check.
- Actual CUDA Qwen0.6Breranker ran8realrecipes with batch1; output valid, peak
  **1,458,447,872bytes**. Full 4B verifier/pipeline FIT STILL UNTESTED.
- Windows user DPAPI encrypt/decrypt smoke check passed with dummy bytes. Actual
  local-admin secret config is NOT YET provisioned; no dashboard/admin E2E yet.

### Downloads at pause — preserve caches

Reranker model1.19GB and tokenizer/config files fully verified. Verifier shard1
3,957,900,840bytes fully downloaded and verified. Shard2 3,987,450,520bytes only
partially downloaded (~1.6GB completed ranges at pause); shard3/config/tokenizer
still pending. Ignore older .part prefixes; .ranges holds resumable chunks.
Resume only with backend/.venv/Scripts/python.exe study/gpu/provision.py.
It rechecks final publisher hashes and skips completed files, no need to redownload
the wheel or reranker. Wheel/cache files are ignored under study/.sites-runtime/.
Then run study/.gpu-venv/Scripts/python.exe study/gpu/fit_check.py for 3realcravings,
full-pool membership, both top5s, latency and VRAM, plus zero-budget/strict-empty
pantry guard. It writes .sites-runtime/laptop-fit-check.json. The user confirmed
Colab A100 for long compute; this short fit must run on the laptop to test its VRAM.
No long evaluation/training is required for this platform task. If using Colab
later, ensure ALL sessions are stopped afterward.

### New implementation/security work since older checkpoint

- Same frozen ranking classes/prompts/pinned models; smaller batches1+1 only,
  TF32off, fp16SDPA, fresh GPU scoring per comparison, provenance records hardware,
  precision, source hashes, model revisions and timing. No existing frozen serving
  .py changed by this agent. Audit may change them; recheck on resume.
- Outbound authenticated job queue with heartbeat90s, exclusive lease10min,
  atomic50search/day, paired publication and no substituted GPU results.
- Local key admin: max50active, generate1–20, prefix/count/use history, revoke,
  intakepause, inspect/export, retentionpurge and participant-requested withdrawal
  (including revoked keys). Last manual-withdrawal endpoint/UI needs dedicated
  test. Parent-bound worker auto-stops30minidle/4hmaximum.
- Strict participant memory-only session, re-key refresh/newtab/tabhide, idle10m,
  hard1h; revocation rechecked each request; repeat login invalidates old session.
- Original recipe/list/search notes, debounced drafts, locked submission, rank
  validation, blind sequential arms, top5+5paging, constraints, repeat prefs,
  withdrawal cascade and tombstones. Participant receipt omits model identities.
- Export now manifest + ONE SEARCH per cloud request; local dashboard/browser
  assembles JSONL. Prevents accumulating every recipe document in Worker memory.
  Researcher inspection bounded to latest50searches/500individual judgments; all
  records available through export. Explicit positives at5 reported separately
  from rank of chosen recipe; unselected/unjudged never automatically negative.
- Added StudyValidationError type instead of regex error-message matching; rejects
  non-object JSON and inherited preference names. Worker API body bounded12MiB,
  others64KiB. Read/drain body BEFORE early authorization failure is necessary
  to avoid the reproduced local HTTP gateway stall. Reconstruct Request from URL,
  method, headers and bounded buffer, not from a previously consumed Request.
- CSP/frame/type/referrer/permissions headers, noindex and CraveWise favicon.
  Offline session UI and metadata30srefresh. Draft-note save indication/rapid-hide
  behavior and all mobile result flows still need browser QA.
- Dependency audit found starter vulnerabilities; fixed Next16.3.4→16.3.8,
  eslint-config-next16.3.8, miniflare sharp0.35.5 and overrides baseline-browser-
  mapping2.11.0, fast-uri3.1.8, source-map-js1.2.2. Initial ETARGET was stale npm
  metadata: official endpoints confirmed releases and --prefer-online resolved.
  npm audit --omit=dev after patched install reports **ZERO vulnerabilities**.
  Full dev audit still optional/remaining. Do not rerun broad npm audit fix (slow
  graph resolution); use existing patched lockfile. Main install14040 completed0.
- Source formatted with pinned Prettier3.8.1, Python with backend Ruff config;
  latest Ruff check0. Recheck format before CI. CI now adds Human study web
  (Node24/setup-node@v7, ignore-scriptslockedinstall, Node tests, tsc, build, audit)
  and includes study Python in existing backend lint/format scope. Not pushed yet.

### Publishing state and secrets (never print credentials)

SiteID unchanged appgprj_6ad6bfb38ad081919ff191f2787f2726, version0/custom owner-only,
NOT PUBLISHED. Native creation/credential/secrets objects remain in functions store
studySiteCreation, studySourceCredential, studySiteCurrent, studySecrets if retained.
Source credential expired02:33UTC; mint a new one for SAME ID when resuming publish.
If in-memory admin/worker secrets are lost, rotate Site env vars before first
deployment and securely provision DPAPI config; no hosted participant data yet.
Expected earlier URL was cravewise-taste-study.mochimochimaster123.chatgpt.site;
use actual native deployment response as authoritative URL, do not invent URLs.

Separate hosting mirror OUTSIDE Cravewise at:
C:/Users/anton/.codex/visualizations/2026/10/19/01a1526d-560d-7c82-94a8-b7c2672078b4/cravewise-study-hosting
Contains public source only, no ignored credentials/model/data. .git main is unborn,
no commit/push. Mirrors are stale after any subsequent source edits. Patched locked
dependencies installed884 successfully (session18302); execution profile portable,
same task-local npm.cmd shim under .sites-runtime/bin. Resync source after audit.
First Sites helper open attempt failed because empty new remote+checkout lacked
.openai/hosting.json; helper requires manifest even for first publication. Mirror
now has valid source manifest and ID. Do NOT modify managed helper to fix it.
Next use supported site-workflow helper with fresh credential via HIDDEN stdin,
commands build and archivePath; no valid prior opening `source` result exists.
This helper opens then builds/commits/pushes/packages only the separate mirror.
Never run it in main Cravewise repo (would risk uploading unrelated project files).
Native save/deploy after packaging; app key gate means landing needs public reach
per user request, not email invitations. Do not publish before user resumes/audit
integration. Native environment revision1 has independent admin/worker secrets.

### Remaining completion work after user resumes

1. Inspect OpenCode diffs/commits; coordinate scope, preserve fixes and revalidate.
2. Resume verifier download, full laptop fit, compare actual outputs, record
   batch/hardware differences honestly. Fix only evidence-backed failures.
3. Complete local admin provisioning/E2E, public Sites deployment+D1 migration,
   real queue worker/paired models, mobile320/390/768/desktop + notes/repeat/refresh/
   revoke/export/withdraw tests. Screenshot and preserve verification evidence.
4. Review security/code and appropriate checks/CI, validate final shutdown.
5. Final docs: study/OPERATIONS.md and protocol already written; add completed
   docs/research/human-study-verification.md and update log. README links added.
6. MANDATORY exactly ONE Word milestone append, preserve prior61pages, exact
   sentence "No significant functionality was removed in this development stage."
   No Word authoring/marker has started; preserve history. External source path/
   hash/renderer procedure in older notes/context. Do not write as if fit/deploy
   passed until measured.
7. Inspect PR situation, selectively commit OWN changes on experimental, push and
   create next appropriate PR (likely37) UNMERGED; attach PR to task; verify CI.
   GitHub CLI `gh` not on PATH/commonpaths; no binary found in scratch. GitHub
   connector search_prs/create_pull_request is available. Do not merge/release.

This PAUSED section supersedes every status/remaining-item statement below.

## CURRENT checkpoint — 20 Oct 2026 10:17 Taipei (supersedes older notes below)

Latest user selected LAPTOP GPU if real fit test passes; keep laptop on during
study windows. Railway/Render free tiers are CPU only; retain prepared Sites/D1.
Modal auth completed but L4 deployment rejected payment-method requirement. User
has $1 credit, so NO paid GPU/card. Modal app ap-wCyDNjgBmIDequoDxWsicx stopped,
tasks0 verified previously. NO Colab started. No Modal source retained (removed
uncommitted modal_app.py/deploy.py). No external billing provisioned.

Still experimental at main merge a86e7cc; all new work UNCOMMITTED. Existing
frozen app/services files unchanged. New study frontend/API builds and typechecks.
7 Node contract tests and 6 backend adapter tests pass. Local HTTP/D1 integration
test study/tests/api_check.py PASS (~40 requests, 6 invariant groups): auth/CSRF,
repeat-login invalidation, exclusive queue claim/idempotency, same-owner access,
blinded top5/second-arm guard, rank7partial/none, exact notes, locked submission,
participant receipt hides model identity, key revoke preserves research/blocks
session, withdrawal deletes data and session. Synthetic fixtures ONLY local;
not real model evidence. Some newer autosave/metrics edits need rebuild/retest.

IMPORTANT resolved local Worker HTTP hang: unread POST bodies before early 401
caused subsequent request stalls. route handle now drains BOUNDED raw body BEFORE
dispatch and reconstructs Request from URL+method+headers+buffer. Using a used
Request as constructor input threw500; corrected to URL. No further debug logs.

Frontend+API now use OUTGOING laptop queue: worker/heartbeat,claim,complete,failed
under independent worker secret. One job global lease10min, 50search/day atomic,
only reveal both completed rankings together. Failures never substitute MiniLM.
New local pipeline constructs same frozen model classes/policy, batch1+1, TF32off,
float16sdpa, cacheclear per search, records actual model/device/versions/timing.
Worker/metadata original sources remain server-side. Participant pages/receipts
omit model labels/scores. Local admin stdlibHTTP binds127.0.0.1:8788, Host+Origin+
nonce protected, user-DPAPI config. Generate/count/revoke max50active, raw keys
shownonce; local start/stop subprocess CUDA worker; export/inspect/intake/purge.
Worker parent check, 30minidle/4hmax automatic exit. DPAPI/config/admin notyettested.

Hardware RTX4080Laptop12GB, ~9.6GBfree; real GPU FIT STILL PENDING. Windows Torch
whole-wheel uv download interrupted after many GB, cancelled. Current resumable
downloads use bounded concurrent8MiBranges with final pinned publisher SHA256.
Model provision: exec session92134 (running), reranker1.19GB verified complete;
verifier shard1~1.6GB/3.96GB, 3shards total~8GB, remaining notyetdownloaded.
Torch official2.11.0cu128cp311Windows wheel2.75GB: session67511 running, ~1.07GB.
Both execute backend/.venv python scripts study/gpu/provision.py,torch_wheel.py.
All under ignored study/.sites-runtime/models,wheels. Existing partial prefixes
seeded .ranges caches; do not restart whole downloads or delete verified chunks.
Generic downloader study/gpu/verified_download.py finalhash gates acceptance.
Study/.gpu-venv now installed normal backendeditable+transformers4.57.6/ONNX1.23.2
via uv; NO TORCH INSTALLED YET. uvinstall session21408 complete0. Whenwheelcomplete
uvpipinstall wheel into study/.gpu-venv, then run study/gpu/fit_check.py (3real
cravings, baseline/GPUtop5,latencyVRAMmembership,strict0emptycase) and save evidence.
No GPU inference has yet run locally. Do not claim fit/improvement until measured.

Full backend1179test suite running session98153 with require_escalated local
networking enabled; alreadyprintingdots. Sandboxed suite hangs on first FastAPI
TestClient because event-loop sockets need normal local access; cancelled sessions
54568/72589. No code regression inferred. Appropriate next poll98153.

Preview now DETACHED hidden Node process PID40468 (may be updated by helper),
actualPID study/.sites-runtime/preview.pid; logs preview.stdout.log/stderr.log.
Start/stop/rebuild with study/scripts/preview.ps1 normal networkpermissions.
Stop before build (Windows locks dist). Helper .env.local dummy TEST credentials
copied to ignored dist/server/.dev.vars to inject Wrangler bindings. Production
secrets are functions store studySecrets, not these dummy values. `.env.local`
ignored. Local D1 migrations0000,0001,0002 all applied .wrangler/state.
Build helper npmshim PATH fixed as older notes. No local-only files publish.

CUA browser: studyTab var, tabID1/browser2 iab, http://127.0.0.1:5173, viewport
390x844 (effective375width withscrollbar), screenshot nooverflow preferences.
Consent/login tested viaUI with syntheticlocal key
CW-471247445639fa8edd87f071b4fdb4c2 (test-only; NOTproduction). Participant77de2f86.
After10mininactivity/refresh mustreenterkey. CUA documentation read; aftercompaction
call cua.rewriteDocumentation thenreuseexistingtab, no newbrowserselection.
Need320/768/desktop, results/details/notes/beyond/repeat/refresh QA, consoleerrors,
screenshots save via documented API. Resetviewportfinal,stoppreviewatend.

Native Site appgprj_6ad6bfb38ad081919ff191f2787f2726 unchanged, PRIVATE/custom owner
role owner, version0, NOTpublished. LatestgetSite stored studySiteCurrent. Creation
credential in functions store studySiteCreation (neverprint), secrets studySecrets
admin/worker. ManifestalreadyID+D1. Credential likelyneedsrefresh bypublication.
Must create separate hosting mirror outside main repo (scratch) and use Sites
sourcehelperhiddenstdinJSONcredential; nohelperGitintheCravewiserepo. PublicURL
expected cravewise-taste-study.mochimochimaster123.chatgpt.site storedearlier.
App-key gate userauthorizationreplacesemailinvite; changeplatformaudiencepublic
onlywhenappauthverified+readyforliveexternaltest. No invitations/emailscollected.

AGYCSS supporting task returnedempty with deniedread_file; nooutputused/nobypass.
Primarywrotestyles. NoAGYactive. NoCodexagents.

Still REQUIRED: finishdownloads/installGPUfit; testDPAPI/localadminconfig; real
queueworker/E2Emodels andmobileQA; securityheaders/UIoffline/notesautosavetests;
refinefailures. Ops/removal/researchdocs; auditdeps/code; commitpushNEWPR37unmerged
andCI; mandatoryONEWordappendpreserve61pagesEXACT, sentenceunchanged. Wordfilehash
andrenderdetailsoldernotes/priorcontext. No Wordauthoringorartifactmarkerstarted.

Older setup history follows; its Modal/remaining-implementation statements are stale.

Active request: attachment bc844f95-a48e-4095-b882-4b87b5801560, 20 October 2026.
User wants real mobile-friendly standalone web evaluation of MiniLM/GPU with
Phase1preferences, sequential blinded top5/beyond selection, complete/partial/none,
individual + overall original notes, anonymous consent/withdrawal, persistence,
researcher inspection/export, deployment, Word append, commit/push/PR unmerged.

Latest steering: Modal scale-to-zero with small spending limit. REPLACE EMAIL
INVITES with reusable keys created/counted/deleted from a separate localhost-only
barebones admin website. Friend enters key EVERY visit/refresh/new tab; no remembered
login. Expire inactivity and recheck key revocation on each authenticated request.
Deleting a key revokes access immediately but does not silently destroy consented
research data. No participant emails will be collected.

Repo clean start experimental2895c3b. PR36 is MERGED by user, mergeSHA
a86e7cc288868f2944ca1268b269bf2297c35f2d. Fast-forwarded experimental to it, no branch.
No work committed yet. Existing frozen serving Python sources must stay unchanged
or old benchmark hash tests fail. New adapter uses trusted internal limit copy to
capture all Phase1results from real recommend_from_candidates, no monkeypatch at
runtime. New backend tests6PASS (with mocked scorers; real MiniLM/GPU stillneeded).

Architecture: `study/` new Sites/Vinext frontend+server and isolated D1 database;
`backend/research/human_study/engine.py` real live inference adapter on the same
public catalog snapshot; `study/gpu/` planned Modal CPU gateway + GPU pipeline.
Specs: docs/research/human-study-spec.md. Server side full IDs/model/catalog/source
provenance; only neutral arm outputs to participant. Alternate randomized first
order per anonymous key. No original-note rewriting, no negatives from nonselection.
Guarded queries recorded as guarded, failed GPU never replaced by MiniLM.

Sites created ONCE, PRIVATE/not published yet:
project_id appgprj_6ad6bfb38ad081919ff191f2787f2726
expected_url https://cravewise-taste-study.mochimochimaster123.chatgpt.site
Manifest study/.openai/hosting.json has ID and d1 DB. Site credential result stored
in functions store studySiteCreation; studySiteId holds ID. Do not create again.
At publication use public reachable landing + app access-key protection per latest
user requirement (replaces email-only private access). No actual audience changed yet.

Sites skill read at C:/Users/anton/.codex/plugins/cache/openai-curated-remote/sites/1.0.1/skills/sites/SKILL.md.
Portable Windows profile. Dependencies installed887 successfully using task-local
npm.cmd wrapper study/.sites-runtime/bin/npm.cmd and PATH prepended for helper.
Native Windows npm helper shim resolved wrong path; wrapper invokes official
C:/Program Files/nodejs/node_modules/npm/bin/npm-cli.js. No global npm/HOME change.
All runtime/cache/envfiles/venv ignored. Local publishing mirror should be in
scratch OUTSIDE main repository so Sites helper does not push private whole repo.
Preserve study sources in Cravewise experimental; helper owns its own hosting repo.

Modal1.6.2 CLI isolated in study/.gpu-venv (not backend env). No existing account
credentials found. Official token-new flow launched next; capture returned session
and user sign-in URL, do not ask to paste credentials. Modal selected L4 24GB
fits~10GiB existing pipeline, maxGPU1/min0, short idle, actual cost to measure.
Official pricing checked20Oct: L4 $.000222/sec ($.7992/hr) + CPU $.0000131/core/s
andmemory $.00000222/GiB/s. Startup/idle warm billed; scale0 no compute. Starter
$30 compute credits/month but use Workspace spending limit small, e.g.$5 additional.
No Colab sessions launched on this task and none should be left running.

AGY delegation: gemini-3.8-flash-high verified available with elevated normal account
permissions, no permission bypass. One bounded CSS-only supporting task finished,
raw JSON scratch human-study-css-response.json, brief human-study-css-brief.txt.
Needs parse CSS response, inspect and apply. No main engineering delegated.
Scratch C:/Users/anton/.codex/visualizations/2026/10/19/01a1526d-560d-7c82-94a8-b7c2672078b4.

Remaining: most server/API/UI implementation, Modal deployment/auth + budget,
local key admin, tests/privacy/security, actual liveGPU and mobileE2E, D1publish,
cost/limits/operating+removal docs, mandatory ONE Wordappend preserving current61pages
(prior sourcehash38a5dd1a780c79a9bd3da313c9edbfca1f6dcab2207213ef24730faaaadfdddb
unless user changed it), commitpush/newPR37/CI; leave unmerged/noAndroidrelease.

Tools: functions has stored Site credential (never print), no global crypto in V8.
Can orchestrate tools.* and keep secrets in store without text. NodeRepl available
for secure random secret generation if needed; avoid outputting credentials. Site
source helper takes credentialJSON stdin through hidden-input PTY as skill requires.
