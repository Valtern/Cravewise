# Railway diagnostic after security remediation

Checked 21 October 2026, approximately 13:02–13:20 Taipei. This is a bounded,
read-only operational check, not a new penetration test or an availability SLA.
No Railway settings, roles, credentials, customer records or schedules changed.

## Findings

The development API is online and serving database-backed requests. Railway
shows the security deployment active; the API remains connected to
`experimental`, automatically deploys after pushes, and has one replica. Its
**pre-deploy command is empty**, preserving the separation of administrative
migrations from the restricted runtime role.

| Live probe | Result |
|---|---|
| `/health` | 200 |
| Canonical ingredients | 200; 926 unique names |
| Recipe catalog | 200 |
| `/api/v1/auth/me` without a token | 401 |
| `/api/v1/auth/preferences` without a token | 401 |
| Ordinary recommendation, five returned | 200; 442 feasible default meals |
| NT$10 budget, empty pantry | 200; zero feasible |
| Cook-now, empty pantry | 200; zero feasible |
| Vegan restriction | 200; eight feasible, five returned |
| Complex chicken craving | 200; semantic encoder path active |
| Negative budget | 422 |

The first preferences probe accidentally used `/api/v1/preferences` and returned
404. The documented authenticated route above was subsequently checked and
returned 401. This was a diagnostic URL error, not an application regression.

Sequential request times ranged from 0.26 to 10.25 seconds; catalog reads took
4.41–4.69 seconds and recommendation calls 5.00–10.25 seconds. These are isolated
end-to-end samples from this workstation, not p95 measurements. They establish
functionality but leave latency worth investigating separately. Semantic serving
responds, while the known complete-craving problem remains: “crispy chicken with
creamy sauce” still returns Chicken Satay with Peanut Sauce first. Operational
health does not establish recommendation usefulness.

Fresh connections authenticated both `cravewise_api` and `cravewise_price_sync`.
Both roles have no superuser, database/role creation, RLS bypass, administrative
membership or persistent public-schema creation privilege. The API retains
profile/session/preferences grants, reads catalog, and cannot rewrite recipes or
insert prices. The job can insert prices and activate references; it cannot read
customer data. These are read-only privilege inspections; no live account write
or deliberately forbidden mutation was attempted.

Both connections see 926 ingredients, 888 active recipes, 194 current daily price
references and 81,622 observations. Latest observation date is 20 October; latest
fetch is **20 October 14:31:30 UTC**, consistent with the scheduled job.

## Scheduled job confirmed after the role cutover

Railway's Cron Runs view records a completed **20 October 22:31–22:32 Taipei**
execution lasting 1 minute 21 seconds on deployment
`d91b3830-05a5-48af-a4c6-ac63363686e6`. The schedule remains **14:30 UTC / 22:30
Taipei daily**; no job was started manually. The previously unverified next
scheduled execution is now verified.

The bounded log inspection shows all three sources completed with JSON received:

| Source | New raw rows | New observations | New references | Activated |
|---|---:|---:|---:|---:|
| Taichung | 20 | 331 | 101 | 44 |
| MOA trade | 3,549 | 633 | 63 | 63 |
| MOA rice | 21 | 119 | 5 | 5 |

Existing-record skips and rejected/stale source rows are reported by the normal
ingestion policy; zero references lacked an active ingredient. A successful run
does not imply every source product has a canonical mapping or every recipe has
an official current price. Existing modeled, fallback and unpriced cases remain.

## Remaining limits

The dashboard reports **Trial: nine days or US$4.22 remaining** at inspection.
Continued hosting after that allowance needs an owner billing decision. No plan
was purchased or changed. This is the material availability issue found.

No live customer login, token rotation, preference update, registration or
purchase was performed. Those flows have isolated backend/permission regression
coverage, but this pass does not claim a fresh end-to-end live customer session.
The prior process-local throttle, single-replica and optional research dependency
limitations in [the security record](security-remediation-2026-10-20.md) remain.
The diagnostic did not change the human study, GPU service or model policy.

Sanitized HTTP and aggregate privilege observations are retained in
`backend/research/ingredient_experience/railway-diagnostic.json`. No customer
rows, raw request logs, credential values or private connection URLs are included.
