# Retrieval evaluation on the 942-recipe release

PR 50 shipped the Ordinary catalog as Android 0.7.18 build 37. Its catalog file has SHA-256 `700fdb6506b7521a75d7c5a7f01f8d10c7ae2418b4e445d5d4a6bca788c50da3`. The experimental multilingual hybrid remains disabled. [Ordinary release review](ordinary-release-review.md) · [Android verification](android-0.7.18.json) · [Astra milestone review](milestone-review.md)

All 942 sources have an offline Qwen3-4B abstract and structured culinary facets. The compiler reused 933 results with identical source and prompt. Publisher text and inference provenance are retained. All four arms ranked exactly the same eligible recipes on each of 124 development requests. The pooled top five produced 1,291 distinct query and recipe pairs. The blank human review packet assigns 194 of those pairs to two reviewers. All 124 answerability assessments are open. [Compilation manifest](manifest.json) · [Four-arm results](four-arm-summary.json)

| Measurement | Observed result |
| --- | --- |
| MiniLM documents exceeding context | 301 raw, zero abstracts |
| Multilingual passages exceeding context | Zero of 942 |
| GPU comparator context | All 6,576 actual coarse-stage pairs fit. The longest verifier input in this shortlist also fit. |
| Warm local CPU ranking p95 after eligibility | 82.4 ms over 106 requests |
| Warm local end-to-end API p95 | 1,797 ms and 1,874 ms in two hybrid runs. Ordinary measured 2,060 ms. Each run included 31 warm observations. |
| Peak local hybrid process memory, including fixture setup | 694 MB and 772 MB, decimal |
| GPU resource samples | Peak device memory 11,861 MiB, mean board power 80.36 W and peak temperature 77 °C. These samples include desktop load. |

The local API used sequential ASGI requests against SQLite. Both hybrid runs exceeded the 1,500 ms end-to-end target. Hosting latency and memory for the hybrid remain unmeasured. The compiler reports 12,376 cumulative GPU batch-seconds including reused results. Colab failed to allocate an A100 or G4 Blackwell. The RTX 4080 Laptop completed the evaluation. The Colab account showed zero active assignments, 0.00 units/hour and 188.07 units remaining. [Token counts](diagnostics.json) · [GPU inputs](ceiling-context.json) · [Device telemetry](resources.json) · [Colab and checkpoint reconciliation](colab-fallback-1067.json)

### Effect of catalog coverage

Replaying the same 20 source-informed dish queries with the same MiniLM weights and ranking code on 888 and 942 recipes isolated retrieval of the specified additions. The original catalog contained zero of their exact source identities. After expansion all 20 ranked first in Ordinary. For example, the top result for chicken ramen noodle soup changed from chicken soup with cream and lemon to the requested chicken ramen. The comparison preserves each earlier top five, including alternative dishes whose suitability still requires judgment. All four arms returned all 20 targets in the top five on 942 recipes. Abstract-only MiniLM placed 19 first. [Paired results](coverage-comparison.json)

### Culinary source fidelity

An independent AI screen of the 50 stratified cards marked 28 failed, 11 unclear and 11 passed. Examples include cucumber served in soup and baked fries labeled as fillings. A source cue removed 330 of 362 generated filling claims across 258 cards. In a disjoint blind AI check, 15 of 16 removed claims were judged unsupported and one unclear. Of 16 retained claims, 10 were judged unsupported and six supported. Rerunning the CPU comparison with the filtered cards preserved every full order on all 124 queries. The original cards remain the four-arm evaluation input. Both screens are automated diagnostics. The human faithfulness audit and craving-satisfaction study remain outstanding. [50-card screen](independent-ai-screen.json) · [Filtered-card comparison](component-ablation.json)

### Historical human ratings

The separate October Taste Study replay used 23 previously examined participant searches from four invitation keys. All four arms preserved Phase 1 membership. Of 253 distinct historically graded pairs, 240 had identical displayed recipe information and consistent grades. In the pooled top five, 171 of 286 pairs had a usable grade. Grading at most 70 further pairs would resolve both displayed-result metrics on this retrospective cohort. Its original records stay in the protected study export. [Human replay aggregate](taste-study-aggregate.json) · [Astra follow-up](taste-study-review.md)

### Reproduce the checks

From the backend directory with its project dependencies installed, run

```powershell
.\.venv\Scripts\python.exe -m research.culinary_cards.verify_archive --results research/culinary_cards/results-942 --snapshot research/everyday_sources/source-reviewed-catalog.json.gz --count 942
```

The verifier checks hashes, source/card bindings, all eligible permutations, CPU and GPU lineage, the exact pooled cards and their publisher evidence. Review coordinators keep the private mapping and audit key separate from individual assignments. To generate the 76 offline development sessions, run from the repository root

```powershell
python backend/research/culinary_review_tool/review_tool.py build --packet backend/research/culinary_cards/results-942/review-packet.json.gz --cards-per-session 20 --output study/.sites-runtime/culinary-build/review-kit-942
```
