# Live craving comparison study

## Controlled Camber submission follow-up 22 October 2026

The owner's later authorization permitted one real L4 probe before all provider
guarantees were established. The official job submission was attempted and
rejected with code 1005 (job creation unavailable on the free tier), despite the
Student $0 plan display. No job was created or study query transferred. See the
[observed experiment](camber-migration.md#authorized-live-submission-follow-up-22-october-2026).
This does not activate a cloud continuation, amend existing consent, retire the
laptop workflow or authorize a paid upgrade. The original protocol, seven paired
searches, 98 explicit grades and optional training consent remain unchanged.

## Proposed Camber continuation 22 October 2026

The owner authorized a Camber migration and conditional merge within PR #40.
The [migration assessment](camber-migration.md) records Student-plan access but
unresolved job-control, spending, real GPU compatibility and consent requirements.
The live v1 protocol below is preserved; no cloud continuation or participant
transfer has been activated. Laptop controls retire only after a verified
replacement. Existing consent names laptop processing and requires a versioned
affirmative acknowledgment before new requests go to Camber. Historical records
and optional training-consent boundaries remain unchanged.

20 October 2026. Build a temporary standalone mobile web study, separate from
Flutter and Android. The participant supplies a craving and existing Phase 1
preferences, reviews two separately blinded lists, and records selections,
explicit negatives and original written feedback. The study does not train a
model or modify normal application retrieval.

## Capability map and build order

| Module | Responsibility | Depends on |
| --- | --- | --- |
| retrieval-worker | Actual Phase 1, MiniLM and frozen GPU policy on a versioned public catalog | existing backend code |
| study-records | Anonymous consent, immutable search results, original feedback, withdrawal and researcher export | retrieval-worker |
| study-interface | Mobile consent, preferences, successive blinded lists, repeat searches and feedback | study-records |

Build the retrieval contract and persistence invariants first, then the interface,
live deployment and end-to-end verification. The user's request delegates routine
architecture decisions; this document records those choices without introducing
an additional approval sequence.

## Architecture

- `study/`: a separate Sites/Vinext website and isolated D1 study database. No
  participant records enter the production application database or source control.
- `backend/research/human_study/`: an inference adapter calling the real
  `recommend_from_candidates` and `CravingPipeline`, not recorded rankings.
- `study/gpu/`: an outbound HTTPS queue worker on the owner's RTX 4080 Laptop
  GPU, verified by the real fit test. Same pinned models/policy, batch sizes
  reduced to one. No listener, tunnel, cloud GPU allocation or production DB access.
- The versioned public catalog snapshot includes original culinary evidence and
  price references. The study labels its snapshot/date and estimated TWD costs.
  Its Phase 1 rules are the existing implementation. Both arms receive the same
  feasible IDs, original query, preferences and snapshot in each search.
- Source/model/checkpoint identities, full orders, feasibility information,
  applied/guard status, timing and actual device are persisted with each search.
  Failed GPU calls are errors, never silently replaced with MiniLM comparisons.

Modal deployment was blocked by its GPU payment-method requirement. The owner
has $1 credit and selected laptop inference if a real fit test passes. Railway
and Render free tiers provide CPU hosting, not the required GPU. The prepared
Sites website/D1 database remains the separate web host. No Colab session was
started. ACCESS REQUIREMENT: use reusable access keys, managed by a barebones
website bound only to localhost. The participant URL will be reachable outside
the owner's account but every study API requires a valid unrevoked key session.
No account credentials or access keys are embedded in source.

## Participant flow and bias controls

1. Explain research use, storage, withdrawal and optional future training consent.
   Require an access key on every fresh page load, refresh and new tab. Create
   only a short-lived memory-held session, expire inactivity, and never remember
   login in browser storage. Anonymous identity is stable for that invitation key.
   No name, email or account is required by the study itself.
2. Preserve pantry, budget/no-limit, strict cook-now mode, exclusions, restrictions
   and recipe scope across repeated searches. Save the original craving separately
   from the backend's normalized request.
3. Prepare both real systems. Randomize the participant's first order and alternate
   order for later searches. Use neutral List 1/List 2 labels and a common layout;
   hide model identities and scores from participant responses.
4. Show five recipes initially, with ingredient and method details. Allow five more
   at a time. Record delivered ranks and detail views separately; delivery does not
   prove that a participant read a card.
5. Save explicit complete/partial/non-match judgments and optional unmodified
   recipe notes. A final selection must have been delivered and judged complete
   or partial. A no-match answer means none of the reviewed recipes worked, not
   that the entire catalog was exhaustively judged.
6. Save optional list-level notes, then lock that list's final answer before
   showing the other list. After both, collect optional overall search feedback.
   Repeated requests are idempotent; refresh resumes the current search.
7. Allow another craving with retained preferences, data receipt/export and
   withdrawal. Withdrawal deletes the participant's study records and produces
   an anonymous deletion record for removing their rows from earlier exports.

## Data and access

An isolated database stores participants/consent, searches and preferences, ordered
arms, bounded recipe-document chunks, delivered/detail events, explicit judgments
and original notes. Arm ordering and model metadata remain server-side. Use opaque
IDs, short-lived sessions, origin checks, input bounds and study invitations.
Each authenticated request rechecks key revocation and session expiry. Local
administration creates multiple-use keys, displays active/available counts and
revokes them; the site's administrative API uses a separate server-side secret
that is never delivered to the local browser. Exports
exclude authentication material and distinguish optional training consent.

Consent covers the study's retrieval hosts as well as stored feedback. Do not
collect names or sensitive personal information in notes. Raw notes are never
rewritten by AI. Absent judgments are missing observations, not relevance labels.
Operational retention is 90 days, with an explicit expiry/purge command;
exports need the same withdrawal/deletion discipline. Closing study intake must
not delete consented records. Removal requires export/verification before deleting
the separate site/database and stopping its laptop worker.

## Analysis

Report selected-match success within five and at any reviewed rank, selected
complete-match rate, selected-rank distribution and reviewed depth. Pair results
by the same search and constraints. Include ties, both-fail searches, incomplete
pairs and guarded/failed inference separately. Analyze order effects and use the
participant as the uncertainty cluster when repeated queries are collected. A
single friend is useful qualitative evidence, not a population accuracy estimate.
Only explicit non-match judgments are negatives; potential training exports must
filter future-training consent and honor withdrawals.

## Verification contract

Test real Phase 1 budget/restriction/pantry/exclusion behavior, identical feasible
membership, query guards, scorer failures and provenance. Test consent/auth,
key revocation on existing sessions, refresh reauthentication, blinding, sequential
access, idempotency, selected-rank validation, exact multiline
notes, persistence across reload, repeat preferences, withdrawal and protected
exports. Verify mobile layouts at 320/390/768 pixels and desktop, accessible form
labels, loading/error/retry states, actual live MiniLM and GPU calls, deployment
storage and final worker shutdown. Synthetic fixtures may test failure handling;
participant-facing recommendations must always come from live inference.

Commands and measured deployment limits are in the
[operating guide](../../study/OPERATIONS.md) and
[verification record](human-study-verification.md).
Commit/push on `experimental`, create the next appropriate PR, and leave merging
and Android releases to the user. Append one concise entry to the existing Word
development history after verification, preserving every prior page.

## Security maintenance and research validity

The 20 October security deployment changes FastAPI admission control and separates
the live Neon API and price-job database permissions. It does not change the
study's MiniLM/GPU policies, frozen candidate data, blinding, consent, participant
records or separate D1 database. No new human relevance judgments or accuracy
measurements were collected during this maintenance. Local synthetic PostgreSQL
permission tests and security-harness evidence are engineering verification and
must not enter participant analyses or training exports.

Optional GPU `transformers` dependency advisories require a separate compatibility
and model-loading review; pinned local models and `trust_remote_code=False` alone
are not proof against every malicious-configuration advisory. Do not substitute
untrusted model configurations or upgrade the frozen research environment without
recording versions and repeating the paired-pipeline checks. Retain the API's
security fixes and restricted runtime roles when the temporary study is retired.
See the [security record](../security-remediation-2026-10-20.md) and
[database operating instructions](../../backend/ops/README.md).
