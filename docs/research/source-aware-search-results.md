# Source aware CPU search in Meals

The application now has a working, opt-in source-aware search strategy alongside
the unchanged Ordinary MiniLM implementation. **The measured evidence does not
establish a general retrieval improvement.** Small synthetic relationship probes
improve, while the consumed full-catalog comparison is mixed and contains clear
regressions. Keep Ordinary as the default; Experimental is useful for inspecting
an alternative on the same craving, not a validated accuracy upgrade.

## Method and scope

The focused implementation starts at main `3c6ae86304bdb31a883943bff53a334df77f53e3`
on `codex/source-aware-search`, explicitly authorized for this milestone. It does
not merge PR #42 or its `experimental` branch. Only the twelve synthetic
contrastive probes are reused from `55089d1`, with provenance in the new package.
Historical labels, rankings, benchmark definitions and protected study data are
not changed. `services/recommendations.py`, `services/semantic.py` and frozen
retrieval configuration remain byte-identical; a separate search adapter adds
the new mode. No Neon migration, training, GPU, paid compute, account changes,
study deployment or external customer-time inference is involved.

The [runtime contract](../source-aware-search.md) describes the complete flow:
identical Phase 1, whole-source overlapping windows, bounded complementary
candidate discovery, ordered source context, three-way NLI, conservative blended
head ranking, unchanged tail, revision hashing and pagination. The frozen
snapshot has 888 records, 884 eligible under unlimited budget/all scope. The
canonical v2 index holds 3,155 windows and is 5,247,731 bytes, SHA-256
`82c1cdf22734552ae8e714e90093349cdc80b69d1c2a428d4bb596790e2ca751`.
The original v1 exact rebuild and observations remain in the package.
A separate v2 rebuild also reproduced the current artifact exactly.

We considered the existing failed generic MS MARCO cross-encoder experiment,
deterministic culinary extraction, source-window retrieval alone and a small
pretrained NLI objective. We chose NLI to expose support/contradiction/unknown
signals without guessing an ingredient-action graph. It still has no logical
AND guarantee or calibrated culinary semantics. This is an engineering
alternative worth exposing cautiously, not a learned relationship solution.

