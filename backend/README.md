# CraveWise backend

Email verification/recovery, rolling sessions and Android minimum-build controls
are opt-in. See [account security and owner rollout](../docs/account-security.md)
before enabling them. The application extends the benchmark-frozen retrieval
configuration in `app/core/settings.py`; semantic settings and frozen hashes remain
unchanged. New passwords require 8–128 characters.

Opt-in CPU source-aware search accepts `search_mode: "experimental"`; omission
keeps Ordinary MiniLM. See [the runtime contract](../docs/source-aware-search.md)
for build-time model provisioning, applied-mode metadata, safe fallback and
operator controls, and [the results](../docs/research/source-aware-search-results.md)
for the exploratory comparison. No new database migration is needed.

The current experimental milestone adds optional semantic craving ranking after
Phase 1 eligibility, using a local pretrained CPU encoder and offline recipe
vectors. See [the runtime contract](../docs/semantic-cravings.md),
[research results](../docs/research/phase2-results.md) and
[offline reproduction](research/phase2/README.md). The existing
[recipe quality and security audit](../docs/recipe-quality-and-security.md)
documents the earlier 307-record catalog, 95 default meals and source policy.
The [catalog expansion](../docs/research/catalog-expansion.md) adds 395 reviewed
recipes, reaching 698 browseable recipes and 335 default meals.

The backend is a small FastAPI modular monolith with a deterministic Phase 1 recommendation engine, canonical ingredient catalog and lightweight public API safeguards. The Flutter app calls this API through Dio with Riverpod session state.

## Structure

```text
app/core/           Settings, SQLAlchemy session dependency and API safeguards
app/models/         Recipe, ingredient, recipe quantity, price estimate and tag tables
app/schemas/        Typed recommendation constraints and API responses
app/repositories/   Database queries
app/services/       Application-facing operations
app/api/routes/     Health, catalog and recommendation routes
app/data/           Synthetic fixtures, seed command and explicit real-data ingestion
alembic/            Schema migrations
tests/              Isolated engine, API, fixture, configuration and migration tests
```

The API uses synchronous FastAPI handlers and SQLAlchemy sessions. `GET /health` is a liveness check and works without a database. `GET /api/v1/recipes?limit=20` lists catalog summaries. `POST /api/v1/recommendations` evaluates stateless pantry, budget and restriction inputs. Database-backed routes return a safe 503 when the database is unconfigured or unavailable.

## Frontend integration contract

Public development base URL: **`https://cravewise-api-development.up.railway.app`**. Health, OpenAPI, ingredient and recipe catalogs, and stateless recommendations remain public. Interactive docs are disabled by default. Account read/update requires a customer session. After expansion activation, the reviewed development catalog has 702 active imports and 100 inactive synthetic fixtures; four incomplete records remain withheld, leaving 698 browseable records and 335 main/breakfast meals. The quality audit preserves the earlier source history.

`GET /api/v1/ingredients` returns the complete database-backed canonical vocabulary:
**926 identities** in the current development catalog, sorted by canonical name
then ID. Each object includes `id`, `name`, `related_forms`, `display_name`,
`category`, `aliases`, `recipe_count`, nullable `common_rank`, and
`substitution_advice`. The last six are additive presentation metadata. Search
aliases may be ambiguous; submit the returned **`name`** as the pantry and
recommendation identifier. IDs remain database IDs. Recipe frequency is from the
reviewed frozen catalog, not a live customer metric. Unknown future names get a
safe capitalized label and Other ingredients category. The endpoint still uses
one database query and `Cache-Control: public, max-age=300`.

There is no server pagination or search. Flutter filters the complete list locally
and mounts only visible rows. No canonical IDs, names, source expressions,
quantities or prices are migrated. Native search terms are separate from legacy
hard-matching aliases. Advisory substitutions never satisfy cook-now or rewrite
costs. See [ingredient experience](../docs/ingredient-experience.md) for provenance,
known ambiguities, twelve categories and deterministic reproduction.

Frontend flow: **GET ingredients → show pantry options → submit selected canonical names in `available_ingredients` to POST recommendations**. Flutter uses this vocabulary through its pantry service and submits the selected names through its recommendation service. Selection stays in Riverpod session state; calculation remains on the backend.

The request and response below describe Phase 1. Handle empty recommendations as a valid result. Handle 422 as an invalid request, 503 as temporary database unavailability, and 429 by waiting the integer seconds in `Retry-After` before retrying. Avoid automatic tight retry loops; retain the user's inputs. Browser clients can read `Retry-After` through the explicit CORS exposed header.

## Phase 1 recommendations

`cook_now` is an optional strict boolean, default `false`, independent of budget
and `recipe_scope`. When true, every required canonical ingredient must be in
`available_ingredients`, including water and seasonings. Optional lines do not
require availability but still participate in dietary/exclusion checks. This is
presence only, not a guarantee of sufficient stock. Numeric zero means zero
estimated additional spending; it can allow missing water with a valid zero-cost
reference. No limit does not bypass cook-now, safety or category gates.

Ingredient catalog entries and covered/missing recipe requirements now include
`related_forms: list[str]` (empty if none). This is display advice backed by pinned
local evidence, never equivalence, a reviewed substitution, a price conversion
or permission to bypass exclusions. Distinct canonical IDs and units remain.
Four initial form families cover nine ingredients; no generic oil or garlic-salt
substitution is admitted. No schema migration or runtime external lookup is used.
Cook-now/category are transient search controls; saved account preferences keep
their compatible pantry/budget/restrictions schema. The Flutter cache identity
includes both controls and preserves the existing revision/pagination contract.

