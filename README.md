# CraveWise

Account verification, recovery, fingerprint unlock, session policy and safe rollout
instructions are documented in [Account security](docs/account-security.md).

CraveWise is a meal planning companion with a Flutter mobile and web frontend and a FastAPI backend with deterministic Phase 1 meal recommendations.

Meals offers **Ordinary / Experimental** directly below the craving field.
Ordinary remains the default. Experimental uses local CPU source passages and a
small pretrained entailment model; it can fall back visibly to Ordinary.
The [runtime contract](docs/source-aware-search.md) and
[measured comparison](docs/research/source-aware-search-results.md) explain its
mixed results and limitations. No general accuracy improvement is established.

The [November latency recovery and bounded token experiment](docs/research/retrieval-recovery-2026-11-07.md)
records the deployed database/region fixes and one rejected promotion. Fresh
complex-query HTTP checks took about 1.8–2.0 seconds Ordinary and 2.7–2.9 seconds
Experimental. MiniLM remains the default; the new offline ranker is not deployed.

The [first formal Phase 1 evaluation](docs/research/phase1-results.md) compares 104
frozen scenarios with an independent reference calculation. See the
[protocol](docs/research/phase1-protocol.md) and
[offline rerun instructions](backend/research/phase1/README.md). Strict
**Cook with what I have** requires every required canonical ingredient; related
forms are advisory and never bypass constraints.

The [complete-request retrieval prototype](docs/research/stage-aware-retrieval-results.md)
adds optional, source-aware GPU reranking after Phase 1. The normal CPU service
retains MiniLM; [provisioning and reproducible comparisons](backend/research/stage_aware/README.md)
document the explicit feature flag, model artifacts and evaluation limits.

The [synthetic known-item benchmark](docs/research/known-item-retrieval-results.md)
tests 192 frozen final cravings against all 884 eligible recipes. Source-recipe
Recall@5 is 76.04% for MiniLM and 92.19% for the optional GPU pipeline;
this measures rediscovery, not general recommendation accuracy. The
[benchmark package](backend/research/known_item/README.md) preserves queries,
full rankings, audits and reproducible checks.

The separate [human evaluation study](study/OPERATIONS.md) collects blinded live
MiniLM/GPU comparisons, selected ranks and original recipe/search feedback, using
reusable access keys and a local researcher dashboard. It does not change normal
Flutter or Railway retrieval. See the [study protocol](docs/research/human-study-spec.md)
and [verification results](docs/research/human-study-verification.md).

The [human-feedback audit and offline polishing](docs/research/human-feedback-results.md)
reports seven frozen paired searches, presentation findings and three rejected CPU
ranking variants. Production and the active study remain unchanged; the
[research package](backend/research/human_feedback/README.md) reproduces the comparisons.

The [CPU distillation experiment](docs/research/cpu-distillation-results.md) trains
two lightweight students from frozen Qwen judgments on Colab A100. Neither earns
promotion; normal MiniLM and the live study remain unchanged. The
[offline package](backend/research/cpu_distillation/README.md) preserves trained
model metadata, public data, complete rankings and CPU measurements.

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
2. **Pantry (`GET /api/v1/ingredients`):** Fetches all **926** canonical identities with reviewed display names, categories and search-only native aliases. Common staples, twelve categories, All ingredients and Selected replace the old 62 ingredient shortcut groups. A lazy list keeps all identities reachable; global search ranks exact names first and preserves canonical selections. Related forms remain separate. [Ingredient findings and verification](docs/ingredient-experience.md) explain twelve display clarifications, 583 search terms and four bounded herb adaptation tips. No hard-match, quantity or pricing policy changes.
3. **Your needs (Constraints):**
   - **Budget:** Maximum **additional purchase cost** in Taiwan Dollars (**NT$**), from NT$0 to **NT$1000**, in NT$10 slider increments with quick presets. Zero-budget (`NT$0`) pantry-only mode is fully supported.
   - **Restrictions:** Controlled canonical restriction filters (`pork`, `beef`, `chicken`, `seafood`, `dairy`, `egg`, `peanut`, `soy`, `gluten`, `vegetarian`, `vegan`) with friendly UI labels.