The official [model card](https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768)
and [Sentence Transformers NLI documentation](https://github.com/huggingface/sentence-transformers/blob/main/docs/cross_encoder/pretrained_models.md)
establish the pretrained objective, Apache-2.0 license and class order.
We use the 82.1-million-parameter int8 export at revision
`b95119ce93d3e065de6214e38cd4a97b0f2f2c6d`, with pinned file hashes.
No training or weight tuning is performed. Model/objective choice and candidate
capacity are development decisions, so these results are not independent validation.

## Full catalog comparison

This reuses all **48 consumed synthetic requests and existing Qwen labels** from
the CPU distillation evaluation. It is exploratory development evidence, not a
new held-out test, human satisfaction estimate or independent validation. Every
Ordinary full ranking exactly reproduces the existing stored baseline. Both
strategies retain the same 884 eligible IDs for each request. Existing grades
are read unchanged, and unjudged items are never assigned irrelevance.

| Observed top-five proxy | Ordinary | Experimental |
| --- | --- | --- |
| Useful P@5 | 20.00% | 20.00–23.75% |
| Complete P@5 | 10.00% | 10.00–13.75% |
| At least one useful recipe | 36/48 | 37–38/48 |
| At least one complete recipe | 24/48 | 24–27/48 |
| Known useful first result | 31/48 | 29/48 lower bound |

The ranges assign all nine unjudged Experimental cards respectively zero or
full credit. Only 40 of 48 Experimental top fives are fully judged. These bounds
do not establish superiority. On known useful card counts there is one query
win, one loss and 46 ties; one request gains an observed useful result and
none loses its last observed useful result. The first-result proxy worsens.
Do not claim 70% genuine craving success from these AI labels.

Complementary discovery introduces some previously unjudged candidates. The
package records observed useful counts in Ordinary's top 50 and all complete
rankings, permitting candidate-access inspection without claiming that unjudged
catalog recipes are inadequate. Eight-candidate scoring does not solve deep
candidate recall and cannot verify the whole catalog.

## Relationship probes and source audits

Twenty synthetic two-document, two-query contrastive pairs cover binding,
final serving state, sauce role, optional branches, logical conditions and
comparatives. Twelve are reused from PR #42; eight were authored independently
by Gemini 3.8 Flash High before model scoring. One initial inclusive-OR wording
was ambiguous; the original is retained and its exactly-one correction is
recorded before scoring. The probes are now development data.

| Scoring-unit contrastive result | Both directions correct |
| --- | --- |
| MiniLM cosine | 8/20 |
| NLI with conservative hypothesis | 15/20 |
| Serving score blend on the same two documents | 15/20 |
| Raw-query NLI ablation | 16/20 |
| Raw-query blended ablation | 14/20 |

Six pairs contain a query that hits an unchanged restriction guard. Their raw
model numbers are **not** live application behavior. These probes omit candidate
discovery, long-document selection and Phase 1; they are not top-five accuracy.
The hypothesis model gives a positive support signal to **13/40 designated
mismatching claims**. Relative ordering can improve while absolute support
remains wrong. The UI therefore displays no generated food-property assertions
or satisfaction percentage.

A primary source review of twelve selected v1 recipe/request cases was
written before reading the blinded Gemini supporting review. Four support the
complete craving and eight miss an essential condition; both reviews agree on
that binary distinction for all twelve. They disagree on whether four incomplete
cases should be called partial or unsupported. These selected cases deliberately
inspect errors and are not a random precision estimate. Historical Qwen labels
are not regraded. For example, v1 added Turkish Red Lentil Soup as a teacher-useful
card for a ham-and-lentil request while supplying no ham. That is a metric gain
with a clear essential-condition failure. V2 no longer introduces that card for
this request; the original audit and disagreement remain visible.

## Concrete outcomes and remaining failures

* Steamed Braised Noodles remains first in v2 for pork belly and celery over
  steamed noodles. V1 demoted it to third behind baked ham pasta. That earlier
  regression remains in the observations rather than being discarded.
* Shrimp Fettuccine Alfredo falls from first to fifth for garlic-powder shrimp
  over fettuccine. The promoted lemon-butter shrimp has fresh garlic and no pasta.
* The correct Cantonese brisket/radish/star-anise recipe stays first in v2;
  v1 placed it third behind tomato meat sauce and vegetable stew. This sensitivity
  to ingredient-list context is itself a model limitation.
* Mapo Tofu stays first in both modes. The earlier named-dish regression is not
  repeated in this selected smoke check.
* For the short crispy sweet/tangy meat example, v2 keeps the original top five,
  with Guobaorou third and Plain Lassi leading. V1 moved Guobaorou to second.
  Neither result satisfies the craving well.
* Pineapple pizza with less cheese retains pineapple desserts/drinks ahead of
  pizza. The experimental model does not resolve dish identity and comparative
  cheese preference here. Spicy tomato soup with less sourness also retains the
  original top five; sourness is not established.
* V2's one observed useful-request gain adds Insamcha for a savory herbal tonic
  with simmered lotus seeds. The source has ginseng, jujubes, water and honey,
  but no lotus seeds. It is a partial teacher-label win, not complete satisfaction.
  The one card-count loss is the mixed-language tofu/broccoli noodle-soup request,
  whose known useful top-five count drops from two to one.

Full source coverage in the offline index is not full context in the NLI input.
The overview/relevant-window/ending selection can omit earlier component links,
optional alternatives, later state changes or a middle serving operation. A
whole-craving score also dilutes conjunctions and relies on English-oriented
pretraining. Unknown contributes zero rather than contradiction, which preserves
uncertain partial matches. No ingredient-action extraction error is converted
into a stored fact, but model binding errors remain.

## CPU performance and lifecycle

Railway's actual service metrics reported **2 vCPU and 1,023.997 MB memory**;
idle memory before this deployment averaged about 79 MB. Native Windows CPU
measurements include both models and the public catalog. These are not a claim
that Railway inference has identical speed.

The first 20-candidate implementation was not shippable within its three-second
budget: all 48 requests fell back. A separate uncapped diagnostic took about
eight seconds for seventeen selected passages. Candidate capacity was reduced
for that performance reason, before the smaller scoring pool's quality comparison.
The initial source-context serialization bug and all timed-out observations are
retained separately; failed experiments are not silently replaced.

For the final canonical v2 head of at most eight, NLI/index load took 0.875 seconds.
Added source inference had median 3.508 seconds and maximum 4.562 seconds,
including timeout overhead; **5/48 (10.42%)** fell back at the 4.5-second cutoff.
Peak process working set was 481,148,928 bytes, about 459 MiB. MiniLM scoring alone
had median 0.109 seconds in this diagnostic. Short two-document probes were much
faster and were not used as the serving latency estimate.

The separate real-adapter smoke run confirms cold `loading` fallback, successful
execution for seven public non-guard queries, cache reuse, and a concurrent
`busy` fallback while Ordinary remains usable. End-to-end times include about
one second of unchanged Phase 1/serialization work in that run. Local Docker
was unavailable, so no container-limit fit result is claimed. Live Railway
latency/memory and deployment identifiers are recorded after rollout.

The first deployment exposed a source-order mismatch and returned honest
`loading`, then `unavailable` responses while health and authentication stayed
healthy. SQL ingredient relationships have no defined iteration order, and the
snapshots used mixed ordering conventions. Representation v2 sorts canonical
ingredient names and rebuilds the index; method order is unchanged. A read-only
preflight using the restricted API role confirms all **888 live public sources
match**, with zero writes. Reversal tests cover every frozen recipe. The entire
48-query evaluation is repeated and retained as `ranking-head8-v2.json.gz`;
all v1 observations and original grades remain unchanged. Timing variability
also contributes to differences in fallbacks between runs.

## Antigravity contribution

Two purposeful tasks used the installed `gemini-3.8-flash-high` model under its
normal sandbox and permissions: architecture criticism plus eight new probes
(128 seconds), then the blinded twelve-case public-source audit (209 seconds).
Prompts, outputs, hashes, primary prewritten review and disagreements are retained.
No private code, customer/study data, credentials or live queries were supplied.

We accepted the warnings about source cherry-picking, final-state changes,
optional branches and query/hypothesis mismatch. We rejected unsupported memo
claims about 120 ms serving, arbitrary token/candidate limits, and a proposed
verb-to-texture lexicon that would repeat the failed heuristic association.
The architecture, implementation, evaluation and deployment decisions remain
with the primary engineer.

## Validation and delivery

Flutter's 201 tests, analysis and 93 Android safety checks passed locally.
The new backend adapter/API/engine and historical benchmark checks passed as a
focused 81-test run. The final full suite, PR/main CI, Railway source and actual
Experimental execution, signed Android package and update metadata are separate
delivery gates. Final identifiers and results are appended to the development
log after actual verification. PR #42 stays unmerged.

The [offline package](../../backend/research/source_aware/README.md) contains
complete observations and deterministic metric reproduction. The long-term
conclusion remains conservative: source-aware CPU scoring changes real ranking
and improves narrow relational probes, but the full-request evidence is mixed.
Ship only as an explicitly labeled opt-in experiment, retain Ordinary by default
and avoid presenting teacher-label movement as user satisfaction.
