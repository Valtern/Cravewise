# Ground truth readiness for craving retrieval

28 October 2026. **Retain MiniLM; do not train again yet.** This milestone delivers
a working offline, blinded assessment package and guarded evaluation tools. It
does not deliver human-validated labels or a better deployed retriever. The next
dependency is two genuinely independent human reviewers, followed by adjudication.

## What successful recommendation means

A complete recommendation is one eligible recipe actually shown among the first
five that satisfies **all essential conditions together**, including dish identity,
ingredient/component relationships and the requested final state. Negotiable
preferences may be missed without making an otherwise complete answer incomplete.
Keep the human satisfaction judgment separate from its evidence basis: explicit
source support and adjudicated culinary inference have separate reported policies.
An attractive related dish with unsupported essential facts is not a proven
complete answer. An acceptable compromise can still be useful, with misses stated.

The primary retrieval measure is complete success@5 on **established-answerable**
requests, accompanied by useful success@5, fixed-denominator P@5 and displayed
complete recommendations over **all** requests. Appropriate clarification/no-match
requires both an adjudicated need and a helpful, specific response; mere abstention
does not count. Report false abstention, unnecessary clarification, unsuitable
exposures, explicit false complete claims, unjudged claims, returned coverage and
remaining unknowns. Honest alternatives are not automatically hallucinations.

The **70% aspiration remains untested**. Eventually estimate it on a consented,
representative sample of genuine requests with request-author acceptance as well
as evidence review. Separately report complete recipes delivered and helpful
handling outcomes; never let a high clarification share conceal poor retrieval.
Predeclare the representative sampling and confidence criterion. As an illustration,
about 323 independent Bernoulli observations would give a normal-approximation
95% half-width near five percentage points around 70%; this is not a sample-size
prescription for clustered users or a guarantee the lower bound exceeds 70%.
A 70% point estimate does not establish a population rate of at least 70%.

## What is actually validated

| Material | Status |
|---|---|
| 36 final cravings | Authored diagnostic drafts, not genuine-user prevalence sample |
| 12 / 12 / 12 drafting strata | Apparently answerable / apparently unsupported / ambiguity probes; hypotheses only |
| Human relevance, evidence and intent judgments | **0** |
| Independently human-adjudicated queries | **0/36** |
| Complete/useful success, appropriate handling, overall success | **Not measured** |
| Candidate membership, hashes, quote locations and Phase 1 | Reproducibly checked offline |
| 12 selected source claims / 3 Unlicense recipes | Two AI exploratory reviews; 10/12 state agreement, 10/10 returned quotes exact |
| Protected human-study records | Not acquired or reused |

The new source checks do not certify the 1,047 candidate pairs. Agreement between
two AI assessments is neither human independence nor measured culinary accuracy.
No provider-produced annotation is admitted to the human scoring path.

## Pilot construction and an important rejected draft

The original protocol and 36 drafts were committed as `a734bc3` before candidate
scoring. Its twelve answerable hypotheses were all source-conditioned, and all
twelve anchors appeared within MiniLM's dense top five. That exposed a design
confound, not a reassuring success rate. Several elaborate negative probes also
looked artificial. Asking humans to grade that unchanged design would have
answered a weaker question than the assignment requires.

The [v2 amendment](ground-truth-pilot-protocol-v2.md), committed with the revised
cases as `d710dd7` before their candidate ranking, retains 36 requests and preserves
the original draft and revision history. Five positive hypotheses and five
artificial negatives were replaced using a separate Antigravity authorship task
that saw no catalog, source recipes or ranking output. Ordinary and coverage-stress
authorship categories are **not** truth labels. Primary edits shorten two requests
and remove unstated modifiers/relationships from their draft conditions. A final
query-only review also removes unrequested freshness, garnish and non-soup
requirements; these corrections and the unchanged provider response are archived.
No human labels or candidate-performance selection were used for those corrections.

Final authorship is **13 implementer source-conditioned, 13 other implementer
drafts and 10 independently authored AI requests**. Seven positive anchors cover
all seven catalog publishers. The primary author knew the catalog; only the
external drafting task was catalog-blind. None is independently human-authored
user traffic. New query strings have no exact match in the checked consumed
distillation, known-item final and semantic development collections. The fricassee
anchor overlaps consumed known-item material and is explicitly flagged. These
checks do not establish semantic novelty or unseen foundation-model pretraining.

There are **24 development requests / 17 groups** and **12 validation requests /
four groups**. Related omelets remain together. Splits share publishers and many
culinary conditions; they are not publisher-disjoint or concept-disjoint. All
drafts are inspectable, so validation is not sealed confirmation. A genuinely
fresh confirmation set remains future work. No model was selected using this pilot.

## Opportunity and candidate coverage

