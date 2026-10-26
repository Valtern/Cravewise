# Human feedback audit and offline polishing protocol

21 October 2026. Protocol recorded before reading participant queries, judgments
or per-system outcomes. This extends the active study protocol, rather than
changing either study arm. Work stays on `experimental`; production retrieval,
the active website, frozen catalog, GPU worker and account-security rollout are
outside the implementation scope.

## Snapshot and privacy

Use only the documented researcher export. Freeze the initial manifest's search
IDs; export one search per request, preserve original response bytes as JSONL in
protected local storage, and retain acquisition times and SHA256 hashes. Keep an
identical separate analysis copy. Fetch a closing manifest to detect withdrawals
and new searches. This is a bounded acquisition window, not an atomic database
snapshot. Do not mutate hosted records. Exclude withdrawn or expired records from
analysis and apply later withdrawal markers before reuse. Retain exports no more
than 90 days from participant consent unless renewed. No raw feedback, identities,
keys, participant quotations or private notes enter Git or external AI services.
Research consent permits analysis; training consent is recorded separately and
does not authorize fitting a scorer in this milestone.

## Query classification before arm unblinding

Create a local worksheet containing only anonymous row labels and original
queries, without ranks, model labels, selections or notes. Apply these rules:

- **Food:** an identifiable edible item, meal or culinary preference is requested.
  Include vague, difficult, unavailable, misspelled and unsuccessful food requests;
  include negation, comparative conditions and non-English food queries.
- **Mixed/ambiguous:** food language and a usability report coexist, or the text
  does not clearly distinguish requesting food from reporting interface behavior.
- **Non-food/usability:** clearly unrelated input, a localization complaint or
  interface report with no culinary request.

Preserve every row and the reason. Primary food analysis includes only Food;
report all attempts and a Food+Mixed sensitivity separately. Do not use outcomes
or presumed recipe availability to classify queries. Freeze worksheet/hash before
joining outcomes. Later source/notes audits cannot silently relabel the primary
set. Report any amendment and its sensitivity. Empty, guarded and failed requests
remain in the attempt inventory even when no model-quality comparison is possible.

## Data checks and metrics

Inventory anonymous participants (invitation keys, not proven distinct people),
consent/training status, searches, states, complete pairs, submitted arms,
delivered recipe exposures, detail events, explicit grades and notes at each
level. Delivery is not proof of reading. `unjudged` is missing relevance. Check
unique identities, ranks, selected-grade consistency, delivered prefixes, equal
feasible membership, model/policy/source/catalog identities and guarded/failed
GPU provenance. Quarantine malformed comparisons with explicit reasons.

For equivalent completed semantic/weak-match pairs report per-system selected
complete-or-partial match within five; selected complete match within five and
at any reviewed rank; selected success at any reviewed rank; ranks and delivered
depths; explicit positive/negative/missing top-five grades. A selected rank is the
system's displayed rank, not an independent human ordering. Never estimate P@5
by assigning zero to missing grades. Report both-success, MiniLM-only, GPU-only
and both-fail paired counts, plus list-position, repeated exact query and
first-exact-query sensitivities. Paired denominators must match; show incomplete,
guarded and inference-failed searches separately.

If one participant dominates, use within-participant descriptive counts, without
population confidence intervals or claims of general accuracy. Do not treat each
repeated query as an independent person. None-reviewed is not a catalog-wide
negative. Inspect source evidence and traces to distinguish identity/form,
ingredient/component attachment, cooking method, negation/comparison, candidate
coverage, missing evidence, catalog coverage and presentation failures.

## Improvement and evaluation boundary

Human records diagnose failure categories; neither frozen study arm is retuned
or rescored as an allegedly independent human test. Implement at most a few
small offline alternatives against public, development-only recipe evidence and
fixtures. Declare selection rules, query/label bytes and hashes before new
scoring. Existing consumed confirmation and known-item final sets remain
consumed: reuse is a disclosed regression diagnostic only. Any proposed ranker
preserves the full authoritative Phase 1 feasible set, deterministic ties and a
separate version identity. Compare baseline, change and useful ablations under
identical constraints; measure coverage, order stability and CPU time. No paid
compute, model downloads or live-worker inference. Reject weak or regressing
heuristics. Source/display fixes must preserve canonical identities and the
original study evidence. A promising offline version requires a new frozen,
blinded human protocol before promotion; production MiniLM remains the default.

## Completion

Publish only privacy-reviewed aggregate findings and public-source development
artifacts. Test analysis invariants with synthetic records, run affected backend
and Phase 1 tests plus lint, and inspect CI before an unmerged PR. Pushing must
not activate experimental serving or change deployment configuration. Append
one verified milestone to the existing Word history, preserving every old page.