4. **Feasible Meals (`POST /api/v1/recommendations`):** Sends canonical pantry ingredients, TWD budget, and restrictions to the deterministic backend recommendation engine. Feasible meals are returned ranked by additional cost, then missing ingredient count.
   - **Navigation:** One numbered pager shows at most **five recipe cards** per page, with previous/next controls. The controller fetches bounded 100-result backend batches, caches up to eight batches for five minutes, and jumps directly to distant pages. Full-set semantic ranking happens before server slicing. Page changes reset scroll and retain expansion; refresh returns to page one. Catalog revisions and request identity prevent mixing changed results. Complete catalog, category and first exclusion counts explain the current feasible set.
   - **Cache and refresh:** A session-only LRU holds up to eight successful responses for five minutes. Its JSON identity includes budget, TWD currency, sorted pantry/restriction sets, exclusions and result limit. Equivalent ordering shares a cache entry; changed inputs have separate entries. Fresh hits show immediately without another API request. Forced refresh and expired entries fetch again while retaining existing results with subtle feedback; failures retain useful results. Cached reads work during a cooldown; new network requests still respect it. Logout clears the cache. No private history is stored on disk.
   - **Cards:** Compact bordered cards display name, prep time, servings, additional cost, ingredient chips, missing purchases and expandable pantry ingredients. The detail sheet includes the complete ingredient quantities and stored instructions; real recipe photos are not available.
   - **Cooking Instructions:** An animated, scrollable bottom sheet displays recipe name, prep time, servings, ingredient information and stored backend instructions verbatim. **Search tutorials on YouTube** opens a properly encoded recipe-name search in an external app/browser, with failure feedback. This is a search fallback, not a curated video or embedded player; no autoplay or YouTube API key is used.
   - **Empty results:** A 200 response with zero feasible meals provides actionable guidance to adjust budget, expand pantry, or relax restrictions.
   - **Rate limiting (429):** Reads `Retry-After`; one controller-owned timer updates the countdown each second and enables retry/refresh automatically at expiry without another request. The timer is cancelled when replaced or disposed.
   - **Error handling:** Dedicated handling for validation (422), rate limits (429), temporary unavailability (503), and network timeouts with retry options.
   - **Stale state detection:** Changing pantry items or constraints flags previous results as stale. Each request captures pantry/budget/restriction inputs; late responses with changed inputs require an explicit refresh.
   - **Fluid animations:** Initial visible cards fade and rise 10 px over 260 ms, staggered by 35 ms. Later cards scroll into view immediately; returning to a previously visited card does not replay its entrance. Selected pantry chips fade/scale in and out over 180 ms. Built-in Flutter animations retain progress on ordinary rebuilds and dispose with their widgets.

The authenticated shell plays one 620 ms farm approach on login, signup and session restore. Cached scenery layers scale/shift independently, with stronger foreground wheat depth; Home content only fades/settles slightly. Reduced motion shows the final framing immediately and stops in-progress entry. The bottom bar is transparent with a faint divider, so scenery continues behind it and its safe area. Shared pagination omits redundant page-count text and uses a soft gold halo, retaining 48 px controls and screen-reader page/selection labels.

5. **Settings:** Available from the shared header. Customers can edit their name, read their email and log out. Email editing, password change/reset, email verification and profile pictures are intentionally absent.

## Account preferences

Authenticated `GET` and `PUT /api/v1/auth/preferences` store canonical pantry names, integer NT$0–1000 budget and controlled restriction keys in one customer-owned record. Old-service 404, temporary failures and malformed responses keep a valid customer in the app with a non-blocking warning. Saving remains disabled until **Reload saved setup** succeeds; reload replaces the current device setup with saved values. Exhausted 401 recovery clears invalid auth. Bootstrap auth errors expose **Sign out on this device**, which clears local material without waiting for remote revocation; late refresh results cannot recreate the session.

Edits stay in Riverpod and save after 700 ms without another change; writes are serialized. App pause and logout flush pending edits. Save failures retain edits with visible retry feedback. Logout retains the account’s saved setup, and the next login restores it. There is no offline queue or device conflict engine: the last successful full-record save wins. Abrupt process termination before a save completes can lose recent edits.

