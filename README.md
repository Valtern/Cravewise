# CraveWise

CraveWise is a meal planning companion with a Flutter mobile and web frontend and a FastAPI backend with deterministic Phase 1 meal recommendations.

The Flutter app connects to the publicly deployed Railway development API:
**`https://cravewise-api-development.up.railway.app`**

## Run

Install the [Flutter SDK](https://docs.flutter.dev/get-started/install), then from this directory:

```sh
flutter pub get
flutter run
```

To configure a custom API host at compile time:

```sh
flutter run --dart-define CRAVEWISE_API_BASE_URL=https://cravewise-api-development.up.railway.app
```

For Flutter web development on the backend's permitted CORS origin:

```sh
flutter run -d chrome --web-port 3000
```

For project checks, run:

```sh
flutter analyze
flutter test
```

For the Python API, database setup, migrations, tests and Railway configuration, see [backend/README.md](backend/README.md).

## Phase 1 Flutter & API Flow

1. **Welcome → Home:** The dashboard summarizes your selected pantry ingredients, budget limit, and active food restrictions held in Riverpod state.
2. **Pantry (`GET /api/v1/ingredients`):** Fetches the canonical 74-ingredient catalog from the backend. Search and filter locally, select items, and manage shelf items with animated transitions. Selection is tracked in Riverpod by canonical lowercase identifier and persists throughout the app session.
3. **Your needs (Constraints):**
   - **Budget:** Configured in Taiwan Dollars (**NT$**) from NT$0 to NT$300 with quick presets. Zero-budget (`NT$0`) pantry-only mode is fully supported.
   - **Restrictions:** Controlled canonical restriction filters (`pork`, `beef`, `chicken`, `seafood`, `dairy`, `egg`, `peanut`, `soy`, `gluten`, `vegetarian`, `vegan`) with friendly UI labels.
4. **Feasible Meals (`POST /api/v1/recommendations`):** Sends canonical pantry ingredients, TWD budget, and restrictions to the deterministic backend recommendation engine. Feasible meals are returned ranked by additional cost, then missing ingredient count.
   - **Cards:** Display meal name, cuisine, prep time, servings, estimated additional purchase cost (NT$), missing ingredients to buy, and expandable covered pantry ingredients.
   - **Empty results:** A 200 response with zero feasible meals provides actionable guidance to adjust budget, expand pantry, or relax restrictions.
   - **Rate limiting (429):** Reads `Retry-After`; one controller-owned timer updates the countdown each second and enables retry/refresh automatically at expiry without another request. The timer is cancelled when replaced or disposed.
   - **Error handling:** Dedicated handling for validation (422), rate limits (429), temporary unavailability (503), and network timeouts with retry options.
   - **Stale state detection:** Changing pantry items or constraints flags previous results as stale. Each request captures pantry/budget/restriction inputs; late responses with changed inputs require an explicit refresh.
   - **Fluid animations:** Cards fade and rise 14 px over 260 ms, staggered by 35 ms (delay capped at 350 ms). Selected pantry chips fade/scale in and out over 180 ms. Built-in Flutter animations retain progress on ordinary rebuilds and dispose with their widgets.

## Code Map

```text
lib/
  core/
    network/               Dio client, ApiConfig (--dart-define), and ApiException handling
    routing/               AppRoutes and smooth navigation transitions
  modules/
    welcome/               Introduction
    dashboard/             Home summary tile and status
    pantry/                Canonical ingredient model, service, provider, and UI
    constraints/           TWD budget and restriction state, provider, and UI
    recommendations/       Response models, service, controller state, and meal cards
  shared/
    layouts/               AppScaffold with responsive layout and navigation
    theme/                 AppTheme, AppPalette, and typography
    widgets/               AppPanel, SectionHeading, and GrainBackground
backend/
  app/                     FastAPI routes, settings, models, schemas, services, and queries
  alembic/                 Database migrations
  tests/                   Backend pytest suite
test/
  network_test.dart        ApiConfig and ApiException error mapping tests
  pantry_test.dart         Pantry catalog loading, search, selection, and retry tests
  constraints_test.dart    TWD budget and restriction toggle tests
  recommendations_test.dart Recommendation payload, models, 429 cooldown, and empty state tests
  widget_test.dart         End-to-end full user navigation flow test
```

## CI

[GitHub Actions](https://github.com/Valtern/Cravewise/actions/workflows/ci.yml) runs on pushes to `main` and pull requests targeting `main`. Independent jobs run:
- Backend pytest and Ruff checks with Python 3.12.
- Flutter analysis (`flutter analyze`) and tests (`flutter test`) with stable Flutter 3.35.5.

Flutter tests use mocked network adapters and do not depend on external services or live network credentials during CI.

Android's main manifest includes `INTERNET` for release API access. Verify platform outputs with `flutter build apk --release` and `flutter build web`. The current release build still uses the scaffold's debug signing key; distribution signing remains future work.
