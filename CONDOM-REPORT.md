# CraveWise security review

December 1, 2026 · Defensive audit and remediation · `experimental` at baseline `d116ea7`

Eight security findings are recorded below. The most urgent was the critical React
Server Components advisory in the study's resolved build graph. The patched study
build, including its Worker and D1 data flow, passed local verification. GitHub's
`main` branch now requires pull requests and existing CI checks, and Dependabot
alerts are enabled. Code fixes are in this checkout. Their deployment to Railway,
the Android release channel and the separate study site remains unverified.

## Application and scope

- **CraveWise app.** Flutter serves Android and other targets. A FastAPI service on
  Railway uses Neon PostgreSQL for the catalog, customer accounts, sessions and
  preferences. Resend delivers verification and recovery codes. Recipe search runs
  against the server's catalog and local models. Customer data includes names,
  emails, saved pantry items, budgets and dietary restrictions. Android fingerprint
  login uses on-device Keystore authentication with a separate random device token.
- **Taste Study.** A separate Sites-hosted Vinext Worker uses D1 for key-based
  sessions, consent, cravings, preferences, ratings and notes. Its local inference
  worker and researcher interface have distinct credentials. Participant-facing
  receipts omit unseen items and model identities. Training consent is optional.
- Review covered tracked source and available Git history, resolved npm and Dart
  lockfiles, the installed backend Python environment, runtime grants and release
  workflows. Tests used synthetic records and local resources. The GitHub
  control-plane changes below were separately verified. Hosted study/API traffic,
  production data, credentials and published APKs were outside this audit's tests.

## Security findings

Severities describe the evidence at the affected layer. A dependency advisory
describes the installed version. Exploitability on a specific deployment requires
separate evidence.

