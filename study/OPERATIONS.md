# CraveWise Taste Study operations

This temporary website is separate from Flutter, the Railway API and its production
database. It compares real MiniLM with the existing `source-verified-top20-v1`
pipeline on the same frozen 888-recipe catalog (884 eligible with unrestricted
Phase 1 preferences) and existing Phase 1 implementation.
See [the study protocol](../docs/research/human-study-spec.md).

## Camber migration status 22 October 2026

Camber Student sign-in and single-L4 plan display were verified, but the one
owner-authorized L4 submission at 02:13 UTC was **rejected with code 1005**:
“Job creation is not available on the free tier. Please upgrade your plan.”
No job ID was returned, inventory stayed at zero and usage showed no job history.
Do not retry automatically, change engines to bypass this restriction or upgrade.
Camber must clarify/enable job access for the existing $0 Student account first.
Unattended cloud inference is **blocked**. No Camber jobs have been started. Remaining
allowance/overage enforcement, hosted create/cancel/deadline/usage interfaces,
actual L4 compatibility and new provider consent remain unverified. See the
[assessment and cutover gates](../docs/research/camber-migration.md).

The dashboard offers **Check Camber connection**, a read-only action that does
not start a node or spend agent messages. It reports sanitized CLI account and
job inventory metadata, not quota or proof of readiness. Run the same check with
`python study/admin/camber_status.py`. Complete official `camber login` through
the browser; never paste tokens into the dashboard, logs or Git. Check the
selected workspace's entitlement before any future compute submission.

The CLI stores its interactive token under WSL `/tmp`. This test's login vanished
between short WSL invocations; one held-open WSL shell retained authentication
for the controlled experiment. Renew with supported login when necessary. Do not
copy that token into source/configuration or treat the local session as hosted
service authentication. The documented `CAMBER_API_KEY` method remains an option
for a later verified hosted runner; it was not configured in this stage.
The admin now invokes WSL with `--exec`, preserving metadata arguments; default
WSL parsing had incorrectly returned CLI help and reported authentication unknown
even during a valid session. This fix does not enable job submission.

The laptop workflow below remains the actual provider until safe cutover is
verified. It has not been retired or used as a hidden fallback. The diagnostic
is not a hosted controller. Participant UI, consent, ranking, catalog and live
database remain unchanged.

## Host and local control

The website/API and isolated D1 database use the prepared Sites project
`appgprj_6ad6bfb38ad081919ff191f2787f2726`. No paid GPU service is required. Render
and Railway free web tiers supply CPU compute; they do not replace the CUDA worker.
Modal's attempted L4 deployment required a payment method and was stopped. No
Colab session was allocated. Laptop inference consumes local electricity and
requires this computer to stay awake with internet access during study windows.

The participant URL is
https://cravewise-taste-study.mochimochimaster123.chatgpt.site. Its landing
page is reachable by URL; study data requires a valid reusable key. The owner-only
local admin dashboard binds **http://127.0.0.1:8788**. Launch it by running
`study/admin/start.cmd` from this Windows checkout. Keep its terminal running.
The admin secret and worker secret are stored in
`study/.sites-runtime/admin-config.bin` using Windows user-bound DPAPI encryption.
The path is anchored to this checkout, independent of the working directory or
`LOCALAPPDATA`. The runtime folder is ignored by Git and excluded from publication.
An existing `%LOCALAPPDATA%\CraveWiseStudy\config.bin` is imported automatically
after successful decryption if the checkout configuration is absent.
They are not delivered to the browser, committed, or included in research exports.
Do not share that configuration or copy it to another Windows account.

After a laptop restart, run the same `study/admin/start.cmd`, open the local
dashboard, and press **Start laptop GPU**. Setup is persistent; existing participant
keys and study records remain hosted. Keep the encrypted runtime file and use the
same Windows account. No Codex session or setup process needs to remain running.

1. Open the local dashboard and generate a key for each participant. You can see
   active, maximum (50), and available counts. Generate 1–20 keys in a batch.
2. Copy each new key immediately: only its hash is retained. Avoid personal names
   in labels. Share the participant URL and that person's key yourself.
3. Press **Start laptop GPU**. Initial loading verifies the pinned model files.
   Check readiness before inviting someone to search. One comparison runs at a
   time. All model work travels through outbound HTTPS; no laptop port or tunnel
   is exposed to participants. Notes never go to the inference process.
4. Keep the laptop awake. The worker stops after 30 idle minutes, four hours total,
   or when its parent admin process exits. Restart it for another study window.
5. Press **Stop GPU** when finished. Closing the admin terminal also ends its
   worker. If the process is forcibly killed, the site's heartbeat expires within
   90 seconds and new searches stop. Pending jobs fail after ten minutes rather
   than returning substitute recommendations.

Keys work repeatedly until revoked. Each represents one stable anonymous record.
Sharing a key combines responses and a new sign-in invalidates the previous
session. Revocation blocks existing sessions on the next API request and preserves
consented data; withdrawal is a separate operation. A participant with a revoked
key can ask the researcher to use **Participant-requested withdrawal** with their
anonymous ID. Confirm the request, delete their records, and apply the returned
deletion marker to older exports.

Participants enter their key on every visit, refresh or new tab. There are no
remembered authentication cookies or local-storage tokens. Switching tabs locks
the page. Sessions have ten minutes of inactivity and a hard one-hour maximum.
Recipe/list/search notes save after a short debounce; wait for save confirmation
before leaving. Submitting a list locks its final judgment before the next list.

