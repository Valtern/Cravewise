# CraveWise backend

The backend is a small FastAPI modular monolith with a deterministic Phase 1 recommendation engine and recipe catalog. The Flutter app is still local/mock and does not call this API yet.

## Structure

```text
app/core/           Environment settings and SQLAlchemy session dependency
app/models/         Recipe, ingredient, recipe quantity, price estimate and tag tables
app/schemas/        Typed recommendation constraints and API responses
app/repositories/   Database queries
app/services/       Application-facing operations
app/api/routes/     Health, catalog and recommendation routes
app/data/           Validated synthetic fixtures and explicit seed command
alembic/            Schema migrations
tests/              Isolated engine, API, fixture, configuration and migration tests
```

The API uses synchronous FastAPI handlers and SQLAlchemy sessions. `GET /health` is a liveness check and works without a database. `GET /api/v1/recipes?limit=20` lists catalog summaries. `POST /api/v1/recommendations` evaluates stateless pantry, budget and restriction inputs. Database-backed routes return a safe 503 when the database is unconfigured or unavailable.

## Phase 1 recommendations

`POST /api/v1/recommendations` normalizes input, eagerly loads the small structured catalog, applies hard restrictions, identifies missing required ingredients, estimates additional purchase costs, filters by budget, then ranks feasible results. No schema migration or AI is involved.

- **Pantry:** lowercase, trimmed, collapsed-whitespace names match catalog normalized names exactly. Duplicates are removed; unknown pantry names have no effect. Presence covers the entire recipe quantity. Pantry quantities and synonyms are not modeled.
- **Restrictions:** `restrictions` accepts `pork`, `beef`, `chicken`, `seafood`, `dairy`, `egg`, `peanut`, `soy`, `gluten`, `vegetarian` and `vegan`. Ingredient categories map to validated `contains-*` recipe tags; diets require their positive diet tag and exclude conflicting animal/dairy/egg tags. `excluded_ingredients` excludes exact normalized names and also recognizes those ingredient-category identifiers (for example `pork` covers ground pork). Exclusions still apply to optional ingredients declared by a recipe. These are user-declared filters, not medical guarantees.
- **Costs:** only missing, non-optional requirements are charged; optional requirements are omitted from both coverage and missing-item lists. Canonical `g`/`ml`/`piece` quantities use `required quantity × reference price / reference quantity`. Decimal line costs round **up** to TWD cents, then sum, so reported lines equal the total and a positive tiny purchase cannot become free. The newest usable same-unit TWD reference is selected by observation time, then price ID. Missing/incompatible prices make a recipe infeasible unless the ingredient is pantry-covered; no conversion or invented price is used. Prices remain synthetic estimates, proportional to consumption rather than whole-package purchase prices.
- **Budget/ranking:** the nonnegative budget limits **additional** spending, including zero-budget pantry-first requests (zero-priced missing items are also allowed). Feasibility requires `estimated_additional_cost <= budget`. Results sort by ascending cost, missing ingredient count, normalized recipe name, then recipe ID. `limit` defaults to 20 and accepts 1–100; `total_feasible` reports the count before limiting.

Malformed input, unsupported currency/restrictions and unknown request fields return 422. TWD is the only currency. Valid requests with no feasible meals return 200 with an empty `recommendations` list. Decimal response quantities and money are JSON strings; the response-level `currency` applies to all costs.

Example from the development catalog:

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

## Local setup

Use Python 3.11 or newer. From `backend/`:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
if (!(Test-Path .env)) { Copy-Item .env.example .env }
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/health` or the API docs at `/docs`. Leaving `DATABASE_URL` empty is sufficient for API and test work that does not need PostgreSQL. `CORS_ORIGINS` is a comma-separated list of exact browser origins; the example supports local Flutter web on port 3000 (`flutter run -d chrome --web-port 3000`). Configure actual deployed web origins rather than a wildcard. Native Flutter clients are not subject to browser CORS.

The CraveWise Neon project has a `development` branch connected for local backend work. Put that branch's direct PostgreSQL connection string in `backend/.env` as `DATABASE_URL`; keep its TLS parameter such as `sslmode=require`. The file is Git-ignored. Plain `postgresql://` or `postgres://` URIs are converted to SQLAlchemy's `postgresql+psycopg://` scheme. Use a direct connection for Alembic migrations; no production database is configured for this backend.

