# Recipe quality and API resilience

This milestone replaces indiscriminate meal visibility with source-bound quality
reviews and bounds the existing public API for a small beta. Semantic retrieval
remains future work and production data remains untouched. Android publication
follows the existing main workflow after user-authorized integration. The starting
branch was `experimental` at `927178c`; PR #28 was
merged and the public release was 0.5.5+16.

## Catalog decision

The development baseline contained 307 canonical ingredients, 400 recipes (300
active real imports and 100 inactive synthetic fixtures), 2,531 ingredient lines,
1,490 price rows, 1,199 daily references and 71,120 immutable observations. Of the
300 active imports, 274 came from Wikibooks and 26 from USDA. All 300 could previously
be offered as meals; the source review found 88 main dishes or breakfasts.

| Reviewed category | Existing plus seven new recipes |
| --- | ---: |
| Main | 67 |
| Breakfast | 28 |
| Side | 60 |
| Snack | 13 |
| Dessert | 53 |
| Beverage | 13 |
| Cooking component | 69 |
| Incomplete or incompatible | 4 |

The default `recipe_scope=meals` offers the 95 main/breakfast records. Explicit
category filters preserve useful sweets, drinks, sides and preparations. `all`
offers 303 records. All 307 records are retained; no recipe is physically deleted
or deactivated. The four withheld records are Pineapple Fried Rice (cooked versus
uncooked rice), Indian Beans (canned/plain form mismatches and missing sauteing
fat), Oat Bran Cereal (bran versus oats) and Zuppa alla Modenese (stock absent from
the ingredient list). Corrections require separate source/form re-curation.

The review manifest binds source, external ID, name and SHA-256 to a category and
reason under `recipe-quality-v1`. Changed imports invalidate their review and
cannot enter default Meals. Imported unreviewed records fail closed for Meals;
legacy unimported development fixtures keep their prior behavior. Existing methods,
quantities, dietary tags, source hashes and pricing remain intact. Difficulty and
equipment flags are advisory heuristics, not customer guarantees. Identical
ingredient sets identify possible variants, not automatically removable duplicates.

## Source pivot and offline review

Wikibooks remains useful historical evidence but is no longer the preferred new
acquisition source: many entries are components, unusually elaborate preparations
or inconsistent ingredient forms. Professionally developed and tested publications
with compatible permissions now take priority.

