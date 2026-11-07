# Live search latency recovery — 7 November 2026

Status: deployed and verified through focused PR #45, main merge `5ff304a`.
The single API instance now runs in Singapore near its existing database.
No retrieval experiment has been promoted by this performance change.

## Evidence and cause

The October 28 client timeouts cannot be retroactively attributed from today's
measurements. On November 7 the existing main `2129241` returns health in .578 s,
Ordinary breakfast search in 9.453 s, and an all-catalog craving in 7.687 s.
Both searches retain the expected recipe sets; the 30-second failure did not
reproduce in these bounded requests.

Read-only profiling inside the actual container finds a warm all-catalog request
taking 8.730 s: loading candidates 4.643 s, evaluation/ranking 2.359 s (including
MiniLM .171 s), and a duplicate global category query .435 s. The rest includes
connection/transaction setup and rollback. Profiling adds a read-only transaction
statement and cProfile overhead; these are not HTTP service percentiles.

The database stores 888 archived recipe documents as PostgreSQL `json`, totaling
24,708,907 text bytes. The serving projection separately extracts eight fields.
PostgreSQL reparses textual JSON for each extraction. A read-only diagnostic
replaces those eight extractions with `json_to_record`; all 888 projected values
have the identical SHA256 `c49245771a5d53c4ee48315da9f0931d1cd46822725d6a8da0759c45e07c6e4d`.
EXPLAIN execution is 490.475 ms versus 81.707 ms in that diagnostic. The shipped
implementation also checks the JSON type to preserve non-object/null behavior;
its performance is measured separately, rather than inheriting that microbenchmark.

Geography amplifies repeated queries: the API runs in SFO, while Neon's existing
database hostname identifies `ap-southeast-1` (Singapore). Individual round trips
in the container profile take approximately .18 s. The API separately sets three
transaction-local safety limits and queries global categories even when all
active recipes have already been loaded.

## Changes and preservation

* Project all eight serving fields together with a typed PostgreSQL record.
  Keep missing values as JSON null; guard non-object metadata; defer archival
  data with raiseload and preserve same-session offline edits. SQLite behavior
  and immutable source records are unchanged. No migration or JSONB conversion.
* Set the same statement/lock/idle-transaction limits in one parameterized SQL
  call. They remain transaction-local and reapply after commits, including auth.
* Reuse the canonical in-memory category distribution only for `recipe_scope=all`.
  Scoped searches still fetch global counts. No recipe/price response cache is
  introduced, so price and safety changes remain visible on each request.

MiniLM, Ordinary ranking, Phase 1, source vectors, auth semantics, study records
and the UI are unchanged. Read-only live ORM comparison produces the exact same
complete response and catalog revision for 884 feasible recipes, while leaving
the archival field unloaded. Synthetic PostgreSQL tests additionally cover
large archives, missing fields, arrays, scalars and JSON null under restricted
API grants; actual timeout values are checked before and after commit.

An isolated diagnostic worker in the existing container, using the proposed
code without modifying deployed files, measures all-catalog warm 6.305 s versus
8.730 s before; breakfast warm 2.998 s versus 3.763 s. The full all-catalog revision
is `33f1dfb9adeab60ef302011eed0b93a1edd45284bfad5b49e6556b10c708eb40`, matching
the old/new ORM equality check. Cold-worker timings are 10.181 s versus 10.657 s.
Samples are small and order-dependent; final acceptance uses public HTTP after
the reviewed deployment.

The full regression run also exposed a pre-existing date-dependent price test:
its second assertion used the real November date with October price fixtures.
It now uses the same fixed `NOW` as its first assertion. Production freshness
policy is not weakened or extended.

## Actual resources and operating boundary

The live kernel reports an 8-vCPU quota and an 8,000,000,000-byte memory limit.
Railway reports 8 vCPU / 8192 MB limits, with observed memory approximately
233–323 MB during inspection. The newer Hobby limits do not automatically make
cross-region database work faster. Existing spending settings are soft $5 and
hard $10; observed usage is about $.116 during this read. These are usage figures,
not a claim that the entire subscription invoice is $.116. No billing, resource
quota or replica count has been increased.

The owner approved a temporary SSH credential for profiling. It was revoked
after the bounded checks and both local key files and the task host record were
deleted. No account/customer data was read by the profiling scripts, no live
migration/grant/write was performed, and no GPU session was started.

The focused delivery excluded PR #42's research. Development stayed on
`experimental`; the existing `codex/source-aware-search` branch carried only the
verified patch to PR #45. Main CI and automatic signed Android delivery passed.
Railway served main `5ff304a8d67c5fab7ced0cddf565c68e1f5c29ae` in SFO first:
Ordinary all-catalog 11.226 s first / 6.174 s warm; Experimental 6.116 s loading
fallback / 9.071 s applied. Breakfast Ordinary 2.910/2.518 s, Experimental
3.885/3.339 s.

An atomic single-replica placement change then removed SFO from the API and set
Singapore `asia-southeast1-eqsg3a=1`. Successful deployment
`1c753296-b258-46cd-9ad1-50158f47cfd5` uses the same main source. All eight
corresponding search responses are hash-identical. Ordinary all-catalog measured
2.105/1.647 s; Experimental 1.664 s loading fallback / 2.724 s applied. Breakfast
Ordinary .811/.654 s, Experimental 1.104/.965 s. Three fresh complex cravings take
1.837–1.987 s Ordinary and 2.725–2.841 s Experimental. A concurrent pair also
completed, in 3.840/2.610 s. Small ordered samples and repeated NLI cache access
are disclosed; these are not production percentiles.

The 926-ingredient catalog, account-route rejection, existing auth capabilities,
disabled minimum-build enforcement, exclusions, pagination and zero results for
strict empty-pantry cook-now all passed. API memory after queries is 427 MB;
8-vCPU/8-GB limits remain. Price-sync/cleanup both deployed the reviewed source
successfully and remain in SFO. No source archive, account or study data was
changed. Android v0.7.12/build31 was published automatically; streaming the actual
55,740,255-byte public APK verified its release SHA256. Full sanitized evidence
is in `backend/research/token_late/latency-verification.json` and the
[bounded retrieval report](retrieval-recovery-2026-11-07.md).

## Primary implementation references

* [PostgreSQL JSON types](https://www.postgresql.org/docs/current/datatype-json.html):
  textual JSON parsing versus binary JSON processing. This change preserves the
  original storage and source evidence.
* [PostgreSQL JSON record functions](https://www.postgresql.org/docs/current/functions-json.html):
  named record fields and missing-value semantics.
* [SQLAlchemy table-valued functions](https://docs.sqlalchemy.org/en/20/dialects/postgresql.html#table-valued-functions):
  typed derived columns and correlated expression construction.
* [Railway slow-application guidance](https://docs.railway.com/deployments/troubleshooting/slow-deployments)
  and [regions](https://docs.railway.com/deployments/regions): diagnose database
  distance and resource utilization rather than assuming plan upgrades add speed.