Deploy backend migration `0003_customer_preferences` and its API before distributing this Flutter build. Commit/publish migrations before applying them; Railway applies the committed migration through its normal pre-deploy command after approved main integration and CI. Production is untouched.

## Sessions and shared visuals

Auth lives in `lib/modules/auth/`; private Settings lives in `lib/modules/settings/`. Route decisions are centralized in `AppRoutes`. Dio account requests attach an in-memory access token and retry once after a shared refresh rotation. Only the refresh token is persisted using `flutter_secure_storage` (10.3.4); passwords are never stored by the app. Access expires after 15 minutes; a refresh session expires after 30 days without extending on rotation. Invalid sessions return to auth; temporary bootstrap outages retain the saved session and offer retry. Logout flushes pending preference edits and clears private in-memory pantry/constraints/results while retaining saved account preferences and the generic catalog cache. Offline logout clears local storage and explains that remote revocation could not complete.

Android secure storage requires Android 6.0+ (API 23); app backup is disabled to avoid restoring unusable encrypted credentials. Web uses the package's experimental WebCrypto/encrypted local storage implementation, requires **HTTPS or localhost**, and is bound to the browser/origin. It is accessible to same-origin JavaScript, unlike an HttpOnly cookie: deployment must use HTTPS, HSTS and appropriate script/security headers. A change of hostname or port creates a separate session store. Account requests reject non-HTTPS remote API hosts; loopback HTTP is supported for local development. No client signing secret or auth key is configured.

All screens share warm parchment, mustard gold and olive/charcoal, compact rectangular panels and procedural paper grain. `GrainBackground` paints a restrained native landscape of soft hills, field contours, a small farm/silo, fence and foreground wheat. Cached layers move by different small amounts during navigation, then stop. No image or animation dependency is added.

`PrimaryShell` keeps one environment and bottom bar around the existing named screens. Home → Pantry → Your needs → Meals uses brief directional travel and fades; reverse navigation reverses travel. Deliberate horizontal touch swipes change one section, requiring at least 72 px travel, at most 28 px vertical drift and a 2.5:1 horizontal ratio. Vertical lists and sliders claim their gestures first; mouse text selection remains available. Entry after sign-in, signup or session restore reveals the environment over 620 ms, with content settling slightly later while remaining interactive. Get started softly reveals the same scenery around the signup form. Authentication and preference loading never wait for animation.

OS reduced motion removes lateral travel/parallax and makes custom feedback, chips, cards and cooking-sheet transitions immediate. Preference feedback and the update badge use brief native state transitions. The landscape stays still when idle. Physical Android performance remains to be checked when a phone is connected; web rendering and deterministic touch tests verify layout and interaction separately.

### Rendering performance

The deterministic paper grain is retained as one viewport-sized image per mounted background, at the current device pixel ratio. It is regenerated on size/DPR changes and disposed on replacement or unmount. Scenery, parallax, fades, timing and reduced motion are preserved; no graphics dependencies or renderer changes were added.

On 5 October 2026, Flutter 3.47.6 **profile mode** on Windows/Impeller GLES measured the real app widgets with isolated network/session fixtures (74 ingredients, 59 meals, 374 × 805 viewport, DPR 1). Three repeats used `FrameTiming`; a separate VM timeline and grain-only diagnostic identified raster command replay as the main cost. Median per-run p95 raster times:

| Interaction | Before | After |
| --- | ---: | ---: |
| Field entrance | 27.1 ms | 5.2 ms |
| Tab navigation | 27.5 ms | 6.6 ms |
| Pantry scrolling | 70.5 ms | 4.7 ms |
| Meal scrolling | 81.8 ms | 4.2 ms |

Idle generated zero frames. Reference artwork matched exactly at DPR 1 and 3. This earlier pass left large result creation UI spikes (up to 126 ms in that fixture), and first texture creation has a one-time cost. The desktop reported a 240 Hz display; these results do **not** establish Android 60/120 Hz acceptance. No phone was connected. Validate the same interactions in Android profile mode before claiming phone smoothness.

### Recommendation performance

