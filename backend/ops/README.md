# Runtime database roles

The live `development` branch contains real application data. Runtime services
must not use `neondb_owner` or membership in `neon_superuser`.

`runtime_roles.sql` is an operator-reviewed, one-time privilege setup. It creates
two roles without login credentials and grants only existing named objects.
Apply it in one transaction as the owner after checking the project, branch,
database and role names. Generate distinct credentials privately, store them in
protected files/service variables, and enable login only after granting access.
Do not create these roles through Neon's role-creation API: those roles inherit
administrative membership. Existing role-name collisions must be investigated;
the script deliberately fails instead of changing an unknown existing role.

| Capability | `cravewise_api` | `cravewise_price_sync` |
|---|---|---|
| Catalog, recipe/import projection and effective-price reads | Yes | Yes, for coverage |
| Account/profile/session/preferences reads | Yes | No |
| Registration and profile/password rehash | Insert customer; update name/hash/timestamp | No |
| Sessions | Insert/delete; update rotating token hashes and access expiry | No |
| Preferences | Insert; update pantry/budget/restrictions | No |
| Raw price evidence and price/reference inserts | No | Yes |
| Reference activation | No | Update `is_current` only |
| Persistent schema creation, migrations, table ownership, role administration | No | No |

Neither role can delete accounts, rewrite email/customer ownership, truncate
tables, modify recipes, alter grants or inherit administrator access. Sequence
USAGE is limited to the inserts each service needs. Default PUBLIC CONNECT,
temporary-table and schema-USAGE privileges remain; these do not allow creating
persistent objects in `public`. No blanket future-object/default grants are set.
New tables/columns require deliberate grant review and regression coverage.

The API service's Railway pre-deploy command must remain empty. Schema migrations
are a separate explicitly approved administrative operation, never API startup.
The price job has its own direct `DATABASE_URL`, rather than referencing the API
credential. Keep its cron and original price-sync source revision unchanged when
only changing credentials.

On this workstation, owner/SYSTEM-protected administrative and runtime connection
files are under `D:\Internship project\Secrets\CraveWise\`. Local `backend/.env`
uses the API role. Offline ingestion, catalog promotion or migrations must use an
explicit administrative connection from the private admin file; do not restore
the owner credential to application configuration or paste it into shell arguments.
Changing runtime credentials does not invalidate customer bearer sessions.

Before switching services, test the grants on a fresh local PostgreSQL 18 database
named `neondb`, containing only synthetic fixtures:

```powershell
$env:CRAVEWISE_LOCAL_POSTGRES_URL='postgresql://postgres:synthetic-local-test-password@127.0.0.1:55438/neondb'
python -m pytest -q tests/test_runtime_roles.py
```

Tests refuse non-loopback hosts, unexpected ports/databases and nonempty schemas.
They exercise real registration, profile editing, password rehash, session rotation,
preferences, catalog reads, and two price-reference versions. They also prove
unneeded table writes, account access from the price job, schema/role creation and
administrator escalation fail. CI provides a disposable PostgreSQL 18 service for
the same tests. Test credentials are synthetic and never used by the application.

Recovery: retain independent Neon administrator access and the protected admin
credential. Prefer correcting a missing grant narrowly after reproducing it in
the local test. If immediate recovery is necessary, deploy the last healthy code
with a verified credential; never roll back Railway's historical variables blindly,
because old administrative credentials have been rotated. No ownership transfers
or data/schema changes are needed for role cutover.

## Eventual removal

Keep these application protections when retiring only the separate human study.
To retire an actual API/job consumer, first stop that service and its schedule,
verify that no other consumer uses its role, and preserve required data/backups
under the applicable retention policy. Then disable that specific role's login,
invalidate its credential and inspect its remaining sessions. Terminate only
identified retired-service sessions after approval. Remove its Railway variable
and local credential entry only after confirming recovery access.

Before dropping a retired role, inspect dependencies and revoke its grants
explicitly. Runtime roles should own no objects; stop if ownership is found.
Never use cascading object deletion, delete the database, transfer ownership or
delete customer/study records as a shortcut for removing a login. Role deletion,
record deletion and backup disposal require their own explicit approval. Retain
the grant specification and verification history for reproducibility.

References: [Neon roles](https://neon.com/docs/manage/roles),
[PostgreSQL privileges](https://www.postgresql.org/docs/18/ddl-priv.html).
