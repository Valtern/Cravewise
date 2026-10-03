# CraveWise

CraveWise is a meal planning companion with a Flutter mobile and web frontend and a FastAPI backend with deterministic Phase 1 meal recommendations.

The Flutter app connects to the publicly deployed Railway development API:
**`https://cravewise-api-development.up.railway.app`**

## Run

Use Flutter 3.47.6 (the CI version), then from this directory:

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

1. **Landing → Sign in / Create account → Home:** Private customer accounts use name, normalized email and password (12–128 characters). Startup restores the secure session and attempts account preference loading. A valid customer can enter even when preferences are unavailable. Home greets the customer and offers pantry, needs, meals and Settings action cards.
2. **Pantry (`GET /api/v1/ingredients`):** Fetches the canonical 74-ingredient catalog from the backend. A bounded continuous list stays finger-scrollable; page shortcuts smoothly jump in groups of **15** ingredients and follow manual scrolling. Page count derives from local search results; search resets the list position without losing selections. Selection stays in Riverpod throughout the app session, with animated shelf chips.
3. **Your needs (Constraints):**
   - **Budget:** Maximum **additional purchase cost** in Taiwan Dollars (**NT$**), from NT$0 to **NT$1000**, in NT$10 slider increments with quick presets. Zero-budget (`NT$0`) pantry-only mode is fully supported.
   - **Restrictions:** Controlled canonical restriction filters (`pork`, `beef`, `chicken`, `seafood`, `dairy`, `egg`, `peanut`, `soy`, `gluten`, `vegetarian`, `vegan`) with friendly UI labels.
4. **Feasible Meals (`POST /api/v1/recommendations`):** Sends canonical pantry ingredients, TWD budget, and restrictions to the deterministic backend recommendation engine. Feasible meals are returned ranked by additional cost, then missing ingredient count.
   - **Navigation:** Requests `limit: 100` for the small development catalog. All returned meals remain in one bounded continuous list; shortcuts jump in groups of **5** using measured card positions, including expanded cards. Manual scrolling updates the current page. New responses reset navigation; scrolling and page changes make no API requests. Both navigators keep previous/current/next on one row, reducing visible numbers at narrow widths. Phone viewports naturally show fewer tall cards; group sizes define jump indices, not separate result pages.
   - **Cards:** Compact bordered cards display name, prep time, servings, additional cost, ingredient chips, missing purchases and expandable pantry ingredients. The detail sheet includes the complete ingredient quantities and stored instructions; real recipe photos are not available.
   - **Cooking Instructions:** An animated, scrollable bottom sheet displays recipe name, prep time, servings, ingredient information and stored backend instructions verbatim. **Search tutorials on YouTube** opens a properly encoded recipe-name search in an external app/browser, with failure feedback. This is a search fallback, not a curated video or embedded player; no autoplay or YouTube API key is used.
   - **Empty results:** A 200 response with zero feasible meals provides actionable guidance to adjust budget, expand pantry, or relax restrictions.
   - **Rate limiting (429):** Reads `Retry-After`; one controller-owned timer updates the countdown each second and enables retry/refresh automatically at expiry without another request. The timer is cancelled when replaced or disposed.
   - **Error handling:** Dedicated handling for validation (422), rate limits (429), temporary unavailability (503), and network timeouts with retry options.
   - **Stale state detection:** Changing pantry items or constraints flags previous results as stale. Each request captures pantry/budget/restriction inputs; late responses with changed inputs require an explicit refresh.
   - **Fluid animations:** Cards fade and rise 10 px over 260 ms, staggered by 35 ms (delay capped at 350 ms). Selected pantry chips fade/scale in and out over 180 ms. Built-in Flutter animations retain progress on ordinary rebuilds and dispose with their widgets.

5. **Settings:** Available from the shared header. Customers can edit their name, read their email and log out. Email editing, password change/reset, email verification and profile pictures are intentionally absent.

## Account preferences

Authenticated `GET` and `PUT /api/v1/auth/preferences` store canonical pantry names, integer NT$0–1000 budget and controlled restriction keys in one customer-owned record. Old-service 404, temporary failures and malformed responses keep a valid customer in the app with a non-blocking warning. Saving remains disabled until **Reload saved setup** succeeds; reload replaces the current device setup with saved values. Exhausted 401 recovery clears invalid auth. Bootstrap auth errors expose **Sign out on this device**, which clears local material without waiting for remote revocation; late refresh results cannot recreate the session.

Edits stay in Riverpod and save after 700 ms without another change; writes are serialized. App pause and logout flush pending edits. Save failures retain edits with visible retry feedback. Logout retains the account’s saved setup, and the next login restores it. There is no offline queue or device conflict engine: the last successful full-record save wins. Abrupt process termination before a save completes can lose recent edits.

Deploy backend migration `0003_customer_preferences` and its API before distributing this Flutter build. Commit/publish migrations before applying them; Railway applies the committed migration through its normal pre-deploy command after approved main integration and CI. Production is untouched.

## Sessions and shared visuals

