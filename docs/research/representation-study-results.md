# Recipe representation study results

19 October 2026, `experimental`. **Keep the current serving representation and
index.** Three bounded MiniLM preprocessing alternatives failed the prespecified
development gate. This is useful negative engineering evidence, not proof that
all preprocessing approaches are ineffective.

## Quantitative comparison

Reuse the completed 14-system study's 1,421 system-blinded AI judgments, 54
development queries and 24 intent groups on the original 698 browseable recipes.
Every system reranks the same previously judged eligible pool per group. This
conditional screen avoids declaring new, unjudged results irrelevant. It is not
a new full-catalog nDCG evaluation or independent human validation. Paraphrases
are averaged within groups, then groups weighted equally.

| Fixed MiniLM system | nDCG@5 | Useful P@5 | Full-match P@5 | MRR@10 |
| --- | ---: | ---: | ---: | ---: |
| Current evidence, raw cosine baseline | **0.5506** | **24.31%** | 5.97% | 0.5341 |
| Compact exact culinary clauses + explicit cuisine | 0.5418 | 21.67% | 5.97% | **0.5493** |
| Compact + source ingredient forms | 0.5337 | 20.56% | **6.39%** | 0.4918 |
| Center + remove one principal component | 0.4998 | 19.86% | 4.03% | 0.4856 |

Absolute nDCG differences and paired intent-group bootstrap 95% intervals:
compact **-0.0088 [-0.0546, +0.0401]**; source forms **-0.0169
[-0.0595, +0.0255]**; component removal **-0.0508 [-0.0906, -0.0113]**.
The prespecified gate was at least +0.03 nDCG and +4 percentage points useful
P@5, without an English precision regression. None passes. Compact English
useful P@5 is 22.5%, versus 25.0% baseline. Its higher MRR does not offset worse
top-five recommendations. A bootstrap over these groups conditions on the AI
judgments; it does not measure assessor error or real-user generalization.

Full-catalog top-five judgment coverage is 100.0% baseline, 96.67% compact,
95.93% source forms and 92.96% component removal (query means). Without assigning
any new labels, intent-group useful-P@5 **bounds** on the complete rankings are:

| System | All unknown results irrelevant | All unknown results useful |
| --- | ---: | ---: |
| Baseline | 24.31% | 24.31% |
| Compact | 21.25% | **24.17%** |
| Source forms | 19.86% | **23.75%** |
| Component removal | 19.86% | 26.53% |

Even optimistically labeling all novel compact/source-form results useful cannot
beat baseline precision on this development set. Component removal's optimistic
bound remains below the +4-point promotion gate. These bounds concern the
original catalog and recorded AI labels, not expanded-catalog relevance.

The baseline bypasses query guidance for **all** experimental systems to isolate
representation quality. `minilm_current` in the reusable metric JSON is this
raw-cosine baseline, matching the prior `minilm_v1_raw` result exactly, not the
historical released 0.5150 result. The live service still applies its existing
guards: 46 development queries rank, two trigger restriction guidance and all six
pure CJK queries are classified vague. CJK encoder-only subgroups contain just
1 Japanese, 2 Korean and 3 Chinese queries; they are exploratory and do not prove
multilingual capability. No guard was relaxed in this study.

## What weakens the representation

The expanded frozen catalog audit covers 888 active imports (884 browseable,
442 main/breakfast meals). The recipe representation already excludes pricing
descriptions and trailing attribution. Adding them back would be unjustified.
It embeds title, alphabetized canonical ingredients and the first 256 wordpieces
of instructions. The publisher documents that default limit in the
[MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2).

- **Truncation:** 299/888 (33.7%) exceed the encoder window. Median/p90 input
  length is 198.5/379 tokens. In 248 recipes, 1,075 of 5,299 matched culinary
  vocabulary mentions (20.3%) lie beyond the window. These are token-position
  diagnostics, not a human relevance count. Compact reduces overlength inputs
  to 38, but relevance does not improve; source forms increase them to 162.
- **Missing or uneven metadata:** only 186/888 (20.9%) have explicit cuisine
  and native titles, all in the newly added sources. Only 232/888 (26.1%) have
  recorded preparation time. No consistently reviewed dish-level flavor,
  texture or serving-temperature field exists. Do not infer those from absence.
- **Lost ingredient forms:** canonical names suppress some source adjectives,
  cuts and preparation state. Retaining English source forms is source-faithful,
  but concatenating them with canonical names duplicates ingredient emphasis and
  consumes more of the window. This failed candidate does not show that form
  information itself is useless.
- **Relations and procedural roles:** washing in cold water, cooling an
  intermediate ingredient, food-storage control temperatures, hot cooking water,
  optional accompaniments and final serving temperature are different facts.
  A fixed vocabulary selector preserves exact words but fails to distinguish
  these roles. Short-clause ordering can promote incidental statements and
  discard the context needed to interpret them. Mean pooling still permits one
  matched ingredient or attribute to dominate a multi-attribute request.

