# Structured culinary retrieval findings

19 October 2026, existing `experimental`, after merged PR34. **Retain current
serving.** A transparent relational prototype did not solve multi-attribute
relevance. The evidence identifies unreliable argument binding and incomplete
query/evidence coverage as blockers. It does not disprove learned or LLM-based
structured retrieval; the tested extractor is not a full learned action graph.

## Research that informed the experiment

| Verified primary work | Method, evidence and applicability |
| --- | --- |
| [Kiddon, Ponnuraj, Zettlemoyer & Choi, EMNLP 2015](https://aclanthology.org/D15-1114/) | Unsupervised action graphs link action arguments and intermediate products across instructions; null arguments and state changes are central. This motivates keeping product identity across steps, rather than treating every keyword as a dish property. Its cooking interpretation task does not validate craving ranking. |
| [Yamakata et al., T JSAI 2017](https://doi.org/10.1527/tjsai.WII-F) | Ingredient-action search traces ingredient paths through dependency-derived flow graphs. Reported precision is 68.8% versus 61.5% for a task-adapted word baseline; action extraction uses 208 annotated recipes, while search examples use 12 proposed queries over Cookpad. This directly motivates a patient-binding ablation, but does not establish flavor/texture relevance across our catalog. |
| [Jiang et al., RISeC, AACL 2020](https://aclanthology.org/2020.aacl-main.82/) | Span-based entity/relation extraction and implicit-argument resolution on 260 recipes. BERT-large entity F1 is 92.6, relation F1 67.5; generating implicit argument descriptions largely failed. Entity recognition therefore cannot be treated as correct relations. Food, tool, action, duration, temperature, condition and purpose roles inform the schema. |
| [Yamakata, Mori & Carroll, LREC 2020](https://aclanthology.org/2020.lrec-1.638/) | A 300-recipe English flow-graph corpus explicitly represents ingredient/tool/intermediate-product interactions. Reported automatic-system F1 ranges 71.1–87.5. It supports graph-style annotation and separate extraction evaluation; those numbers are not performance claims for this implementation. |
| [Korikov et al., SIGIR 2024 workshop manuscript](https://arxiv.org/abs/2408.00878) | Query spans are extracted as aspects, separately scored against item evidence, then fused. Experiments use 411 Recipe-MPR AND queries and generated reviews for 473 items; gains concern controlled aspect distributions. This motivates facet scoring and combination, not copying its reported MAP gain to real recipe instructions. |

Existing public resources were also inspected: [RISeC annotations](https://github.com/YiweiJiang2015/RISeC)
and the [recipe-interpretation implementation](https://github.com/uwnlp/recipe-interpretation).
Its `ActionDiagram` stores argument-span origins, output-component destinations
and incorporated ingredients; `GraphInfo` connects ingredient spans and locations.
These structures preserve distinct evolving products. A single carried patient
cannot represent separate sauce and protein branches. No legacy Java pipeline,
new parser model, external dataset training or dependency was installed here.

## What was tested

Three frozen comparisons, with the same MiniLM weights and Phase 1 candidates:

1. Current evidence-v1 raw-cosine baseline.
2. Decomposed recognized query facets plus **flat** recipe attributes, ignoring
   which ingredient/role a word describes.
3. The same vocabulary and score combination with **relational** facts containing
   dimension, value, patient, role, negation and exact evidence.

The fixed score is `cosine + 0.20 * mean(facet evidence)`: supported +1,
explicit contradiction -1, unknown 0. No coefficient/model grid was run. Facts
do not determine eligibility, infer dietary safety or remove any candidate.
Cooking does not manufacture sensory claims; storage/washing/garnish facts do
not qualify as main-food evidence. Explicit final serving temperature is separate.
Unknowns stay distinct from contradictions. Simple references carry a patient
between clauses, which the real-recipe audit shows is insufficient for branching.

The vocabulary is fixed and general, not keyed to development query IDs. It
cannot fully parse arbitrary head nouns, scope, OR, native languages, all food
forms or implicit sensory properties. OR queries and non-English-only inputs
abstain; moderate preferences such as “not too salty” are not converted into
categorical exclusions. An added logical regression ensures “not hot” does not
establish “cold.” This correction did not change the development metrics.

## Quantitative retrieval result

Reuse **1,421 previously blinded AI judgments, 54 development queries and 24
intent groups** on the original 698 browseable catalog. Every method reranks the
same judged eligible pool. Average paraphrases within groups, then groups equally.
This is conditional development evidence, not human validation or a new expanded
full-catalog nDCG benchmark. All 54 baseline top tens reproduce historical raw
MiniLM. Serving guards are bypassed equally in this experiment and unchanged live.

| System | nDCG@5 | Useful P@5 | Full-match P@5 | MRR@10 |
| --- | ---: | ---: | ---: | ---: |
| Raw MiniLM | 0.5506 | **24.31%** | 5.97% | **0.5341** |
| Flat attributes + query facets | **0.5667** | 24.03% | **6.25%** | 0.5208 |
| Relational attributes + query facets | 0.5484 | 21.53% | 5.83% | 0.5131 |

Flat nDCG difference is **+0.0161**, paired group bootstrap 95% interval
**[-0.0286, +0.0623]**. Relational difference is **-0.0022
[-0.0487, +0.0402]**. Neither clears +0.03 nDCG/+4-point useful-P@5 and the
relational system does not outperform the flat ablation. English-only nDCG is
0.5843/0.6026/0.5899; useful P@5 is 25.0%/25.0%/22.5%. A small nDCG movement
without useful precision or full-match improvement does not establish success.
Bootstrap uncertainty conditions on the existing AI judgments, not assessor error.

Full original-catalog useful-P@5 bounds, treating unjudged results as respectively
all irrelevant/all useful, are baseline **24.31–24.31%**, flat
**24.03–24.03%**, relational **21.53–21.81%**. Novel unjudged top-five recipes
cannot explain away the precision deficit. Unjudged relevance and unknown
culinary evidence are different concepts and are handled separately.

## Extraction and joint-satisfaction findings

The expanded audit processes all **888 active records**, including four
unbrowseable records; examples rank only **884 feasible browseable / 442 meal**
candidates. It generates **8,929 research candidate facts** with zero unmatched
verbatim evidence spans. This is provenance validation, not relation correctness.

Recipes with some accepted fact by dimension: method 730, texture 305, flavor
101, serving temperature 106, explicit cuisine 218 (including title mentions),
recorded time 232. These are extractor coverage counts, not recall against gold;
some facts describe ingredient components, and the audit exposes wrong links.

There are 247 recognized query facets; **12/54 queries abstain** (six pure CJK,
six containing OR, including negated alternatives). Among conditional top-five
results, unknown facet fractions are **65.2% flat / 77.1% relational**. Neither
system establishes every parsed facet in a top-five result. These are diagnostics
from the extractor itself, not independent judgments that the source lacks those
properties or that a complete craving cannot be satisfied. Unparsed dish identity
and preferences remain outside that diagnostic.

Nineteen adversarial regression cases cover action-patient separation, simple
implicit patients, serving versus washing/storage, sauce/garnish texture, unknown
versus negation, unsupported alternatives and input-hash guards. Passing these
small fixtures does **not** establish real-catalog extraction accuracy.

The primary Codex then inspected all **30 score-eligible method/sensory claims
with named patients** across eight public NHLBI recipes selected by title hash.
**11 had clear wrong-patient links**: tender peppers became tender fish; a
separate sauce became simmered turkey; apple tenderness became pork tenderness;
broth/kasha inherited previously removed vegetables. This is an unblinded AI
source audit from one publisher, not an independent human accuracy estimate.
Other errors include tool nouns (“baking sheet,” “grill pan”) and ambiguity
between mixing ingredients and blender/puree processing.

One bounded Antigravity **gemini-3.8-flash-high** no-tool support run examined
those eight public methods; no private code, query, judgment or customer data was
sent. Its **42/42 evidence spans** match supplied text. Several patient assignments
correctly separate peppers, sauce, apples and kasha. However, it omits some title
information (pan-seared scallops and cold pasta), and its open vocabulary/output
differs from this prototype. This is useful supporting evidence for a richer
extractor, **not** a 100%-accuracy claim, head-to-head recall comparison or a tested
LLM retrieval system. Full prompt provenance and outputs are frozen locally.

## Concrete expanded-catalog examples

All 24 first-English development queries are archived with each system's top
five, source methods, facts and query decompositions. These are unblinded
implementer diagnostics after selection, not held-out relevance metrics.

| Craving | Baseline first result | Relational first result | Interpretation |
| --- | --- | --- | --- |
| Crispy, tender meat with glossy sweet/tangy sauce | Cocoa-spiced beef tenderloin with pineapple salsa | Guobaorou (sweet-and-sour pork) | A useful partial improvement: source explicitly fries pork until crispy and coats it in vinegar/sugar sauce. Tenderness is not established merely by this move. Flat attributes make the same improvement, so it is not proof of relational advantage. |
| Spicy, numbing mapo tofu with soft tofu | Mapo Tofu | Tofu and Couscous | A serious regression: parsed tofu/softness partially override the named dish; numbing/spicy mapo identity is not satisfied. Flat also regresses, to Imotaki. |
| Juicy seared pork with sweet cooked fruit | Guobaorou | Grilled pork tenderloin with Asian sauce | Ranking changes, but the replacement has no cooked fruit and grilling is not searing. |
| Chilled Japanese dipping noodles | Noodles With Peanut Butter Sauce | Same first result | Relational slots do not fix missing cuisine/form/serving conjunction. |
| Flaky white fish with citrus sauce | Stewed Carp with Chinese Cabbage | Same first result | Fish identity still dominates the missing citrus-sauce preference. |

## Decision and next direction

**Do not deploy these extracted facts or rankers.** Serving, indexes, recipe
data, Phase 1 filtering and pagination remain unchanged. Held-out queries and
evaluation stay unused because the development and extraction gates fail.
No human judgments were collected; prior AI relevance labels, the new primary
AI source audit and Flash supporting output are explicitly different evidence.

Structured representation remains plausible, with a more specific next step:
build an independent source-balanced relation gold set before another ranking
campaign, then compare a learned semantic-role/flow parser and an offline LLM
extractor against it. Evaluate **product/mixture identity, split/merge branches,
implicit arguments, final-dish versus component properties, and predicate senses**,
not only entity/keyword detection or quote validity. Preserve asserted, inferred
and unknown properties separately. Include open food names and source-style
holdouts, not just the eight audit recipes.

Only after extraction and query logical scope/dish identity are reliable should
a frozen joint-attribute ranker consume the sealed retrieval test split. The
current result rules out this deployable shortcut; it does not show that a
properly validated action-graph or LLM extraction pipeline cannot work. More
keyword rules or another embedding-model sweep would not answer the key question.

Reproduction and verification are in
[the research package](../../backend/research/structured_retrieval/README.md).

No significant functionality was removed in this development stage.