The remaining result-creation spike came from mounting, laying out and animating every returned card, plus measuring every height for index navigation. Recommendations now use two native lazy `SliverList`s around a shortcut anchor; only visible cards and a small scroll buffer mount. Page tracking examines mounted cards only. Expansion is retained as small per-result state, while shared page controls remain unchanged. Distant shortcuts re-anchor immediately; jumping back to the current anchor can still animate. Tiny responses retain compact panel height. Pantry rendering and the scenery/grain cache are unchanged.

On 5 October 2026, matching **profile-mode** fixtures measured 100 returned meals, 74 pantry ingredients and a controlled 300 ms response delay. Three repeats used `FrameTiming`; tracing ran separately. Windows used Impeller GLES at 374 x 805/DPR 1. Physical Android used the connected **Galaxy S24 Ultra (SM-S928B), Android 16, Impeller Vulkan, 1440 x 3120/DPR 3.75, reporting 120 Hz**. Median per-run measurements:

| Measurement | Windows before / after | Phone before / after |
| --- | ---: | ---: |
| Result creation UI p95 | 14.4 / 1.4 ms | 19.8 / 1.9 ms |
| Largest creation UI frame per run | 137.6 / 9.1 ms | 82.3 / 14.9 ms |
| Repeated request completion, controlled latency | 335.5 / <1 ms | 340.8 / <1 ms |
| Normal scroll UI p95, 950 px over 2 seconds | 1.0 / 0.4 ms | 1.8 / 0.9 ms |
| Stress scroll UI p95, entire list over 0.9 seconds | 2.2 / 10.0 ms | 5.3 / 14.5 ms |

All 100 cards were mounted before; four remained mounted after the measured result/scroll actions. Fresh repeated requests made **zero** network calls after caching. The phone also exercised remote page shortcuts with expansion surviving remount, the cooking sheet, and tab navigation. A separate profile fixture package preserved the installed app and account data; no test release was published. These timings measure real app widgets with controlled data, not live backend latency. Cold startup/shader costs and every animation are not guaranteed within a 120 Hz budget. Extreme sweeps trade eager upfront work for on-demand card creation and remain a bottleneck.

The historical profile measurements above describe the earlier continuous-list build. Current navigation uses five-card pages, complete-set server ranking and bounded batches; see [catalog expansion](docs/research/catalog-expansion.md) for current coverage and resource measurements. Deterministic 700-result tests verify all 140 pages with seven backend calls. Cache ordering, expiry, forced refresh, failures, changed constraints/revisions, expansion and small screens remain covered. RAG is not implemented.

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
    layouts/               AppScaffold and PrimaryShell with shared environment/navigation
    theme/                 AppTheme, AppPalette, typography and reduced-motion policy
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

**Permanent identity:** keep `com.cravewise.cravewise`, the same release signing certificate and a strictly increasing build number (`version: 0.2.2+4`). Local private material is in `D:\Internship project\Secrets\CraveWise\`: keystore, signing properties, public certificate and backup instructions. Gradle also accepts `CRAVEWISE_SIGNING_PROPERTIES`; otherwise it finds the sibling Secrets directory. Missing release signing fails clearly. Never commit/upload signing material; keep a separate private offline backup, because losing the key breaks future updates.

The first official updater-enabled APK must be installed manually once. Existing **debug-signed** builds cannot update to the permanent certificate: uninstall the development build first (clears local app data), then sign in again to restore account preferences. Future official signed releases update in place.

### Automatic Android delivery

Normal development remains `experimental` → PR/CI → approved `main` integration → normal main CI → automatic signed Android publication. The existing Android release workflow listens for successful **CI** push runs on **main**, checks out that exact source SHA, and requires an associated merged main PR. PRs only test and cannot access the signing/publication job. Failed CI, direct pushes and superseded main commits do not publish.

Every user-approved PR merge to main releases an APK, including backend, docs, data and infrastructure changes. No manual patch bump or `release-notes.md` change is required. CD reads public `latest.json` and selects the greater of its **next patch** and the explicit `pubspec.yaml` semantic version (a manual milestone floor). The build code is the greater of **public versionCode + 1** and the source build code. For example, public `0.2.4+6` becomes `0.2.5+7`; `0.2.9` becomes `0.2.10`; an explicit higher `0.3.0` or `1.0.0` is respected. Flutter receives `--build-name`/`--build-number`; CI never modifies source or creates follow-up version commits.

Optional PR notes use an exact `## Customer release notes` heading with 1–10 plain `- ` bullets (at most 240 characters each). Without that section, CD publishes a concise PR-title note. Only these notes, PR number and source SHA enter the distribution repository; the private PR body/source are never copied. Maintainers should review customer wording before approving the merge. The legacy `Android release: not required` marker has no effect: every approved merge releases.

