# Ordinary and Experimental craving search

Meals defaults to **Ordinary**, the existing MiniLM ranking. The segmented
selector immediately below the craving field lets a signed-in user try the
same craving with **Experimental**, an additional local CPU source scorer.
It is an experiment, not a claim of greater accuracy or complete satisfaction.
See [the measured results](research/source-aware-search-results.md).

## Request and response

`POST /api/v1/recommendations` adds optional
`search_mode: "ordinary" | "experimental"`, default `ordinary`. Invalid values
return 422. The existing 300-character craving bound, ingredient-array bounds,
request size, rate limits and concurrency limits remain. No account preference,
new endpoint, schema migration, credential or external inference is required.

Additive response fields distinguish the requested strategy from its result:

| Field | Values |
| --- | --- |
| `requested_search_mode` | `ordinary`, `experimental` |
| `applied_search_mode` | `ordinary`, `experimental` |
| `experimental_status` | `not_requested`, `applied`, `not_applicable`, `fallback` |
| `experimental_fallback_reason` | null, `disabled`, `loading`, `unavailable`, `busy`, `timeout` |

Experimental recognizes a complete original dish name from the reviewed HowToCook
and Hansik sources (for example, `凉拌黄瓜` or `백김치`). After Phase 1, a match
with the recorded source and content hash moves to the front. Its status is
`source_title`. Matching uses Unicode NFC and surrounding-space trimming.
Added words, ingredients, translated spellings and partial names do not qualify.
The feature uses a bundled name table and the existing Experimental enable switch.

Other vague, empty, restriction-guidance and no-candidate requests retain ordinary
browsing and `not_applicable`. Existing English restriction guards remain;
craving text does not enforce allergen or diet safety. Explicit restrictions
and exclusions do. Original semantic failure retains its original Phase 1
fallback, with Experimental also marked unavailable.

Flutter omits the new field for Ordinary to support older servers. Experimental
retries once as Ordinary only for the exact old-server 422 `extra_forbidden`
error on `body.search_mode`, then displays a clear fallback. Unrelated validation,
429, offline and service errors do not trigger that retry.

## Ranking and evidence

`services/search.py` adapts the unchanged, benchmark-frozen
`services/recommendations.py`. Ordinary calls that implementation directly.
Experimental collects its complete eligible ranking once, applies the new
ranking, then hashes and slices it. Internally collecting all results does not
change the public 100-result page bound. A 10,000-candidate internal ceiling
disables the experiment safely if the catalog grows beyond that envelope.

No recipe can cross Phase 1's inactive, category, diet, exclusion, cost or
cook-now boundary. Recipe content, prices, attribution and all feasible IDs
remain intact. Experimental changes order and craving provenance only.

The offline artifact contains 3,155 overlapping windows over all 888 frozen
source records, with ingredient names in canonical alphabetical order,
using quantities, explicitly marked optional ingredients and
ordered instructions. Each window has a pinned MiniLM embedding; its complete
text remains available even beyond the original 256-token representation.
Source footers are excluded from model input; returned recipe credits remain.

At search time, the ordinary top six, best full-source lexical candidate and
best source-window candidate form a deduplicated head of at most eight. Lexical
counts discover candidates only; they never attach a cooking verb or property
to an ingredient. Source context includes the overview, relevant adjacent
instructions and the source ending, in source order with explicit omitted-gap
markers. Long sources can still omit relationships between those passages.

The pinned, pretrained Apache-2.0
[`cross-encoder/nli-MiniLM2-L6-H768`](https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768)
classifies source/craving pairs as contradiction, entailment or neutral. A
conservative sentence template supplies the hypothesis. Neutral contributes
zero adjustment; otherwise the score is cosine + 0.20 × (entailment −
contradiction). These probabilities are uncalibrated model signals. They do
not establish food facts, logical conjunction satisfaction or medical safety.
The scored head precedes the unchanged remainder. There is no generated answer,
recipe, ingredient-action graph or customer-facing model explanation.

## Provisioning and operator controls

Docker explicitly acquires and checksum-verifies the fixed NLI model during
build, beside the existing MiniLM. The image ships both artifacts. Requests
never download models, scrape recipes, call AI providers or generate an index.
One lazy background load is attempted per process. An initial search can show
the warming fallback; pressing Find my craving retries without a five-minute
fallback cache. A failed load stays unavailable until process restart.

| Setting | Default |
| --- | --- |
| `EXPERIMENTAL_SEARCH_ENABLED` | `true` capability; user selection still defaults to Ordinary |
| `EXPERIMENTAL_SEARCH_MODEL_DIR` | `/opt/cravewise-source` in Docker; `backend/.source-aware-model` locally |
| `EXPERIMENTAL_SEARCH_BUDGET_SECONDS` | 4.5 seconds; validated greater than zero and at most 5 |

Set `EXPERIMENTAL_SEARCH_ENABLED=false` and restart/redeploy to disable only
the new capability. It needs no Android update and leaves Ordinary available.
Do not enable the old optional CUDA verifier as an incidental part of this feature.

One Experimental inference holds a nonblocking lock. A competing experiment
returns Ordinary with `busy`, rather than queueing more model work. ONNX CPU
inference uses one intra/inter-op thread, batches of two, at most 512 tokens,
and a deadline timer using ONNX cancellation. Oversize contexts fail instead
of silently truncating. The 4.5-second inference budget does not include
database access, unchanged Phase 1 work or response serialization; small
scheduling/cancellation overhead is possible. Health and account routes do not
use the Experimental lock. Memory arena growth is disabled for this model.

The evidence checksum, representation, model revision, finite vector norms,
source fingerprints and window references are validated. Compressed and
expanded index reads are bounded at 8 and 32 MiB. Changed source records make
the whole experiment fall back; no stale evidence is mixed into the result.
The 32-entry in-memory result cache includes policy, model revision, craving
hash input, all eligible IDs, source hashes and original cosine scores.
No customer query is persisted or added to logs by this feature.

Representation v2 canonicalizes the ingredient list before indexing and live
fingerprinting. SQL relationship iteration is unordered, and the historical
snapshots used mixed list orderings. The initial rollout safely returned
`unavailable` for this mismatch. The follow-up verifies every one of the 888
live public recipe records against the v2 index in a read-only transaction,
and tests reversed relationship lists without changing method order or content.

## Flutter behavior and delivery

Mode is transient Riverpod session state, reset to Ordinary on a fresh session
or logout. Switching retains the entered craving, clears old results, resets
page one and invalidates pending response generations. Cache keys include mode;
pagination additionally checks the actually applied mode and catalog revision.
Fallback results remain retryable. A late 429 still enforces the shared cooldown
without replacing the current mode's recipes. The selector remains usable while
work is pending, and adapts vertically for narrow screens and larger text.

The automatic Android release gate requires the healthy preference API and
the Ordinary/Experimental request/response schema before publishing. Main CI,
Railway source and live execution, signed APK identity, certificate and public
update metadata are verified separately; an old healthy deployment is not proof
that Experimental is live.

Offline commands and frozen observations are in
[`backend/research/source_aware`](../backend/research/source_aware/README.md).