The [formal protocol](../docs/research/phase1-protocol.md),
[results and limitations](../docs/research/phase1-results.md), and
[reproducibility instructions](research/phase1/README.md) distinguish algorithmic
compliance from evidence completeness and real checkout affordability. Future
semantic ranking must consume only the feasible set from this module; it may
reorder that set but must never revive rejected recipes.

`POST /api/v1/recommendations` filters reviewed `recipe_scope` before loading the structured catalog, applies hard identity/exclusion/restriction rules, evaluates costs when a numeric budget requires them, then ranks by pantry relevance. Default scope is `meals`; explicit category and `all` scopes preserve useful non-meals. Explicit null budget selects No limit. Optional `craving` adds bounded local semantic inference after eligibility; customer-time external HTTP remains absent.

- **Pantry:** lowercase, trimmed, collapsed-whitespace names match catalog normalized names exactly. Duplicates are removed; unknown pantry names have no effect. Presence covers the entire recipe quantity. Pantry quantities and synonyms are not modeled.
- **Restrictions:** `restrictions` accepts `pork`, `beef`, `chicken`, `seafood`, `dairy`, `egg`, `peanut`, `soy`, `gluten`, `vegetarian` and `vegan`. Ingredient categories map to validated `contains-*` recipe tags; diets require their positive diet tag and exclude conflicting animal/dairy/egg tags. `excluded_ingredients` excludes exact normalized names and also recognizes those ingredient-category identifiers (for example `pork` covers ground pork). Exclusions still apply to optional ingredients declared by a recipe. These are user-declared filters, not medical guarantees.
- **Costs:** only missing required ingredients are charged. Exact Decimal portion values round up mathematically to whole TWD per line, then sum. Direct evidence precedes reviewed standard units, yield, modeled/category references and legacy fallback; freshness and dimensional compatibility still apply. No limit can include unknown quantities/prices: affected line costs/provenance and the incomplete total are null. Source measures are retained. Numeric budgets exclude incomplete totals. References estimate consumed portions, not package checkout costs.
- **Budget/ranking:** required budget is a nonnegative number or explicit null. Zero keeps zero additional spend (including legitimately zero-priced missing items); positive budgets require a complete total at or below the limit. Null bypasses costability and budget filtering, while safety rules remain hard. Sort by descending pantry coverage fraction, covered count, numeric-mode cost, missing count, normalized name and ID. No limit uses missing count/name/ID for empty-pantry ties. `limit` is 1–100, default 20; `total_feasible` is the compatible response key for the eligible count before limiting.

Malformed input, unsupported currency/restrictions and unknown request fields return 422. TWD is the only currency. Budget has at most 10 digits and two decimal places. Both ingredient arrays accept at most 200 submitted entries with 1–120-character normalized names; restrictions accept at most 20 submitted entries. Raw array bounds apply before deduplication. Valid requests with no feasible meals return 200 with an empty `recommendations` list. Decimal response quantities and money are JSON strings; the response-level `currency` applies to all costs.

Example from the development catalog:

Each recommendation also includes `instructions`, copied verbatim from the stored recipe. This additive presentation field does not change feasibility, costs or ranking and requires no schema migration.

```json
{
  "budget": 100,
  "currency": "TWD",
  "available_ingredients": ["rice", "egg", "onion"],
  "excluded_ingredients": [],
  "restrictions": ["pork"],
  "limit": 1
}
```

```json
{
  "currency": "TWD",
  "total_feasible": 59,
  "recommendations": [{
    "id": 70,
    "name": "Rice egg congee",
    "description": "A synthetic two-serving meal combining rice, egg, ginger.",
    "instructions": "Simmer rice and ginger in water until soft and thick. Stir in beaten eggs, cook until set, and season.",
    "prep_minutes": 35,
    "servings": 2,
    "cuisine": "Chinese inspired",
    "tags": ["breakfast", "contains-egg", "vegetarian"],
    "covered_ingredients": [
      {"name": "egg", "quantity": "3.000", "unit": "piece"},
      {"name": "rice", "quantity": "100.000", "unit": "g"}
    ],
    "missing_ingredients": [
      {"name": "ginger", "quantity": "10.000", "unit": "g", "estimated_cost": "1.40"},
      {"name": "salt", "quantity": "2.000", "unit": "g", "estimated_cost": "0.04"},
      {"name": "water", "quantity": "900.000", "unit": "ml", "estimated_cost": "0.00"}
    ],
    "estimated_additional_cost": "1.44"
  }]
}
```

## Customer authentication

Migration `0002_customer_auth` adds `customers` (ID, name, unique normalized email, Argon2 password hash, created/updated timestamps) and `customer_sessions` (customer FK, unique SHA256 token hashes, access/absolute refresh expiries). Catalog tables are unchanged. There are no roles or public profiles.

| Endpoint | Input / behavior |
| --- | --- |
| `POST /api/v1/auth/register` | Name (1–80), normalized valid email (up to 254), password (12–128); creates a customer/session, returns 201; duplicate email returns 409 |
| `POST /api/v1/auth/login` | Email/password; incorrect credentials return the same 401 error |
| `POST /api/v1/auth/refresh` | `refresh_token`; rotates both tokens atomically with a PostgreSQL row lock; old tokens become invalid |
| `POST /api/v1/auth/logout` | `refresh_token`; deletes that session, immediately invalidating access/refresh; idempotent 204 |
| `GET /api/v1/auth/me` | Bearer access token; returns only `id`, `name`, `email` |
| `PATCH /api/v1/auth/me` | Bearer access token and `name`; only the private name is editable |