Titles, canonical ingredients and contextual methods remain useful together:
prior Phase 2 title-only nDCG was 0.6428 versus full evidence 0.8001 on its older
source-property proxy. That scale is **not comparable** with current AI labels.
The previous 14-system overview/method, native-title, ending-first, E5/BGE and
generic cross-encoder experiments are retained rather than rerun or repackaged
as new evidence. Explicit cuisine, reliable time and source forms remain useful
candidate evidence, but this study does not isolate their causal contribution.

## Correlation and dimensionality findings

Across recipes, input length correlates with numeric-token count **r=0.811**,
ingredient count **r=0.573** and culinary mentions beyond the window **r=0.782**.
This identifies where representation capacity is spent. Cuisine availability and
native-title availability correlate perfectly (**r=1.000**): both are tied to
the same new sources, so naive correlation cannot distinguish their value.

Within each development query's judged pool, subtracting query means gives
cosine versus AI grade **r=0.353**. Grade correlations with length, ingredient
count, numeric tokens and truncation are only **+0.054, -0.006, +0.068 and
+0.052**. Long inputs are not simply the low-relevance recipes. These are
descriptive, pool-conditioned associations with source and repeated-query
confounding, not causal feature-selection coefficients.

Baseline mean pairwise cosine is 0.388; the first centered corpus component
explains 8.39% of variance, and 107 components explain 90%. The bounded
[all-but-the-top hypothesis](https://arxiv.org/abs/1702.01417) therefore had a
measurable target, but removing that component harms retrieval. Shared culinary
signal is useful as well as redundant; variance compression is not evidence of
relevance preservation. No PCA/whitening layer or dimensional reduction is shipped.

## Expanded Asian and multi-attribute examples

After freezing the development rejection, run baseline versus compact on **all
24 first-English development queries** against the expanded catalog through the
existing Phase 1 code: 884 all-scope / 442 meal candidates. Every ranked list
preserves its complete eligible set. These are unblinded implementer diagnostics
with full source evidence, not new AI relevance metrics or held-out validation.
Selected cases illustrate both a gain and regressions; all 24 are archived.

| Craving | Baseline first result | Compact first result | Source-grounded interpretation |
| --- | --- | --- | --- |
| Chilled Japanese noodles with cold savory dipping sauce | Noodles With Peanut Butter Sauce | Steamed Braised Noodles | Both miss Japanese dipping service; compact promotes a Chinese hot steamed dish. Its intermediate cooling step is not chilled serving. |
| Grilled meat in crisp lettuce with tangy spicy dipping sauce | Barbecue Chicken or Turkey Salad | asian-style chicken wraps | Wrap format and lime/chili sauce improve, but chicken is stir-fried, not grilled: still only partial. |
| Spicy, numbing mapo tofu with soft tofu | Mapo Tofu (麻婆豆腐) | Mapo Tofu (麻婆豆腐) | Clear dish identity already works; preprocessing adds no benefit here. |
| Flaky white fish with bright citrus sauce | Stewed Carp with Chinese Cabbage | Stewed Carp with Chinese Cabbage | Fish identity dominates; soy/chili stew supplies no citrus sauce. |

For kimchi stew, baseline starts with grilled mackerel simmered in soy sauce;
compact starts with Tteokguk (rice-cake/beef soup), still missing spicy-sour
kimchi. The catalog includes named kimchi preparations but no titled kimchi stew;
coverage as well as ranking needs attention. This title audit is not an exhaustive
expert judgment that every possible substitute is irrelevant. Korean cold noodles
Mulnaengmyeon contain chilled broth explicitly in later steps, but they are not a
Japanese cold dipping dish: cuisine/form conjunction matters.

## Decision and next investigation

No candidate is promoted, no serving code/index/schema changes are made, and
the held-out intent groups remain unused for selection or evaluation. A failed
development gate is a reason to preserve that test set, not to tune on it. No
independent human judgments were collected and no new external model/CLI calls,
training, customer-data export, production writes or Android release occurred.

The strongest next direction is **source-grounded, query-aware attribute
conjunction**, assessed with blinded human judgments and real cravings:

1. Review missing dish coverage and a small event/role schema: main ingredient
   and form, cuisine, technique, final serving temperature, texture/flavor and
   explicit time. Preserve evidence spans and unknowns. Distinguish final dish
   facts from storage, washing, intermediate actions and optional suggestions.
2. Evaluate a bounded conjunction-aware reranker with same-ingredient/different-
   technique and same-dish/different-temperature hard negatives. Previous generic
   cross-encoders and larger encoders did not justify replacement; a larger model
   alone is not the evidence-backed next step. Consider targeted contrastive
   training only after reliable labels exist.
3. Evaluate multilingual query routing separately, including the current CJK
   guard, against reviewed native-language queries. Retain the frozen held-out
   groups for a genuinely selected candidate; use a new test set if tuning ever
   examines them. Phase 1 must continue to determine eligibility before ranking.

Reproduction, source code, hash-bound metrics, complete rankings and all expanded
examples are in [the research directory](../../backend/research/representation_study/README.md).
Verification and delivery status are recorded there separately from findings.

No significant functionality was removed in this development stage.