| ID | Severity | Finding and evidence | Resolution |
| --- | --- | --- | --- |
| CW-01 | Critical dependency advisory | `react-server-dom-webpack` 19.2.6 was selected by the study lockfile. Vinext uses the package in its server build despite its `devDependencies` declaration. CI's production-only audit excluded it. [React critical advisory](https://github.com/advisories/GHSA-xqc2-xf4c-x3h3), [React denial-of-service advisory](https://github.com/advisories/GHSA-wx67-qw84-cm4g) | Align React, React DOM and RSC at 19.2.9. Update Vinext and the Vite RSC plugin, and audit the full build graph in CI. Zero critical npm records remain in the updated lockfile. |
| CW-02 | High dependency advisories | The study's pre-change npm audit returned 31 high records across resolved packages and their affected dependants. It also reported a moderate Next.js advisory group. The CLI, preview and build packages are present during development and CI. [Next.js advisory example](https://github.com/advisories/GHSA-f3mh-rxg3-f5g2), [ws advisory example](https://github.com/advisories/GHSA-96hv-2xvq-fx4p) | Use Next.js 16.4.6 and Vite 8.1.6, update affected lockfile entries and apply scoped overrides for packages pinned by their parent. The full audit returns zero high records. |
| CW-03 | High | GitHub initially showed no required review path or applicable branch rules for `main`, whose passing CI enables automatic signed APK publication. Dependabot alerts were disabled. | Enabled alerts. `main` now requires pull requests, four existing GitHub Actions checks and administrator compliance, and disallows force pushes. Zero third-party approvals are required for the solo-owner workflow. |
| CW-04 | Medium | The study request handler previously selected the worker's 16 MiB body limit from the URL before checking its worker credential. Unauthenticated clients could make the server buffer substantially more data than the ordinary 64 KiB limit. | Gate the larger limit on the same credential check used by the worker handler. Verified both limits with an isolated Worker, an ephemeral D1 database and benign synthetic requests. |
| CW-05 | Medium | OSV matched installed `dnspython` 2.8.0, `filelock` 4.1.1 and `setuptools` 84.0.0. The DNS advisories are high severity upstream. The inspected email-validation route does not perform DNS deliverability checks. The other advisories concern local filesystem access or installations. [dnspython](https://github.com/advisories/GHSA-vvf4-9x63-8xvv), [filelock](https://github.com/advisories/GHSA-69hj-f68j-2879), [setuptools](https://github.com/advisories/GHSA-xmj3-9gf7-h52w) | Raise safe minimums to 2.9.2, 4.2.1 and 84.1.0 respectively. OSV returned no records for those three versions. The local backend test run used the patched versions. |
| CW-06 | Medium | Both workflows used mutable GitHub Action version tags. The release workflow processes the permanent Android signing material and a public-release credential. [GitHub secure-use reference](https://docs.github.com/en/actions/reference/security/secure-use) | Pin actions in both workflows to the full commit SHA resolved from each existing upstream tag. All 93 Android release safety checks passed using local fixtures. |
| CW-07 | Low | The Railway Dockerfile had no runtime `USER`. An API process compromise would run with additional privileges inside the container. | Build and download existing model artifacts as before, then start the API as a dedicated non-root user. Docker's Linux daemon was unavailable here, so the image-level check remains open. |
| CW-08 | Low | The login admission parser handled ordinary validation errors but allowed a decoder recursion failure to escape as an internal server error. | Return a generic 422 for that failure without reaching the login route or spending the account-specific quota. A simulated decoder failure verifies that the middleware releases its request slot. |

## Remaining dependency findings

- The full study npm audit fell from **1 critical, 31 high, 16 moderate and 2 low**
  to **0 critical, 0 high, 4 moderate and 0 low**. The four remaining records trace
  to the Drizzle CLI's legacy esbuild loader and related dependency entries.
  The production-only audit returned **zero**. The bundled Worker was rebuilt
  from the same lockfile used for the full audit.
- The backend environment's **65 installed Python distributions** returned four
  affected packages in the OSV batch query. Three packages were updated. The
  optional research and laptop-GPU environment still uses `transformers` 4.57.6.
  The pinned Qwen loaders verify artifact digests, disable remote code, load
  locally and require safetensors. Inference inputs do not select model paths.
  The Railway API installs the base project without the reranking extra.
  Upgrading to Transformers 5.24.1 would require changing the shared tokenizers
  pin and revalidating the frozen research toolchain. [Transformers advisory example](https://github.com/advisories/GHSA-29pf-2h5f-8g72)
- Pub's advisory feed returned no matches for the **58 hosted Dart versions** in
  `pubspec.lock`. This check covers packages in the lockfile. Android native
  transitive dependencies and the Flutter SDK itself require separate evidence.
  [Dart advisory documentation](https://dart.dev/tools/pub/security-advisories)

## Privacy and study observations

- The tracked customer sign-up flow collects name and email without a
  customer-facing privacy notice in that flow. The account API also lacks a
  customer deletion route. Confirm the operator, territories, retention schedule
  and rights contact before publishing a collection notice or making deletion
  promises. If Taiwan's Personal Data Protection Act applies, Article 8 specifies
  the collection notice and how rights can be exercised. App-store account
  deletion requirements depend on distribution. The reviewed release workflow
  publishes a sideloadable Android APK. [Taiwan PDPA](https://law.pdpc.gov.tw/EngLawContent.aspx?id=5&lan=E), [Google Play user data policy](https://support.google.com/googleplay/android-developer/answer/10144311)
- The study has explicit research consent, separate training consent, participant
  receipts and researcher-assisted withdrawal instructions. The isolated Worker
  test verified ownership and withdrawal cascades. Applying withdrawal markers
  and retention to prior exports is an operator procedure. Raw free-text responses
  can still contain identifying information supplied voluntarily.
- The checked app paths contain no payment, subscription, advertising pixel or
  session-replay implementation. Collection threshold and geography questions
  for other privacy regimes, minors, native distribution duties and any formal
  research obligations require owner facts. The study's accessibility and legal
  status require separate reviews.

## Controls checked

- Private API operations resolve a database-backed bearer session and bind account
  preferences to the authenticated customer. Argon2id protects passwords. The
  current ownership-proof code supports one-time HMAC codes, rolling and global
  email limits, and password recovery that revokes sessions and device tokens.
  Direct registration is blocked when its existing verification rollout flag is
  enabled. Current Railway values and scheduled auth cleanup remain operator-side
  evidence.
- Catalog requests use bounded inputs and ORM parameters. Public recommendations
  have process-local per-client, shared and concurrency limits. The checked
  PostgreSQL role scripts separate account runtime writes from catalog price jobs.
  D1 study reads and writes bind values and scope participant records to the
  active session. Interactive API docs default off and explicit CORS origins are
  validated.
- Active env files are ignored. A targeted reachable-history filename and token
  pattern review surfaced fixture, CI and template material. This pattern check
  does not verify every historical arbitrary secret. No active exposed
  credential was confirmed in this audit.
- Android disables application backup. The update safety workflow verifies package
  identity, APK digest, signing certificate and monotonic build/version. The study
  uses per-request authorization, in-memory browser session state and
  non-cacheable API replies.

## Verification

| Check | Result |
| --- | --- |
| Backend authentication, abuse controls, preferences, study admin and model smoke tests | 171 passed using patched Python packages and local SQLite. Existing Starlette test-client deprecation warning. |
| Changed Python source | Ruff lint and format checks passed. |
| Study dependency resolution and build | Locked installation, 10 contract tests, TypeScript checking and production Worker build passed. Vinext emitted a non-blocking chunk-splitting warning. |
| Study Worker and D1 | Seven integration scenarios passed on loopback with synthetic credentials and an ephemeral D1 database, including the authenticated body allowance. |
| GitHub repository settings | Dependabot alert enablement and main branch policy confirmed through provider readback. GitHub status checks will run on the next eligible pull request. |
| Android release policy | 93 local checks passed. |
| Live service data paths and container runtime | Railway, Neon, the hosted study, live proxy/role settings, and the signed release artifact were outside these application tests. Docker image verification awaits a running Linux daemon. |
