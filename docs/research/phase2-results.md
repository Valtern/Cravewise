# Phase 2 results — preliminary engineering evidence

The chosen pure cosine ranker improves the fixed source-property diagnostics
over both baselines. These are not independently human-rated relevance scores.
All figures come from `backend/research/phase2/results.json`.

| Method | Development nDCG@5 | Held-out nDCG@5 | Overall nDCG@5 | Overall P@5 | Overall MRR |
| --- | ---: | ---: | ---: | ---: | ---: |
| Phase 1 | 0.139606 | 0.071818 | 0.105712 | 0.058333 | 0.194166 |
| Lexical overlap | 0.465418 | 0.707705 | 0.586562 | 0.333333 | 0.675513 |
| **Dense cosine (selected)** | **0.721243** | **0.878946** | **0.800095** | **0.466667** | **0.877796** |
| Dense + 0.15 lexical | 0.703786 | 0.903243 | 0.803515 | 0.500000 | 0.855871 |
| Dense + 0.30 lexical | 0.697601 | 0.916959 | 0.807280 | 0.491667 | 0.876010 |
| Reciprocal rank fusion | 0.648095 | 0.863565 | 0.755830 | 0.458333 | 0.860417 |
| Title-only dense | 0.617383 | 0.668206 | 0.642794 | 0.350000 | 0.762408 |

Selection used development nDCG only. The held-out advantage of lexical hybrids
does not justify retuning on those same queries. Full title/ingredient/method
evidence outperforms title-only embeddings in this experiment. No training was
needed to obtain a measurable preliminary advantage over word overlap.

## Qualitative findings and independent-validation limit

The [AI-assisted audit](../../backend/research/phase2/ai-review.md) read all 120
selected top-five recipes: 41 strong, 69 partial and 10 poor matches; 19/24 first
results were strong. It is explicitly unblinded, model-generated and authored by
the implementer, not an independent reviewer. It does not replace the diagnostic
baseline comparison or demonstrate human relevance. Human ratings remain blank.

Successful examples include cornmeal-fried chicken wings for crispy chicken,
refrigerated pasta salads for chilled noodles and mushroom penne for mushrooms
with noodles. Important failures remain: creamy chicken retrieves plain chicken
dishes, smoky fire cooking retrieves ordinary beef dishes, and smooth orange
soup places blended carrot soup third. Time preferences can return a 60-minute
bake for a half-hour dinner. Ingredient similarity can dominate a second
attribute. No fabricated texture, nutrition, cuisine or difficulty enrichment
was added to conceal these failures.

## Constraint preservation and costs

`verification.json` records **312 comparisons** (104 Phase 1 scenarios × three
cravings), **3,936 returned instances**, **zero false positives/negatives** and
stable full pagination against the pre-existing independent Phase 1 oracle.
This verifies the fixture's algorithmic gates, not medical safety, ingredient
amounts in a pantry, evidence completeness or checkout affordability.

Final local run: Windows build 26200, Intel Family 6 Model 151, 24 logical CPUs;
ONNX intra/inter-op threads both one. Unique-query encoding p50/p95 was
**1.237/1.706 ms**, mean CPU **1.302 ms**. Maximum 300-character input was
**3.983/4.229 ms**, mean CPU **4.688 ms**; cached queries **0.001/0.002 ms**.
Cold first query including model load was **220.578 ms**. Twenty-four encodings
through two callers completed in **80.510 ms** with serialized ONNX work.

Whole in-memory Phase 1 p50/p95 was **75.039/101.044 ms**; Phase 2 was
**173.282/207.202 ms**, including existing pricing/evidence work and ranking.
Timing varied across runs: a follow-up alternating-request profile showed
medians 80.420/91.682 ms. Do not infer a speed improvement or exact deployment
overhead from these small local samples; use the recorded conservative run and
measure HTTP/DB latency on development separately.

RSS before model was 80.7 MiB, after load 148.5 MiB, after workload 164.6 MiB,
peak 167.9 MiB. Model plus tokenizer is **23,513,036 bytes** (~22.4 MiB); static
recipe vectors **529,213 bytes** (~517 KiB). No GPU, paid inference, vector DB,
extra service or customer-time external call is introduced. Railway development
was inspected at one replica, two vCPUs and 1 GB; billing was unchanged. Local
process RSS is not a container memory guarantee.

The deployed implementation was also checked through 19 read-only recommendation
requests on Railway development. Default-scope baseline/semantic requests took
**3,517.039/3,706.165 ms**; all-scope pagination requests ranged from
**3,099.861 to 5,088.897 ms**. These include network, TLS, database and existing
pricing work. They are a smoke-test sample, not a controlled latency comparison;
the local encoder's millisecond timings must not be presented as end-to-end HTTP
latency. The 303 all-scope and 95 default-scope feasible recipe sets were preserved.
See [development verification](phase2-development-verification.md) for CI,
deployment, live constraints, Android and Word-log evidence.

## Report readiness and next step

Ready for an initial NFU engineering/academic report if described as preliminary
proxy evaluation plus an AI-assisted failure audit. It is not ready for claims of
validated human relevance, broad generalization or clinical/dietary guarantees.
Collect independent blinded judgments and real-user query examples next; improve
grounded attribute combination only against fresh evaluation data. Phase 3 can
then consume real recipe evidence, filtering outcomes and retrieval provenance
for grounded explanations. No RAG generation was implemented in this milestone.
