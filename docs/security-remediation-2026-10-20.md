# Controlled security remediation — 20 October 2026

## Scope and authorization

Development remains on the existing `experimental` branch. The Railway API and
Neon branch named `development` serve live application data. The initial pass
changed local source and the separate `D:\Internship project\security_audit`
artifacts without contacting live services or changing operational settings.
The user subsequently approved credential rotation and operational changes,
requested a follow-up audit, and approved temporary Railway CLI access with
revocation afterward. The execution record below supersedes the initial
operational observations. No migrations, Android key changes or Git pushes ran.

The original audit's conclusions remain available for provenance. Sanitizing a
finding does not endorse its severity or its proposed remediation; see the
independent review in the chat and the corrections below.

## Completed changes

| Boundary | Modification | Verification |
|---|---|---|
| Login account counter | `backend/app/core/security.py`, `APISafeguards.dispatch`, decodes bounded JSON with the same decoder as Starlette, applies the route's `LoginRequest` schema and hashes its canonical email. | Synthetic display-name, case, Unicode NFC, IDNA, long-display-name, UTF-8/16/32, IP-rotation and expiry regressions. Real local SQLite account tests verify successful login and preservation of existing sessions. |
| Shared admission budgets | `APISafeguards.__call__` checks the per-client quota before spending either shared quota. | Rejected repeats cannot deny a fresh client its allowance in any of the four route classes; global ceilings and window recovery remain enforced. |
| Audit report | `security_audit/FINDINGS.md` replaces copied current Neon/signing passwords and a historical signing-password literal with redaction markers. | Exact current-secret matching and credential-pattern scans, with values suppressed. Original `.env`, signing properties and keystore were read only; byte fingerprints were checked during sanitization. |
| Audit evidence | `evidence/evidence.jsonl` redacts 24 token fields in 12 existing records. | All 93 records remain; statuses, timing fields, response data, findings and existing correlation tags remain available. Previously truncated evidence cannot be reconstructed. |
| Harness output | `glasshouse_harness.log()` uses `audit_redaction.redact()` for both JSONL and console output. Failed registration diagnostics also use the redactor. | Offline tests capture stdout and temporary evidence using synthetic credentials. Tokens remain available only in memory for the harness's internal requests. |

The redactor preserves schema types, diagnostic text, token type, expiration,
timestamps, retry headers and scanner regex examples. It handles nested secret
fields, auth/cookie headers, credential URLs, bearer tokens, known password
formats and password literals in report context. It is idempotent. No plaintext
backup of the original sensitive audit was created.

The login policy is otherwise unchanged: valid attempts, including successes,
consume the per-account quota; a throttled correct password can still receive
429 until expiry. Malformed requests remain subject to client/global quotas and
cannot reach password verification or spend the validated account counter.

## Git and filesystem findings

