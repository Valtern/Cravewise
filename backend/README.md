# CraveWise backend

The backend is a small FastAPI modular monolith for CraveWise Phase 1. It has a recipe catalog schema and a basic read endpoint. The Flutter app is still local/mock and does not call this API yet.

## Structure

```text
app/core/           Environment settings and SQLAlchemy session dependency
app/models/         Recipe, ingredient, recipe quantity, price estimate and tag tables
app/schemas/        API responses and future meal-search request contract
app/repositories/   Database queries
app/services/       Application-facing operations
app/api/routes/     Health and versioned recipe routes
alembic/            Schema migrations
tests/              API, configuration and migration tests
```

The API uses synchronous FastAPI handlers and SQLAlchemy sessions. `GET /health` is a liveness check and works without a database. `GET /api/v1/recipes?limit=20` lists catalog summaries; it returns 503 when no database is configured or available. The schema also defines normalized pantry, exclusion, budget and currency inputs for a later recommendation endpoint. No recommendation algorithm exists yet.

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

The first migration creates `recipes`, `ingredients`, `recipe_ingredients`, `ingredient_prices` and `recipe_tags`. Ingredient names have a unique normalized key. Quantity and price values are decimal estimates, with a currency and observation timestamp for each price. There are no seed recipes or live prices.

The initial migration was verified on the Neon `development` branch with upgrade, schema inspection, downgrade, re-upgrade and `alembic check`. The API returned an empty recipe list from Neon. Automated pytest checks continue to use temporary SQLite and do not require Neon.

## Railway readiness

For this monorepo, set the Railway service root directory to `/backend`; Railway then [detects its Dockerfile](https://docs.railway.com/builds/dockerfiles). The container runs Uvicorn on `0.0.0.0` using Railway's `PORT` variable (default 8000 locally). Add `DATABASE_URL` and deployed `CORS_ORIGINS` as Railway variables, run `alembic upgrade head` against the intended database, then expose a domain. Railway deployment has not been performed.

Semantic retrieval, embeddings, pgvector, RAG, LLMs, authentication and the constraint recommendation pipeline are deferred. The next backend step is implementing Phase 1 filtering, pantry comparison and estimated additional cost behind the existing request contract.