With a real database URL configured, apply the schema before using recipe routes:

```powershell
alembic upgrade head
pytest
ruff check .
ruff format --check .
```

The first migration creates `recipes`, `ingredients`, `recipe_ingredients`, `ingredient_prices` and `recipe_tags`. Ingredient names have a unique normalized key. Quantity and price values are decimal estimates, with a currency and observation timestamp for each price. The development catalog now contains synthetic recipes and prices; no live retailer prices are used.

The initial migration was verified on the Neon `development` branch with upgrade, schema inspection, downgrade, re-upgrade and `alembic check`. Automated pytest checks continue to use temporary SQLite and do not require Neon.

## Synthetic development catalog

`app/data/fixtures/` contains `recipes.json` (100 unique recipes), `ingredients.json` (74 normalized ingredients and restriction metadata), and `ingredient_prices.json` (74 synthetic TWD reference estimates). Provenance is `CraveWise synthetic development fixture v1`; the fixed observation time is 2026-09-30 UTC. These original fixtures are for development and testing, with no claim of publisher, retailer or traditional recipe authority. Real production recipe data remains future work.

Units are `g`, `ml` and `piece`, with a single unit per ingredient. Reference quantities are 100 g, 100 ml or one piece. Grain, noodle, pasta and lentil weights are dry; chickpeas and beans are cooked and drained; canned fish is drained; meat/fish weights are uncooked edible portions. Controlled tags describe declared ingredients and diets, plus a few meal categories. They are filtering aids, not medical guarantees. The catalog includes 50 vegetarian, 32 vegan, 13 pork, 13 seafood and 16 dairy-containing recipes; 79 use at most six ingredients.

From `backend/`, after applying the schema and configuring the **development** database in the ignored `.env`:

```powershell
python -m app.data.seed_catalog --validate-only
python -m app.data.seed_catalog --expected-host ep-jolly-forest-b3r3tnoz.c-4.ap-southeast-1.aws.neon.tech
```

Verify that host against Neon's development branch before running the write command. PostgreSQL writes require a matching host and TLS. Seeding validates all files, then inserts missing fixture records in one transaction. Source plus recipe name identifies fixture recipes; normalized names identify ingredients; source plus ingredient identifies price references. Reruns add no duplicates. Changed existing fixture content causes a clear failure and rollback; unrelated data is preserved. There is no automatic reset or overwrite. This command is manual and is not part of CI, Alembic or application startup.

Verify with `SELECT count(*) FROM recipes;` or `GET /api/v1/recipes?limit=100`: development currently returns exactly 100 summaries. Local and hosted checks confirmed 100 recipes, 74 ingredients, 74 prices, 576 ingredient links and 395 tag links. Phase 1 recommendations use these structured records without modifying them.

## Railway development deployment

The development API is deployed at [https://cravewise-api-development.up.railway.app](https://cravewise-api-development.up.railway.app/docs). Railway project `CraveWise`, environment `development`, service `cravewise-api` builds `Valtern/Cravewise` branch `main` with root directory `/backend` and the existing Dockerfile.

Configure these in Railway service settings:

- Pre-deploy command: `alembic upgrade head`; healthcheck path: `/health`.
- Variables: `DATABASE_URL` contains the direct TLS connection to Neon's `development` branch; `CORS_ORIGINS` is `http://localhost:3000,http://127.0.0.1:3000`. Keep credentials only in Railway variables or the ignored local `.env`.
- Uvicorn binds to `0.0.0.0` using Railway's automatic `PORT` variable (default 8000 locally).

Use service settings to reproduce this configuration: Railway currently prevents new services from opting into deprecated config-as-code files. Public checks return `200 {"status":"ok"}` from `/health` and 100 synthetic development summaries from `/api/v1/recipes?limit=100`, confirming the database path. OpenAPI documentation is at `/docs`. The Neon production branch is unused.

Railway currently runs under a trial allowance (30 days or $5 credit); continued hosting requires reviewing the account plan before that allowance expires.

Semantic retrieval, embeddings, pgvector, RAG, LLMs and authentication remain deferred. Next, evaluate Phase 1 against curated constraint scenarios and plan traceable real catalog/price data. Quantity-aware pantry inventory, unit conversion and Flutter connectivity remain future work.
