# CraveWise

CraveWise contains a Flutter mobile frontend and a separate FastAPI backend with deterministic Phase 1 meal recommendations. The mobile UI still uses local data and is not connected to the API.

## Run

Install the [Flutter SDK](https://docs.flutter.dev/get-started/install), then from this directory:

```sh
flutter pub get
flutter run
```

The scaffold includes Android and iOS projects. Building for iOS requires a macOS host with Xcode. For project checks, run `flutter analyze` and `flutter test`.

For the Python API, database setup, migrations, tests and Railway configuration, see [backend/README.md](backend/README.md).

## Current flow

Welcome → Home → Pantry → Your needs → Meals. The bottom navigation also moves between the four main screens. Pantry selections, budget, and restrictions are held in Riverpod memory for the current app session. The Home summary reflects those selections.

The Pantry screen searches a small local ingredient catalog. Meals come from a mock asynchronous source. **Meal ideas are examples only:** they are not filtered by pantry contents, budget, or restrictions, and their costs are illustrative. Craving matching is shown as a future feature.

## Code map

```text
lib/
  core/routing/            Named routes and page mapping
  modules/
    welcome/               Introduction
    dashboard/             Home summary
    pantry/                Ingredient model, provider, and UI
    constraints/           Budget and restriction state and UI
    recommendations/       Meal model, mock source, provider, and UI
  shared/
    layouts/               Main page shell and navigation
    theme/                 Palette and Material theme
    widgets/               Reused panels, headings, and background
backend/
  app/                     FastAPI routes, settings, models, schemas, services and queries
  alembic/                 Database migrations
  tests/                   Backend tests
```

Feature-specific code stays inside `lib/modules/<feature>`. Cross-feature reusable code belongs in `lib/shared`. Application infrastructure belongs in `lib/core`. Pages compose feature widgets and read their providers; mock meal data stays in the recommendation source rather than in a widget.

## CI

[GitHub Actions](https://github.com/Valtern/Cravewise/actions/workflows/ci.yml) runs on pushes to `main` and pull requests targeting `main`. Independent jobs run backend pytest and Ruff checks with Python 3.12, and Flutter analysis and tests with stable Flutter 3.35.5 (matching the local SDK). Setup actions cache pip dependencies and the Flutter SDK/pub dependencies. Tests use isolated SQLite and local mocks; CI requires no database credentials.

Railway handles deployment from `main` with **Wait for CI** enabled, so GitHub Actions must pass before normal deployment proceeds.

## Dependencies and next steps

Flutter provides the UI and named `Navigator` routes. `flutter_riverpod` owns feature state and supplies meal data. The current route table is intentionally small, and there is no code generation or additional navigation package.

The FastAPI backend has health/catalog routes and `POST /api/v1/recommendations`: exact normalized pantry matching, declared restrictions, Decimal additional-cost estimates, budget filtering and deterministic ranking. `GET /api/v1/ingredients` exposes the 74 canonical pantry names, and the public API now has lightweight per-client rate limiting and bounded request bodies. Its Neon development catalog contains 100 synthetic recipes with normalized quantities and synthetic TWD prices; see the [seed instructions](backend/README.md#synthetic-development-catalog), [frontend integration contract](backend/README.md#frontend-integration-contract) and [Phase 1 API contract](backend/README.md#phase-1-recommendations). The development API is deployed on [Railway](https://cravewise-api-development.up.railway.app/docs). Flutter/Dio integration is next. Pantry and constraints can gain persistence or API-backed state behind their existing providers. Semantic matching, embeddings, and RAG explanations remain future phases.
