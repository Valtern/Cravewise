# CraveWise application security review

1 December 2026. The review covers the Flutter app, its FastAPI and PostgreSQL backend, the Railway container, and GitHub's Android delivery workflow.

## Findings and fixes

| Severity | Finding | Change and verification |
| --- | --- | --- |
| High | GitHub allowed direct changes to `main`, the source of signed Android releases. Dependabot alerts were disabled. | The repository now requires a PR and four GitHub Actions checks on the current base, including for administrators. Force pushes are disabled. GitHub readback confirmed the rules and alert enablement. The solo-owner workflow requires no additional reviewer. |
| Medium | OSV matched the installed `dnspython` 2.8.0, `filelock` 4.1.1 and `setuptools` 84.0.0. The email-validation path does not request DNS deliverability checks. Other advisories affect file handling or installation. | Raised the dependency floors to 2.9.2, 4.2.1 and 84.1.0. OSV returned no records for those three versions. Local backend checks ran with the patched packages. [dnspython](https://github.com/advisories/GHSA-vvf4-9x63-8xvv), [filelock](https://github.com/advisories/GHSA-69hj-f68j-2879), [setuptools](https://github.com/advisories/GHSA-xmj3-9gf7-h52w) |
| Medium | App CI and Android publication selected actions by movable version tags. The publication job handles the signing material. | Pinned app build and release actions to the full commit IDs resolved from their existing tags. The signing environment restricts deployment to `main`. All 93 release safety checks passed locally. [GitHub secure-use reference](https://docs.github.com/en/actions/reference/security/secure-use) |
| Low | The API container ran as root. | The Dockerfile installs dependencies and verifies model artifacts at build time, then runs the service under a dedicated unprivileged account. The local Linux Docker daemon was unavailable. |
| Low | The login admission parser could return a server error when the JSON decoder reached its recursion limit. | The admission middleware returns a generic 422. A local regression test injected the decoder error and verified the response. |

## Controls and scope

- The API resolves bearer sessions against PostgreSQL and binds preferences to the authenticated customer. Password hashes use Argon2id. Verification and recovery use one-time HMAC codes, and password recovery revokes existing sessions and device tokens. The tests exercised synthetic accounts.
- The API limits login and recommendation requests, input size and concurrency. The database role scripts give account operations and scheduled price updates separate privileges. Catalog ingestion and price writes use independent operator workflows. CORS uses explicit origins.
- The Android application disables backup. Fingerprint unlock uses the Android Keystore. The updater checks the downloaded APK digest, package identity, certificate and version. The release workflow checks the merged PR and successful main CI before signing.
- A targeted review of tracked files and reachable history found no confirmed active credential exposure. Hosted customer records and private credentials were excluded. This pattern check cannot rule out every historical secret.
- The Dart advisory service returned no matches for the 58 hosted packages in `pubspec.lock`. Flutter SDK components, Android native transitive dependencies and the base OS image were outside that lookup. The optional local model toolchain retains Transformers advisories. The normal Railway image omits the reranking extra. The optional loaders take operator-provisioned local files, check pinned hashes, require safetensors and disable remote code.

## Privacy and verification limits

The sign-up flow collects a name and email. The source review found no collection notice in that flow and no account deletion endpoint. Retention, the operator's contact details, jurisdiction and distribution policy need owner confirmation before publishing a notice. This is a technical review. [Taiwan Personal Data Protection Act](https://law.pdpc.gov.tw/EngLawContent.aspx?id=5&lan=E)

The audit ran 171 local backend and related checks with the patched Python packages. Ruff lint and formatting passed on the changed Python source. Runtime grants were reviewed from source. The review did not connect to PostgreSQL as an administrator or inspect customer records. PR CI, Railway deployment, and the published Android artifact are verified separately in the milestone delivery record.

## 3 December 2026 — Phase 3A recipe Q&A prototype

The debug app uses public catalog evidence and runs generation on the handset. Its only network destination is the paired HTTPS catalog on USB loopback. The first development build trusted plain loopback HTTP. The delivered build pins a locally generated catalog certificate, rejects redirects, disables cleartext and checks the returned request and catalog identity. A paired connection returned zero recipes for Cook Now with an empty pantry. An unpaired TLS client rejected the certificate. Inspection of the signed APK found the public certificate, the recipe bundle and the runtime license among its assets. Its private key stays in the host build directory.

The model receives bounded JSON as ordinary text tokens. Only the application inserts chat control tokens. The interface renders plain text and the model has no tool or action interface. The decoder grammar permits source references, cooking prose and abstention. Money, pantry and diet references resolve to fields supplied by the recommendation evaluator. The handset's source-text and user-question instruction checks both blocked the fixed test inputs. In the texture trial the model still inferred crispness from baking. The display rejected that inference and exposed the cited source steps. The fixed cases and lexical citation checks cannot establish general resistance to misleading or adversarial content.

The debug APK runs under its own Android package with backup disabled. Its research instrumentation accepts named public cases. The production application and customer database are outside this review. The local build directory contains a private TLS key and a debug signing key and is excluded from Git. See the [prototype, reproduction steps and device evidence](backend/research/phase3a/README.md).

## 3 December 2026 — Phase 3B conversational Recipe Lab

The isolated APK imports the pinned GGUF by hashing the bytes it copies, setting the completed file read-only and publishing it by atomic rename inside private, backup-excluded storage. A partial import cannot become the active model. Future process starts can trust that private entry under Android’s application sandbox. An attacker controlling the device, the debug identity or the application UID is outside that boundary.

The conversation is bound to the recipe and applied catalog request. The model sees bounded, ordinary-token data and prior displayed turns. The application inserts the role tokens, rejects fixed instruction-like inputs, and expands money, diet and pantry fields from the retrieved records. The public handset replays exercised both input guards, changed pantry, unpriced items and the vegan filter. The source IDs and quantities still require verification. In testing, a real generation assigned a butter instruction to the oven-preheating step. Unique verbatim sentence matching corrected that citation on the handset. Other uncertain claims can produce a source excerpt. These checks cannot establish general natural-language entailment.

Recipe selection and applied search evidence can persist in private app preferences for disconnected use. The typed transcript remains in memory. The optional ADB collector accepts named public fixtures. The delivered APK contains the public catalog certificate, mascot, recipe bundle and license. Its private signing and pairing keys, model weights, power-test activity and Vulkan probe are absent. Physical testing verified cancellation, a fresh conversation after changing recipes and exact installed APK identity. [Phase 3B handset findings](backend/research/phase3a/CONVERSATION.md)

## Phase 3C Recipe Lab review

The developer USB transfer uses a unique app-private partial file. The installer checks the received length before publishing it. The app claims the closed file, checks its owner, file type, link count and pinned SHA-256, then atomically promotes it. The installed model is read-only and excluded from backup. The sandbox and Android debugging trust boundary apply. Signing and model distribution for an end-user build remain Phase 3D work.

Recipe titles, evidence, search text and questions are treated as untrusted input. The app normalizes Unicode before checking for role changes or instruction overrides. The renderer requires step attribution and compares quantities, conditions and cooking actions with the selected source. Cost, pantry and dietary answers come directly from the applied catalog facts. A personal-allergy question and an unsafe-leftovers follow-up both produced an explicit limitation on the Galaxy. These targeted checks support the prototype boundary. A vocabulary-based verifier cannot establish general semantic entailment. [Phase 3C handset evidence](backend/research/phase3a/OPTIMIZATION.md)

## Phase 3D integration, 4 December 2026

The Flutter bridge binds recipe evidence to its signed-in account and originating request. Targeted tests cover account replacement, logout, stale requests and late native responses. The download accepts the pinned model size and SHA-256, promotes a private file atomically and discards failed transfers. Both compiled APKs contain the reviewed CPU libraries and omit lab credentials and model weights. A physical offline allergy question returned the catalog limitation. A source link exposed the actual modeled price behind the displayed estimate.

At review time, 82 open Dependabot alerts concerned the study application or research price-model requirements. Five research Python alerts and 70 study development alerts are outside the mobile runtime. The remaining seven were medium-severity Next.js runtime advisories in the web study. They remain open for the owners of those components. [Dependabot alerts](https://github.com/Valtern/Cravewise/security/dependabot)

## Phase 3D.1 conversational advice, 4 December 2026

The native application selects the answer mode and supplies role delimiters. Recipe text, questions, excerpts and completed turns are tokenized as data. The open answer validator screens model text for unsupported quantities, source impersonation, protected constraint claims and food-safety assertions. Flutter uses source IDs from the application and only makes a publication URL actionable when it matches a bundled editorial reference. General advice cannot change a pantry selection, dietary filter or applied price. On the Galaxy, asking about the budget after a swap showed the original estimate and marked the change as unverified. A personal-allergy question returned the limitation offline. Vocabulary-based checks have limited coverage of paraphrases. [Handset observations](docs/on-device-assistant.md#phase-3d1-conversational-refinement-4-december-2026)

## Phase 3D.2 local model import, 4 December 2026

The debuggable app accepts a file chosen through Android's local document picker. The installer checks a regular file's length, copies and hashes its contents, and publishes a private read-only file by atomic rename only after the compiled SHA-256 pin matches. The release build exposes the publisher download. The Galaxy rejected an invalid review file, imported the valid file, generated offline-capable local answers and removed the private model through settings. Budget evidence and the food-storage preflight stayed in the application. No account data or personal recipes entered model training. [Model and handset record](docs/on-device-assistant.md#phase-3d2-culinary-model-specialization-4-december-2026)

## Phase 3E release review, 4 December 2026

The review app removed local file import and retained the pinned HTTPS publisher download, SHA-256 verification and private read-only model. Recipe data and conversation text enter the local runtime as data, outside the trusted instruction role. The normalizer, source verifier and independent handling of catalog amounts remain active. A general reply carries no authority to certify substitutions. English and Mandarin food-handling questions can open the bundled FDA source. The account and recipe session boundaries still use the original Flutter and Android lifecycle.

The default branch had 82 open Dependabot alerts at review time. Of those, 77 concerned the study website lockfile and five concerned a Python package absent from the experimental pricing requirements. On the experimental branch, compatible direct and transitive upgrades reduced the 77 matching website advisories to five (four moderate, one low). The remaining affected dependencies are minimatch, satori and esbuild. Their proposed fixes cross major versions or pre-1.0 minor versions of packages used by tooling. The npm production dependency audit reported zero vulnerabilities. These counts describe the dependency paths in the alert feed. The private pull request does not close alerts on the default branch.

## Version 1.0 release review

The Android build takes Tony's original image, the five shared Java sources and the pinned ARM64 runtime from the reviewed implementation. The runtime check verified its 11 ELF files and generator source. The model download checks the publisher artifact's length and SHA-256 before installing it in private storage. Questions and answers stay on the device. Neither the Flutter asset list nor the Railway Dockerfile includes the archived Recipe Lab, study website or Ask Tony model weights.

The four required checks on the protected main branch include Android release safety tests. All 93 release safety checks passed locally. The public updater reported version 0.7.19, build 38, and the existing planner selected version 1.0.0, build 39. The branch diff contains no change to backend account storage or migrations. The existing sign-up notice and account-deletion limitations are recorded under Privacy and verification limits above.
