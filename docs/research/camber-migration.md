# Camber migration assessment and cutover gates

22 October 2026. **Cutover blocked; zero Camber jobs started; PR #40 stays open.**
This delivers read-only readiness diagnostics in the existing local admin panel.
The owner's merge authorization requires verified cloud execution, consent and
spending safety. Software tests alone cannot satisfy those conditions.

## Verified capabilities

The [official CLI](https://docs.cambercloud.com/docs/camber-cli/installation/)
was installed in Ubuntu WSL: **1.0.42, build 435f260**. The owner completed browser
authorization. Authenticated `me --output json`, `job list --output json --size 5`
and `engine list --output json` initially succeeded. Job inventory returned zero.
Engines include base, mpi, mesa, athena, nextflow, gromacs, lammps and openfoam.
No create/run/chat operation, application, agent or GPU allocation was started.
No credentials were copied into Cloudflare, GitHub or the participant application.

A later repeat at 01:45 UTC returned `authentication error: failed to get token`.
The diagnostic correctly reported authentication unknown and admission disabled.
The cause of that credential/session failure is unresolved; initial login success
does not establish durable server-side authentication. No token was extracted
from the plugin or browser to work around the failure.

The authenticated Manage Plan page showed **Student, $0, Current Plan, Single L4
GPU and 50 GB storage**. Personal usage showed no Jupyter history and Node Stopped.
The MCP workspace inventory showed personal selected. No workspace was changed;
actual submission-workspace entitlement must be checked before compute.

[GitHub Education](https://education.github.com/pack#camber) advertises forty CPU
hours, five GPU hours, fifty GB storage and fifty agent messages per month while
enrolled. The inspected account pages did not verify remaining GPU hours, renewal,
expiry or a hard-overage setting. The [general Free plan](https://www.cambercloud.com/pricing)
has no GPU usage and differs from Student. No paid trial, payment method, upgrade
or overage agreement was enabled. **Migration job usage: zero GPU hours. Remaining
allowance: unknown, not assumed five hours.** These are dated observations, not a
programmatically reconciled billing balance.

The [compute guide](https://docs.cambercloud.com/docs/compute/) describes a 24 GB
L4 and a `camber.mpi.create_job` example. The published
[Python reference](https://docs.cambercloud.com/docs/reference/python-api/) documents
Stash rather than a complete hosted job API. No similarly named third-party SDK
was installed as a substitute. The connected MCP exposes account/team/agent tools,
not GPU lifecycle or quota controls. No agent-message allowance was consumed.

## Exact blockers

| Gate | Observed evidence | Missing proof |
|---|---|---|
| Hosted execution | CLI create/get/list/logs exist | Supported server-to-server submission independent of the laptop |
| Cancel and deadline | CLI job help has no cancel command; create has no deadline flag | Programmatic cancellation, enforced maximum runtime and actual termination |
| Submission retries | No job submitted | Provider idempotency or reconciliation after uncertain creation |
| Free allowance | Student visible; five hours advertised | Actual remaining allowance, reset, usage API and acceptable paid-overage protection |
| L4 compatibility | Single L4 advertised | Real frozen inference, full orders, versions/hashes, memory and numerical comparison |
| Shutdown/watchdog | No GPU allocated | Durable-save shutdown, ten-minute idle fallback, maximum runtime and real cancel test |
| Consent | V1 names laptop processing | Camber disclosure and affirmative consent before future cloud transfers |
| Participant/admin cutover | Original site remains deployed | Tested continuation, reconnect/isolation and real Camber admission/emergency-stop controls |

These are unverified capabilities, not proof that Camber can never supply them.
No dashboard scraping, private-endpoint inspection/reverse engineering or browser
job automation was used. Public documentation and CLI help are the evidence.
A shell timeout cannot establish maximum billing time or cancellation during a
stuck startup. Closing a browser/terminal is not shutdown. Application estimates
are not a provider hard cap. Consequently no fit job was launched before those
safety requirements could be verified.

## Implemented safe preparation

`study/admin/camber_status.py` performs only official CLI account and one-row job
inventory reads. Windows can use Ubuntu WSL; other platforms use an installed CLI
on PATH. Every process has a ten-second timeout. Browser input cannot supply
commands. Raw stdout/stderr, account identity, job commands and credentials never
enter the response. Failures return a sanitized blocked report. Job count is not
GPU usage or remaining quota. Successful authentication cannot enable compute.

The nonce/origin-protected admin adds `POST /camber`, action `status` only.
Authorization precedes CLI access; start/create/cancel actions are rejected.
**CamberCloud GPU — cutover blocked** appears in the existing panel with an
explicit connection check. Page load, key entry and feedback do not invoke Camber.
This local diagnostic is not the required hosted job controller.

Laptop controls remain clearly labeled as the current provider. Removing the
only working inference path before verifying a replacement would prematurely
retire service. **No operational functionality has been removed yet.** Camber
admission/emergency-stop controls and laptop launch retirement remain pending.
No Camber serving path or hidden laptop fallback has been enabled.

## Required completion path

Obtain Camber-issued documentation for server-side authentication/scopes,
create/status/cancel, enforced deadlines, idempotency, durable results, actual
usage/quota and Student overage behavior in the intended workspace. Do not invent
an adapter against guessed endpoints or use a permanently running local CLI.

Retain Sites/Cloudflare and isolated D1. Persist accepted searches and unique
submission identities; admit at most one GPU job globally. Validate key, current
consent, request identity, intake and Phase 1/guard status before reserving a
conservative maximum budget. Key login, result browsing and feedback cannot start
or extend compute. Resolve non-GPU guards without allocating a GPU where feasible.

Retain reservations while submission is uncertain. Reconcile job identity/usage
before retrying creation. Unknown/stale quota, unreconciled jobs, repeated failures
or insufficient reserves close admission. Failed GPU work produces an explicit
failure, never a baseline substitute. A hosted watchdog must enforce the configured
hard runtime and ten minutes without legitimate pending/active inference. Durably
saved results normally end a discrete job immediately. Client heartbeats cannot
extend runtime; logout cannot cancel another participant's work. Reauthentication
can resume owned accepted work without weakening session lifetimes. The old
ten-minute lease needs a tested bounded asynchronous amendment; it is unchanged.

## Consent and compatibility amendment draft

Original v1 consent, seven completed pairs and 98 explicit grades, catalog, pinned
models, blinding and feedback remain intact. No old private query, note, export
or participant record was sent to Camber. Before cutover, add a versioned
continuation and affirmative consent without rewriting v1. Proposed disclosure:
“This website stores your responses in its separate research database. CamberCloud
processes your new craving and food constraints for recipe retrieval. Do not
include personal or sensitive information. Your study key, written feedback and
historical judgments are not sent to the GPU provider.” Final wording must match
verified payload, storage, retention and deletion behavior. Keep training consent
separate/optional, ninety-day retention and withdrawal/export correction. Existing
participants must agree before new cloud transfers; declining retains data and
withdrawal access. This draft is not deployed consent or participant acceptance.

After spending/cancellation safety is proven, run a short public CUDA probe and a
few preselected public development cravings. Preserve model revisions, fp16/SDPA,
batch one and catalog. Record model hashes, kernels/dependencies, complete orders
and scores where available, source hashes, memory, cold-start and billed duration.
Compare against laptop reference without tuning; material changes require an
explicitly approved separate cohort. Then verify real start/finish/cancel,
watchdog/quota controls, consent, reconnect, session isolation, researcher exports
and mobile layouts. Only after that should laptop start/stop/heartbeat controls
and launch dependencies retire in favor of real Camber status, usage, admission
and emergency stop. Preserve historical reproducibility.

## Verification and disposition

Synthetic tests cover read-only commands, secret canaries, authentication failure,
timeouts, malformed JSON/job totals, missing CLI, nonce rejection and forbidden
starts. They are not cloud lifecycle verification. Actual software CI and Word
preservation results are recorded in combined PR #40. Its existing research
commits and evidence stay preserved on experimental.

The actual loopback admin was opened in a desktop browser. Key inventory remained
readable, and the explicit Camber check displayed authentication unknown, no quota
claim and submission disabled after the real CLI token failure. No key, intake,
withdrawal or GPU action was performed. Mobile acceptance and cloud participant
workflows remain unverified; a local desktop check is not a substitute.

No main merge, Android publication, Sites deployment, live D1 write, Railway/Neon
change or hosted credential installation occurred. The conditional merge must
not execute while these cloud, spending and consent gates fail. Railway recovery
and the account-security rollout remain separate and must not be bypassed.
