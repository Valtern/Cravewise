# Railway read-only verification, 22 October 2026

Checked after the owner restored dashboard sign-in, approximately 08:40–09:00
Taiwan time. No deployment, job execution, migration, grant, flag or secret was
changed. The study and laptop GPU were not touched.

## Result

**Old API healthy; account-security rollout not verified.** The active API
deployment is `497b4d99-d8c1-4d49-92af-5ddc59dc7f68`, sourced from experimental
commit `28bd7b746c89335e26cbb80a0fad9314541c6992` (ingredient discovery). The
expected auth source is `a0e9872f700a7a7ed5d85a83e5ed9cbf2451a744`, whose app
tree matches main merge `dcc39da7188fbe0a8a5966e8470144e1cdefe38d`.
Dashboard banners say Limited Access / Paused temporarily.

Development API: `https://cravewise-api-development.up.railway.app`.

| Bounded probe | Observed result |
|---|---|
| GET /health | 200, status ok |
| GET /api/v1/ingredients | 200, 926 ingredients |
| GET /api/v1/auth/me without credentials | 401 |
| GET /api/v1/auth/preferences without credentials | 401 |
| POST /api/v1/recommendations, empty pantry, cook_now true, budget 0, all scope | 200, zero feasible and zero recommendations |
| GET /api/v1/auth/capabilities | 404 |
| GET /api/v1/client-policy | 404 |

Disabled minimum-build behavior and new schema-dependent capabilities therefore
cannot be confirmed from the live new endpoints. Source defaults are not a
substitute for deployment verification. Bounded API deployment logs show normal
startup and these requests, without a visible traceback in the inspected range;
this is not a comprehensive security-log audit.

The price-sync service reports its last execution **failed**, 21 October
22:32:04–22:34:34 Taiwan time. The selected execution and deployment log views
return No logs in this time range. The associated deployment is completed, from
PR #37. Its scheduled next run is not proof of successful execution. Cause and
fresh price synchronization remain unresolved; no manual run was triggered.

## Provider incident and next owner action

[Railway's incident](https://status.railway.com/incident/QH8L8B3E) still pauses
builds; its 22 October 00:22 UTC update links to the
[official security disclosure](https://blog.railway.com/p/security-disclosure-wednesday-october-21st).
Railway reports possible unauthorized access to stored customer environment
variables and advises credential rotation and log review. This does **not**
establish that CraveWise's credentials specifically were accessed.

Rotation is a separate incident-response action: inventory variable names and
issuing services without revealing values; issue equivalent restricted
replacements; apply them through approved secret controls; validate connections
and deployment; then revoke superseded credentials. Coordinate sequencing with
the deployment pause because revoking a credential still used by the running
container can interrupt service. Browser credential entry remains with the owner.
No secrets were inspected, copied, rotated or revoked in this verification.

After builds resume, inspect the actual deployed commit and bounded sanitized
logs again, repeat these probes plus new disabled-capability/minimum-policy
checks, and inspect a real price-sync execution. Do not mark the auth rollout
verified merely because health succeeds. The old hourly follow-up was removed
when owner sign-in was required; no replacement monitor was created here.
