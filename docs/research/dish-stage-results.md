# Dish identity and stage-aware retrieval: stop decision

**Do not replace Experimental with these prototypes. Retain Ordinary as the
recommended search and freeze retrieval architecture for this release.** Cheap
scoring is feasible locally; convincing complete-craving improvement was not
demonstrated. This closes a bounded experiment, not a request for more training
or a large annotation campaign. The working app and its two modes are unchanged.

## Starting point and reproducible scope

Serving main is `2129241daad6f7a33db25643277cd94a355d9cb0`, PRs #43/#44,
Android v0.7.11 build 30. PR #42's bottleneck and ground-truth work remains
unmerged and preserved. Development uses existing `experimental`; main was
merged *into* it to access the current app without shipping its old research.

[Protocol](../../backend/research/dish_stage/protocol.md), 73 exact-span plans,
25 source-conditioned tests and scoring implementation were committed at
`f0c0f4d` **before new scores**. There was no weight/head/prompt sweep or subsequent
test revision. All 48 previous Ordinary rankings reproduced exactly. Every one
of the five variants retains the same 884 eligible recipes in every request.
No production code, index, model, Phase 1 or study record was modified.

Evidence is deliberately limited: 48 **consumed synthetic Qwen-graded** requests;
25 new **source-conditioned synthetic** controls; and a 16-card implementer
source audit. None is an independent human benchmark or a craving-satisfaction
estimate. Unknown grades remain unknown. No 70% outcome is claimed.

## What the papers actually justify

