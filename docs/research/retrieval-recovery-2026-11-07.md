# Semantic retrieval recovery and bounded experiment

## Decision

**Keep MiniLM as the Ordinary default and retain the deployed performance fixes.
Do not promote the new token ranker.** One distinct candidate received one fixed
experimental round; no implementation correction or second candidate was used.
The new ranker is inexpensive and has real source-audited wins, but the evidence
does not establish a reliable improvement across complete cravings. Current NLI
Experimental remains available with its existing opt-in and fallback behavior.

The engineering outcome is a verified live latency improvement, a working CPU
prototype and a bounded negative promotion decision. It is not a claim that
token-level retrieval cannot work, or that its lower known-label counts prove
it is worse: much of its output is unjudged, and one apparent benchmark loss is
contradicted by both source audits.

## Live latency was the first priority

The old October 28 thirty-second timeout did not reproduce on November 7.
Today's profiling cannot identify that historical incident's cause. The actual
live container instead spent most search time on database loading and network
round trips; MiniLM took .171 s in the original warm profile. See the separate
[performance investigation](live-search-performance-2026-11-07.md).

Confirmed causes and fixes:

* Eight PostgreSQL extractions repeatedly parsed the same large textual recipe
  archive. Project the same serving fields together with a typed JSON record;
  preserve non-object/missing behavior, deferred archives and offline edits.
* Three transaction-local safety-limit calls and a redundant global category
  query caused avoidable network round trips. Batch the same limits and reuse
  the already-loaded distribution only for all-scope requests.
* The API was in SFO while its existing Neon database was in Singapore. After
  measuring the code-only deployment, relocate the **same one API replica** to
  Singapore. Existing cron services stay in SFO. No migration, billing change,
  quota increase, extra persistent replica or response cache was introduced.

Bounded, ordered public HTTP observations, in seconds:

| Request | Old main in SFO | Fixed code in SFO | Same code in Singapore |
| --- | ---: | ---: | ---: |
| Ordinary all-catalog | 7.687, one observation | 11.226 first; 6.174 warm | 2.105 first measured; 1.647 repeat |
| Ordinary breakfast | 9.453, one observation | 2.910; 2.518 | .811; .654 |
| Experimental all-catalog | not sampled before patch | 6.116 loading fallback; 9.071 applied | 1.664 loading fallback; 2.724 applied |
| Experimental breakfast | not sampled before patch | 3.885; 3.339 | 1.104; .965 |

These are spot checks, **not production p95 estimates or matched cold-start
benchmarks**. The repeated NLI request may use its existing cache. Three fresh
complex cravings in Singapore took 1.837–1.987 s Ordinary and 2.725–2.841 s
Experimental. A bounded concurrent Ordinary/Experimental pair took 3.840/2.610 s,
both successful. First model loading remained a visible Ordinary fallback.

All eight corresponding SFO/Singapore search responses are hash-identical,
including rankings, prices, discovery counts and catalog revision. The accepted
884-recipe set, 926-ingredient catalog, exclusion handling, pagination and strict
empty-pantry cook-now behavior are preserved. Auth capabilities remain available,
unauthenticated `/auth/me` returns 401 and minimum-build enforcement remains off.
No account creation, email, migration, study action or GPU job was performed.

Actual Hobby resources are 8 vCPU / approximately 8 GB per live container, with
427 MB observed after acceptance and a .359-vCPU peak in the sampled metrics
window. A $5 plan is not a guarantee of faster SQL or a hard $5 total bill.
The pre-existing soft-$5/hard-$10 spending settings were unchanged. The temporary
owner-approved SSH key was revoked and both local key files were deleted.

## Research selection and fixed scope

Previous structured extraction, field RRF, title/dish gates, clause aggregation,
generic cross-encoders, Qwen supervision/distillation and pooled sentence-window
MaxSim were reviewed in the existing PR #42 artifacts. Repeating clause-aware
verification under a different name would not constitute a new approach.

AGY's independent public-literature pass proposed trained token late interaction,
joint-context listwise reranking and stage/clause scoring. Primary investigation
selected only **Answer.AI ColBERT-small**, 33.4M parameters with Apache-2.0 weights.
Its learned 96D vector per contextual token differs from the previous MiniLM
pooled-window heuristic. Sum-of-token maxima is still additive: it does not prove
logical conjunction, negation, correct component binding or the final serving
state. Those limitations were recorded before scoring.

