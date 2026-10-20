# Controlled security remediation — 20 October 2026

## Scope and authorization

Development remains on the existing `experimental` branch. The Railway API and
Neon branch named `development` serve live application data. This pass changed
local source and the separate `D:\Internship project\security_audit` artifacts.
It made no live API requests, database connections, migrations, credential
changes, ACL changes, Android key changes, deployments, or pushes.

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

| Path | Source Git status | Observed Windows permissions | Recommendation, not applied |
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
each child file's effective access. No ACL commands were executed in this pass.

Keep secret directories outside archive/build/source-sharing boundaries. A
password and its encrypted keystore on one access-controlled developer machine
are not automatically a public leak. A copied password in a report must still
be treated as sensitive, and changing the report cannot erase previous copies.

## Neon/Railway rotation plan — awaiting explicit approval

This is a procedure for a later authorized maintenance operation. None of these
operational steps has been performed. One replica means a short interruption is
possible; an existing PostgreSQL pool can temporarily conceal a bad credential.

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

- Live database credentials and filesystem ACLs are unchanged. Sanitization does
  not prove no previous reader, archive or external transcript retained a secret.
- Historical audit authorization does not authorize a new live harness run.
- Credential recognition is field/pattern/context based; it cannot identify every
  arbitrary opaque string without context. Known current values were checked
  privately, and no raw values were printed by the scanner.
- Limiting remains process-local and resets on restart; use shared enforcement
  before multiple workers/replicas. Proxy-header trust is unchanged.
- Global quotas still cap eligible requests and can be exhausted by sufficient
  eligible/distributed traffic. Malformed/busy requests that passed the client gate
  still count. This change is not a general denial-of-service guarantee.
- Live role grants, deployed source identity, GitHub secret configuration and
  previously published APKs were not revalidated against external services.