Register/login/refresh return `access_token`, `refresh_token`, `token_type: bearer`, `expires_in` and `customer`. Tokens are independent cryptographically random opaque values; only hashes are stored in PostgreSQL. Passwords use maintained `pwdlib[argon2]` defaults with Argon2id and transparent rehashing. Token SHA256 hashing is appropriate for high-entropy tokens and is not used for passwords. Access expiry defaults to **15 minutes**; refresh expiry is **30 days absolute**, not extended by rotation. Logout revokes one device/session; other signed-in devices retain their sessions. Expired sessions are pruned when creating sessions. No JWT signing secret is required.

All auth responses use `Cache-Control: no-store`. Credential/token inputs use secret types, bounded bodies and sanitized 422 responses that never echo input values. Database errors return safe 503 responses. Auth remains inside the existing modular monolith and uses the existing explicit CORS and per-process limiter.

Configuration (all optional with bounded defaults): `ACCESS_TOKEN_MINUTES=15`, `REFRESH_TOKEN_DAYS=30`, `AUTH_RATE_LIMIT=10` (login/register combined per IP/window), `AUTH_SESSION_RATE_LIMIT=60` (me/update/refresh/logout combined). The existing `RATE_LIMIT_WINDOW_SECONDS=60` applies; failures count, and excess requests return 429/Retry-After. Account login and global quotas now supplement these limits; concurrency and API database waits are bounded. Sessions are capped at five per account. See the quality/security guide for exact defaults and the required single-worker/single-replica boundary. Counters reset per process and remain unsuitable for distributed enforcement.

Password changes, recovery/email delivery and email verification are deferred. Customers must retain their password; no fake recovery endpoint is offered. Require HTTPS for deployed credentials. Flutter mobile stores only refresh material in platform secure storage; web uses the secure-storage package's experimental WebCrypto store and needs frontend HTTPS/HSTS/script protections. Tokens remain accessible to same-origin JavaScript on web. Offline client logout cannot guarantee server revocation until expiration.

## Local setup

Use Python 3.11 or newer. From `backend/`:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
if (!(Test-Path .env)) { Copy-Item .env.example .env }
uvicorn app.main:app --reload --no-proxy-headers
```

Open `http://127.0.0.1:8000/health`. Set `API_DOCS_ENABLED=true` locally to enable `/docs`; OpenAPI remains available for contract checks. Leaving `DATABASE_URL` empty is sufficient for API and test work that does not need PostgreSQL. `CORS_ORIGINS` is a comma-separated list of exact browser origins; the example supports local Flutter web on port 3000 (`flutter run -d chrome --web-port 3000`). Configure actual deployed web origins rather than a wildcard. Native Flutter clients are not subject to browser CORS.

The CraveWise Neon branch named `development` serves live application data. Local
`backend/.env` uses its restricted API connection as `DATABASE_URL`, with the
existing TLS options retained. The file is Git-ignored. Plain `postgresql://` or
`postgres://` URIs are converted to SQLAlchemy's `postgresql+psycopg://` scheme.
Approved ingestion and migrations require the separate protected administrative
connection; do not give the API role migration privileges. See
[database role operations](ops/README.md).

For a new, disposable local database, apply the schema with its administrative
connection before using recipe routes. The live Neon branch already has its
schema; do not run this as a routine application startup or test step:

```powershell
alembic upgrade head
pytest
ruff check .
ruff format --check .
```

The first migration creates `recipes`, `ingredients`, `recipe_ingredients`, `ingredient_prices` and `recipe_tags`. Ingredient names have a unique normalized key. Quantity and price values are decimal estimates, with a currency and observation timestamp for each price. The development catalog now contains synthetic recipes and prices; no live retailer prices are used.

The initial migration was verified on the Neon `development` branch with upgrade, schema inspection, downgrade, re-upgrade and `alembic check`. `0002_customer_auth` adds only customers and sessions; its upgrade/downgrade/re-upgrade passed on an isolated Neon branch, followed by a development account-flow check with unchanged catalog data. These are historical migration checks. Automated pytest checks use temporary SQLite and do not require Neon; the opt-in runtime-role suite additionally uses a fresh local synthetic PostgreSQL database, supplied by CI.

## Synthetic development catalog

`app/data/fixtures/` contains `recipes.json` (100 unique recipes), `ingredients.json` (74 normalized ingredients and restriction metadata), and `ingredient_prices.json` (74 synthetic TWD reference estimates). Provenance is `CraveWise synthetic development fixture v1`; the fixed observation time is 2026-09-30 UTC. These original fixtures are for development and testing, with no claim of publisher, retailer or traditional recipe authority. Real production recipe data remains future work.

Units are `g`, `ml` and `piece`, with a single unit per ingredient. Reference quantities are 100 g, 100 ml or one piece. Grain, noodle, pasta and lentil weights are dry; chickpeas and beans are cooked and drained; canned fish is drained; meat/fish weights are uncooked edible portions. Controlled tags describe declared ingredients and diets, plus a few meal categories. They are filtering aids, not medical guarantees. The catalog includes 50 vegetarian, 32 vegan, 13 pork, 13 seafood and 16 dairy-containing recipes; 79 use at most six ingredients.

The commands below describe the original fixture import. Use a disposable local
database, or a separately approved administrative connection for a deliberate
catalog operation. The live `development` branch is not a disposable test target,
and its routine `.env` API role deliberately cannot seed the catalog:

```powershell
python -m app.data.seed_catalog --validate-only
python -m app.data.seed_catalog --expected-host ep-jolly-forest-b3r3tnoz.c-4.ap-southeast-1.aws.neon.tech
```

Verify that host against Neon's development branch before running the write command. PostgreSQL writes require a matching host and TLS. Seeding validates all files, then inserts missing fixture records in one transaction. Source plus recipe name identifies fixture recipes; normalized names identify ingredients; source plus ingredient identifies price references. Reruns add no duplicates. Changed existing fixture content causes a clear failure and rollback; unrelated data is preserved. There is no automatic reset or overwrite. This command is manual and is not part of CI, Alembic or application startup.