Auth lives in `lib/modules/auth/`; private Settings lives in `lib/modules/settings/`. Route decisions are centralized in `AppRoutes`. Dio account requests attach an in-memory access token and retry once after a shared refresh rotation. Only the refresh token is persisted using `flutter_secure_storage` (10.3.4); passwords are never stored by the app. Access expires after 15 minutes; a refresh session expires after 30 days without extending on rotation. Invalid sessions return to auth; temporary bootstrap outages retain the saved session and offer retry. Logout flushes pending preference edits and clears private in-memory pantry/constraints/results while retaining saved account preferences and the generic catalog cache. Offline logout clears local storage and explains that remote revocation could not complete.

Android secure storage requires Android 6.0+ (API 23); app backup is disabled to avoid restoring unusable encrypted credentials. Web uses the package's experimental WebCrypto/encrypted local storage implementation, requires **HTTPS or localhost**, and is bound to the browser/origin. It is accessible to same-origin JavaScript, unlike an HttpOnly cookie: deployment must use HTTPS, HSTS and appropriate script/security headers. A change of hostname or port creates a separate session store. Account requests reject non-HTTPS remote API hosts; loopback HTTP is supported for local development. No client signing secret or auth key is configured.

All screens share the supplied mockup’s warm parchment, mustard gold and olive/charcoal, compact rectangular panels, procedural paper grain and wheat/grass silhouettes. One reusable `GrainBackground` continues behind the transparent bottom navigation with gold icon-and-label highlights and decorates auth/cooking views. Existing native animations remain; auth transitions and feedback use small fades/size changes.

## Code Map

```text
lib/
  core/
    network/               Dio client, ApiConfig (--dart-define), and ApiException handling
    routing/               AppRoutes and smooth navigation transitions
  modules/
    welcome/               Product landing
    auth/                  Customer state, secure refresh storage, bootstrap and auth forms
    settings/              Private name update and logout
    dashboard/             Personalized Home action cards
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
  auth_theme_test.dart     Auth/session lifecycle, route guards and phone theme/layout tests
```

## CI

[GitHub Actions](https://github.com/Valtern/Cravewise/actions/workflows/ci.yml) runs on pushes to `main` and pull requests targeting `main`. Independent jobs run:
- Backend pytest and Ruff checks with Python 3.12.
- Flutter analysis (`flutter analyze`) and tests (`flutter test`) with stable Flutter 3.47.6.

Flutter tests use mocked network adapters and do not depend on external services or live network credentials during CI.

Android's main manifest includes `INTERNET` for release API access. Verify platform outputs with `flutter build apk --release` and `flutter build web`. Release builds require the permanent signing configuration described below; debug builds retain normal debug signing.

Development changes use the existing `experimental` branch; verify CI before updating `main`. Do not create extra development branches.

Android build compatibility uses Gradle 8.14.3, AGP 8.11.1 and Kotlin 2.2.20 with the existing plugin DSL. A future AGP 9 migration remains separate work.

## Android releases and updates

[Cravewise-Releases](https://github.com/Valtern/Cravewise-Releases) is public and contains only compiled signed APKs and distribution metadata. Source stays private. The updater reads [latest.json](https://raw.githubusercontent.com/Valtern/Cravewise-Releases/main/latest.json) without a GitHub token, checks once at startup and offers manual checks in Settings. Failures never block auth or the app. A higher numeric `versionCode` adds a small **!** to Settings; downloads start only after the customer taps **Download and install update**.

Dio downloads to app cache with progress and bounded HTTPS redirects to GitHub asset hosts. SHA-256 must match before installation. Android checks the archive package ID, higher/exact versionCode and signing certificate against the installed app, rechecks the checksum, then uses a restricted FileProvider content URI to open the system installer. If needed, it opens Android's **Install unknown apps** page for CraveWise; return and tap **Install downloaded update** again. Android still asks for installation confirmation. No broad storage permission or silent installation is used. APK install controls are hidden on web/iOS and other platforms.

**Permanent identity:** keep `com.cravewise.cravewise`, the same release signing certificate and a strictly increasing build number (`version: 0.2.0+2`). Local private material is in `D:\Internship project\Secrets\CraveWise\`: keystore, signing properties, public certificate and backup instructions. Gradle also accepts `CRAVEWISE_SIGNING_PROPERTIES`; otherwise it finds the sibling Secrets directory. Missing release signing fails clearly. Never commit/upload signing material; keep a separate private offline backup, because losing the key breaks future updates.

The first official updater-enabled APK must be installed manually once. Existing **debug-signed** builds cannot update to the permanent certificate: uninstall the development build first (clears local app data), then sign in again to restore account preferences. Future official signed releases update in place.

Publish with authenticated GitHub CLI and PowerShell 7: `./scripts/publish-android-release.ps1`. It requires a clean checkout at the exact merged `origin/main`, green main CI and a deployed preference API, builds/signature-checks the APK, publishes the release/checksum, then updates `latest.json`. Override `-Flutter`, `-GitHubCli` or `-AndroidBuildTools` for local tool paths. The existing `experimental` branch can fast-forward to merged main; no extra source branch is needed. Confirm Neon development is at `0003_customer_preferences` and live old-account checks pass before running it. Publication is manual; no cross-repository Actions token is configured.