Jina v3/v3.5 is architecturally distinct, but the inspected v3.5 checkpoint is
approximately 597M parameters with CC-BY-NC-4.0 weights. Its larger CPU footprint
and licensing constraints did not justify selecting it for this deployment round.
Stage/clause verification was rejected as a repetition. Neither was scored.

The model revision, ONNX/tokenizer hashes, original markers and masking, full
source chunking, query expansion, head-50 pool, stable tail, source audit selection
and promotion gates were frozen in commits `d310187` and `ee3685a` before recipe
scores. A model-card planet example validated inference within .002 of published
scores. The existing vague/restriction guards and all 884 feasible IDs were kept.
There was no training, GPU, hosted inference or per-query paid service.

## What the one round actually found

The 48 requests are **consumed synthetic development requests with Qwen labels**.
They are not new held-out tests or human satisfaction estimates. Unknown cards
remain unknown; the ranges below are worst/best bounds, not confidence intervals.

| Outcome | Ordinary MiniLM | Existing NLI Experimental | Token candidate |
| --- | ---: | ---: | ---: |
| Known useful first | 31/48 | 29/48 | 32/48, plus 2 unknown |
| Useful success@5 | 36/48 | 37–38/48 | 35–46/48 |
| Complete success@5 | 24/48 | 24–27/48 | 23–41/48 |
| Useful P@5 | 20.00% | 20.00–23.75% | 21.67–46.25% |
| Complete P@5 | 10.00% | 10.00–13.75% | 9.58–34.17% |
| Unjudged top-five cards | 0/240 | 9/240 | 59/240 |

Known useful-first pairs give two wins, one loss and two unresolved pairs against
Ordinary. Known useful P@5 improves for seven requests and declines for four.
Known useful/complete request coverage each loses one request, but this is not
proof of a true relevance loss. For example, the teacher calls the correctly
retrieved steamed ground-pork recipe non-useful; both later source audits find
it useful or complete. Labels were **not rewritten** to improve the score.

On 25 existing synthetic source controls, the candidate retrieves an audited
supported card in 14 top fives versus 12 for both baselines. It still puts four
audited contradiction cards in top fives, versus four Ordinary and three NLI;
all three correctly order only two of five supported/contradicted comparisons.
Most control cards remain unaudited. Better token access therefore did not
demonstrate improved relationship or final-state reasoning.

An exploratory language split, without another model run, shows useful-first
29/32 for both Ordinary and the candidate on Latin-only requests. The candidate's
aggregate first-place gain occurs among the 16 mixed-script requests (2 to 3,
with 2 candidate unknowns). An English model's word-level coverage is not evidence
of broad multilingual or complete-craving generalization.

The offline index is 44,361,528 bytes / 230,972 token vectors and took 240.8 s to
build locally on CPU. Startup was .563 s; added reranking median/p95 .031/.047 s,
maximum .062 s over 73 queries. Peak full process RSS was 528 MB, including the
baseline and diagnostics; do not call this the isolated model size. Runtime is
plausibly feasible on the measured Railway resources, but **the candidate was
never deployed**, so its Railway inference time is unverified.

## Source audit and concrete recommendations

Ten changed first-result pairs were selected by a fixed hash, without examining
their grades. Primary judgments were committed as `db2992b` before reading a
separate blind AGY audit. Only public/licensed recipe text and synthetic cravings
were sent; neither evaluator was given the system letters or internal scores.
These remain two AI audits, not independent human adjudication.

Primary audit: candidate 1 complete / 4 useful / 5 mismatches, versus Ordinary
0 complete / 2 useful / 8 mismatches. There are three net core-usefulness wins
and one further complete upgrade; explicit essential violations fall from nine
to seven. This selected sample is encouraging but small and strongly weighted
toward synthetic counterfactual requests. It does not establish overall quality.

* **Success:** smashed cucumber with minced garlic and vinegar changes from Dill
  Cucumber Salad, which uses slices and garlic powder, to Cold Dressed Cucumber,
  which explicitly smashes the cucumber and minces the garlic.
* **Success with a label conflict:** seasoned ground pork mixed with light soy
  and steamed changes from grilled pork tenderloin to Steamed Egg with Minced
  Pork Patty. Its source directly establishes ground pork, mixing and steaming;
  tenderness is not explicitly described. The old Qwen class-2 label understates
  its usefulness. Keep that conflict visible.