The unchanged Phase 1 replays the frozen public catalog at its captured timestamp:
884 all-scope, 102 component and 57 breakfast candidates. The 36 requests have
**24,471 eligible query–recipe pairs** under their recorded scopes and empty pantry,
budget, dietary and exclusion filters. This does not imply feasibility under
arbitrary real-user constraints. The production vector cache has **zero missing
vectors** for these 884 records; the model and index hashes are retained.

Pools include dense top ten, full-evidence BM25 top ten, title BM25 top five,
up to six source-stratified deterministic tail cards, any retained draft anchor,
and every actually displayed baseline card. The union has **1,047 pairs (4.28%)**;
all remain human-unjudged. **23,424 pairs are outside the pool**, not negatives.
The two exhaustive packages cover p02-2's **102 component recipes** and p12-2's
**57 breakfast recipes**. These are complete opportunity packages, not completed
reviews or established absence findings. Other requests can be expanded through
the full eligible catalog in the reviewer interface.

The baseline run preserves serving behavior: four requests trigger the existing
restriction guard, including a cream-exclusion preference and a yeast-free dough
preference. Their actual displayed order is Phase 1 order. Diagnostic dense
orders remain separate. Generic restriction guidance is not automatically credited
as useful clarification, and the guard was neither bypassed nor relaxed in the
recorded display. No Qwen GPU job was launched to populate this pilot; lexical
and dense channels diversify the pool without assuming teacher correctness.

## Practical independent review

The [assessment package](../../backend/research/ground_truth/README.md) generates
two portable local HTML files. Each shows craving interpretation first; recipes
remain hidden until the reviewer locks essentiality and intent. Source evidence,
satisfaction and uncertainty have separate controls. Human labels and progress
are downloaded locally, without accounts, hosting, uploads or personal identifiers.
The two reviewers have different query/card orders and no model/rank/stratum/anchor
provenance. This is procedural blinding, not protection against deliberate source
inspection. The owner must assign two distinct people; filenames cannot prove it.

The adjudicator receives original judgments and reasons, resolves or preserves
disagreements, confirms independence and supplies explicit final reasoning. Source
quotes must match the frozen evidence string. These catalog records include
translations and factual adaptations; an exact substring is not proof of faithful
original-source interpretation or correct component binding. Retained URLs,
content hashes and notices support disputed-source verification. Full methods
are displayed without the encoder's token limit.

Finalization refuses missing pooled reviews, changed review hashes, omitted
requests, dropped cards and unsupported claims based on shallow pools. To mark
unsupported, every eligible recipe must have been reviewed and have an established
essential contradiction; remaining unknown opportunity keeps the request unresolved.
This conservative pilot gate makes fewer absence claims rather than inventing
certainty. It is bounded to the frozen evidence/scope, never global food impossibility.

The planned full workload is substantial: **26.18 hours per assessor at an assumed
90 seconds per pair**, excluding intent and adjudication. This is not measured
throughput. Start with two development scenarios, calibrate the instructions,
then use short batches and resumable exports. Calibration consumes those examples;
version any rubric correction and rejudge affected cases. A lower-cost completed
subset must be declared as such, with all remaining cases unjudged. AI cannot
fill in for a second person to finish the milestone faster.

## Supported mechanisms and what remains unknown

The previous PR #42 findings still stand: useful request coverage differs from
card precision, known useful candidates are often already in dense top 50,
component binding/final-state discrimination is uneven, and selected evidence
can lie beyond the encoder window. They are consumed AI-label diagnostics, not
human accuracy. This milestone neither overturns those findings nor determines
what fraction of genuine failures comes from catalog coverage versus ranking.

New concrete protocol findings are:

- **Readiness versus active time:** the tofu mousse needs 6–8 hours or overnight
  chilling despite its 15-minute active summary. Its no-chilling counterfactual
  tests source-conditioned timing, not automatic irrelevance of every other dessert.
- **Sauce identity and operation order:** satay explicitly grills chicken and
  serves peanut sauce for dipping. The two AI reviewers disagree whether its
  enumerated marinade excludes peanut butter. The primary unknown label remains;
  AGY's contradiction is preserved. “For dipping” is also marked inference by AGY,
  exposing a direct/pragmatic-entailment policy boundary for human calibration.
- **Coating versus additional ingredients:** ciba is explicitly coated in egg.
  Whether this contradicts a claim that brown sugar coats it is disputed by the
  AI reviewers; unspecified extra behavior is not automatically impossible.
- **Query-authoring bias:** known-source positives and unrealistic negatives can
  make a diagnostic pilot look easier and encourage abstention without proving
  ordinary craving satisfaction. The v2 revision repairs part of that confound.

Candidate pool membership alone cannot establish a ranking failure. A positive
anchor is not automatically a complete match, a broad request is not automatically
underspecified, and recipe absence cannot be inferred from model failure. These
remain explicit questions for the humans.

## Antigravity contribution and rejected recommendations