* [Stage-aware decomposition, Findings EMNLP 2026](https://aclanthology.org/2026.findings-emnlp.1644/)
  separates retrieval and reranking on MultiConIR's five non-food domains. It
  compares single-condition, grouped and adaptive decompositions with dense
  retrievers and pointwise rerankers. Per-query lists use RRF/score fusion; this
  is not logical conjunction. Retrieval decomposition can hurt while reranking
  benefits. It does not validate recipe-condition checking with cosine scores.
* [Multi-Field Adaptive Retrieval, ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/fc657b7fd7b9aaa462f2ef9f0362b273-Abstract-Conference.html)
  learns query-conditioned field/scorer weights with dense and lexical field
  scores, normalization and contrastive training. Our fixed field RRF is a
  cheap inspiration, **not a reproduction** of that learned architecture.
* [Complex set-compositional IR, SIGIR 2026](https://arxiv.org/html/2605.03824v1)
  contrasts QUEST and arbitrary-predicate LIMIT+, including gold-present
  controlled reranking. Dense gains do not transfer uniformly; lexical/token
  approaches remain strong and negation/depth matter. That motivates separating
  candidate access from ranking, without implying recipes are solved lexically.
* [RISeC, AACL 2020](https://aclanthology.org/2020.aacl-main.82/)
  annotates actions, affected entities, intermediate food products and implicit
  arguments. A nearby ingredient/action word does not establish the patient.
  Explicit state tracking was outside its scope; RISeC is not a ready-made
  final-serving-state verifier.
* [RRF documentation](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion)
  combines ordinal lists by summing reciprocal shifted ranks. We use k=60 and
  omit zero-evidence lexical entries locally. Fusion cannot establish AND,
  negation or a component's role. No Elasticsearch service was introduced.

The project's previous full-source BM25/RRF, structured relationships and generic
cross-encoders already disappointed. More importantly, the existing frozen
`craving_plan.py` already extracts identity/head/clauses, retrieves whole-query
candidates and uses a geometric mean of condition probabilities. This experiment
does **not** claim that architecture as new. The precise new tests are isolated
field normalization and a cheap, noncompensating ordinal aggregation of existing
MiniLM title/window signals. Neither manufactures new culinary facts.

## Fixed approaches and result

A is unchanged Ordinary. B is current source-aware head8 NLI, including its
historical fallbacks. C fuses whole-query dense, title BM25 and ingredient-name
BM25 equally. I reranks a fixed dense50/title8 pool by identity-title similarity.
D uses that same pool and minimizes worst condition rank, then summed ranks,
then original rank. Its signals are title identity and source-window MaxSim for
each `identity; essential clause`. No decomposed initial retrieval is used.

I/D use **assisted query-only plans**, not a deployable parser. Ambiguous requests,
no positive identity and serving guards preserve A exactly. Query plans are not
gold intent; an unreviewed benchmark lookup cannot become a runtime feature.

| Consumed 48 requests | A Ordinary | B current | C fields | I identity | D conditions |
|---|---:|---:|---:|---:|---:|
| Known useful first | 31 | 29 | 29 | 17 | 18 |
| Unknown first | 0 | 0 | 6 | 2 | 3 |
| Useful first bounds | 31–31 | 29–29 | 29–35 | 17–19 | 18–21 |
| Useful request success@5 bounds | 36–36 | 37–38 | 35–46 | 24–41 | 29–40 |
| Complete request success@5 bounds | 24–24 | 24–27 | 21–40 | 15–36 | 17–33 |
| Useful P@5 bounds | 20.00% | 20.00–23.75% | 17.08–42.50% | 11.67–37.92% | 13.75–35.00% |
| Complete P@5 bounds | 10.00% | 10.00–13.75% | 8.75–34.17% | 6.25–32.50% | 7.08–28.33% |
| Unjudged top-five cards / 240 | 0 | 9 | 61 | 63 | 51 |

These are lower/upper bounds, not corrected human quality estimates. C's bounds
overlap A substantially: it is **unproven**, not conclusively inferior on every
metric. Even optimistically assigning all unknown first cards useful, I/D cannot
recover A's useful-first count under these existing grades. Label errors still
limit conclusions about real people.

| Paired known outcomes vs A: wins / losses / ties | B | C | I | D |
|---|---:|---:|---:|---:|
| Useful request hit@5 | 1 / 0 / 47 | 1 / 2 / 45 | 0 / 12 / 36 | 0 / 7 / 41 |
| Complete request hit@5 | 0 / 0 / 48 | 0 / 3 / 45 | 0 / 9 / 39 | 0 / 7 / 41 |
| Useful P@5 lower bound | 1 / 1 / 46 | 2 / 8 / 38 | 2 / 16 / 30 | 2 / 12 / 34 |
| Useful first, known on both sides | 1 / 3 / 44 | 1 / 2 / 39 | 0 / 13 / 33 | 0 / 11 / 34 |

C/I/D respectively have 6/2/3 first-result comparisons with unknowns, excluded
from the last row. Four consumed plans have no identity: I/D preserve all four
exact orders. C changes all four, with one known useful-hit win and one loss.
No combination was tested because neither C nor D passed the frozen screen.

All 38 requests with any observed useful recipe already have one in dense50;
all 24 with any observed complete recipe also do. Title rescue changes neither
count. This localizes the observed losses to reranking. The judged pool remains
incomplete; **24 requests is not 24 recipes, nor proof of catalog insufficiency**.
The baseline's 24 complete hits make a no-loss gate conservative but attainable.

## Controls and source inspection

The 25 controls cover explicit and absent identity, incidental title words,
component/main, cauliflower/grain substitution, broth retention, pasta/shrimp,
coating/dip, action patient, intermediate/final temperature, conjunction,
negation, comparison and mixed English/Chinese. Two `without` queries trigger
existing restriction guidance: all variants preserve Phase 1 order. Their
ordering must not be presented as semantic-inference success.

Only the two specified source recipes per control were audited. Most returned
cards are therefore unknown. In all-25 pipeline outcomes:

| Source-scoped diagnostic | A | B | C | I | D |
|---|---:|---:|---:|---:|---:|
| Identity contrast preference | 12/14 | 10/14 | 10/14 | 13/14 | 12/14 |
| Supported above contradicted | 2/5 | 2/5 | 1/5 | 3/5 | 2/5 |
| Supported above unknown | 13/13 | 12/13 | 13/13 | 13/13 | 13/13 |
| Audited supported recipe in top5 | 12/18 | 12/18 | 14/18 | 11/18 | 12/18 |
| Audited contradicted cards in top5 | 4 | 3 | 4 | 1 | 1 |
| Unknown cards in top5 / 125 | 109 | 110 | 107 | 113 | 112 |
| Broad controls retain exact A order | 5/5 | 1/5 | 1/5 | 5/5 | 5/5 |

Ambiguous identities are excluded from identity contrasts. The guard cases
remain visible in these pipeline totals. Returning fewer audited contradictions
while returning mostly unknowns is not proof of better satisfaction. Fourteen
identity comparisons are not fourteen independent human requests.

Concrete actual rankings, beyond a pairwise score:

* **Garlic shrimp over fettuccine:** A/C/I/D put Shrimp Fettuccine Alfredo first;
  B puts Garlic Shrimp with Lemon Butter Sauce first, with no pasta established.
  Identity preserves this example but offers no gain over A.
* **Boiled pasta with creamy shrimp Alfredo:** A/C retain Shrimp Fettuccine
  Alfredo first; I selects Oodles of Noodles; D selects Noodles With Peanut Butter
  Sauce. A broad noun phrase loses the decisive sauce/protein combination.
* **Pizza, not green beans:** A/B/C/D put Pizza Green Beans first. I instead puts
  Pizza sauce first, still a component rather than a whole pizza. Explicit
  identity is not solved by a token or a title embedding.
* **Basmati, not cauliflower:** A/I/D put Steamed Basmati Rice first. C puts
  Cauliflower Rice first: the excluded concept wins lexical votes.
* **麻婆豆腐 with soft tofu and Sichuan peppercorns:** C/I/D recover Mapo Tofu
  first. A starts with Tofu and Couscous, B with tofu stir-fry with spicy sauce.
  This is a real source-supported diagnostic success, insufficient to offset
  broad losses.
* **Pineapple pizza, less cheesy:** C/I/D retain Wholemeal Pizza first; B starts
  with Pininyahang Manok. Wholemeal Pizza still does not establish pineapple or
  a defined reduction in cheese. Identity preservation alone is not completeness.

The deterministic 16-card primary audit checks the first four changed first
results for C and D, plus their A comparators. C has two clear improvements
(smashed cucumber; steamed minced pork), one clear loss (potato/chicken-stock
craving → Jabu without established potatoes), and one partial/partial tradeoff.
D loses two complete source matches (separately steamed/braised pork noodles;
smoking-oil chili noodles) and has two partial/partial comparisons. For the
first, it promotes Chicken or Turkey Noodles, whose pasta is explicitly boiled
in broth. The other comparisons remain partial, including pork preparation and
missing soup/pork evidence. These judgments do not replace the old AI labels;
some expose their permissiveness toward partial recipes. No independent human
agreement is claimed.

## Runtime and deployment decision

Local Windows CPU observations use existing pinned MiniLM, ONNX inference with
one intra/inter-op thread, no training/GPU. Process CPU affinity was not capped
to Railway's two cores. Values exclude database/network and assisted plan
acquisition; they are not Railway end-to-end promises.

| Local ranking time, consumed 48: median / p95 | Seconds |
|---|---:|
| A | .015 / .016 |
| C | .032 / .047 |
| I | .0465 / .047 |
| D | .062 / .078 |
| B, reused historical observations | 3.617 / 4.609 |

Across all 73 requests, p95 **added** work is .032 s for C/I and .062 s for D.
Cheap startup is 5.56 s; observed peak process working set is 330.6 MB decimal,
including snapshot/model/index, versus 488.2 MB after loading/running B. These
are process observations, not incremental model sizes or container capacity
guarantees. Cheap runs had zero observed errors. I/D deliberately abstain on
6/48 consumed requests and 8/25 new controls, retaining exact Ordinary rankings.
B retains five historical timeouts in 48; the 25 new controls have 23 applied
requests, two guards and zero timeouts. New-control B median/p95 is 2.813/3.468 s.
Do not pool old/new timing cohorts as a production latency estimate.

The cheap methods pass the local speed screen and fail quality. I/D also lack a
verified automatic parser. No prototype is deployed, no Railway resource changed,
no Android release triggered, and no third user mode added. A bounded live smoke
check is archived separately. **It did not pass search acceptance:** three
requests (two Ordinary, one current Experimental) reached the client's 30-second
read limit; Railway HTTP logs record client-aborted 499 responses. Health,
client policy and auth capabilities returned 200; the 926-item catalog returned
200 in 6.86 s, and an invalid-mode POST returned 422 in .532 s. The API deployment
is still SUCCESS at source `2129241`, with no new candidate deployed. This
establishes a current live recommendation latency problem, not its root cause
or a provider-wide outage. We stopped repeated searches and made no operational
changes. Earlier 8.1–8.6 s observations are historical, not today's verified
latency. Main CI/release and deployed source remain distinct from this unmerged
research branch's CI. A healthy status endpoint alone does not verify search.

## Antigravity's contribution and limits

Four substantive normal-permission `gemini-3.8-flash-high` tasks produced an
architecture challenge, 48 query-only plans, 16 adversarial proposals and an
independent results critique. All prompts/responses/provenance are archived.
A five-minute empty response and an interrupted file-reading attempt are failures,
not contributions. Public papers, licensed sources and synthetic requests only
were supplied; no private code, protected study records or customer data.

Accepted advice: distinguish similarity from verification, use incidental-title
and patient/final-state controls, preserve abstention, expose missing labels.
Primary review corrected an excerpt-only assertion that Mapo lacked cornstarch;
the full ingredients include it. Missing baking/gochujang evidence stays unknown.

AGY agreed with stopping, but its critique overreached. We reject its claim that
the 24-hit gate was impossible (A already meets it), its catalog-deficit claim
from incomplete judged requests, and its suggestion to ship a blanket negated-word
exclusion filter. A comparative phrase is not automatically an ingredient safety
exclusion, and keyword filtering can repeat patient/component errors. Earlier
advice also mischaracterized geometric means as an exponentially decaying product
and RISeC as final-state tracking. These disagreements remain in the archive;
AGY's recommendation is not independent replication of our measurements.

## Answers and one next action

**A — Identity:** useful for selected explicit names, not meaningful aggregate
improvement here. I improves one scoped identity preference but loses twelve known
useful request hits and thirteen known first-result comparisons.

**B — Stage separation:** whole-query candidate access was sufficient for all
observed useful requests. D improves over I (29 versus 24 known useful hits), but
both trail A's 36. Clause scoring does not establish culinary relationships.

**C — Best:** A is the strongest useful-first reference; B has one extra known
useful request hit with slower inference and fewer useful firsts. C is fast but
unproven under its wider bounds; D is not a practical improvement.

**D — Actual rankings:** selected named-dish and source-audited wins are real;
complete-craving gains are inconsistent and accompanied by concrete regressions.
The decision is not based on controlled-pair accuracy alone.

**E — CPU:** cheap numerical scoring looks affordable locally. Safe Railway
quality/concurrency/latency was not demonstrated for a deployable candidate;
the quality stop makes new deployment testing unnecessary.

**F — New Experimental:** **No.** Leave both current modes intact, keep Ordinary
recommended, retain this research in open PR #42 and freeze architecture for the
release. No claim that all future identity/decomposition methods must fail.

**G — One next action:** use the existing catalog-review workflow to add **one
complete, source-verified pineapple-pizza recipe**, with actual quantities and
finished serving instructions. A read-only snapshot inspection found no pineapple
ingredient in the three finished pizza-title records; the 13 pineapple-ingredient
records are other dishes. This is a bounded catalog task, not proof of general
catalog insufficiency, and it will not resolve an unspecified “less cheesy”
comparison. Do not start another model-training or architecture campaign.

Implementation push CI [40711218005](https://github.com/Valtern/Cravewise/actions/runs/40711218005)
and PR CI [40711229444](https://github.com/Valtern/Cravewise/actions/runs/40711229444)
pass at `7148196`: **1,381 backend tests / four skips**, Flutter and study checks.
Android safety passes and signed publication is skipped. The first CI attempt
correctly exposed ignored local log files in the manifest; packaging was repaired
without changing experimental scores. The actual Git archive was checked before
the successful retry. Local full-suite validation was 1,358 passes / 26 environment
skips, followed by the added artifact-integrity test; Flutter has 201 passes,
study contracts ten passes, and Android release safety 93 passes.

The Word log is now **87 pages**: every previous **85 pages** is text- and
pixel-identical, all **909 earlier paragraphs** and original XML outside the
insertion are preserved, and 16 other package members are unchanged. The two
appended pages were visually reviewed before atomic installation. Its SHA256 is
`623b84dbfb015e41afe24f98ee43cde3419ee5306963df1ac9f5fe16bb03b06c`.
All **34 package artifacts** and 365 complete-order metrics reproduce without
inference. Validation and preservation proofs are in `validation.json` and
`word-history-verification.json`; reproduction commands are in the README.