* **Regression:** white-rice chicken casserole changes to Chicken Curry Casserole
  with explicitly brown rice. A matching casserole format does not satisfy the
  requested rice condition.
* **Partial win:** a lamb biriyani request moves from mussel soup to Lamb Biriyani,
  but the lamb is simmered, not crispy and pan-fried. This is useful without being
  a complete craving match.
* **Persistent failure:** a chunky bread spread still returns noodles. A warm
  stir-fry request returns oil-splashed boiled noodles. Neither is repaired by
  having related words in the source.

AGY agrees on 18/20 verdicts and all ten pair preferences; its twenty quotes are
exact. The two verdict disagreements concern chopped versus diced chicken and
whether a fixed steaming step establishes tenderness. Its categorical absence
claims for unspecified oil/cheese were corrected. Raw responses, provenance,
primary judgments and disagreements are retained. The first literature response's
unsupported CPU estimates, similarity number and culinary inferences were not
used as measurements or ranking rules.

Fresh live queries also expose the remaining production limits: pineapple pizza
still ranks Caramelized Pineapple first in both modes, while crispy chicken's
Experimental results add a chicken-fingers recipe lower in the top five without
establishing a complete first result. Responsiveness is fixed; full craving
satisfaction is not claimed solved.

## Delivery and preservation

Focused performance **PR #45** merged as
`5ff304a8d67c5fab7ced0cddf565c68e1f5c29ae`. It contains no PR #42 research or new
ranker. Main CI run `42323213534` and Android run `42323513585` passed. Railway
deployment `1c753296-b258-46cd-9ad1-50158f47cfd5` successfully serves that exact
source in Singapore; price-sync and cleanup also deployed that source successfully
while retaining SFO. Android **v0.7.12 / build 31** points to PR #45 and that source;
the actual public APK's 55,740,255 bytes hash to
`c859ed85be3c182245bbf0434e99ca37a0ff3c1661d731cf450aa9ec6317dca1`.

Review covered correctness, restricted-role/security behavior, readability,
performance evidence and scope/preservation. Real PostgreSQL tests passed in CI,
including malformed metadata and actual transaction-limit reapplication. An old
date-dependent price test was corrected to use its existing fixed fixture date;
production freshness was not changed. No study/GPU service, customer record,
research label, recipe archive or Phase 1 rule was modified.

The new research remains on `experimental` under open **PR #42**, with complete
rankings, unknown bounds, the fixed protocol and executable reproduction. It is
not merged wholesale. See [the artifact README](../../backend/research/token_late/README.md)
and `verification.json` for final checks and Word-history preservation evidence.

Final validation: **1,396 Linux backend tests / four skips**, 201 Flutter tests,
93 Android safety checks, study web CI and Ruff/format all pass on the research
head. Local Windows runs pass 1,367 / 33 environment skips. Push CI
`42325422674` and PR CI `42325427750` passed. `token_late.verify` reproduces the
saved diagnostics without new inference. The Word log is **89 pages**; all
**87 earlier pages** have identical extracted text and pixels, all **922 earlier
paragraphs** and original XML outside the append are preserved, and all sixteen
other ZIP members are unchanged. The installed DOCX SHA256 is
`7e5e9fb236810f508daa0730d0be686142cbd1ad45d30813c9363c1d5b91374c`.

## Primary sources

* [Answer.AI model and implementation links](https://huggingface.co/answerdotai/answerai-colbert-small-v1)
  and [JaColBERTv2.5](https://arxiv.org/abs/2407.20750).
* [Stanford ColBERT](https://github.com/stanford-futuredata/ColBERT/tree/cc4f3dc91c0b45d2d08c251d9d95178285c65f1c/colbert/modeling).
* [Jina v3.5 model card](https://huggingface.co/jinaai/jina-reranker-v3.5), inspected
  at `e8a93f33f0b22108f8c2364f8484ce3422552fbc`.
* [Railway regional deployment](https://docs.railway.com/deployments/regions),
  [atomic replica placement](https://docs.railway.com/cli/scale),
  [Hobby limits](https://docs.railway.com/pricing/plans) and
  [cost controls](https://docs.railway.com/pricing/cost-control).
* [PostgreSQL JSON record projection](https://www.postgresql.org/docs/current/functions-json.html).