Three substantive Gemini 3.8 Flash High CLI tasks completed: an adversarial
methods memo (**95.05 s**), a public source audit (**259.64 s**), and independent
craving authorship (**129.05 s**). Prompts, raw responses and provenance are
archived. Only generic briefs and three public Unlicense recipes were supplied;
no private source code, participant record, customer data or credential was sent.
Normal request-review permissions remained enabled. The initial restricted model
discovery could not access the Windows credential manager; normal authenticated
execution worked without an owner re-login. No permission-bypass flag was used.

Accepted: pre-exposure intent locking, disaggregated denominators, preservation
of disagreements, source-diverse candidate opportunity and explicit review burden.
Rejected, with the original memo retained:

- Treating any returned alternative on unsupported intent as hallucination.
- Declaring absence after a minimum of 15 reviews; an arbitrary shallow count
  cannot establish exhaustion.
- “Deterministic” searing/emulsion assumptions as automatic complete support.
- Removing source anchors from validation candidates, changing the retrieval task.
- A 12-case allegedly sealed set drawn from inspectable drafts or sweeping
  architecture clusters; no such confirmation claim is made.
- Arbitrary 85% coverage, kappa, corpus-size and 50,000-example training thresholds.
  They are advice, not evidence-based gates for this application.
- Claiming a contrastive probe suite eliminates human ambiguity, or that high
  candidate recall strictly rules out useful retraining. Both are overstatements.

Primary sources independently checked: [TREC evaluation practice](https://trec.nist.gov/howto.html)
informs pooling and frozen submissions; [Buckley and Voorhees 2004](https://www.nist.gov/publications/retrieval-evaluation-incomplete-information)
documents incomplete-judgment risks; [pooling limits](https://www.nist.gov/publications/bias-and-limits-pooling-large-collections)
supports exposing unscreened regions. [Voorhees 2000](https://www.nist.gov/publications/variations-relevance-judgments-and-measurement-retrieval-effectiveness)
also supplies counterevidence to the claim disagreement makes all comparative
evaluation useless. [Qulac](https://arxiv.org/abs/1907.06554) motivates measuring
clarification's downstream utility, while [EACL 2024 uncertainty guidance](https://aclanthology.org/2024.eacl-long.16/)
warns that human clarification behavior and model uncertainty need not align.
These findings guide this design; none validates the pilot or its food labels.

## Is MiniLM better or worse than we thought

No new human quantitative claim is justified. PR #42's 36/48 useful and 24/48
complete request coverage remain consumed synthetic, Qwen-graded diagnostics;
Qwen's corresponding 37/48 and 23/48 do not establish a major request-level gain.
The initial v1 anchor rediscovery illustrates why plausible-looking high scores
can arise from source-conditioned query design. MiniLM remains the defensible
baseline, with known limitations and an unmeasured real-user success rate.

## Actionable improvement and path to 70 percent

The implemented improvement is **measurement capability**: trustworthy missingness,
blinded independent local review, exhaustive opportunity gates and reproducible
request-level scoring. No retrieval-quality gain or deployment is claimed.
No training, GPU provisioning, live database access, catalog modification, study
change, provider configuration, authentication change or Android release occurred.

Next, finish the small human calibration and assign the two full independent
reviews. Use adjudicated opportunities to choose one intervention:

| Observed evidence after review | Next controlled experiment |
|---|---|
| Complete answer already in top 50 but absent from top five | Bounded reranking or evidence-view comparison with frozen positives/negatives |
| Answer only in lexical/tail channel | Candidate generation comparison, keeping feasibility fixed |
| Crucial fact exists in source but is omitted in representation | Reviewed offline evidence inclusion; test relations and observability before ranking |
| Full feasible review supports no answer | Targeted catalog acquisition under separate approval |
| Missing comparison reference or genuine ambiguity | Specific clarification prototype and separately judged response utility |
| Humans disagree on intent or source inference | Repair the rubric or preserve ambiguity before fitting a model |

Several paths need no training: clearer feasibility/scope presentation, explicit
comparison questions, fuller reviewed source views or targeted catalog coverage.
None is automatically safe or effective; evaluate the actual mechanism identified.
Train only after reliable human supervision demonstrates recoverable errors and
provides relation-sensitive positives/hard negatives, with new group/source-aware
validation and truly fresh confirmation. **The training decision today is no.**

## Verification and workflow

The pilot and metrics are isolated in `backend/research/ground_truth/`; meaningful
tests cover unknowns, short-list denominators, false abstention, source inference,
independence, quote provenance, disagreement retention, blinding and grouped
splits. Browser verification uses marked synthetic fixtures that cannot enter
human scoring. The append-only Word preservation and final local/CI outcomes are
recorded separately in `verification.json` and the PR. PR #42 is updated because
`experimental` already heads that related open research PR; its original commits
and frozen artifacts remain unchanged. It must remain unmerged.