At the original fixture milestone, local and hosted checks confirmed 100 recipes, 74 ingredients, 74 prices, 576 ingredient links and 395 tag links. These are historical fixture counts, not the current live catalog baseline. Phase 1 recommendations use structured records without modifying them. Current maintenance checks and live counts are recorded in [the security record](../docs/security-remediation-2026-10-20.md).

## Customer meal preferences

`GET /api/v1/auth/preferences` and `PUT /api/v1/auth/preferences` require the existing bearer session and share its rate limit. Responses are `Cache-Control: no-store`. PUT replaces exactly three fields:

```json
{"pantry": ["egg", "rice"], "budget": 300, "restrictions": ["pork"]}
```

Pantry names normalize/deduplicate/sort and must exist in the canonical ingredient catalog (maximum 200 entries). Budget is a strict integer from 0 to 1000 TWD. Restrictions use the same controlled keys as recommendation requests (maximum 20 entries). Unknown fields and invalid values return 422 without modifying storage. Missing records return empty pantry/restrictions and budget 100; malformed storage returns those safe defaults, and removed catalog names are omitted on load.

Migration `0003_customer_preferences`, following `0002_customer_auth`, adds one `customer_preferences` row per customer: customer FK/primary key, pantry JSON, budget integer with range constraint, restriction JSON. Account locking serializes writes, including the first insert. Logout only revokes sessions; saved preferences remain. Recommendation calculations and calculated results are not stored or changed. Concurrent devices use the last successful complete record; no sync framework is added.

Review future migrations against their matching code and test them on isolated
data before separately approved administrator execution. Pass CI and Railway's
Wait for CI gate before application deployment. The API's automatic migration
hook is empty and its restricted role cannot run Alembic.

## Railway development deployment

Railway builds `cravewise-api` in the `CraveWise` project's `development` environment from `main` after CI. It uses the Dockerfile under `/backend` and one Singapore replica. [Development API health](https://cravewise-api-development.up.railway.app/health)

Configure these in Railway service settings:

- Enable Serverless on `cravewise-api` and deploy to apply it to the running container. Inactivity is measured from outbound traffic, including database connections. To check for sleep without waking the API, read the deployment status in Railway. An HTTP health monitor wakes it. To roll back, disable Serverless on the API and deploy the same verified commit. [Railway Serverless](https://docs.railway.com/deployments/serverless)
- The two scheduled services run their own commands with independent database credentials. Price sync runs at 22:30 Taiwan time and account cleanup at 00:30. Inspect their Railway cron run records separately from API health.
- Pre-deploy command: empty; healthcheck path: `/health`. Migrations are a separate explicitly approved administrator operation.
- Variables: `DATABASE_URL` uses the restricted `cravewise_api` role on Neon's live `development` branch; `CORS_ORIGINS` is `http://localhost:3000,http://127.0.0.1:3000`. The scheduled price service has its own `cravewise_price_sync` credential. Keep secrets only in Railway variables and protected ignored/private files; see [role operating and removal instructions](ops/README.md).
- Uvicorn binds to `0.0.0.0` using Railway's automatic `PORT` variable (default 8000 locally), with `--no-proxy-headers` so arbitrary forwarded headers cannot rewrite its socket peer.

Public health returns `200 {"status":"ok"}`. The canonical catalog contains 926 ingredients. Interactive `/docs` is disabled by default and `/openapi.json` remains available for release contract checks. The Neon production branch is unused.

On 30 September 2026, Railway pre-deploy failed because development had already been upgraded to `0002_customer_auth` while the revision was still uncommitted. Publishing the tested migration through `experimental` PR #4 restored deployment after PR/main CI passed. Live register/login/name-update/refresh/logout and recommendation checks passed. Keep every applied revision in the deployed repository; do not fix this mismatch by stamping backward or resetting data.

## Public API safeguards

Defaults in `Settings` and `.env.example`:

| Setting | Default | Scope |
| --- | --- | --- |
| `RATE_LIMIT_ENABLED` | `true` | Enable per-client fixed-window throttling |
| `RECOMMENDATION_RATE_LIMIT` | `20` | POST recommendations per window |
| `READ_RATE_LIMIT` | `120` | GET ingredients and recipes combined per window |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | Window starts on a client's first request |
| `MAX_REQUEST_BODY_BYTES` | `65536` | 64 KiB for POST/PUT/PATCH bodies |

Invalid requests count toward their route allowance. Excess returns `429 {"detail":"Too many requests"}` with integer-second `Retry-After`; blocked requests do not extend the window. Health and OPTIONS are exempt from application quotas. Actual bytes, including chunked transfers, are counted before JSON parsing; oversized bodies return 413 and incomplete bodies time out after ten seconds with 408. Global quotas, concurrency bounds and API-only database timeouts supplement the table above; see [the security review](../docs/recipe-quality-and-security.md) for exact defaults. Responses include `X-Content-Type-Options: nosniff`.

**Client identity:** when Railway's automatic `RAILWAY_ENVIRONMENT_ID` is present, the application uses its documented [public-ingress `X-Real-IP`](https://docs.railway.com/networking/public-networking/specs-and-limits) if it is one valid IPv4/IPv6 address; missing, invalid or duplicate values fall back to the socket peer. This trusts Railway public ingress to supply the client address. Local execution uses the socket peer and ignores supplied `X-Real-IP`; `X-Forwarded-For` is never read. Keep Uvicorn proxy rewriting disabled, do not set the Railway marker locally, and reassess this trust boundary before exposing a direct origin or adding another ingress path. Clients sharing a public IP share the allowance.

**Storage limitation:** counters live in each running process/replica and reset on restart. The Docker command pins one worker; the current service has one replica. The limiter holds at most 10,000 active client/scope buckets; when full it rejects new buckets until space expires, preserving existing counters. Fixed windows permit short bursts around boundaries. Multiple workers/replicas require shared or edge quotas; no new infrastructure is added. These controls protect a monitored small beta, not unrestricted distributed traffic or all connection-level attacks.

SQLAlchemy ORM queries remain structured/parameterized; ingredient names are evaluated as literal strings in the recommendation service, never interpolated into SQL. Pydantic retains enum, budget, currency, result-limit and unknown-field validation. Database errors remain safe 503 responses. CORS continues to list exact permitted origins. Auth adds its own account schema and dependencies; recommendation semantics are unchanged.

Recheck Railway allocation and replica settings before increasing traffic; this milestone changes no billing plan.

Semantic retrieval, embeddings, pgvector, RAG and LLMs remain deferred. Next, evaluate Phase 1 against curated constraint scenarios and plan traceable real catalog/price data. Quantity-aware pantry inventory and unit conversion remain future work; pantry membership, budget and restrictions now have account-bound storage.

## Explicit real-data ingestion and curation

`python -m app.data.ingestion.cli audit --report audit.json` fetches TheMealDB V1 `search.php?f=a` through `z`, twelve explicitly selected Wikibooks Cookbook revisions, and three official Taiwan government APIs. It never connects to the database or runs at startup, during Alembic, ordinary tests or Railway deployment. Recommendations query CraveWise's own database; external sources are only for explicit ingestion and human curation. `THEMEALDB_API_KEY` defaults to development key `1`; a future supporter key is backend environment configuration only. Keyed URLs are redacted from stored provenance. No rendered HTML scraping or image assets are used.

Sources: [TheMealDB V1 guide](https://www.themealdb.com/docs_api_guide.php), [Taichung retail 84539](https://data.gov.tw/dataset/84539), [MOA wholesale 8066](https://data.gov.tw/dataset/8066), [MOA rice 17092](https://data.gov.tw/dataset/17092). Source-specific parsers retain original product names, agency/dataset/market, source and normalized quantities/units, Decimal TWD price, original observation date and separate fetch date. Taichung NT$/台斤 uses 600 g ([BSMI definition](https://www.bsmi.gov.tw/wSite/public/Data/f1389840395062.pdf)); trade NT$/kg uses 1000 g; rice retail NT$/kg and wholesale NT$/100 kg use 1000 g and 100000 g. Zero/missing prices are unavailable, never free. Only explicitly mapped japonica finished white rice is covered; paddy is not rice.

Fetches are bounded: 26 letter requests, one Wikibooks query (at most 20 explicit titles), up to three 1000-row pages per MOA source in discovery, at most 8 MB per response, and two attempts. Price requests use a 15-second initial socket timeout and a 30-second retry; other acquisition retains its 15-second timeout. Only transient HTTP/network errors are retried; HTTPS host/redirect guards and TLS verification remain. Reports expose partial failures, page bounds, fetched/mapped/unmapped/rejected counts, ingredient coverage, actual oldest/newest dates, retail/wholesale counts and observations over 30 days old. Dates are never replaced by fetch time. These are bounded samples, not entire-history/catalog exports.

`app/data/ingestion/mappings.py` contains version-controlled exact aliases, Chinese product mappings and an ingestion-only vocabulary (the synthetic seed files remain unchanged). Known whole-item counts and garlic cloves stay `piece`; preparation suffixes and terminating fractions are explicit. Mass/volume conversions are Decimal and exact. Explicit metric/US volume standards are accepted; unqualified cups/spoons, package sizes, pinch/handful/to-taste and ambiguous generic flour/pepper/coriander remain unresolved. Wikibooks can use an authored SI alternative or a simple explicit `convert` input; it never derives grams from cups. Original lines/wikitext remain available. Source tags never determine restriction safety, and every promotion requires human review of servings/prep/restrictions/rights.

### Standing source policy and review queue

Preserve source + external ID, canonical URL, fetch time, original ingredient/measure/product strings, license/attribution, normalization policy and review/promotion linkage. Prices also retain actual observation time, agency/dataset/location, native and normalized units, and retail/wholesale kind. Government licence metadata is resolved through the version-controlled source/dataset registry and included in each source report. Never merge candidate names across sources, infer precise quantities, or claim price coverage without canonical **identity and unit** compatibility. Retail remains preferred over wholesale, then legacy; within each priority the newest compatible observation wins. Stale prices stay flagged.

TheMealDB is development/candidate discovery. Wikibooks uses official MediaWiki revision APIs, preserving page/revision IDs, original wikitext, site-rights metadata and attribution/history/permalink URLs in the existing staging JSON. Its text requires page-specific rights review and attribution/share-alike handling; image licences are separate. `rights_reviewed` alone is insufficient for Wikibooks: `rights_review_note` must record the review. The same `Batch`/source-ID staging contract accepts future curated/manual candidates; promotion selections include `source` (`themealdb`, `wikibooks` or `manual`, default `themealdb`). No new migration was required.

Audit JSON exports the top 20 review candidates, ranked by normalized ingredient fraction, issue count, ingredient count and stable source/ID. It includes original requirements, hash, licence status and compatible-price counts. `near_candidates` means one or two unresolved ingredient rows, not guaranteed promotability; precision, metadata and rights still need review. Price coverage from unreachable/truncated sources is explicitly incomplete.

```sh
python -m app.data.ingestion.cli audit --sources wikibooks --wikibooks-title "Cookbook:Alfredo Sauce" --report review.json
python -m app.data.ingestion.cli audit --sources moa-trade --price-pages 2 --report prices.json
# Endpoint overrides are explicit official SOURCE=HTTPS_URL values, without parser changes:
python -m app.data.ingestion.cli audit --sources moa-rice --price-url "moa-rice=https://data.moa.gov.tw/Service/OpenData/FromM/RicepriceData.aspx" --report rice.json
```

Migration `0004_catalog_provenance` adds only `imported_recipes` and `price_observations`; existing catalog/account tables remain unchanged. Stage recipes by unique source/external ID; changed unpromoted sources update the staging record. A promoted source change requires re-curation. Price observations use an immutable fingerprint excluding fetch time; identical refetches add nothing, while changed prices preserve history. These tables are separate from active recommendations.

After **approved merge/deployment of the committed migration**, configure a local or verified Neon **development** database and run:

```sh
python -m app.data.ingestion.cli stage --expected-host <verified-development-host> --report staging-plan.json
# Inspect the plan; then repeat with --write to stage. Failures block partial writes
# unless --allow-partial is explicitly supplied.
python -m app.data.ingestion.cli promote --expected-host <verified-development-host> --selection reviewed.json
# Inspect the promotion plan; repeat with --write only after approval/review.
```

SQLite needs no `--expected-host`; PostgreSQL requires the exact verified development host and TLS. Do not use production. Commands are dry-run by default, atomic on write, append-only on promotion and never delete fixtures or replace the shared catalog. Prices older than 30 days require an explicit `--allow-stale-prices` research decision. Do not apply this PR migration to shared Neon before it is committed, pushed and approved for normal main deployment.

A reviewed selection has this small shape (replace IDs/hashes with actual staged values):

```json
{
  "recipes": [{
    "external_id": "12345", "content_hash": "<reviewed source SHA-256>",
    "servings": 2, "prep_minutes": 20, "tags": ["contains-egg"],
    "restrictions_reviewed": true, "rights_reviewed": true
  }],
  "prices": ["<reviewed observation fingerprint>"]
}
```

Every selected recipe must have fully mapped/normalized quantities, fit exact catalog precision and include all curated contains-* classifications. Positive vegetarian/vegan claims must be reviewed and consistent; absence of a source tag does not establish safety. Repeated promotion adds nothing; incompatible re-curation fails instead of overwriting active recipes. Price coverage is reported by canonical **identity and unit** (egg prices per mass cannot price egg counts). Review [TheMealDB terms](https://www.themealdb.com/terms_of_use.php), production supporter-key guidance and third-party content rights before distributing imported recipes; Taiwan sources use Government Data Open License v1 attribution.

The shared catalog remains synthetic. See [the measured first audit](docs/real-data-audit.md) for exact coverage and access limitations. CI uses hand-authored payloads and retained synthetic fixtures; no live APIs are needed.

## Daily official Taiwan price synchronization

`python -m app.data.price_sync` is a separate prices-only, run-and-exit job using the
existing backend image. The default audits all three official feeds without connecting
to a database. `--write` commits each source independently, requires `DATABASE_URL`
with TLS and `PRICE_SYNC_EXPECTED_HOST` matching the verified Neon **development**
endpoint. It never applies migrations or fetches recipes. There are no API startup,
deployment or customer-request ingestion hooks; recommendations remain database-only.

Migration `0005_daily_price_references` adds two small tables alongside unchanged
`0004` observations: `price_source_rows` preserves original row values (including
unmapped, zero and rejected data) with source, dataset, fetch time and content hash;
`daily_price_references` links versioned derivations to `ingredient_prices`. Its JSON
records the contributor observation fingerprints/raw-row hashes, exact native sum,
sample count, quantity, range, date, kind and rounding policy. No recipe data changes.
Commit and push the migration before any shared application; use the approved main
API pre-deploy migration path. Production Neon remains untouched.

**Filtering and derivation:** compact Taichung `YYYYMMDD` and MOA ROC dates are supported.
Ignore unavailable/nonpositive/nonfinite or malformed quotes, missing location, future
dates, values outside exact storage precision, explicitly `(停)` markets, MOA `rest`/休市
or nonpositive trading volume, and means inconsistent with supplied positive low/high
bounds. Deduplicate identical observations; conflicting quotes for the same
market/product/date are preserved but excluded from that derivation. Group compatible observations by source,
canonical ingredient, retail/wholesale kind, day and native quantity/unit. Every unique
usable quote has equal weight, including mapped MOA crop variants. Classes and sources
never blend. Before averaging, apply `official-daily-consensus-v2`:

- Sort exact Decimal quotes within that comparable group. Split at adjacent gaps
  strictly greater than **5x**. A connected group with overall spread at most **10x**
  retains every quote, including single quotes and ordinary sparse variation.
- Otherwise require one cluster whose range is at most **3x**, with at least **three
  distinct markets** and at least **two thirds** of both observations and markets.
  Only that supported cluster contributes; separated extreme quotes are excluded.
- Without that evidence, refuse the entire group. A conflicting pair has no majority,
  and two agreeing markets cannot certify an outlier. Retain prior usable references
  within the existing 30-day freshness window, otherwise use normal source/fallback
  selection. Neither raw rows nor observations are modified.

These are conservative relative-price safeguards, not ingredient price ceilings or
claims of statistical certainty. The Railway research run on 5 October 2026 at 19:08
Taiwan (deployment `6964481c-06fa-4a0d-bf33-06b6313cb9e3`, source `d3db7bf`, no DB)
found MOA onion quotes with **9.64x** overall spread but no 5x isolated gap: all remain
accepted. Taichung's 17 September shrimp quotes were **200, 224, 272, 320, 336, 384,
400 and 7600 TWD/斤**; the supported seven-market cluster yields **50.86 TWD/100 g**,
instead of the previous **202.84**. The latest 4 October group has only **384 and
7600 TWD/斤**: refuse it rather than activating the previous naive **665.34 TWD/100 g**.
The same rule applies to every mapped identity and both price classes. Agreement
cannot detect a whole source being consistently wrong; a lone quote has no peer check.

Sum exact Decimal native contributor prices, take the arithmetic mean, normalize to
**TWD per 100 g**, and round upward **once to TWD 0.01**. Existing per-purchase cent
rounding remains unchanged; mass prices cannot price egg counts.

The job preserves Taichung's returned history but derives only dates at most 30 days
old. MOA requests cover the last four Taiwan calendar days, fetching at most 20 pages
of 1,000 rows; incomplete or repeated pagination preserves staged rows without
activating a partial-market average. The 8 MB response limit and two bounded fetch
attempts remain. A failed source rolls back its transaction only, never erasing previous
prices or another source's successful import. Reports include reachability, row and
observation counts, candidates, contributors, isolated extremes, refused groups and
before/after reference examples. Counts are complete; examples are capped at twelve
groups per source, newest first. Accepted reference JSON retains every considered
observation fingerprint, contributors, exclusions/reasons and raw-row hashes. Refused
groups leave no price record; retained raw snapshots plus the versioned deterministic
policy and bounded job report provide the audit evidence.

Unchanged reruns add no rows/references. A corrected complete snapshot recomputes that
day using the new snapshot, retaining earlier inputs and references rather than mixing
old and corrected quotes. The latest compatible reference per source stays current;
older historical references are excluded from customer query loading. Unknown active
ingredient identities never expand the catalog automatically. Usable retail references
outrank wholesale, then legacy/synthetic fallback; within a class the newest wins with
a deterministic fingerprint tie break. Derived references expire after 30 days.
Uncovered or incompatible ingredients keep their fallback. Each missing-ingredient
response adds `pricing` provenance identifying basis, price ID, source, class/date,
fingerprint and reference quantity/price; existing Flutter fields stay compatible.

### Railway job configuration

Use a separate `cravewise-price-sync` service in the existing development environment:
same repository, `/backend`, detected Dockerfile, no public domain, no healthcheck,
no pre-deploy command, restart policy **Never**. New Railway services cannot opt into
deprecated config-as-code, so configure these settings in the service UI.

Before merge, an explicit deployment from `experimental` with start command
`python -m app.data.price_sync` is a safe **no-database audit** of Railway connectivity.
After approval/main deployment and migration, set its source to `main`, disable automatic
deployment on commits (the schedule owns refresh), and set the start command to
`python -m app.data.price_sync --write`. Reference only the API's verified development
`DATABASE_URL`; set `PRICE_SYNC_EXPECTED_HOST` to that branch's direct hostname. Keep
database credentials in service variables, never in logs/source. Run once explicitly
and inspect coverage before enabling daily cron **`30 14 * * *`** (22:30 Taiwan).
This is a practical evening refresh, not a guaranteed official publication time.
Railway cron starts the process and skips overlapping runs; the process closes its
database connections and exits. No daily manual downloads/imports are needed once
enabled. A nonzero source-failure exit is reportable; successful source commits remain.

Do not enable writes or claim daily automation is active merely because code exists.
On 5 October 2026 at 18:28 Taiwan, an explicit Railway audit from `experimental`
completed on service `cravewise-price-sync` (deployment
`2e1cbd4d-1fcc-4ba7-9c44-d7a6dccbc5e1`, source `81579c4`). All sources returned complete
JSON over official HTTPS; the job exited successfully without connecting to a DB.
Structured log events keep each source's counts together.

| Source | Rows | Valid mapped observations | Rejected rows/quotes | Canonical identities | Daily references | Newest date |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Taichung 84539 | 4,436 | 34,781 retail | 6,393 | 10 | 300 retail | 2026-10-04 |
| MOA trade 8066 | 8,220 | 481 wholesale | 42 | 10 | 35 wholesale | 2026-10-05 |
| MOA rice 17092 | 80 | 156 (78 each class) | 4 | 1 | 8 (4 each class) | 2026-10-05 |

Rejections count mapped unusable quotes and whole invalid/stopped/closed rows; unmapped
products are counted separately, not mislabeled as accepted or invalid. Taichung's
returned history spans 2025-10-06–2026-10-04 (364 dates); derivations use
2026-09-05–2026-10-04. Its 354 explicitly stopped-market rows were rejected, and
31,849 valid but stale observations were preserved for staging, excluded from
derivation. MOA windows span 2026-10-02–2026-10-05. No duplicate/conflicting quotes or
published-range violations occurred in this audit; tests cover those cases. Only
existing explicit mappings are used.

**Historical pre-activation state (PR #19 is superseded and must not merge):** the service has no DB credentials,
command `python -u -m app.data.price_sync`, restart Never, no healthcheck/pre-deploy,
no public domain, auto-deploy disabled, **no cron configured**. A read-only development
check found revision 0004, 74 synthetic references and zero official observations.
Potential compatible coverage against the unchanged 74-ingredient fixture is 14
official and 60 fallback (egg mass is incompatible with recipe egg counts); this is
an audit estimate, not a claim that shared pricing changed. After merge, apply the
rollout steps above and verify actual DB coverage before enabling the schedule.

### Corrected Railway audit on 5 October 2026

The standard no-DB job completed at 19:23 Taiwan from `bfd8a4a`, deployment
`952b4541-f2e2-4be3-9d13-c5561986507c`. All three official feeds again returned complete
JSON; `write=false`, `failures={}`, clean exit. No database, migration or schedule action
was performed. The temporary research start command was restored to
`python -u -m app.data.price_sync` before this run.

| Source | Rows | Valid mapped observations | Fresh candidates | Contributors | Isolated extremes excluded | Groups refused | References before → after |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Taichung 84539 | 4,436 | 34,781 | 2,932 | 2,900 | 28 | 2 | 300 → 298 retail |
| MOA trade 8066 | 8,220 | 481 | 481 | 481 | 0 | 0 | 35 → 35 wholesale |
| MOA rice 17092 | 80 | 156 | 156 | 156 | 0 | 0 | 8 → 8, separate classes |

Taichung has 30 affected daily shrimp groups: 28 have supported ordinary-market
consensus; 3 and 4 October have only two contradictory quotes each and are refused.
The newest usable shrimp reference is **2 October, 47.00 TWD/100 g**, instead of the
previous unfiltered 290.94 for that day or 665.34 for the refused newer days. All other
mapped identities retain their quotes. Source-validity rejections and stale counts
match the earlier audit. MOA's measured variation remains intact.

The replacement main integration PR supersedes PR #19. Activation follows its verified
merge, normal API migration deployment, controlled development write and DB inspection;
the audit itself is not evidence of active coverage or an enabled daily schedule.


### NDC feasibility and current operational state on 5 October 2026

The existing daily service is active on main with command
`python -u -m app.data.price_sync --write`, cron `30 14 * * *` and auto-deploy disabled.
Its development DB remains on revision 0005 with verified coverage of **10 retail,
4 wholesale-only, 60 synthetic fallback and 0 unpriced**.

The subsequent no-database NDC audit completed from Railway at 20:47 Taiwan:
all three NDC endpoints returned HTTP 403 (3 requests, 13,635 body bytes,
3.643 seconds of throttle wait). No usable structured price dataset or dataset-specific
license was obtained. Product/package fields and freshness remain unknown. NDC is
inactive and absent from daily `PRICE_URLS`; no importer, aliases, conversion, migration
or write was activated. The existing agricultural feeds succeeded independently.
The service was restored to its original main command and daily schedule afterward.

The proposed fetch policy adds shared host spacing, bounded attempts/redirects,
Retry-After handling and measured request/byte/wait reports to existing sources.
It takes effect after PR approval/main deployment; the restored daily image retains
the existing main implementation. Recommendations still use only DB prices.

See [the complete 60-pair audit and source decision](PRICE_COVERAGE_AUDIT.md) and
[its machine-readable evidence](price_coverage_audit_2026-10-05.json).
The manual research command is `python -u -m app.data.ndc_audit --include-existing`;
it does not connect to a database, import prices or change the daily source list.
Next, review the evidenced MOA mapping gaps separately and obtain a current official
structured supermarket resource with verified reuse terms before attempting NDC activation.

### Reviewed 0.4 catalog

The explicitly promoted local development catalog supports 93 pantry ingredients and
two reviewed Wikibooks recipes alongside the unchanged 100 synthetic fixtures.
Direct evidence, standard unit estimates, edible yield estimates and synthetic
fallbacks are observable in recommendation provenance. The reviewed 60 g whole-egg
standard provides an estimated piece price; explicit Taiwan jin is 600 g. No edible
yield is activated without compatible preparation and acquisition evidence.

`python -m app.data.promote_reviewed_catalog` validates a pinned offline promotion
plan; `--write` is an explicit transaction, separate from daily pricing. PostgreSQL
requires `--expected-host`. Shared activation must follow deployment of the new
restriction-uncertainty guard and attribution API. See
[the measured audit and rollout](../docs/catalog-0.4-rollout.md) for counts,
source limitations, licensing and the deployment boundary.
# Offline ingredient review

The manual ingredient preprocessing command produces candidates and deterministic
blocker results without database writes or external requests. It is independent of
API startup, recommendations and nightly price synchronization. See
[reproduction, licensing and evaluation](../docs/ingredient-preprocessing.md).

## Retail source research and whole TWD estimates

The 7 October 2026 milestone rounds every missing purchase line upward to whole
TWD, then sums the lines for displayed totals and budget filtering. API provenance
retains the unrounded Decimal and original source operands. Source references,
freshness, conversion safeguards and synthetic evidence classes remain intact.

NDC retail acquisition remains inactive: no current licensed structured invoice
resource was obtained. Manual research can preserve immutable local bodies using
`python -m app.data.ndc_audit --snapshot-dir .retail-research`; it never imports
prices or connects to a database. See the [source decision and replay guide](../docs/retail-pricing.md)
and [pinned coverage/rounding measurements](../docs/retail-pricing-audit.json).

The subsequent [targeted retailer-page audit](../docs/retail-web-pricing.md) replays
minimal manually reviewed product facts and a read-only catalog what-if:
`python -m app.data.retail_web_audit --as-of 2026-10-07` (optionally `--catalog`).
Source reuse remains unresolved; every output is research-only and no retailer
price, adapter, write command or recurring acquisition is enabled.

## Modeled pricing v2

The subsequent [modeled pricing milestone](../docs/price-model-v2.md) uses minimal
reviewed facts as explicit model inputs, preserving the older direct-feed quarantine.
Offline deterministic references replace 61 canonical fallbacks in simulation; direct
official anchors remain preferred. Historical food CPI, a US chicken premium ratio,
reviewed egg fractions and same-dimensional family medians retain exact provenance.
ML calibration was evaluated locally and rejected; no sklearn runtime is installed.
Use `python -m app.data.price_model_audit --output ../docs/price-model-audit.json` for
the pinned recipe audit. `price_model_promote` defaults to no writes; its explicit
write command permits only the verified development endpoint. No schema migration
or customer external price lookup is introduced.
