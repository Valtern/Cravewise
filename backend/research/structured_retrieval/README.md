# Structured culinary retrieval research

**Rejected research prototype. Do not load these candidate facts into serving.**
See [protocol](../../../docs/research/structured-retrieval-protocol.md) and
[findings with verified academic references](../../../docs/research/structured-retrieval-results.md).
This is a relation-aware heuristic plus a role-free ablation, not a trained
action-graph model or an evaluated LLM extraction/ranking pipeline.

The relation schema stores dimension, normalized value, patient, procedural
role, negation and verbatim evidence. It distinguishes supported +1, explicit
contradiction -1 and unknown 0. A fixed 0.20 mean-facet score supplements current
MiniLM cosine. No eligibility decision, source-data mutation, runtime inference
service, new dependency or serving integration is introduced.

## Reproduce from backend

Use the existing pinned `.semantic-model` and virtual environment:

```powershell
.venv/Scripts/python -m research.structured_retrieval.experiment
.venv/Scripts/python -m research.structured_retrieval.examples
.venv/Scripts/python -m pytest tests/test_structured_retrieval.py
.venv/Scripts/ruff check .
.venv/Scripts/ruff format --check .
```

Commands read frozen public-food evidence and old AI labels locally, without
network/database calls. The signature binds extractor, query/ranker/metric code,
all application Python, snapshots, vectors, queries/manifest, model artifacts
and dependency versions. Text hashes normalize newlines. Examples refuse changed
selection inputs. Gzip mtime zero and sorted JSON make reports deterministic.
The four original unbrowseable records appear in the extraction audit, but never
in rankings; expanded membership is determined by current Phase 1 at the frozen
snapshot time. Historical semantic/representation artifacts remain immutable.

The old metric key `minilm_current` means raw cosine here. All three research
systems bypass serving guidance equally; guidance behavior is unchanged live.
Current pure CJK and restriction guidance remain separate limitations. Query
alternatives are unsupported by this bounded parser and fall back to cosine.

## Artifacts and evidence classes

- `catalog-facts.json.gz`: 8,929 **unvalidated research candidate facts** for 888
  active records, with evidence and lineage. Quote matching does not establish
  correct patients, roles or sensory entailment.
- `catalog-audit.json`: per-publisher/dimension/role counts and span validation.
- `development-metrics.json`: 1,421 previously blinded AI judgments, 54 development
  queries / 24 intent groups, matched judged-pool metrics, bootstrap intervals,
  complete-ranking precision bounds and extractor diagnostics. Not human gold.
- `development-{conditional-,}rankings.json.gz`: full judged-pool and original
  eligible candidate orders; every ID preserved with stable Phase 1 ties.
- `development-facets.json`: recognized spans and top-five three-state evidence.
  Complete parsed-facet matching is not complete natural-language satisfaction.
- `selection.json`: frozen failed promotion gate; no held-out reading/deployment.
- `expanded-examples.json.gz`: all 24 first-English development queries across
  884 browseable / 442 meal candidates, each system's source-grounded top five.
  These are unblinded implementer diagnostics, not new retrieval labels.
- `extraction-audit.json`: primary Codex unblinded inspection, including 11 clear
  wrong-patient links among 30 score-eligible claims in eight NHLBI recipes.
- `flash-support.json.gz`: one bounded Gemini 3.8 Flash High supporting run, eight
  public methods, frozen prompt hash, source input, response, model/conversation
  provenance and exact-span validation (42/42). It received no private code,
  customer data, query/ranking or relevance label and made no requested tool calls.
  Output differences/omissions prevent a direct accuracy or retrieval comparison.

The Flash response is a preserved observation; rerunning a nondeterministic
provider is not required for reproduction and should not be described as exact
reproduction. The eight computational experiment/example artifacts are separate
from this supporting run and the manual AI source audit.

The public implementation inspection checked RISeC's annotated entity/role data
and the `ActionDiagram`/`GraphInfo` classes in uwnlp/recipe-interpretation; no
external code was installed or executed. Those graph structures track origins,
destinations and ingredient components rather than one carried patient.

## Verification and delivery

Local verification passed **711 backend tests** (19 new semantic-boundary cases),
Ruff lint/format, Flutter analysis, **176 Flutter tests** and **92 Android release
safety checks**. Eight computational experiment/example artifacts reproduce
byte for byte, and baseline top-ten rankings reproduce on all 54 development
queries. The final logical-negation regression changes no measured result.

Seven read-only Railway development checks passed: health, 884 browseable / 442
meal counts, semantic ordering, four-card final page, and zero-budget exclusion
with and without craving. These are bounded smoke checks, not a load test or
complete live constraint traversal. Full eligible-set checks use frozen offline
Phase 1 candidates. No runtime Docker input changed or serving activation is
required. Final remote check-run links are recorded on the research PR.

The requested external development log received one concise six-paragraph entry.
It has 59 pages; all 58 previous pages are text/pixel-identical, with previous
document XML bytes and 16 other ZIP parts unchanged. Hidden Word PDF export and
bundled Poppler were used because this Windows runtime has no bundled LibreOffice.
The new page was visually reviewed. No main merge or release publication occurs.
