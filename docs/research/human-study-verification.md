# Live human retrieval study verification

## Authorized real submission follow-up 22 October 2026

At 02:13:30 UTC the official CLI submitted one single-node XSMALL GPU request,
running only `nvidia-smi` under a 20-second kill deadline. Camber rejected creation
with code 1005, “Job creation is not available on the free tier. Please upgrade
your plan.” It returned no job ID. A subsequent authenticated inventory reported
zero jobs; refreshed usage showed no job history and 0.00 hours. Student $0 and
Single L4 remained visible on the plan page. This concrete entitlement mismatch
blocks the migration; no alternative engine or paid upgrade was attempted.

Interactive CLI login was renewed through the supported browser flow and remained
usable while a WSL shell was kept open. Temporary token metadata explained the
previous local login loss; durable hosted authentication remains unverified.
No GPU command, frozen model inference, cancel, watchdog, quota or participant
cloud acceptance test actually ran. Runtime/billing and remaining allowance
cannot be reported as measured. The
[sanitized request/result record](camber-l4-probe-20261022.json) and
[migration assessment](camber-migration.md) distinguish the rejected submission
from a successful execution. The admin displays the refusal and remains read-only
for Camber. No live site/D1/consent change or historical-record write occurred.
The earlier readiness assessment below describes the state before this attempt.

The real admin check initially returned authentication unknown because WSL's
default command parsing swallowed CLI arguments. The `--exec` fix restored real
account/job JSON: authenticated, zero jobs, submission disabled. Its Windows/WSL
regression fails under the old invocation and passes after the fix. Local full
backend validation passed 1,273 tests with 24 PostgreSQL checks skipped; all 14
Camber checks passed, as did eight study contracts, TypeScript, Ruff and formatting
(243 Python files). Protected export hashes, copies and published aggregates
reproduced unchanged. These are software/diagnostic passes, not GPU acceptance.

## Camber readiness assessment 22 October 2026

Student-plan access was observed and official CLI account/job reads initially
succeeded. No cloud GPU job, fit test, cancel test or independent hosted execution
was performed because spending and lifecycle controls remain unverified. The
[migration record](camber-migration.md) distinguishes tested local diagnostics
from the outstanding cloud/consent/cutover gates. Original v1 deployment and the
seven audited comparisons remain unchanged. This is not a Camber acceptance pass.