| Path | Source Git status | Initial Windows permissions | Initial recommendation; execution below |
|---|---|---|---|
| `backend/.env` | Not tracked; ignored by `.gitignore`. | Broad read access for `BUILTIN\Users`; modify access for `Authenticated Users` and additional SIDs. | Allow the actual owning developer account and `SYSTEM`; optionally an approved local recovery administrator. Remove broad group and unnecessary explicit SID access. |
| `backend/.env.example` | Tracked template. | Ordinary source permissions. | Keep placeholders only; no live secrets. |
| `D:\Internship project\Secrets\CraveWise\` and private signing files | Outside the source repository; no `.p12`, `.jks`, `.keystore`, or `signing.properties` tracked in it. | Owning Windows account and `SYSTEM` only. | Retain these restrictions and verify an encrypted recovery backup. A public certificate/fingerprint is not a secret. |
| `D:\Internship project\security_audit\` | Outside the source repository; no enclosing Git repository detected. | The original report permits broad local read/modify access. | Keep audit material limited to the developer/reviewer and `SYSTEM`, even after sanitization. |

Before any ACL change, verify the owner SID and an authorized recovery account.
The inspected private-file owner is `WAPII\Crevsia`; do not substitute a sandbox
process account automatically. Disable inheritance where it grants broader
access, then remove unnecessary **explicit** access entries as well. Merely
disabling inheritance does not remove all of the `.env` permissions observed.
Use inheritable owner/SYSTEM rules on a dedicated private directory and verify
each child file's effective access. The initial pass made no ACL changes; the
subsequent approved changes are recorded below.

Keep secret directories outside archive/build/source-sharing boundaries. A
password and its encrypted keystore on one access-controlled developer machine
are not automatically a public leak. A copied password in a report must still
be treated as sensitive, and changing the report cannot erase previous copies.

## Neon/Railway rotation procedure — subsequently approved and executed

This was prepared before approval and retained as the maintenance procedure.
See the execution record for what was actually performed and verified. One
replica means a short interruption is possible; an existing PostgreSQL pool
can temporarily conceal a bad credential.

1. **Confirm the exact targets and consumers without recording secret values.**
   Identify the Neon project, `development` branch, database, role, direct/pooled
   endpoints, and the Railway project/environment/service using them. Check
   whether `DATABASE_URL` is a service, shared or reference variable. Inventory
   local tools, ingestion/price jobs and any other consumers. Identify other
   branches that may share the exposed password; Neon resets are branch-scoped.
2. **Prepare recovery and the maintenance window.** Confirm available backup/PITR
   recovery and independent Neon/Railway administrator access. Record the known
   healthy deployed source/image identity and non-secret settings. Review pending
   Railway changes and pre-deploy hooks so applying a variable cannot accidentally
   introduce a migration or unrelated application release. Coordinate the brief
   interruption with the user and pause dependent jobs after approval.
3. **Protect secret storage first, under separate approval.** Apply and verify the
   agreed Windows ACLs. Use a password manager or approved secret store. Do not
   paste credentials into chat, reports, shell arguments, command history or logs.
4. **Approval checkpoint.** Obtain explicit approval for the exact Neon role and
   branch, the affected Railway service/environment, its redeployment, local
   credential-file updates, the verification requests, and any selective database
   connection termination. Role/grant changes require their own approved scope.
5. **Reset the identified role's password on the live branch.** Use the Neon
   console to generate the replacement and store it privately. Preserve the
   existing database/host/TLS options; copy the correctly encoded connection URI
   from Neon rather than constructing it in a shell. Keep direct/pooled choices
   unchanged during this rotation. The old password stops authenticating new
   connections immediately; this is the beginning of the maintenance interval.
6. **Immediately update the matching Railway variable.** Review and deploy the
   staged variable change for the intended service using the agreed healthy code
   revision/image. A saved variable alone is insufficient: Railway requires
   deployment to apply it. Recycle the application's connection pool through that
   restart/redeployment. Update approved local consumers privately and restart
   only the affected jobs. Do not run migrations.
7. **Verify through fresh connections and minimal normal requests.** Confirm the
   new credential works, and that the old credential fails on each endpoint that
   was in use. Return pass/fail only. Check a DB-backed catalog request as well as
   `/health`, because `/health` does not exercise PostgreSQL. Verify normal sign-in
   and preference access through the application without load testing or creating
   live synthetic accounts. Check sanitized error rates and deployment logs.
8. **Address existing connections separately.** A password reset does not by itself
   revoke already authenticated PostgreSQL connections. Inspect and, if approved,
   terminate only the identified old-role connections using independent admin
   access, then recheck normal operation. Avoid terminating unrelated workloads.
9. **Complete and record non-secret evidence.** Resume approved jobs, monitor normal
   operation and record the time, branch, role, deployment identity and pass/fail
   checks. Assess prior archives/transcripts and other branch credentials under
   separate authorization. Database-password rotation does not automatically
   revoke the app's database-backed bearer sessions; suspected account compromise
   warrants a separate session/data-integrity response.

**Recovery:** if deployment fails, correct the new URI/variable and redeploy the
known healthy application revision with the new credential. If necessary, issue
another fresh credential through the approved recovery process. Do not restore
the exposed password as a rollback. Do not delete roles or live data to recover.

**Later privilege reduction:** review a dedicated runtime role with catalog reads,
the account/session/preference DML actually required, and sequence privileges.
Keep migration/ingestion administration separate. A console-created Neon role can
inherit broad administrative membership; a new role is not automatically a
restricted role. This should be tested in isolation before a separately approved
live grant/credential change. A read-only role cannot run the existing API.

References checked on 20 October 2026:

- [Neon role management and branch-scoped password resets](https://neon.com/docs/manage/roles)
- [Railway variables and required deployment of staged changes](https://docs.railway.com/variables)

## Verification record

Both weaknesses were reproduced by failing synthetic regressions before their
fixes. The final focused security/auth/preferences run passed **96 tests**. The
standalone audit redaction suite passed **five tests**. The final broader backend
run passed **1,199 tests** in 165.81 seconds, excluding the migration test module. Changed backend
files and the new audit tooling passed Ruff lint and formatting checks. The only
pytest warning is the existing FastAPI/Starlette TestClient deprecation notice;
dependency upgrades are outside this remediation.

Local application commits, not pushed:

- `58a6c53`: validate the email identity before selecting its login counter.
- `99d02c4`: reject clients over quota before spending shared budgets.
- `1960b2a`: align middleware JSON decoding with the actual route decoder;
  additional failing UTF-16/UTF-32 tests reproduced a gap in the first fix before
  correction, including the real local login route.

The local runner clears `DATABASE_URL`, enables offline model loading, blocks
external DNS/socket connections, and rejects every non-SQLite SQLAlchemy connection.
Windows asyncio needs loopback access, so the guarded tests ran outside the
network-restricted sandbox. The broader suite excludes `tests/test_migration.py`
to honor the prohibition on migrations, including local migration executions.
The temporary guarded runner and incidental audit lint cache were removed after
verification. No Flutter/native code changed, so Flutter builds/device tests are
outside this pass's relevant verification scope.

## Remaining risks and limitations

- The live database credential and local ACLs were subsequently changed as
  recorded below. Sanitization cannot erase retained archives/transcripts.
- Historical audit authorization does not authorize a new live harness run.
- Credential recognition is field/pattern/context based; it cannot identify every
  arbitrary opaque string without context. Known current values were checked
  privately, and no raw values were printed by the scanner.
- Limiting remains process-local and resets on restart; use shared enforcement
  before multiple workers/replicas. Proxy-header trust is unchanged.
- Global quotas still cap eligible requests and can be exhausted by sufficient
  eligible/distributed traffic. Malformed/busy requests that passed the client gate
  still count. This change is not a general denial-of-service guarantee.
- Live role membership and deployed source identity were subsequently checked
  below. GitHub secret configuration and previously published APKs were not
  revalidated against external services.

## Approved operation and follow-up audit

Maintenance began **2026-10-20 11:20:01 UTC / 19:20:01 Taipei**. The API was
observed healthy with its replacement deployment during subsequent checks;
final ordinary HTTP checks passed at approximately 11:25 UTC. Continuous uptime
was not measured.

### Credential and access changes

- Reset only `neondb_owner` on Neon project `mute-resonance-49513350`, branch
  `development` (`br-jolly-violet-b33yo61k`), database `neondb`. Independent Neon
  control-plane administration remained available. The project reported a
  six-hour PITR retention window; this branch had no scheduled snapshots. No
  backup restore, branch copy, role/grant change or schema operation was needed.
- Updated the API service's `DATABASE_URL` in Railway project `CraveWise`
  (`9a6f549a-5d78-433a-a864-7ba6888b099e`), environment `development`
  (`2ffeec12-12f1-4cee-b542-f48bbf473298`) and local `backend/.env`. Preserved
  the direct host, database, role, and `sslmode=require` / `channel_binding=require`
  options. Replacement values were not printed or saved in audit evidence,
  shell arguments or source control. The protected `.env` was written in place
  so replacing it with a temporary file could not reintroduce inherited ACLs.
- Confirmed `cravewise-price-sync` uses `${{cravewise-api.DATABASE_URL}}` and
  resolves to the new URI. Its cron remains `30 14 * * *` (22:30 Taipei).
  Its replacement deployment was built for the schedule, without an immediate
  price-sync execution. Its next real scheduled execution remains untested.
- Applied protected Windows ACLs to `.env` and the audit directory and all its
  children: **16 items**, allowing only `WAPII\Crevsia` and `SYSTEM`. Verified
  owner read access and unchanged credential-file content before rotation.
  Stored non-secret original ACL descriptors in the already protected
  `D:\Internship project\Secrets\CraveWise\security-maintenance-acl-2026-10-20.json`.
  The signing directory already had owner/SYSTEM protection and was unchanged.
- Used a temporary, explicitly authorized Railway CLI OAuth grant, scoped to
  the selected project and workspace. Protected its local credential file.
  Local CLI logout was verified by an unauthorized `whoami` response. Then
  revoked the newly created Railway CLI grant in Account > Apps and verified
  that it disappeared. The pre-existing ChatGPT grant was preserved. This
  server-side step matters because CLI logout alone only removes local credentials.

### Deployments and safeguards

The preflight found an existing API pre-deploy command, `alembic upgrade head`.
It was temporarily replaced by an empty command list **before** rotation.
The replacement API deployment's manifest confirms an empty list and its
startup logs contain no Alembic execution. After success, the original setting
was restored without triggering another deployment. Future ordinary releases
still have the original migration hook and need their usual schema review.

| Service | Replacement deployment | Source and verification |
|---|---|---|
| `cravewise-api` | `0d81f408-6a84-4046-ba23-4582f741d2c6` | Success; commit `b532cd631a0e30a811355b93962745860e430b64`; image digest unchanged: `sha256:c57d886767421398941d3bb525832f6c76f29a50a99914f59007f7cafb1763cb`; one replica; no migration hook in this deployment. |
| `cravewise-price-sync` | `ed51965e-d570-4407-bf22-b72815cddddf` | Success; original `main` commit `a86e7cc288868f2944ca1268b269bf2297c35f2d`; rebuilt digest `sha256:9aedab5a294c18708971998d28932aecd9873383d7c6d1160a4020cc456fbb25`; `buildOnly=true`; cron unchanged; no running job instance or runtime logs at verification. |

No source was uploaded or pushed. The rate-limit corrections in local commits
`58a6c53`, `99d02c4` and `1960b2a` **are not yet deployed**. Keeping the known
healthy API image avoided combining credential rotation with an application
release. Deploying those fixes remains a separate release task.

### Follow-up audit evidence and limits

- A fresh connection with the replacement credential succeeded. A fresh
  connection using the old password failed specifically at password
  authentication, rather than a network/TLS error. Only the direct endpoint
  was in use. No connection predating rotation remained after the old API
  process was replaced, so no manual connection termination was necessary.
- Ordinary read-only HTTP checks passed: `/health` **200**, database-backed
  `/api/v1/recipes?limit=1` **200**, unauthenticated `/api/v1/auth/me` **401**
  with `Cache-Control: no-store`. No live login attempts, new accounts, account
  mutations, load testing or full penetration harness execution occurred.
- Before/after counts matched: customers **23**, preferences **5**, sessions
  **26**, ingredients **926**, recipes **988**, imported recipes **888**,
  ingredient prices **2,800**. Schema version remained `0007_nullable_budget`.
  Counts are a limited consistency check, not a forensic proof of data integrity.
- The API's eight sampled runtime log entries showed successful startup,
  no semantic error/traceback, no authentication failures, no migration entries
  and no replacement password. Four normal `INFO:` messages were labeled error
  by Railway because Uvicorn wrote to stderr; they were not application errors.
- Rechecked **12 audit files**: no current database/signing-password matches,
  no Neon-password patterns in reports/evidence, and all **24 sensitive fields**
  in **93 preserved evidence records** remain redacted. Sensitive credential and
  keystore paths remain untracked. Opaque secrets without identifying context,
  prior external transcripts and archives remain outside that assurance.
- Reran **66** focused local auth/security/preferences regressions and **five**
  harness-redaction tests successfully. The runner blocked external DNS/socket
  connections and non-SQLite databases; no migrations ran. The earlier full
  **1,199-test** result remains applicable to unchanged application source.
- Confirmed the live runtime role owns the database and is a member of
  `neon_superuser`. Least-privilege runtime/job roles still require isolated
  testing before changing live grants. The separately named Neon `production`
  branch was not rotated; credential reuse there was not established or ruled
  out. Database password rotation does not revoke existing app bearer sessions.
- Railway currently reports Trial access with approximately ten days or $4.24
  remaining. Availability after that allowance requires an owner billing decision;
  no billing or plan settings were changed.

Operational references: [service deployment API](https://docs.railway.com/integrations/api/manage-services),
[pre-deploy commands](https://docs.railway.com/deployments/pre-deploy-command),
[cron execution](https://docs.railway.com/cron-jobs), and
[CLI logout implementation](https://github.com/railwayapp/cli/blob/master/src/commands/logout.rs).
Temporary rotation/testing helpers were removed after verification.