The selected source is NHLBI's [Deliciously Healthy Dinners publication]
(https://www.nhlbi.nih.gov/sites/default/files/publications/10-2921.pdf), NIH
10-2921. Its acknowledgments credit David Kamen, Colleen Pierre and Northern Illinois
University Nutrition and Dietetics testing. The [NHLBI reuse policy]
(https://www.nhlbi.nih.gov/about/contact/trademark-branding-and-logo) permits public
domain content subject to stated exceptions. Selected recipes have neutral credit,
full publication/page links and the original page extracts. No images, logos,
nutrition claims or endorsements were copied. The publication is not altered;
cooking methods retain source wording with PDF whitespace normalized. A fixture
test compares each method to its preserved page text, excluding page furniture.

Seven everyday main dishes were admitted: Chicken and Celery Stir-Fry, Chicken
Ratatouille, Baked Salmon Dijon, Mushroom Penne, Pasta Caprese, Broccoli with Asian
Tofu and Edamame Stew. Their 77 ingredient lines reuse existing canonical identities;
no new ingredients or prices are needed. Exact compatible amounts are retained.
US customary conversions exceeding database precision remain source-only, rather
than silently rounded. Existing reviewed household estimates can separately support
costing. Product-specific broth, mustard and spray uncertainty remains explicit;
AI does not establish dietary compatibility. The tofu recipe uses its method's
peanut oil and carries the corresponding exclusion tag.

USDA remains an accepted government source. Food Hero's tested recipe development
criteria are attractive, but explicit permission to redistribute full instructions
was not established in this stage; retain discovery links until resolved. Commercial
publishers such as Good Food were deferred without a supported redistribution/feed
agreement. Structured JSON-LD alone is not permission to republish text or images.

Existing conversational Codex assisted the offline engineering review of pinned
ingredients and methods. No training, downloaded model, paid API or automatic AI
service was introduced. In a problem-focused comparison of 48 actual records, the
simple title-cue baseline agreed with 21 final categories, falsely offered 23
non-meals and missed one meal. This is internal adjudication, not independent human
gold or held-out AI accuracy. Source review adds useful context; it does not justify
an autonomous reviewer. Deterministic pinned metadata is sufficient at runtime.

## Runtime and UI

The request accepts `recipe_scope`: `meals` (default), `all`, `main`, `breakfast`,
`side`, `snack`, `dessert`, `beverage` or `component`. SQL filters reviewed scope
before loading ingredients, prices and tags. Responses expose `recipe_kind`.
Flutter's Meals category selector and query fingerprint preserve lazy pagination
while preventing stale results after scope changes. The browse choice is transient;
saved pantry/budget/restriction preferences retain their existing schema.

Hard exclusions, dietary tags, pantry presence, zero budget and explicit null No
limit remain deterministic. Exact Decimal portion values still ceiling each missing
line to whole TWD before summing. Numeric budgets still reject incomplete totals;
No limit retains nullable costs and source quantity evidence. No customer request
fetches external sources or runs the offline reviewer.

Your Needs uses the same 84-pixel rectangular chip, five-pixel corner radius and
selected behavior for numeric presets and No limit. Endpoint labels align to the
slider's 24-pixel track inset and move six pixels closer. Geometry tests cover
320/430-pixel widths and 180% text scale without reducing the slider hit target.

## Security review and decisions

| Severity and finding | Implemented bound or retained protection |
| --- | --- |
| High: rotating clients bypassed per-IP expensive-operation limits | Global 600 API/min, 120 recommendation/min and 30 login/register/min; eight active requests overall, two recommendations and two login/register operations; immediate 503 with Retry-After, no application queue |
| High: body drip and unbounded API database waits | Existing actual 64 KiB body cap plus one ten-second complete-body deadline; API-only four-connection pool, zero overflow, two-second pool wait, five-second connect, eight-second statement and two-second lock timeouts |
| Medium: rotating-IP password guessing and accumulating sessions | Normalized email SHA-256 quota of ten login attempts/15 minutes; IPv6 /64 quotas; bounded 10,000-key counters; maximum five sessions/account and account-scoped expiry cleanup |
| Medium: proxy and replica assumptions | Explicit one Uvicorn worker, no proxy-header parsing, five-second keepalive; Railway ingress X-Real-IP only with the Railway environment marker; X-Forwarded-For ignored |
| Medium: old build-tool dependency advisories | Local pip 26.2.1/setuptools 84.0.0; matching Docker build-tool pins and minimum build-system setuptools; 44 installed backend packages had zero OSV findings at review time |
| Low: unnecessary API documentation and response/log surfaces | Interactive docs disabled by default; public OpenAPI retained for Android safety verification; auth/recommendation no-store, nosniff, explicit CORS; aggregate rejection logs exclude IPs, emails, tokens and bodies |

Public health, catalogs, OpenAPI and stateless recommendations are intentional.
Profile and saved preferences require the bearer customer's identity. Existing
tests verify isolation, Argon2id, dummy verification for unknown accounts,
15-minute access/30-day absolute refresh lifetime, row-locked rotation, replay
rejection, logout and sanitized errors. Tokens are random opaque values stored as
hashes; Flutter retains refresh material in secure storage. No credentials are
added to source or responses. Registration still exposes duplicate email through
409, an acknowledged privacy tradeoff, and email verification/recovery are absent.

The real development service tracks `experimental`, uses Wait for CI, one replica
and a current 2 vCPU/1 GB allocation limit. Inspection found that the old workflow
ran only on main pushes and PR events: an experimental push before PR creation
could deploy without a matching CI run. CI now also runs on experimental pushes;
Android publication remains restricted to approved main integration. A bounded development probe varied
forged X-Real-IP/X-Forwarded-For on 22 invalid-budget requests: 20 received validation
422 and the next two 429. Invalid payloads never reached recommendation SQL.
Ingress preserved a shared client quota in this test. This does not prove behavior
for every network route. Rate counters are process-local and reset on deployment.

## Measured resilience and verification

The reproducible isolated ASGI/SQLite benchmark uses all 307 fixtures with development
fallback prices and existing quantity estimates; it is not live price truth or a
Railway latency forecast. Default Meals loads 95 candidates in four SQL queries;
its five-trial median was 264 ms, maximum 333 ms. A first page of 95 results was
1,384,341 decoded bytes and 153,688 gzip bytes (88.9% reduction). All-mode composition
and page size differ, so timing comparisons are not causal before/after evidence.
Gzip retains the decoded response and keeps CPU work within the concurrency bound.

A burst of 24 requests admitted two recommendations and rejected 22 with 503 and
Retry-After: 1; health and the next legitimate request remained successful. Tests
also cover rate quotas across clients, slow chunked bodies, slots released after
failure, account quota hashing and API-only transaction-local database timeouts.
Rejection logs are limited to one message per class/status/minute to avoid log spam.

Local milestone verification: 560 backend tests, Ruff checks/format, Flutter analyze,
163 Flutter tests and 91 Android release safety checks pass. Inverting incomplete
visibility caused the catalog test to fail, then restoring it passed. CI uses pinned
fixtures, no external source acquisition. Exact method fidelity, deterministic
recommendations, zero/null budgets, restrictions, promotion replay and unchanged
prices are covered. One dependency deprecation warning remains in the test client.

## Reproduction and controlled development activation

From `backend/`, with the existing development environment configured:

```powershell
python -m app.data.audit_recipe_quality --report ../docs/recipe-quality-audit.json
python -m app.data.benchmark_api --report ../docs/api-resilience-benchmark.json
python -m app.data.promote_discovery_catalog --bundle professional --expected-host ep-jolly-forest-b3r3tnoz.c-4.ap-southeast-1.aws.neon.tech
python -m app.data.recipe_quality --expected-host ep-jolly-forest-b3r3tnoz.c-4.ap-southeast-1.aws.neon.tech
```

The promotion commands are dry-run by default. After committing/pushing the tested
fixtures, an explicit `--write` appends the professional bundle and installs the
quality namespace. Apply reviewed household estimates only to the seven new imports
in the same guarded transaction. Do not run a catalog-wide quantity rewrite:
existing quantity evidence is outside this stage's scope. Verify historical row
checksums excluding only the new quality namespace, then replay for zero additions.
There is no migration, automatic startup import or production write. The development
activation audit records measured counts and replay results from October 8, 2026.
Activation appended seven recipes, attached 300 existing reviews and added 61
quantity estimates only to the new imports. Replay changed zero records. Historical
row checksums remain unchanged outside the quality namespace. Empty-pantry default
Meals feasibility is 95 with No limit, zero at budget 0, six at 100 TWD, fourteen
at 300 TWD and twenty-one at 1,000 TWD. All seven new recipes still require some
pantry coverage for numeric budgets because of unknown household amounts; Pasta
Caprese also has one unpriced dimension. These blockers are retained rather than
inventing quantities or silently weakening budget constraints.

## Readiness and remaining work

The catalog now supports practical meal recommendations with a reviewable 95-meal
core and explicit categories. Evaluate Phase 1 formally next, then semantic craving
retrieval. Quantity uncertainty and limited Taiwan-centric recipe variety remain.

The API is suitable for a monitored small beta with one worker/replica. Before an
unrestricted launch, address automated registration/account retention and identity
verification, and validate longer real-device/deployment load and monitoring.
Scaling requires shared or edge quotas; adding replicas silently multiplies these
limits. Global quotas can let one attacker deny service to legitimate users, a
deliberate cost-protection tradeoff. No new paid provider, CAPTCHA, Redis or billing
change was introduced.

## Interrupted CI and price-sync recovery on October 12

PR #29's first backend CI failed during collection because the fixture import used
`tests.test_real_catalog`. The local `python -m pytest` launcher supplied a namespace
path that the CI `pytest` launcher did not. Import the collected `test_real_catalog`
module directly and verify with CI's exact launcher. CI now runs for experimental
pushes as well as PR/main events, closing the gap before a PR has been opened.

The October 8 Railway price execution built successfully but returned a nonzero
status after MOA trade timed out; Taichung and rice completed and incomplete trade
references were not activated. October 10 and 11 executions subsequently completed
with all three sources and empty failure maps. The limited recovery change gives
price-source retries 30 seconds after the first 15-second attempt. Other fetches
retain their original timeout. Two attempts, host throttling, request/body bounds,
HTTPS guards and incomplete-source refusal remain. Persistently unavailable upstream
data still produces a visible failure; success is not manufactured by hiding it.
Four offline regression cases cover recovery, persistent timeouts and invalid bounds.
Inverting the retry condition fails both recovery cases. The restored implementation
passes all 560 backend tests. A bounded read-only laptop audit on October 12 received
connection resets from all three official endpoints, including with network access;
it produced no references or database writes. Verify the final live fetch in Railway.

The user authorized main integration on October 12 after passing checks. Merge only
after PR CI and development verification, then inspect main CI, automatic Android
release and Railway API/price-worker deployment. No manual version bump is needed.

Future AI endpoints need authenticated quotas, bounded input/token/output and
inference/concurrency/spend budgets, server-only provider credentials, safe failure
behavior and untrusted-source/prompt handling. Apply deterministic hard constraints
before and after any semantic/generative step. AI output must never authorize
ingredient identities, dietary safety or budget exceptions.

No significant functionality was removed in this development stage.