`latest.json` retains the installed updater's existing fields and adds compatible `sourceCommit`/`sourcePr` traceability. Replaying the same current main SHA skips setup/build/publication before assigning a new patch. An interrupted draft or published release for that SHA blocks another release and requires recovery. Superseded source remains ineligible, and automatic/manual jobs share the existing release concurrency group.

**Actions emergency fallback:** open **Android release → Run workflow**, select **main**, leave version empty (or supply the currently planned version), provide customer notes and enable **publish**. Default `false` builds/verifies without publication. Local PowerShell 7 uses `./scripts/publish-android-release.ps1 -ReleaseNotes 'Describe the actual changes'`; add `-VerifyOnly` for build/verification only or `-Automatic` to use the merged PR notes. Historical `release-notes.md` is retained but no longer required for normal delivery.

Both paths reuse `scripts/publish-android-release.ps1`: clean exact current main source, latest successful normal CI, associated merged main PR, healthy GET/PUT preference backend, pinned permanent certificate and matching APK package/version. Increasing released version/code, uploaded SHA-256/size, draft-first publication and the original manifest blob SHA guard remain mandatory. On partial failure inspect/recover the existing draft/release; do not blindly overwrite or invent another version. No public release is created by PR tests.

### Release authorization and signing

Configure the private source repository's **android-release** GitHub Environment with deployment access restricted to **main**, and these three environment secrets:

| Secret | Value source |
| --- | --- |
| `RELEASE_REPO_TOKEN` | Expiring fine-grained PAT owned by Valtern; select **only Cravewise-Releases**, repository **Contents: read and write**, no other optional permissions. |
| `ANDROID_KEYSTORE_BASE64` | Base64 of the existing permanent `.p12`, uploaded directly from the private local file. |
| `ANDROID_SIGNING_PROPERTIES` | Existing private signing.properties content; CI replaces only storeFile with its temporary runner path. |

The job's automatic `GITHUB_TOKEN` has only Contents/Actions read access to check private source CI; it is separate from the public distribution token. [GitHub release publication accepts Contents write permission](https://docs.github.com/en/rest/releases/releases). The release repository contains no workflows, so no Workflows permission is needed. Use environment review protection if available on the account plan. Never enter keys/tokens into chat, source files, APKs or metadata. CI creates signing files with restrictive permissions under `RUNNER_TEMP`, captures build/signature/CLI output, and removes the files in `finally`; it does not upload signing files or build logs as artifacts. Certificate fingerprint verification is independent of supplied CI signing material. Keep the existing local key and private offline backup.

When a release token is supplied, both verify-only and publishing runs require a fine-grained token, prove Contents write by recreating the existing public README Git blob (no file/ref/release changes), and require denied access to the private source repository. This verifies the configured token's useful permissions; it cannot prove that no unrelated public repository was selected, so keep the account's selected-repository setting limited to Cravewise-Releases.

Before real catalog promotion, deploy committed migration `0004_catalog_provenance` through the normal approved main/Railway sequence. The lightweight release health/OpenAPI gate cannot prove every migration or runtime behavior; backend CI exercises local migration preservation and recommendations.

**Credential remediation, 3 October 2026:** the exposed Git Credential Manager OAuth token was active, revoked through GitHub's credential revocation API, confirmed unauthorized (HTTP 401), and removed from the local credential cache. Redacted scanning found no secrets in local source Git objects/history, tracked Actions files, public release Git history/metadata or both published APKs; the ignored backend `.env` remains local. No history rewrite was needed. Reauthenticate normal Git access with a fresh credential. Release automation requires the environment secrets above; a prepared workflow alone does not configure them.

## Experimental Android cooking assistant

Open a recommended recipe’s cooking instructions and choose **Ask Tony**. The optional model downloads in the app. [Setup, handset measurements and review status](docs/on-device-assistant.md)