## Research inspection and export

The dashboard inspects recent comparisons and original notes and reports selected
success at five/any reviewed rank, complete selections, explicit top-five positive
judgments, reviewed depth, incomplete pairs and paired outcomes. Its recent-record
view is bounded; the full export includes every retained search.

**Download full JSONL export** obtains a manifest and one search at a time, then
assembles the download locally. Each line is one JSON object: manifest first,
followed by search records. This bounds hosted memory rather than loading every
recipe document for the whole study at once. SQL JSON columns remain strings;
parse those fields for analysis. Each search includes its original craving,
preferences, frozen recipe documents, full orders, arm mapping, model/source/catalog
provenance, explicit judgments and exact notes. Participant receipts omit internal
model identities to preserve blinding in later comparisons.

Never treat an unselected recipe as a negative. An explicit `unjudged` row may
contain a note without a relevance label. "None" concerns recipes reviewed, not
an exhaustive catalog assessment. Selected success is a lower bound; separately
inspect explicit positive top-five judgments and missing judgments. Use paired
searches and participant-level uncertainty for repeated participation. A single
friend's feedback is qualitative evidence, not population accuracy. Exclude guarded
queries and inference failures from model-quality claims and report them separately.

Research consent is required; future training consent is optional. Filter
`training_consent=1` for any future training and honor withdrawal markers across
all earlier exports. Keep exports private. The researcher's retention commitment
is 90 days: run **Purge records older than 90 days**, and delete corresponding
exported copies. The purge is an operator action, not an unattended deletion job.
Renew consent explicitly before extending retention. Anonymous withdrawal markers
remain only to correct previously exported data.

## Reprovision and verify

Use Python 3.11 and an isolated `study/.gpu-venv`, not the normal Railway runtime.
Install the backend and Transformers 4.57.6. Provision public pinned model files
with `backend/.venv/Scripts/python.exe study/gpu/provision.py`; large transfers
resume under ignored `.sites-runtime/`. `torch_wheel.py` provisions the official
PyTorch 2.11.0 CUDA 12.8 Windows CPython 3.11 wheel and verifies its publisher hash.
Install that verified wheel into `.gpu-venv` with `uv pip install --python ...`.
Run `.gpu-venv/Scripts/python.exe study/gpu/fit_check.py` for real inference,
membership, latency and memory evidence. Reduced batch sizes are recorded; hardware
and floating-point differences can change close ordering, so do not assume replay
identity with an A100. CPU fallback is disabled for the GPU arm.

The local admin configuration is provisioned through hidden stdin by
`study/admin/config.py`, using the published HTTPS URL and separately generated
runtime secrets. Lost configuration requires securely reprovisioning those secrets
and redeploying the same website; participant keys and records stay in D1.

If startup reports missing credentials, check the path printed in the message.
Run the dashboard under the Windows account used during setup. The persistent
checkout configuration is independent of `LOCALAPPDATA`; that variable is used
only for importing the old setup once. Credentials remain bound to the Windows
user. Do not put participant access keys into setup or
paste admin/worker secrets into chat. The launcher now exits with a setup hint
when the file is missing or unreadable, or decryption fails. Reprovision only if
the original encrypted configuration cannot be used.

For web development use the pinned npm lockfile and the Sites helpers described
in [README](README.md). Local D1 `.wrangler/state` and test `.dev.vars` are isolated
from hosted storage. Run Node contract tests, TypeScript checking, the built
preview's `tests/api_check.py`, backend tests, and actual browser/model checks.
The HTTP integration fixture uses synthetic local rankings exclusively for
access/data invariants; it is not recommendation-quality evidence.

## Close and remove the temporary platform

1. Pause new searches in the local dashboard. Existing feedback, download and
   withdrawal remain available.
2. Export JSONL and verify manifest search IDs against the exported records;
   inspect model/catalog provenance, judgments and original notes. Store a private
   backup within the consented retention period and apply withdrawal markers.
3. Stop the GPU worker and local admin. Confirm no study Python CUDA process, no
   Modal worker and no Colab session is active.
4. Keep withdrawal access available for the announced study closure period. Then
   remove only this Sites project and its separate D1 resources through Sites.
   Site deletion is irreversible; verify the export first and obtain explicit
   approval for deleting the hosted research records.
5. Remove local encrypted study configuration and ignored model/cache files only
   after they are no longer needed. Keep source, migration history and protocol in
   Git for reproducibility. Do not delete the Railway service, production database,
   Flutter application or the existing retrieval implementation.

The FastAPI throttle fixes and Neon runtime-role separation are independent
application protections. Keep them when removing this study. The D1 store and
encrypted study configuration do not use either Neon runtime credential. Do not
delete the protected Neon administrative/runtime connection files, revoke the
price job's role or reinstate the API migration hook as part of study cleanup.
If the application itself is eventually retired, use the separately approved
consumer-stop, credential-revocation and backup procedure in
[`backend/ops/README.md`](../backend/ops/README.md).

The security maintenance did not rerun participant collection or GPU inference.
The optional local `transformers` environment has outstanding advisory findings;
review them before accepting new model/configuration sources. The deployed
Railway API excludes that optional dependency. The maintenance record distinguishes
these findings from the API image's clean package-advisory scan.

Measured deployment, browser and GPU acceptance evidence is in
[`docs/research/human-study-verification.md`](../docs/research/human-study-verification.md).