20 October 2026. A separate mobile study compares live MiniLM with the existing
GPU pipeline. The participant site is
[CraveWise Taste Study](https://cravewise-taste-study.mochimochimaster123.chatgpt.site).
The local key dashboard runs at `http://127.0.0.1:8788` through
`study/admin/start.cmd`. See [operating instructions](../../study/OPERATIONS.md)
and [the protocol](human-study-spec.md).

This stage implements measurement infrastructure, not a new ranking policy or
an estimate of recommendation accuracy. Normal Flutter/Railway serving and the
existing Phase 1 and retrieval service files are unchanged. Engineering test
responses are disposable verification records, not human relevance judgments.

## Actual laptop inference

The RTX 4080 Laptop GPU passed the complete pinned pipeline with batch sizes one,
fp16 SDPA, TF32 disabled, PyTorch 2.11.0+cu128 and Transformers 4.57.6. Model loading
took 34.20 seconds. Both arms preserved the same 884 feasible IDs from the frozen
888-recipe catalog. No stored GPU experiment ranking or CPU substitute was used.

| Craving | MiniLM time | GPU refinement | Peak allocated VRAM |
| --- | ---: | ---: | ---: |
| Pineapple pizza, less cheesy | 1.996 s | 7.031 s | 9,695,242,240 bytes |
| Crispy chicken with creamy sauce | 0.752 s | 6.743 s | 9,757,855,744 bytes |
| Spicy tomato soup, not too sour | 0.550 s | 6.585 s | 9,873,628,672 bytes |

Maximum reserved VRAM was 10,349,445,120 bytes. These are three fit/smoke queries,
not sustained-load latency percentiles. JSON provenance, both top fives, pinned
model revisions, source hashes and device details are retained in
[`laptop-fit-check.json`](../../backend/research/human_study/laptop-fit-check.json).
Different hardware, precision and batches can change close ordering; this does
not establish exact replay of earlier A100 runs.

The outputs illustrate why human testing is needed. For the chicken craving,
MiniLM starts with Chicken Satay with Peanut Sauce; GPU starts with
Cheddar-Crusted Chicken. Its coating is relevant, but mayonnaise used to adhere
crumbs does not establish a creamy serving sauce. For pineapple pizza, GPU moves
Wholemeal Pizza above caramelized pineapple, yet includes pizza doughs and misses
the complete request. For tomato soup, GPU promotes Tomato Soup but still returns
tomato sauces. No top-five usefulness percentage is inferred from these examples.

## Verified data and access behavior

- The published browser generated a real paired comparison through the outgoing
  laptop worker. Hosted D1 retained both full 884-ID permutations and all immutable
  ingredient/method documents. The researcher export was fetched and checked.
- The first list was saved before the second appeared. A partial selection at
  rank seven and a separate none-among-five response retained their correct
  ranks and outcomes. Only three explicitly entered recipe judgments existed;
  the remaining recipes did not become negatives.
- Recipe, list and overall notes round-tripped with leading/trailing spaces,
  line breaks, punctuation and literal script-like text unchanged. Refresh
  required the key again and restored the current list and saved notes.
- The hosted strict-empty-pantry request, with explicit zero budget, vegan and
  garlic exclusion, returned zero candidates for both lists. GPU provenance
  recorded that refinement was skipped. Presentation order alternated on the
  second search. The ordinary Phase 1 implementation was called in both cases.
- A further live request retained a water pantry item, vegan restriction and
  garlic exclusion. Both systems preserved the same 58 feasible recipes; exported
  ingredients and dietary tags satisfied those existing hard controls.
- Final-version immediate note submission completed without a stale autosave
  error. Preferences persisted across repeat searches. Preferences and real
  result pages fit at 320, 390, 768 and 1280 pixels with no horizontal overflow.
  Recipe disclosures, rating controls and the privacy/download interface were
  exercised in the browser. A participant JSONL download completed.
- Local built Worker/D1 integration checks cover absent/wrong credentials,
  cross-origin login, malformed non-object JSON, repeat-login invalidation,
  ownership, exclusive lease claim, retries, second-list access denial, paging,
  grade/rank validation, submitted locks, blinded receipts, revocation and
  withdrawal. Researcher-assisted withdrawal also deletes existing search
  documents, arms and judgments after revocation.

Eight Node contract tests and TypeScript checks pass. A selection-grade mutation
initially exposed a missing unit assertion; the strengthened test now rejects
that mutation. Six adapter tests pass again after integration; the complete
backend suite passed 1,179 tests before the audit pause, and inspection confirmed
the existing backend service files remained unchanged on resume. Ruff checks and
formatting cover the study Python files. Production builds pass, and the final
runtime dependency audit reports zero known vulnerabilities. On implementation
commit `58bdd974143cb95a5066c0dfd3dc9819b1e52319`,
[CI run 39384072592](https://github.com/Valtern/Cravewise/actions/runs/39384072592)
passed all backend tests, lint/format checks, Flutter analysis/tests, and study
locked install, contract tests, TypeScript, build and runtime audit. The separate
[Android safety run](https://github.com/Valtern/Cravewise/actions/runs/39384072611)
passed; its signed release job was skipped. PR #37 remains open and unmerged.

## CI portability repair

The first PR run passed all 1,179 backend tests and Flutter checks, then exposed
two clean-environment issues. npm 11.19 required nested optional
`@emnapi/core@1.10.0` and `@emnapi/runtime@1.10.0` entries absent from the lock
generated with npm 11.6.1. Reproducing the failure in an isolated clean directory
and repairing the lock with npm 11.19 added those two records without changing
any existing package version. Strict `npm ci --dry-run --ignore-scripts` now passes.

Running Ruff from CI's `backend/` working directory also required six blank import
separators in the new files. Those formatting changes pass the full backend/study
lint and format scope; adapter tests pass again. Ranking behavior is unchanged.
The retained fit artifact records the actual source bytes at measurement time.
The repaired implementation passed the CI run linked above. Any later
documentation-only commit has its own checks on the PR.

## Observed integration failures and repairs

The first real hosted result was 14,229,990 bytes, exceeding the initial 12 MiB
worker input bound; small synthetic fixtures did not expose this. Compact UTF-8
JSON plus a bounded 16 MiB worker-only limit allowed the actual full result to
persist. Other mutation endpoints remain bounded at 64 KiB. Deterministic client
errors are no longer retried as transient upload failures.

Browser testing found a pending note-autosave request could arrive after final
submission and show a locked-feedback error despite a saved comparison. Final
submission now cancels pending debounce timers and waits for already queued
writes. Loaded judgments display their saved state correctly. Source/catalog
footnotes have a separate disclosure below the cooking method; original stored
documents are unchanged.

Export inspection exposed another blinding path: the original participant receipt
included the unseen second ranking. Receipts now include presented recipes and
delivered ranking prefixes only, and withhold the second arm until the first
answer is submitted. Real local D1 and final hosted endpoint tests verify this;
the protected researcher export still retains complete orders and source recipes.

Python's default HTTP signature was rejected with Cloudflare 1010. The local
clients now identify themselves as `CraveWise-Study-Admin/1.0` and
`CraveWise-Study-Worker/1.0`; authenticated requests succeed without weakening
platform settings. Cloudflare documents the
[browser-signature check](https://developers.cloudflare.com/support/troubleshooting/http-status-codes/cloudflare-1xxx-errors/error-1010/).
Windows packaging used Git Bash and GNU tar's `--force-local`, through the
unmodified Sites helper, to handle drive-letter paths. Only an isolated public
study-source mirror was published; no main repository history, model caches,
credentials or participant data were uploaded as source.

## Hosting and practical limits

Site project `appgprj_6ad6bfb38ad081919ff191f2787f2726` uses separate Workers/D1
storage. Version 5 is deployed from source
`077c33b451fa46641c18eddddb234f2ed99f95f5`; deployment
`appgdep_6ad711853c5c8191a9280236ae98948e` succeeded with environment revision one.
The landing page is reachable by URL; every study operation requires the app's
key/session authorization. Admin and worker secrets stay server-side or in
Windows user-encrypted local configuration.

No paid GPU was provisioned. Modal required a payment method, so its attempted
application was stopped. No Colab session was started for this platform stage.
The laptop must stay awake and online during participant testing; one GPU job
runs at a time, capped at 50 new searches per rolling 24 hours. The worker stops
after 30 idle minutes or four hours and is bound to its local admin parent.

Model inference is local; electricity, internet and the managed website's normal
hosting/storage allowances still apply. Each unrestricted comparison stores
about 13.5 MB of recipe JSON before database overhead. Export is one search per
request, assembled as JSONL locally, to bound hosted memory. This is appropriate
for a small temporary study, not an unbounded public evaluation service.

Keys are reusable until revoked, with 50 active slots. One key represents one
anonymous participant; sharing combines responses and invalidates the previous
session. Sessions are memory-only, require re-entry on refresh/new tab/tab hide,
expire after ten idle minutes and have a one-hour hard maximum. Notes save after
a short debounce; wait for confirmation or submit before switching away.

Research consent is required; training consent is optional. Retention/purge is an
explicit 90-day operator commitment, not an automated deletion schedule. Apply
withdrawal markers to previously exported copies. One participant can identify
useful failures but cannot establish population recommendation accuracy.

## Development history and final cleanup

Exactly one development entry was appended to the external Word history. The
document now has 62 pages; all previous 61 pages are identical by extracted text
and raster pixels at 96 dpi. The original document XML is preserved byte for byte
around the inserted entry, and the other 16 ZIP members are unchanged. The new
page was rendered and visually inspected. The packaged renderer reported missing
LibreOffice; an isolated, hidden, read-only Word PDF export supplied the render.
Hashes and comparison details are in
[`human-study-word-verification.json`](human-study-word-verification.json).

All three completed engineering comparisons were withdrawn, their reusable key
revoked, and hosted counts verified as zero searches, zero participants and zero
active keys. Anonymous withdrawal markers remain. No test judgment enters later
human analysis. The laptop GPU worker was stopped after verification; start it
from the local dashboard for participant testing. The loopback dashboard was also
stopped for the user's laptop shutdown; restart it with `study/admin/start.cmd`.
All 50 key slots were free at cleanup. At shutdown, Modal listed no active
applications and the Colab CLI confirmed no active server sessions, zero
assignments and 0.00 compute units per hour. No GPU or dashboard process was
restarted for the final CI/documentation handoff. No Android release or merge is
part of this stage.

## Dashboard startup follow-up — 20 October 2026

A user reported `FileNotFoundError` for the encrypted local configuration. On
inspection, the existing 454-byte file was present in the normal Windows profile,
decrypted successfully and authenticated against the hosted key endpoint. The
reported missing-file state could not be reproduced under that account. Running
the exact `start.cmd` succeeded; the dashboard and its hosted key controls both
returned HTTP 200, while a request missing the local nonce returned HTTP 403.
No credentials were rotated, and no GPU process was started.

Startup now explains missing, unreadable or undecryptable configuration without a
raw traceback or credential contents. Regression coverage includes the missing
file subprocess path, an actual Windows DPAPI round trip and corrupted credentials.
The dashboard was left running on loopback for the user to use.

The subsequent restart fix anchors configuration to ignored
`study/.sites-runtime/admin-config.bin`, shared by the admin and GPU worker,
instead of depending on the launching process's `LOCALAPPDATA`. Verified legacy
DPAPI ciphertext is imported once and persisted atomically; no plaintext secret
file or credential rotation is involved. Five focused tests pass under the normal
Windows account, including a fresh process loading after the legacy file is
removed and `LOCALAPPDATA` changes. The old dashboard was stopped and the exact
`start.cmd` launched afresh from `C:/Windows`; dashboard and hosted key management
both returned HTTP 200. This tests process restart, not an actual laptop reboot.
The new dashboard remains running; the GPU remains off.
